import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import {
  bodyDigestHex,
  buildBackendSecurityHeaders,
  canonicalQueryString,
  canonicalSigningPayload,
  requestSignatureHex,
} from "../src/signing.js";

type CanonicalCase = { name: string; raw: string; canonical: string };
type SignatureCase = {
  name: string;
  method: string;
  path: string;
  query: string;
  timestamp: string;
  nonce: string;
  body: string;
  secret: string;
  session_id: string | null;
  session_actor: string | null;
  payload: string;
  signature: string;
};

const fixture = new URL("../../tests/fixtures/signing_query_vectors.json", import.meta.url);
const vectors: {
  canonical_cases: CanonicalCase[];
  signature_cases: SignatureCase[];
} = JSON.parse(readFileSync(fixture, "utf8"));

// The same table the pytest suite reads: one rule, two languages, one answer.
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

    const filtered = requestSignatureHex({ ...base, query: "?limit=1" });
    const tampered = requestSignatureHex({ ...base, query: "?limit=999" });

    expect(filtered).not.toBe(tampered);
  });

  it("signs the query through the header builder", () => {
    const headers = buildBackendSecurityHeaders({
      method: "GET",
      path: "/v1/jobs",
      query: "?limit=10&status=queued",
      bodyBytes: null,
      serviceToken: "token-1",
      signingSecret: "signing-vector-secret",
      nowEpochSeconds: 1700000000,
      nonce: "0123456789abcdef",
    });

    expect(headers["x-okr-signature"]).toBe(
      vectors.signature_cases[0].signature,
    );
  });
});
