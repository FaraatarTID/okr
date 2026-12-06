import { describe, expect, it } from "vitest";

import {
  bodyDigestHex,
  buildBackendSecurityHeaders,
  canonicalSigningPayload,
  requestSignatureHex,
} from "../src/signing.js";

describe("signing helpers", () => {
  it("builds canonical payload using backend contract ordering", () => {
    const payload = canonicalSigningPayload({
      method: "post",
      path: "/v1/read/query",
      timestamp: "1700000000",
      nonce: "abc123",
      bodyDigest: "deadbeef",
    });
    expect(payload).toBe(
      "POST\n/v1/read/query\nquery:\ncontext:782d6f6b722d636c69656e742d69703d2d0a782d6f6b722d6964656d706f74656e63792d6b65793d2d\n1700000000\nabc123\ndeadbeef",
    );
  });

  it("matches the backend canonical format when session assertions are present", () => {
    const payload = canonicalSigningPayload({
      method: "post",
      path: "/v1/read/query",
      timestamp: "1700000000",
      nonce: "abc123",
      bodyDigest: "deadbeef",
      sessionId: "sid-42",
      sessionActor: "19",
    });
    expect(payload).toBe(
      "POST\n/v1/read/query\nquery:\ncontext:782d6f6b722d636c69656e742d69703d2d0a782d6f6b722d6964656d706f74656e63792d6b65793d2d\n1700000000\nabc123\ndeadbeef\nsession_id:7369642d3432\nsession_actor:3139",
    );
  });

  it("signs the canonical query after the path", () => {
    const payload = canonicalSigningPayload({
      method: "GET",
      path: "/v1/jobs",
      query: "?status=queued&limit=10",
      timestamp: "1700000000",
      nonce: "abc123",
      bodyDigest: "deadbeef",
    });
    expect(payload.split("\n")[2]).toBe(
      `query:${Buffer.from("limit=10&status=queued", "utf-8").toString("hex")}`,
    );
  });

  it("uses explicit missing slots when only one session assertion is present", () => {
    const payload = canonicalSigningPayload({
      method: "GET",
      path: "/v1/auth/me",
      timestamp: "1700000000",
      nonce: "abc123",
      bodyDigest: "deadbeef",
      sessionId: "sid-42",
    });
    expect(payload.endsWith("session_id:7369642d3432\nsession_actor:-")).toBe(true);
  });

  it("produces deterministic signature for fixed input", () => {
    const body = new TextEncoder().encode('{"kind":"atlas_snapshot"}');
    const digest = bodyDigestHex(body);
    expect(digest).toHaveLength(64);

    const signature = requestSignatureHex({
      method: "POST",
      path: "/v1/read/query",
      timestamp: "1700000000",
      nonce: "0123456789abcdef",
      bodyBytes: body,
      signingSecret: "super-secret",
    });
    expect(signature).toHaveLength(64);
    expect(signature).toMatch(/^[a-f0-9]{64}$/);
  });

  it("includes service token and signing headers when secret exists", () => {
    const headers = buildBackendSecurityHeaders({
      method: "POST",
      path: "/v1/timer/start",
      bodyBytes: new TextEncoder().encode("{}"),
      serviceToken: "token-1",
      signingSecret: "signing-1",
      nowEpochSeconds: 1700000000,
      nonce: "abcdefabcdefabcdefabcdefabcdefab",
    });

    expect(headers["x-okr-service-token"]).toBe("token-1");
    expect(headers["x-okr-timestamp"]).toBe("1700000000");
    expect(headers["x-okr-nonce"]).toBe("abcdefabcdefabcdefabcdefabcdefab");
    expect(headers["x-okr-signature"]).toMatch(/^[a-f0-9]{64}$/);
  });
});

