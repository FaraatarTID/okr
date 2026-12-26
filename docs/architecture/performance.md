# Performance Baselines and Diagnostics

Documentation HQ: [README](../../README.md)

Lifecycle: Reference | Owner: Platform Engineering | Last reviewed: 2026-12-26

This document describes the performance evidence tools and contracts that exist
in this repository. It is not a claim that production performance is currently
measured or approved.

## Current status

- There is no current, approved production performance baseline in this
  repository. The validated local timings from 2026-09-02 were captured in the
  retired `supabase_api` transport mode and are not a baseline for the supported
  direct-PostgreSQL runtime. Earlier raw measurements remain in git history and
  must not be presented as current proof.
- Performance optimization is not reopened merely by this document. Per
  [ADR-002](../ADR-002-pilot-validation-gates-engineering.md), non-critical
  engineering is frozen until a completed pilot evidence record exists.
- Current SLO thresholds are defined by `scripts/slo_probe.py` and its contract
  tests, not by older SQLite microbenchmarks.

The repository-side performance guarantees are:

- bounded query budgets for selected read paths;
- request `Server-Timing` attribution across backend and BFF;
- revision-conditional Atlas snapshots and paused background polling when the
  page is hidden;
- a deterministic page-load trace attribution tool;
- an authenticated browser navigation probe for a protected pre-release stack.

These checks do not replace provider-backed pre-release evidence or an approved
production baseline.

## Authenticated SLO probe

Use `scripts/slo_probe.py` for an authenticated end-to-end check of a ready
stack. Pass credentials through an environment variable:

```bash
export SLO_PROBE_PASSWORD='<from-protected-runtime-config>'

python scripts/slo_probe.py \
  --base-url https://your-okr.example \
  --username slo-probe \
  --password-env SLO_PROBE_PASSWORD
```

Do not pass or commit literal passwords. The probe checks:

| Check | Current threshold/behavior |
| --- | --- |
| Login p95 | 3.0 s over 10 attempts |
| Read/query p95 | 1.5 s over 10 reads (`krs.by_cycle`) |
| Mutation error rate | ≤ 2% over 10 weekly-plan upserts |
| Job queue lag | ≤ 60 s, measured with one `pdf.weekly` marker |
| Atlas snapshot latency | median ≤ 1.0 s over 6 calls, with at least half successful |

The probe reports failures rather than substituting a local fallback. It uses
the same BFF/web public boundary as a browser. Its output is synthetic-account
evidence unless the runbook and owners explicitly declare otherwise.

Related tooling:

- `scripts/seed_performance_fixture.py --confirm-disposable` seeds a disposable
  database only; it is additive and never updates or resets existing rows. Use
  it only on a disposable fixture.
- `tests/test_slo_probe_contracts.py` and `tests/test_slo_probe_output.py` pin
  probe behavior and output contracts.

## Read-query budgets

Selected high-traffic read paths have query-count budget tests named
`tests/test_performance_hotpaths.py`, `tests/test_read_path_budget.py`, and
`tests/test_read_path_budget_postgres.py`. The Postgres-specific budget is wired
to CI checks named by `tests/test_t32_postgres_budget_ci_wiring.py` and
`tests/test_t35_pgbouncer_budget_ci_wiring.py`.

A query budget test is a repository regression guard, not an end-to-end latency
measurement. Run them with the rest of the relevant test suite before changing
hot-path queries, rollup computation, or hydration behavior. Do not invent new
"measured" timings or loosen a budget without a recorded decision.

## Request timing attribution

Backend read responses can emit a safe `Server-Timing` header with `app;dur`
and `data;dur`; the BFF preserves those values and adds `bff-upstream;dur` for
its backend hop. The header contains durations only; it must not include
payloads, query text, credentials, actor names, or identifiers.

This separates backend/data time from total BFF time in a browser waterfall
without asserting that a latency target was met.

## Atlas loading behavior

The current SPA/backend design includes:

- set-based hierarchy reads instead of ORM lazy-load traversal;
- consolidated read queries for Check-In (`ritual.snapshot`) rather than one
  experiment request per Key Result;
- parallel independent bootstrap reads and no artificial initial snapshot wait;
- raw AI analysis loaded only where that analysis is displayed; other views use
  derived fields;
- canonical-only snapshot responses by default, with legacy mirrors opt-in;
- revision-conditional polling: unchanged polls return a lightweight
  `{revision, unchanged: true}` response;
- polling pauses while the page is hidden and resumes with an immediate poll.

Any further optimization needs correlated browser and backend evidence. Do not
make query, index, or pooling changes from a microbenchmark alone.

## Deterministic page-load trace contract

Use `scripts/diagnose_page_load.py` on JSON containing `total_duration_ms` and
non-overlapping `browser`, `bff`, `backend`, and `database` spans. It computes
accounted time, labels the remainder `unattributed`, and identifies the first
layer to investigate. It does not infer query, pooling, serialization, or
rendering causes.

Checked-in fixture and command:

```bash
python scripts/diagnose_page_load.py tests/fixtures/page_load_trace.json
```

Replace the fixture with sanitized measurements from a browser waterfall and
correlated service logs for a real incident. The behavior is pinned by
`tests/test_page_load_diagnostics.py`.

## Authenticated browser navigation probe

`scripts.probe_frontend_budget` is the authenticated browser probe for the
`/dashboard` and `/daily` shell. It:

1. checks the web login page and BFF health proxy;
2. signs in with credentials read from environment variables;
3. renders `/dashboard` and `/daily` in the same browser document and performs
   alternating client-side navigations;
4. records request sequences, statuses, durations, and safe `app`, `data`, and
   `bff-upstream` `Server-Timing` values;
5. verifies same-document navigation (a document request or changed
   `performance.timeOrigin` fails);
6. emits an `unscored` JSON report with raw samples and p50/p95 summaries.

Example:

```bash
python -m scripts.probe_frontend_budget \
  --base-url "$WEB_URL" \
  --username-env PRERELEASE_SMOKE_USERNAME \
  --password-env PRERELEASE_SMOKE_PASSWORD \
  --build-id "$WEB_BUILD_ID" \
  --commit-sha "$GITHUB_SHA" \
  --data-access-mode "$DATA_ACCESS_MODE" \
  --output frontend-performance.json
```

Credentials are environment-driven and are not included in the report. Query
strings and unrecognized paths are omitted or rejected; recognized dynamic
identifiers are redacted to `{id}`. The probe fails on missing credentials,
unready endpoints, failed authentication or rendering, unsuccessful recognized
same-origin requests, missing lower-layer timings, or an invalid report. It
applies no timing threshold by itself.

Run it only against an approved, ready pre-release stack. Its artifact is
release evidence, not a provider-independent baseline, and it does not close or
approve a release gate on its own. The contract is covered by
`tests/test_frontend_budget_probe.py` and
`tests/test_prerelease_workflow_contract.py`.

## What to capture for a real incident

Correlate at least:

1. browser waterfall, rendering, and hydration time;
2. BFF request duration and `bff-upstream` duration;
3. backend app/serialization timing and query count;
4. database connection acquisition and statement duration;
5. response payload size and revision-conditional polling behavior.

Use synthetic or approved sanitized data. Never attach secrets, production
passwords, or unredacted personal data to a performance artifact.

## Evidence boundaries

- Query-budget tests prove query-count contracts, not user-visible latency.
- The SLO probe proves what its synthetic account and configured stack observed;
  it does not prove broad production performance.
- The browser probe measures a warmed navigation path and reports `unscored`;
  it is not a threshold gate.
- Provider/database capacity, backup/restore time, and pre-release deployment
  performance remain external evidence. See
  [OPS_READINESS_AND_RECOVERY_GUIDE.md](../OPS_READINESS_AND_RECOVERY_GUIDE.md)
  and [OBSERVABILITY_AND_RUNBOOKS.md](../OBSERVABILITY_AND_RUNBOOKS.md).
