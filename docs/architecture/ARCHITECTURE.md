# Architecture

Documentation HQ: [README](../../README.md)

Lifecycle: Operational | Owner: Architecture | Last reviewed: 2026-12-26

Maintainer file ownership and change map: [CODEBASE_MAP.md](CODEBASE_MAP.md)

## System overview

This repository is a single-organization OKR platform with a browser-facing SPA,
a BFF boundary, an internal backend API, and an asynchronous worker:

- `spa-web` (Next.js) provides the primary user experience.
- `spa-bff` is the browser-facing boundary for session handling, route
  allowlisting, request signing, CSRF/origin checks, and proxying.
- `backend-api` (FastAPI) owns authenticated reads, mutations, timer, and job
  control.
- `backend-worker` executes durable async jobs (AI generation and PDF
  rendering).
- `src/` contains the shared domain, persistence, service, and reporting code.
- PostgreSQL is the database; Alembic migrations live under `alembic/`.
- External integrations are AI providers and PDF renderers, both optional and
  configuration-driven.

The supported deployment model is one organization per dedicated application
environment and dedicated PostgreSQL database. Shared-database multi-tenancy
and PostgreSQL row-level security (RLS) as a tenant-isolation model are
rejected by [ADR-001](../ADR-001-multitenant-data-access-boundary.md).

## Runtime topology

```text
Browser
  -> TLS edge
     -> spa-web (3000)
     -> spa-bff (3001)  [session, allowlist, signing, mediation]
          -> backend-api (private)  -> PostgreSQL (private)
               |                   -> AI provider (optional, outbound)
               v
          async_job queue (PostgreSQL)
               ^
          backend-worker (private) -> PostgreSQL
                                   -> AI/PDF provider (optional, outbound)
```

1. **UI and session**: the browser talks to `spa-web` and `spa-bff`. The BFF
   establishes a DB-registered session and fails closed on unknown or revoked
   sessions; it forwards only allowlisted API paths. `OKR_BACKEND_API_URL` is
   private/non-loopback in production.
2. **Synchronous reads and mutations**: BFF -> backend API -> CRUD/domain
   services -> PostgreSQL. Both reads and writes use the same direct PostgreSQL
   path. There is no browser-to-database path, no local data fallback, and no
   `supabase_api` HTTPS transport.
3. **Async work**: the browser or BFF submits `/v1/jobs`; `backend-api` writes a
   durable `async_job` record; `backend-worker` claims it. Job kinds are
   `ai.generate_json` and `pdf.weekly`. The UI polls the job result.
4. **Timer**: `backend-api` owns `/v1/timer/start|stop`; stopping a timer creates
   the initiative work log and updates effort. A backend failure is shown as an
   error, not handled by a local timer fallback.

### Exposure

In the bundled Compose stack:

- `postgres` is internal, with host development binding on `127.0.0.1:15432`.
- `backend-api` and `backend-worker` are private application services;
  `backend-api` has an internal `/healthz`.
- `spa-bff` listens internally on 3001 (`/healthz`); `spa-web` is rendered by
  Next.js and served through the edge (`/api/healthz` is the built-in L7 check).
- Only the web/BFF public path should be exposed through TLS. API, worker, and
  database must not be publicly exposed.

Deployment details, configuration, and release procedures are in
[DEPLOYMENT.md](../../DEPLOYMENT.md). Do not infer a deployment platform from
this repository; the provider is an external decision.

## Data and domain model

- Hierarchy: **Cycle -> Goal -> Objective -> Key Result -> Initiative**.
- A **Goal** is strategic narrative and belongs to a cycle.
- An **Objective** is an outcome commitment under a Goal. Objectives and Key
  Results have lifecycle states `DRAFT`, `ACTIVE`, `GRADING`, and `ARCHIVED`.
  Activation requires at least one Key Result and state changes cascade to child
  Key Results; `DRAFT` items are excluded from rollups.
- A **Key Result** has a numeric baseline (`start_value`), current value
  (`current_value`), target (`target_value`), unit, and metric type. Its score
  derives from measured progress, not Initiative status or effort.
- An **Initiative** is execution work attached to a Key Result. It has
  `status`, estimate, deadline, work logs, and `effort_ratio` (time spent versus
  estimate, allowed above 100). Effort and Initiative status never feed KR,
  Objective, or Goal outcome scores.
- `TASK` remains an **internal compatibility identifier** in legacy API paths,
  payload fields, and some helper names; the product concept and UI label are
  **Initiative**. New code and docs use Initiative.
- Cross-objective alignment links are represented separately and are written
  through authorized mutation paths.

### Cycle invariants

- At most one active cycle exists per owner, enforced by the partial unique
  index `ux_cycle_owner_active` on `cycle(owner_manager_id) WHERE is_active`.
- Admin-owned or ownerless cycles act as global cycles visible to managers and
  members; a manager's own cycles are visible to that manager. Managers can only
  select cycles they own or that are global/public within their role rules;
  members resolve to the active manager/admin cycle for their scope.
- Administrators can inspect every visible cycle.
- Assigning an owner or activating a cycle does not move existing Goals between
  cycles. Verify Goal `cycle_id` explicitly when changing periods.
- Deactivating the last active cycle is guarded; cycle deletion is rejected when
  Goals still reference it.

## Application architecture

### API composition

- `backend_app/main.py` is the application assembly and compatibility facade. It
  delegates runtime helpers, scope resolution, mutation handlers, and routers.
- HTTP routes are defined in `backend_app/routers/*_routes.py` (AI, analytics,
  check-in, cycle, experiment, node, operations, platform, team, and user
  mutation routes) and registered during application bootstrap. Add a new
  endpoint in a router, not only in `main.py`.
- Request/response schemas live in `backend_app/schema_models/`.
- Shared persistence and business logic lives in `src/`; `src/crud.py` exposes a
  facade over helper modules, and domain rules live under `src/domain/`.
- `backend_app/job_runner.py` dispatches `ai.generate_json` and `pdf.weekly`;
  `backend_app/worker.py` owns worker lifecycle and job status transitions.

### UI architecture

- `spa-web/src/app/(shell)/` holds the route group that renders the shared shell
  once and keeps it mounted across navigation. Mode is derived from the
  pathname (with deep-link support).
- Sidebar destinations are Atlas Workspace, Dashboard, Weekly Report, Daily
  Report, Check-In, Retrobox, Timeline, and Admin (or Cycles for managers).
- Atlas contains the Initiative Timer, Cycle/Owner/lens controls (Owner Filter
  and inactive-cycle inspection are admin-only), the Focus Map (Map and Outline
  views, search, Focus path), and AI Assist. The map legend uses Early, Moving,
  Strong, and Complete progress labels.
- Inspector exposes only the editable fields listed in
  [USER_GUIDE.md](../USER_GUIDE.md): title/description, KR progress and start/
  target, Initiative effort ratio/deadline/estimated minutes, and Objective
  alignment links. Lifecycle state, score mode, weight, assignee, and parent
  reassignment are not currently editable in the SPA.
- Dashboard shows cycle execution metrics, risk drill-down, owner load, and
  manager/admin Leadership Insights (Team Coach and Strategy Pulse).
- Check-In is a three-step flow (Review, Check-Ins, Plan); Retrobox stores
  retrospectives; Daily/Weekly Reports summarize work logs and support PDF/HTML
  export; Timeline is a cycle-scoped Initiative Gantt.
- Admin tabs are Cycles, Users, Teams, Backup, Audit, and AI/PDF Health.
  Managers see only the Cycles panel.

### Authentication and service boundary

- Browser login is mediated by `spa-bff`, which holds a session and issues
  cookies. Sessions are registered in the database and checked fail-closed;
  unknown/revoked session ids are not treated as active. Password-change
  enforcement returns `403 PASSWORD_CHANGE_REQUIRED` until the user changes a
  forced password.
- The BFF sends backend service authentication: a service token
  (`OKR_BACKEND_SERVICE_TOKEN`) and request-signing HMAC headers using
  `OKR_BACKEND_SIGNING_SECRET` and key-id rotation support. Production requires
  distinct, sufficiently strong secrets, secure cookies, and a private backend
  URL. Signing rotation is documented in [BFF_RELEASE_RUNBOOK.md](../BFF_RELEASE_RUNBOOK.md)
  and [DEPLOYMENT.md](../../DEPLOYMENT.md).
- CORS/origin, CSRF, rate limits, and route allowlisting are enforced at the
  BFF boundary; the backend API is not intended for direct browser access.
- OIDC token verification exists as a contract module
  (`spa-bff/src/oidc-token-verifier.ts`), but OIDC login is not wired
  end-to-end. Do not describe enterprise SSO as complete.
- AI actions are actor-scoped and cannot bypass read permissions. AI never
  auto-applies KR progress. Details: [AI_FEATURES_GUIDE.md](../AI_FEATURES_GUIDE.md).

## Data-access and security boundaries

- **Database**: direct PostgreSQL only (`OKR_DATA_ACCESS_MODE=database`; any
  other value stops startup). The old `supabase_api` HTTPS mode is removed.
- **Provider neutrality**: a deployment may use a bundled PostgreSQL, Supabase
  Postgres, or another provider. When the strict Supabase provider flag is used
  (`OKR_ALLOW_NON_SUPABASE_DB=false`), `src/database.py` requires a Supabase
  pooler host and transaction-port 6543 unless explicitly overridden for session
  pooler or direct connection. Bare-process defaults differ from Compose; see
  [CONFIG_REFERENCE.md](../CONFIG_REFERENCE.md) for the exact flag behavior.
- **Pooling**: PostgreSQL engines default to `OKR_DB_USE_NULL_POOL=1` and
  prepared-statement compatibility settings suited to transaction poolers.
  Self-hosted/other providers can opt into an application pool with
  `OKR_DB_USE_NULL_POOL=0` and the documented sizing variables.
- **Roles**: runtime uses a least-privilege database user, not the migration
  superuser; migrations are owned by Alembic.
- **Tenant isolation**: the dedicated application environment and its dedicated
  database are the isolation boundary. Application code must not imply
  row-level tenant filtering is the isolation mechanism. The CI job
  `postgrest-exposure-gate` (running `scripts/check_rls_enabled.py`) verifies
  that tables in `public` have RLS enabled so Supabase's generated PostgREST API
  cannot expose them through an anon key. That is deny-by-default exposure
  hardening for a single-tenant database, not shared-database tenant isolation,
  and it does not reintroduce multi-tenancy rejected by ADR-001. Its GitHub
  status-check name must be preserved when branch protection references it.
- **Local SQLite**: accepted only for local development/alpha tooling; it is not
  a supported production database. The local Windows launcher's
  `OKR_LOCAL_DB_FALLBACK` defaults to true when unset and silently switches to
  SQLite on connection failure; set it to false when that behavior is unwanted.

## Runtime operations and observability

- Backend processes emit structured logs with request/correlation identifiers;
  responses carry `X-Request-ID` and `X-Correlation-ID`. BFF propagates request
  identifiers to the backend. The internal backend `/healthz` and BFF `/healthz`
  are the process liveness endpoints; Compose L7 health checks use the document
  and SPA health paths.
- The API exposes an in-process Prometheus metrics snapshot and optional
  protection counters. No bundled Prometheus/Grafana dashboards are included;
  production must provide the dashboards/alerts listed in
  [OBSERVABILITY_AND_RUNBOOKS.md](../OBSERVABILITY_AND_RUNBOOKS.md).
- Async job statuses are `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, and
  `CANCELLED`. Failed jobs are counted by maintenance/pruning metrics and have a
  dead-letter/retry recovery procedure in
  [TROUBLESHOOTING.md](../TROUBLESHOOTING.md).
- PDF rendering: `PDF_METHOD=pdfshift` requires a valid API key; `pdfshift` or
  `chromium` may fail at request time. HTML export is always available as the
  user-facing fallback. Backend startup PDF findings are warnings; the deployment
  configuration gate still requires a valid PDF path.
- AI provider: `gemini` or `openai_compatible`; outbound calls are blocked unless
  `ALLOW_EXTERNAL_AI=true`. An admin can inspect configuration and run a live
  probe in **Admin -> AI/PDF Health**.

## Release and recovery boundary

- Release artifacts are immutable images bound to a release manifest and commit
  SHA. The active pipeline is GHCR build/signature verification, prerelease
  evidence, and `promote-production.yml`; rollback selects a previous verified
  release rather than rebuilding.
- Provider-backed backup/restore, isolated restore, measured RPO/RTO, a live
  rollback rehearsal, and named owners remain gated external evidence. See
  [migration-rollback-runbook.md](../migration-rollback-runbook.md) and
  [OPS_READINESS_AND_RECOVERY_GUIDE.md](../OPS_READINESS_AND_RECOVERY_GUIDE.md).
- ADR-002 freezes non-critical engineering until a completed pilot evidence
  record exists. Architecture descriptions here are current implementation
  facts, not authorization to start frozen work.
- Direct production database restore is disabled in the runtime (always `403`);
  provider restore is the production recovery path.

## Change guardrails

When changing the API contract, run the generation pipeline and checks documented
in the [justfile](../../justfile) and [CODEBASE_MAP.md](CODEBASE_MAP.md). When
changing auth, CORS, allowlisting, route signing, or migrations, update the
corresponding runbook and BFF/auth contract tests in the same change. Keep this
document factual: if a UI path, lifecycle control, or deployment mode is not
wired, say so rather than describing an intended future state as current.

Historical architecture material is archived under [ARCHITECTURE_BACKLOG.md](ARCHITECTURE_BACKLOG.md)
and [PRE_SAAS_ARCHITECTURE_BACKLOG.md](PRE_SAAS_ARCHITECTURE_BACKLOG.md) and is
not an execution plan.
