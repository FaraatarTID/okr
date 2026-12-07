"""Guards for the security-parity evidence lane.

The probe is only useful as evidence if something invokes it. These tests hold the
two properties that make a green run meaningful, and that a later edit is most
likely to quietly undo:

* the workflow still drives the probe with the flags that make the signed payload
  observable, rather than being trimmed back to the checks that pass anywhere; and
* the workflow's verdict still separates a regression from a blind spot. Collapse
  that case statement and the lane starts failing for "I could not reach the
  backend", which is the ordinary outcome whenever `OKR_PARITY_BACKEND_URL` is
  unset -- and a lane that is usually red is one nobody reads.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# PyYAML has no installed stubs here; the test still exercises its real parser.
import yaml  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "security-parity-evidence.yml"
SECRETS = ROOT / "docs" / "deploy" / "required-secrets.json"


def _document() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8")) or {}


def _steps() -> list[dict]:
    jobs = _document().get("jobs") or {}
    return [step for job in jobs.values() for step in (job.get("steps") or [])]


def _probe_step() -> dict:
    for step in _steps():
        if "security_parity_probe.py" in str(step.get("run") or ""):
            return step
    raise AssertionError("no step invokes scripts/security_parity_probe.py")


def test_the_lane_is_dispatch_only_and_holds_a_read_token() -> None:
    """It needs a live stack, so it cannot run on a pull request by design."""
    document = _document()
    # `on:` parses as the boolean True under YAML 1.1, which is why this is looked up
    # both ways rather than assuming the string key.
    triggers = document.get(True, document.get("on"))
    assert triggers is not None
    assert list(triggers) == ["workflow_dispatch"]
    assert document.get("permissions") == {"contents": "read"}


def test_the_probe_runs_with_the_flags_that_make_the_signed_payload_observable() -> (
    None
):
    """Trimming these back would leave a green run that proves less than it looks.

    `--signing-secret-file` is the only flag that turns "refuses a bad signature"
    into "signs the whole request", and `--backend-url` is the only way the
    request_signing control is observed at all.
    """
    body = str(_probe_step().get("run") or "")
    for flag in (
        "--web-url",
        "--password-file",
        "--backend-url",
        "--service-token-file",
        "--signing-secret-file",
        "--write-evidence",
        "--summary-name",
    ):
        assert flag in body, f"{flag} is no longer passed to the probe"
    # The credential reaches the probe through a file, never the argument list.
    assert "printf '%s' \"$PASSWORD\" >" in body
    assert "--password " not in body


def test_the_verdict_distinguishes_a_regression_from_an_unobserved_control() -> None:
    """Exit 1 must fail the run; exit 3 must not.

    This is the property that keeps the lane honest. If both fail, the ordinary
    "backend not reachable from a hosted runner" case reads as a break; if both
    pass, a real regression is swallowed.
    """
    body = str(_probe_step().get("run") or "")
    assert "set +e" in body, "the probe's exit code must be captured, not propagated"

    verdict = next(step for step in _steps() if step.get("name") == "Report verdict")
    script = str(verdict.get("run") or "")

    # Exit 0 -> success; exit 3 -> warning that exits 0; exit 1 -> failure.
    assert "0)" in script and "exit 0" in script
    assert "3)" in script and "::warning::" in script
    assert "1)" in script
    # The regression branch must name the control, not just the exit code.
    assert "control {control['name']}" in script or "control " in script
    assert "::error::" in script

    # And the regression branch must actually fail.
    regression = script.split("1)", 1)[1].split(";;", 1)[0]
    assert "SystemExit(1)" in regression or "exit 1" in regression


@pytest.mark.parametrize(
    "name",
    [
        "OKR_PARITY_WEB_URL",
        "OKR_PARITY_USERNAME",
        "OKR_PARITY_PASSWORD",
        "OKR_PARITY_BACKEND_URL",
        "OKR_PARITY_SERVICE_TOKEN",
        "OKR_PARITY_SIGNING_SECRET",
    ],
)
def test_every_secret_the_lane_needs_is_declared(name: str) -> None:
    """`check_workflow_secret_prerequisites` enforces this too; kept close to the wiring.

    The gate failure this mirrors is historical: a workflow referenced a secret the
    repository never had, and because nothing ran it on a pull request, `main` was
    red for two consecutive merges.
    """
    payload = yaml.safe_load(SECRETS.read_text(encoding="utf-8"))
    declared = {item["name"]: item for item in payload["secrets"]}
    assert name in declared, f"{name} is referenced by the lane but not declared"
    item = declared[name]
    assert "security-parity-evidence.yml" in item["workflows"]
    assert item["purpose"]
    # Nothing runs this workflow on a pull request, so it must say so.
    assert item["post_merge_only"] is True
