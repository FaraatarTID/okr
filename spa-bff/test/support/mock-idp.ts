/**
 * A mock OpenID Provider with the property the replay test depends on.
 *
 * The replay boundary is the authorization code, not the transaction cookie: a
 * captured cookie decrypts fine and its state still matches, so the only thing
 * that refuses a second attempt is the IdP rejecting a reused code. A mock that
 * hands out reusable codes would make the replay test pass for the wrong reason,
 * so single-use enforcement lives here, in the fake, and is tested directly.
 *
 * Scope: code lifetime, PKCE, nonce and client authentication. The ID token
 * itself is a JWT the verifier will check, so the signing half lands with the
 * verifier wiring rather than being simulated here.
 */

import { createHash, randomBytes, timingSafeEqual } from "node:crypto";

export type MockIdpErrorCode =
  | "invalid_grant"
  | "invalid_request"
  | "invalid_client"
  | "expired_token";

export class MockIdpError extends Error {
  constructor(readonly code: MockIdpErrorCode) {
    super(code);
    this.name = "MockIdpError";
  }
}

export interface IssueCodeInput {
  state: string;
  nonce: string;
  codeChallenge: string;
  subject?: string;
}

export interface ExchangeCodeInput {
  code: string;
  codeVerifier: string;
  clientId?: string;
  clientSecret?: string;
  redirectUri?: string;
}

export interface IssuedTokens {
  subject: string;
  nonce: string;
}

interface StoredCode {
  nonce: string;
  codeChallenge: string;
  subject: string;
  expiresAt: number;
}

export interface MockIdp {
  readonly issuer: string;
  issueCode(input: IssueCodeInput): string;
  exchangeCode(input: ExchangeCodeInput): IssuedTokens;
  /** Codes still waiting to be exchanged, for assertions about consumption. */
  outstandingCodes(): number;
}

function s256(verifier: string): string {
  return createHash("sha256").update(verifier, "ascii").digest("base64url");
}

function constantTimeEqual(left: string, right: string): boolean {
  const a = Buffer.from(left, "utf-8");
  const b = Buffer.from(right, "utf-8");
  return a.length === b.length && timingSafeEqual(a, b);
}

export function createMockIdp(
  options: {
    issuer?: string;
    clientId?: string;
    clientSecret?: string;
    codeTtlSeconds?: number;
    now?: () => number;
  } = {},
): MockIdp {
  const issuer = options.issuer ?? "https://idp.example.com/realms/mock";
  const clientId = options.clientId ?? "okr-bff";
  const clientSecret = options.clientSecret ?? "mock-client-secret";
  const codeTtlSeconds = options.codeTtlSeconds ?? 60;
  const now = options.now ?? (() => Date.now());
  const codes = new Map<string, StoredCode>();

  return {
    issuer,

    issueCode(input) {
      if (!input.state || !input.nonce || !input.codeChallenge) {
        throw new MockIdpError("invalid_request");
      }
      const code = randomBytes(24).toString("base64url");
      codes.set(code, {
        nonce: input.nonce,
        codeChallenge: input.codeChallenge,
        subject: input.subject ?? "mock-subject",
        expiresAt: now() + codeTtlSeconds * 1000,
      });
      return code;
    },

    exchangeCode(input) {
      if (input.clientId !== undefined && input.clientId !== clientId) {
        throw new MockIdpError("invalid_client");
      }
      if (input.clientSecret !== undefined && !constantTimeEqual(input.clientSecret, clientSecret)) {
        throw new MockIdpError("invalid_client");
      }
      const stored = codes.get(input.code);
      // Unknown, already redeemed and expired are one answer on purpose: an IdP
      // does not tell a caller which of those it got wrong.
      if (!stored) {
        throw new MockIdpError("invalid_grant");
      }
      // Redeem before validating: a code that failed PKCE is still spent, so a
      // second attempt cannot retry with a corrected verifier.
      codes.delete(input.code);
      if (stored.expiresAt <= now()) {
        throw new MockIdpError("expired_token");
      }
      if (!constantTimeEqual(s256(input.codeVerifier), stored.codeChallenge)) {
        throw new MockIdpError("invalid_grant");
      }
      return { subject: stored.subject, nonce: stored.nonce };
    },

    outstandingCodes() {
      return codes.size;
    },
  };
}
