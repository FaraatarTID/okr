Documentation HQ: [README](../README.md)

Lifecycle: Canonical | Owner: Engineering | Last reviewed: 2026-12-26

# Remaining Engineering Plan

Status: ACTIVE as the current register, with engineering gated by
[ADR-002](ADR-002-pilot-validation-gates-engineering.md)
Scope: open engineering items, their authorization status, and external blockers
Companion: [Working Guide](WORKING_GUIDE.md) (how to start work)

This is the current register for open engineering work and sequencing. It was
rewritten on 2026-12-26 to reflect the ADR-002 freeze and the retirement of the
fleet/provisioning automation. The previous 805-line working register, including
workstreams A–F and their closed findings, is preserved as a historical snapshot
at [remaining-engineering-plan-historical-2026-12-26.md](archive/remaining-engineering-plan-historical-2026-12-26.md).
Historical rows are not a queue of approved work.

The [Enterprise SaaS Roadmap](architecture/ENTERPRISE_SAAS_ROADMAP.md) records
product intent. The [Architecture Status Ledger](architecture-status.md) is a
historical record of the earlier pre-SaaS packages and is not a second current
source of truth.

## Status: pilot validation gate (2026-12-26)

Per [ADR-002](ADR-002-pilot-validation-gates-engineering.md) and the
[pilot evidence record template](templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md),
pilot validation gates further engineering. No completed pilot evidence record
exists in the repository as of this date; the index at
[docs/pilots/](pilots/README.md) is intentionally empty.

- **Frozen unless covered by an ADR-002 exception:** net-new fleet or rollout
  automation, new evidence verifiers/probes/snapshots, new reliability or
  release-automation features, broad refactors, and large new planning
  documents.
- **Still active:** security and correctness fixes on the active release chain,
  emergency rollback, defects that block a named pilot and are recorded in its
  pilot evidence record, factual documentation/contract corrections, and the
  human work to obtain external decisions.
- **External blockers:** provider integration, measured RPO/RTO, live rollback
  rehearsal, real-data use, and operations ownership remain deferred until the
  decisions in [EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md) are closed. All
  five are open with no assigned owner or target date.
- **Reopening:** a completed pilot evidence record with an explicit decision
  (`continue`/`expand`/`revise`/`stop`) is required before broader work resumes,
  and the resumed scope is limited to what that record justifies. Exceptions
  follow ADR-002.

## Known current gaps (context, not authorized work)

These observations are recorded so readers do not mistake missing capability for
a finished feature. None authorizes implementation while ADR-002 is active.

- The current SPA has no lifecycle-state editor for Objectives/Key Results.
  UI-created items default to `DRAFT`; activation requires the supported API or
  administrative path. Do not recommend direct database edits.
- OIDC token verification exists as a module in `spa-bff`, but login is not
  wired end to end. SAML, SCIM, MFA policy, and entitlement enforcement are
  unbuilt.
- The enterprise fleet, control-plane API, provisioning, environment contract,
  backup/restore operations, and operator CLIs were retired on 2026-12-20 and
  are recoverable at tag `archive/enterprise-saas-baseline`. Current environments
  are operated manually. Do not cite the archived modules as present capability.
- Production performance is not currently baseline-approved; the browser-budget
  probe exists but is unscored, and the historical local timings were taken in
  the retired `supabase_api` mode. See
  [performance.md](architecture/performance.md).
- The legacy Kubernetes manifests cover backend API/worker and secrets only;
  there is no complete SPA/BFF Kubernetes deployment in this repository.
- Provider-backed backup/restore, measured RPO/RTO, and a live paired rollback
  rehearsal have no evidence in this repository. See External decisions below.

## External decisions and external evidence

Decision ownership and sign-off live in
[EXTERNAL_DECISIONS.md](EXTERNAL_DECISIONS.md). The five open items are:

| ID | External dependency | Current status |
| --- | --- | --- |
| X1 | Provider-backed backup and restore | OPEN — provider unselected |
| X2 | Measured RPO/RTO from an isolated provider restore drill | OPEN — blocked by X1 |
| X3 | Live paired rollback rehearsal on the provider environment | OPEN — requires named operator |
| X4 | Named platform/operations owner | OPEN — UNASSIGNED |
| X5 | Explicit real-data approval | OPEN — `real_data_approval` is false |

Engineering cannot close these by writing code. `just saas-evidence` runs
`scripts/check_saas_phase1_evidence.py` and is expected to fail closed until the
required evidence, owners, and approval exist. A passing repository check is
still not production evidence. The Phase 1 promotion workflow invokes this gate.

## Historical workstreams (archived, not active)

The archived register contains detailed rows for release/recovery integrity (A),
documentation/governance truth (B), frontend performance/quality (C), identity
and session security (D), provider-gated dependencies (E), and read-path
authorization parity (F), plus their sequencing and verification drills. Many
rows record completed work; some reference code that was later retired.

- Treat the archive as history and confirm current code/tests before relying on
  any row.
- Do not revive retired operator CLIs, control-plane modules, fleet workflows,
  or the `supabase_api` transport from it.
- Do not start an old row unless ADR-002 permits it or it is a still-active
  exception.

The performance carry-forward is documented in
[architecture/performance.md](architecture/performance.md). The old
[ARCHITECTURE_BACKLOG.md](architecture/ARCHITECTURE_BACKLOG.md) remains a
superseded historical proposal; it is not an execution plan.

## Acceptance rules for any authorized work

1. State the ADR-002 basis for the change: active exception category, pilot
   evidence record, or documentation/contract correction.
2. Establish current behavior from source, tests, and runtime evidence rather
   than from the archived register or an old status table.
3. Add or update focused tests and any required contract markers.
4. Do not weaken security checks, session enforcement, release gates, or
   rollback artifacts to make a check pass.
5. Run the repository checks relevant to the change, including
   `python scripts/check_docs_hq_links.py` and
   `python scripts/check_docs_measurements.py` for documentation changes.
6. Do not claim provider, deployment, pilot, or performance evidence without a
   dated, sanitized artifact and the applicable named owner.
7. Record durable decisions in the relevant architecture record, contract, or
   pilot evidence record. Agent working files under `.superpowers/` are not a
   substitute for durable documentation.

## Out of scope while the gate is active

Shared-database multi-tenancy and RLS-based tenancy (ADR-001); fleet/control-
plane rebuilds; new provider automation; billing; self-service provisioning;
regional deployment/data residency; broad `src/` or `backend_app/` renames;
microservice extraction; removing the BFF without a new ADR and security-parity
evidence.
