# BFF Runtime Smoke Checklist

Documentation HQ: [README](../README.md)

This checklist captures the next operational slice after the repository-level evidence and topology review gates have passed.

## Purpose

Validate the browser -> BFF -> backend trust boundary in a staging environment before promotion or release signoff. This is focused on live runtime proof, not just static repo validation.

## Preconditions

- Staging environment is deployed with the current BFF and backend build.
- Session cookies, CSRF tokens, and signed BFF-to-backend headers are enabled.
- Access to the staging browser and/or API client is available.
- A known user account is available for actor-scoped routes.

## Required checks

### 1. Happy path session flow
- Log in through the browser UI or equivalent BFF session endpoint.
- Confirm a session cookie is issued for the authenticated user.
- Confirm the UI can call a proxied backend endpoint successfully.
- Confirm the backend sees the expected actor and request metadata.

### 2. Actor mismatch rejection
- Use a valid authenticated session.
- Forge a mismatched `X-OKR-Actor` value in the BFF request flow.
- Confirm the request is rejected with a fail-closed response.
- Confirm no upstream backend call is made for that request.

### 3. CSRF enforcement
- Trigger a state-changing request without a valid CSRF token.
- Verify the request is rejected before backend mediation.
- Retry with a valid CSRF token and confirm success.

### 4. Route allowlisting
- Attempt to access a route or backend path not on the BFF allowlist.
- Confirm the BFF returns a forbidden or rejected response.
- Verify the request does not reach the backend.

### 5. Request signing validation
- Use the existing signed BFF-to-backend path and verify it succeeds.
- Tamper with a signing header or timestamp.
- Confirm the backend rejects the request.

### 6. Dependency failure handling
- Simulate backend outage or dependency failure.
- Confirm the BFF returns a bounded dependency-failure response.
- Confirm stale or privileged data is not served.

### 7. Rollback rehearsal
- Trigger the documented rollback process for the current candidate release.
- Record the restoration duration.
- Confirm last-known-good release is restored without data loss or integrity issues.

## Gate to proceed

Proceed to release signoff only when all of the following are true:

- All checks pass in staging.
- No mismatched actor header or forged request is accepted.
- Backend dependency failures are isolated and surfaced cleanly.
- The recorded restoration duration remains within the approved window.
- The runtime observations match the artifacts in the review package.

## Evidence to attach

Record the results in the release bundle, including:

- Browser/session screenshots or logs
- Request/response examples showing rejection paths
- Backend validation logs where available
- Rollback operation record and duration
- Final decision entry in the topology review metadata

## Current repo status

Point-in-time evidence captures are no longer committed to Git; they are written to
`.artifacts/` and uploaded as workflow artifacts. Validate a live capture before promotion:

- `uv run python -m scripts.validate_security_parity .artifacts/security-parity.json`
- `uv run python -m scripts.validate_failure_isolation .artifacts/failure-isolation.json`
- `uv run python -m scripts.validate_rollback_rehearsal .artifacts/rollback-rehearsal.json`
- `uv run python -m scripts.validate_topology_review .artifacts/topology-review.json`

The `docs/templates/*.example.json` files remain the schema contracts and are intentionally
`pending`; they are not release evidence.

## Capturing the security-parity evidence

The evidence those validators read is produced by the probe, not written by hand.

The normal way to produce it is the dispatch-only workflow
`.github/workflows/security-parity-evidence.yml`: it supplies the payload from
repository secrets, writes one artifact per control plus a summary, and
distinguishes a regressed control (red, named) from one it could not reach
(warning). See
[topology-evidence-runbook.md](topology-evidence-runbook.md#security-parity-capture)
for the secret-to-control mapping and how to read the verdict.

Running it locally is still supported, and is the only option when the backend is
reachable only from the deploy host:

```
uv run python -m scripts.security_parity_probe \
  --web-url https://okr.example.com \
  --backend-url http://127.0.0.1:8100 \
  --username admin --password-file /run/secrets/probe-password \
  --service-token-file /run/secrets/service-token \
  --signing-secret-file /run/secrets/signing-secret \
  --release-id <release> --operator <name> \
  --write-evidence .artifacts --artifact-dir security-<release> \
  --summary-name security-parity-<release>.json
```

`--signing-secret-file` is what makes the signed payload observable. With it the probe
computes a genuinely valid signature and tampers with one signed header at a time, so
`request_signing` distinguishes "refuses bad signatures" from "signs the whole request".
Without it the probe still passes on a backend that signs only the method, path and body,
and records that limit as a capture note. Reach for the secret only when you can hand it
to the probe without putting it in a shell history or a process list; a file is why the
option takes a path rather than a value.

Exit codes are worth keeping straight when scripting this: `0` every control passed,
`1` a control regressed, `2` no target address at all (nothing measured), `3` nothing
regressed but something was not observed. Only `1` and `2` are failures.
