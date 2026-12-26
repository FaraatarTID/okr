Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

# Operations Readiness: Retention, Partitioning, Backup, and Restore Drills

## Scope

This guide defines the bounded retention, growth-control, and non-production
restore controls that the codebase implements. These controls are the
operator-side complement to provider backup and restore evidence; they do not
by themselves satisfy the production recovery gate.

`OPS-01` is a historical closure item from the pre-SaaS architecture work
recorded in [architecture-status.md](architecture-status.md). Production
onboarding remains gated by [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md) and
[ADR-002](ADR-002-pilot-validation-gates-engineering.md). The open requirement
is a provider-supported, independently verified backup and isolated restore
with measured RPO/RTO, a named operations owner, and explicit real-data
approval. The provider backup/restore evidence contract is in
[migration-rollback-runbook.md](migration-rollback-runbook.md).

## Retention and Table-Growth Control Policy

For production-shaped PostgreSQL environments:

- `async_job`:
  - Terminal rows are retained for `OKR_BACKEND_JOB_RETENTION_DAYS` (default
    `14`).
  - The worker prunes on `OKR_BACKEND_JOB_PRUNE_INTERVAL_SECONDS` (default
    `300`).
  - `OKR_BACKEND_JOB_PRUNE_BATCH_SIZE` (default `200`) bounds each prune pass.
- `audit_event`:
  - Rows are retained for `OKR_BACKEND_AUDIT_RETENTION_DAYS` (default `365`).
  - The worker prunes on the same interval as job pruning.
- Pruning runs in the worker with database access and emits
  `worker_prune_async_jobs` / `worker_prune_audit_events` events. Failures are
  logged as `worker_prune_failed`.
- The runtime job statuses are `PENDING`, `RUNNING`, `SUCCEEDED`, `FAILED`, and
  `CANCELLED`. `dead_jobs` in the API `/healthz` payload counts `FAILED`
  terminal jobs.
- Operators must monitor table growth, prune cadence, and dead-job counts.
  Retention removes old operational records; it does not replace database
  backup or audit-record obligations defined by the organisation's policy.

## Partitioning Strategy for Growth-Risk Tables

The current implementation keeps `async_job` and `audit_event` as ordinary
PostgreSQL tables and supports bounded growth through indexes and retention:

- `async_job`: status/created and status/finished indexes support queue scans
  and pruning. The baseline schema carries `ix_async_job_status_created`.
- `audit_event`: actor/created and timestamp indexes support audit queries and
  retention scans. The baseline schema carries `ix_audit_event_actor_created`.
- No table partitioning is implemented. Partitioning is a candidate future
  migration only after measured growth shows that indexes plus retention do not
  meet the environment's query and maintenance needs.

A future partitioning migration would need a migration playbook, backfill and
cutover evidence, and a rollback/restore plan. It is not authorized merely
because this guide names it; engineering work remains gated by
[ADR-002](ADR-002-pilot-validation-gates-engineering.md). Do not create
partitions ad hoc in production.

Current local readiness checks verify the retention path, worker wiring, and
growth-index contract. They do not prove production query performance.

## Backup and Restore Control Surface

### Provider-managed backup is the production control

The supported production recovery mechanism is a backup taken and restored
through the selected PostgreSQL provider. The provider must support an isolated
restore target and emit backup/restore identities, status, timestamps, and
integrity evidence. Hamravesh-specific onboarding steps and the evidence schema
are in
[hamravesh-backup-onboarding.md](saas/hamravesh-backup-onboarding.md). Provider
selection remains open in [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md).

The repository no longer includes an automated production backup/restore fleet
or a provider backup adapter. Local adapters and synthetic release fixtures
were retired on 2026-12-20 and are not production evidence.

### Administrative export and restore helpers

`GET /v1/admin/db-backup` and `POST /v1/admin/db-restore` are application
administrative helpers for controlled, non-production diagnosis. They are not a
substitute for provider backups.

- Both endpoints require service access and an admin actor. The BFF additionally
  requires a valid session and CSRF pair for the protected route.
- **Direct restore is always blocked in production runtime**, regardless of the
  feature flag. In a non-production drill it additionally requires
  `OKR_ENABLE_DIRECT_DB_RESTORE=true`.
- The payload must use `BACKUP_FORMAT_VERSION` (`okr-db-backup/v1`). A version
  mismatch is rejected.
- The effective restore size bound is 50 MB on the restore route: the BFF
  applies 50 MB only to `POST /api/backend/v1/admin/db-restore` (and 1 MiB to
  other routes), and the backend's streaming `RouteBodyLimitMiddleware`
  enforces the same 50 MB ceiling. The example Nginx configuration keeps the
  default `client_max_body_size` of 1 MB; raise it only for the restore location
  if a controlled drill needs a larger artifact.
- Restore attempts write a `restore_attempt` audit event with the format and
  bounded table metadata. Backups and restores can contain sensitive data;
  store artifacts encrypted and access-controlled, and never commit them.
- Restrict access to the backup route in production too. It is a data-export
  capability even though it is not a recovery policy.

## Restore Drill Procedure (Non-Production)

Run this procedure only against a disposable environment and non-customer data.
A local unit fixture is not a production restore drill.

1. Confirm the source is the intended non-production environment and record its
   release identity and database revision.
2. Take a provider-supported backup, or for a local disposable environment use
   `GET /v1/admin/db-backup` with an admin actor. Record the artifact identity
   and checksum outside the repository.
3. Create a separate restore target with production access disabled. Restore
   the artifact there using the provider mechanism, or in a non-production
   environment with `OKR_ENABLE_DIRECT_DB_RESTORE=true` use
   `POST /v1/admin/db-restore`. Never restore into the live source database.
4. Verify that application health (`/healthz`), the schema/revision guard, and
   representative synthetic reads work against the restored target.
5. Inject a negative case (for example, an unsupported format version or a
   malformed artifact) and confirm it is rejected.
6. Record row-count or fixture checks for `async_job` and `audit_event`, the
   restore start/end timestamps, and any failure. Delete the restore target only
   after preserving sanitized evidence.

Completion evidence expected:

- `scripts/verify_ops01_readiness.py` passes in the repository check.
- The focused tests pass, including the local SQLite fixture test for the
  import/export guard.
- For a real non-production drill, retain database revision, target identity,
  restore output, smoke results, and measured elapsed time. Measure RPO/RTO
  from provider or operator timestamps and treat the result as evidence for the
  gate in [migration-rollback-runbook.md](migration-rollback-runbook.md), not
  as automatic production approval.
- A production restore requires the provider-supported evidence, named
  platform/operations owner, and explicit real-data approval; `OPS-01` local
  evidence is necessary but not sufficient.

## Retention and Recovery Evidence Checklist

- The worker emits `worker_prune_async_jobs` and `worker_prune_audit_events`;
  pruning failures are visible in logs.
- Restore attempts emit a `restore_attempt` audit event with format and bounded
  metadata.
- The growth-index contract is present in the baseline schema and checked by
  `scripts/verify_ops01_readiness.py`.
- Direct restore is unavailable in production runtime and requires
  `OKR_ENABLE_DIRECT_DB_RESTORE=true` outside production.
- A named platform/operations owner and provider-supported backup/restore
  evidence are recorded for any production claim; until then the production
  recovery gate remains fail-closed.
