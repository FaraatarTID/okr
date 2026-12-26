# User Guide

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Product | Last reviewed: 2026-12-26

This guide describes the current SPA behavior implemented in `spa-web/`,
`spa-bff/`, `backend_app/`, and shared domain modules under `src/`. The
Learning Loop canonical guide is [learning-loop.md](learning-loop.md); where
this guide summarizes it, the canonical guide remains authoritative for the
detailed learning model.

## 1. Atlas Workspace

**Atlas Workspace** is your main planning and execution cockpit. The sidebar
also provides Dashboard, Weekly Report, Daily Report, Check-In, Retrobox,
Timeline, and (for admin or manager) Admin/Cycles.

The left sidebar contains the **Initiative Timer** and the workspace links.

### Initiative Timer

- Choose an **Active Initiative** from the current scope (or None).
- **Start timer** begins a work-log session. While it is running, **Open timer
  modal** lets you write a session summary and **Stop timer + save log**.
- The timer records work-log minutes and updates initiative effort tracking.
  It does not change Key Result, Objective, or Goal outcome progress.
- **Suggest Next Initiative** asks the AI provider to select one candidate from
  the current initiative scope and selects it for you. It does not start a
  timer, write a work log, or change any score. If AI is disabled or the job
  fails, the suggestion fails visibly.
- Effort ratio is time spent versus estimate and may exceed 100. It is shown
  in the Initiative Inspector. There are no sprint presets or automatic
  focus-time suggestions.

### Atlas controls

- **Cycle**: admins can inspect every visible cycle. Managers can select active
  cycles; members follow the managed active cycle for their scope.
- **Owner Filter** (admin only): narrow the workspace by one or more owners.
- **Lens**: **Focus** preserves hierarchy order; **Health** ranks riskier items
  first; **Owner** groups by owner.
- The Focus Map has **Map** and **Outline** views, search across outcomes,
  owners, and descriptions, and **Focus path** to dim unrelated branches.
- The map legend uses four progress labels: **Early**, **Moving**, **Strong**,
  and **Complete**. The selected-node breadcrumb uses the corresponding
  descriptive status text. These are progress indicators, not the old
  "Missed / At Risk / On Track / Superstar" bands. Subjective quality and
  confidence are reviewed through check-ins and analysis instead.

### Focus Map and Inspector

- The **Focus Map** shows Goals -> Objectives -> Key Results -> Initiatives and
  lets you select a node. Double-click or use the Inspector control to open
  details; use the add/create action to create a child or a new Goal.
- The **Inspector** shows the node's progress, owner, path, and node-specific
  details. Its editor exposes:
  - all nodes: title and description;
  - Key Result: progress, start value, target value;
  - Initiative: effort ratio, deadline, estimated minutes;
  - Objective: alignment/links panel where authorized;
  - Initiative: work-history list with delete-log action;
  - Key Result: cached **AI Analysis** with a **Run Analysis** action.
- The Inspector does **not** currently expose lifecycle state (`DRAFT/ACTIVE/
  GRADING/ARCHIVED`), score mode, weight, metric type/unit, or assignee/parent
  reassignment. Those values may appear in node details but are not editable
  there.
- The **Manage Nodes** create action can create a Goal, Objective, Key Result,
  or Initiative. Goal creation uses the current cycle and can set optional
  strategy tags. KR creation accepts target value, unit, and optional
  initiative tags. Initiative creation accepts estimated minutes and an
  optional deadline.

### Goal, Objective, KR, and Initiative

- **Goal**: why this strategic change matters and the direction it sets.
- **Objective**: the changed state that should exist by cycle end.
- **KR (Key Result)**: a measurable outcome with a baseline, target, unit, and
  current value.
- **Initiative**: execution work attached to a KR. It has a deadline, estimate,
  effort ratio, and status; it is not itself proof of strategic outcome.

Classification shortcut:

- Purpose/direction and intended strategic shift -> Goal.
- Strategic outcome needing multiple indicators -> Objective.
- One measurable line (`from A to B by date`) -> KR.
- An action step -> Initiative under a KR.

OKR boundaries:

- Goals and Objectives are bounded by the OKR cycle, not by individual
  deadlines.
- Only Key Results have outcome progress, measured from check-ins and metric
  values.
- Only Initiatives have deadlines and effort tracking.
- Initiative completion, status, and effort never become KR, Objective, or Goal
  outcome progress.

Common writing mistakes:

- Objective written as a single metric line -> move the metric to a KR.
- KR written as broad narrative without baseline/target -> rewrite as an
  Objective or add a measurable KR.
- Initiative completion text in a KR check-in without a metric delta -> not KR
  outcome evidence.

### Business-as-usual (BAU) boundary

BAU means recurring operational work that would happen without this cycle's
Objective/KR. It can be urgent and deadline-driven, but it is not strategic
progress evidence.

Before writing a KR update, ask:

1. Would this work happen the same way without the OKR? If yes, treat it as
   BAU.
2. Can I state the KPI movement from A to B by date? If not, it is probably
   BAU or an unmeasured initiative.
3. Am I reporting activity count instead of KPI movement? If yes, it is not KR
   outcome evidence.

Members keep BAU notes in external governance/operational artifacts, not in KR
check-in comments. Ask your manager to classify BAU candidates in the weekly
review. Do not add BAU classification markers to check-in forms. See
[OKR_BAU_BOUNDARY_GUIDE.md](OKR_BAU_BOUNDARY_GUIDE.md).

## 2. How KR updates work

KR progress is driven by `start_value`, `current_value`, `target_value`, and
metric type/scoring. An Initiative's status or effort does not set KR metrics.

You can move a KR in two ways:

- **Check-In -> Check-Ins**: record a new metric value plus confidence,
  comment, and variation classification. This creates a check-in and updates
  current progress.
- **Inspector -> Edit Node**: adjust progress and start/target values directly
  when an authorized user must correct the metric definition.

Important:

- Only `ACTIVE` KRs appear in the check-in needs list. `DRAFT` Objectives/KRs
  are excluded from rollups.
- Every check-in requires a **variation classification** (Common Cause or
  Special Cause). Confidence is captured as **Confident** or **Uncertain**; an
  Uncertain result requires a comment. A comment is also required to explain
  an Uncertain check-in.
- Special Cause requires a short note and cannot link to an experiment.
- Common Cause can optionally link to a running experiment.
- Current UI limitation: new Objectives and KRs receive the domain default
  `DRAFT`, and the SPA has no lifecycle-state editor. If your new KR does not
  appear in the check-in queue or rollups, report it to an administrator rather
  than trying to edit the database.

## 3. Learning Loop: variation and experiments

The Learning Loop turns weekly check-ins into explicit learning. The canonical
detail is in [learning-loop.md](learning-loop.md).

### Variation classification

| Type | Meaning | Required evidence |
|---|---|---|
| **Common Cause** | Normal variation within the expected system | Optional link to a running experiment |
| **Special Cause** | An exceptional event or outage | A special-cause note; no experiment link |

A special-cause note is required when you choose Special Cause. The two types
are not interchangeable; classify according to what actually happened in the
period.

### Experiment lifecycle

Experiments are linked to a Key Result:

| Status | UI action |
|---|---|
| `PLANNED` | Defined but not started; **Start** |
| `RUNNING` | In progress; can be closed with a decision |
| `DECIDED` | Closed; decision shown in the experiment record |

The current UI offers **Adopt**, **Iterate**, or **Revert** when closing a
running experiment and requires a decision rationale. The backend contract also
has an `UNKNOWN` decision value for inconclusive results, but it is not offered
as a button in this SPA.

### Creating and reviewing experiments

1. In **Check-In -> Check-Ins**, choose a Common Cause check-in for a KR.
2. Use **Create Experiment**, fill in hypothesis, change description, expected
   direction/effect, and submit.
3. The new experiment starts as `PLANNED`; use **Start** to put it in
   `RUNNING`.
4. In **Check-In -> Review**, review experiments that are still running or
   ended in the period and record a decision where appropriate.
5. Link a Common Cause check-in to a running experiment when that experiment
   explains the observed change.

A check-in without an experiment is still valid when no controlled change is
being tested. Experiments are learning structure, not a substitute for the
measured KR metric.

## 4. Check-In, Retrospective, and Retrobox

**Check-In** is a three-step guided flow:

1. **Review**: current review window, work-log effort, KR outcome snapshot,
   experiments, and retrospective entry.
2. **Check-Ins**: for each KR needing an update, enter Metric Value, choose
   Confidence, add a comment when required, choose the variation signal, and
   optionally link an experiment. Then **Submit Check-In**.
3. **Plan**: set up to three weekly priorities (priority 1 is required) and
   **Finish Check-In**.

A retrospective is saved in Review or in Retrobox. **Retrobox** lets you add a
retrospective (content and optional sentiment) and view saved entries. It does
not create KR check-ins or change KR values.

The app does not enforce exact weekdays. A common cadence is one Check-In per
week followed by team review.

## 5. Reports

### Daily Report

- Window: today since local midnight.
- Shows sessions, focus minutes, average session, deep-work share (sessions of
  45+ minutes), time distribution, top initiatives, and the work-log list.
- **Export Daily PDF**, **Export Daily HTML**, and **Generate AI Summary**.

### Weekly Report

- Window: the last 7 days (the report window is computed on the client).
- Shows effort minutes, average session, priority coverage, check-in backlog,
  weekly priorities, top initiatives, KRs needing check-in, experiments, and
  work logs.
- **Export Weekly PDF**, **Export Weekly HTML**, and **Generate AI Summary**.

Export details:

- Work logs are the source data. Reports do not convert initiative effort into
  KR outcome progress.
- HTML export works without a PDF runtime. PDF export depends on the
  configured PDF method (`pdfshift` or `chromium`); if PDF content is
  unavailable, the client may download an HTML fallback and display an error.
- **Generate AI Summary** runs an asynchronous AI job and shows the result only
  in the current report view. It is not stored on the report and is not included
  in the exported PDF/HTML; generate it again after a reload.

Technical path: reports, timers, check-ins, alignments, admin operations, and
read queries go through `spa-bff` to `backend-api`; AI/PDF generation runs in
`backend-worker`. If the backend path is unavailable, the runtime fails closed
and does not silently use a browser-local or SQLite read/mutation fallback.

## 6. Dashboard and Leadership Insights

**Dashboard** for the selected cycle includes:

- Cycle summary, **Execution Completion**, **Risk Pressure**, **Focus Velocity
  (30d)**, **Program Structure**, and **Initiative Throughput**.
- **Trend Deltas (Last 15d vs Prior 15d)** for focus minutes, work sessions, and
  done initiatives.
- Status chips for Done, In Progress, Todo, Blocked, and Overdue.
- **Owner Load**, **Top Focus Areas (30d)**, and **Risk Drill-Down** (KR title,
  reason, owner, deadline, confidence, risk score, check-in lag where
  available).
- For manager/admin roles, **Leadership Insights** with **Refresh Metrics**,
  **Generate Team Coach**, and **Generate Strategy Pulse**. The baseline view is
  shown from current metrics and is replaced or attributed when AI generation
  succeeds.

The old tabbed "Execution / Strategy Pulse" dialog, team filter on the
Dashboard, and achievement-portfolio PDF button are not present in the current
SPA. Use the cycle/role scope to narrow what you can see; admins can narrow
Atlas by owner.

## 7. Timeline

**Timeline** shows the cycle's initiatives in a Project Gantt view with a
today marker and status filters (All, Todo, In Progress, Done, Blocked,
Overdue).

- Summary counts cover initiatives in the cycle, visible initiatives, done,
  in progress, and blocked/overdue.
- Search filters by initiative, owner, objective, goal, or status.
- Each row shows its KR/Objective/Goal lineage, a projected bar, overdue
  marking, and **Open in Atlas**.
- Timeline is bounded to the resolved authorized cycle; member/manager/admin
  visibility follows the normal role scope.

## 8. Inspector quick reference

| Node | Current editable fields | Read-only or related context |
|---|---|---|
| Goal | Title, description | Cycle and strategy tags; create Objectives/children |
| Objective | Title, description; alignment links in its panel | Score mode/weight and lifecycle displayed when present |
| Key Result | Title, description, progress, start value, target value | Cached AI analysis and **Run Analysis**; create Initiatives |
| Initiative | Title, description, effort ratio, deadline, estimated minutes | Work history and delete-log action; timer target |

The Inspector editor does not expose lifecycle state, assignee, parent, or
score-mode changes. Use the supported API/administrative path for transitions;
do not edit the database directly.

## 9. Recommended weekly rhythm

1. During the week: pick an Active Initiative, run the timer, and write clear
   session summaries.
2. End of week: complete **Check-In** (Review, Check-Ins, Plan) and classify
   each KR variation accurately.
3. Review **Retrobox** and export **Weekly Report** if an artifact is needed.
4. Managers/admins: review Dashboard risk and Leadership Insights, then coach
   or escalate with named actions.

Timing is recommended, not hard-enforced by the application.

## 10. Tool and feature matrix

| Tool | Primary user | Purpose | Typical timing |
|---|---|---|---|
| Initiative Timer + work log | Member/Manager/Admin | Focus a work session and record effort | During work blocks |
| Focus Map + Lens + Owner Filter | All (Owner Filter admin) | Navigate hierarchy and find risk | Daily / session start |
| Inspector | Role-authorized user | Correct editable fields, view AI analysis, delete work logs | When data quality issues appear |
| Check-In | All; managers review | KR check-ins, variation/experiment learning, weekly plan | Weekly |
| Retrobox | All; managers review | Add and review retrospectives | After Check-In |
| Daily Report | All | Work-log execution summary | End of day |
| Weekly Report | All; managers review | Weekly work-log and priority summary | End of week |
| Dashboard | All; leadership insights for manager/admin | Risk, load, trends, execution completion | Weekly and risk spikes |
| Timeline | All in authorized scope | Initiative schedule and deadline pressure | Planning / triage |

## 11. Visibility and permissions

- **Manager** can read own, direct-report, and same-team nodes; can edit/delete
  own and direct-report nodes only (manager-of-owner).
- **Member** can read/edit own-scope nodes only.
- **Admin** can read/edit organization scope and administer users, teams, and
  cycles.
- AI analysis and suggestion calls are actor-scoped, and AI output never grants
  extra permissions. AI writes still use the normal authorized mutation path.
- See [Manager Playbook](MANAGER_PLAYBOOK.md) for the manager operating guide.
