Documentation HQ: [README](../README.md)

Quality Gate Baseline (Time-Boxed)

Date
- Created 2026-02-24
- Reviewed 2026-09-28

Purpose
- Make temporary quality-gate exceptions explicit, owned, and time-boxed.
- Support staged expansion of lint/type coverage without silent long-term drift.

Active Baseline Items

There are no active baseline exceptions.

Closed Baseline Items

| ID | Scope | Closed On | How it was closed |
| --- | --- | --- | --- |
| QG-001 | Repo-wide Ruff format check was targeted at two files. | 2026-09-20 | Expanded to repo scope: `ruff format --check .` now covers 348 files and passes. `alembic/versions` is excluded because applied migrations are immutable; that is the only path carve-out in the gate. Enforced in CI (`Format Check (Ruff, repo-wide)`) and in the `ruff-format-check-repo` pre-commit hook. |
| QG-002 | Repo-wide mypy was staged; measured 127 errors across 24 of 347 files on 2026-09-20. | 2026-09-28 | CI's `Type Check (Mypy)` runs the complete scope and flags. Final local run: `.venv\\Scripts\\mypy.exe --no-incremental --ignore-missing-imports --follow-imports=skip backend_app src scripts tests` — `Success: no issues found in 399 source files` (including `tests/test_quality_gate_workflow.py`). That checked-in test parses the workflow with PyYAML `BaseLoader` and asserts the complete command exactly. The earlier 398-file run preceded the addition of that contract test; the 399-file result is the final verified count. |

Enforcement
- CI and pre-commit run `python scripts/check_quality_gate_baseline.py`.
- The generic expiry checker remains active for any future reviewed baseline item; it fails when an item's `Expires On` is before today.

Secret hygiene scope
- `scripts/verify_secret_hygiene.py` runs in CI (`Secret Hygiene Gate`) and in the
  `secret-hygiene-check` pre-commit hook. It scans `tests`, `scripts` and `.github` for
  `*.py`, and, since 2026-12-08, `spa-web/src`, `spa-bff/src` and `spa-bff/test` for
  `*.ts`/`*.tsx`.
- The TypeScript trees were outside every local check until then: the gate read only
  `*.py`, so a hardcoded browser-side credential was caught by nothing before GitGuardian.
  The gap surfaced as a GitGuardian finding on a password fixture, which is the wrong way
  round — the local gate should be the first to speak.
- The TypeScript rule is deliberately narrower than the Python one, and the narrowing is
  measured rather than assumed: a broad "password-ish key assigned a string" rule matched
  **108** lines in these trees, essentially all of them legitimate fixtures
  (`new_password: "new-password"`, `password: "change-me"`, the `config.test.ts` env-var
  table). A gate that noisy is one someone disables, which is worse than no gate. It now
  reports only a literal that resembles a credential in use — at least 12 characters,
  mixed case, and a digit or symbol — which flags nothing in the current tree (re-measured
  on a clean checkout of the base commit: 178 files, 108 broad matches, 0 reported) and
  catches each of the four credential keys once it is given a realistic value in
  `tests/test_verify_secret_hygiene.py`.
- Reviewed false positives are waived **in the code** with a `secret-hygiene: ignore`
  comment on the line, which works for both languages and records the decision next to what
  it applies to. This is preferred over the GitGuardian dashboard, where a skip is invisible
  to the repository.
- Known limit, recorded rather than papered over: the rule matches quoted literals, so a
  fixture passed by reference (`new_password: atLimit`) is not seen. Teaching it to accept
  bare identifiers would accept `process.env.SECRET` too, and in the by-reference case there
  is no secret value in the source — GitGuardian's own heuristic is the control for that
  shape, which is consistent with it, rather than this script, having raised the original
  finding.
- `.gitguardian.yaml` is **not** added, and the reason is that no ggshield hook runs in this
  repository — neither pre-commit nor CI invokes it — so the file would configure a tool that
  never executes here. The GitGuardian findings come from the GitHub app, whose skips live on
  the dashboard. The equivalent repository-side control is the waiver above.
- The gate refuses to report a pass it has not earned. Until 2026-12-08 an empty scan scope
  printed *no inline secret-likely credentials detected* and exited 0, so a renamed
  directory, a wrong root or a broken glob disabled it silently while the check stayed
  green. It now exits **2** when it cannot scan — a required root is missing, a required
  root matches nothing, or nothing matches at all — keeping **1** for an actual finding and
  **0** for a real pass. The required roots (`tests`, `scripts`, `spa-web/src`,
  `spa-bff/src`, `spa-bff/test`) are also asserted against the real checkout, and the scan
  roots are re-read on every run rather than cached, so moving the tree fails loudly
  instead of passing quietly.
- Every checkout in CI is full (`actions/checkout` with only `persist-credentials: false`,
  no `sparse-checkout` and no `path:`), in both `ci.yml` and `darkube-prerelease.yml`, so
  the required roots are present wherever the gate runs.
- The exclusions are tested against a **synthetic** tree rather than the checkout, because
  the real `node_modules` directories sit outside every scan root — the skip is defensive,
  and a test run against the real tree would pass whether it worked or not. The synthetic
  test puts the same credential inside a vendored path and inside a scanned path, so it
  fails if the skip stops working rather than passing on harmless empty files.

Next Milestone
- No baseline milestone is open. Any future exception must have a documented owner, rationale, and expiry date.
