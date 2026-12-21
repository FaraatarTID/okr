#!/usr/bin/env python3
"""Validate docs navigation links and relative Markdown links."""

from __future__ import annotations

import re
import subprocess
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ROOT_README = (ROOT / "README.md").resolve()
HQ_LINK_RE = re.compile(
    r"^Documentation HQ:\s*\[README\]\((?P<link>[^)]+)\)\s*$",
    re.MULTILINE,
)
_MD_LINK_RE = re.compile(r"!?\[[^\]]*\]\((?P<link>[^)]+)\)")
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
_INLINE_CODE_RE = re.compile(r"(`+)([^`\n]*?)\1")
_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_EXCLUDED_LINK_PREFIXES = (".github/", "docs/archive/", "docs/superpowers/")


def _git_ls_files() -> list[str] | None:
    """Return tracked repository paths, or None when git is unavailable."""
    try:
        output = subprocess.check_output(
            ["git", "ls-files"],
            cwd=ROOT,
            text=True,
        )
    except Exception:
        return None
    return [line.strip() for line in output.splitlines() if line.strip()]


def _tracked_markdown_files(tracked_files: list[str] | None) -> list[Path]:
    """Return tracked markdown files in the repository."""
    if tracked_files is None:
        return sorted(p.resolve() for p in ROOT.rglob("*.md") if ".git" not in p.parts)
    files: list[Path] = []
    for rel in tracked_files:
        if not rel.endswith(".md"):
            continue
        path = (ROOT / rel).resolve()
        # Skip tracked docs that are currently deleted in the working tree.
        # This keeps local checks stable before `git add -A`.
        if path.exists():
            files.append(path)
    return files


def _clean_link_target(link: str) -> str:
    """Strip optional anchor/query suffixes from markdown links."""
    return link.split("#", 1)[0].split("?", 1)[0].strip()


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _expected_readme_link(doc_path: Path) -> str:
    return os.path.relpath(ROOT_README, doc_path.parent).replace("\\", "/")


def _iter_markdown_links(text: str):
    """Yield (line number, target) for links outside fenced code blocks."""
    fence_character = ""
    fence_length = 0
    for line_number, line in enumerate(text.splitlines(), start=1):
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not fence_character:
                fence_character, fence_length = marker[0], len(marker)
            elif marker[0] == fence_character and len(marker) >= fence_length:
                fence_character = ""
            continue
        if fence_character:
            continue
        line = _INLINE_CODE_RE.sub("", line)
        for match in _MD_LINK_RE.finditer(line):
            yield line_number, match.group("link").strip()


def _normalize_link_target(link: str) -> str:
    target = link.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1].strip()
    elif " " in target:
        target = target.split(None, 1)[0]
    return _clean_link_target(target)


def _is_historical_doc(doc: Path) -> bool:
    try:
        relative = doc.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return False
    return relative.startswith(_EXCLUDED_LINK_PREFIXES)


def _tracked_paths(tracked_files: list[str] | None) -> set[str] | None:
    """Return tracked files and their parent directories, relative to the repo."""
    if tracked_files is None:
        return None
    tracked: set[str] = set()
    for path in tracked_files:
        tracked.add(path)
        parent = path.rpartition("/")[0]
        while parent:
            tracked.add(parent)
            parent = parent.rpartition("/")[0]
    return tracked


def _validate_relative_links(
    files: list[Path], tracked_paths: set[str] | None
) -> list[str]:
    """Validate local Markdown links in live documentation.

    Historical archives and planning notes are excluded because they deliberately
    reference files that have since been retired.
    """
    errors: list[str] = []
    for doc in files:
        if _is_historical_doc(doc):
            continue
        try:
            text = doc.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for line_number, raw_link in _iter_markdown_links(text):
            target = _normalize_link_target(raw_link)
            if (
                not target
                or target.startswith("#")
                or target.startswith("//")
                or _SCHEME_RE.match(target)
            ):
                continue
            if target.startswith("/"):
                resolved = (ROOT / target.lstrip("/")).resolve()
            else:
                resolved = (doc.parent / target).resolve()
            if not resolved.exists():
                errors.append(
                    f"{_display_path(doc)}:{line_number}: link '{raw_link}' does not "
                    f"resolve to an existing path ({_display_path(resolved)})."
                )
                continue
            try:
                relative = resolved.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            tracked = relative == "." or (
                tracked_paths is not None and relative in tracked_paths
            )
            if tracked_paths is not None and not tracked:
                errors.append(
                    f"{_display_path(doc)}:{line_number}: link '{raw_link}' resolves "
                    f"to an untracked path ({_display_path(resolved)})."
                )
    return errors


def _validate_hq_targets(readme_text: str) -> list[str]:
    """Validate local links listed inside the README Documentation HQ section."""
    start_marker = "## Documentation HQ"
    end_marker = "## Deployment Intent"
    start = readme_text.find(start_marker)
    if start < 0:
        return []
    end = readme_text.find(end_marker, start + len(start_marker))
    section = readme_text[start:] if end < 0 else readme_text[start:end]

    errors: list[str] = []
    link_re = re.compile(r"\[[^\]]+\]\((?P<link>[^)]+)\)")
    for match in link_re.finditer(section):
        link = match.group("link").strip()
        target = _clean_link_target(link)
        if not target or target.startswith(("http://", "https://", "#")):
            continue
        resolved = (ROOT_README.parent / target).resolve()
        if not resolved.exists():
            errors.append(
                f"README.md Documentation HQ link '{link}' does not resolve "
                f"to an existing path ({_display_path(resolved)})."
            )
    return errors


def validate() -> int:
    errors: list[str] = []
    tracked_files = _git_ls_files()
    files = _tracked_markdown_files(tracked_files)

    if not ROOT_README.exists():
        print("ERROR: README.md not found at repository root.")
        return 1

    readme_text = ROOT_README.read_text(encoding="utf-8")
    if "## Documentation HQ" not in readme_text:
        errors.append("README.md is missing the '## Documentation HQ' section.")
    errors.extend(_validate_hq_targets(readme_text))
    errors.extend(_validate_relative_links(files, _tracked_paths(tracked_files)))

    for doc in files:
        if doc == ROOT_README:
            continue

        try:
            text = doc.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{_display_path(doc)}: not valid UTF-8 text.")
            continue

        match = HQ_LINK_RE.search(text)
        if not match:
            errors.append(
                f"{_display_path(doc)}: missing "
                "'Documentation HQ: [README](...)' backlink."
            )
            continue

        link = match.group("link").strip()
        target = _clean_link_target(link)
        if not target:
            errors.append(f"{_display_path(doc)}: backlink target is empty.")
            continue
        if target.startswith(("http://", "https://")):
            errors.append(
                f"{_display_path(doc)}: backlink must be relative, got '{link}'."
            )
            continue

        resolved_target = (doc.parent / target).resolve()
        if resolved_target != ROOT_README:
            expected = _expected_readme_link(doc)
            errors.append(
                f"{_display_path(doc)}: backlink points to '{link}' "
                f"(resolves to {_display_path(resolved_target)}), "
                f"expected '{expected}'."
            )

    if errors:
        print("Documentation HQ link check failed:")
        for err in errors:
            print(f" - {err}")
        return 1

    print(
        f"Documentation link check passed ({len(files)} markdown files scanned; "
        "relative links verified)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(validate())
