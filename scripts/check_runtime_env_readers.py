#!/usr/bin/env python3
"""Fail when a module reads the environment label outside the designated modules.

#297 was a second and a third detector of "is this production": the backend settings
kept an allow-list, and the BFF had a third rule keyed off ``NODE_ENV``. This gate
stops a fourth from appearing by requiring every read of ``OKR_ENV``,
``OKR_RUNTIME_ENV`` and ``NODE_ENV`` to live in the module that owns the rule.

Designated readers:

* ``src/domain/password_policy.py`` - the Python rule.
* ``spa-bff/src/config.ts`` - the BFF rule.

Tests, scripts and workflow files arrange the environment; they are not the runtime
surface. ``spa-web`` is out of scope because ``NODE_ENV`` is idiomatic in Next.js.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]

SCAN_ROOTS = ("backend_app", "src", "alembic", "spa-bff/src")
DESIGNATED_READERS = {"src/domain/password_policy.py", "spa-bff/src/config.ts"}
ENV_NAMES = ("OKR_ENV", "OKR_RUNTIME_ENV", "NODE_ENV")

_PYTHON_TEMPLATES = (
    r'os\.getenv\(\s*"(?:{names})"',
    r'os\.environ\.get\(\s*"(?:{names})"',
    r'os\.environ\[\s*"(?:{names})"\s*\]',
    r'get_config_value\(\s*"(?:{names})"',
    r'get_bool_config\(\s*"(?:{names})"',
)
_TYPESCRIPT_TEMPLATES = (
    r"\benv\.(?:{names})\b",
    r"\bprocess\.env\.(?:{names})\b",
)

_NAMES = "|".join(ENV_NAMES)
PYTHON = tuple(
    re.compile(template.format(names=_NAMES)) for template in _PYTHON_TEMPLATES
)
TYPESCRIPT = tuple(
    re.compile(template.format(names=_NAMES)) for template in _TYPESCRIPT_TEMPLATES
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
            if relative in DESIGNATED_READERS:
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
                f"({len(DESIGNATED_READERS)} allowed)."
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
