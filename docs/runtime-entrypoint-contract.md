# Runtime and Entrypoint Contract (Historical P0-02 Record)

Documentation HQ: [README](../README.md)

Lifecycle: Historical reference | Owner: Platform Engineering | Last reviewed: 2026-12-26

Status: historical P0-02 contract record. Current runtime guidance lives in
[architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md),
[DEPLOYMENT.md](../DEPLOYMENT.md), and
[deploy/runtime-matrix.json](../deploy/runtime-matrix.json). The existence of
this file does not mean P0-02 is verified or that older evidence still applies.

## Process contract

| Process | Container entrypoint | Local entrypoint | Responsibility |
|---|---|---|---|
| Backend API | `python -m backend_app.run_api` | `python -m backend_app.run_api` | Canonical FastAPI application |
| Backend worker | `python -m backend_app.worker` | `python -m backend_app.worker` | Durable job execution independently of HTTP serving |
| SPA BFF | `node dist/src/server.js` | `npm run dev` in `spa-bff` | Browser-facing session and route mediation |
| SPA web | Next.js production server | `next dev` | Browser application |

The API and worker are separate processes even when they share an image.
The BFF and web remain separate deployables; the boundary decision and controls
are recorded in [bff-boundary-adr.md](bff-boundary-adr.md).

The Compose stack is `postgres`, `spa-web`, `spa-bff`, `backend-api`, and
`backend-worker`. Public exposure belongs at the web/BFF edge only. Health
endpoints are `/healthz` for API and BFF and `/api/healthz` for the SPA health
route; `/` is the SPA entry page, not a machine-health endpoint.

## Current operator paths

| Use case | Primary path | Notes |
|---|---|---|
| Self-hosted Compose startup | `just start` | Validates configuration and runs `docker compose ... up -d --build`; not a read-only status command. Starts only `backend-api`, `backend-worker`, `spa-bff`, and `spa-web`; the configured database must already be reachable |
| Compose status (no mutation) | `just health` | Compose container state only, not end-to-end evidence |
| Local development without Docker | `scripts/windows/run_hybrid_app_local.bat` | Uses local processes; `OKR_LOCAL_DB_FALLBACK` defaults to true when unset and can silently choose local SQLite |
| API-only | `python -m backend_app.run_api` | Canonical process entrypoint |
| Worker-only | `python -m backend_app.worker` | Canonical process entrypoint |
| Kubernetes | `deploy/k8s/` | Partial legacy manifests; no complete SPA/BFF deployment |

`scripts/windows/run_hybrid_app.bat` has no argument parser or status mode; it
validates/creates environment inputs and runs the Compose start flow. The
supported data-access mode is `database` only. There is no `supabase_api`
compatibility override and no backend/read fallback in the supported runtime.
The local launcher's `OKR_LOCAL_DB_FALLBACK=true` behaviour above is a
development-only choice of a local SQLite database when PostgreSQL is
unreachable; it is not a supported deployment backend and must not be enabled
for shared or production use.

## Current configuration and migration rules

- Every supported deployment uses direct PostgreSQL and declares its profile
  explicitly. SaaS/release operation must fail closed when required database,
  secret, or external-service configuration is absent.
- Provider gating is governed by `OKR_ALLOW_NON_SUPABASE_DB`; see the
  [CONFIG_REFERENCE.md](CONFIG_REFERENCE.md). It is not a multi-tenancy control.
- API/worker/BFF/web receive configuration through the documented environment
  contract, not working-directory assumptions.
- Health and readiness checks must distinguish process liveness from dependency
  readiness.
- New deployment definitions use the Python module entrypoints. The retired
  root `app.py` facade is outside the canonical chain.
- API and worker call `init_database()` at startup, but the release procedure
  still includes an explicit `alembic upgrade head` step before release. See
  [migration-rollback-runbook.md](migration-rollback-runbook.md) for the
  current procedure and the release/image rules.

## Historical evidence and limits

Older P0-02 checks included a runtime-matrix run, a disposable Compose
readiness probe, and a disposable PostgreSQL migration run. Some of those runs
predate the removal of `supabase_api` (2026-09-30) and the migration-head
changes; they are not current release evidence. The bare claim that those
checks "canonicalized" startup does not override what the current code and
release gates actually do.

This record must not be used to claim production readiness, a successful
rollback rehearsal, or provider-backed recovery. Those remain governed by
ADR-002, the [release go/no-go checklist](saas/release-go-no-go-checklist.md),
and [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md).
