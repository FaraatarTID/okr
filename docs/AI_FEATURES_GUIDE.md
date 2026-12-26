# AI Features Guide

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Product Engineering | Last reviewed: 2026-12-26

This guide documents the AI behavior currently implemented in
`src/services/ai_service.py`, `src/services/ai_provider.py`, `backend_app/`,
and `spa-web/`. AI is optional and provider-driven. It is advisory: it never
writes KR outcome progress on its own.

## 1. Where AI appears in the UI

- **AI Assist -> AI Analysis** (Atlas workspace): refreshes analysis for
  in-scope Key Results.
- **KR Inspector**: shows cached AI analysis for a Key Result and provides
  **Run Analysis**.
- **Suggest Next Initiative** (Initiative Timer sidebar): chooses one Initiative
  from the current scope.
- **Weekly Report**, **Daily Report**: **Generate AI Summary** produces a
  summary for the current view.
- **Dashboard -> Leadership Insights** (manager/admin): **Generate Team Coach**
  and **Generate Strategy Pulse**, plus baseline **Refresh Metrics**.

There is no AI Progress Sync, preview/apply-progress, max-delta,
allow-decreases, or undo control. There is no achievement-portfolio PDF export
button or separate global AI control center in the current SPA.

## 2. Runtime execution path

- Batch and per-node AI analysis call the backend `analyze-node` endpoint, which
  calls the configured AI provider synchronously while assembling the analysis.
  The frontend then stores the resulting analysis through the normal node
  update path.
- **Suggest Next Initiative**, report AI summaries, and other job-backed AI work
  submit an `ai.generate_json` job to `backend-api`; `backend-worker` executes
  the provider call asynchronously.
- Team Coach and Strategy Pulse call dedicated backend AI endpoints. When the
  AI call fails, the client keeps or shows the local baseline summary and shows
  the error; it does not present baseline values as AI output.
- Every AI action still requires the normal actor/session authorization. AI
  read context is actor-scoped and AI result writes require normal mutation
  permission.

## 3. AI Analysis

### A) Batch AI Analysis in Atlas

1. Open Atlas for the intended cycle and scope.
2. In **AI Assist**, click **AI Analysis**.
3. The client examines in-scope Key Results and skips those with a fresh
   analysis: an existing `ai_overall_score` and `analysis_updated_at` newer
   than 24 hours.
4. Missing/stale KRs are analyzed through the backend and their `ai_analysis`
   is saved. Results report analyzed, cached, unchanged, and failed counts.

The batch action is analysis-only. It never computes or applies KR progress.
The UI label is "AI Analysis" even though the underlying helper in older code
used a "sync" name; there is no progress-sync operation.

### B) Per-node AI Analysis in the Inspector

For a Key Result, **Inspector -> AI Analysis** displays cached efficiency,
effectiveness, overall scores, summary, gap analysis, quality assessment,
deadline warnings, and proposed follow-up Initiatives. If no analysis exists,
**Run Analysis** calls the same backend analysis path and stores the result.

**Objectives do not display this analysis panel.** Objective scores are a
weighted/unweighted rollup of child KRs, not an AI-generated outcome score.
The current UI exposes the AI Analysis section for Key Results only.

### C) Suggest Next Initiative

Located in the **Initiative Timer** section of the sidebar:

- Takes up to 40 current-scope Initiatives, ranked locally by a priority score
  based on remaining progress, overdue days, and parent KR AI score.
- Sends the candidates and instructions to an `ai.generate_json` job.
- The AI must return one candidate `task_ref` plus `reason` and `confidence`.
  The client rejects a `task_ref` outside the current scope.
- A valid selection sets the Active Initiative and shows the reason/confidence.
  It does not create a timer session, work log, or change any score.
- If AI is disabled, unavailable, returns no valid candidate, or the job fails,
  the error is shown and no suggestion is applied.

The internal payload still uses `task_ref` as a compatibility field; the
product concept and UI label are **Initiative**.

### D) Report AI summaries

In **Daily Report** or **Weekly Report**, **Generate AI Summary** submits a
job with the current report data. The returned summary (markdown, highlights,
focus analysis) is displayed in that report view only.

It is not persisted to the report record and is not included in **Export PDF**
or **Export HTML**. Reloading the page or re-exporting does not reproduce it;
generate a new summary if needed. Provider failure is shown as an error and
never replaced by invented summary text.

### E) Team Coach

Available to manager/admin on **Dashboard -> Leadership Insights**. The client
first builds baseline team metrics, then calls the backend team-coach endpoint
with aggregate team data (hygiene, confidence, progress distribution, and
related team signals). When successful, the result replaces the baseline
display with:

- overall health score and grade;
- top priorities, quick wins, and watch-outs;
- per-dimension coaching insight where returned.

It is advisory coaching input, not a node mutation and not performance
measurement by itself.

### F) Strategy Pulse

Available to manager/admin on **Dashboard -> Leadership Insights** via
**Generate Strategy Pulse**. The backend combines the cycle's leadership
metrics with burnout/effort signals and detected strategy gaps, then calls the
configured AI provider for a predictive outlook. The view displays burnout
risk/score, average daily focus, 14-day output, predictive outlook with
confidence, and gap signals when returned.

There is no achievement-portfolio PDF generation control in this SPA and no
"ghost-goal scanner" separate page. Strategy gaps are surfaced through this
panel.

## 4. What is sent to the provider

Depending on the feature, relevant OKR content can be sent to the configured
provider:

- KR titles, descriptions, metrics, and progress;
- child Initiatives with titles, descriptions, effort, time spent, deadlines,
  and work-log summaries;
- check-in history (cycle-scoped), confidence, variation type, and comments;
- experiments (cycle-scoped): hypothesis, change description, status, decision,
  and expected effect;
- parent Objective/Goal titles and progress;
- cycle title and start/end timeline;
- prior AI analysis for comparison;
- for report summaries: report rows and metrics;
- for leadership features: aggregated team metrics, burnout/effort signals,
  and detected strategy gaps.

Do not enable external AI until the provider/data-flow complies with your
organization's privacy and data-classification rules.

## 5. Storage, scoring, and human-in-the-loop rules

- AI analysis is stored on the Key Result as `ai_analysis` JSON.
- `ai_overall_score` is a derived field computed by the backend when the node
  is read. It is not a field the UI edits directly.
- Staleness for batch analysis is tracked through `analysis_updated_at` with a
  24-hour threshold. The manual **Run Analysis** action can re-run analysis
  regardless.
- AI output is advisory only. Manual KR edits and check-ins remain first-class.
- KR progress is entered exclusively by people through check-ins or explicit
  metric edits. AI never estimates, applies, or undoes KR progress.
- Suggested Initiatives, report summaries, Team Coach, and Strategy Pulse do
  not execute work or mutate plan data.

## 6. Permission boundaries

- AI analysis reads node context through the actor-scoped read path
  (`get_node(..., actor_username=...)`) and checks `READ` permission before
  assembling prompt context.
- `analyze_node` returns an authorization error rather than context for
  unauthorized nodes.
- AI result writes pass normal mutation authorization
  (`update_key_result(..., actor_username=...)` or equivalent).
- Alignment add/remove and all other mutations require the normal
  authorization checks.
- AI cannot bypass role scope through the normal BFF/API flow.

## 7. Data quality requirements

AI output quality depends on:

- clear KR titles and descriptions;
- current KR metric values (`start`/`current`/`target`);
- clean work-log summaries;
- regular check-ins with confidence and comments;
- variation classification and experiment records;
- Initiative estimated minutes and deadlines.

Weak inputs produce generic or misleading recommendations. Improve the source
data before re-running analysis.

## 8. Provider configuration and failure behavior

Supported providers:

- `AI_PROVIDER=gemini` uses Google Gemini and requires `GEMINI_API_KEY`
  (the provider defaults to `gemini` if the setting is absent, but external AI
  is still blocked unless enabled).
- `AI_PROVIDER=openai_compatible` uses an OpenAI-compatible endpoint selected by
  `AI_BASE_URL` + `AI_MODEL` (optional `AI_API_KEY`). This includes local or
  self-hosted runtimes that expose a compatible chat-completions API.

Security defaults:

- `ALLOW_EXTERNAL_AI` defaults to false. Set `ALLOW_EXTERNAL_AI=true` to allow
  outbound provider calls; otherwise AI features fail closed with an explicit
  policy error.
- `AI_PROVIDER_ALLOWLIST` can restrict providers; the built-in allowlist is
  `gemini` and `openai_compatible`.
- Provider errors and timeouts are returned/displayed as failures. Do not
  substitute cached, fabricated, or local heuristic output and present it as
  provider output.

Database behavior:

- All AI features read from the deployment's direct PostgreSQL connection. There
  is no Supabase REST/HTTPS fallback and no port 6543-to-443 fallback. If the
  database is unavailable, the request fails with an error; it does not switch
  data access modes.
- Do not describe the provider as Gemini-only, and do not enable AI by setting
  a key alone: `ALLOW_EXTERNAL_AI=true` is also required.

Configuration details are in [CONFIG_REFERENCE.md](CONFIG_REFERENCE.md) and
[DEPLOYMENT.md](../DEPLOYMENT.md). An administrator can check provider
configuration in **Admin -> AI/PDF Health** and run a live probe there.

## 9. Current limits and non-features

The current build does not guarantee:

- citation-numbered outputs in every response;
- autonomous retraining from user edits;
- automatic execution of proposed Initiatives;
- persistence of report AI summaries;
- an AI analysis panel on Objectives;
- any AI progress application, preview, or rollback control.

AI remains an assistive analysis and coaching layer. If the provider is not
configured or is unavailable, the product's manual OKR workflows remain the
source of truth.
