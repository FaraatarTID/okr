# OKR Tracker

**Atlas** is a strategy and execution workspace for running Objectives and Key
Results (OKRs) while keeping strategic change work separate from business-as-usual
(BAU) operations.

It is designed for teams and enterprises that need measurable outcome tracking,
auditable review cycles, and an isolated deployment per customer. The same
repository runs locally for development, on-premise for a single team, or as a
single-tenant managed deployment.

> **Project status (2026-12-26):** Non-critical engineering is paused by
> [ADR-002](docs/ADR-002-pilot-validation-gates-engineering.md) pending a
> completed pilot evidence record. The five external decisions that gate
> production operations and real customer data are open in the
> [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md). No completed
> pilot record exists yet: [Pilot Evidence Records](docs/pilots/README.md).

## Start Here

- **Understand the product and the BAU boundary:** [Design philosophy](docs/DESIGN_PHILOSOPHY.md), [Glossary](docs/GLOSSARY.md), [OKR/BAU boundary guide](docs/OKR_BAU_BOUNDARY_GUIDE.md).
- **Run it locally in one command path:** [Quickstart: disposable local stack](#quickstart-disposable-local-stack).
- **Run it without Docker:** [Quickstart: local processes](#quickstart-local-processes).
- **Deploy it yourself:** [Quickstart: self-hosted Docker Compose](#quickstart-self-hosted-docker-compose) and [DEPLOYMENT.md](DEPLOYMENT.md).
- **See what is currently open:** [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) and [ADR-002](docs/ADR-002-pilot-validation-gates-engineering.md).
- **Browse every guide:** [Documentation HQ](#documentation-hq).

## What This Product Is

Atlas is an enterprise-oriented OKR platform, not a personal task tracker. A
typical team uses it for:

- defining Objectives and measurable Key Results for a cycle;
- tracking baseline, current, target, and deadline for each Key Result;
- running weekly check-ins, reviews, and retrospectives;
- reviewing strategy health, owner accountability, and execution risk;
- capturing deliberate change work as Initiatives tied to Key Results.

The first SaaS operating model is **single-tenant**: each enterprise receives an
isolated application environment and a dedicated database. Shared-database
multi-tenancy and PostgreSQL row-level security are explicitly rejected by
[ADR-001](docs/ADR-001-multitenant-data-access-boundary.md).

### What It Is Not

- A BAU work manager, deadline tracker, or project board replacement.
- A place to store routine operational tasks.
- A reporting tool where activity volume substitutes for outcome evidence.
- A system that uses Initiative count, status, or effort as Key Result progress.

### Why OKR and BAU Stay Separate

Teams can look busy while strategic performance does not improve. That happens
when routine operations (BAU) are mistaken for OKR progress and leadership makes
decisions from activity volume instead of outcome change.

The non-negotiable rule is simple:

- **BAU** keeps current operations running; track it in your existing ERP,
  ticketing, project board, or operations notes.
- **OKR** changes a performance baseline; track it in Atlas with measurable
  before/after movement.
- **Completion of a BAU task or Initiative is never, by itself, Key Result
  progress.** Progress evidence requires a measurable KPI delta.

Use this quick test before entering an update:

> If the work keeps current operations running, it is BAU.
> If the work is intended to shift a KPI baseline, it is OKR work.

| Example | Classification | Where it belongs |
| --- | --- | --- |
| "Close daily support tickets within SLA." | BAU | Ticketing or operations system. |
| "Hold weekly sync meetings." | BAU | Manager routine or project plan outside the app. |
| "Update the dashboard every day." | BAU | Operational hygiene, not strategic progress. |
| "Reduce average ticket resolution time from 36h to 12h this quarter." | OKR | Atlas, as a Key Result with baseline, target, and measured check-ins. |

See [OKR_BAU_BOUNDARY_GUIDE.md](docs/OKR_BAU_BOUNDARY_GUIDE.md) for the full
policy.

## Core Concepts

- **Atlas:** the main in-app workspace after sign-in (Focus Initiative, Focus
  Map, and Inspector).
- **Objective and Key Result:** a qualitative strategic objective paired with
  measurable Key Results that define baseline, current value, target, and
  deadline.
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
2. Select your cycle (managers and admins) or continue in the manager-assigned
   cycle (members).
3. Open an Objective or Key Result in Focus Map and switch lenses (`Focus`,
   `Health`, `Owner`) to review priorities.
4. Start an Initiative timer, set an estimated time, then stop it with a short
   summary. The resulting `effort_ratio` is an execution signal, not outcome
   progress.
5. Use the AI Analysis action below Focus Map to analyze Key Results and review
   results in their Inspector modals.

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

What starts:

- Web UI: `http://127.0.0.1:3000`
- BFF health: `http://127.0.0.1:3001/healthz`
- Backend API health: `http://127.0.0.1:8100/healthz`

The default login is `admin`. `just dev-reset` generates a temporary password
and prints it only in the invoking terminal. Set `OKR_DEV_ADMIN_PASSWORD` before
running it to choose a stable local password.

`just dev-reset` rebuilds only the `okr-dev` environment and synthetic OKR
hierarchy. `just dev-seed` repairs or adds the synthetic hierarchy without
deleting the database; `just dev-clean` removes the disposable environment.

This workflow is for synthetic local data only. It does not read production
configuration, create customer data, or replace a production release, backup,
restore, or deployment procedure.

## Quickstart: Local Processes

Requirements: a reachable PostgreSQL database and a configured database URL.
`OKR_DATA_ACCESS_MODE` accepts only `database`; the former `supabase_api`
HTTPS data-access mode has been removed.

Set the database URL (the `DATABASE_URL` alias is also accepted):

```bash
export OKR_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME"
```

```powershell
$env:OKR_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME"
```

Install dependencies and apply migrations:

```bash
just install
uv run alembic upgrade head
```

Then run each long-lived process in its own terminal:

```bash
uv run python -m backend_app.run_api
uv run python -m backend_app.worker
npm run dev --workspace spa-bff
npm run dev --workspace spa-web
```

The BFF requires `OKR_BACKEND_API_URL` (for example
`http://127.0.0.1:8100`), `OKR_BACKEND_SERVICE_TOKEN`, and
`OKR_BACKEND_SIGNING_SECRET`; set `BFF_SESSION_SECRET` outside development. The
API and BFF must share the same token and signing secret. See
[spa-bff/README.md](spa-bff/README.md) and the
[Configuration Reference](docs/CONFIG_REFERENCE.md) for the full environment
contract.

On Windows, `scripts/windows/run_hybrid_app_local.bat` wraps the local
multi-process path, and `scripts/windows/run_hybrid_app.bat` wraps the Docker
Compose stack. See the [launcher command matrix](docs/launcher-command-matrix.md)
for all supported and retired launchers.

The former `supabase_api` mode is removed; PostgreSQL is the supported path.
For Windows launchers and legacy local startup commands, see the
[launcher command matrix](docs/launcher-command-matrix.md). If startup fails,
review local logs under `tmp/local-hybrid-logs/` and the
[troubleshooting guide](docs/TROUBLESHOOTING.md).

Success check: the UI at `http://127.0.0.1:3000` shows the login screen, and
signing in opens Atlas.

## Quickstart: Self-Hosted Docker Compose

Prerequisites: Docker Engine or Docker Desktop with Compose v2, and the
repository checked out.

```bash
cp deploy/docker/.env.example deploy/docker/.env
python scripts/check_deploy_config.py --mode runtime --env-file deploy/docker/.env
docker compose -f deploy/docker/docker-compose.yml up -d --build
```

On PowerShell, use `Copy-Item deploy/docker/.env.example deploy/docker/.env` in
place of `cp`. Docker Compose starts the primary production-shape stack:

- `postgres`
- `backend-api`
- `backend-worker`
- `spa-bff`
- `spa-web`

The stack uses the local PostgreSQL service by default when
`OKR_DATABASE_URL` is not provided. This keeps local integration aligned with
production PostgreSQL behavior. `just start`, `just health`, and `just stop`
wrap the Compose stack once `.env` is configured.

Migrations are an explicit release operation, not an application startup side
effect. Run them with the release procedure, for example `uv run alembic
upgrade head` against the provisioned environment.

Success check: `docker compose -f deploy/docker/docker-compose.yml ps` shows the
services running, the UI is reachable at the configured host and port, and
signing in opens Atlas.

For deployment hardening, secrets, ingress, rollback, and recovery, read
[DEPLOYMENT.md](DEPLOYMENT.md),
[DEPLOYMENT_OPERATIONS_GUIDE.md](docs/DEPLOYMENT_OPERATIONS_GUIDE.md), and the
[Configuration Reference](docs/CONFIG_REFERENCE.md).

## Development and Testing

`justfile` at the repository root is the canonical cross-platform command
surface. Typical commands:

```bash
just install       # uv sync --group dev + npm ci
just test          # pytest + JavaScript workspace tests
just lint          # Ruff + ESLint
just typecheck     # SPA and BFF TypeScript checks
just build         # build both JavaScript workspaces
just contracts     # repo contract checks
just check         # lint + typecheck + test + contracts
```

Additional useful commands:

```bash
pre-commit run --all-files
python scripts/check_docs_hq_links.py
python -m pytest -q
python scripts/perf_hotpaths.py
```

Run the Playwright SPA happy path when needed:

```bash
OKR_RUN_PLAYWRIGHT_SPA_E2E=1 python -m pytest -q tests/test_e2e_playwright_spa_login_to_atlas.py
```

On PowerShell, set the variable with
`$env:OKR_RUN_PLAYWRIGHT_SPA_E2E="1"` before running pytest. Install Chromium
once with `playwright install chromium` if needed.

Generated artifacts (`pytest-results*.xml`, `coverage/`, `.next/`, `dist/`,
`*.tsbuildinfo`, `.cache/`, Python caches, local `.env` files, `tmp/`, and
`logs/`) are git-ignored and CI fails if they are tracked.

## Repository Layout and Tooling

| Path | Purpose |
| --- | --- |
| `backend_app/` + `src/` | FastAPI backend, worker, domain logic, and shared Python modules |
| `spa-bff/` | Node.js browser-facing BFF: session mediation, allowlisted proxy, request signing |
| `spa-web/` | Next.js SPA: Atlas workspace and browser state |
| `alembic/` + `src/models.py` | Schema migrations and persistence models |
| `deploy/` | Docker Compose, Dockerfiles, Darkube, and GHCR deployment assets |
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

The primary production design is `backend-api` + `backend-worker` + `spa-bff` +
`spa-web`. Streamlit runtime is retired from active deployment and launch paths.
Runtime behavior is backend-segregated: `spa-bff` is the only client of
`backend-api`; frontend reads and writes and heavy jobs are backend-owned and
fail closed on backend transport failure. There is no in-process Python HTTP
client or embedded backend launcher.

Corporate deployments on AWS, ECS, Kubernetes, or VMs should follow
[DEPLOYMENT.md](DEPLOYMENT.md).

### Release Path

1. **CI build and test:** build immutable images from one commit and produce the
   release manifest with image digests and source commit identity.
2. **Staging deployment:** deploy those exact commit-SHA images to the staging
   environment.
3. **Staging evidence gate:** run health, migration-state, authentication, BFF,
   and smoke checks; do not promote a failing image.
4. **Signature and approval:** verify GHCR signatures and obtain protected
   production approval.
5. **Production promotion:** promote the same digest-pinned images without
   rebuilding; migrations remain an explicit release operation.
6. **Rollback readiness:** retain the previous known-good release and use the
   documented image-based rollback procedure if verification fails.

Staging and production must run the same digest-pinned image references.
Configuration and secrets are injected by the target environment and never
baked into images. The local `docker compose up -d --build` path is for local
development, not a production release procedure.

Release-specific references:

- [DEPLOYMENT.md](DEPLOYMENT.md)
- [Prerelease runbook](docs/saas/prerelease-runbook.md)
- [Release go/no-go checklist](docs/saas/release-go-no-go-checklist.md)
- [Migration and rollback runbook](docs/migration-rollback-runbook.md)
- [GHCR deployment assets](deploy/ghcr/README.md)

### Security Defaults for Production

- Keep `backend-api` private; expose only the browser-facing entrypoints through
  the approved topology.
- Set strong, unique values for `OKR_BACKEND_SERVICE_TOKEN`,
  `OKR_BACKEND_SIGNING_SECRET`, and `OKR_BOOTSTRAP_ADMIN_PASSWORD`.
- Use a least-privilege database role, not `postgres`.
- Keep fail-open toggles disabled in production.
- Keep `ALLOW_EXTERNAL_AI=false` unless policy-approved.
- Never store credentials, cookies, connection strings, or raw customer data in
  the repository or evidence artifacts.

See the authoritative [Configuration Reference](docs/CONFIG_REFERENCE.md) and
[BFF security review](docs/bff-security-review.md).

### External Decisions and Production Readiness

Provider-backed backup and restore, measured RPO/RTO, a live paired rollback
rehearsal, a named operations owner, and explicit real-data approval require
decisions or evidence outside this repository. They are tracked, with owners
and dates, in the [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md).

`just saas-evidence` runs the fail-closed Phase 1 evidence check. It is expected
to fail until provider evidence, a named operations owner, real-data approval,
and the attestation secret are present. Real customer data onboarding remains
blocked until those gates are recorded.

## Documentation HQ

Use this index to find the current source of truth. For a first visit, start with
the [Start Here](#start-here) paths above.

### Product and Roles

- [Working Guide](docs/WORKING_GUIDE.md) — project posture, workstreams, and local environment facts.
- [Glossary and writing standard](docs/GLOSSARY.md) — OKR vocabulary and wording guidance.
- [Design philosophy and the BAU boundary](docs/DESIGN_PHILOSOPHY.md) — why Atlas is a strategy cockpit.
- [User Guide](docs/USER_GUIDE.md) — member workflows and daily Atlas use.
- [Manager Playbook](docs/MANAGER_PLAYBOOK.md) — manager cadence, coaching, and pilot-to-scale discipline.
- [Admin Guide](docs/ADMIN_GUIDE.md) — administration, users, teams, cycles, backups, and audit.
- [AI Features Guide](docs/AI_FEATURES_GUIDE.md) — AI analysis behavior and policy boundaries.

### Rollout, Pilots, and Templates

- [OKR Rollout Guide](docs/OKR_ROLLOUT_GUIDE.md) — enterprise rollout model, pilot design, and scaling.
- [OKR/BAU boundary guide](docs/OKR_BAU_BOUNDARY_GUIDE.md) — separation policy and review rules.
- [OKR Lifecycle Guide](docs/OKR_LIFECYCLE_GUIDE.md) — lifecycle states and transitions.
- [Pilot Evidence Records](docs/pilots/README.md) — completed pilot records; currently none.
- [Rollout Charter template](docs/templates/OKR_ROLLOUT_CHARTER_TEMPLATE.md)
- [Rollout Readiness Checklist](docs/templates/OKR_ROLLOUT_READINESS_CHECKLIST.md)
- [Pilot Retrospective Survey template](docs/templates/OKR_PILOT_RETRO_SURVEY_TEMPLATE.md)
- [Pilot Evidence Record template](docs/templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md)
- [BAU Release Log template](docs/templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md)

### Current Work and Decisions

- [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) — **authoritative** register of open work, sequencing, and acceptance tests; status gated by ADR-002.
- [ADR-002: Pilot Validation Gates Further Engineering](docs/ADR-002-pilot-validation-gates-engineering.md) — engineering freeze and reopening gate.
- [External Decision Sign-Off Register](docs/EXTERNAL_DECISIONS.md) — provider, RPO/RTO, rollback, ownership, and real-data decisions.
- [ADR-001: Multi-Tenant Data Access Boundary](docs/ADR-001-multitenant-data-access-boundary.md) — rejected model; single-tenant isolation remains the only supported SaaS model.
- [Operating model decision](docs/operating-model-decision.md) — product operating model and boundaries.
- [Enterprise SaaS Roadmap](docs/architecture/ENTERPRISE_SAAS_ROADMAP.md) — source of intent, gated by ADR-002.
- [Remaining Engineering Execution Plan](docs/superpowers/plans/2026-09-23-remaining-engineering-execution.md) — Superpowers task packets and integration gates.

### Architecture

- [Architecture](docs/architecture/ARCHITECTURE.md) — how the system fits together.
- [Codebase Map](docs/architecture/CODEBASE_MAP.md) — where code lives and ownership boundaries.
- [Architecture boundaries](docs/architecture-boundaries.md) — module and service boundary rules.
- [Identity binding](docs/identity-binding.md) — external identity and binding contract.

### Deployment, Operations, and Recovery

- [Deployment Guide](DEPLOYMENT.md) — production and self-hosted deployment procedures.
- [Deployment Operations Guide](docs/DEPLOYMENT_OPERATIONS_GUIDE.md) — operations and hardening procedures.
- [Configuration Reference](docs/CONFIG_REFERENCE.md) — authoritative runtime configuration.
- [Docker Compose guide](docs/DOCKER_COMPOSE.md) — Compose topology and local stack notes.
- [Troubleshooting](docs/TROUBLESHOOTING.md) — incident diagnosis and common failures.
- [Observability and Runbooks](docs/OBSERVABILITY_AND_RUNBOOKS.md) — health checks, logs, and incident response.
- [Operations Readiness and Recovery Guide](docs/OPS_READINESS_AND_RECOVERY_GUIDE.md) — recovery and retention drills.
- [Migration and Rollback Runbook](docs/migration-rollback-runbook.md) — schema migration and application rollback.
- [Prerelease Runbook](docs/saas/prerelease-runbook.md) — staging and pre-release procedure.
- [Release Go/No-Go Checklist](docs/saas/release-go-no-go-checklist.md) — release readiness gates.
- [Provider Evidence Checklist](docs/saas/provider-evidence-checklist.md) — sanitized provider evidence capture.
- [Hamravesh Backup Onboarding](docs/saas/hamravesh-backup-onboarding.md) — provider backup and restore onboarding.
- [Launcher Command Matrix](docs/launcher-command-matrix.md) — supported local launchers and retired commands.
- [Quality Gate Baseline](docs/QUALITY_GATE_BASELINE.md) — current quality gate exceptions and deadlines.

### Security and Release Controls

- [BFF Security Review](docs/bff-security-review.md)
- [BFF Boundary ADR](docs/bff-boundary-adr.md)
- [Client IP Trust ADR](docs/client-ip-trust-adr.md)
- [BFF Release Runbook](docs/BFF_RELEASE_RUNBOOK.md)
- [BFF Runtime Release Gate](docs/BFF_RUNTIME_RELEASE_GATE.md)

### History and Documentation Policy

- [Documentation Lifecycle](docs/DOCUMENTATION_LIFECYCLE.md) — documentation policy and current registry.
- [Architecture status ledger](docs/architecture-status.md) — historical pre-SaaS `P0-00`…`P0-06` record; current status is in the engineering plan.
- [Architecture backlog](docs/architecture/ARCHITECTURE_BACKLOG.md) — superseded as a work plan by ADR-001; relevant open performance work is in the engineering plan.
- [Pre-SaaS architecture backlog](docs/architecture/PRE_SAAS_ARCHITECTURE_BACKLOG.md) — archived completion record.
- [Earlier architecture cycle archive](docs/archive/architecture-2026-08-31/README.md) — prior backlog, status ledger, and worklog.
- [Engineering plan detail records](docs/archive/engineering-plan-detail-2026-12-08.md) — long-form historical plan notes.
- [Architecture ledger retro notes](docs/archive/architecture-status-detail-2026-12-08.md) — long-form historical status notes.
- [Completed plan records](docs/superpowers/plans/) — implementation history, not current work instructions. Task-level SDD records are local agent working state under `.superpowers/`; decisions that mattered are recorded in the [Remaining Engineering Plan](docs/REMAINING_ENGINEERING_PLAN.md) and architecture records.
