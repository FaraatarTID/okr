# System Administrator Guide

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Product Operations | Last reviewed: 2026-12-26

This guide describes current administrator behavior in `spa-web/`, `spa-bff/`,
`backend_app/`, and `src/`. It deliberately separates what the current SPA
exposes from domain/API rules that the UI does not yet expose.

## Purpose and vocabulary

The application runs two lanes that must not be mixed:

- **Business as usual (BAU)**: recurring operational work and commitments that
  would happen without the OKR cycle. BAU may have deadlines and owners, but it
  is not OKR outcome evidence.
- **Strategic change (OKRs)**: deliberate work checked against measured movement
  of a Key Result from a baseline toward a target.

The administrator's job is to protect both lanes: keep access and cycle
configuration correct, reject activity-only evidence presented as strategy, and
keep BAU governance in the operational systems where it belongs. The detailed
policy is in [OKR_BAU_BOUNDARY_GUIDE.md](OKR_BAU_BOUNDARY_GUIDE.md). BAU data
entry is not required in KR check-in fields.

## 1. Roles and data boundaries

| Role | Read scope | Write/delete scope |
|---|---|---|
| `admin` | Full organization | Organization administration and all nodes |
| `manager` | Own nodes, direct-report nodes, and same-team nodes | Own nodes and direct-report nodes (manager-of-owner) |
| `member` | Own nodes | Own nodes |

- A **direct report** has `owner.manager_id == manager.id`.
- **Same-team** means a shared `team_id`; it grants read visibility, not edit
  permission.
- Account status and role come from the backend session. Users with
  `must_change_password` are restricted to `/v1/auth/me` and
  `/v1/auth/change-password`; every other authenticated route returns `403`
  with `PASSWORD_CHANGE_REQUIRED`.
- The browser talks to `spa-bff`; the BFF calls `backend-api`. There is no
  browser-to-database path and no local read/write fallback when the backend is
  unavailable.
- AI node analysis is actor-scoped, but it never grants permission to read or
  mutate out-of-scope nodes. Alignment and node edits still require normal
  authorization.

## 2. Supported runtime for administrators

- **One organization per deployment** with its own application environment and
  dedicated PostgreSQL database. Shared-database multi-tenancy and PostgreSQL
  row-level security are rejected by
  [ADR-001](ADR-001-multitenant-data-access-boundary.md).
- Only direct PostgreSQL access (`OKR_DATA_ACCESS_MODE=database`) is supported.
  The old `supabase_api` HTTPS mode has been removed. A Supabase-hosted database
  is one possible provider, not a requirement.
- `spa-web` and `spa-bff` are the public entry through the TLS edge;
  `backend-api`, `backend-worker`, and PostgreSQL remain private. `backend-api`
  and `backend-worker` apply Alembic migrations at startup; a controlled
  release should also run `alembic upgrade head` explicitly.
- AI and PDF report work runs through asynchronous jobs in `backend-worker`.
  Other node mutations, check-ins, timer, admin, and alignment actions route
  through the BFF to the API.
- `just health` shows Compose state only, not HTTP health. Use service
  `/healthz` probes and logs for diagnostics.

Deployment setup and secrets are in [DEPLOYMENT.md](../DEPLOYMENT.md) and
[CONFIG_REFERENCE.md](CONFIG_REFERENCE.md). Do not duplicate secrets into this
guide.

## 3. Admin control surfaces

Open **Admin** in the sidebar. The admin view is titled **Platform Controls**
and has six tabs:

| Tab | Current capability |
|---|---|
| **Cycles** | Create cycles, assign an owner (manager or admin), activate/deactivate, and delete |
| **Users** | Create users with role, optional manager, optional team, password, and first-login password-change flag; activate/deactivate; reset passwords |
| **Teams** | Create, update, and delete teams |
| **Backup** | **Download Backup JSON** helper export and guarded restore |
| **Audit** | Refresh and view aggregate audit counts and recent events |
| **AI/PDF Health** | **Check Config Only** and **Run Live Probe** for the configured AI provider and PDF runtime |

Managers see a **Cycles** panel for cycles they own (create and manage only
owned cycles; admin-owned/global cycles are visible read-only), not the full
admin tabs. Members are redirected away from the admin route.

Important admin boundaries:

- A cycle's active flag does not reassign existing Goals. Verify a Goal's
  `cycle_id` and cycle owner when changing periods.
- The **Backup** tab's JSON export is a data helper, not a provider backup.
  Restore is always blocked in production (`403`) and also requires
  `OKR_ENABLE_DIRECT_DB_RESTORE=true` outside production. Production recovery
  must use the provider backup/restore path in
  [OPS_READINESS_AND_RECOVERY_GUIDE.md](OPS_READINESS_AND_RECOVERY_GUIDE.md).
- AI/PDF health is diagnostic. AI is optional and provider-driven; PDF export
  requires a configured PDF path, while HTML export works without it.

### AI in the Atlas workspace

- **AI Assist -> AI Analysis** analyzes in-scope Key Results whose analysis is
  missing or stale, stores `ai_analysis`, and reports analyzed/cached/failed
  counts. It does **not** estimate, apply, preview, or undo KR progress. There
  is no AI Progress Sync, apply-progress, max-delta, allow-decreases, or undo
  control in the current SPA.
- **Suggest Next Initiative** submits a shortlist of scoped initiatives to an
  AI job and selects the suggested initiative. It does not create or complete
  work, write a log, or change outcome scores.
- **AI Team Coach** and **Strategy Pulse** are manager/admin leadership insights
  on the Dashboard. They are advisory and do not mutate nodes.
- KR progress is always entered by people through check-ins or explicit edits.
  AI never becomes a second progress source.

## 4. Lifecycle and score rules

The domain defines `DRAFT`, `ACTIVE`, `GRADING`, and `ARCHIVED` for Objectives
and Key Results. Objective activation requires at least one KR; Objective state
changes cascade to child KRs; `DRAFT` nodes are excluded from rollups. KR score
derives from `start_value`, `current_value`, `target_value`, and `metric_type`;
Objective scoring can be unweighted or weighted and rolls up into the Goal.

Current UI limitation: the SPA Inspector exposes title, description, and the
fields listed in the user guide, but does **not** expose lifecycle-state,
`score_mode`, weight, or assignee editors. Newly created Objectives and KRs
receive the domain default `DRAFT`. If a KR is missing from the check-in queue
or a rollup remains zero, check its state and activation through the supported
API/administrative path rather than assuming the check-in is missing. Do not
edit the database directly.

## 5. Weekly operating routine

1. Confirm active cycles, cycle owners, team membership, and user roles. Check
   that manager-owned Goals have the intended `cycle_id`.
2. Open **Dashboard** for the selected cycle. Review execution completion,
   risk pressure, trend deltas, owner load, top focus areas, and risk
   drill-down. The Dashboard follows the resolved cycle and role scope.
3. Use Atlas **Cycle** and **Owner Filter** (admin) and the Focus/Health/Owner
   lens to locate correction points.
4. Check-in governance: ask managers to ensure direct reports complete
   **Check-In** (`Review -> Check-Ins -> Plan`) and that comments explain
   uncertain or special-cause results.
5. Use **AI Assist -> AI Analysis** only when analyses are stale; it refreshes
   advisory analysis and does not change outcomes.
6. For manager/admin leadership signals, open the Dashboard **Leadership
   Insights** panel, refresh metrics, and generate Team Coach or Strategy Pulse
   only when needed.
7. Review **Retrobox** and the **Weekly Report** as coaching inputs. Treat
   activity and effort as execution context, not as KR progress.
8. Review the BAU release log outside the app and escalate repeated
   contamination or weak KRs.

### Dummy-account team-monitoring check

Use synthetic accounts only, never real customer data:

1. Create a dummy manager, 3–5 direct reports, and a team; link each report's
   `manager_id` and optional `team_id`.
2. Create a dummy cycle owned by the manager and ensure Goals -> Objectives ->
   Key Results -> Initiatives exist in that cycle. Ensure the Objectives/KRs are
   `ACTIVE` through the supported activation path.
3. Confirm the manager sees direct-report and same-team nodes but receives a
   permission error for an unrelated node.
4. Confirm a direct-report KR edit succeeds and an unrelated KR edit fails.
5. Confirm the manager can run actor-scoped AI analysis on an authorized KR and
   that an unauthorized node id fails.
6. Have each report submit a KR check-in in **Check-In -> Check-Ins**, including
   variation classification, then have the manager verify the result.
7. Export a Weekly Report as the closure artifact.

## 6. Check-in, retrospective, and report governance

- **Check-In** has three steps: Review, Check-Ins, and Plan. Step 2 records KR
  metric values, confidence, comments, variation type, and experiment links.
  Step 3 saves up to three weekly priorities (priority 1 required).
- **Retrobox** stores and displays retrospectives (content and optional
  sentiment). It is not a KR update route; a retrospective can be added there
  or in Check-In Step 1.
- **Daily Report** covers today; **Weekly Report** covers the last 7 days. Both
  are based on initiative work logs and can be exported as PDF or HTML. PDF
  needs a working PDF configuration; HTML always remains available.
- **Generate AI Summary** in either report runs an `ai.generate_json` job and
  shows the current view's summary. The summary is not saved to the report and
  is not included in the exported PDF/HTML; generate it again after a reload.
- Work logs can be deleted from the Inspector's initiative work history. There
  is no in-place work-log text edit; delete and re-log is the supported
  correction path.

## 7. Enforcing the OKR/BAU boundary

Admin enforcement model:

1. Require managers to run the weekly BAU release review.
2. Review the BAU decision log monthly using
   [templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md](templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md).
3. Keep BAU assignments (owner, deadline, operational reference) in an
   operational system, not in KR check-in evidence.
4. Require KR rewrites when Objectives are activity or throughput lists without
   a measurable baseline-to-target outcome.
5. Enforce explicit **Strategic lane** and **Operational lane** sections in
   external weekly artifacts; reject unclassified items until classified.

Reviewable signals (when you maintain such an external log): the share of
KR-linked initiatives classified as BAU, the share with an explicit hypothesis,
time from BAU candidate to decision, the share of BAU assignments with an
external reference and deadline, and classification completeness. These are
governance metrics, not application outcome scores; the app does not compute
BAU classification fields.

## 8. Incident playbooks

### KR looks stale or inconsistent

1. Open the KR in the Inspector and verify `start/current/target` and metric
   type. The current editor exposes progress and start/target; use the KR
   check-in flow to record a new current value.
2. Confirm recent check-ins and whether the KR is `ACTIVE`.
3. Re-open the Dashboard after the correction to verify rollups.

### Wrong hierarchy or assignment

1. Open the Initiative in the Inspector and verify its parent KR and title.
2. The current Inspector can correct title/description, effort ratio, deadline,
   and estimated minutes. It does not expose assignee or parent reassignment;
   use the supported API path or recreate under the correct KR when authorized.
3. Do not silently reassign ownership as a substitute for a permission fix.
   Review the manager/team link in **Admin -> Users**.

### Team risk spike

1. Use Dashboard risk drill-down and owner load to isolate the cycle's risk.
2. Use Atlas Owner Filter (admin) and Health lens to identify affected nodes.
3. Ask managers to complete Check-In and improve confidence/special-cause
   explanations.
4. Convert high-risk items into named actions with an owner and due date;
   escalate cross-team blockers to an admin.

## 9. Known limits

The current SPA does **not** provide:

- a dedicated Global Sync Status or Refresh All page;
- lifecycle-state, score-mode, weight, or assignee editing on the Inspector;
- in-place work-log editing (delete/re-log instead);
- a separate team/member filter on the Dashboard (use cycle and role scope);
- a persisted or exported AI report summary;
- an achievement-portfolio PDF export control or an AI Progress Sync control.

The Dashboard is not a deep field editor. Use it to find risk, then navigate to
Atlas or Check-In. The app does not guarantee external-provider uptime; AI/PDF
features remain optional, and provider failures must be reported as failures,
not replaced with fabricated results.

## 10. Quick audit checklist

1. RBAC roles, active accounts, manager links, and team assignment are correct.
2. Exactly the intended cycle is active and each Goal has the intended cycle.
3. Objectives/KRs intended for execution are `ACTIVE`; `DRAFT` items are
   intentionally excluded from rollups.
4. Managers and direct reports are completing Check-In and variation
   classifications.
5. Dashboard risk and leadership signals are reviewed and acted on.
6. AI analyses are refreshed only as needed and never treated as progress.
7. Provider backup/restore and restore-drill evidence exist before real data.
8. BAU release logs are reviewed and contamination trends are controlled.

## 11. Admin cadence

The application does not enforce fixed weekdays. The cadence below is a
recommended operating rhythm.

| Tool | Primary owner | Use | Recommended timing |
|---|---|---|---|
| Admin -> Cycles | Admin | Create/activate periods, assign owners, verify Goal `cycle_id` | Quarter setup/close |
| Admin -> Users/Teams | Admin | Onboarding, offboarding, role/link corrections, password resets | Ad hoc and access reviews |
| Admin -> Backup | Admin | Helper JSON export; guarded restore only outside production | Before risky non-production changes |
| Admin -> Audit | Admin | Review aggregate audit activity and recent events | Weekly or incident follow-up |
| Admin -> AI/PDF Health | Admin | Check configuration and run a live probe | After configuration changes |
| Dashboard + Leadership Insights | Admin/Manager | Review execution risk, team coach, strategy pulse | Weekly and on risk spikes |
| Atlas Inspector / AI Assist | Admin/Manager | Correct fields, refresh stale KR analysis | When detected |
| Check-In | Admin/Manager (governance), all users (entry) | Review, KR check-ins, weekly plan | Weekly |
| Retrobox | All users; managers review | Reflection and coaching evidence | After Check-In |
| Daily/Weekly Report | All users; managers review | Work-log summaries and closure artifacts | End of day/week |
| Timeline | Admin/Manager | Validate initiative schedule pressure | Planning and triage |

## 12. Secrets, preflight, and password policy

- Keep AI keys and database credentials in secrets/environment configuration,
  never in the repository. Set `AI_PROVIDER` explicitly to `gemini` or
  `openai_compatible`; verify it in **Admin -> AI/PDF Health**. External AI is
  blocked unless `ALLOW_EXTERNAL_AI=true`.
- PDF export requires either `PDF_METHOD=pdfshift` with a valid
  `PDFSHIFT_API_KEY` or `PDF_METHOD=chromium` with a usable Chromium/Playwright
  runtime. HTML export remains available without PDF rendering.
- `OKR_STRICT_RUNTIME_PREFLIGHT` defaults to true. Critical runtime
  misconfiguration stops backend startup; PDF-specific startup findings are
  warnings while the deploy configuration gate still requires a valid PDF path.
- `must_change_password` is enforced. While set, every authenticated route
  returns `403` with `PASSWORD_CHANGE_REQUIRED` except `/v1/auth/me` and
  `/v1/auth/change-password`. An administrator password reset therefore forces
  rotation before the user can read or write anything else.
- Production bootstrap passwords must meet the strong password policy and are
  forced to change on first login. Development fallback credentials exist only
  for an explicitly development environment with no bootstrap password.

For complete environment-variable semantics, see
[CONFIG_REFERENCE.md](CONFIG_REFERENCE.md); for deployment and recovery, see
[DEPLOYMENT.md](../DEPLOYMENT.md) and
[OPS_READINESS_AND_RECOVERY_GUIDE.md](OPS_READINESS_AND_RECOVERY_GUIDE.md).
