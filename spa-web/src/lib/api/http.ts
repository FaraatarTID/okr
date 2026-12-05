import type {
  BackendOperationId,
  BackendNoContentSuccess,
  BackendBinarySuccess,
  BackendQueryParameters,
  BackendRequestBody,
  BackendRequestBodyRequired,
  BackendSuccessResponse,
} from "@/lib/api/backend-schema";
import {
  OPERATION_ROUTES,
  type BackendOperationPath,
  type BackendOperationRouteId,
  type BffPublicOperationId,
} from "@/lib/api/generated/operation-routes";
import {
  PasswordRotationRequiredError,
  redirectToForcedPasswordChange,
  rotationRequiredFromPayload,
} from "@/lib/api/rotation";

function readableError(value: unknown): string {
  if (typeof value === "string") {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map(readableError).filter(Boolean).join("; ");
  }
  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;
    const message = record.msg || record.message || record.detail || record.error;
    if (message) {
      return readableError(message);
    }
    try {
      return JSON.stringify(value);
    } catch {
      return "Request failed.";
    }
  }
  return String(value ?? "");
}

type TypedBackendOperation = Extract<
  BackendOperationRouteId,
  BackendOperationId & BffPublicOperationId
>;

type BackendRequestOptionsBase<Operation extends TypedBackendOperation> = {
  operation: Operation;
  path: BackendOperationPath<Operation>;
  query?: BackendQueryParameters<Operation>;
  actor?: string;
  label: string;
  cache?: RequestCache;
  signal?: AbortSignal;
  headers?: Record<string, string>;
  credentials?: RequestCredentials;
};

type BackendRequestBodyOption<Operation extends TypedBackendOperation> =
  BackendRequestBodyRequired<Operation> extends true
    ? { body: BackendRequestBody<Operation> }
    : { body?: BackendRequestBody<Operation> };

export type BackendJsonRequestOptions<Operation extends TypedBackendOperation> =
  BackendRequestOptionsBase<Operation> & BackendRequestBodyOption<Operation>;

type JsonTypedBackendOperation = {
  [Operation in TypedBackendOperation]: BackendSuccessResponse<Operation> extends never
    ? never
    : Operation;
}[TypedBackendOperation];

type BinaryTypedBackendOperation = {
  [Operation in TypedBackendOperation]: BackendBinarySuccess<Operation> extends never
    ? never
    : Operation;
}[TypedBackendOperation];

type NoContentTypedBackendOperation = {
  [Operation in TypedBackendOperation]: BackendNoContentSuccess<Operation> extends never
    ? never
    : Operation;
}[TypedBackendOperation];

/**
 * Sole browser boundary for documented backend JSON endpoints. The operation
 * parameter ties request payloads and successful responses to OpenAPI types.
 */
export async function backendJsonRequest<Operation extends JsonTypedBackendOperation>(
  options: BackendJsonRequestOptions<Operation>,
): Promise<BackendSuccessResponse<Operation>> {
  const response = await fetch(backendUrl(options.path, options.query), {
    method: operationMethod(options.operation),
    cache: options.cache,
    signal: options.signal,
    credentials: options.credentials,
    headers: { ...jsonHeaders(options.actor, options.body !== undefined), ...options.headers },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (!response.ok) {
    await failRequest(options.label, response);
  }
  return (await response.json()) as BackendSuccessResponse<Operation>;
}

/** Typed boundary for documented successful responses with no body (204/205). */
export async function backendNoContentRequest<Operation extends NoContentTypedBackendOperation>(
  options: BackendJsonRequestOptions<Operation>,
): Promise<BackendNoContentSuccess<Operation>> {
  const response = await fetch(backendUrl(options.path, options.query), {
    method: operationMethod(options.operation),
    cache: options.cache,
    signal: options.signal,
    credentials: options.credentials,
    headers: { ...jsonHeaders(options.actor, options.body !== undefined), ...options.headers },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (!response.ok) {
    await failRequest(options.label, response);
  }
  return undefined as BackendNoContentSuccess<Operation>;
}

/**
 * Typed JSON request with the existing retry/abort behaviour used by long
 * read queries. The operation still owns the method, body, and result type.
 */
export function retryBackendJsonRequest<Operation extends JsonTypedBackendOperation>(
  options: BackendJsonRequestOptions<Operation> & RetryWithFetchOptions,
): Promise<BackendSuccessResponse<Operation>> {
  return retryWithFetch(
    (signal) =>
      fetch(backendUrl(options.path, options.query), {
        method: operationMethod(options.operation),
        cache: options.cache,
        signal,
        credentials: options.credentials,
        headers: { ...jsonHeaders(options.actor, options.body !== undefined), ...options.headers },
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      }),
    async (response) => (await response.json()) as BackendSuccessResponse<Operation>,
    options,
  );
}

/** Typed binary download boundary for documented non-JSON backend responses. */
export async function backendBlobRequest<Operation extends BinaryTypedBackendOperation>(
  options: BackendJsonRequestOptions<Operation>,
): Promise<Blob> {
  const response = await fetch(backendUrl(options.path, options.query), {
    method: operationMethod(options.operation),
    cache: options.cache,
    signal: options.signal,
    credentials: options.credentials,
    headers: { ...jsonHeaders(options.actor, options.body !== undefined), ...options.headers },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  if (!response.ok) {
    await failRequest(options.label, response);
  }
  return response.blob();
}

function operationMethod(operation: TypedBackendOperation): string {
  return OPERATION_ROUTES[operation].method;
}

function backendUrl(path: string, query: unknown): string {
  if (!query || typeof query !== "object") {
    return `/api/backend${path}`;
  }
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null) {
      continue;
    }
    if (Array.isArray(value)) {
      for (const item of value) {
        search.append(key, String(item));
      }
    } else {
      search.set(key, String(value));
    }
  }
  const suffix = search.toString();
  return `/api/backend${path}${suffix ? `?${suffix}` : ""}`;
}

type ErrorPayload = {
  detail?: unknown;
  error?: unknown;
  error_code?: unknown;
  bff_origin?: unknown;
};

async function readErrorPayload(response: Response): Promise<ErrorPayload | null> {
  try {
    const payload: unknown = await response.json();
    return payload && typeof payload === "object" ? (payload as ErrorPayload) : null;
  } catch {
    // A body that is not JSON (or not there) still has a status to report.
    return null;
  }
}

export function formatResponseDetail(payload: ErrorPayload | null, status: number): string {
  const fallback = `${status}`;
  if (!payload) {
    return fallback;
  }
  const message = readableError(payload.error || payload.detail || payload.error_code || fallback);
  const reason = readableError(payload.detail || "").trim();
  const bffOrigin = String(payload.bff_origin || "").trim();
  const extra: string[] = [];
  if (reason && reason !== message) {
    extra.push(`reason: ${reason}`);
  }
  if (bffOrigin) {
    extra.push(`bff_origin: ${bffOrigin}`);
  }
  return extra.length > 0 ? `${message} (${extra.join("; ")})` : message;
}

export async function responseDetail(response: Response): Promise<string> {
  return formatResponseDetail(await readErrorPayload(response), response.status);
}

/**
 * Turn a refused response into the error a caller should see.
 *
 * The rotation refusal is the one failure a retry cannot fix and a caller cannot
 * recover from in place, so it leaves the current view for the panel before throwing;
 * every other failure keeps the existing message shape.
 */
async function failRequest(label: string, response: Response): Promise<never> {
  const payload = await readErrorPayload(response);
  const detail = formatResponseDetail(payload, response.status);
  if (payload && rotationRequiredFromPayload(payload)) {
    redirectToForcedPasswordChange();
    throw new PasswordRotationRequiredError(detail);
  }
  throw new Error(`${label} failed: ${detail}`);
}

export function jsonHeaders(actor?: string, includeJsonContentType = true): Record<string, string> {
  const headers: Record<string, string> = {};
  if (includeJsonContentType) {
    headers["content-type"] = "application/json";
  }
  if (actor) {
    headers["x-okr-actor"] = actor;
  }
  // Include CSRF token from cookie for state-changing requests
  const csrfToken = readCsrfTokenFromDocumentCookie();
  if (csrfToken) {
    headers["x-xsrf-token"] = csrfToken;
  }
  return headers;
}

function readCsrfTokenFromDocumentCookie(): string {
  if (typeof document === "undefined") {
    return "";
  }
  const match = document.cookie.match(/(?:^|;\s*)okr_csrf_token=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : "";
}

export function waitMs(durationMs: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, Math.max(0, Math.floor(durationMs)));
  });
}

export function isTransientNetworkError(error: unknown): boolean {
  const text = String(error instanceof Error ? error.message : error || "")
    .trim()
    .toLowerCase();
  if (!text) {
    return false;
  }
  return (
    text.includes("socket hang up") ||
    text.includes("econnreset") ||
    text.includes("econnrefused") ||
    text.includes("etimedout") ||
    text.includes("aborted") ||
    text.includes("networkerror") ||
    text.includes("fetch failed")
  );
}

export function isTransientCycleQueryFailure(status: number, detail: string): boolean {
  if (status >= 500) {
    return true;
  }
  const normalized = String(detail || "").trim().toLowerCase();
  return (
    normalized.includes("socket hang up") ||
    normalized.includes("econnreset") ||
    normalized.includes("econnrefused") ||
    normalized.includes("etimedout") ||
    normalized.includes("timeout")
  );
}

export function normalizeBackendDateTime(value: unknown): string {
  const text = String(value || "").trim();
  if (!text) {
    return "";
  }
  const matched = text.match(
    /^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:\.(\d+))?([zZ]|[+-]\d{2}:\d{2})?$/,
  );
  if (!matched) {
    return text;
  }
  const [, datePart, timePart, fractionalRaw, timezoneRaw] = matched;
  const fractional = fractionalRaw ? `.${fractionalRaw.slice(0, 3).padEnd(3, "0")}` : "";
  const timezone = timezoneRaw ? (timezoneRaw.toUpperCase() === "Z" ? "Z" : timezoneRaw) : "Z";
  return `${datePart}T${timePart}${fractional}${timezone}`;
}

function stableStringHash(text: string): string {
  let hash = 0x811c9dc5;
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index);
    hash = (hash * 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, "0");
}

function idempotencyKey(scope: string, payload: unknown): string {
  const serialized = JSON.stringify(payload ?? {});
  const bucket = Math.floor(Date.now() / 15_000);
  return `${scope}:${bucket}:${stableStringHash(serialized)}`.slice(0, 255);
}

export function jsonHeadersWithIdempotency(
  actor: string | undefined,
  scope: string,
  payload: unknown,
): Record<string, string> {
  return {
    ...jsonHeaders(actor),
    "x-okr-idempotency-key": idempotencyKey(scope, payload),
  };
}

export interface RetryWithFetchOptions {
  maxAttempts?: number;
  perAttemptTimeoutMs?: number;
  baseDelayMs?: number;
  label: string;
}

/**
 * Runs `fetchFn` under a per-attempt deadline and retries transient failures.
 *
 * `fetchFn` is handed an `AbortSignal` that fires when `perAttemptTimeoutMs`
 * elapses, and it must forward that signal to `fetch`. The signal belongs to a
 * single attempt: each retry gets a fresh one, and it is never aborted after
 * the attempt it belongs to has settled.
 *
 * A deadline abort is classified as transient. A real abort rejects with
 * `AbortError` and the message "This operation was aborted", which matches the
 * `aborted` pattern in `isTransientNetworkError`, so a timing-out attempt is
 * retried and consumes the remaining attempts. Worst case is therefore roughly
 * `maxAttempts * perAttemptTimeoutMs` plus backoff — about eight minutes at the
 * 120s budget the read paths pass. That is not new: the call sites already
 * behaved this way when each wrapped its own request in a timeout helper, and
 * this refactor preserves it deliberately rather than folding a retry-policy
 * change into a fix for a dead option. Whether a timeout ought to fail fast is
 * a separate decision and is recorded as such.
 */
export async function retryWithFetch<T>(
  fetchFn: (signal: AbortSignal) => Promise<Response>,
  handleSuccess: (response: Response) => Promise<T>,
  options: RetryWithFetchOptions,
): Promise<T> {
  const {
    maxAttempts = 4,
    perAttemptTimeoutMs = 8_000,
    baseDelayMs = 250,
    label,
  } = options;

  for (let attempt = 1; attempt <= maxAttempts; attempt += 1) {
    let response: Response;
    const controller = new AbortController();
    const timer = setTimeout(
      () => controller.abort(),
      Math.max(1, Math.floor(perAttemptTimeoutMs)),
    );
    try {
      response = await fetchFn(controller.signal);
    } catch (error) {
      const retryable = isTransientNetworkError(error);
      if (retryable && attempt < maxAttempts) {
        await waitMs(baseDelayMs * 2 ** (attempt - 1));
        continue;
      }
      throw new Error(
        `${label} failed: ${String(error instanceof Error ? error.message : error)}`,
        { cause: error },
      );
    } finally {
      clearTimeout(timer);
    }

    if (response.ok) {
      return await handleSuccess(response);
    }

    const payload = await readErrorPayload(response);
    const detail = formatResponseDetail(payload, response.status);
    if (payload && rotationRequiredFromPayload(payload)) {
      redirectToForcedPasswordChange();
      throw new PasswordRotationRequiredError(detail);
    }
    const retryable = isTransientCycleQueryFailure(response.status, detail);
    if (retryable && attempt < maxAttempts) {
      await waitMs(baseDelayMs * 2 ** (attempt - 1));
      continue;
    }
    throw new Error(`${label} failed: ${detail}`);
  }
  throw new Error(`${label} failed: retry attempts exhausted.`);
}
