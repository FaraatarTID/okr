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

const KEY = "test-transaction-key";

function sealed(overrides: { returnTo?: string } = {}, nowEpochSeconds = 1_700_000_000) {
  const transaction = createOidcTransaction(overrides);
  return {
    transaction,
    value: sealOidcTransaction(transaction, {
      transactionKey: KEY,
      nowEpochSeconds,
      ttlSeconds: 600,
    }),
  };
}

describe("oidc transaction", () => {
  it("round-trips state, nonce and verifier", () => {
    const { transaction, value } = sealed({ returnTo: "/goals?tab=week" });

    const opened = openOidcTransaction(value, {
      transactionKey: KEY,
      nowEpochSeconds: 1_700_000_010,
    });

    expect(opened).toEqual(transaction);
    expect(opened.returnTo).toBe("/goals?tab=week");
  });

  it("does not expose the PKCE verifier in the cookie value", () => {
    const { transaction, value } = sealed();

    // The D2 edge case is that a stolen cookie must not yield the verifier, and
    // signing alone did not satisfy it: the payload was readable base64.
    expect(value).not.toContain(transaction.codeVerifier);
    expect(value).not.toContain("codeVerifier");
    const ciphertext = value.split(".")[2];
    const readable = Buffer.from(
      ciphertext.replace(/-/g, "+").replace(/_/g, "/"),
      "base64",
    ).toString("utf-8");
    expect(readable).not.toContain(transaction.codeVerifier);
    expect(readable).not.toContain("state");
  });

  it("uses a fresh nonce per seal, so two cookies differ but open alike", () => {
    const transaction = createOidcTransaction();
    const options = { transactionKey: KEY, nowEpochSeconds: 1_700_000_000, ttlSeconds: 600 };
    const first = sealOidcTransaction(transaction, options);
    const second = sealOidcTransaction(transaction, options);

    expect(first).not.toBe(second);
    expect(first.split(".")[1]).not.toBe(second.split(".")[1]);
    expect(
      openOidcTransaction(first, { transactionKey: KEY, nowEpochSeconds: 1_700_000_001 }),
    ).toEqual(transaction);
    expect(
      openOidcTransaction(second, { transactionKey: KEY, nowEpochSeconds: 1_700_000_001 }),
    ).toEqual(transaction);
  });

  it("derives the S256 challenge from the RFC 7636 test vector", () => {
    expect(
      codeChallengeFor("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"),
    ).toBe("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM");
  });

  it("rejects a transaction sealed with a different key", () => {
    const other = sealOidcTransaction(createOidcTransaction(), {
      transactionKey: "a-different-key",
      ttlSeconds: 600,
    });

    expect(() => openOidcTransaction(other, { transactionKey: KEY })).toThrow(
      /OIDC_TRANSACTION_INVALID/,
    );
  });

  it("fails closed when the ciphertext is tampered with", () => {
    const { value } = sealed();
    const parts = value.split(".");
    const bytes = Buffer.from(parts[2].replace(/-/g, "+").replace(/_/g, "/"), "base64");
    bytes[0] = bytes[0] ^ 0xff;
    parts[2] = bytes.toString("base64url");

    expect(() => openOidcTransaction(parts.join("."), { transactionKey: KEY })).toThrow(
      /OIDC_TRANSACTION_INVALID/,
    );
  });

  it("fails closed when the authentication tag is tampered with", () => {
    const { value } = sealed();
    const parts = value.split(".");
    const tag = Buffer.from(parts[3].replace(/-/g, "+").replace(/_/g, "/"), "base64");
    tag[0] = tag[0] ^ 0xff;
    parts[3] = tag.toString("base64url");

    expect(() => openOidcTransaction(parts.join("."), { transactionKey: KEY })).toThrow(
      /OIDC_TRANSACTION_INVALID/,
    );
  });

  it("rejects an expired transaction", () => {
    const { value } = sealed();

    expect(() =>
      openOidcTransaction(value, { transactionKey: KEY, nowEpochSeconds: 1_700_000_601 }),
    ).toThrow(/OIDC_TRANSACTION_EXPIRED/);
  });

  it.each([[""], ["no-separator"], ["v1.only.three"], ["v2.a.b.c"], ["v1.a.b.c"]])(
    "rejects the malformed cookie %p",
    (value) => {
      expect(() => openOidcTransaction(value, { transactionKey: KEY })).toThrow(
        OidcTransactionError,
      );
    },
  );

  it("refuses to seal without a configured key", () => {
    expect(() =>
      sealOidcTransaction(createOidcTransaction(), {
        transactionKey: "",
        ttlSeconds: 600,
      }),
    ).toThrow(OidcTransactionError);
  });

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
    ["/%2fevil.example", "encoded second slash"],
    ["/%5Cevil.example", "encoded backslash"],
    ["/goals%zz", "invalid percent-encoding"],
  ])("refuses the off-site return path %p (%s)", (input) => {
    expect(normalizeReturnTo(input)).toBe("/");
  });

  it("keeps an encoded same-origin path byte-identical", () => {
    expect(normalizeReturnTo("/goals%20a?tab=x")).toBe("/goals%20a?tab=x");
  });

  it("keeps returnTo inside the ciphertext, so a query param cannot steer it", () => {
    const { value } = sealed({ returnTo: "/goals" });

    // The payload is encrypted and authenticated, so there is no readable field to
    // edit: any change to the body fails the tag. The forged-cookie attempt is the
    // tamper test above; this asserts the value never appears in the open.
    expect(value).not.toContain("/goals");
  });
});

describe("transaction cookie", () => {
  it("is HttpOnly, Lax and scoped to the public oidc passthrough", () => {
    const cookie = oidcTransactionCookie("sealed", { secure: true, maxAgeSeconds: 600 });

    expect(cookie.startsWith(`${OIDC_TRANSACTION_COOKIE}=sealed`)).toBe(true);
    expect(cookie).toContain("HttpOnly");
    expect(cookie).toContain("SameSite=Lax");
    // The browser requests /api/session/oidc/*, not the BFF's /session/oidc/*;
    // a cookie scoped to the internal path is never sent back.
    expect(cookie).toContain("Path=/api/session/oidc");
    expect(cookie).not.toContain("Path=/session/oidc;");
    expect(cookie).toContain("Secure");
  });

  it("clears with Max-Age=0 and omits Secure when the deployment is plain http", () => {
    const cookie = oidcTransactionCookie(null, { secure: false, maxAgeSeconds: 0 });

    expect(cookie).toContain(`${OIDC_TRANSACTION_COOKIE}=;`);
    expect(cookie).toContain("Max-Age=0");
    expect(cookie).not.toContain("Secure");
  });
});
