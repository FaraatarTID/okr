# OKR Pilot Evidence Record Template

Documentation HQ: [README](../../README.md)

One record per pilot team per cycle. Copy this template to
`docs/pilots/<team-slug>-<cycle>.md`, keep the `Documentation HQ` backlink, and
fill it in as the pilot runs. A completed record is the gate that reopens
engineering work under [ADR-002](../ADR-002-pilot-validation-gates-engineering.md).
After signing, add the record to the index in `docs/pilots/README.md`.

Completion standard:

- Every pre-registered criterion has a result and a linked source.
- At least one priority decision lists what changed because of the pilot, with
  an owner and a date.
- The decision section is signed by the named pilot owner and sponsor.
- Real participant data is recorded only after explicit real-data approval is
  documented; until then use synthetic or demo data and mark the mode clearly.

If any item is missing, mark the record `INCOMPLETE`; an incomplete record does
not open the engineering gate.

## 1. Pilot Identification

| Field | Value |
|---|---|
| Team / department | |
| Organization / site | |
| Pilot owner (facilitator) | |
| Executive sponsor | |
| Cycle name / ID | |
| Start date | |
| End date | |
| Participants (count and roles) | |
| Data mode (`synthetic/demo` or `approved real data`) | |
| Real-data approval owner and reference | |
| Environment / deployment | |

## 2. Hypothesis and Priorities Under Test

- Problem observed before the pilot:
- Hypothesis: if the team uses the product this way, then this outcome should
  change:
- Priorities the team asked for before starting (link or quote):
- What we intentionally did not test this cycle:

## 3. Pre-Registered Success Criteria

Agree these before the pilot starts and do not edit them afterward.

Decision rule (chosen before start): `continue` / `expand` / `revise` / `stop`
when ________.

| # | Criterion | Measure and source | Threshold | Actual | Met? (`Yes/No/No data`) |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |

## 4. Execution Log

| Date | Event (planning, check-in, review, retro, support) | Held? | Attendance | Notes or link |
|---|---|---|---|---|
| | | | | |
| | | | | |

## 5. Usage and Behaviour Evidence

Record the extraction date and source. Distinguish "no data" from zero.

| Metric | Baseline | Target | Actual | Source and extracted on |
|---|---|---|---|---|
| Active objectives | | | | |
| Active key results | | | | |
| Participants signed in at least once | | | | |
| Weekly check-in participation | | | | |
| KR check-in updates per week | | | | |
| Review or retrospective events held | | | | |
| Support requests or blockers raised | | | | |

## 6. Qualitative Feedback

- Survey responses / invited: ____ / ____
- Survey template: [OKR_PILOT_RETRO_SURVEY_TEMPLATE.md](../templates/OKR_PILOT_RETRO_SURVEY_TEMPLATE.md)
- Mean scores or summary:
- Top `Start` themes:
- Top `Stop` themes:
- Top `Continue` themes:
- Biggest reported blocker:
- Representative quotes (anonymized, consent recorded):

## 7. Priority Decisions Made From Pilot Evidence

This section is the proof that pilot customers shaped priorities. Every row
must name the change requested, what was decided, and what actually changed in
the plan, backlog, or product.

| Request or finding | Source and date | Decision (`accept/defer/reject`) | Rationale | Change made (link) | Owner | Date |
|---|---|---|---|---|---|---|
| | | | | | | |
| | | | | | | |

## 8. External Blockers Status

| Blocker | Status (`named/dated` or `missing`) | Owner | Target date | Effect on this pilot |
|---|---|---|---|---|
| Named operations owner | | | | |
| Provider selected and approved | | | | |
| Provider-backed backup and restore | | | | |
| Measured RPO/RTO | | | | |
| Live paired rollback rehearsal | | | | |
| Explicit real-data approval | | | | |

## 9. Risks and Incidents

| Date | Risk or incident | Impact on participants or data | Status / resolution | Owner |
|---|---|---|---|---|
| | | | | |

## 10. Decision and Follow-Up

Outcome (`INCOMPLETE` / `continue` / `expand` / `revise` / `stop`):

Rationale against the pre-registered criteria:

Decision maker and date:

| Follow-up action | Owner | Due date | Tracking link |
|---|---|---|---|
| | | | |
| | | | |

## 11. Evidence Links and Sign-Off

- Survey export:
- Usage export:
- Retrospective notes:
- Support or incident log:
- Related plan updates:

| Role | Name | Date | Sign-off |
|---|---|---|---|
| Pilot owner | | | |
| Executive sponsor | | | |
| Engineering owner (if opening engineering scope) | | | |
