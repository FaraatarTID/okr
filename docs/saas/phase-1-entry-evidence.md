# SaaS Phase 1 Entry Evidence

Documentation HQ: [README](../../README.md)

**Initial date:** 2026-09-14
**Last reviewed:** 2026-12-26
**Decision:** BLOCKED pending provider evidence and the external decisions in
[EXTERNAL_DECISIONS.md](../EXTERNAL_DECISIONS.md)
**Scope:** Phase 1 production-persistence evidence package and attestation

> **Role note (2026-12-20):** This document is the production release-readiness
> gate for the single-instance promotion path. It is **not** leftover
> multi-tenant fleet scaffolding. `scripts/check_saas_phase1_evidence.py` runs
> it as the mandatory `phase-1-evidence` job in `promote-production.yml` and via
> `just saas-evidence`. The cross-customer fleet workflows and scripts were
> retired on this date; this gate was retained deliberately. See
> [SOLO_MAINTAINER_SIMPLIFICATION.md](../architecture/SOLO_MAINTAINER_SIMPLIFICATION.md).

## Executive disposition

This document records the required evidence shape for the dedicated
single-tenant path. It contains no verified provider evidence, no measured
recovery or rollback timings, no signed attestation, and no named accountable
owner. It does not authorize production persistence or customer-data onboarding.

Every value in the JSON block below is an unfilled placeholder (`UNSET`,
`UNASSIGNED`, `UNSELECTED`, `not_run`, `false`, `null`, or an empty string).
Those placeholders mean "not recorded" or "not run", not "measured". The block is
kept schema-complete so the checker reports the missing facts instead of
failing on a malformed document.

The evidence below is the machine-readable package consumed by the fail-closed
gate in `just saas-evidence` and by the verification contract in
`scripts/check_saas_phase1_evidence.py`.

## Structured evidence

```json
{
  "schema_version": 1,
  "decision": {
    "status": "BLOCKED",
    "owner": "UNASSIGNED"
  },
  "provisioning": {
    "environment_id": "UNSET",
    "customer_id": "UNSET",
    "provisioning_identity": "UNSET",
    "idempotent": false
  },
  "release": {
    "artifacts": [
      {
        "version": "UNSET",
        "digest": "UNSET"
      },
      {
        "version": "UNSET",
        "digest": "UNSET"
      }
    ],
    "release_identity": "UNSET",
    "rollback_result": "not_run",
    "measured_rollback_seconds": null
  },
  "backup": {
    "provider": "UNSELECTED",
    "backup_id": "UNSELECTED",
    "backup_target": "UNSET",
    "verified": false
  },
  "restore": {
    "result": "not_run",
    "target": "",
    "restore_id": "UNSELECTED"
  },
  "rpo_rto": {
    "measured_rpo_seconds": null,
    "measured_rto_seconds": null
  },
  "owners": {
    "decision": "UNASSIGNED",
    "operations": "UNASSIGNED"
  },
  "real_data_approval": false,
  "attestation": {
    "provider": "UNSELECTED",
    "backup_id": "UNSELECTED",
    "restore_id": "UNSELECTED",
    "environment_id": "UNSET",
    "customer_id": "UNSET",
    "backup_target": "UNSET",
    "release_identity": "UNSET",
    "provisioning_identity": "UNSET",
    "artifact_digests": [
      "UNSET",
      "UNSET"
    ],
    "measured_rollback_seconds": null,
    "measured_rpo_seconds": null,
    "measured_rto_seconds": null,
    "decision_owner": "UNASSIGNED",
    "operations_owner": "UNASSIGNED",
    "signature": "UNSET"
  }
}
```

## Evidence summary

- Decision owner: `UNASSIGNED` (no named person recorded)
- Operations owner: `UNASSIGNED` (external decision X4)
- Environment and customer: not recorded (X1 depends on an approved target)
- Provider: unselected
- Backup ID and backup target: unselected / not recorded
- Restore result: `not_run`; restore target and restore ID not recorded
- Release identity: not recorded
- Artifact versions and digests: not recorded
- Rollback result and duration: not run / not measured
- RPO and RTO: not measured (X2)
- Real-data approval: `false` (X5)
- Attestation signature: `UNSET`

The `provisioning` object remains in the schema because the checker requires
it, but cross-customer provisioning automation was retired on 2026-12-20. A
future operator must either record the manual provisioning evidence honestly
or change this contract through a reviewed decision; placeholder values must
not be presented as an idempotent provisioning run.

## Verification note

The attestation is intentionally unset, and the artifact records are not
immutable digest strings yet. Operations must replace this template with
sanitized provider records and sign it through the approved secret-management
process. The schema checks that every required member exists; it is not
evidence that the facts are true.

## Release gate outcome

`just saas-evidence` is expected to fail closed until the provider evidence,
named accountable owners, measured recovery and rollback results, real-data
approval, and signed attestation are present.

This document is a blocked evidence template, not a claim of a live provider
operation or production customer deployment.
