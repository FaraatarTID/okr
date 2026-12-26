# OKR Lifecycle Guide
Documentation HQ: [README](../README.md)

This guide reflects the lifecycle logic currently implemented in `src/models.py`, `src/domain/lifecycle.py`, and `src/crud.py`.

For enterprise rollout sequencing and change-management guidance, see `docs/OKR_ROLLOUT_GUIDE.md`.

## Semantic Model (Goal, Objective, KR)

- `Goal`: narrative intent, strategic direction, and intended shift (`why + where`).
- `Objective`: cycle-bounded outcome commitment (`what changes`).
- `KR`: atomic measurable proof line (`how change is verified`).

Operational consequence:
- Objective progress is computed from KR progress.
- Goal progress is computed from objective progress.
- Lifecycle activation gate requires at least one KR because objectives are not self-scoring.

## 1. Lifecycle States

Objectives and Key Results use four states:
- `DRAFT`
- `ACTIVE`
- `GRADING`
- `ARCHIVED`

State intent:
- `DRAFT`: planning state; excluded from progress rollups.
- `ACTIVE`: normal execution and tracking state.
- `GRADING`: end-of-cycle review/reflection state.
- `ARCHIVED`: closed historical state (can be re-activated if needed).

## 2. Allowed Transitions

Current transition map:
- `DRAFT -> ACTIVE`
- `ACTIVE -> GRADING` or `ACTIVE -> DRAFT`
- `GRADING -> ARCHIVED` or `GRADING -> ACTIVE`
- `ARCHIVED -> ACTIVE`

Transition validation is enforced in lifecycle logic.

## 3. Key Enforcement Rules

- Objective cannot transition to `ACTIVE` unless it has at least one KR.
- Changing Objective state cascades the same state to child KRs.
- `DRAFT` objectives/KRs are excluded from objective/goal rollups.
- Activation readiness policy should also include BAU boundary screening:
  - routine operating work is released to BAU tracking,
  - only strategic-change KRs move to `ACTIVE`.
  - See `docs/OKR_BAU_BOUNDARY_GUIDE.md`.

## 4. Alignment Graph (Objective-to-Objective)

Beyond Goal->Objective->KR hierarchy, objectives can be linked with alignment edges.

Behavior:
- Links are directional.
- Cycle-creating links are blocked.
- You manage links in the Inspector **Alignment** panel.
- Creating/removing links requires mutation authorization on involved objective goals.

## 5. Scoring Modes and Rollups

Objective scoring modes:
- `UNWEIGHTED`: all KRs contribute equally.
- `WEIGHTED`: KR weights affect objective score.

KR score inputs:
- `start_value`, `current_value`, `target_value`, `metric_type`.

Goal rollup:
- derived from objective progress (with objective weights).

## 6. Where Lifecycle Is Managed Now

The lifecycle rules above are enforced in the domain/API. The current SPA has
**no lifecycle-state editor** for Objectives or KRs:

- Objectives and KRs created in the UI start in `DRAFT`.
- The Inspector currently edits title, description, progress, KR start/target
  values, deadline, and Initiative effort/estimate. It does not expose
  lifecycle state, final reflection, Objective score mode, or KR weight.
- Activation or other transitions require the supported API/administrative
  path until a lifecycle editor exists. Do not use direct database edits.

The Inspector **Alignment** panel does support creating and removing
Objective-to-Objective and cross-hierarchy alignment links, subject to the
mutation authorization described above.

## 7. Final Reflection Guidance

The domain supports `Final Reflection` on Objective/KR for:
- outcome summary,
- key blockers,
- decisions for next cycle.

This keeps end-of-cycle reasoning auditable for future planning. The current
SPA does not expose an editor for this field; record it through the supported
API path until one exists.

## 8. Lifecycle State to Ceremony Mapping

The lifecycle state model should be operated together with the OKR ceremony cadence:

| Lifecycle state | Typical ceremony focus | Expected operating behavior |
|---|---|---|
| `DRAFT` | Planning | Draft Objectives/KRs, align dependencies, confirm metric quality before activation. |
| `ACTIVE` | Weekly check-ins | Execute work, submit KR updates, and resolve blockers transparently. |
| `GRADING` | Review + retrospective | Evaluate final status, capture reflections, and agree on improvements. |
| `ARCHIVED` | Post-cycle learning | Preserve historical outcomes and reactivate only when strategically needed. |

## 9. Rollout Guardrails for New OKR Programs

The following rollout practices are recommended for enterprise adoption (process guidance, not hard-enforced by code):
- Start with a pilot group of roughly 100-250 participants.
- Run at least two full cycles before scaling broadly.
- Schedule weekly check-ins, review, and retrospective dates before cycle kickoff.
- Use retrospective output to define concrete process changes for the next cycle.
- Scale only after evidence shows both adoption quality and outcome quality.
