import type { FastifyInstance } from "fastify";

import type { BackendLoginResponse, BackendSessionResponse } from "./backend-schema.js";
import type { BffConfig } from "./config.js";
import {
  buildBackendErrorEnvelope,
  buildBffLogPayload,
  buildErrorEnvelope,
  readCorrelationId,
  readRequestId,
  RESPONSE_HEADER_BLOCKLIST,
} from "./http.js";
import { proxyToBackend } from "./proxy.js";
import { readSessionCredentialFromRequest } from "./request-auth.js";
import {
  clearCsrfCookie,
  clearSessionCookie,
  createSessionCredential,
  generateCsrfToken,
  issueCsrfCookie,
  issueSessionCookie,
  normalizeSessionUser,
  type SessionCredential,
  type SessionUser,
} from "./session.js";
import { registerBackendSession, revokeBackendSession } from "./session-registry.js";
import { buildBackendSecurityHeaders } from "./signing.js";

async function fetchFreshSessionUser(
  config: BffConfig,
  credential: SessionCredential,
  fetchFn: typeof fetch = globalThis.fetch,
): Promise<SessionUser> {
  const sessionUser = credential.user;
  const headers: Record<string, string> = {
    "x-okr-actor": sessionUser.username,
    "x-okr-session-id": credential.sessionId,
    "x-okr-session-actor": String(sessionUser.id),
    "x-okr-service-token": config.backendServiceToken,
  };
  if (Number.isSafeInteger(sessionUser.token_version) && (sessionUser.token_version ?? 0) > 0) {
    headers["x-okr-token-version"] = String(sessionUser.token_version);
  }
  // The backend enforces HMAC request signing in production; this direct call
  // bypasses proxyToBackend, so sign it here as well.
  Object.assign(
    headers,
    buildBackendSecurityHeaders({
      method: "GET",
      path: "/v1/auth/me",
      serviceToken: config.backendServiceToken,
      signingSecret: config.backendSigningSecret,
      signingKeyId: config.backendSigningKeyId,
      bodyBytes: null,
      sessionId: credential.sessionId,
      sessionActor: String(sessionUser.id),
    }),
  );
  const response = await fetchFn(`${config.backendApiUrl}/v1/auth/me`, {
    method: "GET",
    headers,
    // Session validation hits Supabase (multi-round-trip scope resolution);
    // give it the full proxy budget rather than a tight 5s cap.
    signal: AbortSignal.timeout(config.requestTimeoutMs),
  });
  if (!response.ok) {
    throw new BackendSessionValidationError(response.status);
  }
  const data = (await response.json()) as BackendSessionResponse;
  const user = normalizeSessionUser(data);
  if (!user) {
    throw new Error("Backend returned invalid user data.");
  }
  return user;
}

class BackendSessionValidationError extends Error {
  constructor(readonly statusCode: number) {
    super(`Backend session validation failed: ${statusCode}`);
    this.name = "BackendSessionValidationError";
  }
}

export function registerAuthRoutes(
  app: FastifyInstance,
  config: BffConfig,
  deps?: { fetchFn?: typeof fetch },
): void {
  app.post("/session/login", async (request, reply) => {
    const requestId = readRequestId(request.headers);
    try {
      const result = await proxyToBackend(
        config,
        {
          method: "POST",
          path: "/v1/auth/login",
          queryString: "",
          body: request.body,
          actor: null,
          incomingHeaders: request.headers,
        },
        deps,
      );
      if (result.status < 200 || result.status >= 300) {
        for (const [headerName, headerValue] of result.headers.entries()) {
          if (RESPONSE_HEADER_BLOCKLIST.has(headerName.toLowerCase())) {
            continue;
          }
          reply.header(headerName, headerValue);
        }
        reply.code(result.status);
        if (result.body.length === 0) {
          return reply.send(
            buildBackendErrorEnvelope(result.status, Buffer.alloc(0), requestId),
          );
        }
        if (result.status >= 400) {
          return reply.send(buildBackendErrorEnvelope(result.status, result.body, requestId));
        }
        return reply.send(result.body);
      }

      let payload: unknown;
      try {
        payload = JSON.parse(result.body.toString("utf-8"));
      } catch {
        return reply.code(502).send(
          buildErrorEnvelope(
            "BACKEND_RESPONSE_PARSE_ERROR",
            "Backend login response could not be parsed.",
            requestId,
          ),
        );
      }

      const payloadRecord =
        payload && typeof payload === "object"
          ? (payload as BackendLoginResponse)
          : ({} as BackendLoginResponse);
      const loginSuccess = Boolean(payloadRecord.success);
      const user = normalizeSessionUser(payloadRecord.user);
      if (!loginSuccess || !user) {
        const detail = String(payloadRecord.detail ?? "").trim();
        const errorCode = String(payloadRecord.error_code ?? "").trim();
        const message =
          detail ||
          (errorCode ? `Login failed: ${errorCode}` : "Invalid username or password.");
        return reply.code(401).send({
          ...buildErrorEnvelope(
            errorCode || "INVALID_CREDENTIALS",
            message,
            requestId,
            { success: false, error_code: errorCode || "INVALID_CREDENTIALS", detail: message },
          ),
        });
      }

      const credential = createSessionCredential({
        user,
        secret: config.sessionSecret,
        ttlSeconds: config.sessionTtlSeconds,
      });
      try {
        await registerBackendSession(
          config,
          {
            sessionId: credential.sessionId,
            actorId: user.id,
            expiresAtEpochSeconds: credential.expiresAtEpochSeconds,
          },
          deps?.fetchFn,
        );
      } catch {
        app.log.warn(
          buildBffLogPayload("bff_session_registration_failed", request, 503, {
            request_id: requestId,
            error_code: "SESSION_REGISTRY_UNAVAILABLE",
          }),
        );
        return reply.code(503).send(
          buildErrorEnvelope(
            "SESSION_REGISTRY_UNAVAILABLE",
            "Cannot establish a session right now. Try again shortly.",
            requestId,
          ),
        );
      }
      const csrfToken = generateCsrfToken();
      reply.header("set-cookie", [
        issueSessionCookie({
          token: credential.token,
          ttlSeconds: config.sessionTtlSeconds,
          secure: config.cookieSecure,
        }),
        issueCsrfCookie({
          token: csrfToken,
          ttlSeconds: config.sessionTtlSeconds,
          secure: config.cookieSecure,
        }),
      ]);

      reply.code(200);
      return reply.send({
        ...(payload as BackendLoginResponse),
        user,
      });
    } catch (error) {
      const requestId = readRequestId(request.headers);
      const correlationId = readCorrelationId(request.headers);
      app.log.error(
        buildBffLogPayload("bff_session_login_error", request, 502, {
          request_id: requestId,
          correlation_id: correlationId,
          error_code: "BACKEND_PROXY_ERROR",
          error_type: error instanceof Error ? error.name : "Error",
        }),
      );
      return reply.code(502).send(
        buildErrorEnvelope(
          "BACKEND_PROXY_ERROR",
          "Session login request failed.",
          readRequestId(request.headers),
        ),
      );
    }
  });

  app.get("/session/me", async (request, reply) => {
    const credential = readSessionCredentialFromRequest(config, request.headers);
    const requestId = readRequestId(request.headers);
    if (!credential) {
      return reply.code(401).send({
        ...buildErrorEnvelope("MISSING_SESSION", "Missing or invalid session.", requestId),
      });
    }
    try {
      const freshUser = await fetchFreshSessionUser(
        config,
        credential,
        deps?.fetchFn,
      );
      return reply.send({ user: freshUser });
    } catch (error) {
      // Fail closed when the backend cannot confirm the session. Only explicit
      // authentication rejections invalidate the browser session; throttling,
      // server errors, and transport failures must not clear a still-valid cookie.
      const isAuthRejection =
        error instanceof BackendSessionValidationError &&
        (error.statusCode === 401 || error.statusCode === 403);
      app.log.warn(
        buildBffLogPayload("bff_session_validation_failed", request, isAuthRejection ? 401 : 503, {
          request_id: requestId,
          error_code: isAuthRejection ? "SESSION_REVOKED" : "BACKEND_UNAVAILABLE",
          error_type: error instanceof Error ? error.name : "Error",
        }),
      );
      if (isAuthRejection) {
        // Session was explicitly rejected by the backend: clear cookies so the
        // revoked session disappears from the browser.
        reply.header("set-cookie", [
          clearSessionCookie({ secure: config.cookieSecure }),
          clearCsrfCookie({ secure: config.cookieSecure }),
        ]);
        return reply.code(401).send({
          ...buildErrorEnvelope(
            "SESSION_REVOKED",
            "Session is no longer valid. Please sign in again.",
            requestId,
          ),
        });
      }
      // Backend unreachable (not a rejection): fail closed as well, but keep
      // cookies so the user can resume when the backend returns.
      return reply.code(503).send({
        ...buildErrorEnvelope(
          "BACKEND_UNAVAILABLE",
          "Cannot verify session right now. Try again shortly.",
          requestId,
        ),
      });
    }
  });

  app.post("/session/logout", async (request, reply) => {
    const credential = readSessionCredentialFromRequest(config, request.headers);
    if (credential) {
      try {
        await revokeBackendSession(config, credential.sessionId, deps?.fetchFn);
      } catch {
        const requestId = readRequestId(request.headers);
        app.log.warn(
          buildBffLogPayload("bff_session_revocation_failed", request, 503, {
            request_id: requestId,
            error_code: "SESSION_REGISTRY_UNAVAILABLE",
          }),
        );
        return reply.code(503).send(
          buildErrorEnvelope(
            "SESSION_REGISTRY_UNAVAILABLE",
            "Cannot confirm logout right now. Retry shortly.",
            requestId,
          ),
        );
      }
    }
    reply.header("set-cookie", [
      clearSessionCookie({ secure: config.cookieSecure }),
      clearCsrfCookie({ secure: config.cookieSecure }),
    ]);
    return reply.send({ success: true });
  });
}
