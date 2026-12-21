import type { FastifyInstance } from "fastify";

import { DEFAULT_RATE_LIMIT, type BffConfig } from "./config.js";
import {
  buildBffLogPayload,
  buildErrorEnvelope,
  firstHeaderValue,
  readCorrelationId,
  readRequestId,
  type BffRequestState,
} from "./http.js";
import {
  FixedWindowLimiter,
  classifyRateLimitBucket,
  resolveRateLimitKey,
} from "./rate-limit.js";

export function registerMiddleware(app: FastifyInstance, config: BffConfig): void {
  // Security headers on every response
  app.addHook("onSend", async (_request, reply) => {
    reply.header("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload");
    reply.header("X-Frame-Options", "DENY");
    reply.header("X-Content-Type-Options", "nosniff");
    reply.header("Referrer-Policy", "strict-origin-when-cross-origin");
    reply.header("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  });

  app.addHook("onRequest", async (request) => {
    const state = request as BffRequestState & typeof request;
    state._okrStartTs = Date.now();
    state._okrRequestId = readRequestId(request.headers);
    state._okrCorrelationId = firstHeaderValue(request.headers["x-correlation-id"])
      || firstHeaderValue(request.headers["x-okr-correlation-id"])
      || state._okrRequestId;
  });

  // Coarse flood backstop; see rate-limit.ts for what it does and does not guarantee.
  // Runs on `onRequest`, so a refused request costs no body parse and no backend hop.
  const rateLimit = config.rateLimit ?? DEFAULT_RATE_LIMIT;
  const windowMs = rateLimit.windowSeconds * 1000;
  const limiters = {
    login: new FixedWindowLimiter({ max: rateLimit.loginMax, windowMs }, rateLimit.maxKeys),
    session: new FixedWindowLimiter({ max: rateLimit.sessionMax, windowMs }, rateLimit.maxKeys),
  };
  app.addHook("onRequest", async (request, reply) => {
    const bucket = classifyRateLimitBucket(request.method, request.url);
    if (!bucket) {
      return;
    }
    // `request.ip` is deliberately not used: with `trustProxy` it comes from
    // X-Forwarded-For, which the caller controls (docs/client-ip-trust-adr.md).
    const key = resolveRateLimitKey(
      firstHeaderValue(request.headers["x-okr-client-ip"]),
      request.socket.remoteAddress,
    );
    const decision = limiters[bucket].consume(`${bucket}:${key}`);
    if (decision.allowed) {
      return;
    }
    const state = request as BffRequestState & typeof request;
    const requestId = state._okrRequestId || readRequestId(request.headers);
    app.log.warn(
      buildBffLogPayload("bff_rate_limited", request, 429, {
        request_id: requestId,
        bucket,
        client_key: key,
        retry_after_seconds: decision.retryAfterSeconds,
      }),
    );
    reply.header("Retry-After", String(decision.retryAfterSeconds));
    return reply.code(429).send(
      buildErrorEnvelope("RATE_LIMITED", "Too many requests. Retry shortly.", requestId, {
        retry_after_seconds: decision.retryAfterSeconds,
      }),
    );
  });

  app.addHook("onResponse", async (request, reply) => {
    const state = request as BffRequestState & typeof request;
    const durationMs = Date.now() - (state._okrStartTs ?? Date.now());
    const requestId = state._okrRequestId || readRequestId(request.headers);
    const correlationId = state._okrCorrelationId || readCorrelationId(request.headers);
    app.log.info(
      buildBffLogPayload(
        "bff_request_completed",
        request,
        reply.statusCode,
        {
          request_id: requestId,
          correlation_id: correlationId,
          actor: firstHeaderValue(request.headers["x-okr-actor"]),
          duration_ms: durationMs,
        },
      ),
    );
  });

  app.setErrorHandler((error, request, reply) => {
    const state = request as BffRequestState & typeof request;
    const errorName = error instanceof Error ? error.name : "Error";
    const errorMessage = error instanceof Error ? error.message : String(error);
    const requestId = state._okrRequestId || readRequestId(request.headers);
    const correlationId = state._okrCorrelationId || readCorrelationId(request.headers);

    // Fastify reports a client fault (oversize body, malformed JSON, unsupported media
    // type) as an error carrying a 4xx status. Answering those with a 500 would blame the
    // server for the caller's mistake and hide what to fix, so they keep their own status.
    const rawStatus = (error as { statusCode?: unknown } | null)?.statusCode;
    const clientStatus =
      typeof rawStatus === "number" && rawStatus >= 400 && rawStatus < 500 ? rawStatus : null;
    if (clientStatus !== null) {
      app.log.warn(
        buildBffLogPayload("bff_client_error", request, clientStatus, {
          request_id: requestId,
          correlation_id: correlationId,
          error_type: errorName,
          error_code: (error as { code?: unknown }).code,
        }),
      );
      const isTooLarge = clientStatus === 413;
      reply.code(clientStatus).send(
        buildErrorEnvelope(
          isTooLarge ? "PAYLOAD_TOO_LARGE" : `HTTP_${clientStatus}`,
          isTooLarge ? "Request body is too large." : "The request could not be processed.",
          requestId,
        ),
      );
      return;
    }

    app.log.error(
      buildBffLogPayload(
        "bff_unhandled_error",
        request,
        500,
        {
          request_id: requestId,
          correlation_id: correlationId,
          error_code: "BFF_UNHANDLED_ERROR",
          error_type: errorName,
          error_message: errorMessage,
        },
      ),
    );
    reply.code(500).send(
      buildErrorEnvelope(
        "BFF_UNHANDLED_ERROR",
        "BFF request failed unexpectedly.",
        requestId,
      ),
    );
  });
}
