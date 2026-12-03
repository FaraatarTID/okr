import { createHash } from "node:crypto";

import { describe, expect, it } from "vitest";

import { MockIdpError, createMockIdp } from "./support/mock-idp.js";

const VERIFIER = "a-verifier-that-is-long-enough-for-pkce-43-chars";
const CHALLENGE = createHash("sha256").update(VERIFIER, "ascii").digest("base64url");

function issued() {
  const idp = createMockIdp();
  const code = idp.issueCode({
    state: "state-1",
    nonce: "nonce-1",
    codeChallenge: CHALLENGE,
  });
  return { idp, code };
}

describe("mock idp", () => {
  it("exchanges a fresh code once and returns the bound nonce", () => {
    const { idp, code } = issued();

    const tokens = idp.exchangeCode({ code, codeVerifier: VERIFIER });

    expect(tokens.subject).toBe("mock-subject");
    expect(tokens.nonce).toBe("nonce-1");
    expect(idp.outstandingCodes()).toBe(0);
  });

  it("refuses a reused authorization code - the replay boundary", () => {
    const { idp, code } = issued();
    idp.exchangeCode({ code, codeVerifier: VERIFIER });

    // A captured cookie still decrypts and its state still matches; only this
    // rejection makes a replayed callback fail closed.
    expect(() => idp.exchangeCode({ code, codeVerifier: VERIFIER })).toThrow(
      /invalid_grant/,
    );
  });

  it("spends the code even when the PKCE verifier is wrong", () => {
    const { idp, code } = issued();

    expect(() => idp.exchangeCode({ code, codeVerifier: "wrong-verifier" })).toThrow(
      MockIdpError,
    );
    // Retrying with the right verifier must not resurrect the code.
    expect(() => idp.exchangeCode({ code, codeVerifier: VERIFIER })).toThrow(
      /invalid_grant/,
    );
    expect(idp.outstandingCodes()).toBe(0);
  });

  it("refuses a code that is not known at all", () => {
    const { idp } = issued();

    expect(() => idp.exchangeCode({ code: "not-a-code", codeVerifier: VERIFIER })).toThrow(
      /invalid_grant/,
    );
  });

  it("refuses an expired code", () => {
    let clock = 1_700_000_000_000;
    const idp = createMockIdp({ codeTtlSeconds: 30, now: () => clock });
    const code = idp.issueCode({
      state: "s",
      nonce: "n",
      codeChallenge: CHALLENGE,
    });
    clock += 31_000;

    expect(() => idp.exchangeCode({ code, codeVerifier: VERIFIER })).toThrow(
      /expired_token/,
    );
  });

  it("authenticates the client when credentials are supplied", () => {
    const { idp, code } = issued();

    expect(() =>
      idp.exchangeCode({ code, codeVerifier: VERIFIER, clientSecret: "wrong" }),
    ).toThrow(/invalid_client/);
    expect(() =>
      idp.exchangeCode({ code, codeVerifier: VERIFIER, clientId: "someone-else" }),
    ).toThrow(/invalid_client/);
  });
});
