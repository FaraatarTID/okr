Documentation HQ: [README](../README.md)

# OKR Glossary and Writing Standard

This material was moved out of the top-level [README](../README.md) so that a
new reader meets the product and the setup path first, and it is unchanged.

## Glossary

- `Goal`: a clear narrative that defines the why, why it matters, and the intended change people can align around.
- `Objective`: the concrete strategic outcome under a goal for the cycle; it states what should be different and is validated by one or more KRs.
- `BAU` (Business as Usual): routine operational work that keeps current service running.
- `OKR`: strategic change work intended to improve system performance.
- `KR` (Key Result): one measurable proof line (`baseline -> target by time`) showing whether an objective is moving.
- `KPI baseline movement`: before/after metric change (not initiative completion count).
- `Atlas`: the in-app strategy workspace for OKR execution and evidence updates.

## Goal vs Objective vs KR Writing Standard

- `Goal` answers: "Why this change matters, where we are heading, and what strategic shift we intend."
- `Objective` answers: "What outcome state must exist by cycle end?"
- `KR` answers: "How will we verify that outcome numerically?"
- `Initiative` answers: "How will we execute the change work that serves this KR?"
  An initiative belongs to a Key Result and carries `effort_ratio` (time spent
  versus estimate, which may exceed 100). Its status and effort are execution
  signals only; they never feed KR, Objective, or Goal outcome scores.

Objective quality bar:
- Outcome-oriented, not an activity list.
- Time-bounded to the cycle.
- Usually needs 2-4 KRs to prove movement.
- Minimum activation rule is still 1 KR; `2-4` is the quality recommendation.

KR quality bar:
- One metric per KR.
- Must define `start/current/target` and unit.
- Progress is metric movement, not initiative completion or effort.

Classification rule:
- Purpose, direction, and intended strategic shift -> `Goal`.
- Strategic outcome statement that may need multiple indicators -> `Objective`.
- Single measurable line ("from A to B by date") -> `KR`.
- Execution steps ("build, run, close, ship") -> `Initiative` under a KR (not Objective/KR).

### Objective vs KR Quick Test (20 Seconds)

| If the statement is... | Classify as... | Reason |
| --- | --- | --- |
| Broad changed state ("faster, more reliable onboarding this quarter") | Objective | Needs multiple signals to prove it. |
| One numeric delta ("activation rate 42% -> 60% by Sep 30") | KR | It is already a metric proof line. |
| Action plan ("launch onboarding emails and rewrite docs") | Initiative | It describes execution effort, not outcome proof. |

Example stack:
- Goal: "Make customer onboarding a strategic advantage."
- Objective: "Deliver a faster and more predictable onboarding experience this quarter."
- KR: "Increase activation rate from 42% to 60% by September 30."
