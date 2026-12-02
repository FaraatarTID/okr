from __future__ import annotations

import re
from pathlib import Path

import yaml  # type: ignore[import-untyped]

WORKFLOW_DIR = Path(".github/workflows")
POLICY = Path("zizmor.yml")

# Contexts an outside contributor or dispatcher can influence. A value from one
# of these is data; interpolating it into a shell body turns it into code.
UNTRUSTED_PREFIXES = ("inputs.", "secrets.")

# Actions that take a shell script as an input rather than through `run:`.
SCRIPT_INPUT_ACTIONS = ("appleboy/ssh-action",)

EXPRESSION = re.compile(r"\$\{\{\s*(.*?)\s*\}\}", re.S)


def _steps(document: dict) -> list[dict]:
    return [
        step
        for job in (document.get("jobs") or {}).values()
        for step in (job.get("steps") or [])
    ]


def _executed_bodies(step: dict) -> list[str]:
    bodies = [str(step.get("run") or "")]
    uses = str(step.get("uses") or "")
    if any(action in uses for action in SCRIPT_INPUT_ACTIONS):
        bodies.append(str((step.get("with") or {}).get("script") or ""))
    return [body for body in bodies if body]


def _offenders() -> list[str]:
    found: list[str] = []
    for path in sorted(WORKFLOW_DIR.glob("*.yml")):
        document = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for step in _steps(document):
            label = step.get("name") or step.get("uses") or "unnamed step"
            for body in _executed_bodies(step):
                for expression in EXPRESSION.findall(body):
                    if expression.startswith(UNTRUSTED_PREFIXES):
                        found.append(f"{path.name}: {label}: {{{{ {expression} }}}}")
    return found


def test_no_untrusted_expression_is_interpolated_into_an_executed_body() -> None:
    """`${{ }}` in `run:`/`script:` is shell, so the value must arrive via `env:`.

    zizmor's `template-injection` audit enforces this too; the test keeps the
    property from being silently re-broken if the audit is ever disabled again.
    """
    offenders = _offenders()
    assert not offenders, (
        "untrusted template expressions inside executed step bodies:\n"
        + "\n".join(offenders)
    )


def test_the_template_injection_audit_is_not_disabled() -> None:
    policy = yaml.safe_load(POLICY.read_text(encoding="utf-8")) or {}
    entry = (policy.get("rules") or {}).get("template-injection") or {}
    assert not entry.get("disable"), (
        "template-injection is disabled in zizmor.yml; the repository is finding-free, "
        "so the audit belongs enabled"
    )
