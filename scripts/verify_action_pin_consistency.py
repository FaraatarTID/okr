#!/usr/bin/env python3
"""Keep hash-pinned actions immutable, single and honestly annotated.

Choosing *which* actions must be hash-pinned and checking that a ``# vX.Y.Z``
annotation still resolves upstream are both covered by zizmor
(``unpinned-uses`` and ``ref-version-mismatch``), so they are not repeated here.

Two things no off-the-shelf audit covers are enforced by this gate:

* every reference to a hash-pinned action uses the *same* commit, because two
  workflows running different tool versions is a semantic break - publishing an
  image with one Cosign and verifying it with another - that per-line policies
  cannot see;
* every registered workflow installs Cosign, because the release pipeline signs
  images and verifies them again during rollback, so a workflow that stops
  installing it silently breaks the chain rather than looking untidy.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / ".github" / "workflows"

# Workflows that must all install Cosign: the signer, the verifier, the
# promotion and rollback paths, and the weekly health check.
COSIGN_ACTION = "sigstore/cosign-installer"
REQUIRED_COSIGN_WORKFLOWS: tuple[str, ...] = (
    "cosign-health.yml",
    "promote-production.yml",
    "publish-ghcr.yml",
    "rollback-production.yml",
    "verify-ghcr-signatures.yml",
)

USE_RE = re.compile(
    r"^(?:-\s+)?uses:\s+(?P<action>[^@\s]+)@(?P<ref>[^\s#]+)"
    r"(?:\s+#\s*(?P<version>\S+))?$"
)
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")


@dataclass(frozen=True)
class Reference:
    workflow: str
    line: int
    action: str
    ref: str
    version: str | None

    @property
    def location(self) -> str:
        return f"{self.workflow}:{self.line}"

    @property
    def hash_pinned(self) -> bool:
        return COMMIT_RE.fullmatch(self.ref) is not None


def find_references(path: Path) -> list[Reference]:
    """Every `uses:` reference in one workflow file, in file order."""
    references: list[Reference] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = USE_RE.match(line.strip())
        if match is None:
            continue
        references.append(
            Reference(
                workflow=path.name,
                line=number,
                action=match.group("action"),
                ref=match.group("ref"),
                version=match.group("version"),
            )
        )
    return references


def collect_references(workflow_dir: Path = WORKFLOW_DIR) -> list[Reference]:
    references: list[Reference] = []
    for path in sorted(workflow_dir.glob("*.yml")) + sorted(
        workflow_dir.glob("*.yaml")
    ):
        references.extend(find_references(path))
    return references


def pin_problems(references: list[Reference]) -> list[str]:
    """A hash-pinned action must be hash-pinned, annotated and identical everywhere."""
    problems: list[str] = []
    by_action: dict[str, list[Reference]] = defaultdict(list)
    for reference in references:
        by_action[reference.action].append(reference)

    for action, group in sorted(by_action.items()):
        pinned = [reference for reference in group if reference.hash_pinned]
        if not pinned:
            continue
        for reference in group:
            if not reference.hash_pinned:
                problems.append(
                    f"{reference.location}: {action} is hash-pinned elsewhere but "
                    f"uses {reference.ref!r} here, so it follows a movable tag"
                )
            elif reference.version is None:
                problems.append(
                    f"{reference.location}: {action} is hash-pinned without a "
                    "'# vX.Y.Z' annotation"
                )
            elif not VERSION_RE.fullmatch(reference.version):
                problems.append(
                    f"{reference.location}: {action} annotation "
                    f"{reference.version!r} is not a vX.Y.Z release tag"
                )

        commits = {reference.ref for reference in pinned}
        if len(commits) > 1:
            problems.append(
                f"{action}: the pinned commit diverges across workflows: "
                + ", ".join(sorted(commits))
            )
        versions = {reference.version for reference in pinned if reference.version}
        if len(versions) > 1:
            problems.append(
                f"{action}: the '# vX.Y.Z' annotations diverge across workflows: "
                + ", ".join(sorted(versions))
            )
    return problems


def coverage_problems(
    references: list[Reference],
    action: str = COSIGN_ACTION,
    required: tuple[str, ...] = REQUIRED_COSIGN_WORKFLOWS,
) -> list[str]:
    """Every registered workflow must install the signer, and nothing else may."""
    installed = {
        reference.workflow for reference in references if reference.action == action
    }
    problems = [
        f"{name}: does not install {action}"
        for name in required
        if name not in installed
    ]
    problems.extend(
        f"{name}: installs {action} but is not registered in REQUIRED_COSIGN_WORKFLOWS"
        for name in sorted(installed - set(required))
    )
    return problems


def audit(workflow_dir: Path = WORKFLOW_DIR) -> list[str]:
    references = collect_references(workflow_dir)
    return pin_problems(references) + coverage_problems(references)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow-dir", type=Path, default=WORKFLOW_DIR)
    args = parser.parse_args(argv)

    problems = audit(args.workflow_dir)
    if problems:
        print("[ACTION-PINS] hash-pinned action violations detected:")
        for problem in problems:
            print(f"- {problem}")
        return 1

    references = collect_references(args.workflow_dir)
    pinned = [reference for reference in references if reference.hash_pinned]
    versions = sorted({reference.version or "?" for reference in pinned})
    print(
        f"[ACTION-PINS] {len(pinned)} hash-pinned references across "
        f"{len({reference.workflow for reference in pinned})} workflows agree on "
        f"{' and '.join(versions)}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
