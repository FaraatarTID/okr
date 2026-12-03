import { describe, expect, it } from "vitest";

import {
  OIDC_TRANSACTION_COOKIE,
  OidcTransactionError,
  codeChallengeFor,
  createOidcTransaction,
  normalizeReturnTo,
  oidcTransactionCookie,
  openOidcTransaction,
  sealOidcTransaction,
} from "../src/oidc-transaction.js";

const SECRET = "test-transaction-secret";

function sealed(overrides: { returnTo?: string } = {}, nowEpochSeconds = 1_700_000_000) {
  const transaction = createOidcTransaction(overrides);
  return {
    transaction,
    value: sealOidcTransaction(transaction, {
      secret: SECRET,
      nowEpochSeconds,
      ttlSeconds: 600,
    }),
  };
}

describe("oidc transaction", () => {
  it("round-trips state, nonce and verifier", () => {
    const { transaction, value } = sealed({ returnTo: "/goals?tab=week" });

    const opened = openOidcTransaction(value, {
      secret: SECRET,
      nowEpochSeconds: 1_700_000_010,
    });

    expect(opened).toEqual(transaction);
    expect(opened.returnTo).toBe("/goals?tab=week");
  });

  it("derives the S256 challenge from the RFC 7636 test vector", () => {
    expect(
      codeChallengeFor("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"),
    ).toBe("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
  });

  it("rejects a payload whose signature was swapped for another transaction's", () => {
    const first = sealed();
    const second = sealed();
    const firstPayload = first.value.slice(0, first.value.lastIndexOf("."));
    const secondSignature = second.value.slice(second.value.lastIndexOf(".") + 1);

    expect(() =>
      openOidcTransaction(`${firstPayload}.${secondSignature}`, { secret: SECRET }),
    ).toThrow(OidcTransactionError);
  });

  it("rejects a transaction sealed with a different secret", () => {
    const other = sealOidcTransaction(createOidcTransaction(), {
      secret: "a-different-secret",
      ttlSeconds: 600,
    });

    expect(() => openOidcTransaction(other, { secret: SECRET })).toThrow(
      /OIDC_TRANSACTION_INVALID/,
    );
  });

  it("rejects an expired transaction", () => {
    const { value } = sealed();

    expect(() =>
      openOidcTransaction(value, { secret: SECRET, nowEpochSeconds: 1_700_000_601 }),
    ).toThrow(/OIDC_TRANSACTION_EXPIRED/);
  });

  it.each([[""], ["no-separator"], ["."], ["payload."]])(
    "rejects the malformed cookie %p",
    (value) => {
      expect(() => openOidcTransaction(value, { secret: SECRET })).toThrow(
        OidcTransactionError,
      );
    },
  );

  it("does not reuse state, nonce or verifier between logins", () => {
    const first = createOidcTransaction();
    const second = createOidcTransaction();

    expect(first.state).not.toBe(second.state);
    expect(first.nonce).not.toBe(second.nonce);
    expect(first.codeVerifier).not.toBe(second.codeVerifier);
    expect(first.codeVerifier.length).toBeGreaterThanOrEqual(43);
  });
});

describe("return path", () => {
  it.each([
    ["/goals", "/goals"],
    ["/", "/"],
    ["/goals/7?tab=progress#top", "/goals/7?tab=progress#top"],
    [undefined, "/"],
    ["", "/"],
  ])("keeps the same-origin path %p", (input, expected) => {
    expect(normalizeReturnTo(input as string | undefined)).toBe(expected);
  });

  it.each([
    ["//evil.example/login", "protocol-relative"],
    ["/\\evil.example/login", "backslash protocol-relative"],
    ["https://evil.example/login", "absolute URL"],
    ["javascript:alert(1)", "script URL"],
    ["/goals\u0000", "control character"],
  ])("refuses the off-site return path %p (%s)", (input) => {
    expect(normalizeReturnTo(input)).toBe("/");
  });
});

describe("transaction cookie", () => {
  it("is HttpOnly, Lax and scoped to the oidc routes", () => {
    const cookie = oidcTransactionCookie("sealed", { secure: true, maxAgeSeconds: 600 });

    expect(cookie.startsWith(`${OIDC_TRANSACTION_COOKIE}=sealed`)).toBe(true);
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Lax");
    expect(cookie).toContain("Path=/session/oidc");
    expect(cookie).toContain("Secure");
  });

  it("clears with Max-Age=0 and omits Secure when the deployment is plain http", () => {
    const cookie = oidcTransactionCookie(null, { secure: false, maxAgeSeconds: 0 });

    expect(cookie).toContain(`${OIDC_TRANSACTION_COOKIE}=;`);
    expect(cookie).toContain("Max-Age=0");
    expect(cookie).not.toContain("Secure");
  });
});
