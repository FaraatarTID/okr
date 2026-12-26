# Pre-SaaS Migration Rollback Rehearsal Record (Historical)

Documentation HQ: [README](../../README.md)

Lifecycle: Historical | Owner: Architecture | Archived: 2026-12-26

This file records the disposition of the pre-SaaS migration/rehearsal material
that was superseded by the current [migration-rollback-runbook.md](../../migration-rollback-runbook.md).

## What was retired

- On 2026-12-20 the multi-tenant fleet, lifecycle CLIs, release orchestrator,
  backup manager, restore manager, and local synthetic backend/restore adapters
  were removed. `ReleaseManager`, `BackupManager`, `RestoreManager`,
  `LocalBackupProvider`, `scripts/deploy_saas_release.py`,
  `scripts/migrate_tenant_databases.py`, and their focused tests do not exist
  in the active tree. They are recoverable from tag
  `archive/enterprise-saas-baseline` and the repository history.
- The former runbook's live rehearsal snapshots (images pinned by local image
  IDs, Alembic head `drop_global_cycle_index`, the local PostgreSQL backup
  restore, and the two synthetic release descriptors) are historical snapshots,
  not current release identities. The current Alembic head must be read from
  the repository and database; image digests must come from an approved release
  manifest.
- The pre-SaaS owner risk acceptance applied only to disposable mock data. It
  does not waive provider-backed backup, isolated restore, measured RPO/RTO,
  rollback rehearsal, a named operations owner, or real-data approval.

## Current authority

Use [migration-rollback-runbook.md](../../migration-rollback-runbook.md) for
the active procedure and the fail-closed production persistence onboarding
gate. Do not use historical adapter records as evidence that the production
gate is complete.
