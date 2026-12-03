import { describe, expect, it, vi } from "vitest";

import type { BffConfig } from "../src/config.js";
import {
  IdentityExchangeRefusedError,
  IdentityExchangeUnavailableError,
  exchangeVerifiedIdentity,
} from "../src/identity-exchange.js";

const CONFIG = {
  backendApiUrl: "http://backend-api:8100",
  backendServiceToken: "service-token-value",
  backendSigningSecret: "signing-secret-value",
  backendSigningKeyId: "key-1",
  requestTimeoutMs: 5_000,
} as unknown as BffConfig;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function capture() {
  const calls: Array<{ url: string; init: RequestInit }> = [];
  const fetchFn = vi.fn(async (url: string | URL, init?: RequestInit) => {
    calls.push({ url: String(url), init: init ?? {} });
    return jsonResponse({ user_id: 42 });
  });
  return { calls, fetchFn: fetchFn as unknown as typeof fetch };
}

function bodyOf(init: RequestInit): Record<string, unknown> {
  return JSON.parse(Buffer.from(init.body as Buffer).toString("utf-8"));
}

describe("identity exchange client", () => {
  it("posts the signed pair to the internal exchange route", async () => {
    const { calls, fetchFn } = capture();

    const result = await exchangeVerifiedIdentity(
      CONFIG,
      { issuer: "https://idp.example.com", subject: "subject-1", emailVerified: true },
      fetchFn,
    );

    expect(result).toEqual({ userId: 42 });
    expect(calls[0].url).toBe("http://backend-api:8100/v1/internal/identity/exchange");
    expect(calls[0].init.method).toBe("POST");
    const headers = calls[0].init.headers as Record<string, string>;
    expect(headers["x-okr-service-token"]).toBe("service-token-value");
    expect(headers["x-okr-signature"]).toMatch(/^[0-9a-f]{64}$/);
    expect(headers["x-okr-key-id"]).toBe("key-1");
  });

  it("forwards email_verified exactly as the token asserted it", async () => {
    const { calls, fetchFn } = capture();

    await exchangeVerifiedIdentity(
      CONFIG,
      { issuer: "https://idp.example.com", subject: "subject-1", emailVerified: "true" },
      fetchFn,
    );

    // Not coerced to a boolean: the backend gate must see what the token said.
    expect(bodyOf(calls[0].init).email_verified).toBe("true");
  });

  it("omits the claim when the token carried none, rather than inventing true", async () => {
    const { calls, fetchFn } = capture();

    await exchangeVerifiedIdentity(
      CONFIG,
      { issuer: "https://idp.example.com", subject: "subject-1", emailVerified: undefined },
      fetchFn,
    );

    expect(bodyOf(calls[0].init)).not.toHaveProperty("email_verified");
  });

  it("surfaces the backend refusal code", async () => {
    const fetchFn = vi.fn(async () =>
      jsonResponse({ detail: { code: "EXTERNAL_IDENTITY_UNBOUND" } }, 403),
    );

    await expect(
      exchangeVerifiedIdentity(
        CONFIG,
        { issuer: "https://idp.example.com", subject: "s", emailVerified: true },
        fetchFn as unknown as typeof fetch,
      ),
    ).rejects.toBeInstanceOf(IdentityExchangeRefusedError);
  });

  it("never invents a code from a refusal it does not understand", async () => {
    const fetchFn = vi.fn(async () => jsonResponse({ detail: "not-json-shape" }, 403));

    await expect(
      exchangeVerifiedIdentity(
        CONFIG,
        { issuer: "https://idp.example.com", subject: "s", emailVerified: true },
        fetchFn as unknown as typeof fetch,
      ),
    ).rejects.toBeInstanceOf(IdentityExchangeUnavailableError);
  });

  it.each([
    ["a server error", async () => jsonResponse({}, 500)],
    ["a network failure", async () => Promise.reject(new Error("ECONNREFUSED"))],
    ["a body without user_id", async () => jsonResponse({ user_id: "not-a-number" })],
    ["a zero user id", async () => jsonResponse({ user_id: 0 })],
  ])("fails closed on %s", async (_label, makeResponse) => {
    await expect(
      exchangeVerifiedIdentity(
        CONFIG,
        { issuer: "https://idp.example.com", subject: "s", emailVerified: true },
        makeResponse as unknown as typeof fetch,
      ),
    ).rejects.toBeInstanceOf(IdentityExchangeUnavailableError);
  });
});
