# Architecture Status Ledger

Documentation HQ: [README](../README.md)

> **Historical ledger — superseded for current status (noted 2026-09-23).**
> This ledger records the pre-SaaS architecture packages (2026-08-31 to
> 2026-09-14) and is retained as evidence of that initiative. It is no longer
> maintained and is **not** a current status source: for what is open and in what
> order to take it, use
> [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md), which is
> authoritative.
>
> **Retired surface (2026-12-20).** The cross-customer fleet/operator automation
> and committed evidence snapshots were retired; rows that name those files are
> historical and recoverable at tag `archive/enterprise-saas-baseline`. See
> [SOLO_MAINTAINER_SIMPLIFICATION.md](architecture/SOLO_MAINTAINER_SIMPLIFICATION.md).
>
> **Separate ID namespace.** The items here are numbered `P0-00`…`P0-06`
> (architecture inventory, package boundary, runtime entrypoint, BFF topology,
> compatibility surface, documentation lifecycle, governance). Those identifiers
> are unrelated to the plan's `P0-1`…`P0-8`, which are integrity and security
> items. `P0-04` here is "Root script and compatibility surface cleanup", whereas
> `P0-4` in the plan is the rate-limiter and client-IP trust item. Always say
> which namespace is meant.

| Item | Status | Evidence | Verified | Retro note |
|---|---|---|---|---|
| P0-00 - Architecture inventory and target topology | VERIFIED | [pre-saas-architecture-inventory.md](pre-saas-architecture-inventory.md); [architecture-boundaries.md](architecture-boundaries.md) | 2026-09-02 | Runtime inventory and target service topology are recorded; the promoted pre-SaaS baseline uses the canonical backend, BFF, SPA, API, and worker boundaries. |
| P0-01 - Canonical backend package and facade boundary | VERIFIED | [architecture-boundaries.md](architecture-boundaries.md); canonical serializers, bucket, selector, bootstrap delegation, keyed/unkeyed snapshot-cache factories, all facade snapshot-cache wiring, duplicate implementation removal, and root `app.py` retirement completed; repository boundary/design gates passed | 2026-09-02 | No supported root facade callers remain. Provider deployment evidence is tracked separately under P0-02/P0-03/P0-06. |
| P0-02 - Runtime and deployment entrypoint canonicalization | VERIFIED repository-side | [runtime-entrypoint-contract.md](runtime-entrypoint-contract.md); runtime matrix, compatibility readiness gate, isolated SaaS `database` readiness smoke, live compatibility health payload, and deployment topology checks passed | 2026-09-02 | Canonical service entrypoints and local topology are verified. Provider-specific ingress, restart, and live health evidence remain open. |
| P0-03 - BFF responsibility and topology ADR | VERIFIED repository-side; operational closure OPEN | [bff-boundary-adr.md](bff-boundary-adr.md); [bff-security-review.md](bff-security-review.md); import/package boundary checks passed; allowlist passed for 44 routes; BFF suite passed 65 tests; backend ingress regression covers signed-service-token enforcement and forwarded role-claim validation against the resolved actor scope; consolidated gate passed | 2026-09-14 | Repository security and dependency boundaries are verified. Darkube deployment, production measurements, rate-limit behavior under the provider, and paired rollback rehearsal remain open. |
| P0-04 - Root script and compatibility surface cleanup | VERIFIED | [compatibility-surface-cleanup.md](compatibility-surface-cleanup.md); [compatibility-callers.md](compatibility-callers.md); [launcher-command-matrix.md](launcher-command-matrix.md); root batch launchers removed, canonical Windows launchers retained under `scripts/windows/`, root `app.py` retired, all known callers migrated, and import guards/tests passed | 2026-09-02 | Provider-specific start/stop rehearsal remains an operational follow-up, not an unresolved repository compatibility surface. |
| P0-05 - Documentation consolidation and lifecycle control | VERIFIED | [documentation-lifecycle-control.md](documentation-lifecycle-control.md); `python scripts/check_docs_hq_links.py` passed across 93 Markdown files after the signed-review regression repair and topology-evidence additions | 2026-09-14 | Documentation control re-verified after the P2/P3 evidence additions; future ADRs must preserve the same ledger and link discipline. |
| P0-06 - Governance, migration safety, and exit review | OPEN for production evidence | [governance-migration-exit-review.md](governance-migration-exit-review.md); [migration-rollback-runbook.md](migration-rollback-runbook.md); provider backup/restore contracts, release-manifest validation, rollback-evidence validation, complete persisted operation status, and focused local tests passed | 2026-09-02 | Repository governance and release-evidence controls are verified. Production provider selection, provider-backed backup/restore, measured RPO/RTO, application rollback rehearsal, and accountable operational ownership remain required before real customer data. |
| SaaS Phase 0 - Environment contract | VERIFIED | the retired customer-environment contract (recoverable at tag `archive/enterprise-saas-baseline`); typed `EnvironmentManifest`, explicit lifecycle transition table, isolated database-target validation, retired-state rejection tests, local provisioning, release operations, and metadata-only control-plane evidence | 2026-09-02 | The dedicated single-tenant contract and local lifecycle controls are historical after the 2026-12-20 retirement. Production provider evidence, customer-data recovery, and operational ownership remain gated; shared-database tenancy/RLS is permanently out of scope. |
| Repository performance diagnostics | OPEN for end-to-end evidence | [performance.md](architecture/performance.md); `scripts/perf_hotpaths.py` benchmarked representative hot paths; `scripts/diagnose_page_load.py` attributes browser/BFF/backend/database/serialization trace time and reports missing instrumentation | 2026-09-02 | Local hot paths are fast and diagnostic tooling is repeatable, but the reported ~10-second page load is not closed until a reachable deployed stack produces a browser waterfall and layer timings. No speculative query fix is claimed. |
| Authentication recovery and password-change flow | VERIFIED repository-side | [CONFIG_REFERENCE.md](CONFIG_REFERENCE.md); bootstrap admin recovery and forced first-login password change are implemented and covered by application/UI checks | 2026-09-02 | The pre-SaaS recovery path is available for the empty synthetic database. Production credential provisioning and secret ownership remain deployment responsibilities. |
| A1 - Operator CLI interpreter bootstrap guard | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `scripts/deploy_saas_release.py` carries the same `if __package__ in {None, ""}` guard as the other four operator CLIs; `tests/test_cli_entrypoint_bootstrap.py` drives all five entrypoints through a subprocess so the guard cannot silently regress | 2026-09-20 | The fifth CLI was the only one missing the guard, and `uv run` from the repository root masked it by making `src` importable regardless. The regression test asserts the parser is reached from an unrelated working directory, not that a specific error is absent. |
| A2 - Restore path reachable through registration | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `register-target` subcommand added to `scripts/restore_saas_environment.py`; `validate_restore_target()` shared by registration and restore so an unsafe target cannot be persisted; CLI-driven provision, backup, register, and restore round trip covered across separate processes | 2026-09-20 | Registration previously applied no production-name guard, so a `live`-named target could be persisted even though restoring into it would later fail. The guard now runs at both points, and an unregistered target still fails closed. |
| C9 - Forced password change enforced at the shell boundary | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); enforcement in `spa-web/src/components/atlas-shell/useShellAccessControl.ts`, the bypassing redirect removed from `spa-web/src/app/login/page.tsx`, with helper and boundary tests | 2026-09-20 | The gate now holds for every authenticated route instead of depending on the login page's redirect. Existing shell access-control and auth-API tests were left unmodified and are green in CI. |
| C8 - Single shell mount across route navigation | IMPLEMENTED | [Full detail](archive/architecture-status-detail-2026-12-08.md#c8-single-shell-mount-across-route-navigation-2) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c8-single-shell-mount-across-route-navigation-4) |
| C1 - Short-TTL cache for shell read datasets | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-web/src/lib/resourceCache.ts` (TTL, in-flight joining, failures never cached), `spa-web/src/lib/cycles.ts` and `adminResources.ts` as cached merged reads, sign-out and database restore clear the whole cache in `useShellAccessControl.ts` and `useAdminActions.ts`, and mutation paths bypass and re-seed | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c1-short-ttl-cache-for-shell-read-datasets-4) |
| C4 - Lint gate and `spa-bff` typecheck | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `eslint.config.mjs`, root `npm run lint`, `just lint`, and the `JavaScript lint gate` step in `spa-quality` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c4-lint-gate-and-spa-bff-typecheck-4) |
| C4 - vitest 5 realignment | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-bff/tsconfig.build.json`, `spa-bff/vitest.config.ts`, `spa-bff/Dockerfile`, `spa-bff/package-lock.json` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c4-vitest-5-realignment-4) |
| C4 - build emit correctness | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-bff/tsconfig.build.json` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c4-build-emit-correctness-4) |
| B6 - Quality-gate baseline expiry resolved | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `pyproject.toml` (`[tool.ruff] extend-exclude`), `.pre-commit-config.yaml` (`ruff-format-check-repo`), `.github/workflows/ci.yml` (`Format Check (Ruff, repo-wide)`), `scripts/check_quality_gate_baseline.py`, `docs/QUALITY_GATE_BASELINE.md` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b6-quality-gate-baseline-expiry-resolved-4) |
| A5 - Attestation signature verification | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `scripts/attestation_verification.py` (new shared verifier), `scripts/verify_recovery_evidence.py`, `scripts/verify_rollback_evidence.py`, `scripts/check_saas_phase1_evidence.py`, `tests/test_attestation_verification.py` (new), `pyproject.toml`, `backend_app/requirements.txt`, `uv.lock`, [CONFIG_REFERENCE.md](CONFIG_REFERENCE.md) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#a5-attestation-signature-verification-4) |
| B1 - Backup-evidence doc schema contradicted its own verifier | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); [hamravesh-backup-onboarding.md](saas/hamravesh-backup-onboarding.md), `tests/test_documented_evidence_schema.py` (new) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b1-backup-evidence-doc-schema-contradicted-its-own-verifier-) |
| B3 - Documented behaviour diverged from the code | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); [bff-boundary-adr.md](bff-boundary-adr.md), [bff-security-review.md](bff-security-review.md), [SOLO_MAINTAINER_SIMPLIFICATION.md](architecture/SOLO_MAINTAINER_SIMPLIFICATION.md), historical [topology review](archive/topology-review-2026-09-14.json), [spa-bff/README.md](../spa-bff/README.md) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b3-documented-behaviour-diverged-from-the-code-4) |
| B5 - RLS gate name implied rejected architecture | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/ci.yml` (job id, step name, `ci-result` needs and result variable), `scripts/check_rls_enabled.py`, [architecture/ARCHITECTURE.md](architecture/ARCHITECTURE.md), [DOCUMENTATION_LIFECYCLE.md](DOCUMENTATION_LIFECYCLE.md) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b5-rls-gate-name-implied-rejected-architecture-4) |
| B7 - Repository memory gaps | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `docs/WORKLOG.md` (gitignored local memory), commits `25c984d` and `1016d81` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b7-repository-memory-gaps-4) |
| B8 - Declared surfaces were inert | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-web/src/components/atlas-shell/AdminModePanel.tsx`, `shellAnalyticsUtils.ts`, `shellAnalyticsUtils.test.ts`, `docs/CONFIG_REFERENCE.md`, `spa-web/README.md`, `DEPLOYMENT.md`, `deploy/docker/docker-compose.yml` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#b8-declared-surfaces-were-inert-4) |
| C7 - `spa-bff` local test setup collected duplicates | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-bff/vitest.config.ts`, `spa-bff/tsconfig.build.json` (both committed in `c1ad642`) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#c7-spa-bff-local-test-setup-collected-duplicates-4) |
| A3 - The mandatory Phase 1 promotion gate was never executed | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/promote-production.yml` (new `phase-1-evidence` job), `tests/test_phase1_promotion_gate.py` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#a3-the-mandatory-phase-1-promotion-gate-was-never-executed-4) |
| F1-F3 - Retry timeout, proxy diagnostics, lint triage | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `spa-web/src/lib/api/http.ts`, `spa-web/src/lib/bff-proxy.ts`, `useSnapshotLifecycle.ts`, `useInspectorNodeActions.ts`, `useAdminActions.ts` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#f1-f3-retry-timeout-proxy-diagnostics-lint-triage-4) |
| F4-F7 - Gate sweep: silent npm scan, fastify advisories, SaaS evidence gate, stale typecheck artifacts | F4 IMPLEMENTED, F5 Open (blocked), F6 Open, F7 IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `scripts/verify_dependency_scans.py` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#f4-f7-gate-sweep-silent-npm-scan-fastify-advisories-saas-evi) |
| F8 - Twenty-five scripts are not invoked by any enforcement surface; fourteen are referenced nowhere at all | Open | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md) | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#f8-twenty-five-scripts-are-not-invoked-by-any-enforcement-su) |
| A6 - The production rollback workflow's evidence steps cannot pass | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/rollback-production.yml:68-76,122-130`, `scripts/create_release_manifest.py:54-60`, `scripts/verify_rollback_evidence.py:214-218` | 2026-09-20 | [Full detail](archive/architecture-status-detail-2026-12-08.md#a6-the-production-rollback-workflow-s-evidence-steps-cannot-) |

| F1-F4 - Read-path authorization parity | F1, F3 and F4 IMPLEMENTED; F2 Open | [Full detail](archive/architecture-status-detail-2026-12-08.md#f1-f4-read-path-authorization-parity-2) | 2026-09-21 | [Full detail](archive/architecture-status-detail-2026-12-08.md#f1-f4-read-path-authorization-parity-4) || [Full detail](archive/architecture-status-detail-2026-12-08.md#f1-f4-read-path-authorization-parity-6) |
| A6b - `publish-ghcr.yml` failed closed on a secret the repository never had | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/publish-ghcr.yml`, `scripts/create_release_manifest.py:105-122`, `scripts/check_workflow_secret_prerequisites.py`, `docs/deploy/required-secrets.json`, `tests/test_workflow_secret_prerequisites.py`, `.github/workflows/ci.yml` (`workflow-secret-prerequisites`) | 2026-09-21 | [Full detail](archive/architecture-status-detail-2026-12-08.md#a6b-publish-ghcr-yml-failed-closed-on-a-secret-the-repositor) |
| A6c - The manifest HMAC is redundant with the Cosign keyless check | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/rollback-production.yml`, `.github/workflows/rollback-execution-verification.yml`, `.github/workflows/publish-ghcr.yml`, `scripts/create_release_manifest.py`, `scripts/verify_rollback_evidence.py`, `tests/test_create_release_manifest.py`, `tests/test_rollback_workflow_wiring.py`, `docs/CONFIG_REFERENCE.md` | 2026-09-21 | Found while answering "why should I create this secret?", and it argued the secret should not exist. `rollback-production.yml:69-86` already verifies every `image@digest` with Cosign keyless pinned to the OIDC identity `^https://github.com/<repo>/.github/workflows/publish-ghcr.yml@refs/heads/(main\| [Full detail](archive/architecture-status-detail-2026-12-08.md#a6c-the-manifest-hmac-is-redundant-with-the-cosign-keyless-c) |
| A6d - The digest guard in the signature-verification workflows rejected every valid digest | IMPLEMENTED | [REMAINING_ENGINEERING_PLAN.md](REMAINING_ENGINEERING_PLAN.md); `.github/workflows/promote-production.yml`, `.github/workflows/rollback-production.yml`, `.github/workflows/verify-ghcr-signatures.yml`, `tests/test_workflow_digest_guard.py` (new) | 2026-09-29 | [Full detail](archive/architecture-status-detail-2026-12-08.md#a6d-the-digest-guard-in-the-signature-verification-workflows) |

Every item dated 2026-09-20 or 2026-09-21 above is carried in **PR #177**, **PR #178**
and **PR #179** against `main`. `IMPLEMENTED` here means the change is complete with CI
green. **Correction (2026-09-21):** this paragraph previously stated that the work was
open in PR #177 and not yet merged, and therefore that none of these rows was yet true
of `main`. That is no longer accurate and is corrected rather than left standing:
PR #178 (`2e31480`) and PR #179 (`b063e00`) have both merged, so `main` now contains
these changes. Note that neither merge was performed by this agent.

## Signed review follow-up: 2026-09-01

The runtime compatibility database is confirmed at `drop_global_cycle_index (head)`. A PostgreSQL 17-compatible backup of the live runtime database was restored successfully into an isolated rehearsal instance. P0-06 remains open only for application release rollback rehearsal and selection of a prior deployable application artifact. Shared-database tenant/RLS schema work is permanently out of scope for this product and is not a prerequisite for the dedicated single-tenant path.
## Owner decision: disposable pre-SaaS database - 2026-09-01

The runtime database has been intentionally emptied for pre-SaaS work. Application tables were truncated with cascade, the schema was retained, and no migration or dump workflow is required. Database recovery controls are deferred to the SaaS persistence phase; shared-database tenant/RLS work is permanently out of scope.
## Owner confirmation: branch promotion - 2026-09-01

The reviewed `SPA-BFF-clean` work has been promoted to the project mainline. REV-001 is resolved by owner confirmation. The promoted baseline is intentionally empty of application data and remains pre-SaaS; shared-database tenant/RLS work is permanently out of scope.
## Active handoff: pre-SaaS product baseline

The project is ready for pre-SaaS product work on the promoted mainline. The runtime database is intentionally empty. Customer isolation is provided by a dedicated application and database per customer. Shared-database tenant isolation and RLS are permanently out of scope and must not be introduced implicitly through feature implementation.
## Decision: architecture initiative handoff - 2026-09-01

The pre-SaaS architecture work is complete for its current scope and is handed off to product implementation. Further architecture changes require a concrete product requirement or an explicitly scheduled SaaS transition; speculative tenant, RLS, migration, and persistence work is out of scope.
## P0-06 disposition: deferred for disposable pre-SaaS only - 2026-09-01

The historical owner risk acceptance applied only while the database contained disposable mock data. That data has since been purged. P0-06 remains an open future SaaS feature, not a production control: the SaaS persistence entry gate must require provider-supported backup/recovery, isolated restore evidence, application rollback rehearsal, documented RPO/RTO, and an accountable operational owner before real customer data is introduced. Shared-database tenant/RLS work is permanently out of scope. The `deferred` backup configuration is permitted only for disposable synthetic environments.

## Task 5 evidence: provider-backed backup and restore operations - 2026-09-01

Task 5 is implemented without touching the live database. `BackupManager` and
`RestoreManager` use provider-issued identifiers and checksum metadata; the
local rehearsal adapter does not create application table dumps. Restore rejects
live targets before provider invocation and records operator, target, checksum
verification, and measured duration. The focused test command returned
`18 passed in 0.36s`. Backup create, verification, and restore failure states persist complete
operational metadata across manager and CLI reload. The local adapter requires explicit `--test-only`, while
the production CLI refuses to run until a real provider is configured. This
closes the implementation slice while leaving the production-provider and
production-disaster-recovery gate open as intended.

## Task 6 evidence: control-plane environment inventory and lifecycle audit - 2026-09-01

The control plane is metadata-only. Operator-authorized routes expose environment
identity, deployment profile, application version, health, database, release, and
backup metadata and record lifecycle audit events without reading or mutating
customer OKR records. Import and route boundary tests cover the separation. No
customer-domain proxying, tenant schema, RLS, migrations, or live cloud operations
are introduced by this task.

## 2026-09-01 - Task 7 Phase 1 entry-gate evidence

Task 1-6 evidence has been consolidated in [Phase 1 entry evidence](saas/phase-1-entry-evidence.md). The result is **evidence assembled, Phase 1 promotion blocked**.

- The single-tenant environment contract, profile-safe configuration, idempotent provisioning, versioned release operations, backup/restore contracts, and metadata-only control-plane inventory have focused local evidence.
- Final reported focused evidence counts are: Task 1 `22 passed`; Task 2 `27 passed`; Task 3 `14 passed`; Task 4 `13 passed`; Task 5 `18 passed`; Task 6 `34 passed` for the paired control-plane/boundary evidence.
- Provider-backed application rollback: **NOT AVAILABLE - provider/artifact not selected**.
- Provider backup, restore, measured restore timing, retention/freshness monitoring, and production RPO/RTO: **NOT AVAILABLE - provider/artifact not selected**.
- Platform/operations owner: **UNASSIGNED**.
- Real customer data remains prohibited until those provider-specific gates and application rollback evidence are complete.
- Shared-database RLS and tenant identifiers are permanently out of scope. Real-data onboarding remains blocked until the dedicated single-tenant persistence gates pass.

The phase evidence checker is executable via `just saas-evidence` and is
structured: it parses the fenced JSON evidence object and validates provider
backup identity, immutable artifact digests, rollback result, measured RPO/RTO,
and named owners rather than trusting headings or prose. It is expected to fail
while provider evidence or the named operations owner is absent. Control-plane state is durable by default at
`tmp/saas-control-plane.json`; provisioning, release, and backup operations
reconcile their metadata into that same state boundary.

## 2026-09-01 - Final blocker fix wave

The whole-plan integration blockers are addressed locally: provisioning and
control-plane persistence use one bounded crash-safe lock without deleting the
lock path; provider-returned canonical database resource IDs are persisted;
failed release and backup/restore operations reconcile degraded/failed state;
provisioning and release CLI operations require an explicit operator and record
lifecycle audit events; and control-plane read/write operations reload under
the lock so concurrent processes preserve records and events. These are local
implementation controls only. Provider-backed backup/restore, provider-backed
rollback, measured production RPO/RTO, and named operations ownership remain
intentionally blocking gates for production SaaS and real customer data.

## 2026-09-01 - Whole-plan review remediation

The evidence checker now requires a machine-readable production attestation
with provider provenance, provider-issued backup/restore identifiers, pinned
artifact digests, numeric measured rollback/RPO/RTO values, named owners, and
an HMAC-SHA256 signature verified with the configured attestation secret. The
attested values are cross-bound to the structured evidence fields. Current
evidence fails closed because those facts and the configured signature are
unavailable. Provisioning, release, backup, and restore CLIs now resolve
an authenticated principal from `OKR_OPERATOR_TOKEN` plus a credential file;
arbitrary `--operator` values and insecure defaults are rejected. Release and
backup local state persistence uses the shared crash-safe lock, and provider
database resource IDs are strictly opaque and canonical. Production SaaS and
real-data onboarding remain blocked.

## 2026-09-01 - Final trust-boundary hardening wave

Lifecycle service APIs now require an `OperatorCredential` object carrying the
authenticated principal and credential provenance; arbitrary operator strings
are rejected. The credential-file/token resolver constructs this object for
CLIs, and audit records preserve only its authenticated principal. Control-plane
initialization writes execute inside the shared crash-safe guard. No live
provider was invoked and tenant/RLS/customer-domain behavior is unchanged.

## Production persistence evidence package - blocked pending provider evidence

The repository contains the evidence shape for the controlled single-tenant
SaaS path under the repository contract in
[saas/phase-1-entry-evidence.md](saas/phase-1-entry-evidence.md). The current
record is intentionally blocked: Hamravesh/Darkube provider evidence, a named
operations owner, and a verified attestation are not present.

The approved evidence package includes the following, tied to the same
environment and customer identity:

- provider-supported backup evidence with a provider-issued backup identifier
  and successful verification
- restore evidence into a registered isolated target with a provider-issued
  restore identifier, integrity result, cleanup record, and measured duration
- documented RPO and RTO targets with numeric measured backup freshness and
  restore timing from the provider-backed drill
- a named decision owner and a named platform/operations owner, plus the
  authenticated operator for the recovery action
- immutable application release and rollback evidence with measured rollback
  duration
- explicit real-data approval and a matching production attestation signature

Operations must independently verify the provider records and rerun the
fail-closed checker with the configured attestation secret before production
promotion. Until then, no approval is active and customer-data onboarding is
not authorized. Shared
multi-tenant schema, shared-database RLS, and cross-customer data mixing remain
permanently out of scope and are not authorized by this record.

The release signoff record is preserved in [saas/release-signoff.md](saas/release-signoff.md).

## 2026-09-14 - Forwarded role-claim enforcement

The browser-facing BFF path remains the authorized trust boundary, but the backend now also verifies that any forwarded `X-OKR-Role` and `X-OKR-Roles` claims match the actor's resolved scope. This closes the remaining repo-side spoofing vector where a caller could attempt to impersonate a stronger role by sending mismatched role metadata. The change is covered by the backend ingress regression suite and is treated as a fail-closed control.

## Current status reconciliation (2026-09-02)

This section is the authoritative status summary after the repository-side architecture work.

| Area | Current status | Evidence and remaining condition |
|---|---|---|
| Backend package boundary and `app.py` retirement | `VERIFIED` | `backend_app` is the canonical API boundary, `src` owns application/domain services, and the obsolete root `app.py` facade has been removed. Import-boundary and facade migration checks are complete. |
| BFF boundary enforcement | `VERIFIED` repository-side; operational closure `OPEN` | TypeScript import and package-manifest guards, generated-contract checks, and BFF security controls are enforced. Darkube/provider deployment evidence, production measurements, and paired rollback rehearsal remain open. |
| CI path filtering | `VERIFIED` repository-side | Workflow classification and documentation-only protections are covered by contract tests. This does not replace provider-backed release evidence. |
| Deployment topology checks | `VERIFIED` repository-side; provider verification `OPEN` | Compose topology checks enforce private backend/worker/database ingress and independent services. Darkube networking, ingress, restart, and failure-isolation evidence remain open until that environment is configured. |
| SaaS isolation model | `FINAL` | Dedicated application and database per customer is the only supported model. Shared-database multi-tenancy and RLS tenant isolation are permanently out of scope. |
| Release and recovery readiness | `OPEN` | Application rollback and production backup/recovery evidence are not claimed. Database recovery remains separately deferred under explicit owner risk acceptance. |

Repository-side verification must not be interpreted as production or Darkube readiness. Provider-dependent items remain open until observed evidence is recorded.
