import { createHash, createHmac, randomBytes } from "node:crypto";

export interface BackendSecurityHeaderInput {
  method: string;
  path: string;
  query?: string;
  context?: SignedContextHeaders;
  bodyBytes: Uint8Array | null;
  serviceToken: string;
  signingSecret: string;
  signingKeyId?: string;
  nowEpochSeconds?: number;
  nonce?: string;
  sessionId?: string;
  sessionActor?: string;
}

export function bodyDigestHex(bodyBytes: Uint8Array | null): string {
  const hash = createHash("sha256");
  if (bodyBytes && bodyBytes.length > 0) {
    hash.update(bodyBytes);
  }
  return hash.digest("hex");
}

/**
 * The order-insensitive form of a raw query string.
 *
 * Pairs are sorted while still encoded rather than decoded and re-encoded: the backend
 * and this process would each have to agree on every percent-encoding decision, and a
 * difference there becomes a signature mismatch nobody can debug. Sorting the encoded
 * pairs makes parameter order irrelevant, which is the only normalisation a proxy
 * performs in practice.
 */
export function canonicalQueryString(rawQuery: string): string {
  let raw = String(rawQuery || "").trim();
  if (raw.startsWith("?")) {
    raw = raw.slice(1);
  }
  const segments = raw.split("&").filter((segment) => segment.length > 0);
  // Byte order, so TypeScript and Python sort identically even for non-ASCII input.
  segments.sort((left, right) =>
    Buffer.compare(Buffer.from(left, "utf-8"), Buffer.from(right, "utf-8")),
  );
  return segments.join("&");
}

/**
 * Headers that carry a decision the backend acts on but that the route signature does
 * not otherwise cover. They travel in the payload's `context` slot.
 *
 * `x-okr-client-ip` keys both the per-client rate limit and the login lockout, and
 * `x-okr-idempotency-key` decides whether a mutation is a retry or a fresh request.
 * Both crossed the BFF-to-backend hop unsigned, so a rewrite there changed an
 * enforcement decision without invalidating the signature.
 *
 * The remaining forwarded headers are bound by the route signature already
 * (`x-okr-session-id` and `x-okr-session-actor` have their own slots) or fail closed
 * against a value the backend re-derives: `x-okr-actor`, `x-okr-token-version` and the
 * role claims are each compared with the account state resolved for the request.
 *
 * Adding a name here is a payload change: this process and the backend must ship
 * together. The order is part of the contract.
 */
export const SIGNED_CONTEXT_HEADERS = [
  "x-okr-client-ip",
  "x-okr-idempotency-key",
] as const;

/** What an absent header looks like in the payload; hex cannot collide with it. */
export const ABSENT_CONTEXT_VALUE = "-";

export type SignedContextHeaders = Record<string, string | string[] | undefined>;

/**
 * The signed form of the forwarded context headers.
 *
 * Every name in `SIGNED_CONTEXT_HEADERS` is emitted, in that fixed order, whether or not
 * the request carries it. Emitting one conditionally would give a request two possible
 * payloads, and the omitted form is the one worth forging: dropping a signed header has
 * to break the signature as well, not only changing its value.
 */
export function canonicalContextString(headers?: SignedContextHeaders): string {
  const source = headers ?? {};
  return SIGNED_CONTEXT_HEADERS.map((name) => {
    const raw = source[name];
    const value = Array.isArray(raw) ? raw[0] : raw;
    const encoded =
      value === undefined
        ? ABSENT_CONTEXT_VALUE
        : Buffer.from(String(value), "utf-8").toString("hex");
    return `${name}=${encoded}`;
  }).join("\n");
}

/** The context block as the payload carries it: one hex-encoded slot. */
export function canonicalContextHex(headers?: SignedContextHeaders): string {
  return Buffer.from(canonicalContextString(headers), "utf-8").toString("hex");
}

export function canonicalSigningPayload(input: {
  method: string;
  path: string;
  query?: string;
  context?: SignedContextHeaders;
  timestamp: string;
  nonce: string;
  bodyDigest: string;
  sessionId?: string;
  sessionActor?: string;
}): string {
  const queryHex = Buffer.from(canonicalQueryString(input.query ?? ""), "utf-8").toString(
    "hex",
  );
  const parts = [
    String(input.method || "").trim().toUpperCase(),
    String(input.path || "/").trim() || "/",
    `query:${queryHex}`,
    `context:${canonicalContextHex(input.context)}`,
    String(input.timestamp || "").trim(),
    String(input.nonce || "").trim(),
    String(input.bodyDigest || "").trim(),
  ];
  if (input.sessionId !== undefined || input.sessionActor !== undefined) {
    const sessionId = input.sessionId === undefined
      ? "-"
      : Buffer.from(String(input.sessionId), "utf-8").toString("hex");
    const sessionActor = input.sessionActor === undefined
      ? "-"
      : Buffer.from(String(input.sessionActor), "utf-8").toString("hex");
    parts.push(`session_id:${sessionId}`, `session_actor:${sessionActor}`);
  }
  return parts.join("\n");
}

export function requestSignatureHex(input: {
  method: string;
  path: string;
  query?: string;
  context?: SignedContextHeaders;
  timestamp: string;
  nonce: string;
  bodyBytes: Uint8Array | null;
  signingSecret: string;
  sessionId?: string;
  sessionActor?: string;
}): string {
  const payload = canonicalSigningPayload({
    method: input.method,
    path: input.path,
    query: input.query,
    context: input.context,
    timestamp: input.timestamp,
    nonce: input.nonce,
    bodyDigest: bodyDigestHex(input.bodyBytes),
    sessionId: input.sessionId,
    sessionActor: input.sessionActor,
  });

  return createHmac("sha256", String(input.signingSecret))
    .update(payload)
    .digest("hex");
}

export function buildBackendSecurityHeaders(
  input: BackendSecurityHeaderInput,
): Record<string, string> {
  const headers: Record<string, string> = {
    "x-okr-service-token": String(input.serviceToken || "").trim(),
  };

  const signingSecret = String(input.signingSecret || "").trim();
  if (!signingSecret) {
    return headers;
  }

  const nowEpochSeconds =
    Number.isFinite(input.nowEpochSeconds) && Number(input.nowEpochSeconds) > 0
      ? Math.floor(Number(input.nowEpochSeconds))
      : Math.floor(Date.now() / 1000);
  const timestamp = String(nowEpochSeconds);
  const nonce = String(input.nonce || randomBytes(16).toString("hex")).trim();
  const signature = requestSignatureHex({
    method: input.method,
    path: input.path,
    query: input.query,
    context: input.context,
    timestamp,
    nonce,
    bodyBytes: input.bodyBytes,
    signingSecret,
    sessionId: input.sessionId,
    sessionActor: input.sessionActor,
  });

  headers["x-okr-timestamp"] = timestamp;
  headers["x-okr-nonce"] = nonce;
  headers["x-okr-signature"] = signature;
  const keyId = String(input.signingKeyId || "").trim();
  if (keyId) {
    headers["x-okr-key-id"] = keyId;
  }
  return headers;
}

