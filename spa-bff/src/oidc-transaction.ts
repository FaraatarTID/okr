/** The OIDC transaction cookie: state, nonce and PKCE carried across the redirect. */

import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export const OIDC_TRANSACTION_COOKIE = "okr_oidc_tx";
/**
 * The *public* path, not the BFF's internal one.
 *
 * Cookies are stored on the spa-web origin, and the browser never requests
 * `/session/oidc/*` - it requests the spa-web passthroughs at
 * `/api/session/oidc/{authorize,callback}` (`spa-web/src/app/api/session/*`),
 * which forward the cookie header to the BFF and relay `Set-Cookie` back
 * unchanged. So a cookie scoped to the internal path would never be sent and
 * every login would fail on a missing transaction. Scoped here, it still reaches
 * exactly the two OIDC routes and nothing else.
 */
export const OIDC_TRANSACTION_PATH = "/api/session/oidc";

const TRANSACTION_VERSION = "v1";

export interface OidcTransaction {
  state: string;
  nonce: string;
  codeVerifier: string;
  returnTo: string;
}

export type OidcTransactionErrorCode =
  | "OIDC_TRANSACTION_INVALID"
  | "OIDC_TRANSACTION_EXPIRED";

export class OidcTransactionError extends Error {
  constructor(readonly code: OidcTransactionErrorCode) {
    super(code);
    this.name = "OidcTransactionError";
  }
}

function base64UrlEncode(bytes: Buffer): string {
  return bytes
    .toString("base64")
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function base64UrlDecode(text: string): Buffer {
  const normalized = String(text || "").replace(/-/g, "+").replace(/_/g, "/");
  const padding = normalized.length % 4 === 0 ? "" : "=".repeat(4 - (normalized.length % 4));
  return Buffer.from(`${normalized}${padding}`, "base64");
}

function signatureForPayload(payloadB64: string, secret: string): string {
  return createHmac("sha256", secret).update(payloadB64).digest("hex");
}

/**
 * Only same-origin absolute paths survive.
 *
 * `//host` and `/\host` are protocol-relative URLs that browsers follow off-site,
 * so they are rejected rather than normalized; an open redirect on the login
 * return path would be the cheapest way to phish this product.
 */
export function normalizeReturnTo(value: string | null | undefined): string {
  const candidate = String(value ?? "").trim();
  if (!candidate) {
    return "/";
  }
  if (!candidate.startsWith("/")) {
    return "/";
  }
  // Validate what the browser would actually follow, not the literal string: the
  // encoding `%2f%2fevil.example` passes a naive `//` check and still resolves to
  // the protocol-relative form. The original text is returned once it passes, so
  // the emitted Location is byte-identical to what the caller supplied.
  let decoded: string;
  try {
    decoded = decodeURIComponent(candidate);
  } catch {
    return "/";
  }
  if (!decoded.startsWith("/") || decoded.startsWith("//") || decoded.startsWith("/\\")) {
    return "/";
  }
  for (const character of decoded) {
    const codePoint = character.codePointAt(0) ?? 0;
    if (codePoint < 0x20 || codePoint === 0x7f) {
      return "/";
    }
  }
  return candidate;
}

export function createOidcTransaction(input: { returnTo?: string } = {}): OidcTransaction {
  return {
    state: base64UrlEncode(randomBytes(32)),
    // OIDC Core 3.1.2.1: the nonce binds the ID token to this request.
    nonce: base64UrlEncode(randomBytes(32)),
    // RFC 7636 4.1: 43-128 characters from the unreserved set; 32 random bytes
    // encoded as base64url is 43 characters.
    codeVerifier: base64UrlEncode(randomBytes(32)),
    returnTo: normalizeReturnTo(input.returnTo),
  };
}

/** RFC 7636 4.2: BASE64URL(SHA256(ASCII(code_verifier))). */
export function codeChallengeFor(codeVerifier: string): string {
  return base64UrlEncode(createHash("sha256").update(codeVerifier, "ascii").digest());
}

export function sealOidcTransaction(
  transaction: OidcTransaction,
  options: { secret: string; nowEpochSeconds?: number; ttlSeconds: number },
): string {
  const nowEpochSeconds =
    Number.isFinite(options.nowEpochSeconds) && Number(options.nowEpochSeconds) > 0
      ? Math.floor(Number(options.nowEpochSeconds))
      : Math.floor(Date.now() / 1000);
  const payload = {
    v: TRANSACTION_VERSION,
    iat: nowEpochSeconds,
    exp: nowEpochSeconds + Math.max(30, Math.floor(options.ttlSeconds)),
    state: transaction.state,
    nonce: transaction.nonce,
    codeVerifier: transaction.codeVerifier,
    returnTo: transaction.returnTo,
  };
  const payloadB64 = base64UrlEncode(Buffer.from(JSON.stringify(payload), "utf-8"));
  return `${payloadB64}.${signatureForPayload(payloadB64, options.secret)}`;
}

export function openOidcTransaction(
  cookieValue: string | null | undefined,
  options: { secret: string; nowEpochSeconds?: number },
): OidcTransaction {
  const raw = String(cookieValue ?? "");
  const separator = raw.lastIndexOf(".");
  if (separator <= 0 || separator === raw.length - 1) {
    throw new OidcTransactionError("OIDC_TRANSACTION_INVALID");
  }
  const payloadB64 = raw.slice(0, separator);
  const provided = Buffer.from(raw.slice(separator + 1), "utf-8");
  const expected = Buffer.from(signatureForPayload(payloadB64, options.secret), "utf-8");
  if (provided.length !== expected.length || !timingSafeEqual(provided, expected)) {
    throw new OidcTransactionError("OIDC_TRANSACTION_INVALID");
  }

  let payload: Record<string, unknown>;
  try {
    payload = JSON.parse(base64UrlDecode(payloadB64).toString("utf-8")) as Record<string, unknown>;
  } catch {
    throw new OidcTransactionError("OIDC_TRANSACTION_INVALID");
  }
  if (payload.v !== TRANSACTION_VERSION) {
    throw new OidcTransactionError("OIDC_TRANSACTION_INVALID");
  }

  const nowEpochSeconds =
    Number.isFinite(options.nowEpochSeconds) && Number(options.nowEpochSeconds) > 0
      ? Math.floor(Number(options.nowEpochSeconds))
      : Math.floor(Date.now() / 1000);
  const exp = Number(payload.exp);
  if (!Number.isFinite(exp) || exp <= nowEpochSeconds) {
    throw new OidcTransactionError("OIDC_TRANSACTION_EXPIRED");
  }

  const state = String(payload.state ?? "");
  const nonce = String(payload.nonce ?? "");
  const codeVerifier = String(payload.codeVerifier ?? "");
  if (!state || !nonce || !codeVerifier) {
    throw new OidcTransactionError("OIDC_TRANSACTION_INVALID");
  }
  return { state, nonce, codeVerifier, returnTo: normalizeReturnTo(String(payload.returnTo ?? "/")) };
}

/**
 * A `Set-Cookie` value for the transaction.
 *
 * `SameSite=Lax` is deliberate: the IdP redirects back with a top-level GET, so
 * `Strict` would drop the cookie and break every login. `HttpOnly` keeps it away
 * from scripts. `Path` is the public `/api/session/oidc`, which is where the
 * browser sends it; see `OIDC_TRANSACTION_PATH` for why the internal path would
 * be wrong.
 */
export function oidcTransactionCookie(
  value: string | null,
  options: { secure: boolean; maxAgeSeconds: number },
): string {
  const parts = [
    `${OIDC_TRANSACTION_COOKIE}=${value ?? ""}`,
    `Path=${OIDC_TRANSACTION_PATH}`,
    "HttpOnly",
    "SameSite=Lax",
    `Max-Age=${Math.max(0, Math.floor(options.maxAgeSeconds))}`,
  ];
  if (options.secure) {
    parts.push("Secure");
  }
  return parts.join("; ");
}
