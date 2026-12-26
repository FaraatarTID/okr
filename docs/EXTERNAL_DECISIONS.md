# External Decision Sign-Off Register

Documentation HQ: [README](../README.md)

Status: OPEN — all decisions and external evidence pending (2026-12-26)
Authority: [ADR-002](<ADR-002-pilot-validation-gates-engineering.md>) and
[REMAINING_ENGINEERING_PLAN.md](<REMAINING_ENGINEERING_PLAN.md>)

This register tracks the external decisions that block provider-backed
operations and real-data use. Engineering cannot close an item by writing code.
An item is closed only when the sign-off log below has a named accountable
owner, a date, and a linked approval or sanitized evidence record.

Do not replace `UNASSIGNED` or `TBD` with an assumed name or target date. A
placeholder is honest; an invented owner or date is not.

## Open decisions

| ID | Decision or external evidence | Status | Accountable owner | Target date |
|---|---|---|---|---|
| X1 | Provider-backed backup and restore | OPEN | UNASSIGNED | TBD |
| X2 | Measured RPO/RTO from an isolated provider restore drill | OPEN — blocked by X1 | UNASSIGNED | TBD |
| X3 | Live paired rollback rehearsal on the provider environment | OPEN | UNASSIGNED | TBD |
| X4 | Named operations owner | OPEN | UNASSIGNED | TBD |
| X5 | Explicit real-data approval | OPEN — `real_data_approval` is `false` | UNASSIGNED | TBD |

## What closes each item

### X1 — Provider-backed backup and restore

- Select the provider and confirm its database backup/restore contract.
- Run an isolated restore into a non-production target.
- Record provider-issued backup and restore identifiers, integrity/checksum
  results, and cleanup evidence in the sanitized evidence contract.
- Update [phase-1-entry-evidence.md](saas/phase-1-entry-evidence.md) and
  [release-signoff.md](saas/release-signoff.md) with real sanitized evidence;
  do not copy placeholder values.

Use [provider-evidence-checklist.md](saas/provider-evidence-checklist.md) and
[hamravesh-backup-onboarding.md](saas/hamravesh-backup-onboarding.md) for the
capture procedure.

### X2 — Measured RPO/RTO

- Depends on X1.
- Execute the isolated restore drill and record measured RPO and RTO from
  provider and operator timestamps.
- The measured values must be consistent with the declared targets and
  reflected in the same release evidence bundle.

### X3 — Live paired rollback rehearsal

- Run a deployment and rollback rehearsal on the provider topology with two
  immutable release artifacts.
- Record the last-known-good and candidate release identities, rollback result,
  elapsed seconds, and health checks before and after rollback.
- This requires X4 so a named operator is accountable for the action.

### X4 — Named operations owner

- Appoint a named person accountable for platform/operations decisions.
- Replace every `UNASSIGNED` operations-owner field with that name in the phase
  evidence and release signoff documents.
- This is an accountability decision; it is not satisfied by an alias, team
  name, or a future intention.

### X5 — Explicit real-data approval

- Record an explicit approval (or rejection) for using real customer data,
  naming the approver, scope, date, and any conditions.
- Until then, pilots and tests use synthetic or demo data and mark the data
  mode in their evidence record.
- Approval cannot be inferred from a pilot starting or from passing repository
  checks.

## Sign-off log

Add one row per closed item. All five items require all columns.

| ID | Owner name | Date | Approval or sanitized evidence link | Reviewed by |
|---|---|---|---|---|
| | | | | |

## Effect while open

- The [ADR-002](<ADR-002-pilot-validation-gates-engineering.md>) freeze remains
  in effect: no provider integration, measured RPO/RTO tooling, production
  rollback rehearsal, operations automation, or real-data pilot work is
  authorized by engineering alone.
- The repository evidence gate (`just saas-evidence` runs
  `scripts/check_saas_phase1_evidence.py`) is expected to fail closed while
  these values remain `UNSELECTED`, `UNASSIGNED`, or false.
- A pilot evidence record can still be completed with synthetic/demo data, but
  it must not claim real-data approval until X5 is closed.
- Closing these items does not by itself reopen general engineering; the pilot
  evidence gate in ADR-002 still applies.

## Maintenance

Review this register whenever a pilot evidence record is completed or an
external decision changes. Update the authoritative release evidence files
first, then this register, then the engineering plan. Never record credentials,
connection strings, customer data, or raw backups here.
