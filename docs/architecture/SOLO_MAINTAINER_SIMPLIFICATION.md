# Solo-Maintainer Overhead Reduction

Documentation HQ: [README](../../README.md)

Lifecycle: Historical execution record | Owner: Engineering | Last reviewed: 2026-12-26

Status: executed 2026-12-20 — see [Execution record](#execution-record) and [follow-up cleanup](#follow-up-cleanup-retire-the-remaining-saas-ghost-layer-2026-12-20).

Follow-up (2026-12-26): further fleet, evidence, automation, and broad refactoring work is frozen by [ADR-002](../ADR-002-pilot-validation-gates-engineering.md) pending a completed pilot evidence record. This document remains the record of what was executed on 2026-12-20. The directives below are preserved as the plan that was executed, not as current instructions; several files they name were deleted or archived. Phase 4 was not executed and is frozen with the rest of the broad-refactoring work.

## Engineering Directive: Solo-Maintainer Overhead Reduction

**Context:** `okr-main` currently carries multi-tenant SaaS fleet automation, 15 GitHub Actions workflows, ~85 operational/verification scripts, and commit-pinned JSON audit snapshots (`docs/evidence/**`). While valuable as learning artifacts, maintaining parity across unused fleet workflows and static evidence snapshots creates recurring upkeep friction on routine solo commits.

**Goal:** Eliminate background CI noise, stale evidence churn, and unused multi-tenant fleet surface area without breaking `pytest`, meta-linters (`check_ci_script_references.py`, `check_docs_hq_links.py`, `check_workflow_secret_prerequisites.py`), or active deployment paths.

---

## Phase 1: Immediate CI Noise Cut (Zero Deletions)

Switch non-core and fleet workflows to manual execution (`on: workflow_dispatch`) so they remain intact as reference implementations without firing on pushes, PRs, or schedules:

1. **Restrict triggers to `workflow_dispatch` only** in:
   - `.github/workflows/provision-saas-fleet.yml`
   - `.github/workflows/saas-fleet-rollout.yml`
   - `.github/workflows/saas-migrations.yml`
   - `.github/workflows/cosign-health.yml`
   - `.github/workflows/topology-evidence.yml`
   - `.github/workflows/security-parity-evidence.yml`

2. **Leave emergency recovery workflows untouched:** Keep `rollback-production.yml` and `rollback-execution-verification.yml` as-is; they add zero overhead when idle.

3. **Verify:** Run `python scripts/check_ci_script_references.py` and `python scripts/check_workflow_secret_prerequisites.py`.

---

## Phase 2: Dependency Audit Before Any Removal

Because repository meta-linters and `tests/` may import evidence validators or assert against snapshot files, run a repo-wide reference check before deleting any file:

```bash
git grep -n -E "docs/evidence|fleet|saas_environment|deploy_saas_release|migrate_tenant_databases|check_saas_phase1_evidence" \
  tests/ scripts/ .github/ docs/ justfile
```

- **If `tests/` or `verify_*_evidence.py` read from `docs/evidence/**`:** Repoint those test fixtures to `docs/templates/*.example.json` (which already define the schema contracts for failure isolation, rollback rehearsal, security parity, resource maps, and topology reviews) before removing live snapshots.
- **If `darkube-prerelease.yml` or `promote-production.yml` consume images from `publish-ghcr.yml`:** Preserve `publish-ghcr.yml` and `verify-ghcr-signatures.yml` as part of the active release chain.

---

## Phase 3: Safe Pruning & Evidence Decoupling

1. **Create a recovery tag** before removing any files:
   ```bash
   git tag -a archive/enterprise-saas-baseline -m "Snapshot before solo-maintainer simplification"
   ```

2. **Remove cross-customer fleet control-plane files** (keep in-DB PostgreSQL RLS and `scripts/check_rls_enabled.py` intact):
   - **Scripts:** `scripts/bootstrap_fleet_control_plane.py`, `scripts/create_fleet_rollout.py`, `scripts/manage_fleet_rollout.py`, `scripts/run_fleet_rollout.py`, `scripts/provision_fleet_tenant.py`, `scripts/migrate_tenant_databases.py`, `scripts/provision_saas_environment.py`, `scripts/deploy_saas_release.py`, `scripts/backup_saas_environment.py`, `scripts/restore_saas_environment.py`, `scripts/check_saas_phase1_evidence.py`
   - **Docs:** `docs/saas/fleet-rollout-runbook.md`, `docs/saas/customer-environment-contract.md`, `docs/saas/phase-1-entry-evidence.md`
   - **Workflows (if unneeded after Phase 1):** `provision-saas-fleet.yml`, `saas-fleet-rollout.yml`, `saas-migrations.yml`

3. **Stop tracking point-in-time evidence in Git:**
   - Delete commit-stamped JSON files under `docs/evidence/**` while keeping `docs/templates/*.example.json`.
   - Add `.artifacts/` to `.gitignore` and configure probe workflows (`slo_probe.py`, `verify_resilience.py`, `security_parity_probe.py`) to write JSON outputs there and upload via `actions/upload-artifact`.

4. **Synchronize metadata & run all gates in one commit:**
   - Remove deleted references from `justfile`, `docs/deploy/required-secrets.json`, and `docs/launcher-command-matrix.md`.
   - Run:
     ```bash
     python scripts/check_ci_script_references.py
     python scripts/check_docs_hq_links.py
     python scripts/check_docs_measurements.py
     python scripts/check_workflow_secret_prerequisites.py
     pytest
     ```

---

## Phase 4: Next Architectural Target (Code Hotspots)

Once operational overhead is trimmed, focus refactoring bandwidth on the four largest monolithic source files to improve day-to-day feature velocity:

1. `spa-web/src/components/AtlasShell.tsx` (82.6 KB) — extract shell state, keyboard shortcuts, and drawer/modal orchestration into dedicated hooks/contexts.
2. `backend_app/read_query_helpers.py` (39.9 KB) & `backend_app/schemas.py` (34.9 KB) — split by domain aggregate (`cycles`, `nodes`, `checkins`, `identity`, `analytics`).
3. `spa-web/src/components/atlas-shell/AdminModePanel.tsx` (38.2 KB) & `RitualModePanel.tsx` (36.7 KB) — split into tab/step sub-components.
4. `spa-bff/src/server.ts` (30.8 KB) — separate route registration, middleware stack, and lifecycle wiring.

### Phase 4 progress: AtlasShell hotspot (2026-12-21)

The first Phase 4 target was reduced without changing routes, APIs, or active
release paths:

- Extracted derived shell data into `useAtlasViewData`, `useTimelineRows`,
  `useModeMetrics`, `useDashboardMetrics`, and `useShellOptions`.
- Extracted inspector/create modal state and orchestration into
  `useShellModals`, and moved modal JSX into `AtlasInspectorModal`,
  `AtlasCreateNodeModal`, and `AtlasTimerModal`.
- Extracted the sidebar and dashboard workspace into `ShellSidebar` and
  `DashboardModePanel`.
- `AtlasShell.tsx` went from 82.6 KB / 2,248 lines to 35.0 KB / 1,048 lines
  while preserving existing behavior. No keyboard-shortcut handling existed in
  the shell, so none was added.
- Added focused tests for the new hooks and components alongside the SPA
  typecheck and test suite.

### Phase 4 progress: backend read-query and schema hotspots (2026-12-21)

The second Phase 4 target was reduced without changing routes, payloads, or
release paths:

- Split `backend_app/read_query_helpers.py` into a dispatch facade plus domain
  handlers under `backend_app/read_queries/{identity,cycles,nodes,checkins,analytics}.py`.
  Scope validation, timing, allowed-kind policy, and the recursive `ritual.snapshot`
  orchestration remain in the facade.
- Domain handlers receive the facade, resolved scope, and serializers as explicit
  dependencies, preserving the existing monkeypatch seams (`record_timing` and
  `serialize_cycle`) and the deny-by-default read-scope policy.
- Split `backend_app/schemas.py` into 101 re-exported definitions under
  `backend_app/schema_models/{common,identity,cycles,nodes,checkins,workflows,analytics,operations}.py`;
  every model and literal alias is AST-identical to its previous definition.
- Added both compatibility facades to the export-contract manifest, added
  `read_queries/*` to the facade-cost measurement, and lowered the Ruff blind-except
  baseline by one after the alignment fallback moved to an explicit documented
  `# noqa: BLE001`.
- The read-query branch bodies were verified AST-equivalent to the originals; targeted
  backend, parity, docs-measurement, and Ruff-baseline tests pass.

### Phase 4 progress: admin and ritual panel hotspots (2026-12-21)

The third Phase 4 target was reduced without changing rendered labels, DOM
structure, or action callbacks:

- `AdminModePanel.tsx` dropped from 38.2 KB / 856 lines to 12.2 KB / 347 lines.
  Tab forms and lists now live in `spa-web/src/components/atlas-shell/admin/`
  (`AdminCycleCreateForm`, `AdminCyclesList`, `AdminUserCreateForm`,
  `AdminUsersList`, `AdminTeamCreateForm`, `AdminTeamsList`,
  `AdminBackupPanel`, `AdminAuditPanel`, `AdminAiHealthPanel`), with shared
  draft types in `adminTypes.ts`. The panel keeps the role gate, tab state,
  manager/user/team memos, cycle-owner drafts, and status banners, and
  re-exports the existing draft types for callers such as `useAdminActions.ts`.
- `RitualModePanel.tsx` dropped from 36.7 KB / 739 lines to 6.2 KB / 183 lines.
  Wizard steps now live in `spa-web/src/components/atlas-shell/ritual/`
  (`RitualReviewStep`, `RitualCheckInStep`, `RitualPlanStep`), with the per-KR
  card and experiment form/lifecycle split into `RitualCheckInCard`,
  `RitualExperimentForm`, and `RitualExperimentLifecycle`; shared view and prop
  types live in `ritualTypes.ts`.
- The existing Admin and Ritual panel tests, SPA typecheck, whole-workspace
  ESLint (no errors; only pre-existing test-file unused-import warnings), and
  all 372 SPA tests pass; no backend or API surface changed.

### Phase 4 progress: BFF server hotspot (2026-12-21)

The final Phase 4 target was reduced without changing routes, middleware order,
hook order, exported surfaces, or lifecycle behavior:

- `spa-bff/src/server.ts` dropped from 30.8 KB / 877 lines to 1.2 KB / 46
  lines. It now composes Fastify, registers middleware and routes, and keeps the
  entrypoint guard.
- Supporting modules under `spa-bff/src/` own the moved responsibilities:
  `middleware.ts` (security headers, request IDs, rate limiting, response
  logging, error handler), `auth-routes.ts` (`/session/login`, `/session/me`,
  `/session/logout`, fresh-user validation), `proxy-routes.ts` (allowlist,
  actor/CSRF enforcement, backend forwarding, restore body limit and
  preflight), `lifecycle.ts` (listen and signal shutdown wiring), `http.ts`
  (request identifiers, error envelopes, log payloads, timing, response header
  filtering), `request-auth.ts` (shared session credential extraction), and
  `body-limits.ts` (default and restore body ceilings).
- `server.ts` continues to export `createServer`, `DEFAULT_BODY_LIMIT_BYTES`,
  and `DB_RESTORE_BODY_LIMIT_BYTES`. All 22 BFF test files / 325 tests,
  `spa-bff` typecheck and build, ESLint, the BFF boundary check, the logging
  contract, and the module design/efficiency gate pass.
- `verify_logging_contract.py` and its tests now scan the split BFF source
  directory instead of requiring every logging symbol to remain in one file.

---

## Execution record

Executed on `main` at `f7465902` on 2026-12-20. Recovery point: annotated tag `archive/enterprise-saas-baseline`.

### Phase 1

- `provision-saas-fleet.yml`, `saas-fleet-rollout.yml`, `saas-migrations.yml`, `topology-evidence.yml`, and `security-parity-evidence.yml` were already `workflow_dispatch`-only, so they needed no trigger change.
- `cosign-health.yml` was the only workflow still carrying a `schedule`; the `schedule` block was removed, leaving it `workflow_dispatch`-only.
- `rollback-production.yml` and `rollback-execution-verification.yml` were not modified.

### Phase 2 audit outcome

- `publish-ghcr.yml`, `verify-ghcr-signatures.yml`, `darkube-prerelease.yml`, and `promote-production.yml` remain the active release chain and were preserved.
- `promote-production.yml` runs `scripts/check_saas_phase1_evidence.py` in its `phase-1-evidence` job, and `tests/test_phase1_promotion_gate.py` pins that placement as a mandatory promotion gate. To honor the directive's "do not break active deployment paths" constraint, that script, `docs/saas/phase-1-entry-evidence.md`, the `just saas-evidence` recipe, and their tests were retained rather than deleted.
- `promote-production.yml` also references `OKR_SAAS_ATTESTATION_SECRET`; that declaration remains in `docs/deploy/required-secrets.json` with the deleted fleet workflow removed from its `workflows` list.
- Fleet tests that imported removed scripts were trimmed to keep coverage of the then-retained `src/saas` control-plane modules. Tests that only drove removed operator CLIs were removed with their CLIs; the follow-up cleanup below retires those remaining modules too.

### Phase 3

- Removed the fleet scripts, the two fleet/customer-contract docs, and the three dispatch-only fleet workflows listed above.
- Removed all `docs/evidence/**` snapshots; `docs/templates/*.example.json` remain the schema contracts.
- Added `.artifacts/` to `.gitignore`. The topology-evidence and security-parity-evidence workflows now write to `.artifacts/` and upload that directory. `scripts/verify_resilience.py` gained `--output` and the CI smoke step writes `.artifacts/resilience.json`, uploaded as `resilience-results`.
- Removed the deleted scripts from `justfile`, `docs/deploy/required-secrets.json`, and `docs/launcher-command-matrix.md`.
- Removed `scripts/verify_admin_process_contract.py` and its test because it existed to assert the command surfaces of the removed operator CLIs; it was also removed from `justfile` and CI.
- Updated tests that pinned the deleted workflows, scripts, or snapshots; `pytest` and the four meta-linters listed in the directive pass.

### Deferred

- Phase 4 hotspot refactors are not part of this change; they remain a separate refactoring programme.

## Follow-up cleanup: retire the remaining SaaS ghost layer (2026-12-20)

The first cleanup left a half-retired `src.saas` surface: the operator CLIs were
gone, but the library modules and a control-plane API were still wired into the
backend and tested. Import tracing resolved the boundary:

- `scripts/check_saas_phase1_evidence.py` imports no `src.saas` module.
- Active backend paths import only `identity_binding` and `identity_contract`;
  `scripts/check_deploy_config.py` imports `environment_config`, which needed
  only the deployment-profile normalizer.

The follow-up branch `chore/retire-saas-ghost-layer`:

- Removed `backup_operations.py`, `control_plane.py`, `entitlement_policy.py`,
  `environment_contract.py`, `file_lock.py`, `fleet_control_plane.py`,
  `identity_ports.py`, `manual_darkube.py`, `operational_evidence.py`,
  `operator_credentials.py`, `provider_adapter.py`, `provisioning.py`, and
  `release_operations.py`; moved `DeploymentProfile` and
  `normalize_deployment_profile` into `environment_config.py`.
- Removed `backend_app/routers/control_plane_routes.py`, its registration in
  `backend_app/main.py`, and the `require_control_plane_operator` policy; the
  generated OpenAPI schema, SPA-BFF types, and SPA operation routes were
  regenerated without the three `/control-plane/...` paths. The API surface is
  unused by `spa-bff` and `spa-web`.
- Retained `identity_binding.py`, `identity_contract.py`, and
  `environment_config.py` as the active identity and deployment-configuration
  paths. Deleted tests for the retired modules; preserved the Phase 1 checker
  tests in `tests/test_saas_phase1_evidence_checks.py`.
- Restored relative-link validation in `scripts/check_docs_hq_links.py`,
  skipping historical archives/plans and `.github` templates. Fixed dangling
  links and stale paths in `docs/architecture-status.md`,
  `docs/operating-model-decision.md`, `docs/REMAINING_ENGINEERING_PLAN.md`,
  `docs/architecture/ENTERPRISE_SAAS_ROADMAP.md`, and the architecture/BFF
  boundary docs; marked the retired backup/restore and control-plane sections in
  `docs/migration-rollback-runbook.md` as historical; corrected template
  artifact paths to match the `.artifacts/` layout; replaced non-existent `just
  topology-*` commands with the real `python -m scripts.*` invocations.
- Archived the pending 2026-09-14 topology review at
  `docs/archive/topology-review-2026-09-14.json` instead of falsifying its
  `pending` statuses. Its linked captures were deliberately deleted, so the
  validated review command correctly fails closed on it; the validator tests
  remain green and the live review manifest belongs under `.artifacts/`.
- Evidence retention: no custom ledger is maintained. Live captures and uploaded
  workflow artifacts use the GitHub Actions repository-default retention (90
  days unless the repository setting changes). The recovery point for all
  retired code and snapshots remains tag `archive/enterprise-saas-baseline`.
