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

const USER = {
  id: 42,
  username: "bound-user",
  display_name: "Bound User",
  role: "member",
  team_id: null,
  manager_id: null,
  must_change_password: false,
  token_version: 3,
};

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
    return jsonResponse({ user: USER });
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

    // The projection is /v1/auth/me's, so the caller can mint without a second
    // lookup; role and token_version are the row's, not the token's.
    expect(result.user.id).toBe(42);
    expect(result.user.username).toBe("bound-user");
    expect(result.user.token_version).toBe(3);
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
    [
      "a projection the BFF cannot validate",
      async () => jsonResponse({ user: { id: 42, username: "no-role" } }),
    ],
    ["a response without the projection", async () => jsonResponse({ user_id: 42 })],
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
