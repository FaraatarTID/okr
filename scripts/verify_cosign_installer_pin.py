#!/usr/bin/env python3
"""Keep every sigstore/cosign-installer pin immutable, single and honest.

Cosign signs the release images and verifies them again during rollback, so the
installer a workflow runs is part of the trust boundary. Three things therefore
have to hold for every workflow that installs it:

* the reference is a full 40-character commit, because tags and short SHAs are
  mutable and an action can be re-pointed after review;
* it carries a ``# vX.Y.Z`` annotation, so a reviewer can see what the commit is
  meant to be;
* every workflow uses the *same* commit, so signing and verification cannot
  drift apart.

Those invariants need no network, so PR CI enforces them and a Dependabot bump
that moves all pins together passes on its own. The one thing CI cannot check
offline is whether the annotated tag still resolves to that commit, so the
scheduled ``cosign-health`` run passes ``--verify-tags`` to compare against the
upstream tag.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / ".github" / "workflows"

# Every workflow that installs Cosign, and nothing else: a new consumer has to
# be registered here so the single-commit invariant covers it too.
REQUIRED_WORKFLOWS: tuple[str, ...] = (
    "cosign-health.yml",
    "promote-production.yml",
    "publish-ghcr.yml",
    "rollback-production.yml",
    "verify-ghcr-signatures.yml",
)

PIN_RE = re.compile(
    r"^(?:-\s+)?uses:\s+sigstore/cosign-installer@(?P<ref>[^\s#]+)"
    r"(?:\s+#\s*(?P<version>\S+))?$"
)
VERSION_RE = re.compile(r"^v\d+\.\d+\.\d+$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
TAG_REF_API = (
    "https://api.github.com/repos/sigstore/cosign-installer/git/ref/tags/{tag}"
)


@dataclass(frozen=True)
class Pin:
    workflow: str
    line: int
    ref: str
    version: str | None

    @property
    def location(self) -> str:
        return f"{self.workflow}:{self.line}"


def find_pins(path: Path) -> list[Pin]:
    """Every installer reference in one workflow file, in file order."""
    pins: list[Pin] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = PIN_RE.match(line.strip())
        if match is None:
            continue
        pins.append(
            Pin(
                workflow=path.name,
                line=number,
                ref=match.group("ref"),
                version=match.group("version"),
            )
        )
    return pins


def collect_pins(workflow_dir: Path = WORKFLOW_DIR) -> list[Pin]:
    pins: list[Pin] = []
    for path in sorted(workflow_dir.glob("*.yml")) + sorted(
        workflow_dir.glob("*.yaml")
    ):
        pins.extend(find_pins(path))
    return pins


def structural_problems(
    pins: list[Pin], required: tuple[str, ...] = REQUIRED_WORKFLOWS
) -> list[str]:
    """Violations that need no network, so they can block pull requests."""
    problems: list[str] = []
    by_workflow: dict[str, list[Pin]] = defaultdict(list)
    for pin in pins:
        by_workflow[pin.workflow].append(pin)

    for name in required:
        if not by_workflow.get(name):
            problems.append(f"{name}: does not install sigstore/cosign-installer")
    for name in sorted(by_workflow):
        if name not in required:
            problems.append(
                f"{name}: installs sigstore/cosign-installer but is not registered "
                "in REQUIRED_WORKFLOWS"
            )

    for pin in pins:
        if not COMMIT_RE.fullmatch(pin.ref):
            problems.append(
                f"{pin.location}: ref {pin.ref!r} is not a full 40-character commit "
                "SHA; tags and short SHAs can be re-pointed after review"
            )
        if pin.version is None:
            problems.append(
                f"{pin.location}: missing the '# vX.Y.Z' annotation next to the commit"
            )
        elif not VERSION_RE.fullmatch(pin.version):
            problems.append(
                f"{pin.location}: annotation {pin.version!r} is not a vX.Y.Z release tag"
            )

    refs = {pin.ref for pin in pins}
    if len(refs) > 1:
        problems.append(
            "the installer commit diverges across workflows: " + ", ".join(sorted(refs))
        )
    versions = {pin.version for pin in pins if pin.version is not None}
    if len(versions) > 1:
        problems.append(
            "the '# vX.Y.Z' annotations diverge across workflows: "
            + ", ".join(sorted(versions))
        )
    return problems


def _open(request: urllib.request.Request) -> object:
    """Default opener, kept separate so tests can inject a fake one."""
    return urllib.request.urlopen(request, timeout=20)  # noqa: S310 - fixed https URL


def tag_commit(tag: str, *, opener=_open) -> str:
    """The commit a release tag resolves to, following annotated tag objects."""
    request = _github_request(TAG_REF_API.format(tag=tag))
    with opener(request) as response:
        payload = json.loads(response.read())
    target = payload.get("object") or {}
    if target.get("type") == "tag":
        with opener(_github_request(str(target.get("url")))) as response:
            payload = json.loads(response.read())
        target = payload.get("object") or {}
    return str(target.get("sha") or "")


def _github_request(url: str) -> urllib.request.Request:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "okr-cosign-installer-pin",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    # S310: the URL is our own https constant, or the tag-object URL that the
    # public API returned for the tag we just asked about.
    return urllib.request.Request(url, headers=headers)  # noqa: S310


def tag_problems(pins: list[Pin], *, resolver=tag_commit) -> list[str]:
    """Compare each annotation with upstream. Needs network, so it is opt-in."""
    problems: list[str] = []
    annotations = sorted(
        {(pin.version, pin.ref) for pin in pins if pin.version is not None}
    )
    for version, ref in annotations:
        if version is None:
            continue
        try:
            actual = resolver(version)
        except (OSError, ValueError) as exc:
            problems.append(f"{version}: cannot resolve the tag ({exc})")
            continue
        if actual != ref:
            problems.append(
                f"{version}: pinned commit {ref} is not the commit behind {version} "
                f"({actual or 'unresolved'})"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow-dir", type=Path, default=WORKFLOW_DIR)
    parser.add_argument(
        "--verify-tags",
        action="store_true",
        help="also confirm each annotation still resolves to that release tag "
        "(requires network access; PR CI leaves this off)",
    )
    args = parser.parse_args(argv)

    pins = collect_pins(args.workflow_dir)
    problems = structural_problems(pins)
    if not problems and args.verify_tags:
        problems = tag_problems(pins)
    if problems:
        print("[COSIGN-PIN] cosign-installer pin violations detected:")
        for problem in problems:
            print(f"- {problem}")
        return 1

    versions = sorted({pin.version for pin in pins if pin.version is not None})
    print(
        f"[COSIGN-PIN] {len(pins)} pins across {len({pin.workflow for pin in pins})} "
        f"workflows agree on {versions[0]} ({pins[0].ref})."
    )
    if args.verify_tags:
        print("[COSIGN-PIN] tag resolution matches the pinned commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
