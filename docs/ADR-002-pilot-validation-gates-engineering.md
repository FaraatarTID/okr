# ADR-002: Pilot Validation Gates Further Engineering

Documentation HQ: [README](../README.md)

Status: Accepted
Date: 2026-12-26
Owners: Product, Engineering
Supersedes: none; complements [ADR-001](<ADR-001-multitenant-data-access-boundary.md>)

## Context

The repository already carries substantial operational and verification surface:
as of this decision it has 12 tracked GitHub Actions workflows, 79 scripts under
`scripts/` (about 16,000 lines), and a roughly 100 KB authoritative engineering
plan. The multi-tenant fleet tooling was already retired on 2026-12-20 (see
[SOLO_MAINTAINER_SIMPLIFICATION.md](<architecture/SOLO_MAINTAINER_SIMPLIFICATION.md>)),
but the remaining evidence, release, rollback, topology, and refactoring work
still consumes most of the engineering attention a small team has.

The engineering plan records that its remaining hard blockers are external:
provider-backed backup, measured RPO/RTO, a live paired rollback rehearsal, a
named operations owner, and explicit real-data approval. None of those can be
closed by writing code. At the same time, the repository contains no completed
record of a real pilot team using the product and shaping priorities; the only
pilot material is guidance and survey templates.

Continuing to expand automation, evidence machinery, and refactors would make
the system more describable without testing whether anyone will use it. It also
lets the team avoid the actual gating decisions: recruit a pilot, name an
operations owner, choose a provider, and approve or reject real-data use.

## Decision

Pilot validation is the gating workstream for all further engineering. A
completed **pilot evidence record**, produced from
[OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md](<templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md>)
and listed in [docs/pilots/README.md](<pilots/README.md>), is required before
non-critical engineering work resumes.

### Frozen by default

Unless one of the exceptions below applies, the team does not start:

- net-new fleet, provisioning, rollout, or migration automation;
- new or expanded evidence verifiers, probes, snapshots, or runbook tooling;
- new reliability, observability, or release-automation features beyond fixes
  to the active release chain;
- non-critical refactors, including further hotspot splits carried in the
  engineering plan;
- growth of governance or planning documents beyond corrections required by
  this gate.

### Not frozen

- Security and correctness fixes in the active release chain.
- Emergency rollback and recovery procedures.
- Defects that directly block a named pilot team, recorded in that pilot's
  evidence record.
- Work required to obtain the external decisions themselves (for example a
  short sign-off checklist, owner appointment, or provider selection brief).
  Building the provider integration or measured RPO/RTO machinery remains
  frozen until those decisions exist.

### Gate to reopen engineering

Engineering reopens when both conditions hold:

1. A completed pilot evidence record exists for a named team and cycle, with
   every pre-registered criterion scored and linked evidence attached.
2. The record's decision section states the outcome (`continue`, `expand`,
   `revise`, or `stop`) with a rationale and owner.

The reopened scope is limited to work the record identifies as required for
that decision. If the decision is `stop` or `revise`, engineering does not
resume general roadmap work; the product posture is reconsidered instead.

### External blockers are owned decisions

The blockers tracked in [EXTERNAL_DECISIONS.md](<EXTERNAL_DECISIONS.md>) and
Workstream E of [REMAINING_ENGINEERING_PLAN.md](<REMAINING_ENGINEERING_PLAN.md>)
must each have a named accountable owner and a dated status before related
implementation work begins. Until a provider is selected and approved, provider-backed backup
and measured RPO/RTO stay out of engineering scope. Until an operations owner
and real-data approval are recorded, production rollback, real-data pilots, and
operations automation stay out of engineering scope. No code closes a missing
owner or approval.

### Exceptions

An exception requires a short written request (in the pull request or issue
description) that names: the relevant exception above, the defect or pilot
blocker it addresses, the owner, and the ongoing maintenance cost. The repo
owner records approval in the change. Structural exceptions require a new ADR
that amends or supersedes this one.

## Consequences

Positive:

- Team capacity goes to recruitment, pilot delivery, and the few decisions
  only humans can make.
- Every automation proposal must show which pilot evidence or active-path
  defect requires it.
- Priorities in the plan can be traced to named pilot feedback instead of
  reviewer inference.

Negative and accepted:

- Some validated engineering items will sit deferred, and documentation may
  describe less than the system could support.
- A pilot may surface a need that requires reopening automation under an
  exception; that is slower than pre-building it, and is the intended tradeoff.

## Review

This decision is reviewed when the first pilot evidence record is completed.
If no completed record exists by 2027-03-31, the freeze remains in effect and
leadership explicitly decides whether to narrow the product, continue seeking
pilots, or stop. The default is not to resume automation work.
