import { randomUUID } from "node:crypto";

export const RESPONSE_HEADER_BLOCKLIST = new Set([
  "connection",
  "content-length",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
]);

export function appendUpstreamServerTiming(
  reply: { header: (name: string, value: string) => unknown },
  result: { headers: Headers; upstreamDurationMs: number },
  method: string,
  path: string,
): void {
  if (
    !new Set(["GET", "HEAD"]).has(method.toUpperCase())
    && !path.startsWith("/api/backend/v1/read/")
  ) {
    return;
  }
  const existing = result.headers.get("server-timing");
  const value = `bff-upstream;dur=${Math.max(0, result.upstreamDurationMs).toFixed(3)}`;
  reply.header("Server-Timing", existing ? `${existing}, ${value}` : value);
}

export function readRequestId(headers: Record<string, string | string[] | undefined>): string {
  return (
    firstHeaderValue(headers["x-request-id"]) ||
    firstHeaderValue(headers["x-okr-request-id"]) ||
    randomUUID()
  );
}

export function readCorrelationId(headers: Record<string, string | string[] | undefined>): string {
  return (
    firstHeaderValue(headers["x-correlation-id"]) ||
    firstHeaderValue(headers["x-okr-correlation-id"]) ||
    readRequestId(headers)
  );
}

export function buildErrorEnvelope(
  code: string,
  message: string,
  requestId: string,
  extras?: Record<string, unknown>,
): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    code,
    error: message,
    message,
    request_id: requestId,
  };
  if (extras && Object.keys(extras).length > 0) {
    Object.assign(payload, extras);
  }
  return payload;
}

export function buildBackendErrorEnvelope(
  statusCode: number,
  body: Buffer,
  requestId: string,
): Record<string, unknown> {
  const fallbackMessage = `Backend returned ${statusCode}.`;
  if (!body.length) {
    return buildErrorEnvelope(`HTTP_${statusCode}`, fallbackMessage, requestId);
  }

  try {
    const parsed = JSON.parse(body.toString("utf-8")) as Record<string, unknown>;
    const detail = typeof parsed["detail"] === "string" ? String(parsed["detail"]) : "";
    const message =
      typeof parsed["message"] === "string" && parsed["message"]
        ? String(parsed["message"])
        : detail
          ? detail
          : typeof parsed["error"] === "string" && parsed["error"]
            ? String(parsed["error"])
            : fallbackMessage;
    const code = typeof parsed["error_code"] === "string" && parsed["error_code"]
      ? String(parsed["error_code"])
      : `HTTP_${statusCode}`;
    return buildErrorEnvelope(code, message, requestId, parsed);
  } catch {
    return buildErrorEnvelope(`HTTP_${statusCode}`, fallbackMessage, requestId, {
      body: body.toString("utf-8"),
    });
  }
}

export function buildBffLogPayload(
  event: string,
  request: { method: string; url: string },
  status: number,
  opts?: Record<string, unknown>,
): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    event,
    method: request.method,
    route: request.url,
    status,
    ts: new Date().toISOString(),
    ...opts,
  };
  return payload;
}

export type BffRequestState = {
  _okrStartTs?: number;
  _okrCorrelationId?: string;
  _okrRequestId?: string;
};

export function firstHeaderValue(raw: string | string[] | undefined): string {
  if (Array.isArray(raw)) {
    return String(raw[0] ?? "").trim();
  }
  return String(raw ?? "").trim();
}
