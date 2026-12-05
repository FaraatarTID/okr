#!/usr/bin/env python3
"""Fail when a module reads an environment label outside the designated modules.

#297 was a second and a third detector of "is this production". This gate stops a
fourth: every read of an environment label must live in the module that owns the rule,
or in a file that states a reason in ALLOWED_SCRIPTS.

Designated readers:

* ``src/domain/password_policy.py`` - the Python rule.
* ``spa-bff/src/config.ts`` - the BFF rule.

``scripts/`` is scanned too: a script that refuses to run on a "production-like" name
is the same deny-list shape the runtime rule removed (seed_dev_demo was one), so such a
script must be listed with a reason. ``spa-web`` is out of scope because ``NODE_ENV`` is
idiomatic in Next.js production code.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

SCAN_ROOTS = ("backend_app", "src", "alembic", "spa-bff/src", "scripts")

DESIGNATED_READERS = {
    "src/domain/password_policy.py",
    "spa-bff/src/config.ts",
}

ALLOWED_SCRIPTS = {
    "scripts/dev_workflow.py": "hands a development label to the processes it starts",
    "scripts/verify_resilience.py": "labels its own disposable compose stack",
    "scripts/check_openapi_drift.py": "labels the schema-generation subprocess",
    "scripts/export_openapi.py": "labels the schema-generation subprocess",
    "scripts/verify_postgresql_integration.py": "labels its own throwaway database",
}

ENV_NAMES = (
    "OKR_ENV",
    "OKR_RUNTIME_ENV",
    "NODE_ENV",
    "APP_ENV",
    "ENVIRONMENT",
    "FLASK_ENV",
)

_NAMES = "|".join(ENV_NAMES)

_PYTHON_TEMPLATES = (
    r'os\.getenv\(\s*"(?:{names})"',
    r'os\.environ\.get\(\s*"(?:{names})"',
    r'os\.environ\[\s*"(?:{names})"\s*\](?!\s*=[^=])',
    r'get_config_value\(\s*"(?:{names})"',
    r'get_bool_config\(\s*"(?:{names})"',
    r'(?<!os\.)getenv\(\s*"(?:{names})"',
)
_TYPESCRIPT_TEMPLATES = (
    r"\benv\.(?:{names})\b",
    r"\bprocess\.env\.(?:{names})\b",
    r"\bprocess\.env\[\s*[\"'](?:{names})[\"']\s*\]",
    r"const\s*\{[^}]*\b(?:{names})\b[^}]*\}\s*=\s*process\.env",
)

PYTHON = tuple(re.compile(t.replace("{names}", _NAMES)) for t in _PYTHON_TEMPLATES)
TYPESCRIPT = tuple(
    re.compile(t.replace("{names}", _NAMES)) for t in _TYPESCRIPT_TEMPLATES
)


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    text: str


def collect_findings(root_dir: Path = ROOT_DIR) -> list[Finding]:
    findings: list[Finding] = []
    for scan_root in SCAN_ROOTS:
        base = root_dir / scan_root
        if not base.exists():
            continue
        patterns = TYPESCRIPT if scan_root == "spa-bff/src" else PYTHON
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(root_dir).as_posix()
            if relative in DESIGNATED_READERS or relative in ALLOWED_SCRIPTS:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            for number, line in enumerate(lines, start=1):
                if any(pattern.search(line) for pattern in patterns):
                    findings.append(Finding(relative, number, line.strip()))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    findings = collect_findings()
    if not findings:
        if not args.quiet:
            print(
                "[RUNTIME-ENV] every environment read lives in a designated module "
                f"({len(DESIGNATED_READERS)}) or an allowed script "
                f"({len(ALLOWED_SCRIPTS)} with a stated reason)."
            )
        return 0

    print(
        "[RUNTIME-ENV] environment labels read outside the designated modules:",
        file=sys.stderr,
    )
    for finding in findings:
        print(f"  {finding.path}:{finding.line}: {finding.text}", file=sys.stderr)
    print(
        "\nRoute the read through the shared rule instead: "
        "src/domain/password_policy.py (Python) or spa-bff/src/config.ts (BFF).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
