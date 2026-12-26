# Operations Observability Stack and Incident Runbooks

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

This document defines the operational signals, alert conditions, and incident
runbooks for the supported runtime: `spa-web`, `spa-bff`, `backend-api`,
`backend-worker`, and PostgreSQL. It is the source of truth for what to watch
and how to respond.

Related runbooks and operations docs:

- [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- [DEPLOYMENT_OPERATIONS_GUIDE.md](DEPLOYMENT_OPERATIONS_GUIDE.md)
- [DEPLOYMENT.md](../DEPLOYMENT.md)
- [OPS_READINESS_AND_RECOVERY_GUIDE.md](OPS_READINESS_AND_RECOVERY_GUIDE.md)

## Scope and implementation status

- Signals covered: API health, BFF boundary health, worker/job health,
  database/migration health, authentication/rate limits, and audit integrity.
- Runtime components: `backend-api`, `backend-worker`, `spa-bff`, `spa-web`,
  PostgreSQL, and the deployment orchestrator/reverse proxy.
- **No dashboard, log shipping, or Prometheus/Grafana stack is bundled with
  this repository.** The signal definitions below are the required contract for
  the monitoring system selected by the environment owner. They are not a claim
  that a particular provider dashboard already exists.
- What the application exposes today:
  - `backend-api` `GET /healthz` returns `status`, `data_access_mode`,
    `configured_mode`, and `dead_jobs`.
  - `backend-api` `GET /v1/admin/observability/metrics`, behind service access
    and an admin actor, returns the in-process metrics snapshot: route counters,
    status groups, latency percentiles, provider counters, and worker
    counters. The snapshot is per process and is reset on restart; it is not an
    aggregate across replicas.
  - `backend-api` admin diagnostics include `/v1/admin/ai-health` and
    `/v1/admin/pdf-health`.
  - `spa-bff` `GET /healthz` returns `{status: "ok", service: "spa-bff"}`.
    The BFF propagates request identifiers to the backend and does not expose a
    metrics endpoint.
  - `backend-worker` reports health through its healthcheck command and worker
    metrics; the Compose worker healthcheck is `python -m
    backend_app.worker_healthcheck`.
  - Structured backend logs carry `request_id` and `correlation_id` fields, and
    responses include `X-Request-ID`. Use them to join BFF, API, worker, and
    audit records.
- Product analytics and OKR audit data are in PostgreSQL. Do not treat an
  in-memory snapshot as an audit record.

Operators must forward these signals to their chosen observability system and
retain them according to the environment's policy. The required dashboards
below are logical dashboard specifications, not shipped screens.

## Dashboard definitions (required set)

### 1) API Service Health Dashboard

- **Service:** `backend-api`
- **Required widgets:**
  - `/healthz` success rate and latency, and `dead_jobs`.
  - Request volume by method and route.
  - HTTP status distribution (`2xx`, `4xx`, `5xx`) for read and mutation
    routes, excluding or clearly separating authentication noise.
  - Route latency p50/p95, using
    `/v1/admin/observability/metrics` or request logs until an external metrics
    pipeline is configured.
  - Error envelope rate and request/correlation ID presence.
  - Process uptime and restart count.
- **Owner:** Backend engineering.

### 2) BFF Boundary Dashboard

- **Service:** `spa-bff`
- **Required widgets:**
  - `/healthz` success rate.
  - `/session/login`, `/session/logout`, and `/session/me` success/error rates.
  - `/api/backend/*` proxy success rate, status class, and latency.
  - Backend authentication/signature failures and upstream timeouts.
  - Session/CSRF rejection counts and rate-limiter `429` counts.
  - Process restart count.
- **Owner:** Platform/API team.

### 3) Worker Health and Queue Dashboard

- **Service:** `backend-worker`
- **Required widgets:**
  - Job counts by status: `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`,
    `CANCELLED`.
  - Queue depth and age of the oldest `PENDING` job.
  - Age of the oldest `RUNNING` job.
  - Retry and terminal-failure trend, including `dead_jobs` from the API
    `/healthz` payload.
  - Worker heartbeat freshness and failed pruning events.
  - Job kind/max-attempts distribution only if it helps distinguish systemic
    failures from one poisoned payload.
- **Owner:** Platform/infrastructure.

### 4) Data Layer and Migration Dashboard

- **Service:** PostgreSQL, including a managed provider equivalent
- **Required widgets:**
  - Database availability and connection errors from API/worker logs.
  - Active connections, connection age, pool exhaustion, and long-running
    transactions or locks.
  - Current Alembic revision and expected head for the deployed release.
  - Slow query/read-path trend for critical read kinds and job polling.
  - Database storage growth, backup status, and restore-test status owned by
    the provider/operations owner.
- **Owner:** Platform/data team.

### 5) Auth and Security Control Dashboard

- **Service:** `backend-api` and `spa-bff`
- **Required widgets:**
  - Login failures, lockouts, and throttle activations by bounded user/IP
    bucket.
  - Service-token/signature rejection counts.
  - Session revocation, session-store unavailable, and CSRF rejection counts.
  - External AI policy blocks and provider failures.
  - No secret values or credentials in labels or logs.
- **Owner:** Security.

### 6) Audit and User-impact Dashboard

- **Service:** `backend-api`
- **Required widgets:**
  - Audit-event rate by action and result, including `restore_attempt` and
    administrative actions.
  - Failed mutation trend by route and actor scope.
  - Worker pruning activity for `async_job` and `audit_event`.
  - User-impact indicators such as failed login bursts or failed writes.
- **Owner:** Operations/SRE.

## Alert rules

The thresholds below are starting points. The named environment owner must
calibrate them against the deployed load and record the chosen thresholds.

### API and BFF reliability

1. **API 5xx surge**
   - Condition: more than 20 `5xx` responses in 5 minutes or an error ratio above
     5% for a sustained window.
   - Severity: P1.
   - Action: escalate to on-call; inspect error envelopes, dependency health,
     and recent releases.

2. **BFF upstream error surge**
   - Condition: repeated `502`/`504` responses or more than 10 upstream failures
     to `backend-api` in 5 minutes.
   - Severity: P1.
   - Action: verify backend health, private network connectivity, service token,
     signing secret/key ID, and CSRF/session behavior.

3. **Login failure spike**
   - Condition: a sustained login failure or lockout spike for a user or IP
     bucket.
   - Severity: P2.
   - Action: check credential stuffing, throttling state, and identity provider
     status; avoid locking out legitimate administrators.

### Worker and queue safety

4. **Worker no-heartbeat**
   - Condition: worker heartbeat unavailable while runnable jobs exist.
   - Severity: P1.
   - Action: inspect the worker process/container, job error channel, and
     database connectivity; restart only after capturing evidence.

5. **Stale RUNNING jobs**
   - Condition: any `RUNNING` job older than the job's legitimate maximum runtime
     or 30 minutes.
   - Severity: P1.
   - Action: inspect exception logs, cancel or requeue only after classifying the
     failure, and check for a poisoned payload.

6. **Retry/dead-job saturation**
   - Condition: sustained `FAILED` job growth or `dead_jobs` above the
     calibrated threshold.
   - Severity: P2.
   - Action: stop high-volume producers, classify failures, fix the cause, and
     requeue retryable jobs with throttling.

### DB and migration integrity

7. **Migration drift**
   - Condition: runtime Alembic revision differs from the release's expected
     head, or startup reports a schema-guard failure.
   - Severity: P1.
   - Action: hold rollout, check `alembic current`/`alembic history`, and use
     the migration rollback decision path. Do not stamp a database to hide a
     mismatch.

8. **Database saturation**
   - Condition: connection/pool utilization above 85% with rising wait times, or
     sustained lock wait/long-running transactions.
   - Severity: P1.
   - Action: reduce burst traffic, inspect long locks and pool settings, and
     scale only within the supported topology.

## Incident runbooks

### A) Migration rollback (P1/P2)

1. Stop new deployments and freeze schema-changing work.
2. Confirm the current database revision and the last known-good application
   image/digest. Do not assume a downgrade is safe.
3. Notify affected teams and assess the user and data impact.
4. Choose the controlled direction:
   - **Forward fix** when a compatible migration or application fix restores
     service without losing data.
   - **Backup restore** when a migration/application defect cannot be safely
     rolled back; use the provider-supported backup and restore process.
5. Follow [migration-rollback-runbook.md](migration-rollback-runbook.md). Capture
   the migration revision before and after, commands, timestamps, and the
   evidence required by the release gate.
6. Validate `/healthz`, schema revision, and an authenticated read/write smoke
   check before restoring normal traffic.
7. Record the incident and update the recovery evidence if necessary.

Alembic downgrades against production are not routine. The release rollback
boundary is an immutable previous application image plus a schema compatible
with it. Provider-backed backups and measured restore evidence are still
required before real customer data; see
[EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md).

### B) Credential rotation (P1/P2)

1. Identify the credential family: service token, BFF session secret, signing
   secret, database password, PDFShift key, external AI key, or provider
   credentials. Treat a suspected leak as an incident.
2. Notify the incident owner, security, and the operations owner.
3. Rotate at the source of truth, then update API and worker, then the BFF (or
   dependent clients), using an overlap window where the protocol supports it.
4. For signing-secret rotation, follow the steps in
   [DEPLOYMENT.md](../DEPLOYMENT.md): put the new key in the backend and old key
   in `OKR_BACKEND_SIGNING_SECRET_PREVIOUS`, cut the BFF over, verify, then
   retire the previous key. Keep the key ID and token/signing secrets distinct.
5. Verify one authenticated read and one authenticated write after every stage.
6. Revoke affected sessions or old credentials where supported, purge them from
   the secret store, and record the time and result. Do not leave the old value
   in a running process, Git history, or an evidence file.

### C) Worker dead-letter/retry recovery (P2/P1)

1. Freeze high-volume producers if retry amplification is worsening the queue.
2. Identify failing job kinds and exception families from worker logs and the
   job record. `dead_jobs` in `/healthz` counts `FAILED` terminal jobs.
3. Classify each failure:
   - **Retryable**: transient database/network/provider failure; fix the cause
     before requeueing.
   - **Non-retryable**: malformed payload, unsupported renderer, or permanent
     policy denial; correct or cancel the job; do not loop it.
4. Use the authenticated job APIs or approved operator procedure to retry or
   cancel. Retries reset eligible jobs to `PENDING`; a job marked `CANCELLED`
   is terminal.
5. Verify that the queue drains, the retry rate returns to baseline, and the
   job's audit event records the outcome. Preserve the original failure
   evidence.
6. Re-enable production producers only after new submissions are healthy.

## Operational simulation evidence checklist

- Confirm monitoring coverage includes all required signal groups:
  API, BFF, Worker, Database, Auth, and Audit.
- Runbook checks:
  - Migration rollback and backup restore are documented with decision steps,
    revision checks, and validation steps.
  - Credential rotation documents invalidate/verify steps and the signing-key
    overlap window.
  - Worker retry/recovery documents retry classification and requeue controls.
- Command evidence for audits and drills:
  - Health probes (`/healthz` on API and BFF, database migration status, queue
    depth and `dead_jobs`).
  - Non-production restore drill output and validation.
  - Authenticated smoke checks through `spa-bff` before and after recovery.
- Record the date, environment, release identity, operator, and outcome. Local
  or synthetic evidence does not close the provider backup/restore,
  measured RPO/RTO, or real-data approval gates.

## Service Level Objectives (SLOs)

These are targets for a production-shaped environment, measured against the
browser-facing stack with `python scripts/slo_probe.py`. The probe requires a
synthetic account; use throwaway fixtures, not customer data. A deployment may
set stricter targets, but must not silently loosen these without an owner's
recorded decision.

| # | SLO | Target | Measurement | Breach action |
|---|---|---|---|---|
| SLO-1 | Login p95 latency | ≤ 3.0 s | 10 sequential `POST /api/session/login` requests through `spa-bff`; p95 of durations | Check identity/database latency and BFF/backend health; inspect throttling and session-store errors |
| SLO-2 | Read/query p95 latency | ≤ 1.5 s | 10 authenticated `POST /api/backend/v1/read/query` requests (`kind=krs.by_cycle`) through `spa-bff`; p95 | Inspect request/response timings, database latency and locks, and backend logs |
| SLO-3 | Mutation error rate | ≤ 2% | Errors across 10 weekly-plan upserts through the BFF | Inspect backend logs for 5xx versus 4xx, validation/auth failures, and database connectivity |
| SLO-4 | Job queue lag | ≤ 60 s | Submit a probe `pdf.weekly` job and poll until it leaves `PENDING` | Check worker health, queue state, database connectivity, and `dead_jobs` |
| SLO-5 | Check-in snapshot latency | ≤ 1.0 s warm median | 6 authenticated `ritual.snapshot` reads; median, with at least half successful | Inspect database read timing and backend logs; confirm the active-cycle fixture is valid |

Error-budget policy: two SLO breaches within one week require a named owner and
a remediation record before new feature work is scheduled, unless the
engineering owner or pilot gate records a different priority. The
[ADR-002](ADR-002-pilot-validation-gates-engineering.md) pilot gate may freeze
non-critical engineering work.

The SLO probe measures a live environment only. Local or CI smoke results are
not production capacity evidence. Last reviewed: 2026-12-26.
