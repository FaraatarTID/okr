/**
 * The signed backend call that turns verified claims into a bound local account.
 *
 * The BFF never decides which account a subject is: it forwards the pair and the
 * backend's answer. This module is the whole client side of
 * `POST /v1/internal/identity/exchange`.
 */

import type { BffConfig } from "./config.js";
import { normalizeSessionUser, type SessionUser } from "./session.js";
import { buildBackendSecurityHeaders } from "./signing.js";

export const IDENTITY_EXCHANGE_PATH = "/v1/internal/identity/exchange";

/** The backend refused the exchange and named why. Never shown to the browser as-is. */
export class IdentityExchangeRefusedError extends Error {
  constructor(readonly code: string) {
    super(code);
    this.name = "IdentityExchangeRefusedError";
  }
}

/** The backend could not answer; the login must not proceed on a guess. */
export class IdentityExchangeUnavailableError extends Error {
  constructor(readonly statusCode?: number) {
    super("The identity exchange is unavailable.");
    this.name = "IdentityExchangeUnavailableError";
  }
}

function refusalCode(payload: unknown): string | null {
  if (!payload || typeof payload !== "object") {
    return null;
  }
  const detail = (payload as Record<string, unknown>).detail;
  if (detail && typeof detail === "object") {
    const code = (detail as Record<string, unknown>).code;
    if (typeof code === "string" && code) {
      return code;
    }
  }
  return null;
}

export async function exchangeVerifiedIdentity(
  config: BffConfig,
  input: { issuer: string; subject: string; emailVerified: unknown },
  fetchFn: typeof fetch = globalThis.fetch,
): Promise<{ user: SessionUser }> {
  const method = "POST";
  const bodyBytes = new TextEncoder().encode(
    JSON.stringify({
      issuer: input.issuer,
      subject: input.subject,
      // Forwarded exactly as the token asserted it. A BFF that normalized this -
      // "true" to true, or a missing claim to true - would defeat the backend's
      // strict-boolean gate before it ever ran. `undefined` is dropped by
      // JSON.stringify, which is the correct encoding for "the token carried no
      // claim": the backend reports MISSING rather than a coerced value.
      email_verified: input.emailVerified,
    }),
  );
  const headers = buildBackendSecurityHeaders({
    method,
    path: IDENTITY_EXCHANGE_PATH,
    bodyBytes,
    serviceToken: config.backendServiceToken,
    signingSecret: config.backendSigningSecret,
    signingKeyId: config.backendSigningKeyId,
  });
  if (
    !headers["x-okr-service-token"] ||
    !headers["x-okr-signature"] ||
    !headers["x-okr-timestamp"] ||
    !headers["x-okr-nonce"]
  ) {
    throw new IdentityExchangeUnavailableError();
  }

  let response: Response;
  try {
    response = await fetchFn(`${config.backendApiUrl}${IDENTITY_EXCHANGE_PATH}`, {
      method,
      headers: { ...headers, "content-type": "application/json" },
      body: Buffer.from(bodyBytes),
      signal: AbortSignal.timeout(config.requestTimeoutMs),
    });
  } catch {
    throw new IdentityExchangeUnavailableError();
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new IdentityExchangeUnavailableError(response.status);
  }

  if (response.status === 403) {
    const code = refusalCode(payload);
    if (!code) {
      throw new IdentityExchangeUnavailableError(response.status);
    }
    throw new IdentityExchangeRefusedError(code);
  }
  if (!response.ok) {
    throw new IdentityExchangeUnavailableError(response.status);
  }

  const rawUser =
    payload && typeof payload === "object"
      ? (payload as Record<string, unknown>).user
      : undefined;
  // The backend returns /v1/auth/me's projection, so the one normalizer that
  // already guards the password-login path guards this one too. A projection this
  // BFF cannot validate is a failure, not a partial session.
  const user = normalizeSessionUser(rawUser);
  if (!user) {
    throw new IdentityExchangeUnavailableError(response.status);
  }
  return { user };
}
