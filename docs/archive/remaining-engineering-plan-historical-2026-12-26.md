Documentation HQ: [README](../../README.md)

# Remaining Engineering Plan (historical register snapshot)

> **ARCHIVED — historical working register, 2026-12-26 snapshot. Do not start
> work from this file.** It preserved the detailed workstreams, closed findings,
> and sequencing as they stood before the December 2026 documentation truth pass.
> Many referenced operator CLIs, control-plane/fleet modules, and `supabase_api`
> paths have since been retired; see
> [SOLO_MAINTAINER_SIMPLIFICATION.md](../architecture/SOLO_MAINTAINER_SIMPLIFICATION.md)
> and tag `archive/enterprise-saas-baseline`. For the current register of open
> work and ADR-002 freeze rules, use
> [REMAINING_ENGINEERING_PLAN.md](../REMAINING_ENGINEERING_PLAN.md).
> Links inside this archived copy are as they appeared in the original
> `docs/` location and may need that path prefix to resolve.

Status: ACTIVE
Scope: every recognized open engineering issue, its sequencing, and its acceptance test
Companion: [Working Guide](WORKING_GUIDE.md) (how to start work)
Date: 2026-09-19
Status updated: 2026-12-26 — pilot validation gates further engineering (ADR-002)

This is the single register of open engineering work and the **authoritative
source for both current status and sequencing**. The
[Enterprise SaaS Roadmap](architecture/ENTERPRISE_SAAS_ROADMAP.md) is the source
of intent. The [Architecture Status Ledger](architecture-status.md) is retained
as a **historical** record of the earlier pre-SaaS packages and uses a separate
ID namespace (`P0-00`…`P0-06`); it is not a second current source of truth.

This plan deliberately separates work an engineer can start today from work that
is blocked outside the repository. Provider-backed backup, measured RPO/RTO, a
live paired rollback rehearsal, a named operations owner, and explicit real-data
approval cannot be closed by writing code. They are recorded in Workstream E so
they are not mistaken for available work.

## Status: pilot validation gate (2026-12-26)

Per [ADR-002](<ADR-002-pilot-validation-gates-engineering.md>) and its
[OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md](<templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md>),
pilot validation now gates further engineering. No completed pilot evidence
record exists in the repository as of this date; the index at
[docs/pilots/](<pilots/README.md>) is intentionally empty.

- **Frozen unless covered by an ADR-002 exception:** net-new fleet or rollout
  automation, new evidence verifiers/probes/snapshots, new reliability or
  release-automation features, broad refactors, and growth of this plan beyond
  corrections required by the gate. The internal items below are deferred.
- **Still active:** security and correctness fixes on the active release chain,
  emergency rollback, defects that block a named pilot and are recorded in its
  pilot evidence record, and the human work to obtain external decisions.
- **External blockers (Workstream E):** no "writable now" option authorizes
  implementation by itself. E1–E5 require a named accountable owner and dated
  status; provider integration, measured RPO/RTO, live rollback rehearsal, and
  real-data use remain deferred until those decisions and approvals exist. All
  five decisions are open in
  [EXTERNAL_DECISIONS.md](<EXTERNAL_DECISIONS.md>).
- **Reopening:** a completed pilot evidence record with an explicit decision
  (`continue`/`expand`/`revise`/`stop`) is required before broader work resumes,
  and the resumed scope is limited to what that record justifies. Exceptions
  follow ADR-002.

## Corrections to prior assessments

Three claims made during the repository review of this date are corrected here and
the plan reflects the corrected versions.

1. `docs/architecture/ARCHITECTURE_BACKLOG.md` is not wholesale superseded. Its
   performance package is still open; its tenancy packages are not. B4 splits it
   rather than deleting it.
2. The `rls-gate` CI job is not dead scaffolding. The baseline migration really
   does execute `ALTER TABLE ... ENABLE ROW LEVEL SECURITY`
   (`alembic/versions/baseline_2026_08_26_schema.py:790-795`), and
   `scripts/check_rls_enabled.py` is Supabase/PostgREST exposure hardening, not
   tenant isolation. The check is legitimate and must be kept; only its name and
   documentation are misleading, because ADR-001 rejects shared-database RLS as
   a tenant-isolation model.
3. C8's problem statement said "all nine non-login routes are near-identical
   nine-line wrappers that each render `AtlasShell`". The count was wrong and so
   was the shape. Eight routes rendered the shell, not nine: `app/ritual/page.tsx`
   is a five-line server component that calls `redirect("/check-in")` and renders
   no shell at all. Nor were they near-identical wrappers — they happened to
   converge on the same nine lines only because every one of them duplicated the
   same `<AtlasShell />` call, while `dashboard/page.tsx` was a bare five-line file
   and the `--dashboard` modifier sat on `app/page.tsx` rather than on the route
   that names it. The conclusion C8 draws is unaffected, and the corrected count
   is what the ledger and the worklog record.

## Effort scale

| Size | Meaning |
| --- | --- |
| S | One focused session |
| M | Two to four focused sessions |
| L | Five or more focused sessions |

## Workstream A - Release and recovery integrity

| ID | Issue | Evidence | Deliverable | Acceptance | Size |
| --- | --- | --- | --- | --- | --- |
| A1 | `scripts/deploy_saas_release.py` was missing the interpreter bootstrap guard carried by every other operator CLI. | It is the only one of the five operator CLIs (`provision_`, `backup_`, `restore_`, `migrate_`, `deploy_`) without `if __package__ in {None, ""}: sys.path.insert(...)`; the other four carry it at lines 10-11. Without it the CLI breaks whenever `src` is not already importable, such as a plain interpreter invoked from outside the repository. `uv run` from the repository root **masks** the defect because it makes `src` importable regardless, which is why it survived. Confirmed: with the guard the CLI reaches the argument parser and proceeds to operator resolution instead of failing at import. | Add the guard. | The guard is present, and `python scripts/deploy_saas_release.py --help` reaches the argument parser (exit 0, `usage:` on stdout) from an unrelated working directory. A parametrised subprocess test covers all five operator CLIs. | S |
| A2 | The restore path is unreachable, even with `--test-only`. | `RestoreManager` requires a pre-registered target; `src/saas/backup_operations.py` `register_target` has no non-test caller (only `tests/test_saas_backup_operations.py:152,351,400,411`). The restore CLI exposed `--isolated-target` but no registration path, and `LocalBackupProvider.register_target` did not apply the production-name guard that `RestoreManager._validate_target` applies, so a production-named target could be persisted even though restoring into it would later fail. | Add a `register-target` subcommand to `scripts/restore_saas_environment.py` over the existing `register_target()`, restructured to subcommands like `backup_saas_environment.py`. Extract the target safety check into a shared `validate_restore_target()` used by both registration and restore so an unsafe target cannot be persisted. | A CLI-driven restore into a registered isolated target completes across separate processes. Live and production-named targets are rejected at registration and are not persisted. An unregistered target still fails closed. | S-M |
| A3 | The mandatory Phase 1 promotion gate is never executed by CI. | Zero matches for `saas-evidence` or `check_saas_phase1_evidence` under `.github/`; referenced only at `justfile:45-46`. `docs/architecture/ENTERPRISE_SAAS_ROADMAP.md:190` calls it mandatory. | Wire `just saas-evidence` into CI as a required fail-closed job. Also wire the validators that currently have no CI coverage: `verify_recovery_evidence.py`, `validate_rollback_rehearsal.py`, `verify_release_pair.py`. Two corrections to this row, both established while completing the Phase 1 remainder. First, `verify_rollback_evidence.py` is not uncovered — it is invoked three times in `.github/workflows/rollback-production.yml`, but those invocations cannot succeed, which is A6. Wiring it again would duplicate a broken call site rather than cover an uncovered gate, so A6 must be settled first. Second, the "fixture evidence exercising pass and fail paths" half is already satisfied: each of these scripts has pytest coverage, and `backend-quality` runs the full suite (`ci.yml:276`), so the tests that assert a forged signature is rejected already gate every pull request. What is genuinely missing is the real-bundle promotion gate and its placement. | CI fails when the evidence bundle regresses. The validator jobs run fixture evidence so both passing and failing inputs are exercised. | S |
| A4 | The control-plane API always serves an empty registry. | `backend_app/main.py:393` constructs `ControlPlane()` with no state path. `scripts/verify_process_contract.py:37` errors if any runtime template sets `OKR_CONTROL_PLANE_STATE_PATH`, and `tests/test_saas_environment_config.py:216` asserts it is absent. Provisioning writes `tmp/saas-control-plane.json`, which the API never reads. | Choose and implement one model: a durable contract-compliant control-plane store the API reads, or a read-only/stateless API surface with lifecycle metadata documented as living only in operator state files. Remove the contradiction either way. | The chosen behaviour is asserted by a test. The process contract check and the environment-config test agree with the documented model. No route returns an environment the operator never recorded, or the surface is explicitly documented as stateless. | M |
| A5 | Attestation verification never verifies the signature. | `scripts/verify_recovery_evidence.py:72-90` and `scripts/verify_rollback_evidence.py:50-72` check only a length floor, an algorithm name, and that `signed_payload_sha256` equals a digest recomputed from the same file, which is self-consistent by construction. | Implement real verification: HMAC-SHA256 through the configured attestation secret for `provider-signed`, and asymmetric verification against a configured public key for `ed25519` and `rsa-pss-sha256`. Reject `provider-signed` when no secret is configured. If asymmetric verification is deferred, `provider-signed` must fail closed and the docs must state the limitation. | A forged attestation (valid self-digest, fabricated signature string) is rejected by both verifiers. A correctly signed fixture passes. | M |
| A6 | The production rollback workflow's evidence steps cannot pass, so `rollback-production.yml` is unrunnable. | Both steps at `rollback-production.yml:68-76` and `:122-130` call `verify_rollback_evidence.py --manifest release-manifest/release-manifest.json --commit-sha ... --repository ... --output ...` with no `--cosign-reference` and no attestation key material. `verify_rollback_manifest` requires signed Cosign references (`verify_rollback_evidence.py:214-218`) and, when `require_attestation` is true, a complete `attestation` block (`:60-102`). The manifest is the `ghcr-release-manifest-<sha>` artifact from `publish-ghcr.yml:150-155`, and its producer `create_release_manifest.py:54-60` emits only `schema_version`, `repository`, `commit_sha`, `created_at` and `images`. Verified by building a manifest with that producer and passing the workflow's exact arguments: exit 2, `signed Cosign references are required for rollback evidence`. The pre-A5 revision `2e9dbbc` fails identically on the same input, so this predates A5; the Cosign check fails before the attestation is even reached. | Choose one model and implement it: pass `--cosign-reference` for each verified `image@digest` together with the attestation key material, or drop the verifier's Cosign requirement in favour of the `cosign verify` step the workflow already runs, and document the choice. Add a wiring-contract test asserting the chosen model. | Every step in `rollback-production.yml` can reach success, and a test fails if a future edit passes the verifier arguments it cannot satisfy. | S |

## Workstream B - Document and governance truth

| ID | Issue | Evidence | Deliverable | Acceptance | Size |
| --- | --- | --- | --- | --- | --- |
| B1 | The backup-evidence doc schema contradicts its own verifier, so following the doc always fails. | `docs/saas/hamravesh-backup-onboarding.md:71-105` uses `backup.id` and omits `created_at`, `checksum_payload`, and `attestation`. `scripts/verify_recovery_evidence.py:104-123,158` requires all of them. | Reconcile the doc to the verifier (preferred) or the verifier to the doc. Add a doc-schema conformance test. | A test asserts the fenced JSON in the doc satisfies the verifier's field contract, so doc drift fails CI. | S |
| B2 | The roadmap misstates what remains. | `docs/architecture/ENTERPRISE_SAAS_ROADMAP.md:54` claims the remaining blockers are operational verification, not repo-implementation gaps. That is false for Phase 2 (identity is unbuilt) and misleading for the Phase 1 frontend items. | Reword to separate externally-gated operational evidence from open repository implementation, and link this plan. | The roadmap names the open implementation workstreams and makes no implementation-completeness claim. | S |
| B3 | Documented behaviour diverges from the code. | `docs/bff-boundary-adr.md:40-41` claims origin controls and rate limiting; neither exists. `docs/evidence/security/rate-limit.json` reports `rate_limiting: passed` while its `observed` text describes session fail-closed behaviour. `spa-bff/README.md:29` states `BFF_REQUEST_TIMEOUT_MS` default `120000`; `spa-bff/src/config.ts:18` is `20_000`. `spa-web/README.md:53-56` and `docs/CONFIG_REFERENCE.md:116-117` document two env vars no code reads. `docs/bff-boundary-adr.md:232` says 7 test files and 65 tests; actual is 9 and 68. | Correct each claim to match observed behaviour, or implement the missing control under D4. Evidence JSON must describe what was actually observed. | No document claims a control that is not implemented. Evidence JSON accurately describes its control. The docs link check still passes. | S |
| B4 | The performance package sits inside a stale ledger. | `docs/architecture/ARCHITECTURE_BACKLOG.md:5` still reads `Status: ACTIVE - P0-00 performance recovery in progress`, while its P0-01 to P0-07 declare tenancy scope that `docs/ADR-001-multitenant-data-access-boundary.md` marks permanently rejected. Line 178 claims the performance probe is part of the production-readiness gate; no such probe exists. | Split the document: retain and re-scope a performance package, and mark the tenancy packages historical with a pointer to ADR-001 and the roadmap. Remove the false probe claim or satisfy it via C3. | The document no longer presents rejected tenancy scope as active work, and its remaining active package matches C1 to C3. | S |
| B5 | The RLS gate name implies rejected architecture. | `.github/workflows/ci.yml:79,133-134,470,480`; `scripts/check_rls_enabled.py:1-15`. The check itself is legitimate PostgREST exposure hardening. | Rename the CI job to a PostgREST/exposure name. Add a header comment to the script stating it is Supabase/PostgREST hardening unrelated to tenant isolation. Reference the distinction in `docs/architecture/ARCHITECTURE.md` and the lifecycle registry. | A reader cannot mistake the gate for tenant-isolation enforcement, and the check still runs and still gates CI. | S |
| B6 | Historical finding: the original quality-gate baseline set QG-001 and QG-002 to expire 2026-09-30; if left open, the checker would have failed from 2026-10-01. Both items closed before expiry. | `scripts/check_quality_gate_baseline.py:46` fails when `expires_on < today`. The original `docs/QUALITY_GATE_BASELINE.md:16-17` set QG-001 (repo-wide Ruff format) and QG-002 (repo-wide mypy) to 2026-09-30. The same script is an `always_run` pre-commit hook; the current baseline has no active exceptions. | Expand the gates to the promised scope or re-review and re-date the baseline items with a written rationale. Completed by expanding the gates and closing both items. | `python scripts/check_quality_gate_baseline.py` passes; QG-001/QG-002 are recorded closed and the generic expiry checker remains active for future exceptions. | S-M |
| B7 | Repository memory has gaps and an unmerged change set. | `docs/WORKLOG.md` is gitignored (`.gitignore:86`) and its newest entry is 2026-09-01, so it misses the OIDC and stateless-logout commits. The working tree holds uncommitted changes to `spa-bff/src/session.ts`, `src/saas/control_plane.py`, `src/saas/identity_contract.py`, four docs, and untracked `src/saas/entitlement_policy.py`, `identity_ports.py`, `operational_evidence.py` plus their tests. | Commit or explicitly park the work in progress. Append worklog entries for the OIDC and revocation work per the append-only discipline in `docs/ARCHITECTURE_DELIVERY_SYSTEM.md`. | `git status` is clean, or the parked work is documented with a resume condition. The worklog reflects the recent commits. | S |
| B8 | Declared surfaces are inert. | `spa-web/src/components/atlas-shell/AdminModePanel.tsx:17` declares a `security` tab absent from `ADMIN_TABS:19-26` with no render branch. `useAiProgressAssist.ts:76-164` never calls `aiProgressDecision()` (`shellAnalyticsUtils.ts:107-137`), so documented `NEXT_PUBLIC_OKR_AI_SYNC_*` env vars are inert. `RitualModePanel.tsx:4` imports `rtlStyle` and never uses it. | For each, implement or remove. Either disposition is acceptable; leaving a declared surface inert is not. | No unreachable declared UI tab, no documented-but-unread env var, no dead import. C4's linter will catch the last one. | S |

## Workstream C - Frontend performance corridor and quality gates

The performance items originate in the P0-00 package of
`docs/architecture/ARCHITECTURE_BACKLOG.md` (lines 145-181), which names
`Owner: frontend/...` and `Risk: Critical`.

| ID | Issue | Evidence | Deliverable | Acceptance | Size |
| --- | --- | --- | --- | --- | --- |
| C1 | No client caching for current user, cycle list, or team list. The shell refetches on every mount, and the cycle list is fetched twice per mount. | `useAuthBootstrap.ts:11-34` calls `/api/session/me` per mount. `useDeepLinkCycleBootstrap.ts:146-155` and `useCyclesSource.ts:35-44` both issue the identical `cycles.all` plus `cycles.active` pair, so a mount costs five read requests before the snapshot starts. `useAdminResources.ts:38-89` refetches users and teams on each admin entry. No React Query or SWR dependency exists. | Add a minimal short-TTL cache module in the existing hook style, with explicit invalidation wired to the mutation paths that change those three datasets. Route both cycle sources through one shared cache entry so the duplicate pair collapses to one. | Navigating between modes issues no duplicate session, cycle, or team fetch within the TTL, and the cycle pair is requested once per mount. A mutation that changes a cached dataset invalidates it. Tests cover TTL expiry, invalidation, and the in-flight dedupe. | M |
| C2 | No Suspense streaming. All ten Atlas panels are eagerly imported into one client component. | `AtlasShell.tsx:36-51` eager imports. No `loading.tsx`, `error.tsx`, or `not-found.tsx` under `spa-web/src/app`. No `React.lazy` or `next/dynamic` in `src`. | Add route-level `loading.tsx`, `error.tsx`, and `not-found.tsx`, and code-split the mode panels so the shell becomes usable before the snapshot resolves. | The authenticated shell renders usable chrome before the snapshot resolves. The `useShellAccessControl` login redirect, admin role gate, and forced-password-change flow are unchanged and still covered by tests. | L |
| C3 | No owner-approved numeric authenticated SPA budget or successful warmed-stack release artifact exists. | Repository implementation now includes `test_authenticated_shell_request_waterfall` in `tests/test_e2e_playwright_spa_login_to_atlas.py`, a CI path classifier/wiring check, and `scripts/probe_frontend_budget.py` in the protected pre-release workflow with a separate report artifact. Independent review passed the browser-waterfall case and focused probe/release-contract checks, then found that empty `Server-Timing` data could validate; a fail-first regression and strict correlation requirement are now independently approved. No warmed-stack artifact or approved numeric budget is present. A read-only GitHub check on 2026-09-29 returned zero configured repository environments and no runs or qualifying frontend-budget artifacts for the Darkube pre-release quality-gate workflow. GitHub auto-creates a referenced missing environment without protection rules or secrets, so the protected acceptance still requires repository-admin configuration of environment protections and the required runtime inputs ([GitHub Docs](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments)). `scripts/diagnose_page_load.py` remains offline trace analysis, not live browser evidence. | Keep the deterministic request-waterfall test in PR CI for request ordering, parallelism, de-duplication, and no refetch on a warm cache. Keep the pinned-condition authenticated browser probe in release evidence, correlating browser timing with forwarded `Server-Timing`. Do not add noisy wall-clock thresholds to PR CI or invent a release threshold. | PR CI fails on deterministic waterfall/count regressions only. The release probe records browser/build/stack/data mode/cache state and reports an unscored page measurement until a release owner approves metric, budget, sample count, and aggregation. Every recorded `/api/backend/v1/read/query` must include `app`, `data`, and `bff-upstream` timings, and the artifact must contain at least one such request. C3 remains open until the protected warmed-stack run produces an approved, successful artifact; local fixtures do not close it. | M |
| C4 | No lint gate for either JS/TS package, and `spa-bff` has no `typecheck` script. | No ESLint, Prettier, or Biome config exists anywhere. `spa-bff/package.json:10-19` has `build` but no `typecheck`. Root `package.json:9-13` covers only `spa-web` typecheck plus `spa-bff` build. | Add a minimal flat-config ESLint covering both packages with rules that matter here: unused variables, no explicit `any`, no floating promises. Add a `spa-bff` typecheck script. Wire both into root `package.json` and `justfile`. | `just lint` and `just typecheck` cover both JS packages. The dead import at `RitualModePanel.tsx:4` is surfaced as a violation. | M |
| C5 | In-app password change was unreachable (closed locally 2026-09-26). | Original finding: `PasswordChangePanel.tsx` was mounted only from the login page. A compact signed-in entry is now mounted from AtlasShell. Follow-up browser E2E in `tests/test_e2e_playwright_spa_login_to_atlas.py` exercises the real SPA proxy → BFF → local TCP backend path: wrong current password returns 401, a valid change returns 200, and the pre-change session is rejected (`/api/session/me` returns 401) so the browser must sign in again. All 17 opt-in SPA E2E tests passed locally on 2026-09-29; the full Python suite passed 1,500 tests with 30 skipped. **Update 2026-12-21:** password changes and admin resets now bump `token_version`; the E2E assertion requires the old session's rejection and a fresh login. | Implemented: actor-bound self-service API, current-password verification, and signed-in entry point. | A signed-in user can change their password; the change revokes every pre-change session for the account, including the caller's, and the UI returns them to the sign-in form. Unit/backend tests and a local browser-to-BFF journey cover success/failure and session invalidation. Supabase mode remains covered by test doubles; no live provider verification is claimed. | S-M |
| C6 | Frontend E2E coverage is incomplete. | `tests/test_e2e_playwright_spa_login_to_atlas.py` now directly loads Atlas, Dashboard, Check-In, Daily, Ritual, Timeline, Weekly, and Retrobox with route-specific assertions for all three roles; it directly loads Admin for all roles and verifies the member’s safe root destination. Admin exercises user/team reads, downloads and inspects the backup JSON (including password-hash redaction), and refreshes a rendered audit summary with a recent event. Each role submits one owned, seeded ACTIVE key-result check-in and verifies the obligation leaves the pending queue. Existing coverage also asserts a selected deep link, a rendered alignment edge, and RTL work history. Four relevant E2E scenarios passed locally; the admin scenario passed again after the final audit event-render assertion. Hosted CI [run 36438399345](https://github.com/FaraatarTID/okr/actions/runs/36438399345) passed on `c4e3710`; `spa-e2e` ran all 16 tests with 0 skipped. | Extend E2E coverage for the uncovered direct routes and role outcomes, then add safe, isolated assertions for the remaining admin surfaces. | Visit each non-admin route as admin, manager, and member with route-specific UI assertions. Admin completes users/teams/backup/audit; managers retain Cycles-only access; members are denied Admin on direct visit, not merely hidden from its navigation. Direct-load a supported deep link and assert selected state. Verify alignment and RTL in rendered UI states. Test data is isolated per run. | M |
| C7 | The `spa-bff` local test setup collects duplicates. | `spa-bff/tsconfig.json` includes `test/**/*.ts`, so compiled tests land in `dist/test/*.test.js`, and `spa-bff` has no `vitest.config.ts`. Locally vitest collects `dist/` duplicates as well as `test/*.test.ts`. CI escapes only because `dist/` is gitignored. | Add `spa-bff/vitest.config.ts` excluding `dist/**`. | A local `npm test --workspace spa-bff` collects each of the 9 test files once, with no `dist/` duplicates. | S |
| C8 | Every navigation remounts the shell. Eight non-login routes each rendered `AtlasShell` as a near-identical wrapper, so client-side navigation repeated the entire bootstrap waterfall instead of reusing the mounted shell. | `spa-web/src/app/page.tsx:1-9` and the equivalents under `admin/`, `check-in/`, `daily/`, `dashboard/`, `retrobox/`, `timeline/`, and `weekly/` all rendered the same component. This is the mechanism behind the "across navigation" defect in `docs/architecture/ARCHITECTURE_BACKLOG.md:158`. | Adopt a shared Next.js route group layout that renders `AtlasShell` once and keeps it mounted across mode navigation, with the mode derived from the pathname. Consolidate the duplicated route files. | Navigating between modes does not remount the shell: the session bootstrap, cycle bootstrap, and snapshot effect each run once, and the snapshot poll is not restarted on navigation. | M |
| C9 | Forced password change is bypassable. | `readSessionUser()` returns `must_change_password` (`spa-web/src/lib/api/auth.ts:10`), but only `login/page.tsx:80-83` acts on it. `useAuthBootstrap.ts:15-19` calls `setUser` unconditionally and `AtlasShell` never inspects the flag, so navigating directly to `/` or reloading after login reaches the shell without the prompt. | Enforce the flag at the shell boundary, in the same place role gating is enforced, so it cannot be bypassed by navigation. | A user with `must_change_password: true` is forced to the change flow on any route; a cached or seeded session cannot bypass it. | S |

## Workstream D - Enterprise identity (Phase 2)

Hard prerequisite: T24 must connect the D1 verifier to the callback before any
real OIDC login path is exposed. Shipping an OIDC login without signature
verification would be worse than having no login.

| ID | Issue | Evidence | Deliverable | Acceptance | Size |
| --- | --- | --- | --- | --- | --- |
| D1 | The isolated BFF ID-token verifier exists; callback integration remains open. | T18 implemented `spa-bff/src/oidc-token-verifier.ts` with generated-key coverage in `spa-bff/test/oidc-token-verifier.test.ts`. It accepts only RS256/ES256/PS256, selects a compatible key by `kid`, validates signature, exact issuer, client audience and `azp`, bounded ASCII `sub`, `exp`/`iat` with at most 60 seconds of tolerance, and nonce by constant-time digest comparison. It requires boolean `email_verified: true`, bounds JWKS cache TTL, unknown-`kid` refresh, and fetch timeout. The independent review is PASS; see `.superpowers/sdd/2026-09-23-remaining-engineering-execution/task-T18-report.md` and `task-T18-review.md`. The verifier is not imported by `spa-bff/src/server.ts` or any route; no production issuer/JWKS/client configuration or live-provider interoperability is established. The Python discovery contract still only compares `jwks_uri`, and `src/saas/identity_ports.py` still accepts a caller-supplied `signature_valid` signal; neither is the BFF trust boundary. | T24 must configure the approved issuer, JWKS fetch, and client, then invoke the verifier in the BFF callback before trusting claims or minting a session. Select the key by `kid`, allow only RS256/ES256/PS256, and hard-reject `none` and every `HS*` algorithm (algorithm confusion). Verify `iss` exactly, `aud` contains the client id, `exp`/`iat` within a 60-second clock skew, and `nonce` in constant time. Cache the JWKS in-process with a TTL and refetch once on an unknown `kid`. | A token with a valid payload and invalid signature is rejected. `alg: none` and an `HS256` token signed with the JWKS public key are both rejected. A correctly signed fixture passes. Callback integration and production identity configuration remain gated by T24. | M-L |
| D2 | No OIDC login exists. The callback cannot live in the BFF alone. | `spa-bff/src/server.ts` exposes only `/session/login`, `/session/me`, `/session/logout`. The browser never reaches the BFF directly: `spa-web/src/lib/bff-proxy.ts:3` resolves `BFF_PUBLIC_ORIGIN`, and all browser session traffic goes browser to `spa-web` route handlers (`spa-web/src/app/api/session/{login,logout,me}/route.ts`) which relay `Set-Cookie`, so cookies are stored on the **spa-web origin**. `redirect_uri` must therefore be the public SPA origin plus a new Next passthrough, not a BFF path. | Build the flow across both packages: BFF `/session/oidc/authorize` and `/session/oidc/callback` with `state`, `nonce`, and PKCE S256, plus matching `spa-web/src/app/api/session/oidc/{authorize,callback}/route.ts` passthroughs. Reuse the existing session issuance, cookie, and CSRF helpers rather than re-implementing them. Fail closed on every missing trust signal with a distinct status and error code per failure mode. | A full authorization-code login against a mock IdP issues a working session on the spa-web origin. Replayed `state`, mismatched `nonce`, a tampered code, and unconfigured identity each fail closed with a distinct tested response. | L |
| D3 | Session revocation is process-local, fails open, and is unreachable in production for two independent reasons. | `spa-bff/src/session.ts:7` holds an in-process `Map`; `isSessionRegistryActive` returns true for a null, empty, or unknown session id (`:132-139`). `revokeSessionsForIdentity` is called only from `test/identity_session_revocation.test.ts` (since renamed `session_user_normalization.test.ts`, see D3b). More seriously, `external_subject` exists at exactly three lines, all in `session.ts` (`:19,71,180`), and `normalizeSessionUser` (`server.ts:169-179`) never copies it, so every real session records `externalSubject: undefined` and the identity match can never succeed. **Update 2026-09-29 (see D3b):** three things this row describes no longer exist in the tree. Two were removed by D3b: the process-local `externalSubject` map with `revokeSessionsForIdentity`, and the duplicate `server.ts` `normalizeSessionUser` that dropped `external_subject`. The third, `isSessionRegistryActive` and its unknown-id fail-open, was replaced earlier by the T23 backend registry and is not a D3b change; a search finds no reference to it. The backend half is unchanged: no Python source references `external_subject` and the `user` table has no such column (D8), so no real session carries one yet. The text above is retained as the original finding. | Fix the dead field end-to-end (preserve `external_subject` in `normalizeSessionUser`, and have the backend return it, which cascades into the OpenAPI, route-policy, and allowlist regeneration chain). Introduce a revocation port with an explicit tri-state result (`active` / `revoked` / `unavailable`), where `unavailable` denies and maps to 503 rather than allowing. Expose a real deprovision route with admin plus CSRF enforcement, and a service-to-service variant for SCIM. | Revocation on one instance is observed by another. A genuine logout invalidates the server-side session. An unknown session id is rejected in production. An unreachable store denies rather than allows. | L |
| D4 | The BFF has no rate limiting and no origin enforcement, while the docs claim both — and the new OIDC routes are outside every existing gate. | No rate-limit or origin code in `spa-bff/src`; the only mention is a comment at `proxy.ts:100-102`. The CSRF rejection branch at `server.ts:550-558` had no test because every test supplied a valid token — **closed at `339e175` by `spa-bff/test/csrf_rejection.test.ts`**. `POST /session/login` has no session, CSRF, or origin check; `/session/logout` has no CSRF or session check. **Correction (2026-09-23): the OIDC clause is prospective, not current.** No `/session/oidc/*` route exists yet, so the bypass this sentence describes arrives with D2 — it is not a gap that exists today, and the rate-limiting and origin work below is what must land alongside D2 rather than after it. | Add an `onRequest` rate limit with a general bucket and a tighter auth bucket covering `/session/login`, `/session/oidc/authorize`, `/session/oidc/callback`, and the proxied login, returning 429 with `Retry-After`. Add an origin check for cookie-authenticated state-changing routes, and add CSRF gating to login and logout. Ship this with D2, not after it. | Rate-limit and origin rejection are enforced and tested. An invalid-CSRF request receives 403 `INVALID_CSRF_TOKEN` in a test. A third request from one IP against a limit of two receives 429. | M |
| D5 | SAML, SCIM, MFA policy, and entitlements are unbuilt. | `src/saas/identity_ports.py` is ports plus in-memory test doubles with zero production importers. `src/saas/entitlement_policy.py` is inert: `enforcement_enabled` defaults false and `pre_saas()` hard-disables it. `docs/architecture/ENTERPRISE_SAAS_ROADMAP.md:99-117` targets all of these in Phase 2. | Sequence behind D1 to D4 and behind a concrete customer requirement: SCIM provision and deprovision, SAML where required, MFA policy passthrough, and entitlement enforcement consistent across UI, API, and worker paths. | Each capability, when taken, has a contract test and a fail-closed default. Entitlements are enforced consistently across UI, API, and worker. | L each |
| D6 | Two mutually incompatible session-token formats already coexist, so neither side's token can be validated by the other. | `src/saas/identity_contract.py:457-501` `issue_app_session_token` emits `{v: "oidc-session-v1", actor, username, provider, subject, email, ...}` with no `sid` and no `user` object. `spa-bff/src/session.ts:221` requires `v === "v1"` and reads `payload.sid` plus `payload.user`. Python serializes with `json.dumps(sort_keys=True)`, TypeScript with insertion-ordered `JSON.stringify`, so the bytes never match either. | **DECIDED (D6-1, BFF owns the session).** The BFF remains the only minter. The Python `issue_app_session_token` / `verify_app_session_token` pair (`identity_contract.py:457-501`, `:503`) is deprecated and non-authoritative; it must never be treated as a second authority. The 2026-09-29 D6-4 search covered all 22 current branch heads across the five repositories visible to the authenticated GitHub account and global indexed public GitHub code results for the tag and function names. Inspected non-OKR hits were storage-label, salt, claim-shape, or signature-format collisions; none matched this token formula. This still cannot inspect private, deployed, non-indexed, generic-parser, or historical-only consumers. Keep the pair pending evidence for those remaining scopes and any compatibility migration. The current Python mint formula (tag `oidc-session-v1`, flat claims, and compact sorted JSON) is recorded below for audit. | Exactly one implementation can mint a session the BFF accepts, and the other is documented or removed. A test asserts the BFF rejects a Python-issued token. | S-M |
| D7 | `token_version` is frozen at login on the proxy path, so a mid-session account-version bump was not seen by ordinary API calls. | Before T21, `spa-bff/src/server.ts` forwarded the cookie version only when present, and the common backend service dependency did not compare it with current account state. `/session/me` and selected handlers performed narrower checks. T21 now requires a valid version from the verified BFF session and compares it with the current active account version in the shared backend dependency on every actor-bound request; TCP and Supabase API modes agree, with stale=401 and unavailable=503. Independent review approved; see `.superpowers/sdd/2026-09-23-remaining-engineering-execution/task-T21-report.md` and `task-T21-independent-review.md`. 2026-09-27 integration follow-up: a background cache invalidation caller cannot use generic `/v1/state/{key}` with a synthetic `system` actor, so a fixed-purpose signed actorless `/v1/internal/cache-invalidation` route now handles only `okr:cache:invalidation_ts`; generic state authorization is unchanged. Strict configured DB/Redis operations return 503 on provider errors without local-memory fallback, while generic state reads retain their prior behavior. The focused cache and security-state suites pass (32 tests), and independent review approved the provider and compatibility fixes. The admin mutation E2E passed after the final provider fix (1/1 in 53.24s); its SQLite-backed log records two internal cache-invalidation 200 responses and no token-version 401, signing-key 401, or 503. This is local evidence, not deployment evidence. | The selected bound is the next proxied request after an account `token_version` bump. Password changes and admin resets now perform that bump (2026-12-21), delivering the operational trigger D10 tracked; per-session logout remains D3. | Every actor-required operation rejects a stale session version on its next request, and lookup failure does not pass the request. A bump invalidates all sessions for that account. | M |
| D8 | OIDC user resolution depends on an unverified identity assumption. | `SessionUser.id` is a required positive integer (`spa-bff/src/session.ts:10`, enforced at `session.ts:161` and `server.ts:160`) and an ID token cannot supply it. The only path that avoids a backend change is calling the existing `GET /v1/auth/me` with `x-okr-actor: <email>`, which relies on the internal `username` happening to equal the email (`backend_app/routers/platform_routes.py:128-142`). **Assumption REFUTED against real provisioning (read-only counts, 2026-09-20).** On the database named by `deploy/docker/.env` the `public."user"` table has exactly 1 row: `username LIKE '%@%'` = 0, non-email usernames = 1, and the row is `username = 'admin'` — the hardcoded bootstrap admin (`src/crud_auth_helpers.py:1082-1089`). Normalized-username collisions = 0, non-lowercase or padded usernames = 0. The table's 12 columns are `id, username, password_hash, must_change_password, password_changed_at, display_name, role, manager_id, created_at, is_active, team_id, token_version`: there is **no `email` column and no `external_subject` column**, so `username` is the only identity string that exists. | **Outcome locked to the M-L path.** The cheap `/v1/auth/me` exchange cannot resolve any user in the current database, because the sole account's username is not an email, and nothing in the repo provisions an email-username row (no JIT/OIDC provisioning path exists). Do not implement D2's user resolution on the cheap path. Either add an `external_subject` column on `User` (a migration, so it is separately gated by the `alembic/versions/` freeze and by whatever backfills the bootstrap admin) or add a backend enterprise-exchange endpoint taking verified `{iss, sub, email}`, which cascades into the full OpenAPI, route-policy, and auth-matrix regeneration chain. Re-run the counts before implementing, and confirm the invariant on the target deployment, not only this one. | The chosen resolution path is verified against real provisioning, or the new endpoint exists with its contract, allowlist entry, and matrix row. | S to verify, M-L if the endpoint is needed |
| D9 | An unverified `email_verified` claim is accepted as identity, so an unverified or self-asserted address can claim another user's account. | `email_verified` is carried but never enforced. It appears at `src/saas/identity_contract.py:436` (read from the ID token, defaulting to `False` when absent) and `:487` (copied into the session payload), plus four assertions in `tests/test_saas_identity_contract.py`. A repository-wide search of `*.py` / `*.ts` / `*.tsx` finds no comparison of the claim against `true` and no rejection path. The identity contract maps the email straight into both `actor` and `username` (`:482-483`), and the backend resolves the actor by exact `User.username` match (`backend_app/routers/platform_routes.py:138-142`), so an unverified email is sufficient to assume that identity. | Fail the OIDC exchange and the session-minting path closed when the claim is missing, not a boolean, or `false` — treat `email_verified` as required, not advisory. Whether enforcement is possible depends on the outstanding human answer about whether this IdP always asserts the claim as true for legitimate users; if it does not, define an explicit fallback that does not silently trust the address. Add a distinct error code per failure mode, consistent with D2's fail-closed convention. | A token whose `email_verified` is missing, `false`, or non-boolean fails closed at the exchange and mints no session, with a test for each case. A token with `email_verified: true` still succeeds. | S to verify, M to implement |

### D6 reference: the current Python mint formula (recorded, not implemented)

Recorded so the later consumer search for D6-4 can recognise the real artefact
instead of guessing. This is a description of what exists today, not a proposal
and not code to add.

- Tag: `"oidc-session-v1"`, emitted as the `v` field.
- Shape: a single flat object, no nested `user` object and no `sid`.
- Fields: `v`, `iat`, `exp`, `expires_at`, `actor`, `username`, `provider`,
  `subject`, `email`, `email_verified`, `name`, `issuer`, `aud`, `role`, `roles`.
- Serialization: `json.dumps(payload, separators=(",", ":"), sort_keys=True)`,
  then base64url.
- Encoding: `f"{payload_part}.{signature}"` where `signature` is the lowercase
  hex HMAC-SHA256 of the base64url payload, keyed by the configured secret.
- Divergence from the BFF format, for the search's benefit: the BFF writes
  `v: "v1"` and requires `sid` plus a nested `user` object, and serializes with
  insertion-ordered `JSON.stringify`, so neither the tag, the shape, nor the
  bytes match.

A consumer search should look for the literal `oidc-session-v1`, for a
`payload.signature` split on a single `.`, and for verification callers of
`verify_app_session_token`.

### T17 verification of D6-1 and the D6-4 boundary (2026-09-29)

The BFF remains the only minter and verifier of session cookies accepted by
authenticated BFF operations. Its verifier requires `v: "v1"`, a `sid`, and a
nested `user` (`spa-bff/src/session.ts`); the focused behavioral test in
`spa-bff/test/session.test.ts` constructs a correctly HMAC-signed, unexpired
Python-format `oidc-session-v1` token and confirms that verifier rejects it.
The Python `issue_app_session_token` / `verify_app_session_token` docstrings in
`src/saas/identity_contract.py` already mark both functions deprecated and
non-authoritative. Their Python tests remain compatibility characterization.
The backend's shared session registry governs revocation and request admission;
it does not mint or verify a second session-cookie format.

The local inventory covered this repository's `src`, `spa-bff`, `spa-web`,
`backend_app`, `tests`, `scripts`, and `deploy`, plus those same directories in
the locally available `C:/Faraatar-TID_Apps/worktrees/okr/urban-den/okr`
checkout. A read-only sweep of `C:/Faraatar-TID_Apps`, excluding `.git`,
`node_modules`, and virtual environments, found only these OKR checkout copies
of the implementation, tests, and documentation. No production caller of the
Python pair was found in that local scope.

On 2026-09-29, the authenticated GitHub account exposed five repositories:
`FaraatarTID/okr`, `KnowledgeManagement`, `NewsAnalyst`,
`market-opportunity-finder`, and `DeepResearch`. Read-only mirrors contained 22
current branch heads across those repositories. A `git grep` sweep of every
branch-head tree for `issue_app_session_token`, `verify_app_session_token`,
`oidc-session-v1`, and `app_session_token` found matches only in `okr` (the
implementation, compatibility tests, and task documentation); the other four
repositories had no matches. Owner-scoped GitHub code search also found only
`okr`, but some repo-scoped queries were rate-limited, so the mirror scan is the
stronger account-repository evidence. A separate global GitHub code-search pass
on 2026-09-29 queried `oidc-session-v1`, `issue_app_session_token`, and
`verify_app_session_token`; GitHub returned 16, 9, and 21 indexed public-code
matches respectively, with `incomplete_results: false`. Inspection of every
non-OKR result found storage-label and symbol-name collisions, not a consumer of
the recorded payload/signature contract. For example, the `time-to-therapy`
match emits a three-part HS256 JWT, while the closest two-part HMAC match in
`QingyiCompass` requires different `union_id`/`open_id` claims and does not
reference OKR ([JWT implementation](https://github.com/Saurav-Kalaskar/time-to-therapy/blob/71da8e412f1aa35d610cf8b0ee39dd3b2fc9bb8c/backend/auth.py), [two-part verifier](https://github.com/wingsluo1123/QingyiCompass/blob/c21258cca66bb626615ef747ba5de0f5cf7bb70f/rag_server/main.py)). The literal tag also appears as a Keychain account label for a stored refresh-token, not as a parser for this format ([storage label](https://github.com/wowlocal/snippets/blob/1e10ff4f50627d03e3749f2ab937be1e0712fe7a/snippets/Sync/SyncBackendSelectionStore.swift)).

These searches cover indexed public code and the account's current branch heads,
not private, deployed, non-indexed, generic-parser, or historical-only
consumers. D6-4 deletion remains gated on establishing whether any such
consumer verifies the recorded mint formula and on any compatibility
migration that evidence requires. The pair stays deprecated and
non-authoritative in the meantime.

## Workstream E - Provider-gated and externally blocked

Recorded so these are not mistaken for startable work. Do not begin one without
its trigger. Decision ownership and sign-off are tracked in
[EXTERNAL_DECISIONS.md](<EXTERNAL_DECISIONS.md>). Under the pilot validation
gate above, the "writable now" options in this table are not authorized merely
because they are writable; they resume only after a completed pilot evidence
record or an ADR-002 exception, and E1–E5 each additionally require a named
owner and dated status.

| ID | Item | Classification | Trigger, and what code could do meanwhile |
| --- | --- | --- | --- |
| E1 | Provider-backed backup and restore | EXTERNAL | Requires a selected provider and its API contract. `select_backup_provider(test_only=False)` raises, `LocalBackupProvider` is explicitly test-only, and `deploy/darkube/prerelease/README.md:24` forbids inventing a Darkube API. Writable now: a provider-agnostic HTTP backup provider skeleton and config loader behind the existing ports. |
| E2 | Runtime adapter for a real deploy | EXTERNAL | `RuntimeAdapter` is a Protocol whose only implementation is `LocalRuntimeAdapter`, which never starts a service. Writable now: define the adapter shape, or document that the local adapter is the only one. |
| E3 | Paired application rollback rehearsal | EXTERNAL plus CODE | `darkube-prerelease.yml` takes `rollback_result` as a manual choice input and `verify_darkube_deployment.py` verifies one release only. Writable now: emit the `execution` block that `verify_rollback_record()` already requires at `scripts/verify_rollback_evidence.py:197-204`, so the strict validated path becomes reachable. |
| E4 | Kubernetes manifests for the SPA and BFF | CODE, low priority | `deploy/k8s/*.yaml` are placeholders (`REPLACE_WITH_RELEASE_DIGEST`, empty secret strings) with no web or BFF Deployment, no Ingress, ConfigMap, HPA, or namespace, and no workflow references them. |
| E5 | Named operations owner and explicit real-data approval | EXTERNAL, human | `UNASSIGNED` in the roadmap, `docs/saas/phase-1-entry-evidence.md:64`, and `docs/saas/release-signoff.md:10`; `real_data_approval` is false. No engineering action closes these; the verifiers already reject `UNASSIGNED`. |
| E6 | Phase 3 scope | DEFERRED | Per-environment SLOs and alert routing, tenant-aware audit tooling, rolling-version compatibility and expand/contract migrations, disaster-recovery drills, noisy-neighbor protection, data residency, and a cost and capacity model. |

## Workstream F - Read-path authorization parity

Raised on 2026-09-21 while verifying an external static-analysis review, which
reported three unscoped read kinds. Verifying it widened the finding: the two data
paths disagreed about actor scope for **fourteen** kinds, and the guard that was
supposed to prevent that enumerated the kinds it checked, which made the list
itself the defect. `_validate_read_scope` is now deny-by-default and runs before
dispatch for both paths, so the **omission** class is closed: a read kind can no
longer be served unscoped merely by not being registered.

The guard enforces directly decidable scope rules on both paths. The six
cycle-scoped HTTPS row filters were subsequently corrected under F3, whose row
below records the individual fixes and their fail-first tests. T02 has since
completed F1's six-kind non-admin TCP/HTTPS payload-parity acceptance, including
task visibility and minimal assignee-only parent context;
P0-2 records the bounded scope and exact hosted CI evidence. T03 has completed
the F2 actor-presence audit across the seven enumerated read kinds. Its accepted
negative and positive controls establish rejection before protected reads and
reachability through real scoped paths. T03 does not establish complete Goal/Task
`node.get` serialization: the reports record a separate `DetachedInstanceError`
after authorization. A bounded local follow-up now eager-loads the Goal and Task
relationships traversed by the existing serializers, with real authorized-route
regressions for both payloads; it preserves the response shape and does not widen
T02/P0-2 or T03/F2 acceptance. Focused tests and hosted CI run 36544259203 passed on commit f91b52e, including the full Python suite.
The deny-by-default guard alone is not
evidence of payload parity; the six-kind parity tests provide that evidence.

Reachability, established from configuration rather than assumed: the HTTPS read
path is **not** reachable in the enforced `single_tenant_saas` profile, because
`src/saas/environment_config.py:51-67` rejects any `OKR_DATA_ACCESS_MODE` other
than `database` and raises when `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, or
`SUPABASE_ANON_KEY` is non-empty ("HTTPS Supabase fallback is disabled"). Both
`resolve_read_mode()` triggers for HTTPS are therefore closed in that profile. The
path **is** reachable in the alpha/self-hosted `supabase_api` compatibility mode,
and the automatic DB-unreachable fallback would engage anywhere those credentials
are configured. Severity is scored on the alpha/self-hosted configuration.

| ID | Issue | Evidence | Deliverable | Acceptance | Size |
| --- | --- | --- | --- | --- | --- |
| F1 | The HTTPS read path served fourteen kinds with no actor scoping, including `audit.summary`, which returns 403 to a non-admin on the TCP path. | `read_query_helpers.py` returned over HTTPS at `:271` before any TCP branch ran, and the pre-dispatch guard covered 8 of the 26 allowed kinds; the remaining 18 were unchecked, of which 14 were scoped on TCP. The divergent kinds (14): `audit.summary`, `users.all`, `users.team_members`, `cycles.all`, `cycles.active`, `node.detect_type`, `krs.by_cycle`, `krs.needing_checkin`, `tasks.by_cycle`, `work_logs.by_task`, `experiments.for_retro_window`, `retros.team`, `alignments.context`, `mindmap.root`. **Correction (2026-09-21):** this row and the review that produced it originally said *thirteen*. The enumerated list is fourteen items; the count was simply mis-added, and the list was right. Because the count was carried into the commit message on `48471d5`, it is corrected here rather than rewritten out of history. Fail-first evidence: with a non-admin scope the HTTPS path raised nothing at all for `audit.summary` and `users.all` (`DID NOT RAISE`). The parity test could not catch this because its HTTPS half monkeypatched `read_query_via_supabase_api` to return the expected payload and then asserted that payload, over 2 of 26 kinds with an admin scope. All fourteen are now enforced on both paths; the route from eight to fourteen is recorded in F3 and F4. | Replace the enumerating guard with a deny-by-default policy mapping every allowed kind to its scope rule; run it before dispatch for both paths; pass the resolved scope into `read_query_via_supabase_api` instead of `_ = actor`; scope `teams.all`/`teams.by_id` to the actor's team membership; remove the never-implemented `mindmap.children`; make `get_node`'s actor-optional fail-open an explicit `allow_unscoped` exception with a static call-site guard; rebuild the parity test over every allowed kind under a non-admin scope. | `get_read_scope_policy_kinds()` equals `get_read_query_allowed_kinds()`; an allow-listed kind with no rule is refused 403 on both paths; out-of-scope requests are refused 403 on both paths; `teams.all` filters to membership in the query; a made-up kind cannot execute. **Met:** T02 provides restricted non-admin TCP/HTTPS payload parity for all six kinds, including owner-or-assignee task visibility, minimal assignee-only parent context, negative filters, and bounded explicit errors. See [the dual-mode parity tests](../tests/test_dual_mode_parity.py) and [the Supabase-mode removal tests](../tests/test_supabase_api_mode_removed.py); P0-2 records hosted CI verification. The separate Goal/Task `node.get` serialization follow-up is tracked under F2 and does not change this parity acceptance. | M |
| F2 | Seven read kinds rely on `get_node(..., actor_username=...)` for their scope, and the TCP authorization inside `get_node` is conditional on the actor being present. | `src/crud_query_helpers.py:70` previously authorized only when an actor was present; it now raises `UnscopedNodeReadError` unless `allow_unscoped=True`, and `tests/test_crud_authorization.py` pins refusal and the absence of empty-actor call sites. **T03 completed the seven-kind actor-presence audit:** actorless and mismatched requests are rejected before protected reads, while authorized controls reach real scoped readers. Evidence: [backend actor-presence tests](../tests/test_read_actor_presence.py) and [BFF actor-presence tests](../spa-bff/test/read_actor_presence.test.ts). The accepted T03 report/review also records a distinct defect: full Goal/Task `node.get` serialization raised `DetachedInstanceError` after authorization (the positive T03 serializer seam did not verify that full response). A bounded local follow-up now eager-loads the Goal and Task relationships traversed by the existing serializers and adds real authorized-route payload regressions for both; the response shape and T02/T03 acceptance are unchanged. Focused tests and hosted CI run 36544259203 passed on commit f91b52e, including the full Python suite. | Audit the seven-kind actor boundary and either prove the actor is always present or make absence fail closed end to end. **Completed by T03:** the inspected actorless/mismatched paths refuse before protected reads, and positive controls reach scoped authorization paths. The separate serializer follow-up restores full Goal/Task `node.get` responses without changing this actor-presence acceptance. | **Actor-presence acceptance met by T03** for all seven enumerated kinds, with behavioral refusal and authorized-path controls independently reviewed. The separate Goal/Task `node.get` follow-up now has local real-route regressions and passes focused verification; hosted CI run 36544259203 passed on commit f91b52e. | S |
| F3 | The HTTPS read path returned rows outside the actor's scope for six cycle-scoped kinds, so an in-scope request returned a wider row set over HTTPS than TCP. | **CLOSED 2026-09-21, in three rounds.** Round one closed the cycle validation (no HTTP path checked the cycle at all) and `krs.needing_checkin`'s username predicate, a leak found only because a test written for the cycle case returned 400 and the 400 was the contract. Round two closed `cycles.all`/`cycles.active`, which returned **every** cycle in the table, via `_apply_https_cycle_row_scope`. Round three closed `krs.by_cycle` and `tasks.by_cycle` through F4's `_allowed_goal_ids_for_cycle`, and the final pair here: `krs.needing_checkin`, which TCP filters by the **requested user's** goals with no admin bypass (`src/domain/analytics.py:253`) and additionally requires `KeyResult.state == ACTIVE` (`:254`) — the HTTPS path applied neither, so it returned every user's key results in the cycle regardless of state — and `experiments.for_retro_window`, which TCP authorizes per row against the experiment's key result's goal (`src/crud_experiment_helpers.py:373-384`). `scope["owner_ids"]` is exactly that rule — the goal's owner or that owner's manager (`backend_app/scope_resolution.py:55-69`) — so narrowing the cycle's goals to it reproduces the authorization. Each fix has fail-first evidence from reverting the source: 5 cases for the guard, 4 for the cycle filter, 5 for the by_cycle column, 4 for these last two. | — | A non-admin actor receives the same restricted row set on both paths for all six kinds, and reverting any single fix turns its cases red. | M |
| F4 | The HTTPS query for `krs.by_cycle` and `tasks.by_cycle` filtered on the wrong column, so it did not select the rows the TCP path selected. | **CLOSED 2026-09-21.** What had been recorded as suspicion became demonstrable while fixing it, from the schema rather than from data: `Goal.cycle_id` is `foreign_key("cycle.id")` (`src/models.py:373`) and `Objective.goal_id` is `foreign_key("goal.id")` (`:423`), so `"objective.goal_id": f"eq.{cycle_id}"` paired one table's primary key with another's. The strongest evidence was internal to the function: its own fallback branch already resolved `goal` by `cycle_id` (`src/services/supabase_api_mode_read.py:397`), so the embedded fast path contradicted its sibling, and the contradiction is what made this more than a style complaint. Both fast paths now resolve the cycle's goals once through `_allowed_goal_ids_for_cycle` and constrain on `objective.goal_id = in.(...)`, which is also where F3's ownership filter now lives. The defect had been locked in by its own tests: three assertions pinned `objective.goal_id == "eq.<cycle_id>"` and passed precisely because they asserted the wrong relation. They now pin the goal's cycle and the derived in-list, with fail-first evidence that reverting the source turns five of them red. | — | The two queries express the goal's cycle rather than comparing a goal id to a cycle id, and a test fails if either reverts. | S |

## Sequencing

The five suggestions from the repository review map onto these phases:
suggestion 1 (the defects) and suggestion 2 (document reconciliation) are Phase 1,
suggestion 3 (identity) is Phase 3, suggestion 4 (frontend plus lint) is Phase 2,
and suggestion 5 (leave provider work to operations) is Phase 4.

### Phase 1 - Integrity and truth

Items: A1, A2, A3, A5, B1, B3, B5, B6, B7, B8, C7, C9.

No external dependency. Rationale: A1 and A2 are outright defects. A3 closes the
gap between a mandatory gate and its enforcement. A5 closes an evidence-forgery
hole. B6 was a dated expiry risk for the original 2026-09-30 baseline; QG-001
and QG-002 closed before that date while the expiry checker remained active.
B3, B5, and B8 remove the
divergences that would otherwise mislead Phase 2 and Phase 3. C9 is a small
security-relevant gap that must not be tangled into the performance refactor, so
it belongs here rather than in Phase 2.

A6 was not in the original list and is recorded here because it was found while
checking A5's blast radius and fixed in this phase rather than deferred: it is the one
finding in this phase that can block a production incident response, since it made the
production rollback workflow unreachable.

Progress:

| Item | Status | What landed |
| --- | --- | --- |
| A1 | Done | Bootstrap guard restored in `scripts/deploy_saas_release.py`; `tests/test_cli_entrypoint_bootstrap.py` guards all five operator CLIs. |
| A2 | Done | `register-target` subcommand added; shared `validate_restore_target()` closes the registration-time safety gap; backup to register to restore journey covered end to end. |
| C9 | Done | Forced password change enforced at the shell boundary (`useShellAccessControl.ts`) and the bypassing redirect removed from `login/page.tsx`; helper and boundary tests added. |
| B6 | Done; hosted CI observed in run `36405502325` | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b6-2) |
| A5 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#a5-2) |
| B1 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b1-2) |
| B3 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b3-2) |
| B5 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b5-2) |
| B7 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b7-2) |
| B8 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#b8-2) |
| C7 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c7-2) |
| A3 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#a3-2) |
| A6 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#a6-2) |
| A6b | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#a6b-2) |
| A6c | Done | The manifest HMAC was redundant and has been removed, together with the secret it needed. `rollback-production.yml:69-86` already verifies every `image@digest` with Cosign keyless, pinned to the OIDC identity `^https://github.com/<repo>/.github/workflows/publish-ghcr.yml@refs/heads/(main| [Full detail](archive/engineering-plan-detail-2026-12-08.md#a6c-3) |
| A6d | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#a6d-2) |
| P0-1 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-1-2) |
| P0-2 | Done; hosted CI verified | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-2-2) |
| P0-3 | Done; hosted repository evidence | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-3-2) |
| P0-4 | In-repository controls and local Nginx overwrite verified; deployed path not verified | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-4-2) |
| P0-5 | Done (bounded callerless-control disposition) | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-5-2) |
| P0-6 | Done | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-6-2) |
| P0-7 | Done at 528c525 | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-7-2) |
| P0-8 | Done; hosted repository topology evidence | [Full detail](archive/engineering-plan-detail-2026-12-08.md#p0-8-2) |

### Phase 2 - Frontend performance corridor

Items, in order: C1 and C4, then C2, C3, and C8, then C5 (complete locally) and C6.

C1 and C4 land first because they are cheap and de-risk the larger refactor. The
C4 linter should exist before C2 and C8 rewrite large files. C8 (one mounted
shell) and C1 (cached bootstrap) address the same defect from two directions, so
they must land as separate commits: C1 removes the duplicate fetch, C8 removes
the remount that repeats it. Land C1 first, because C8 without C1 still refetches
on every navigation.

Implementation notes for this phase:

- Recommended cache TTLs are 30 seconds for the session and 60 seconds for cycles
  and admin resources, with namespace invalidation (`session`, `cycles:<user>`,
  `admin:<user>`). The session TTL must stay below the 45-second snapshot poll.
  **Superseded in part, see the progress table below:** the session is not cached
  at all, and invalidation is coarse rather than per-namespace. Targeted mutations
  read with `bypassCache: true` and write the fresh result back, which re-seeds the
  entry instead of only emptying it, and the only whole-cache callers are sign-out
  and a database restore. The 60-second TTL for cycles and admin resources was
  adopted as recommended.
- Prefer a hand-rolled cache module over React Query or SWR. There are only three
  resources, each already has an explicit refresh path, and a new runtime
  dependency must clear `scripts/check_dependency_manifest.py` and the
  dependency-scan and licence gates.
- For C3, the PR-gating check should be a deterministic request-waterfall test
  (assert parallelism, de-duplication, and zero refetch on a warm cache) rather
  than a wall-clock assertion, which flakes in CI. The live `Server-Timing`
  budget probe belongs to release evidence. `spa-bff/src/server.ts:38-53` already
  emits the header, `spa-web/src/lib/bff-proxy.ts:8-18` already forwards it, and
  `scripts/slo_probe.py:36-50` already parses it, so the plumbing exists.
- Stage C4: land the config with the noisy rules at `warn`, fix the one known
  dead import, then ratchet. Error-level `exhaustive-deps` and
  `no-floating-promises` on the first run will fail CI on pre-existing debt.
  **Superseded in part by measurement; see the C4 lint rows below.**
  `exhaustive-deps` (18 findings) did need `warn`, but `no-floating-promises`
  had a single instance and `no-explicit-any` had none at all, so both those
  rules landed as `error` once their one-off sites were fixed.

Progress:

| Item | Status | What landed |
| --- | --- | --- |
| C1 | Implemented (cycles and admin); session deliberately excluded | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c1-2) |
| C1 restore fix | Fixed | A whole-database restore replaced the database but reloaded through the cache, so the admin panel showed pre-restore data for a full TTL. `handleAdminBackupRestore` now clears the whole cache before reloading, and refreshes the top-bar cycle list, which is a separate owner of cycle state and was not covered by the admin reload. A test asserts the clear happens *before* the reload. |
| C1 note | Session not cached, by decision | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c1-note-2) |
| C8 | Implemented; warmed-stack drill open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c8-2) |
| C4 typecheck half | Landed | `spa-bff` now has a `typecheck` script (`tsc --noEmit -p tsconfig.json`), root `typecheck` calls it instead of the emitting `build`, and a `SPA BFF typecheck` step in `spa-quality` exercises the script so it cannot rot. `just typecheck` therefore covers both JS packages, which is half of this item's acceptance criterion. |
| C4 lint half | Landed; final whole-package ESLint is clean | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c4-lint-half-2) |
| C4 dependency realignment | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c4-dependency-realignment-2) |
| C4 build emit correctness | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c4-build-emit-correctness-2) |
| C4 runtime declaration | Hosted CI verified; independent review PASS | Successful CI [run #777, SPA quality Setup Node step](https://github.com/FaraatarTID/okr/actions/runs/35876744839/job/107234568220) resolved `/opt/hostedtoolcache/node/22.23.2/x64`, matching the digest-pinned BFF image Node `22.23.2`. Locked Vitest 5.0.1 supports `^22.12.0 || ^24.0.0 || [Full detail](archive/engineering-plan-detail-2026-12-08.md#c4-runtime-declaration-6) |
| F1 - Retry timeout option did nothing | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f1-retry-timeout-option-did-nothing-2) |
| F2 - BFF proxy discarded its error | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f2-bff-proxy-discarded-its-error-2) |
| F3 - Triage of the lint warnings | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f3-triage-of-the-lint-warnings-2) |
| F4 - Dependency vulnerability scan silently never ran on Windows | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f4-dependency-vulnerability-scan-silently-never-ran-on-windo) |
| F5 - fastify has two moderate advisories | Done; hosted dependency scan and SPA BFF tests passed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f5-fastify-has-two-moderate-advisories-2) |
| F6 - SaaS Phase 1 evidence gate fails closed | Open, needs a product decision | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f6-saas-phase-1-evidence-gate-fails-closed-2) |
| F7 - spa-web local typecheck reported stale-artifact errors | Landed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f7-spa-web-local-typecheck-reported-stale-artifact-errors-2) |
| F8 - Script enforcement inventory and disposition | Done; hosted repository checks verified | [Full detail](archive/engineering-plan-detail-2026-12-08.md#f8-script-enforcement-inventory-and-disposition-2) |
| C4 lint evidence | Landed, gate green | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c4-lint-evidence-2) |
| C2 | Done; hosted browser acceptance passed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c2-2) |
| C3 | Implemented locally; release acceptance open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c3-2) |
| C6 | Done; hosted acceptance passed | T15’s direct-route role matrix, member `/admin` denial destination, admin backup export and audit refresh actions, and per-role seeded check-in submission pass locally. Hosted CI [run 36438399345](https://github.com/FaraatarTID/okr/actions/runs/36438399345) on `c4e3710` passed all 10 jobs; `spa-e2e` ran all 16 tests with 0 skipped. |
| C5 | Done locally; independent review PASS; hosted browser CI passed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c5-2) |
| C5 CI follow-up | Done; hosted CI green | [Full detail](archive/engineering-plan-detail-2026-12-08.md#c5-ci-follow-up-2) |

### Phase 3 - Enterprise identity

Items, in order: D1, D3, D4, D6, D8, and D9 (the verification and decision steps),
then D2, then D5 and D7.

D1 is a hard gate: exposing any real OIDC login before the T18 verifier is
integrated into the callback would be worse than having no login. D4 must ship
**with** D2 rather than after it, because the new unauthenticated OIDC routes bypass both the allowlist
and the backend's service-token rate limiter. D6, D8, and D9 must be resolved
before D2 is written, since they determine the session authority, the user
resolution path, and whether an unverified address may be trusted at all.

Progress:

| Item | State | Note |
| --- | --- | --- |
| D1 | T18 isolated verifier implemented, independently reviewed, and hosted-CI verified; T24 integration open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d1-2) |
| D6 | T17 verified locally; D6-4 remains open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d6-2) |
| D8 | **Implemented** 2026-12-02 as the column path; provider verification still owed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d8-2) |
| D9 | T20 verifier contract implemented and independently reviewed; D9 remains open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d9-2) |
| D3a | Committed and CI-verified at adcea217; deployment not verified | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d3a-2) |
| D10 | Password change/reset now bumps `token_version`; an explicit operator-triggered revocation action remains open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d10-2) |
| D4 | Core implemented and verified locally 2026-09-29 for the routes that exist: body limits, origin guard, in-process rate limiter. OIDC routes (D2) not covered because they do not exist yet; not committed | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d4-2) |
| D3b | BFF dead code and a dropped field removed 2026-09-29; identity-wide revocation and any use of `external_subject` remain open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d3b-2) |
| D2, D5 | Not started | Phase 3 remainder. T24 owns coupled D2+D4 route integration and must invoke the D1 verifier before any OIDC login is exposed. D7 next-request enforcement is locally implemented under T21; the password change/reset path now supplies the account-version bump trigger, closing the earlier D10 gap for that flow. |
| D3 | T22 decision/spec approved; T23 Tasks 1–4 locally implemented and independently reviewed; integrated acceptance open | [Full detail](archive/engineering-plan-detail-2026-12-08.md#d3-2) |

Implementation notes for this phase:

- The BFF session contract that D2 must reuse is not a JWT.
  `issueSessionToken` (`spa-bff/src/session.ts:48`) produces
  `<base64url(payload)>.<hex-hmac-sha256>` and `verifySessionToken:184-207` splits
  on the **first** dot and requires the signature to match `/^[a-f0-9]{64}$/`.
  The payload is `{ v, iat, exp, sid, user }` (`:22-28`) with `v === "v1"`.
  Adding a JWT library for ID-token verification therefore cannot collide with
  this format, but do not "unify" the two.
- Cookie attributes. Both cookies use `Path=/` with no `Domain`; they diverge only
  on `HttpOnly` and `SameSite`. The session cookie is `HttpOnly` + `SameSite=Lax`
  (`:285-301`); the CSRF cookie is deliberately not `HttpOnly` and is
  `SameSite=Strict` (`:324-340`) because double-submit requires JavaScript to read
  it. **An earlier draft of this plan claimed a path or domain divergence between
  them; that was wrong.** The real trap is that the OIDC callback is a cross-site
  top-level GET from the IdP, so a `SameSite=Strict` transaction cookie would be
  withheld and every login would fail with `OIDC_STATE_MISSING`. The transaction
  cookie must be `SameSite=Lax` and `HttpOnly`.
- Cookie paths are matched against the **public** path on the spa-web origin, not
  the BFF's internal path, because cookies are stored on the spa-web origin. A
  transaction cookie scoped to `/session/oidc` would never be sent; use `Path=/`
  with a short TTL, or scope it to the public `/api/session/oidc`.
- D1 library choice. `spa-bff` declares only `fastify`, and `jose`,
  `jsonwebtoken`, `openid-client`, and `jwt-decode` are absent from both
  `spa-bff/package.json` and the root `package-lock.json`. The BFF image runs
  `npm ci` from the root lockfile, so adding one requires committing **both**
  files. `jose` passes `scripts/check_spa_bff_boundaries.py`, which forbids only
  database/ORM clients and cross-package imports. As a zero-dependency fallback,
  `node:crypto` can import a JWK via `createPublicKey({ key, format: "jwk" })` and
  verify RS256 with `crypto.verify("RSA-SHA256", ...)` and ES256 with
  `dsaEncoding: "ieee-p1363"`; prefer the audited library and treat hand-rolled
  verification as a fallback only.
- D3 durability is constrained by a CI gate, not just by preference.
  `scripts/check_spa_bff_boundaries.py:24-45` fails the build on `redis`, `pg`,
  `postgres`, `ioredis`, and `@supabase/supabase-js`, so a durable revocation
  store cannot be a direct database or cache client. It must be an HTTP adapter
  over the signed service hop to a new backend endpoint. A simpler alternative
  worth considering first: drop the BFF revocation list and rely on the backend
  `token_version` check that already works (`spa-bff/src/server.ts:587-590`,
  tested in `spa-bff/test/token_version.test.ts`), accepting the D7 bound.
- **Superseded 2026-09-29.** This note assumed `revokeSessionsForIdentity` would
  be made async. The function was deleted instead (D3b): it had no production
  caller, and the approved D3 design (T22/T23) is a per-session registry behind
  the signed backend hop rather than an in-process identity map, so there is no
  synchronous caller left to convert. `spa-bff/test/session_user_normalization.test.ts`
  (formerly `identity_session_revocation.test.ts`) now tests `normalizeSessionUser` and the login-to-cookie round trip. Identity-wide
  revocation is specified as the T19-gated admin deprovision route, which the T23
  spec says resolves the target to its stable backend user ID and revokes that
  user's registered sessions; it is not specified in terms of `external_subject`.
  That work should be designed there, not by reviving this helper.
  The original concern is kept for the record: `readSessionUserFromRequest`
  (`server.ts:182-190`) would still become async if any revocation lookup were
  added to it, which affects its two call sites at `server.ts:436` and `:527`;
  those line numbers predate later edits to `server.ts` and were not re-checked.
- Authentication in the BFF is inlined per route, not a hook or decorator. There
  are exactly three sites: `/session/me` (`server.ts:436`), the proxied
  `/api/backend/*` path (`:527`), and `/session/logout` (`:492`, which performs no
  authentication at all). A new auth decorator would be a structural improvement
  but is not required by any item here.
- D2 scope spans both packages. It includes new Next passthrough route handlers
  under `spa-web/src/app/api/session/oidc/`, mirroring the existing three.
- D4 must ship with D2, not after it, because the new unauthenticated OIDC routes
  bypass both the allowlist and the backend service-token rate limiter
  (`backend_app/security.py:205-217`), leaving JWKS fetches and token exchanges
  unbounded. The rate limiter should be an `onRequest` hook placed after the
  existing request-id hook (`spa-bff/src/server.ts:256-263`), with a general
  bucket and a tighter auth bucket. Key this throughput limiter on the private
  `X-OKR-Client-IP` value established by `docs/client-ip-trust-adr.md`; when it
  is absent, fall back to the raw immediate socket peer as an aggregate limit.
  Do not use proxy-derived `request.ip`, `X-Forwarded-For`, or `X-Real-IP` as an
  alternate client identity: `trustProxy: true` trusts every hop, and those
  forwarding headers can be caller-controlled. The login lockout has a
  different absent-header rule and must remain IP-unkeyed in that case. The
  limiter is per-replica: with more than one BFF replica the effective limit
  multiplies, and this must be documented rather than implied.
- Allowlist mechanics are narrower than they first appear.
  `spa-bff/src/allowlist.ts` is generated from the hand-maintained
  `spa-bff/src/route-policy.json`, which the generator validates against the
  committed OpenAPI artifact and never rewrites, so its `pathPattern` fields are
  stale metadata. BFF-native `/session/*` routes need no allowlist change at all;
  only proxied `/api/backend/*` routes do. Adding a backend route requires the
  full sequence: `uv run python scripts/export_openapi.py`, `npm --prefix spa-web
  run gen:api`, `npm --prefix spa-bff run gen:api`, hand-edit `route-policy.json`,
  `uv run python scripts/generate_bff_allowlist.py`, then the `--check` drift gate.
  A new backend **mutation** route must also be added to
  `tests/test_backend_mutation_auth_matrix.py`'s route set or that test fails.
- Logging. `scripts/verify_logging_contract.py` inspects only
  `spa-bff/src/server.ts`, so a new `spa-bff/src/oidc.ts` is not covered by the
  gate. Never log `code`, `id_token`, `access_token`, `code_verifier`, `state`,
  `nonce`, or `client_secret`; enforce that in review.
- Open questions to resolve before implementation, none answerable from the repo:
  whether the IdP is a confidential client, whether `email` and `email_verified`
  are always present, and whether internal usernames equal email addresses.
  There is no OIDC configuration artifact and no `BFF_OIDC_*` or `OKR_IDENTITY_*`
  entry in any `.env.example`. **Status 2026-09-20:** the username-equals-email
  question is answered — no, refuted by read-only counts (see D8) — and is no
  longer open. The client-type and `email_verified` questions remain open and now
  bind D2 and D9 respectively.

### Phase 4 - Provider and external

Items: A4, E1, E2, E3, each only on its trigger. E4 opportunistically. E5 and E6
remain outside engineering scope.

Start the A4 design decision early even though its implementation lands in
Phase 4, because it needs a decision before it needs code.

### Backend structure follow-ups (2026-09-29)

- **P4.1, done.** `require_service_access` is now `verify_service_credentials`, `apply_rate_limit`,
  `resolve_actor_scope` and `verify_session` behind the same dependency and public signature.
  `tests/test_service_access_composition.py` pins the steps and their order.
- **P4.2, done.** `apply_preauth_rate_limit` runs first, keyed on the socket peer, before the token
  comparison and the HMAC. Behind the BFF the peer is the BFF, so it is one shared flood guard for
  all users (`OKR_BACKEND_PREAUTH_RATE_LIMIT_MAX_REQUESTS`, default 60000 per window, chosen and not
  measured). It protects the backend from a caller that reaches it directly; it cannot tell one
  attacker behind the BFF from another, and the BFF's own limiter does that. A valid token from a spent
  peer is refused too, and a test states that. Pinned by `tests/test_preauth_rate_limit.py`.
- **P4.3, measured, no cache added, and the proposed design is rejected.** Measured on the real
  dependency (SQLite, in-memory security state): a `cycles.all` read costs **5 statements and about
  5 ms** per request, with the actor scope resolved once per request already (P0-1). Two reasons the
  short-TTL cache keyed by `(actor, token_version)` should not be built:
  1. *The key does not protect the bump case.* `token_version` in the key is the version the **caller**
     supplies from its session cookie. After an account bump the old session still presents the old
     version, so it hits its own cached entry and is accepted until the TTL expires. That is a regression
     against D7's "rejected on the next request".
  2. *A bump is not the only account change.* Deactivation, demotion and manager changes
     (`update_user_from_crud`) do not touch `token_version`, so a version-keyed entry would keep serving
     the old scope after all of them.

  `tests/test_scope_freshness.py` drives the real dependency through HTTP and fails (3 of 4) if a
  process-level TTL scope cache is added. **Not measured:** the PostgreSQL cost, where connection setup
  dominates (P0-1 note above). Revisit only with a PostgreSQL measurement showing the scope round-trips
  matter, and with invalidation on every account mutation, not on the version alone.
- **P4.4, done, then superseded (2026-09-30).** The `supabase_api` mode was frozen (`supabase-api-freeze.md` and `tests/test_supabase_api_freeze.py`, both now deleted) and then removed entirely the same day with owner approval, because no environment used it. Only `OKR_DATA_ACCESS_MODE=database` exists.
- **P4.5, partly done (2 of 5 modules); the remainder is deliberately not started (decided 2026-09-30).** `security.py` and `authentication.py` no longer reach `backend_app.main`
  (#198). Still reaching it: `main_runtime_helpers.py`, `main_workflow_handlers.py`, `main_mutation_handlers.py`, and
  every router through `main.<name>`. The facade cannot go while tests patch it: 175 `setattr(backend_main, "<name>", ...)`
  sites on 58 distinct names in 18 test files, re-measured on 2026-11-18 by an AST scan over `tests/` that resolves the
  `backend_main`/`main` import aliases and counts multi-line calls — 83 of the 175 are multi-line, which is exactly why a
  line-based search undercounts. A module move needs its patch sites moved with it.
  **Correction (2026-11-18):** this read *201 sites on 63 names in 19 test files*, which was the 2026-09-30 measurement
  and was still being quoted as current after ten commits had touched `tests/`, several of which deleted patch sites
  along with the retired Redis security-state backend, the `supabase_api` data-access mode and the in-process backend
  proxy. The earlier "about 20 tests" undercounted, and so did the first recount, a line-based search that missed
  multi-line calls; the figure has now been re-derived with the AST method rather than re-quoted.
  The next move is not one small PR: see the measured cost table in [compatibility-callers.md](compatibility-callers.md). Per-module status: [compatibility-callers.md](compatibility-callers.md).

### Dependencies and lint follow-ups (2026-09-29)

- **P5.1, baseline in place, findings not cleared.** `BLE` and `S` are enabled with a shrink-only per-file baseline
  ([ruff-baseline.md](ruff-baseline.md)). 74 blind excepts and 66 bandit findings remain listed, not reviewed — recomputed
  2026-11-18 from `tests/ruff_baseline.json`; this read *101 and 69* until the page's headline was corrected to match the
  file. 30 findings in `worker.py`, `security_state.py`, `src/database.py`, `audit.py`, `ai_provider.py` and `supabase_api_mode_transport.py` were reviewed on 2026-09-30 (see the page).
- **P5.2a, done.** `playwright` moved from runtime dependencies to a `browser` dependency group that `dev` includes.
  The backend image installs `--no-dev`, so it drops from 217.8 MB to 120.2 MB (measured, `docker image inspect`).
  It never had a Chromium binary, so `PDF_METHOD=chromium` could not render from it before or after; startup preflight
  used to pass `has_chromium_runtime=True` unconditionally and notice nothing; it now reads the real PDF
  configuration and logs a warning (advisory, not fatal). It still checks the Playwright package only, not that a
  browser binary launches.
- **P5.2b, done.** `psycopg2-binary` replaced by `psycopg` + `psycopg-binary` 3.3.6 (pinned as two plain pins
  because the manifest tooling reads only `name==version`; they must move together). The scheme is now
  `postgresql+psycopg://`. `src/db_url.py` is the single place that owns the scheme, the legacy rewrite and the
  driver options; deployed `.env` files that still say `postgresql+psycopg2://`, `postgresql://` or `postgres://`
  keep working because every engine (application, security state, fleet control plane, Alembic, the scripts) now
  goes through `normalize_database_url`. Production validation accepts either explicit scheme; a bare
  `postgresql://` is normalised for engines but is not an accepted production setting, as before.
  - **The one real behavioural risk was prepared statements.** psycopg 3 prepares a statement after five
    executions; behind a transaction-mode pooler without support that fails. Measured against PgBouncer 1.25.2
    with `max_prepared_statements=0`: 12 of 12 concurrent workers failed with the driver default
    (`DuplicatePreparedStatement`, `InvalidSqlStatementName`) and 0 of 12 with `prepare_threshold=None`, which
    every PostgreSQL engine now sets. PgBouncer 1.25.2 with its default (200) passes either way, so the test
    pooler config now sets `max_prepared_statements = 0` and `tests/test_postgres_pooler_prepared_statements.py`
    asserts that setting is in effect before it asserts anything else. Removing the option from any of the three
    engine builders fails those tests (checked by mutation).
  - **Not verified, and decided not to chase (2026-09-30):** the production pooler. Supabase or Darkube PgBouncer version and its
    `max_prepared_statements` are unknown to this repository. `prepare_threshold=None` is on every engine (application, security
    state, fleet control plane, Alembic, the scripts) and is safe on any pooler setting, so knowing the value would not change a
    line of code. The check would only matter if someone removed that option; the tests fail if they do. If you want the value
    anyway: on PgBouncer, connect to the `pgbouncer` admin database and run `SHOW VERSION;` and `SHOW CONFIG;` (look at
    `max_prepared_statements`); on Supavisor or another pooler the setting has a different name.
    Behaviour under a real production workload, and any psycopg 3 type-adaptation difference in code paths
    without a PostgreSQL test (for example JSON columns, `text[]`), were not exercised beyond the existing
    PostgreSQL suites.

### Release signature verification record (2026-09-30)

Ten builds published after `ef18d7f` had no signature check on record, because the Sigstore TUF mirror returns 403
from the maintainer workstation. **Verify GHCR release signatures** (`verify-ghcr-signatures.yml`, already in the
repository and run from GitHub, where the mirror is reachable) was dispatched for each, and every run succeeded.
For each run the log shows `cosign verify` output for all three images (`web`, `bff`, `backend`), with the claims,
transparency-log and certificate-chain checks reported, and no error lines.

| Build | Verify run |
|---|---|
| `7bc79a4` | 36676819337 |
| `24b7f8a` | 36676825930 |
| `67fe6be` | 36676832387 |
| `767713e` | 36676838877 |
| `f463493` | 36676846502 |
| `1d42188` | 36676852797 |
| `bf8e2e7` | 36676859967 |
| `ae86ed3` | 36676866965 |
| `791504578937` (#205) | 36676874213 |
| `bb622d4` (#206) | 36676881332 |

What this shows: the digests recorded in each build's release manifest carry a signature from `publish-ghcr.yml` on
`main`, issued by the GitHub Actions OIDC issuer. The workflow's digest guard also checks that each manifest image
reference ends in the release SHA.

What it does not show:

- It verifies the digest in the manifest artifact, not that a running deployment uses that digest.
- Builds before `ef18d7f` (`6150b4a`, `afd4837`, `5962df0`) were not re-run here.
- The identity regexp accepts `main` or `master` on this repository; it does not pin a commit.
- `ae86ed3` needed a rerun of the `web` job (a transient OIDC failure, see the retry in #206); its manifest was
  assembled after the rerun and verifies.
- The retry added in #206 has run only on the passing path so far. It has not met a real OIDC failure.

To repeat it for a build: `gh workflow run verify-ghcr-signatures.yml -f release_sha=<full sha> -f manifest_run_id=<publish run id>`.

### Credentials in stored job errors (2026-09-30)

Question left open earlier: can the error text stored on a failed job (`AsyncJob.error_text`, returned by
`GET /v1/jobs/{id}` to the job's actor) carry sensitive data?

**Yes, it could.** Running a real failing call with a key in the provider URL's query string
(`AI_BASE_URL=...?api_key=...`) produced `AI provider request failed: ... Max retries exceeded with url:
/v1?api_key=<value>...`: the `requests` exception echoes the URL, and the text was stored and served. The
configured `Authorization` header key and URL user info did not appear in that run; the query-string key did.

Fixed in the same change:

- `src/observability_redaction.py` gains `redact_error_text`, for free text: exact known secrets, URL user info,
  credential-named query parameters, `Bearer`/`Basic` tokens.
- `backend_app/jobs.py` redacts before truncating, on every path that writes `error_text` (retry, terminal, cancel).
  Redacting first matters: cutting first would leave a readable prefix of a secret that straddles the limit.
- `src/services/ai_provider.py` redacts the four provider error strings, passing the configured key and base URL as
  known secrets.
- `tests/test_error_text_redaction.py`: 25 tests; 13 of 13 mutations killed.

Limits: it is pattern-based, so a credential with an unusual name in an unusual place passes; the pattern list is a
judgement, not a proof. The PDF job's error is a fixed string. Existing rows already stored are not rewritten.

**`ai_service.py` audit (follow-up).** It has 14 `except Exception` handlers. Thirteen log at `debug`/`warning`/
`error` or return fixed text; the one that returns exception text is the REST fallback in `_fetch_node_for_analysis`
(`"Node fetch failed (direct + REST): {rest_err}"`), and that text comes from `SupabaseTransportError`. I ran it
against an unreachable Supabase URL that carried user info, a query-string token and a service key: none appeared,
because `supabase_api_mode_transport.py` rewraps httpx errors as fixed text (`<Kind> ... : METHOD /path`). That is a
property of the transport, not of `ai_service.py`, so `tests/test_supabase_transport_error_text.py` pins it (5 tests;
3 of 3 mutations killed) and fails if a change passes the library message or the URL through.

The 27 `HTTPException(detail=str(exc))` sites in `main_mutation_handlers.py` and `main_workflow_handlers.py` return the
text of `PermissionError` and `ValueError` (follow-up below).

### Upstream error text in `ValueError` messages (2026-09-30)

I read what the 27 try blocks call (about 45 functions in `src/crud*.py` and `src/services/supabase_api_mode*.py`) and
searched those layers for `raise ValueError` / `PermissionError` that fold in text from another system. Most interpolate
only the application's own values (`Goal {id} not found`). Five folded in the text of a PostgREST error body, which is
Postgres text (constraint, table, column and key names):

| Site | Where it surfaced |
|---|---|
| `create_task_via_supabase_api` (`error_detail`) | HTTP detail of the create-task route (via `str(exc)`) |
| `update_cycle_via_supabase_api`, `cycle/activate_rpc` | HTTP detail of the update-cycle route |
| `read_query_via_supabase_api`, `ritual.snapshot` HTTP error | HTTP 400 detail (`read_query_helpers`: `HTTPException(400, detail=str(exc))`) |
| `create_weekly_plan_via_supabase_api` (`weekly_plan/upsert`) | HTTP detail of the weekly-plan route |
| `create_cycle_via_supabase_api` (`cycle/create`, appended the whole response as `details=`) | HTTP detail of the create-cycle route |

I reproduced the last one: a PostgREST 400 with `relation "internal_ritual_cache" does not exist in schema "private"`
came back verbatim in the `ValueError`. The five now log the upstream text (`warning`/`error`, with status and code) and raise
a fixed message with the status only. Operators still see the cause in the log; the client does not.

**A bug found while doing this.** `read_query_helpers` chooses the fan-out fallback by looking for `42883` or
`fn_ritual_snapshot` in the message. The old message appended the upstream text, so
`permission denied for function fn_ritual_snapshot` (an authorization failure) contained that name and engaged the fallback,
which `tests/test_ritual_snapshot_rpc.py` says must never happen for non-42883 errors. That test mocks the exception, so it did not
exercise the real message builder. Only the missing-function message now contains `42883`. The fallback runs the sub-queries
through the scope guard, so this was a wrong-path bug and not a data exposure.

`tests/test_supabase_upstream_error_text.py`: 8 tests; each source file reverted to `origin/main` fails them, and 3 of 3 further
mutations of the weekly-plan and cycle-create sites are killed. The five were found in this order: I read the first three, then
ran an AST scan over all 129 `raise ValueError/PermissionError` in `supabase_api_mode*.py`, which listed the last two plus two
that only interpolate a status or a table name (`node.get/{requested_table}` and `krs.needing_checkin/check_in`), left as they are.
Not done: the AST scan looks at names inside the raise, so text folded in through a helper call would not show;
the other layers (`src/crud*.py`) were read by grep, not each function; `crud_core_helpers.raise_backend_mutation_error_from_crud`
still returns `payload["error"]` from a backend mutation response as the message, which is the application's own
backend and was left as is.

## Verification drills

`docs/ARCHITECTURE_DELIVERY_SYSTEM.md` requires an item's purpose to be confirmed
against the running system before it can reach CLOSED. Green tests are not
sufficient. These are the drills for this plan.

| Workstream | Drill | Passes when |
| --- | --- | --- |
| A, release and recovery | On a scratch state file, run provision, then backup with `--test-only`, then register an isolated target, then restore, and confirm the checksums match. Then attempt a restore into an unregistered target and into a `live` target. | Both invalid restores fail closed, and the valid round trip succeeds end to end. |
| A5, attestation | Build an evidence file with a correct self-digest and a fabricated signature string. | The verifiers that check attestations reject it (`verify_recovery_evidence.py` and `check_saas_phase1_evidence.py`; `verify_rollback_evidence.py` stopped checking attestations under A6c and relies on Cosign). A correctly signed fixture passes. |
| B, document truth | Run `python scripts/check_docs_hq_links.py`, `python scripts/check_quality_gate_baseline.py`, and the new doc-schema conformance test. | All pass, and every claim corrected under B3 matches observed behaviour. |
| C, frontend | Measure the authenticated page on a warmed stack and confirm the shell data budget. Navigate between modes and count session, cycle, and team fetches. | The shell budget is met and no duplicate fetch occurs within the TTL. |
| D, identity | Drive a full login against a mock IdP, then attempt a replayed `state`, a mismatched `nonce`, a tampered token, and an unsigned token. Then revoke on one instance and check the second. | Every attack fails closed, and revocation propagates across instances. |

## Production-proximity triggers

Owed verification is a trigger, not a footnote. Each item below is scheduled
against the event that makes it runnable, and the D8/D9 rows stay open until it
passes.

| Item | Trigger | Owner | Evidence when fired | Status |
| --- | --- | --- | --- | --- |
| Re-run the read-only provisioning counts against production | before the first production migration | `@FaraatarTID` (deployment) | the counts table in [External Identity Binding](identity-binding.md#provisioning-gate) re-measured against production and recorded in the D8 row | OWED; the alpha counts passed 2026-12-02 |
| Bind a real subject and confirm the customer IdP asserts `email_verified` | before an OIDC login flow is enabled | `@FaraatarTID` (identity) | a bound subject in the target database, plus the IdP's documented claim guarantee, recorded in the D9 row | OWED |
| Disable auto-pause on the identity database project | before the first production deployment | `@FaraatarTID` (deployment) | the project's pause setting captured before the deployment | OWED; the alpha project auto-paused, which blocked the counts |

Owners are named so the register survives any one person being unavailable, and
each row names the evidence that proves the trigger actually fired.

## Status tracking

Track current A–F and P0-1…P0-8 status in this register. The lifecycle distinction
still applies: `IMPLEMENTED` means merged with CI green, and `VERIFIED` requires
the matching drill above. `docs/architecture-status.md` remains a historical
record of the separate pre-SaaS P0-00…P0-06 namespace; preserve its rows and do
not add current items there or treat it as a second active ledger.

Append one entry per working session to `docs/WORKLOG.md`, always with a `Next:`
line and an explicit `Blockers:` line, per
`docs/ARCHITECTURE_DELIVERY_SYSTEM.md`.

## Edge cases and failure modes

- A2: registration must not weaken `UnsafeRestoreTarget`, and a live target must remain impossible to restore into.
- A5: cover forged attestation, algorithm confusion, an unconfigured or missing secret, and a future-dated `issued_at`.
- A4: whichever model is chosen, no route may expose an environment the operator never recorded.
- B5: rename the CI job without dropping the required-check wiring in `ci-result` (`.github/workflows/ci.yml:468-492`), or CI will silently stop enforcing it.
- C1: the cache must not serve a stale role after a role change or a token-version bump, and forced password change must still redirect. This is the highest-blast-radius risk in the plan: the role gate at `useShellAccessControl.ts:69-75` runs in an effect, after paint, so today a server-side demotion is corrected within one round trip. Prefilling the user from cache widens that window to the whole cache TTL, during which the demoted user still sees the admin sidebar entry and admin-only controls. Choose an explicit policy (render provisional-role chrome conservatively until the first fresh read resolves, or exclude the role from the cached object) and encode it in the cache test. Sign-out must clear the entire cache so one user's cycles and teams cannot leak to the next on a shared browser.
- C1: `sessionCycles` and `adminTeams` are React state, not just cache entries. Invalidation that touches only the cache leaves those states serving pre-mutation values, so the cache needs a subscription channel or the hooks need to read through it.
- C8: changing how often the shell mounts changes the lifetime of the 45-second and 600-second snapshot polls (`useSnapshotLifecycle.ts:16-22`) and the 30-second dashboard poll (`useAtlasModeData.ts:58,333`). Any change that makes the bootstrap effect's dependencies unstable restarts those intervals and can defeat the existing stale-request guard.
- C2: the login redirect, the admin gate, and deep-link bootstrap must survive the split, and a Suspense fallback must not flash authenticated chrome to an unauthenticated user.
- C3: a budget probe that is flaky or environment-dependent is worse than none; pin the measurement conditions and record them.
- D1: reject `alg: none`, pin the allowed algorithms, and never trust a client-supplied `signature_valid`.
- D2: `state` must be single-use and bound to the initiating browser. The PKCE verifier must not be recoverable from a stolen cookie alone. The callback must not be usable as an open redirect.
- D3: failing closed on an unknown session id must not lock out existing sessions at deploy time. Provide a documented migration or compatibility window.
- Documents: every new Markdown file needs the `Documentation HQ` backlink, LF line endings, no trailing whitespace, and a final newline, or the pre-commit hooks and `check_docs_hq_links.py` fail.
- B6: QG-001 was closed 2026-09-20 and QG-002 was closed locally 2026-09-28 by enabling the exact repo-wide mypy command in CI. The baseline checker remains ready to enforce future temporary exceptions. Hosted CI run `36405502325` on `61886e0` was observed passing; its retained JUnit artifact records 1,517 cases, zero failures/errors, and 16 skips overall. This CI result does not establish deployment verification.

## Acceptance criteria

1. `python scripts/check_docs_hq_links.py` passes, including the new README Documentation HQ links.
2. `python scripts/check_quality_gate_baseline.py` passes with dates that are not already expired.
3. Every Phase 1 item has a merged change and a status-ledger row.
4. No document claims a control, gate, or probe that does not exist.
5. `just lint`, `just typecheck`, `just test`, and `just contracts` cover both JS packages, and the corrected CI evidence jobs run.
6. Workstream E items are recorded as blocked with named trigger conditions.

## Assumptions

- The current checkout has no BFF OIDC authorize/callback routes or matching SPA
  passthroughs; T18's D1 verifier is isolated, and D2 and D5 remain not started.
  T24 must integrate the verifier and D4 before exposing OIDC login. D3a
  addresses only same-process logout replay; restart, cross-instance, and unknown-session
  revocation remain open. B7 records the historical working-tree and worklog
  disposition. Current uncommitted work is in progress to be committed or
  explicitly parked, not evidence that the OIDC flow has shipped.
- T18 added a vetted JWT library to `spa-bff` with lockfile updates. Hand-rolled RSA verification is not acceptable.
- The single-tenant isolation decision in ADR-001 stands. No item reintroduces tenant identifiers or shared-database RLS.
- Provider selection, the operations-owner appointment, and real-data approval remain outside engineering control and are not scheduled here.
- Pilot validation gates resumption of non-critical engineering per ADR-002; the internal items in this plan are not authorized work while no completed pilot evidence record exists.
- `docs/WORKLOG.md` stays gitignored and local, per `.gitignore:86` and the lifetime table in `docs/ARCHITECTURE_DELIVERY_SYSTEM.md`.

## Out of scope

Shared-database multi-tenancy and RLS-based tenancy, per ADR-001. Restarting
`docs/architecture/PRE_SAAS_ARCHITECTURE_BACKLOG.md`. Microservice extraction.
Turborepo or Nx adoption. Data residency and regional deployment. Billing and
self-service provisioning. Removing the BFF without a new ADR and security-parity
evidence. Broad rewrites of `src/` or `backend_app/` for naming consistency.
Kubernetes work beyond E4.
