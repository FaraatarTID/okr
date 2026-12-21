# BFF topology evidence runbook

Documentation HQ: [README](../README.md)

Use this runbook before approving any change that removes, merges, or thins the
BFF. The evidence must be collected for equivalent traffic and the same release
identity.

Use the [external execution matrix](topology-external-execution-matrix.md) for
the exact command, expected result, evidence, and failure action for each
external check.

## Capture

The operator-controlled GitHub Actions workflow
`.github/workflows/topology-evidence.yml` can capture the SLO artifact for a
configured environment. It requires `TOPOLOGY_BASE_URL`,
`TOPOLOGY_USERNAME`, and `TOPOLOGY_PASSWORD` secrets and uploads only the
sanitized JSON result. The workflow filename prefix accepts only letters,
numbers, underscores, and hyphens. The workflow passes the password through an
environment variable rather than a command-line argument.

The capture commands write under `.artifacts/`, which is git-ignored.
`scripts/slo_probe.py` prints its table to stdout and writes no file unless
`--output` is supplied, so a manual run without that flag cannot dirty the
working tree.

1. Capture the current separate-service topology:

   `python scripts/slo_probe.py --base-url <origin> --username <synthetic-user> --password-env <ENV> --release-id <commit-sha> --operator <operator-id> --topology <topology-name> --output .artifacts/bff-slo.json`

2. Capture a resource snapshot during the probe window:

   `python -m scripts.capture_compose_resources --output .artifacts/bff-resources.json --samples 10 --interval-seconds 1 --release-id <commit-sha> --operator <operator-id> --topology bff`

   The sampled command records peak CPU, latest memory, and sample count per
   container. Use the default single-sample form
   `python -m scripts.capture_compose_resources --output <file>` only for a
   quick diagnostic.

3. Repeat both steps for the candidate topology, using separate output files.

4. Rehearse the three restart scenarios and record the observations using
   [failure-isolation.example.json](templates/failure-isolation.example.json).
   Validate the completed manifest with:

   `python -m scripts.validate_failure_isolation .artifacts/failure-isolation.json`

## Compare and review

Compare the SLO artifacts:

`python -m scripts.compare_topology_evidence .artifacts/bff-slo.json .artifacts/direct-api-slo.json --output .artifacts/topology-comparison.json`

Include resource deltas with:

`python -m scripts.compare_topology_evidence .artifacts/bff-slo.json .artifacts/direct-api-slo.json --baseline-resources .artifacts/bff-resources.json --candidate-resources .artifacts/direct-api-resources.json --output .artifacts/topology-comparison.json`

If container names differ, add a logical mapping file and use
`python -m scripts.compare_topology_evidence` with the same arguments plus
`--resource-map .artifacts/resource-map.json`. Start from
[resource-map.example.json](templates/resource-map.example.json) and map only
equivalent logical roles.

Copy
[topology-review.example.json](templates/topology-review.example.json), link
all four evidence categories, and mark each category `passed` only after the
evidence has been reviewed.

Validate the final manifest:

`python -m scripts.validate_topology_review .artifacts/topology-review.json`

## Approval criteria

A topology change is ready for approval only when:

- the comparison uses matching SLOs and equivalent traffic;
- security parity is explicitly reviewed;
- all required failure-isolation scenarios pass;
- resource overhead is recorded for both candidates;
- a last-known-good rollback has been rehearsed and linked; and
- the final manifest passes `topology-review` validation.

Use [rollback-rehearsal.example.json](templates/rollback-rehearsal.example.json)
and validate it with
`python -m scripts.validate_rollback_rehearsal .artifacts/rollback-rehearsal.json`
before marking the `rollback_rehearsal` category as passed.

Do not treat lower latency or lower resource use by itself as approval to
remove the BFF.

## Security parity capture

"Security parity is explicitly reviewed" above needs an observed record, not a
reading of the code. `.github/workflows/security-parity-evidence.yml` runs
`scripts/security_parity_probe.py` against a deployed stack and uploads one
artifact per control plus a summary.

Dispatch it per environment. `OKR_PARITY_WEB_URL`, `OKR_PARITY_USERNAME` and
`OKR_PARITY_PASSWORD` are required; the rest are optional and each one you leave
unset downgrades a specific control to `not_observed`, which the summary names
rather than silently omitting:

| Unset secret | Consequence |
|---|---|
| `OKR_PARITY_BFF_URL` | `actor_binding` is not observed |
| `OKR_PARITY_BACKEND_URL` | `request_signing` is not observed |
| `OKR_PARITY_SERVICE_TOKEN` | only the token checks of `request_signing` run |
| `OKR_PARITY_SIGNING_SECRET` | `request_signing` cannot distinguish "refuses a bad signature" from "signs the whole request" |

The last row is the one worth reading twice. Without the signing secret the probe
still passes on a backend that signs only the method, path and body, so treat a
green run without `OKR_PARITY_SIGNING_SECRET` as **not** evidence about the
signed payload slots. The probe writes that limit into its own capture notes.

The backend binds to `127.0.0.1` by default (`docker-compose.yml`), so a hosted
runner normally cannot reach it. Either configure a private address reachable
from the runner, or run the probe on the deploy host where loopback is the
backend. Leaving `OKR_PARITY_BACKEND_URL` unset and calling the control covered
is the one outcome this lane exists to prevent.

### Reading the verdict

| Exit | Meaning | Workflow result |
|---|---|---|
| 0 | every control passed | green |
| 1 | a control regressed | red, naming the control |
| 2 | no target address at all: nothing measured | red |
| 3 | nothing regressed, something was not observed | yellow warning, run stays green |

Exit 1 and 3 are deliberately different. A blind spot is the ordinary outcome
when a target address is unset, and failing on it would make "cannot look"
indistinguishable from "broke" — which is how a real regression stops being
noticed.

A green run certifies the controls the probe exercised, against that stack, on
that date. It says nothing about the controls it skipped; the summary lists them.
