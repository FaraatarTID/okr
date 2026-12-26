# OKR Tracker

**Atlas** is a strategy and execution workspace for running **Objectives and Key
Results (OKRs)** — outcome objectives paired with measurable key results — while
keeping strategic change work separate from **business-as-usual (BAU)** operations:
the recurring work that keeps existing services running.

It is for teams and organizations that need measurable outcome tracking,
auditable review cycles, and a dedicated deployment per customer. The same
repository supports local development and self-hosting by one organization.
The supported managed model is **single-tenant**: one dedicated application
environment and database per customer. Managed SaaS provisioning automation is
not part of the current build; see [ADR-002](docs/ADR-002-pilot-validation-gates-engineering.md)
and [Deployment Intent](#deployment-intent).

> **Project status (as of 2026-12-26):** Non-critical engineering is frozen by
> [ADR-002](docs/ADR-002-pilot-validation-gates-engineering.md) until a completed
> pilot evidence record exists; none does yet
> ([Pilot Evidence Records](docs/pilots/README.md)). The five external decisions
> that gate production operations and real customer data remain open, with no
> accountable owners or dates assigned, in the
> [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md).

## Start Here

- **Understand the product and the BAU boundary:** [Design philosophy](docs/DESIGN_PHILOSOPHY.md), [Glossary](docs/GLOSSARY.md), [OKR/BAU boundary guide](docs/OKR_BAU_BOUNDARY_GUIDE.md).
- **Run it locally with synthetic data:** [Quickstart: disposable local stack](#quickstart-disposable-local-stack).
- **Run it without Docker:** [Quickstart: local processes](#quickstart-local-processes).
- **Deploy and operate it:** [Quickstart: self-hosted Docker Compose](#quickstart-self-hosted-docker-compose), [Deployment Guide](DEPLOYMENT.md), and [Deployment Intent](#deployment-intent).
- **See what is currently open:** [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) and the [pilot-validation decision record](docs/ADR-002-pilot-validation-gates-engineering.md).
- **Browse every guide:** [Documentation HQ](#documentation-hq).

## What This Product Is

Atlas is an enterprise-oriented OKR platform, not a personal to-do tracker. A
typical team uses it for:

- defining Objectives and measurable Key Results for a cycle;
- tracking baseline (starting value), current value, target, and deadline for
  each Key Result;
- running weekly check-ins, reviews, and retrospectives;
- reviewing strategy health, owner accountability, and execution risk;
- planning deliberate change work as **Initiatives** (execution work attached
  to a Key Result).

### What It Is Not

- A BAU work manager, deadline tracker, or project board replacement.
- A reporting tool where activity volume substitutes for outcome evidence.
- A system that uses Initiative count, status, or effort as Key Result progress.

### Current Scope Boundaries

- Authentication is password-based. Production requires database-backed security
  and session state; OIDC/SSO login is not wired end to end (only the token
  verifier exists).
- The SPA Inspector does not yet expose lifecycle-state, score-mode, Key Result
  weight, or final-reflection editors. Newly created Objectives and Key Results
  remain `DRAFT` until their lifecycle state is changed through the supported
  API/admin path.
- AI is advisory: it does not change Key Result progress, and report AI summaries
  are view-only rather than persisted or included in PDF/HTML export.

### Why OKR and BAU Stay Separate

Teams can look busy while strategic performance does not improve. That happens
when routine operations (BAU) are mistaken for OKR progress and leadership makes
decisions from activity volume instead of outcome change.

The non-negotiable rule is simple:

- **BAU** keeps current operations running; track it in existing operational
  systems such as ticketing, project boards, or operations notes.
- **OKR** changes a performance baseline; track it in Atlas with measurable
  before/after movement.
- **Completion of BAU work or an Initiative is never, by itself, Key Result
  progress.** Progress evidence requires a measured change in a key performance
  indicator (KPI).

Use this quick test before entering an update:

> If the work keeps current operations running, it is BAU.
> If the work is intended to shift a KPI baseline, it is OKR work.

| Example | Classification | Where it belongs |
| --- | --- | --- |
| "Close daily support tickets within the agreed service level." | BAU | Ticketing or operations system. |
| "Hold weekly sync meetings." | BAU | Manager routine or project plan outside the app. |
| "Update the dashboard every day." | BAU | Operational hygiene, not strategic progress. |
| "Reduce average ticket resolution time from 36h to 12h this quarter." | OKR | Atlas, as a Key Result with baseline, target, and measured check-ins. |

See [OKR_BAU_BOUNDARY_GUIDE.md](docs/OKR_BAU_BOUNDARY_GUIDE.md) for the full
policy.

## Core Concepts

- **Atlas:** the main in-app workspace after sign-in (Focus Initiative, Focus
  Map, and Inspector).
- **Goal:** the narrative strategic intent behind one or more Objectives.
- **Objective:** the concrete outcome a team commits to for a cycle.
- **Key Result:** a measurable proof line for an Objective, with a baseline,
  current value, target, unit, and deadline.
- **Cycle:** the review period, typically a quarter, for a set of Objectives and
  Key Results.
- **Initiative:** deliberate change work attached to a Key Result. Each
  Initiative tracks estimated time and an `effort_ratio` (time spent versus
  estimate), which may exceed 100. Effort and Initiative status are execution
  signals only: they never feed Key Result, Objective, or Goal outcome scores.
- **Outcome progress:** comes exclusively from measured Key Result values and
  check-ins, never from activity or Initiative volume.

See the [Glossary and writing standard](docs/GLOSSARY.md) for definitions and
wording guidance.

## First 5 Minutes in Atlas

1. Sign in and open Atlas.
2. Use **Cycle** to choose a cycle when your role allows it; members follow the
   managed active cycle resolved for their scope.
3. Open an Objective or Key Result in Focus Map and switch lenses (`Focus`,
   `Health`, `Owner`) to review priorities.
4. Set an estimated time on an Initiative, start its timer, then stop it with a
   short summary. The resulting `effort_ratio` is an execution signal, not
   outcome progress.
5. When AI is configured, use **AI Analysis** below Focus Map to analyze
   in-scope Key Results, then open a Key Result's Inspector to review its stored
   analysis.

## Quickstart: Disposable Local Stack

The fastest safe way to explore the product with synthetic data. It uses the
existing PostgreSQL-backed stack under an isolated Compose project named
`okr-dev`.

Prerequisites: [just](https://github.com/casey/just), `uv`, Node.js with npm, and
Docker with Compose.

```bash
just install
just dev-reset
just dev-status
```

What starts (default URLs; `just dev-status` reports the actual ports if a
default was already in use):

- Web UI: `http://127.0.0.1:3000`
- BFF (backend-for-frontend) health: `http://127.0.0.1:3001/healthz`
- Backend API health: `http://127.0.0.1:8100/healthz`

The login username is `admin`. `just dev-reset` generates a temporary password
unless `OKR_DEV_ADMIN_PASSWORD` is set, and prints the login password only in the
invoking terminal. Set `OKR_DEV_ADMIN_PASSWORD` before running it to choose a
stable local password.

`just dev-reset` rebuilds only the `okr-dev` environment and synthetic OKR
hierarchy. `just dev-seed` repairs or adds the synthetic hierarchy without
deleting the database; `just dev-clean` removes the disposable environment.

This workflow is for synthetic local data only and does not replace a production
release, backup, restore, or deployment procedure. It uses the same Compose file
as the self-hosted stack, so Docker Compose may still interpolate values from
`deploy/docker/.env`; do not keep production credentials or real-data settings
in that file while using `okr-dev`.

## Quickstart: Local Processes

Requirements: `just`, `uv`, Node.js with npm, a reachable PostgreSQL database,
and a database user allowed to run migrations. `OKR_DATA_ACCESS_MODE` must be
`database`.

For a disposable local development setup, export these values in every terminal
that runs the API, worker, or BFF (the `DATABASE_URL` alias is also accepted):

```bash
export OKR_ENV=development
export OKR_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME"
export OKR_ALLOW_NON_SUPABASE_DB=true
export OKR_BACKEND_SECURITY_STATE_BACKEND=database
export OKR_BACKEND_HOST=127.0.0.1
export BFF_HOST=127.0.0.1
export OKR_BACKEND_SERVICE_TOKEN="local-dev-token"
export OKR_BACKEND_SIGNING_SECRET="local-dev-signing-secret"
export OKR_BACKEND_API_URL="http://127.0.0.1:8100"
```

```powershell
$env:OKR_ENV="development"
$env:OKR_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME"
$env:OKR_ALLOW_NON_SUPABASE_DB="true"
$env:OKR_BACKEND_SECURITY_STATE_BACKEND="database"
$env:OKR_BACKEND_HOST="127.0.0.1"
$env:BFF_HOST="127.0.0.1"
$env:OKR_BACKEND_SERVICE_TOKEN="local-dev-token"
$env:OKR_BACKEND_SIGNING_SECRET="local-dev-signing-secret"
$env:OKR_BACKEND_API_URL="http://127.0.0.1:8100"
```

`OKR_ALLOW_NON_SUPABASE_DB=true` permits the non-Supabase local PostgreSQL
connection above; set it to `false` only for a Supabase PostgreSQL target using
its transaction-pooler URL. `OKR_ENV=development` relaxes production-only
validation and must never be used for a shared or production environment. The
API and BFF must use the same service token and signing secret. Leave
`BFF_SESSION_SECRET` unset only in local development, where the BFF generates a
random per-process secret; set a strong value of at least 32 characters for
shared or non-development runtimes. For an empty local database, development
bootstrap credentials are `admin` / `admin` when
`OKR_BOOTSTRAP_ADMIN_PASSWORD` is unset.

This example sets `OKR_BACKEND_SECURITY_STATE_BACKEND=database`, matching the
production requirement for shared security state (rate limits, nonces, and
session registration). Leave it unset only for a single-process development
run that accepts the in-memory default and state loss on restart.

Install dependencies once, then run each long-lived process in its own terminal
with the exported environment above:

```bash
just install
```

```bash
# Terminal 1: backend API
uv run python -m backend_app.run_api
# Terminal 2: background worker
uv run python -m backend_app.worker
# Terminal 3: BFF
npm run dev --workspace spa-bff
# Terminal 4: Next.js web
npm run dev --workspace spa-web -- -H 127.0.0.1
```

`backend-api` and `backend-worker` apply pending Alembic migrations at startup
through `init_database()`. See [spa-bff/README.md](spa-bff/README.md) and the
[Configuration Reference](docs/CONFIG_REFERENCE.md) for the full environment
contract.

On Windows, `scripts/windows/run_hybrid_app_local.bat` wraps this local
multi-process path, and `scripts/windows/run_hybrid_app.bat` wraps the Docker
Compose application services. The local launcher defaults
`OKR_LOCAL_DB_FALLBACK=true` and can silently choose a local SQLite database when
PostgreSQL is unreachable; set `OKR_LOCAL_DB_FALLBACK=false` when PostgreSQL is
required. See the [launcher command matrix](docs/launcher-command-matrix.md) for
supported and retired launchers. If startup fails, review local logs under
`tmp/local-hybrid-logs/` and the [troubleshooting guide](docs/TROUBLESHOOTING.md).

Success check: the UI at `http://127.0.0.1:3000` shows the login screen, and
signing in opens Atlas.

## Quickstart: Self-Hosted Docker Compose

Prerequisites: Docker Engine or Docker Desktop with Compose v2, and `uv` (or a
Python 3.11 environment with the repository dependencies) for the configuration
check.

```bash
cp deploy/docker/.env.example deploy/docker/.env
```

On PowerShell, use `Copy-Item deploy/docker/.env.example deploy/docker/.env`
instead. Edit `deploy/docker/.env` before validating:

- Set `OKR_DATABASE_URL` to
  `postgresql+psycopg://okr:okr_dev_password@postgres:5432/okr` for the bundled
  `postgres` service, or to a provisioned PostgreSQL URL.
- For the bundled PostgreSQL or another non-Supabase provider, set
  `OKR_ALLOW_NON_SUPABASE_DB=true`. For a Supabase PostgreSQL deployment, set it
  to `false` and use the Supabase transaction-pooler URL. The provider flag is
  not a permission to share a database across organizations.
- Replace the placeholder `OKR_BACKEND_SERVICE_TOKEN`,
  `OKR_BACKEND_SIGNING_SECRET`, `BFF_SESSION_SECRET`, and
  `OKR_BOOTSTRAP_ADMIN_PASSWORD` values with strong, unique values. The service
  token and signing secret must differ; the API, worker, and BFF must share the
  same values (the Compose file passes them through).
- For PDF export, set `PDFSHIFT_API_KEY` (the default `PDF_METHOD=pdfshift`).
  `PDF_METHOD=chromium` requires a custom image built with
  `--build-arg INSTALL_BROWSER_GROUP=true` and a Chromium executable provided
  through `OKR_CHROMIUM_EXECUTABLE_PATH`; the bundled image includes neither. A
  missing renderer logs a warning and leaves HTML export available; see
  [troubleshooting](docs/TROUBLESHOOTING.md).

```bash
uv run python scripts/check_deploy_config.py --mode runtime --env-file deploy/docker/.env
docker compose -f deploy/docker/docker-compose.yml up -d --build
```

The check must pass before startup. With Compose's bundled PostgreSQL, a
provider warning about the URL not being a Supabase transaction pooler is
expected once `OKR_ALLOW_NON_SUPABASE_DB=true` is set. Values for the bundled
database are for local/self-hosted trials only; use the target environment's
database and secrets for a real deployment.

Docker Compose starts the five-service stack:

- `postgres`
- `backend-api`
- `backend-worker`
- `spa-bff`
- `spa-web`

`just start`, `just health`, and `just stop` wrap this Compose stack once
`.env` is configured. `just start` starts only `backend-api`, `backend-worker`,
`spa-bff`, and `spa-web`; it does not start the bundled `postgres` service.
Start `postgres` separately (or use the full `docker compose ... up -d --build`
command above) when using the bundled database.

On startup, `backend-api` and `backend-worker` invoke `init_database()`, which
runs pending Alembic migrations and validates schema enum labels. The promoted
image set, migration state, and rollback compatibility remain release controls;
see [Release Path](#release-path) and the [migration runbook](docs/migration-rollback-runbook.md).

Success check: `docker compose -f deploy/docker/docker-compose.yml ps` shows the
services running, the UI is reachable at the configured host and port, and
signing in opens Atlas. This configuration sets `BFF_COOKIE_SECURE=true`; use
HTTPS for non-loopback access (a local `http://localhost:3000` trial is fine). If
startup fails, inspect
`docker compose -f deploy/docker/docker-compose.yml logs backend-api backend-worker`.

For deployment hardening, secrets, ingress, rollback, and recovery, read the
[Configuration Reference](docs/CONFIG_REFERENCE.md),
[External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md), and the
release runbooks under [Deployment Intent](#deployment-intent).

## Development and Testing

`justfile` at the repository root is the canonical cross-platform command
surface. Typical commands:

```bash
just install       # uv sync --group dev + npm ci
just test          # pytest + JavaScript workspace tests
just lint          # Ruff + ESLint
just typecheck     # SPA (single-page application) and BFF TypeScript checks
just build         # build both JavaScript workspaces
just contracts     # repo contract checks
just check         # lint + typecheck + test + contracts
```

If you have the `pre-commit` CLI installed separately (`just install` does not
install it), run:

```bash
pre-commit run --all-files
```

Other direct checks:

```bash
uv run python scripts/check_docs_hq_links.py
uv run pytest -q
uv run python scripts/perf_hotpaths.py
```

Run the Playwright SPA happy path when needed:

```bash
OKR_RUN_PLAYWRIGHT_SPA_E2E=1 uv run pytest -q tests/test_e2e_playwright_spa_login_to_atlas.py
```

The test starts its own temporary SQLite-backed application stack, so it does
not require the Compose stack. On PowerShell, set the variable with
`$env:OKR_RUN_PLAYWRIGHT_SPA_E2E="1"` before running pytest. Install Chromium
once with `uv run playwright install chromium` if needed.

Generated artifacts (`pytest-results*.xml`, `coverage/`, `.next/`, `dist/`,
`*.tsbuildinfo`, `.cache/`, Python caches, local `.env` files, `tmp/`, and
`logs/`) are git-ignored, and continuous integration (CI) fails if they are
tracked. Examples of intentional tracked environment templates (`.env.example`)
are excepted.

## Repository Layout and Tooling

| Path | Purpose |
| --- | --- |
| `backend_app/` + `src/` | FastAPI backend, worker, domain logic, and shared Python modules |
| `spa-bff/` | Node.js browser-facing BFF (backend-for-frontend): session mediation, allowlisted proxy, request signing |
| `spa-web/` | Next.js SPA (single-page application): Atlas workspace and browser state |
| `alembic/` + `src/models.py` | Schema migrations and persistence models |
| `tests/` | Python unit, contract, resilience, performance, and Playwright E2E tests |
| `deploy/` | Docker Compose, image build files, and Darkube candidate deployment assets |
| `.github/workflows/` | CI, image publishing, pre-release, and production-promotion workflows |
| `scripts/` | Development, verification, evidence, and operational tooling |
| `docs/` | Product guides, architecture records, plans, runbooks, and templates |

Dependency and command rules:

- Python dependencies are declared in the root `pyproject.toml` and resolved
  with `uv` (`uv.lock` is the lockfile). `backend_app/requirements.txt` is a
  generated compatibility export; do not edit it by hand.
- JavaScript services are npm workspaces declared in the root `package.json`.
  `package-lock.json` at the root is the single lockfile for both `spa-bff/` and
  `spa-web/`. Do not run `npm install` inside a service directory; it creates a
  second lockfile that CI and Docker do not use.
- Use `npm ci` from the root for installation and
  `npm run <script> --workspace <service>` or
  `npm --prefix <service> run <script>` for a single service.

## Deployment Intent

The supported production design is `spa-web` plus `spa-bff` in front of private
`backend-api` and `backend-worker` services, backed by PostgreSQL. The supported
managed model is **single-tenant**: each customer receives a dedicated
application environment and database. Shared-database multi-tenancy and
PostgreSQL row-level security are rejected by
[ADR-001](docs/ADR-001-multitenant-data-access-boundary.md).

The browser reaches backend behavior only through `spa-bff`; browser reads,
writes, and heavy jobs are backend-owned. There is no in-process Python HTTP
client, embedded backend launcher, or supported `supabase_api`/Streamlit path.
Password login is implemented, and production requires database-backed security
and session state; OIDC/SSO login is not wired end to end.

Current procedures are in the [Deployment Guide](DEPLOYMENT.md),
[Configuration Reference](docs/CONFIG_REFERENCE.md), the
[Prerelease Runbook](docs/saas/prerelease-runbook.md), the
[Release Go/No-Go Checklist](docs/saas/release-go-no-go-checklist.md), and the
[Migration and Rollback Runbook](docs/migration-rollback-runbook.md).
Provider-specific deployment guidance remains incomplete and is tracked in the
[External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md).

### Release Path

The intended release path is:

1. **CI build and test:** build immutable images from one commit and produce the
   release manifest with image digests and source commit identity.
2. **Staging deployment:** deploy those exact commit-SHA images to the staging
   environment for the selected provider.
3. **Staging evidence gate:** run health, migration-state, authentication, BFF,
   and smoke checks; do not promote a failing image.
4. **Signature and approval:** verify GitHub Container Registry (GHCR) image
   signatures and obtain protected production approval.
5. **Production promotion:** promote the same digest-pinned images without
   rebuilding. Run the controlled release migration step (`alembic upgrade head`)
   before promotion and verify schema and rollback compatibility for the
   promoted image set. `backend-api` and `backend-worker` also apply pending
   migrations at startup as a safety net, not as a substitute for the release
   step.
6. **Rollback readiness:** retain the previous known-good release and use the
   documented image-based rollback procedure if verification fails.

Staging and production must run the same digest-pinned image references.
Configuration and secrets are injected by the target environment and never
baked into images. The local `docker compose up -d --build` path is for local
development, not a production release procedure. This path describes the
intended controls; provider evidence and external decisions must be closed
before it is used for production traffic.

### Security Defaults for Production

- Keep `backend-api` and `backend-worker` private; expose only the browser-facing
  entrypoints through the approved topology.
- Production requires token and request-signing enforcement,
  `OKR_BACKEND_SECURITY_STATE_BACKEND=database`, and `BFF_COOKIE_SECURE=true`.
  Do not relax these controls.
- Set strong, unique values for `OKR_BACKEND_SERVICE_TOKEN` (at least 24
  characters), `OKR_BACKEND_SIGNING_SECRET` (at least 32 characters), and
  `BFF_SESSION_SECRET` (at least 32 characters), plus a strong
  `OKR_BOOTSTRAP_ADMIN_PASSWORD`. The service token and signing secret must
  differ.
- Use a least-privilege database role, not `postgres`.
- Keep fail-open toggles disabled in production.
- Keep `ALLOW_EXTERNAL_AI=false` unless policy-approved.
- Direct database restore remains blocked in production; use approved
  provider-supported backup and restore procedures.
- Never store credentials, cookies, connection strings, or raw customer data in
  the repository or evidence artifacts.

See the authoritative [Configuration Reference](docs/CONFIG_REFERENCE.md) and
[BFF security review](docs/bff-security-review.md).

### External Decisions and Production Readiness

Provider-backed backup and restore (including selection of the provider),
measured recovery point objective (RPO) and recovery time objective (RTO), a live
paired rollback rehearsal, a named operations owner, and explicit real-data
approval require decisions or evidence outside this repository. They remain open
in the [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md): no
accountable owners are named and no dates are set.

`just saas-evidence` runs the fail-closed Phase 1 evidence check. It is expected
to fail until provider evidence, recovery and rollback results, a named
operations owner, real-data approval, and the attestation secret are present.
Real customer data onboarding remains blocked until those gates are recorded; a
green build or test run does not satisfy them.

## Documentation HQ

Use this index to find current guidance; the
[Documentation Lifecycle](docs/DOCUMENTATION_LIFECYCLE.md) is the full registry.
For a first visit, use [Start Here](#start-here) above.

### Product and Roles

- [Working Guide](docs/WORKING_GUIDE.md) — project posture, workstreams, and local environment facts.
- [Glossary and writing standard](docs/GLOSSARY.md) — OKR vocabulary and wording guidance.
- [Design philosophy and the BAU boundary](docs/DESIGN_PHILOSOPHY.md) — why Atlas is a strategy cockpit.
- [User Guide](docs/USER_GUIDE.md) — member workflows and daily Atlas use.
- [Manager Playbook](docs/MANAGER_PLAYBOOK.md) — manager cadence, coaching, and pilot-to-scale discipline.
- [Admin Guide](docs/ADMIN_GUIDE.md) — administration, users, teams, cycles, backups, and audit.
- [AI Features Guide](docs/AI_FEATURES_GUIDE.md) — AI analysis behavior and policy boundaries.
- [OKR Lifecycle Guide](docs/OKR_LIFECYCLE_GUIDE.md) — lifecycle states, transitions, and the current API/admin path where the SPA has no editor.

### Rollout, Pilots, and Templates

- [OKR Rollout Guide](docs/OKR_ROLLOUT_GUIDE.md) — rollout model, pilot design, and scaling; execution remains gated by ADR-002.
- [OKR and BAU boundary guide](docs/OKR_BAU_BOUNDARY_GUIDE.md) — separation policy and review rules.
- [Pilot Evidence Records](docs/pilots/README.md) — completed pilot records; currently none.
- Pilot and rollout templates: [Rollout Charter](docs/templates/OKR_ROLLOUT_CHARTER_TEMPLATE.md), [Readiness Checklist](docs/templates/OKR_ROLLOUT_READINESS_CHECKLIST.md), [Pilot Retrospective Survey](docs/templates/OKR_PILOT_RETRO_SURVEY_TEMPLATE.md), [Pilot Evidence Record](docs/templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md), and [BAU Release Log](docs/templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md).

### Current Work and Decisions

- [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) — **authoritative** register of open work, sequencing, and acceptance tests; status gated by ADR-002.
- [ADR-002: Pilot Validation Gates Further Engineering](docs/ADR-002-pilot-validation-gates-engineering.md) — engineering freeze and reopening gate.
- [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md) — provider, RPO/RTO, rollback, ownership, and real-data decisions.
- [ADR-001: Multi-Tenant Data Access Boundary](docs/ADR-001-multitenant-data-access-boundary.md) — rejected shared-database model; single-tenant isolation remains the only supported managed model.
- [Operating model decision](docs/operating-model-decision.md) — product operating model and boundaries.
- [Enterprise SaaS Roadmap](docs/architecture/ENTERPRISE_SAAS_ROADMAP.md) — source of intent, gated by ADR-002.

### Architecture

- [Architecture](docs/architecture/ARCHITECTURE.md) — how the system fits together.
- [Codebase Map](docs/architecture/CODEBASE_MAP.md) — where code lives and ownership boundaries.
- [Architecture boundaries](docs/architecture-boundaries.md) — module and service boundary rules.
- [Identity binding](docs/identity-binding.md) — external identity and binding contract.
- [OpenAPI contract sync](docs/openapi-contract-synchronization.md) — generated client and server contract workflow.

### Deployment, Operations, and Recovery

- [Deployment Guide](DEPLOYMENT.md) — supported deployment model, services, configuration, release, and recovery procedures.
- [Configuration Reference](docs/CONFIG_REFERENCE.md) — authoritative runtime configuration.
- [Troubleshooting](docs/TROUBLESHOOTING.md) — incident diagnosis and common failures.
- [Observability and Runbooks](docs/OBSERVABILITY_AND_RUNBOOKS.md) — health checks, logs, and incident response.
- [Operations Readiness and Recovery Guide](docs/OPS_READINESS_AND_RECOVERY_GUIDE.md) — recovery and retention drills.
- [Migration and Rollback Runbook](docs/migration-rollback-runbook.md) — schema migration and application rollback.
- [Prerelease Runbook](docs/saas/prerelease-runbook.md) — staging and pre-release procedure; provider selection remains open.
- [Release Go/No-Go Checklist](docs/saas/release-go-no-go-checklist.md) — release readiness gates.
- [Provider Evidence Checklist](docs/saas/provider-evidence-checklist.md) — sanitized provider evidence capture.
- [Hamravesh Backup Onboarding](docs/saas/hamravesh-backup-onboarding.md) — candidate-provider backup and restore onboarding.
- [GHCR deployment assets](deploy/ghcr/README.md) — image publication and deployment assets.
- [Launcher Command Matrix](docs/launcher-command-matrix.md) — supported local launchers and retired commands.
- [Quality Gate Baseline](docs/QUALITY_GATE_BASELINE.md) — quality-gate policy and recorded exceptions.

### Security and Release Controls

- [BFF Security Review](docs/bff-security-review.md)
- [BFF Boundary ADR](docs/bff-boundary-adr.md)
- [Client IP Trust ADR](docs/client-ip-trust-adr.md)
- [BFF Release Runbook](docs/BFF_RELEASE_RUNBOOK.md)
- [BFF Runtime Release Gate](docs/BFF_RUNTIME_RELEASE_GATE.md)

### History and Documentation Policy

- [Documentation Lifecycle](docs/DOCUMENTATION_LIFECYCLE.md) — documentation policy and complete registry.
- [Architecture status ledger](docs/architecture-status.md) — historical pre-SaaS `P0-00`…`P0-06` record; current status is in the engineering plan.
- [Architecture backlog](docs/architecture/ARCHITECTURE_BACKLOG.md) — superseded as a work plan by ADR-001; relevant open performance work is in the engineering plan.
- [Pre-SaaS architecture backlog](docs/architecture/PRE_SAAS_ARCHITECTURE_BACKLOG.md) — archived completion record.
- Historical engineering records: [earlier architecture cycle archive](docs/archive/architecture-2026-08-31/README.md), [legacy remaining engineering execution plan](docs/superpowers/plans/2026-09-23-remaining-engineering-execution.md), [engineering plan detail notes](docs/archive/engineering-plan-detail-2026-12-08.md), [previous remaining engineering register](docs/archive/remaining-engineering-plan-historical-2026-12-26.md), [runtime entrypoint contract](docs/runtime-entrypoint-contract.md), [pre-SaaS migration/rehearsal record](docs/archive/migration-rollback-pre-saas-rehearsal-2026-09.md), and [architecture ledger retro notes](docs/archive/architecture-status-detail-2026-12-08.md).
- [Completed plan records](docs/superpowers/plans/) — implementation history, not current work instructions. Agent working records are local working state under `.superpowers/`; decisions that mattered are recorded in the [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) and architecture records.
