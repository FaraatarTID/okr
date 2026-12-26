# Migration and Rollback Runbook

Documentation HQ: [README](../README.md)

Lifecycle: Operational | Owner: Platform/Operations | Last reviewed: 2026-12-26

This runbook defines the active release boundary and rollback procedure for a
single-tenant OKR environment with a dedicated PostgreSQL database. It covers
application/BFF rollback and database migration recovery. It does not authorize
destructive commands against a live environment.

The former pre-SaaS fleet and local release/backup automation was retired on
2026-12-20. The historical rehearsal record is preserved at
[archive/migration-rollback-pre-saas-rehearsal-2026-09.md](archive/migration-rollback-pre-saas-rehearsal-2026-09.md).
No `ReleaseManager`, `BackupManager`, `RestoreManager`, or local backup adapter
exists in the active tree, and the production persistence onboarding gate below
must be satisfied with provider-supported evidence.

## Current release mechanics

- The deployable artifacts are immutable images for `backend-api`,
  `backend-worker`, `spa-bff`, and `spa-web`, bound to a release manifest and
  commit SHA. `backend-api` and `backend-worker` share the backend image.
- The active path is the GHCR publish and signature-verification workflow,
  prerelease verification, and `promote-production.yml`. Provider-specific
  topology, ingress, backup, and restore configuration remain external
  decisions.
- The release environment must use its dedicated database. Product boundaries
  and configuration requirements are in [DEPLOYMENT.md](../DEPLOYMENT.md) and
  [ADR-001](ADR-001-multitenant-data-access-boundary.md).
- Alembic owns the schema. `backend-api` and `backend-worker` call
  `init_database()` at startup, which applies pending migrations and the schema
  guard; a controlled release should also run `uv run alembic upgrade head`
  explicitly before promotion. Do not rely on several replicas racing at
  startup.
- Read the current migration head from the repository and database; do not copy
  a historical revision from this runbook into a deployment plan.

## Release boundary

1. Record the deployed image digests, Compose/orchestrator revision, Alembic
   revision, and environment profile before promotion.
2. Keep the previous backend, BFF, and web images available for at least one
   release cycle. Promote only explainable, compatible schema changes.
3. Capture backend health (`/healthz`), BFF health (`/healthz`), web
   reachability, and the migration revision before and after promotion.
4. Stop promotion if health, contract, signature, or data-access-mode checks
   fail. Do not repair a failed gate by rebuilding an image or re-tagging a
   mutable image.
5. For a production promotion, use the verified release manifest and the
   production approval path. The workflow must verify staging evidence, image
   signatures, and the release gate before production deployment.

## Application and BFF rollback

Application rollback means redeploying the last known-good immutable image set
and keeping the schema compatible with it. It is not a schema downgrade by
itself.

1. Freeze further promotion and record the failing release identity, current
   digests, and the incident/ticket reference.
2. Select the previous complete release manifest and verify its signatures.
   Never rebuild it.
3. For the managed path, run the production rollback workflow against the
   previous release SHA and manifest run; it re-verifies the manifest and
   signatures before deployment.
4. For a self-hosted Compose environment, set the recorded image references:
   `OKR_RELEASE_BACKEND_IMAGE`, `OKR_RELEASE_BFF_IMAGE`, and
   `OKR_RELEASE_WEB_IMAGE` (or the documented image variables in
   [deploy/docker/docker-compose.yml](../deploy/docker/docker-compose.yml)),
   then recreate the four application services. Pin image digests; do not use
   mutable tags.
5. Validate with the readiness script and service health endpoints, then run a
   read and a write through `spa-bff`:

   ```bash
   python scripts/verify_deploy_readiness.py \
     --compose-file deploy/docker/docker-compose.yml \
     --timeout-seconds 30 --retry-interval 1
   ```

6. Confirm that the previous API/worker pair is running, the BFF session path
   works, and the SPA loads. Preserve failed-container logs and request/
   correlation identifiers for the incident record.
7. If the database schema is not compatible with the previous image, follow the
   database recovery path instead of repeatedly rolling back application code.

## Database migration rollback

1. Freeze promotion and record the current Alembic revision with
   `uv run alembic current` (or the equivalent command in the deployment
   environment) and the last known-good application digests.
2. Confirm the target revision and data-loss impact with the migration owner.
   Confirm whether a forward fix is safer than a downgrade.
3. Take or verify the approved provider backup before any destructive step. The
   backup must be provider-supported and restorable into an isolated target.
4. Run a downgrade only when a reviewed migration explicitly supports it and the
   target revision and compatibility window are approved. Use the backend
   migration environment with the approved credentials; never improvise a
   partial downgrade or stamp a database to hide a mismatch.
5. Restart API and worker, verify the schema guard and `/healthz`, and run
   authenticated read/write smoke checks through the BFF.
6. If downgrade safety is uncertain, restore the approved provider backup
   instead. Provider-backed restore evidence and measured RPO/RTO are required
   before real customer data; direct restore is blocked in production runtime.

## Safety rules

- Never run a downgrade against production without an approved backup and a
  named owner.
- Never treat a healthy process as proof that data compatibility is preserved.
- Never remove the previous image or migration artifact until the release
  boundary expires and rollback evidence is retained.
- Do not use local/synthetic adapters, an empty database, or prose-only claims
  as production recovery evidence.
- Update this runbook and the evidence record after every rehearsal. The
  architecture status ledger (`P0-06`) is historical and is not the active
  recovery gate.

## Production persistence onboarding gate

Before the first real customer record is stored, the release owner must attach
the passing `just saas-evidence` result to this runbook. The evidence bundle
must identify the target environment and customer and must include:

1. A provider-supported backup, provider-issued backup ID, retention policy,
   checksum/integrity verification, and freshness result.
2. An isolated restore from that backup into a registered non-production target,
   a provider-issued restore ID, integrity result, measured restore duration,
   and a cleanup record.
3. Approved RPO/RTO targets and numeric measured recovery results from the
   provider-backed drill.
4. A named platform/operations owner and a named decision owner, with
   authenticated operators recorded for the backup and restore actions.
5. Immutable application release rollback evidence and explicit approval to
   onboard real data.

The gate is fail-closed: local/test adapters, synthetic release fixtures, empty
databases, prose-only claims, or the disposable pre-SaaS risk acceptance are not
production evidence. The current repository has no completed provider evidence
record and the five decisions in [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md)
remain open. This does not change disposable pre-SaaS behavior; it prevents that
environment from being mistaken for a production recovery control.

## Historical record

The pre-SaaS snapshots and local-adapter rehearsal details were archived at
[archive/migration-rollback-pre-saas-rehearsal-2026-09.md](archive/migration-rollback-pre-saas-rehearsal-2026-09.md).
They are retained for traceability only. The current gate is the provider-based
gate above and the pilot gate in
[ADR-002](ADR-002-pilot-validation-gates-engineering.md).
