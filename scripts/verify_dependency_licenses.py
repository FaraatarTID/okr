#!/usr/bin/env python3
"""Verify dependency license policy for Python and Node dependencies."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CI_MODE = os.getenv("CI", "").lower() in {"1", "true", "yes"}

ALLOWED_LICENSES = {
    "0BSD",
    "Apache-2.0",
    "Apache Software License",
    "Apache Software License; MIT License",
    # Permissive model license used by minimatch and @isaacs/nonrecursive-glob-match
    # (root devDependencies, in scope now that the gate scans the root workspace lock).
    "BlueOak-1.0.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "BSD-3-Clause-Clear",
    "BSD License",
    "CC0-1.0",
    "GNU Library or Lesser General Public License (LGPL)",
    "ISC",
    "LGPL",
    "MIT",
    "MIT License",
    "MIT-0",
    "MPL-2.0",
    "Python-2.0",
    "Python Software Foundation License",
    "PSF",
    "PSF-2.0",
    "Unlicense",
}

# Python packages whose license is outside ALLOWED_LICENSES but has been accepted by name. Deliberately
# per-package and per-license rather than adding "LGPL-3.0-only" to ALLOWED_LICENSES, so a new
# package under that license still fails the gate and has to be looked at.
#
# psycopg / psycopg-binary (LGPL-3.0-only) replaced psycopg2-binary (LGPL with exceptions), which the
# generic "LGPL" entries above already admitted. Same license family, used as an unmodified
# dynamically imported library. This entry is a policy acceptance made by the change that swapped
# the driver. The repository owner confirmed the exception on 2026-09-30. That is a policy confirmation,
# not a legal review: none has been done, and if one is required it is still outstanding.
PYTHON_LICENSE_EXCEPTIONS: dict[str, frozenset[str]] = {
    "psycopg": frozenset({"LGPL-3.0-only"}),
    "psycopg-binary": frozenset({"LGPL-3.0-only"}),
}


def _python_license_accepted(package: str, license_name: str) -> bool:
    if _is_allowed_license_expr(_apply_license_aliases(license_name)):
        return True
    return license_name in PYTHON_LICENSE_EXCEPTIONS.get(package.lower(), frozenset())


LICENSE_EXCEPTIONS = {
    "npm": {
        "caniuse-lite": {"CC-BY-4.0", "no-restriction"},
        "@img/sharp-wasm32": {
            "Apache-2.0 AND LGPL-3.0-or-later AND MIT": "license-combo-known"
        },
        "@img/sharp-win32-arm64": {
            "Apache-2.0 AND LGPL-3.0-or-later": "license-combo-known"
        },
        "@img/sharp-win32-ia32": {
            "Apache-2.0 AND LGPL-3.0-or-later": "license-combo-known"
        },
        "@img/sharp-win32-x64": {
            "Apache-2.0 AND LGPL-3.0-or-later": "license-combo-known"
        },
        "@img/sharp-libvips-darwin-arm64": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-darwin-x64": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linux-arm": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linux-arm64": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linux-ppc64": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linux-riscv64": {
            "LGPL-3.0-or-later": "license-combo-known"
        },
        "@img/sharp-libvips-linux-s390x": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linux-x64": {"LGPL-3.0-or-later": "license-combo-known"},
        "@img/sharp-libvips-linuxmusl-arm64": {
            "LGPL-3.0-or-later": "license-combo-known"
        },
        "@img/sharp-libvips-linuxmusl-x64": {
            "LGPL-3.0-or-later": "license-combo-known"
        },
    }
}


# pip-licenses 6.x reports one package as "; "-joined descriptors
# ("MPL-2.0; Mozilla Public License 2.0 (MPL 2.0)"), where 5.x reported only the
# classifier. These aliases map the human-readable labels used by the reporter
# back to the SPDX identifiers the policy already allows, so a reporter upgrade
# does not change the verdict. They apply to the Python scan only: the npm scan
# reads SPDX identifiers from package-lock.json and needs no translation.
LICENSE_ALIASES: dict[str, str] = {
    "Apache 2.0": "Apache-2.0",
    "Apache License": "Apache-2.0",
    "Apache License, Version 2.0": "Apache-2.0",
    "Apache Software License": "Apache-2.0",
    "BSD": "BSD License",
    "MIT License": "MIT",
    "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0",
    "Mozilla Public License Version 2.0": "MPL-2.0",
    "PSFL": "PSF",
    "Python Software Foundation License": "PSF",
}

# Some distributions put the whole license body in the metadata "License" field
# (pip-api ships all of Apache-2.0 there). A body is recognised by shape only and
# is never trusted as an identifier: the package is re-evaluated from
# pip-licenses' classifier source instead, which keeps the gate fail-closed.
LICENSE_TEXT_MIN_LENGTH = 200


def _is_allowed_license_component(component: str) -> bool:
    expr = component.strip()
    while expr.startswith("(") and expr.endswith(")"):
        expr = expr[1:-1].strip()
    if expr in ALLOWED_LICENSES:
        return True
    for separator in (" OR ", " AND "):
        if separator in expr:
            return all(
                _is_allowed_license_component(part) for part in expr.split(separator)
            )
    return False


def _is_allowed_license_expr(license_name: str) -> bool:
    """Every "; "-joined descriptor of a package must be permitted."""
    components = [part for part in license_name.split(";") if part.strip()]
    if not components:
        return False
    return all(_is_allowed_license_component(part) for part in components)


def _apply_license_aliases(license_name: str) -> str:
    """Rewrite the reporter's human-readable labels to SPDX identifiers."""
    parts: list[str] = []
    for part in license_name.split(";"):
        compact = " ".join(part.split())
        if compact:
            parts.append(LICENSE_ALIASES.get(compact, compact))
    return "; ".join(parts)


def _has_license_text(value: str) -> bool:
    return any(
        len(part.strip()) >= LICENSE_TEXT_MIN_LENGTH and "\n" in part
        for part in value.split(";")
    )


@dataclass(frozen=True)
class LicenseFinding:
    scope: str
    package: str
    license_name: str
    detail: str


def _normalize_license(value: str) -> str:
    if not isinstance(value, str):
        return "unknown"
    normalized = value.strip()
    if normalized in {
        "Mozilla Public License 2.0 (MPL 2.0)",
        "Mozilla Public License Version 2.0",
    }:
        return "MPL-2.0"
    if normalized.startswith("Mozilla Public License") and "MPL 2.0" in normalized:
        return "MPL-2.0"
    if "/" in normalized and normalized.upper().startswith("SEE LICENSE"):
        return "SEE LICENSE"
    return normalized


def _pip_licenses_rows(source: str) -> list[dict]:
    completed = subprocess.run(
        [
            "pip-licenses",
            "--format=json",
            f"--from={source}",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"pip-licenses failed: {completed.stderr or completed.stdout}"
        )

    try:
        rows = json.loads(completed.stdout or "[]")
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"pip-licenses returned non-JSON output: {exc}") from exc
    if not isinstance(rows, list):
        raise RuntimeError("pip-licenses returned an unexpected JSON payload")
    return rows


def _run_pip_licenses() -> list[LicenseFinding]:
    if not shutil.which("pip-licenses"):
        raise RuntimeError(
            "pip-licenses is unavailable. Install with: python -m pip install pip-licenses."
        )

    rows = _pip_licenses_rows("mixed")
    classifiers: dict[str, str] | None = None
    findings: list[LicenseFinding] = []
    for row in rows:
        package = str(row.get("Name", "unknown"))
        license_name = _normalize_license(str(row.get("License", "unknown")))
        if _python_license_accepted(package, license_name):
            continue

        detail = "not in allowed license policy"
        if _has_license_text(license_name):
            # The metadata embedded a license body instead of an identifier.
            # Never read the body as a license: ask the reporter for the
            # classifier metadata, which is a label, and evaluate that instead.
            if classifiers is None:
                classifiers = {
                    str(classifier_row.get("Name", "unknown")): str(
                        classifier_row.get("License", "unknown")
                    )
                    for classifier_row in _pip_licenses_rows("classifier")
                }
            license_name = _normalize_license(classifiers.get(package, "unknown"))
            detail = "embedded license text rejected; classifier not in allowed policy"
            if _python_license_accepted(package, license_name):
                continue

        findings.append(
            LicenseFinding(
                scope="backend-python",
                package=package,
                license_name=license_name,
                detail=detail,
            )
        )
    return findings


def _run_npm_lock_scan(
    lockfile_relative: str = "package-lock.json",
) -> list[LicenseFinding]:
    # spa-bff and spa-web are npm workspaces of this repository, so one root
    # lockfile describes both dependency trees.
    lock_path = ROOT / lockfile_relative
    if not lock_path.exists():
        raise RuntimeError(f"Missing lockfile: {lock_path.relative_to(ROOT)}")

    payload = json.loads(lock_path.read_text(encoding="utf-8"))
    packages = payload.get("packages")
    if not isinstance(packages, dict):
        raise RuntimeError(f"Unexpected package-lock format for {lockfile_relative}")

    findings: list[LicenseFinding] = []
    for name, meta in packages.items():
        if not isinstance(meta, dict) or name == "":
            continue
        license_name = _normalize_license(str(meta.get("license", "unknown")))
        if license_name == "unknown":
            continue
        package_name = (
            name.removeprefix("node_modules/")
            if name.startswith("node_modules/")
            else name
        )
        allowed_for_package = LICENSE_EXCEPTIONS.get("npm", {}).get(package_name)
        if (
            (license_name not in ALLOWED_LICENSES)
            and (not _is_allowed_license_expr(license_name))
            and not allowed_for_package
        ):
            findings.append(
                LicenseFinding(
                    scope="npm",
                    package=package_name,
                    license_name=license_name,
                    detail="not in allowed license policy",
                )
            )
    return findings


def _summarize(findings: list[LicenseFinding]) -> None:
    if not findings:
        print("Dependency license checks completed with no violations.")
        return

    print("Dependency license policy violations detected:")
    for finding in findings:
        print(
            "- "
            f"{finding.scope}: {finding.package} ({finding.license_name}) "
            f"{finding.detail}"
        )


def main() -> int:
    findings: list[LicenseFinding] = []
    unavailable = False

    try:
        findings.extend(_run_pip_licenses())
    except RuntimeError as exc:
        unavailable = True
        if CI_MODE:
            raise RuntimeError(f"Python license scan unavailable in CI: {exc}")
        print(f"[WARN] Python license scan skipped: {exc}")

    try:
        findings.extend(_run_npm_lock_scan())
    except RuntimeError as exc:
        unavailable = True
        if CI_MODE:
            raise RuntimeError(f"Node license scan unavailable in CI: {exc}")
        print(f"[WARN] Node license scan skipped: {exc}")

    _summarize(findings)

    if findings:
        return 1

    if unavailable:
        print(
            "Dependency license checks completed with warnings (some scans unavailable)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
