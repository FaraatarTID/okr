# SPA BFF (`spa-bff`)

Documentation HQ: [README](../README.md)

Public Backend-for-Frontend service for browser SPA clients.

Boundary ownership:
- Owns browser-facing sessions, route allowlisting, request signing, and proxy
  transport.
- Calls `backend_app` over its internal HTTP contract.
- Does not access the database or contain OKR business rules.
- Must not depend on `spa-web` implementation details.

Purpose:
- Expose a controlled public API surface for SPA traffic.
- Keep `backend-api` private/internal.
- Attach required internal auth/signing headers (`OKR_BACKEND_SERVICE_TOKEN`, `OKR_BACKEND_SIGNING_SECRET`) server-side only.

## Environment Variables

Required in every production/non-development runtime:
- `OKR_BACKEND_SERVICE_TOKEN`
- `OKR_BACKEND_SIGNING_SECRET` (must differ from the service token)
- `BFF_SESSION_SECRET` (at least 32 characters in production)

Required:
- `OKR_BACKEND_API_URL` (example: `http://backend-api:8100`)

Other optional settings:
- `BFF_HOST` (default: `0.0.0.0`)
- `BFF_PORT` (default: `3001`)
- `BFF_REQUEST_TIMEOUT_MS` (default: `20000`)
- `BFF_SESSION_SECRET` (required in non-development runtime)
- `BFF_SESSION_TTL_SECONDS` (default: `28800`)
- `BFF_COOKIE_SECURE` (default: `true` outside development)
- `BFF_LOG_LEVEL` (default: `info`)
- `BFF_RATE_LIMIT_WINDOW_SECONDS` (default: `60`), `BFF_RATE_LIMIT_LOGIN_MAX` (default: `60`), `BFF_RATE_LIMIT_SESSION_MAX` (default: `600`), `BFF_RATE_LIMIT_MAX_KEYS` (default: `10000`): per-process flood backstop on the login and session routes, keyed by client address. It is not shared across replicas; the backend holds the authoritative limits. A non-positive value fails startup.

## Endpoints

- `GET /healthz`
- `POST /session/login`
- `GET /session/me`
- `POST /session/logout`
- `GET|POST|PATCH|PUT|DELETE /api/backend/*`
  - Only allowlisted backend routes are proxied.
  - Non-allowlisted routes are rejected with `403`.
  - Actor-scoped routes require a valid BFF session cookie; missing/invalid session is rejected with `401`.
  - Actor identity is derived from session state and forwarded server-side.
- Client-supplied `X-OKR-Actor` is ignored for actor-scoped routes.
- `POST /v1/auth/login` is the only allowlisted route that does not require actor header.

The BFF consumes type-only declarations generated from the backend OpenAPI
artifact. Every allowlisted method/path resolves to its generated OpenAPI
`operationId`; generation fails when a policy route lacks a documented
operation. Regenerate all repository artifacts with `just generate-api` after
backend contract changes; `npm run gen:api` remains available for this package
alone. The generated types do not replace runtime response validation or the
secure proxy boundary.

For the cross-layer workflow, artifact ownership, SPA typed transport, and CI
gates, see [OpenAPI Contract Synchronization](../docs/openapi-contract-synchronization.md).

The BFF preserves the browser's `Accept` preference when proxying an
allowlisted operation (defaulting to `application/json` when absent), and
passes safe upstream response headers and bytes through. This is required for
the documented `application/octet-stream` database-backup download, including
its `Content-Disposition` filename.

## Local Development

Run from the repository root; `spa-bff` is an npm workspace of the root:

The values below are local-development placeholders only; use distinct,
generated secrets for any shared or non-development environment:
```bash
npm ci
OKR_BACKEND_API_URL=http://127.0.0.1:8100 \
OKR_BACKEND_SERVICE_TOKEN=local-dev-token \
OKR_BACKEND_SIGNING_SECRET=local-dev-signing-secret \
BFF_SESSION_SECRET=local-dev-session-secret \
npm run dev --workspace spa-bff
```

## Tests

```bash
cd spa-bff
npm test
```
