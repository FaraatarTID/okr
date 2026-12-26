# Manager Playbook

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Product Operations | Last reviewed: 2026-12-26

This playbook is the manager operating guide for the current implementation in
`spa-web/`, `spa-bff/`, `src/crud*.py`, and `src/services/ai_service.py`. For
organization-wide rollout design, see [OKR_ROLLOUT_GUIDE.md](OKR_ROLLOUT_GUIDE.md).
For strict strategic-change versus BAU classification, see
[OKR_BAU_BOUNDARY_GUIDE.md](OKR_BAU_BOUNDARY_GUIDE.md).

## Why this exists beside conventional management

This is not a replacement for conventional management. It is a second operating
system with a different job:

- **Conventional management**: deliver commitments, hit deadlines, protect
  service levels, and keep operations stable.
- **OKR management**: change how the system performs, move KPI baselines, and
  create reusable learning.
- **Business as usual (BAU)**: recurring operational work that would happen
  without the OKR cycle. BAU can be urgent and deadline-driven, but it is not
  strategic outcome evidence.

If these two lanes are merged, teams become busy while strategy becomes
invisible. BAU classification, release, and tracking are managed outside the
application; do not put BAU markers in KR check-in fields.

Manager non-negotiables:

1. BAU assignments can be urgent and deadline-driven.
2. Urgency and deadlines do not make BAU strategic.
3. Only verified KPI baseline movement is valid OKR progress evidence.
4. Activity volume, initiative completion, and effort are execution context,
   not KR outcome scores.

## Concept boundary: Goal, Objective, KR, Initiative

| Concept | Meaning |
|---|---|
| **Goal** | Strategic narrative: why this matters, where we are headed, and the intended shift |
| **Objective** | Strategic outcome commitment for the cycle: what must change |
| **Key Result** | Measurable proof line with baseline and target: how we know it changed |
| **Initiative** | Execution work attached to a KR: how we do the work |

Initiatives carry estimates, deadlines, status, and `effort_ratio` (time spent
versus estimate, which may exceed 100). Initiative status and effort never feed
KR, Objective, or Goal outcome scores and are never proof of outcome by
themselves.

Manager quality checks:

1. If an Objective is one metric line, rewrite it as a KR.
2. If a KR is broad narrative without a baseline/target, rewrite it as an
   Objective or add a measurable KR.
3. If a check-in reports activity without metric movement, reject it as KR
   outcome evidence.
4. If a KR is written as action steps, split it into a measurable KR and
   Initiatives.

## 1. Manager responsibilities

- **Team monitoring**: track execution quality, risk, and check-in discipline.
- **Coaching**: remove blockers, rebalance workload, and improve KR quality.
- **Escalation**: convert risks into named actions and escalate systemic
  constraints to an admin.

## 2. Preconditions for visibility and control

A manager can monitor and act when:

1. The user role is `manager`.
2. Team members are linked by `manager_id = <manager user id>`. Same-team
   visibility also applies through shared `team_id`, but only direct reports
   are within edit scope.
3. An active cycle exists that the manager owns or is authorized to inspect,
   and Goals/Objectives/KRs are in the intended cycle.
4. Objectives and KRs intended for execution are `ACTIVE`. Newly created
   Objectives/KRs receive the domain default `DRAFT`; DRAFT items are excluded
   from rollups and the check-in queue. The current SPA has no lifecycle-state
   editor, so activation must go through the supported API/administrative path.
   Do not use direct database edits as a workaround.

Managers can create cycles and update, activate/deactivate, or delete only the
cycles they own; admin-owned/global cycles are visible but not manager-editable
through this panel. User and team administration remain admin-only.

## 3. How managers see team OKRs and Initiatives

### Atlas Workspace

1. Open **Atlas Workspace**.
2. Select an active cycle from the **Cycle** selector. Managers cannot inspect
   inactive cycles from this control (admins can).
3. Your role scope already includes your own nodes, direct-report nodes, and
   same-team nodes. There is no separate "My Team" selector and the Owner
   Filter is admin-only.
4. Use the **Lens** control (**Focus**, **Health**, **Owner**), search, map
   **Map/Outline** views, and **Focus path** to examine a branch.
5. Double-click a node to open **Inspector**; use the add/create action to add
   child nodes when authorized.

### Dashboard

1. Open **Dashboard** for the resolved active cycle.
2. Review risk pressure, execution completion, trend deltas, owner load, top
   focus areas, and risk drill-down. These follow your role and cycle scope.
3. For manager/admin only, use **Leadership Insights** to refresh metrics and
   optionally generate **Team Coach** or **Strategy Pulse**. These are advisory;
   baseline values appear when AI generation is unavailable.

The Dashboard does not expose a separate team/member filter.

### Timeline

Open **Timeline** to see role-filtered, cycle-scoped Initiatives in a Gantt
view. Use it for deadline clustering and capacity pressure review. A row's
**Open in Atlas** action takes you to the Initiative in the workspace.

### Inspector

Select a node from Focus Map, then review or edit the fields the current
Inspector exposes:

- all nodes: title and description;
- Key Result: progress, start value, target value, cached AI Analysis, and
  **Run Analysis**;
- Initiative: effort ratio, deadline, estimated minutes, work history;
- Objective: Organizational Alignment panel where authorized.

The Inspector does not expose lifecycle state, score mode, weight, assignee,
parent reassignment, or metric-type editing. Do not promise managers that those
fields can be changed there.

## 4. Read/edit/none privilege model

| Context | Admin | Manager | Member |
|---|---|---|---|
| Own nodes | Read/Edit | Read/Edit | Read/Edit |
| Direct-report nodes | Read/Edit | Read/Edit | None |
| Same-team non-report nodes | Read/Edit | Read only | None |
| Other-team nodes | Read/Edit | None | None |
| Users, teams, platform administration | Read/Edit | None | None |
| Own cycle management | Read/Edit | Create/manage own cycles | None |
| Team-facing Dashboard and Leadership Insights | Read/Edit | Read/Edit (team scope) | Own scope (no leadership panel) |
| AI node analysis | Read per admin scope | Read per manager scope | Read per own scope |

Implementation note: manager `READ` allows direct-report and same-team
visibility; manager `UPDATE/DELETE` requires manager-of-owner or ownership.

## 5. AI data access and safety

- The UI passes the actor identity into AI node analysis and suggestion calls.
- `analyze_node(...)` reads node context through the actor-scoped path
  (`get_node(..., actor_username=...)`) and checks `READ` permission before
  assembling prompt context.
- AI suggestions select an Initiative in the workspace only; they do not create
  work logs or apply KR progress.
- AI result writes still use the normal mutation authorization path.
- AI is analysis/advisory only. KR progress is entered by people through
  check-ins or explicit metric edits. There is no AI Progress Sync, preview,
  apply-progress, max-delta, allow-decreases, or undo action in the current SPA.
- Provider configuration is external (`gemini` or `openai_compatible`) and
  external AI is disabled unless `ALLOW_EXTERNAL_AI=true`. Do not describe the
  feature as Gemini-only.

Result: AI cannot be used as a substitute for team visibility rules or as an
autonomous progress writer through normal UI flows.

## 6. Recommended weekly rhythm

The app does not enforce fixed weekdays. A practical cadence is:

1. **Start of week (planning)**: review Dashboard risk, Team Coach/Strategy
   Pulse if used, and the current weekly plan. Confirm the top interventions.
2. **Mid-week (control)**: review overdue/at-risk signals, open affected nodes
   in Atlas, and correct editable fields or escalate missing administrative
   changes.
3. **End of week (check-in governance)**: verify direct reports complete
   **Check-In** (`1. Review`, `2. Check-Ins`, `3. Plan`). Encourage comments on
   Uncertain results and notes on Special Cause variation.
4. **After check-in**: review Retrobox and Weekly Report, then prepare coaching
   or escalation.

## 7. BAU release gate

Managers must actively prevent BAU contamination in OKRs.

Weekly BAU release workflow:

1. Collect BAU candidates from external governance inputs (manager notes,
   operations backlog, ticketing/paper trackers).
2. Classify each candidate using the `SHIFT` test in
   [OKR_BAU_BOUNDARY_GUIDE.md](OKR_BAU_BOUNDARY_GUIDE.md).
3. Decide one outcome:
   - `RELEASE_TO_BAU`: move work to the operations backlog/KPI tracking.
   - `CONVERT_TO_OKR_CHANGE`: rewrite as a hypothesis-driven change
     Initiative.
   - `KEEP_IN_OKR`: only when the strategic delta is explicit and
     evidence-backed.
4. Record decisions in
   [templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md](templates/OKR_BAU_RELEASE_LOG_TEMPLATE.md).
5. Review contamination trends monthly with an admin.

### Dual-track check-in rule

- **Strategic lane**: KR check-ins and change commitments that affect OKR
  interpretation.
- **Operational lane**: BAU assignments with owners and deadlines, tracked in
  operational systems (for example ERP, ticketing/project tools, or paper logs).
- Never merge lanes: BAU completion is not KR progress evidence, deadline
  pressure does not make work strategic, and a BAU item that starts changing a
  KPI baseline must be converted explicitly into an OKR change.

Opening script for a weekly review:

1. "This meeting has two lanes: Strategic lane for change and Operational lane
   for operations."
2. "BAU items may have strict deadlines and owners, but they remain BAU."
3. "In this room, activity volume is not strategy evidence."
4. "Only KPI baseline movement counts as OKR progress."
5. "If an item is unclassified, we stop and classify it before closing the
   check-in."

Mandatory weekly output format (external governance artifact, not in-app KR
fields):

- Strategic lane: `<change commitment + expected KPI delta>`
- Operational lane: `<assignment + owner + deadline + execution system/reference>`

Items outside these two sections are invalid until classified.

Manager red flags:

- Reporting throughput or Initiative volume as KR progress.
- Objectives that describe running operations rather than changing system
  behavior.
- Check-ins with activity volume but no KPI delta.

## 8. Reports and retrospectives

- **Daily Report** (today) and **Weekly Report** (last 7 days) summarize
  Initiative work logs. Use them as execution evidence; do not present effort
  as KR outcome progress.
- **Export Weekly PDF** or **Export Weekly HTML** produces an artifact.
  **Generate AI Summary** shows a summary in the current view only; it is not
  persisted or included in the export.
- **Retrobox** stores and displays retrospectives (content and optional
  sentiment). Retrospectives are captured in **Check-In -> 1. Review** or added
  directly in Retrobox; Retrobox is not a KR check-in flow.
- Check-in and Timeline scope follow the current cycle and your role. There is
  no separate dashboard team filter.

## 9. Manager role during pilot and rollout

The pilot is governed by [ADR-002](ADR-002-pilot-validation-gates-engineering.md):
a completed pilot evidence record is required before non-critical engineering
reopens. A manager's pilot responsibilities include:

1. Confirm direct reports are correctly linked (`manager_id`) and included in
   the intended team/cycle scope.
2. Confirm Objectives/KRs are `ACTIVE` through the supported activation path
   before the cycle starts; do not assume the SPA can change state.
3. Keep check-in participation and data quality high; resolve stale check-ins
   and missing or unclear evidence.
4. Convert Dashboard risk signals into concrete interventions with an owner and
   follow-up date.
5. Record learning in retrospectives and objective/KR closure reflections.

Pilot-to-scale recommendation package (what to hand upward):

1. Adoption evidence (check-in completion and freshness, participation quality).
2. Outcome-quality evidence (risk and confidence trends, KR attainment signals).
3. Top blockers requiring leadership or cross-team decisions.
4. Recommendation: keep scope, expand to the next teams, or extend the pilot.

Use the [pilot evidence record template](templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md)
and list the record in [docs/pilots/README.md](pilots/README.md). An incomplete
record does not approve scaling or reopen engineering. Do not fabricate pilot
results.

## 10. Manager UAT script

Use dummy accounts only:

1. Admin setup: create a dummy manager, 3–5 direct reports (`manager_id`
   linked), and the team/cycle. Ensure each member has a Goal -> Objective ->
   KR -> Initiative chain and that Objectives/KRs are `ACTIVE` through the
   supported path.
2. Visibility check: the manager opens Atlas in the active cycle and sees
   direct-report and same-team nodes; an unrelated team's nodes are not exposed.
3. Edit check: the manager edits a direct-report KR field in Inspector (should
   pass) and attempts an unrelated KR edit (should fail with a permission
   error).
4. AI check: the manager runs **AI Analysis** on a direct-report KR (should
   pass) and attempts an unauthorized node id (should fail authorization).
5. Check-In check: each report submits a KR check-in in **Check-In -> Check-Ins**
   with variation classification; the manager verifies completion and
   confidence/comment quality.
6. Evidence closure: export a Weekly Report and keep one sanitized summary
   artifact for review.

## 11. Troubleshooting

If a manager cannot see team nodes:

1. Ask an admin to verify `manager_id` and optional `team_id` links on users
   in **Admin -> Users/Teams**.
2. Verify the manager has an active owned cycle, or that an authorized active
   cycle exists for the scope.
3. Verify each Goal has the intended `cycle_id`; activating a cycle does not
   move existing Goals.
4. Verify Objectives/KRs are not left in `DRAFT`, and coordinate activation
   through the supported path.
5. Note that there is no "My Team" selector to switch to; visibility is
   role-scoped within the selected active cycle. The Owner Filter is admin-only.

If a manager can see but cannot edit:

1. Confirm the node owner is a direct report (manager-of-owner edit rule).
2. Confirm the account is active and the role is `manager`.
3. Check permission errors in the UI and audit logs.

Manager step-by-step user guidance: [USER_GUIDE.md](USER_GUIDE.md).
