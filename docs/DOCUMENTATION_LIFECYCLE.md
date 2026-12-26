Documentation HQ: [README](../README.md)

# Documentation Lifecycle

**This document is the policy reference** for documentation lifecycle categories
and the current registry. The implementation and history record of the control
pass that established this policy is
[documentation-lifecycle-control.md](documentation-lifecycle-control.md).

This registry keeps enterprise documentation discoverable without presenting
historical or compatibility material as current operational guidance.

## Lifecycle categories

| Category | Meaning | Maintenance rule |
| --- | --- | --- |
| Canonical | Current source of truth for a product, architecture, or workflow | Keep linked from Documentation HQ and review when behavior changes |
| Operational | Current deployment, configuration, troubleshooting, observability, or recovery guidance | Record an owner and review date; update before operational changes |
| Compatibility | Retained redirect for existing external or historical links | Do not duplicate guidance; point to the canonical document |
| Historical | Closed plan, decision record, or evidence of completed work | Retain for traceability, but do not describe it as current procedure |
| Template | Reusable governance or rollout artifact | Keep separate from product behavior documentation |

## Current registry

| Area | Category | Canonical entry |
| --- | --- | --- |
| System architecture and code ownership | Canonical | `docs/architecture/ARCHITECTURE.md`, `docs/architecture/CODEBASE_MAP.md` |
| Architecture delivery process | Canonical | `docs/ARCHITECTURE_DELIVERY_SYSTEM.md` |
| Current work, status, and sequence | Canonical | `docs/REMAINING_ENGINEERING_PLAN.md` (authoritative), `docs/WORKING_GUIDE.md` |
| CI gate semantics and enforcement surfaces | Operational | `docs/architecture/ARCHITECTURE.md` (what each gate actually checks), `docs/REMAINING_ENGINEERING_PLAN.md` (item-level evidence) |
| Documentation lifecycle implementation and history | Historical | `docs/documentation-lifecycle-control.md` |
| Pre-SaaS architecture status ledger (separate `P0-00`…`P0-06` namespace) | Historical | `docs/architecture-status.md`; its long retro notes moved to `docs/archive/architecture-status-detail-2026-12-08.md` |
| Detail moved out of the remaining engineering plan | Historical | `docs/archive/engineering-plan-detail-2026-12-08.md` — completed-work narrative quoted from the plan's Sequencing table before it was split out |
| Previous remaining engineering register (2026-12-26 snapshot) | Historical | `docs/archive/remaining-engineering-plan-historical-2026-12-26.md` — detailed workstreams and closed findings before the plan was shortened under ADR-002; not current instructions |
| Phase 0 multi-tenant backlog (superseded by ADR-001) | Historical | `docs/architecture/ARCHITECTURE_BACKLOG.md` |
| Pre-SaaS architecture simplification backlog | Historical | `docs/architecture/PRE_SAAS_ARCHITECTURE_BACKLOG.md` |
| Completed twelve-factor and single-tenant SaaS plans and progress records | Historical | `docs/superpowers/plans/2026-09-02-twelve-factor-compliance-plan.md`, `docs/superpowers/plans/2026-09-02-twelve-factor-hardening-plan.md`, `docs/superpowers/plans/2026-09-01-single-tenant-saas-plan.md`. Their task-level SDD records (briefs, reviews, diffs, progress logs) live under a local `.superpowers/sdd/` directory that is deliberately untracked — process evidence, not source. Paths cited as `.superpowers/sdd/...` elsewhere in these docs name those local records; the decisions they supported are recorded in the plan itself. |
| Enterprise SaaS strategy | Canonical | `docs/architecture/ENTERPRISE_SAAS_ROADMAP.md` |
| OKR vocabulary and writing standard | Canonical | `docs/GLOSSARY.md` — moved out of the README so that setup leads |
| Product design philosophy and the BAU boundary | Canonical | `docs/DESIGN_PHILOSOPHY.md` — moved out of the README for the same reason |
| Deployment and operations | Operational | `DEPLOYMENT.md` — supported model, services, configuration, migration/release, and recovery boundaries; detailed configuration is in `docs/CONFIG_REFERENCE.md` |
| Historical runtime entrypoint contract (P0-02) | Historical | `docs/runtime-entrypoint-contract.md` — process contract history; current runtime is in `docs/architecture/ARCHITECTURE.md` and `DEPLOYMENT.md` |
| Runtime configuration | Operational | `docs/CONFIG_REFERENCE.md` |
| Incident troubleshooting | Operational | `docs/TROUBLESHOOTING.md` |
| Observability and incident response | Operational | `docs/OBSERVABILITY_AND_RUNBOOKS.md` |
| Recovery and retention drills | Operational | `docs/OPS_READINESS_AND_RECOVERY_GUIDE.md` |
| Product and role workflows | Canonical | `docs/USER_GUIDE.md`, `docs/MANAGER_PLAYBOOK.md`, `docs/ADMIN_GUIDE.md` |
| Strategy and rollout governance | Canonical | `docs/OKR_ROLLOUT_GUIDE.md`, `docs/OKR_BAU_BOUNDARY_GUIDE.md` |
| Consolidated deployment redirects | Compatibility | `docs/DEPLOYMENT_OPERATIONS_GUIDE.md`, `docs/DOCKER_COMPOSE.md`, `docs/KUBERNETES.md`, `docs/REVERSE_PROXY.md` |
| Completed implementation record | Historical | `docs/PLAN_PER_MANAGER_ACTIVE_CYCLES.md` |
| Previous reliability strategy | Historical | `docs/archive/ENTERPRISE_RELIABILITY_ROADMAP_2026-08-31.md` |
| Reusable rollout artifacts | Template | `docs/templates/` |
| Pilot evidence records and the engineering gate | Canonical | `docs/pilots/README.md`, `docs/templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md` |
| External decisions for provider, recovery, ownership, and real data | Canonical | `docs/EXTERNAL_DECISIONS.md` |

Compatibility redirects remain only while their links have practical
value. Obsolete alpha or superseded guidance should be removed or moved out of
the current index.


