import { randomBytes, timingSafeEqual } from "node:crypto";
import net from "node:net";

export interface BffConfig {
  host: string;
  port: number;
  backendApiUrl: string;
  backendServiceToken: string;
  backendSigningSecret: string;
  backendSigningKeyId: string;
  requestTimeoutMs: number;
  sessionSecret: string;
  sessionTtlSeconds: number;
  cookieSecure: boolean;
  /**
   * In-process flood backstop for the unauthenticated and session routes. Optional so a
   * caller that builds a config by hand gets `DEFAULT_RATE_LIMIT`. See `rate-limit.ts`.
   */
  rateLimit?: BffRateLimitConfig;
  /**
   * OIDC login, landed dark: absent unless every required value is configured, so the
   * routes answer 404 instead of half-working. See `oidc-routes.ts`.
   */
  oidc?: BffOidcConfig;
}

export interface BffOidcConfig {
  issuer: string;
  clientId: string;
  clientSecret: string;
  redirectUri: string;
  authorizeEndpoint: string;
  tokenEndpoint: string;
  jwksUri: string;
  scope: string;
  transactionTtlSeconds: number;
  /**
   * Dedicated key for the encrypted login transaction. Not the session secret and
   * not the client secret: the transaction carries the PKCE verifier, and rotating
   * this key should invalidate only short-lived login attempts.
   */
  transactionKey: string;
}

export interface BffRateLimitConfig {
  windowSeconds: number;
  /** Per client IP per window on the login surface, the credential-guessing route. */
  loginMax: number;
  /** Per client IP per window on `/session/me` and `/session/logout`. */
  sessionMax: number;
  /** Hard cap on tracked client keys, so memory stays bounded under a spray of sources. */
  maxKeys: number;
}

// Loose on purpose. This is a backstop in front of the backend's authoritative,
// shared limits (120 requests/60 s per IP, and login lockout), and many staff can share
// one office NAT address, so a tight ceiling here would lock legitimate users out
// before the backend's own control ever engaged.
export const DEFAULT_RATE_LIMIT: BffRateLimitConfig = {
  windowSeconds: 60,
  loginMax: 60,
  sessionMax: 600,
  maxKeys: 10_000,
};

const DEFAULT_HOST = "0.0.0.0";
const DEFAULT_PORT = 3001;
const DEFAULT_TIMEOUT_MS = 20_000;
const DEFAULT_SESSION_TTL_SECONDS = 28_800;
const DEFAULT_OIDC_TRANSACTION_TTL_SECONDS = 600;
const DEFAULT_OIDC_SCOPE = "openid email profile";
// Mirrors src/domain/password_policy.py: the relaxed path is named explicitly, and
// everything else - unset, staging, a typo - is production.
const DEVELOPMENT_ENVS = new Set(["development", "dev", "local", "test", "testing"]);
// Customer-facing profiles are production whatever the environment label says.
const STRICT_DEPLOYMENT_PROFILES = new Set(["single_tenant_saas", "saas", "control_plane"]);
const TRUTHY_VALUES = new Set(["1", "true", "yes", "on"]);

function resolveRuntimeEnvironment(env: NodeJS.ProcessEnv): string {
  const primary = String(env.OKR_ENV ?? "").trim().toLowerCase();
  const alias = String(env.OKR_RUNTIME_ENV ?? "").trim().toLowerCase();
  // Two names disagreeing is a misconfiguration, so the strict reading wins.
  if (primary && alias && primary !== alias) {
    // Fail closed only when the names disagree about what the runtime is: "test" and
    // "dev" are both development, so either is safe; development against production
    // is the pair that cannot be guessed.
    if (DEVELOPMENT_ENVS.has(primary) !== DEVELOPMENT_ENVS.has(alias)) {
      return "production";
    }
    return primary;
  }
  return (
    primary || alias || String(env.NODE_ENV ?? "").trim().toLowerCase() || "production"
  );
}

const INSECURE_BACKEND_VALUES = new Set([
  "CHANGE_ME",
  "CHANGE_ME_SIGNING_SECRET",
  "CHANGE_ME_SHARED_TOKEN",
  "your-secret-here",
  "change-me",
  "changeme",
  "replace-me",
  "replace_me",
]);

function parseBool(value: string | undefined, fallback: boolean): boolean {
  const normalized = String(value ?? "").trim().toLowerCase();
  if (!normalized) {
    return fallback;
  }
  return ["1", "true", "yes", "on"].includes(normalized);
}

function parsePositiveInt(value: string | undefined, fallback: number, key: string): number {
  if (!value || !value.trim()) {
    return fallback;
  }
  const parsed = Number.parseInt(value, 10);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    throw new Error(`Invalid ${key}: expected positive integer, received '${value}'.`);
  }
  return parsed;
}

function requireNonEmpty(value: string | undefined, key: string): string {
  const normalized = String(value ?? "").trim();
  if (!normalized) {
    throw new Error(`${key} is required for spa-bff runtime.`);
  }
  return normalized;
}

const INSECURE_SECRETS = new Set([
  "change-me",
  "CHANGE_ME",
  "CHANGE_ME_BFF_SESSION_SECRET",
  "changeme",
  "secret",
  "your-secret-here",
]);

const PRIVATE_DNS_SUFFIXES = [
  ".svc",
  ".svc.cluster.local",
  ".cluster.local",
  ".local",
  ".internal",
  ".intranet",
  ".lan",
  ".home",
];

export function isProductionRuntime(env: NodeJS.ProcessEnv): boolean {
  const profile = String(env.OKR_DEPLOYMENT_PROFILE ?? "").trim().toLowerCase();
  if (STRICT_DEPLOYMENT_PROFILES.has(profile)) {
    return true;
  }
  if (TRUTHY_VALUES.has(String(env.OKR_SAAS_MODE ?? "").trim().toLowerCase())) {
    return true;
  }
  return !DEVELOPMENT_ENVS.has(resolveRuntimeEnvironment(env));
}

function _looksLikePlaceholder(value: string): boolean {
  const raw = String(value || "").trim();
  if (!raw) {
    return true;
  }
  if (raw.startsWith("<") && raw.endsWith(">")) {
    return true;
  }
  const lowered = raw.toLowerCase();
  for (const token of INSECURE_BACKEND_VALUES) {
    const normalizedToken = String(token).trim().toLowerCase();
    if (!normalizedToken) {
      continue;
    }
    if (lowered === normalizedToken || lowered.startsWith(`${normalizedToken}_`)) {
      return true;
    }
  }
  return false;
}

function _isPrivateBackendHost(hostname: string): boolean {
  const lowered = String(hostname).trim().toLowerCase();
  if (!lowered) {
    return false;
  }

  const ipType = net.isIP(lowered);
  if (ipType === 4) {
    const octets = lowered.split(".").map(Number);
    const [first, second] = octets;
    if (
      first === 10 ||
      (first === 172 && second >= 16 && second <= 31) ||
      (first === 192 && second === 168) ||
      (first === 169 && second === 254)
    ) {
      return true;
    }
    return false;
  }
  if (ipType === 6) {
    return lowered.startsWith("fd") || lowered.startsWith("fe80");
  }

  if (["127.0.0.1", "::1", "localhost"].includes(lowered)) {
    return false;
  }

  if (
    lowered === "backend-api" ||
    lowered === "backend" ||
    lowered === "backend-service" ||
    lowered === "okr-backend-api"
  ) {
    return true;
  }

  if (lowered.includes("backend-api") && lowered.endsWith(".svc")) {
    return true;
  }
  if (lowered.endsWith(".svc") || PRIVATE_DNS_SUFFIXES.some((suffix) => lowered.endsWith(suffix))) {
    return true;
  }

  return false;
}

function _validatePrivateBackendApiUrl(raw: string): string {
  const candidate = String(raw).trim();
  const parsed = new URL(candidate);
  const hostname = String(parsed.hostname || "").trim().toLowerCase();
  if (!_isPrivateBackendHost(hostname)) {
    throw new Error(
      "OKR_BACKEND_API_URL must target a private backend host in production.",
    );
  }
  return candidate;
}

function requireSessionSecret(env: NodeJS.ProcessEnv): string {
  const secret = String(env.BFF_SESSION_SECRET ?? "").trim();
  // Same question as everywhere else: only an explicit development name may relax.
  const isDevelopment = !isProductionRuntime(env);
  if (!secret) {
    if (isDevelopment) {
      return randomBytes(32).toString("hex");
    }
    throw new Error("BFF_SESSION_SECRET is required for non-development spa-bff runtime.");
  }

  if (INSECURE_SECRETS.has(secret)) {
    throw new Error(
      `BFF_SESSION_SECRET is set to an insecure default value ("${secret}"). ` +
      `Generate a strong random secret: openssl rand -hex 32`,
    );
  }

  if (secret.length < 32) {
    throw new Error(
      "BFF_SESSION_SECRET must be at least 32 characters. " +
      "Generate one: openssl rand -hex 32",
    );
  }

  return secret;
}

function validateProductionConfig(config: BffConfig, env: NodeJS.ProcessEnv): void {
  if (!isProductionRuntime(env)) {
    return;
  }

  _validatePrivateBackendApiUrl(config.backendApiUrl);

  if (_looksLikePlaceholder(config.backendServiceToken)) {
    throw new Error(
      "OKR_BACKEND_SERVICE_TOKEN must be set to a strong non-placeholder value in production.",
    );
  }
  if (config.backendServiceToken.length < 24) {
    throw new Error(
      "OKR_BACKEND_SERVICE_TOKEN must be at least 24 characters in production.",
    );
  }

  if (_looksLikePlaceholder(config.backendSigningSecret)) {
    throw new Error(
      "OKR_BACKEND_SIGNING_SECRET must be set to a strong non-placeholder value in production.",
    );
  }
  if (config.backendSigningSecret.length < 32) {
    throw new Error(
      "OKR_BACKEND_SIGNING_SECRET must be at least 32 characters in production.",
    );
  }

  // The service token is sent as a header on every request; the signing secret must
  // never leave the two services. One value for both lets anyone who observes the
  // header forge signatures.
  if (secretsAreEqual(config.backendServiceToken, config.backendSigningSecret)) {
    throw new Error(
      "OKR_BACKEND_SIGNING_SECRET must differ from OKR_BACKEND_SERVICE_TOKEN in production.",
    );
  }

  if (!config.cookieSecure) {
    throw new Error(
      "BFF_COOKIE_SECURE must be true in production to protect session cookies.",
    );
  }
}

function secretsAreEqual(a: string, b: string): boolean {
  const left = Buffer.from(a, "utf-8");
  const right = Buffer.from(b, "utf-8");
  return left.length === right.length && timingSafeEqual(left, right);
}

function normalizeBackendUrl(raw: string): string {
  const candidate = String(raw).trim();
  let parsed: URL;
  try {
    parsed = new URL(candidate);
  } catch {
    throw new Error(`Invalid OKR_BACKEND_API_URL: '${raw}'.`);
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error(
      `Invalid OKR_BACKEND_API_URL protocol '${parsed.protocol}'. Use http:// or https://.`,
    );
  }

  parsed.pathname = "";
  parsed.search = "";
  parsed.hash = "";
  const normalized = parsed.toString().replace(/\/$/, "");
  if (!normalized) {
    throw new Error("OKR_BACKEND_API_URL resolved to an empty value.");
  }
  return normalized;
}

/**
 * OIDC settings, all-or-nothing.
 *
 * A partially configured deployment is a startup error rather than a route that
 * half-works: an authorize endpoint without a verifier would expose a login that
 * cannot check the token it receives, which is the failure mode this slice exists
 * to prevent. With nothing configured the routes stay 404 and OIDC is simply off.
 */
export function readOidcConfig(
  env: NodeJS.ProcessEnv = process.env,
): BffOidcConfig | undefined {
  const issuer = String(env.OKR_OIDC_ISSUER ?? "").trim();
  const clientId = String(env.OKR_OIDC_CLIENT_ID ?? "").trim();
  const clientSecret = String(env.OKR_OIDC_CLIENT_SECRET ?? "").trim();
  const redirectUri = String(env.OKR_OIDC_REDIRECT_URI ?? "").trim();
  const authorizeEndpoint = String(env.OKR_OIDC_AUTHORIZE_ENDPOINT ?? "").trim();
  const tokenEndpoint = String(env.OKR_OIDC_TOKEN_ENDPOINT ?? "").trim();
  const jwksUri = String(env.OKR_OIDC_JWKS_URI ?? "").trim();
  const transactionKey = String(env.OKR_OIDC_TRANSACTION_KEY ?? "").trim();

  const required = {
    issuer,
    clientId,
    clientSecret,
    redirectUri,
    authorizeEndpoint,
    tokenEndpoint,
    jwksUri,
    transactionKey,
  };
  const configured = Object.values(required).filter(Boolean).length;
  if (configured === 0) {
    return undefined;
  }
  const missing = Object.entries(required)
    .filter(([, value]) => !value)
    .map(([key]) => `OKR_OIDC_${key.replace(/[A-Z]/g, (char) => `_${char}`).toUpperCase()}`);
  if (missing.length > 0) {
    throw new Error(
      `OIDC is partially configured; missing ${missing.join(", ")}. ` +
        "Set every OKR_OIDC_* value or none of them.",
    );
  }

  return {
    issuer,
    clientId,
    clientSecret,
    redirectUri,
    authorizeEndpoint,
    tokenEndpoint,
    jwksUri,
    scope: String(env.OKR_OIDC_SCOPE ?? DEFAULT_OIDC_SCOPE).trim() || DEFAULT_OIDC_SCOPE,
    transactionTtlSeconds: parsePositiveInt(
      env.OKR_OIDC_TRANSACTION_TTL_SECONDS,
      DEFAULT_OIDC_TRANSACTION_TTL_SECONDS,
      "OKR_OIDC_TRANSACTION_TTL_SECONDS",
    ),
    transactionKey,
  };
}

export function readConfig(env: NodeJS.ProcessEnv = process.env): BffConfig {
  const backendApiUrl = normalizeBackendUrl(requireNonEmpty(env.OKR_BACKEND_API_URL, "OKR_BACKEND_API_URL"));
  const backendServiceToken = requireNonEmpty(
    env.OKR_BACKEND_SERVICE_TOKEN,
    "OKR_BACKEND_SERVICE_TOKEN",
  );

  const sessionSecret = requireSessionSecret(env);
  const sessionTtlSeconds = parsePositiveInt(
    env.BFF_SESSION_TTL_SECONDS,
    DEFAULT_SESSION_TTL_SECONDS,
    "BFF_SESSION_TTL_SECONDS",
  );
  const cookieSecure = parseBool(env.BFF_COOKIE_SECURE, isProductionRuntime(env));

  const config: BffConfig = {
    host: String(env.BFF_HOST ?? DEFAULT_HOST).trim() || DEFAULT_HOST,
    port: parsePositiveInt(env.BFF_PORT, DEFAULT_PORT, "BFF_PORT"),
    backendApiUrl,
    backendServiceToken,
    backendSigningSecret: String(env.OKR_BACKEND_SIGNING_SECRET ?? "").trim(),
    backendSigningKeyId: String(env.OKR_BACKEND_SIGNING_KEY_ID ?? "").trim(),
    requestTimeoutMs: parsePositiveInt(env.BFF_REQUEST_TIMEOUT_MS, DEFAULT_TIMEOUT_MS, "BFF_REQUEST_TIMEOUT_MS"),
    sessionSecret,
    sessionTtlSeconds,
    cookieSecure,
    rateLimit: {
      windowSeconds: parsePositiveInt(
        env.BFF_RATE_LIMIT_WINDOW_SECONDS,
        DEFAULT_RATE_LIMIT.windowSeconds,
        "BFF_RATE_LIMIT_WINDOW_SECONDS",
      ),
      loginMax: parsePositiveInt(
        env.BFF_RATE_LIMIT_LOGIN_MAX,
        DEFAULT_RATE_LIMIT.loginMax,
        "BFF_RATE_LIMIT_LOGIN_MAX",
      ),
      sessionMax: parsePositiveInt(
        env.BFF_RATE_LIMIT_SESSION_MAX,
        DEFAULT_RATE_LIMIT.sessionMax,
        "BFF_RATE_LIMIT_SESSION_MAX",
      ),
      maxKeys: parsePositiveInt(
        env.BFF_RATE_LIMIT_MAX_KEYS,
        DEFAULT_RATE_LIMIT.maxKeys,
        "BFF_RATE_LIMIT_MAX_KEYS",
      ),
    },
    oidc: readOidcConfig(env),
  };

  validateProductionConfig(config, env);
  return config;
}
