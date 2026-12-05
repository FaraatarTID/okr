import { describe, expect, it } from "vitest";

import { readConfig, readOidcConfig } from "../src/config.js";

const COMPLETE_OIDC = {
  OKR_OIDC_ISSUER: "https://idp.example.com/realms/okr",
  OKR_OIDC_CLIENT_ID: "okr-bff",
  OKR_OIDC_CLIENT_SECRET: "client-secret-value",
  OKR_OIDC_REDIRECT_URI: "https://app.example.com/session/oidc/callback",
  OKR_OIDC_AUTHORIZE_ENDPOINT: "https://idp.example.com/realms/okr/protocol/openid-connect/auth",
  OKR_OIDC_TOKEN_ENDPOINT: "https://idp.example.com/realms/okr/protocol/openid-connect/token",
  OKR_OIDC_JWKS_URI: "https://idp.example.com/realms/okr/protocol/openid-connect/certs",
  OKR_OIDC_TRANSACTION_KEY: "a-dedicated-transaction-encryption-key",
};

describe("oidc config", () => {
  it("is absent, so the routes stay dark, when nothing is configured", () => {
    expect(readOidcConfig({})).toBeUndefined();
  });

  it("parses a complete configuration with documented defaults", () => {
    const oidc = readOidcConfig({ ...COMPLETE_OIDC });

    expect(oidc).toBeDefined();
    expect(oidc?.issuer).toBe(COMPLETE_OIDC.OKR_OIDC_ISSUER);
    expect(oidc?.scope).toBe("openid email profile");
    expect(oidc?.transactionTtlSeconds).toBe(600);
  });

  it("refuses a partial configuration and names what is missing", () => {
    const partial: Record<string, string> = { ...COMPLETE_OIDC };
    delete partial.OKR_OIDC_TOKEN_ENDPOINT;

    expect(() => readOidcConfig(partial)).toThrow(/OKR_OIDC_TOKEN_ENDPOINT/);
  });

  it("treats a blank value as missing rather than configured", () => {
    expect(() =>
      readOidcConfig({ ...COMPLETE_OIDC, OKR_OIDC_CLIENT_SECRET: "   " }),
    ).toThrow(/OKR_OIDC_CLIENT_SECRET/);
  });

  it("surfaces through readConfig so the server can decide to register the routes", () => {
    const config = readConfig({
      OKR_BACKEND_API_URL: "http://backend-api:8100",
      OKR_ENV: "development",
      OKR_BACKEND_SERVICE_TOKEN: "svc-token",
      BFF_SESSION_SECRET: "a-very-secure-session-secret-that-is-at-least-32-chars",
      ...COMPLETE_OIDC,
    });

    expect(config.oidc?.clientId).toBe("okr-bff");
  });

  it("leaves oidc unset for a password-only deployment", () => {
    const config = readConfig({
      OKR_BACKEND_API_URL: "http://backend-api:8100",
      OKR_ENV: "development",
      OKR_BACKEND_SERVICE_TOKEN: "svc-token",
      BFF_SESSION_SECRET: "a-very-secure-session-secret-that-is-at-least-32-chars",
    });

    expect(config.oidc).toBeUndefined();
  });
});
