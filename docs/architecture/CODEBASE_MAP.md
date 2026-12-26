Documentation HQ: [README](../../README.md)

# Codebase Map

Lifecycle: Operational | Owner: Architecture | Last reviewed: 2026-12-26

Maintainer-focused map for the primary files and helper boundaries.

## How To Use This

- Start here before changing any high-traffic file.
- Use this map to decide _where_ code should live and _which tests_ should be updated.
- Keep this file updated whenever a major module responsibility changes.

## Runtime Flow (At a Glance)

1. `spa-web/` provides the primary Next.js UI.
2. `spa-bff/` handles browser-facing API boundary, auth, and proxying.
3. `backend_app/main.py` assembles the API and delegates to
   `backend_app/routers/*_routes.py`, mutation handlers, and runtime helpers.
   `backend_app/jobs.py` and `backend_app/worker.py` own durable async work.

## Service and Package Boundaries

| Area | Owns | May depend on | Must not own |
| --- | --- | --- | --- |
| `spa-web/` | Next.js rendering, browser state, feature UX, generated API client usage | `spa-bff` through browser-facing routes | Backend credentials, direct database access, business authorization |
| `spa-bff/` | Session handling, browser API mediation, route allowlisting, request signing | `backend_app` through the internal HTTP contract | UI state, database access, domain rules |
| `backend_app/` | FastAPI transport, request validation, authorization orchestration, worker lifecycle | `src` domain/services and persistence facades | Frontend concerns, browser session state, ad-hoc cross-service calls |
| `src/domain/` | Pure OKR rules, lifecycle, permissions, alignment, progress decisions | Standard-library/domain types | HTTP, framework request objects, frontend code |
| `src/services/` | Application use cases and external integration adapters | `src/domain`, persistence helpers, provider clients | Route registration and UI state |
| `src/models.py`, `src/database.py`, `alembic/` | Persistence models, sessions, migrations, schema evolution | SQLModel/SQLAlchemy and migration tooling | Authorization decisions that belong at the application boundary |
| `backend_app/worker.py`, `backend_app/jobs.py` | Async job execution and durable job state transitions | Application services and persistence | Browser-facing request handling |

Allowed runtime direction:

```text
spa-web -> spa-bff -> backend_app -> src/services -> src/domain
                                      |             |
                                      v             v
                                persistence     external providers
```

The `src` package is shared backend runtime code, not a second application
entrypoint. New business behavior belongs in `src/domain` or `src/services`;
`backend_app` should wire it to HTTP, auth, and jobs. Cross-boundary exceptions
must be documented and covered by `scripts/check_import_boundaries.py`.

## Primary File Ownership Map

| File                                             | Responsibility                                       | Keep Here                                               | Move To                         | Key Dependencies                                             | Key Tests                                                                                                                                                                               |
| ------------------------------------------------ | ---------------------------------------------------- | ------------------------------------------------------- | ------------------------------- | ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `backend_app/main.py`, `backend_app/main_bootstrap_helpers.py` | Application assembly, router registration, and compatibility facades | Startup wiring and compatibility exports | Core CRUD rules | `backend_app.routers.*`, `backend_app.security`, `src.crud` | backend API tests, security/rate-limit tests |
| `backend_app/routers/*_routes.py` | HTTP route definitions by domain (AI, analytics, check-in, cycle, experiment, node, operations, platform, team, user) | Request validation, auth scope resolution, response shaping | Business rules or ad-hoc persistence | `src.crud`, `backend_app.schema_models`, services | route and contract tests |
| `backend_app/main_mutation_handlers.py` | Mutation orchestration helpers used by routers | Auth scope checks and CRUD invocation | Endpoint registry or core domain rules | `src.crud` | authorization and mutation tests |
| `backend_app/worker.py`, `backend_app/jobs.py`, `backend_app/job_runner.py` | Async job lifecycle, claiming, retry/dead-letter state, dispatch | Job state transitions and dispatch | Browser-facing request handling | Application services and persistence | worker/job lifecycle tests |

## CRUD Helper Spine

- Primary slices:
  - `crud_auth_helpers.py`
  - `crud_create_helpers.py`
  - `crud_update_helpers.py`
  - `crud_delete_helpers.py`
  - `crud_query_helpers.py`
  - `crud_data_helpers.py`
  - `crud_progress_helpers.py`
  - `crud_timer_helpers.py`
  - `crud_cycle_helpers.py`
  - `crud_checkin_helpers.py`
  - `crud_experiment_helpers.py`
  - `crud_team_helpers.py`
  - `crud_alignment_helpers.py` (alignment edges + cross-hierarchy links)
  - `crud_reflection_helpers.py`

## Shared Utility Modules

- `src/utils/crypto_utils.py` — SHA-256 body digest and canonical signing payload
- `src/crud_utils.py` — shared CRUD helpers (e.g., `coerce_non_negative_weight`)
- `src/serialization_helpers.py` — shared serialization (`_enum_value`, user/cycle/weekly plan snapshots)

## Change Playbooks

### Add/Change CRUD mutation

1. Implement in `crud_*_helpers.py`.
2. Wire through `crud.py` with backward-compatible signature.
3. Validate the authorization path.
4. Update authorization + regression tests.

### Add backend API endpoint

1. Add the schema in the matching module under `backend_app/schema_models/` and re-export it from `backend_app/schemas.py`.
2. Add the route to the matching `backend_app/routers/*_routes.py` module and
   register it in `backend_app/main_bootstrap_helpers.py`. `main.py` is an
   assembly/compatibility surface; do not add a new feature endpoint there.
3. Reuse `src.crud` public API (do not bypass policy in ad-hoc SQL).
4. Add API test plus failure-path coverage.

## Maintainer Guardrails

- Do not place new business logic directly in `crud.py`.
- Preserve compatibility exports used by monkeypatch-based tests.

## AI Service Files

- `src/services/ai_service.py` — Core AI analysis logic (`analyze_node`), prompt
  construction with cycle context, check-in history, experiments, parent
  context, and **alignment context** (edges + cross-hierarchy links). It reads
  the deployment's direct PostgreSQL database through the shared app session;
  there is no Supabase HTTPS or alternate-port fallback.
- `src/services/ai_provider.py` — Provider abstraction (`gemini`,
  `openai_compatible`) and the `ALLOW_EXTERNAL_AI` gate. Public aliases:
  `get_ai_api_key`, `get_ai_model`.

## Alignment & Cross-Hierarchy Links

- `src/models.py` — `AlignmentEdge` (objective↔objective, SUPPORTS/CONTRIBUTES) and `ObjectiveAlignmentLink` (objective↔goal/KR).
- `src/domain/alignment.py` — Cycle detection (DFS) and neighbor discovery for alignment edges.
- `src/crud_alignment_helpers.py` — CRUD for both alignment edges and cross-hierarchy links.
- `backend_app/routers/analytics_mutation_routes.py` — API endpoints:
  `POST /v1/alignments`, `DELETE /v1/alignments/{edge_id}`,
  `POST /v1/objective-alignment-links`,
  `DELETE /v1/objective-alignment-links/{link_id}`.
- `spa-bff/src/allowlist.ts` — BFF route allowlist for alignment endpoints.
- `spa-web/src/components/atlas-shell/InspectorAlignmentPanel.tsx` — Alignment UI with cross-hierarchy and objective-to-objective sections.
- `spa-web/src/components/atlas-shell/useInspectorAuxData.ts` — Alignment state management and mutation handlers.

## Suggested Ownership Convention

- Coordinator/facade files should primarily change for:
  - wiring updates
  - compatibility surface updates
  - cache boundary changes
- Feature helper files should change for behavior.

