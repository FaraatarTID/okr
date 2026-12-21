import type { FastifyInstance, FastifyReply, FastifyRequest } from "fastify";

import {
  isAllowlistedRoute,
  normalizeBackendPath,
  requiresActorHeader,
  resolveAllowlistedOperation,
} from "./allowlist.js";
import {
  DB_RESTORE_BODY_LIMIT_BYTES,
  DB_RESTORE_WILDCARD_PATH,
} from "./body-limits.js";
import type { BffConfig } from "./config.js";
import {
  appendUpstreamServerTiming,
  buildBackendErrorEnvelope,
  buildBffLogPayload,
  buildErrorEnvelope,
  firstHeaderValue,
  readCorrelationId,
  readRequestId,
  RESPONSE_HEADER_BLOCKLIST,
} from "./http.js";
import { proxyToBackend } from "./proxy.js";
import { readSessionCredentialFromRequest } from "./request-auth.js";
import {
  validateCsrfToken,
  type SessionCredential,
  type SessionUser,
} from "./session.js";

type WildcardParams = { "*": string };

export function registerProxyRoutes(
  app: FastifyInstance,
  config: BffConfig,
  deps?: { fetchFn?: typeof fetch },
): void {
  // The proxy handler is shared by the wildcard route and the dedicated restore route,
  // so it takes the wildcard path as a parameter instead of reading `params["*"]`: a
  // route with no wildcard segment has no such param.
  const handleBackendProxy = async (
    request: FastifyRequest,
    reply: FastifyReply,
    rawWildcardPath: string,
  ) => {
      const backendPath = normalizeBackendPath(rawWildcardPath);
      if (!backendPath) {
        return reply.code(400).send(
          buildErrorEnvelope("INVALID_BACKEND_PATH", "Invalid backend path.", readRequestId(request.headers)),
        );
      }

      if (!isAllowlistedRoute(request.method, backendPath)) {
        return reply.code(403).send(
          buildErrorEnvelope(
            "ROUTE_NOT_ALLOWLISTED",
            "Route not allowlisted by spa-bff policy.",
            readRequestId(request.headers),
          ),
        );
      }
      const operationId = resolveAllowlistedOperation(request.method, backendPath);
      if (!operationId) {
        return reply.code(500).send(
          buildErrorEnvelope("OPENAPI_OPERATION_MISSING", "Allowlisted route lacks an OpenAPI operation mapping.", readRequestId(request.headers)),
        );
      }

      const actorRequired = requiresActorHeader(request.method, backendPath);
      let actor: string | null = null;
      let sessionUser: SessionUser | null = null;
      let sessionCredential: SessionCredential | null = null;
      const isReadRoute = backendPath.startsWith("/v1/read/");
      if (actorRequired) {
        sessionCredential = readSessionCredentialFromRequest(config, request.headers);
        if (!sessionCredential) {
          return reply.code(401).send({
            ...buildErrorEnvelope(
              "MISSING_SESSION",
              "Missing or invalid session for actor-scoped route.",
              readRequestId(request.headers),
            ),
          });
        }
        sessionUser = sessionCredential.user;
        if (!Number.isSafeInteger(sessionUser.token_version) || (sessionUser.token_version ?? 0) <= 0) {
          return reply.code(401).send(buildErrorEnvelope(
            "INVALID_TOKEN_VERSION",
            "Session must be renewed before accessing this operation.",
            readRequestId(request.headers),
          ));
        }
        actor = sessionUser.username;

        // CSRF protection: validate double-submit cookie on state-changing requests.
        // Read routes are intentionally POST-based but non-mutating and do not
        // require CSRF in this API contract.
        const isStateChanging =
          ["POST", "PATCH", "PUT", "DELETE"].includes(request.method) &&
          !isReadRoute;
        if (isStateChanging) {
          const csrfValid = validateCsrfToken({
            cookieHeader: firstHeaderValue(request.headers.cookie),
            headerValue: request.headers["x-xsrf-token"],
          });
          if (!csrfValid) {
            return reply.code(403).send({
              ...buildErrorEnvelope(
                "INVALID_CSRF_TOKEN",
                "CSRF token validation failed. Include X-XSRF-TOKEN header matching the okr_csrf_token cookie.",
                readRequestId(request.headers),
              ),
            });
          }
        }
      }

    if (actorRequired) {
        const attemptedActor = firstHeaderValue(request.headers["x-okr-actor"]);
        if (attemptedActor && actor && attemptedActor !== actor) {
          app.log.warn(
            buildBffLogPayload("bff_actor_header_rewrite", request, 403, {
              attempted_actor: attemptedActor,
              session_actor: actor,
              path: backendPath,
            }),
          );
          return reply.code(403).send({
            ...buildErrorEnvelope(
              "INVALID_ACTOR_HEADER",
              "Client-supplied X-OKR-Actor header does not match the authenticated session actor.",
              readRequestId(request.headers),
            ),
          });
        }
      }

      const queryIndex = request.url.indexOf("?");
      const queryString = queryIndex >= 0 ? request.url.slice(queryIndex) : "";

      try {
        const sessionRoleHeaders: Record<string, string> = {};
        if (sessionUser?.role) {
          sessionRoleHeaders["x-okr-role"] = sessionUser.role;
        }
        if (sessionUser?.roles && sessionUser.roles.length > 0) {
          sessionRoleHeaders["x-okr-roles"] = sessionUser.roles.join(",");
        }

        const result = await proxyToBackend(
          config,
          {
            method: request.method,
            path: backendPath,
            queryString,
            body: request.body,
            actor,
            tokenVersion: sessionUser?.token_version,
            sessionId: sessionCredential?.sessionId,
            sessionActor: sessionCredential ? String(sessionUser?.id) : undefined,
            incomingHeaders: { ...request.headers, ...sessionRoleHeaders },
          },
          deps,
        );

        for (const [headerName, headerValue] of result.headers.entries()) {
          if (RESPONSE_HEADER_BLOCKLIST.has(headerName.toLowerCase())) {
            continue;
          }
          reply.header(headerName, headerValue);
        }
        appendUpstreamServerTiming(reply, result, request.method, request.url);

        reply.code(result.status);
        if (result.body.length === 0) {
          if (result.status >= 400) {
            return reply.send(
              buildBackendErrorEnvelope(result.status, Buffer.alloc(0), readRequestId(request.headers)),
            );
          }
          return reply.send();
        }
        if (result.status >= 400) {
          return reply.send(
            buildBackendErrorEnvelope(result.status, result.body, readRequestId(request.headers)),
          );
        }
        return reply.send(result.body);
    } catch (error) {
      const requestId = readRequestId(request.headers);
      const correlationId = readCorrelationId(request.headers);
      app.log.error(
        buildBffLogPayload("bff_backend_proxy_error", request, 502, {
          request_id: requestId,
          correlation_id: correlationId,
          error_code: "BACKEND_PROXY_ERROR",
          error_type: error instanceof Error ? error.name : "Error",
          path: backendPath,
        }),
      );
      return reply.code(502).send({
        ...buildErrorEnvelope(
          "BACKEND_PROXY_ERROR",
            "Backend proxy request failed.",
            readRequestId(request.headers),
          ),
        });
      }
  };

  app.route<{ Params: WildcardParams }>({
    method: ["GET", "POST", "PATCH", "PUT", "DELETE"],
    url: "/api/backend/*",
    handler: (request, reply) => handleBackendProxy(request, reply, request.params["*"]),
  });

  // The one route that carries a whole backup. A static route wins over the wildcard
  // above, and `bodyLimit` here raises the ceiling for this path only.
  app.route({
    method: "POST",
    url: `/api/backend/${DB_RESTORE_WILDCARD_PATH}`,
    bodyLimit: DB_RESTORE_BODY_LIMIT_BYTES,
    // Fastify buffers the body before the handler runs, so a 50 MiB ceiling would let a
    // caller with no session make this process hold 50 MiB per request. `onRequest` runs
    // before the body is read, so refuse anyone who could not succeed here: no valid
    // signed session, not an admin, or no CSRF pair. These are cheap header and cookie
    // checks. The backend still resolves the admin scope from fresh state, and the
    // handler still runs the full checks; this only decides whether the body is worth
    // reading. A refusal leaves the body unread, and Node discards it without buffering.
    onRequest: async (request, reply) => {
      const requestId = readRequestId(request.headers);
      const credential = readSessionCredentialFromRequest(config, request.headers);
      if (!credential) {
        return reply.code(401).send(
          buildErrorEnvelope("MISSING_SESSION", "Missing or invalid session for actor-scoped route.", requestId),
        );
      }
      if (String(credential.user.role ?? "").trim().toLowerCase() !== "admin") {
        return reply.code(403).send(
          buildErrorEnvelope("ADMIN_REQUIRED", "Admin privileges required.", requestId),
        );
      }
      const csrfValid = validateCsrfToken({
        cookieHeader: firstHeaderValue(request.headers.cookie),
        headerValue: request.headers["x-xsrf-token"],
      });
      if (!csrfValid) {
        return reply.code(403).send(
          buildErrorEnvelope(
            "INVALID_CSRF_TOKEN",
            "CSRF token validation failed. Include X-XSRF-TOKEN header matching the okr_csrf_token cookie.",
            requestId,
          ),
        );
      }
    },
    handler: (request, reply) => handleBackendProxy(request, reply, DB_RESTORE_WILDCARD_PATH),
  });
}
