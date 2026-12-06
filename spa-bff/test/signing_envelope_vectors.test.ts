import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import {
  ABSENT_CONTEXT_VALUE,
  SIGNED_CONTEXT_HEADERS,
  bodyDigestHex,
  buildBackendSecurityHeaders,
  canonicalContextString,
  canonicalQueryString,
  canonicalSigningPayload,
  requestSignatureHex,
} from "../src/signing.js";

type ContextHeaders = Record<string, string>;
type ContextCase = {
  name: string;
  headers: ContextHeaders | null;
  canonical: string;
};
type QueryCase = { name: string; raw: string; canonical: string };
type SignatureCase = {
  name: string;
  method: string;
  path: string;
  query: string;
  context: ContextHeaders | null;
  timestamp: string;
  nonce: string;
  body: string;
  secret: string;
  session_id: string | null;
  session_actor: string | null;
  payload: string;
  signature: string;
};

const fixture = new URL("../../tests/fixtures/signing_envelope_vectors.json", import.meta.url);
const vectors: {
  context_cases: ContextCase[];
  canonical_cases: QueryCase[];
  signature_cases: SignatureCase[];
} = JSON.parse(readFileSync(fixture, "utf8"));

// The same table the pytest suite reads: one rule, two languages, one answer.
describe("context block", () => {
  it.each(vectors.context_cases)("$name", ({ headers, canonical }) => {
    expect(canonicalContextString(headers ?? undefined)).toBe(canonical);
  });

  it("cannot confuse an absent header with a present one", () => {
    const absent = canonicalContextString({ "x-okr-client-ip": undefined });
    const literal = canonicalContextString({
      "x-okr-client-ip": ABSENT_CONTEXT_VALUE,
    });

    expect(absent).not.toBe(literal);
    expect(canonicalContextString({})).toBe(absent);
  });

  it("declares the same names, in the same order, as the backend", () => {
    expect([...SIGNED_CONTEXT_HEADERS]).toEqual([
      "x-okr-client-ip",
      "x-okr-idempotency-key",
    ]);
  });
});

describe("canonical query string", () => {
  it.each(vectors.canonical_cases)("$name", ({ raw, canonical }) => {
    expect(canonicalQueryString(raw)).toBe(canonical);
  });
});

describe("signed payload", () => {
  it.each(vectors.signature_cases)("$name", (vector) => {
    const bodyBytes = new TextEncoder().encode(vector.body);
    const payload = canonicalSigningPayload({
      method: vector.method,
      path: vector.path,
      query: vector.query,
      context: vector.context ?? undefined,
      timestamp: vector.timestamp,
      nonce: vector.nonce,
      bodyDigest: bodyDigestHex(bodyBytes),
      sessionId: vector.session_id ?? undefined,
      sessionActor: vector.session_actor ?? undefined,
    });

    expect(payload).toBe(vector.payload);
    expect(
      requestSignatureHex({
        method: vector.method,
        path: vector.path,
        query: vector.query,
        context: vector.context ?? undefined,
        timestamp: vector.timestamp,
        nonce: vector.nonce,
        bodyBytes,
        signingSecret: vector.secret,
        sessionId: vector.session_id ?? undefined,
        sessionActor: vector.session_actor ?? undefined,
      }),
    ).toBe(vector.signature);
  });

  it("changes the signature when only the query changes", () => {
    const base = {
      method: "GET",
      path: "/v1/jobs",
      timestamp: "1700000000",
      nonce: "0123456789abcdef",
      bodyBytes: null,
      signingSecret: "signing-vector-secret",
    };

    expect(requestSignatureHex({ ...base, query: "?limit=1" })).not.toBe(
      requestSignatureHex({ ...base, query: "?limit=999" }),
    );
  });

  // One row per signed slot: mutate exactly that input, the signature must change.
  const tamperCases: Record<string, Record<string, unknown>> = {
    query: { query: "?limit=999" },
    context: { context: { "x-okr-idempotency-key": "idem-attacker" } },
  };

  it.each(Object.keys(tamperCases))(
    "changes the signature when the %s slot changes",
    (slot) => {
      const base = {
        method: "GET",
        path: "/v1/jobs",
        query: "?limit=10&status=queued",
        timestamp: "1700000000",
        nonce: "0123456789abcdef",
        bodyBytes: null,
        signingSecret: "signing-vector-secret",
      };

      expect(requestSignatureHex({ ...base, ...tamperCases[slot] })).not.toBe(
        requestSignatureHex(base),
      );
    },
  );

  it("signs the query and the context through the header builder", () => {
    const vector = vectors.signature_cases.find(
      (item) => item.name === "forwarded client IP and idempotency key",
    );
    expect(vector).toBeDefined();

    const headers = buildBackendSecurityHeaders({
      method: vector!.method,
      path: vector!.path,
      query: vector!.query,
      context: vector!.context ?? undefined,
      bodyBytes: new TextEncoder().encode(vector!.body),
      serviceToken: "token-1",
      signingSecret: vector!.secret,
      nowEpochSeconds: Number(vector!.timestamp),
      nonce: vector!.nonce,
      sessionId: vector!.session_id ?? undefined,
      sessionActor: vector!.session_actor ?? undefined,
    });

    expect(headers["x-okr-signature"]).toBe(vector!.signature);
  });
});
