from __future__ import annotations

from pathlib import Path

import yaml  # type: ignore[import-untyped]

WORKFLOW_DIR = Path(".github/workflows")
POLICY = Path("zizmor.yml")


def _documents() -> list[tuple[Path, dict]]:
    return [
        (path, yaml.safe_load(path.read_text(encoding="utf-8")) or {})
        for path in sorted(WORKFLOW_DIR.glob("*.yml"))
    ]


def test_every_workflow_declares_its_own_permissions() -> None:
    """No workflow may run on the repository default token scopes.

    zizmor's `excessive-permissions` audit reports the same thing per job; this
    asserts the property that makes the whole class go away: an explicit block,
    even a narrow one, so the scope is a decision rather than an inheritance.
    """
    missing = [
        path.name for path, document in _documents() if "permissions" not in document
    ]
    assert not missing, "workflows running on default token permissions: " + ", ".join(
        missing
    )


def test_checkouts_do_not_persist_credentials() -> None:
    """`actions/checkout` writes the token into `.git/config` by default.

    Any later step in the job - including one running untrusted code from the
    workspace - can then push as the token's owner. Nothing in this repository
    pushes over git, so the credential is pure exposure.
    """
    offenders = []
    for path, document in _documents():
        for job_name, job in (document.get("jobs") or {}).items():
            for step in job.get("steps") or []:
                if not str(step.get("uses") or "").startswith("actions/checkout@"):
                    continue
                if (step.get("with") or {}).get("persist-credentials") is not False:
                    offenders.append(f"{path.name}:{job_name}")
    assert not offenders, "checkouts that persist credentials: " + ", ".join(offenders)


def test_no_audit_is_disabled_in_the_policy() -> None:
    """The issue #262 exit condition, enforced instead of remembered."""
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8")) or {}
    disabled = [
        rule
        for rule, settings in (policy.get("rules") or {}).items()
        if isinstance(settings, dict) and settings.get("disable")
    ]
    assert not disabled, "zizmor audits disabled in zizmor.yml: " + ", ".join(disabled)
