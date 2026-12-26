# Pilot Evidence Records

Documentation HQ: [README](../../README.md)

This directory holds completed pilot evidence records. One record is created per
pilot team per cycle from
[OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md](../templates/OKR_PILOT_EVIDENCE_RECORD_TEMPLATE.md).

Under [ADR-002](../ADR-002-pilot-validation-gates-engineering.md), a completed
and signed record with an explicit decision is the gate that reopens
non-critical engineering. An incomplete record does not open the gate.

## Current records

**None as of 2026-12-26.** No pilot team has yet produced evidence that would
open the gate, and the repository does not claim otherwise.

| Team | Cycle | Status | Decision | Record |
|---|---|---|---|---|
| _none yet_ | | | | |

## Starting a record

1. Recruit a named pilot team and owner; record them in the evidence record,
   not in this index alone.
2. Copy the template to `docs/pilots/<team-slug>-<cycle>.md` and keep the
   `Documentation HQ` backlink.
3. Pre-register success criteria and thresholds before the pilot starts.
4. Use synthetic/demo data until explicit real-data approval exists; record the
   approval owner and reference in the record.
5. At the end of the cycle, complete every criterion, the priority-decisions
   table, the external-blocker status, and the signed decision section.
6. Add a row to the table above and link the record file. The status is
   `INCOMPLETE`, `continue`, `expand`, `revise`, or `stop`.

## Rule

Do not create a record with guessed team names, participation numbers, or
feedback. If a pilot has not happened, the table stays empty.
