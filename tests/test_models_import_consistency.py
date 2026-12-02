from __future__ import annotations

import ast
import os
from pathlib import Path

# Directories that cannot hold shipped code are pruned by construction rather
# than by a list of known caches: every dot-directory (VCS, virtualenvs, tool
# caches, CI state) plus the git-ignored scratch areas. A cache appearing or
# disappearing on a developer machine must not change what this scan sees -
# otherwise the gate cries wolf locally, and the tempting "fix" is to delete the
# cache, which is exactly when a real violation would go unnoticed.
_SKIPPED_NAMES = {"node_modules", "__pycache__", "venv", "tmp"}


def collect_python_files(root: Path) -> list[Path]:
    """Enumerate the Python files the scan owns, deterministically.

    Dot-directories are pruned by construction rather than by a list of known
    caches: no shipped source lives in one (the tree's code sits under ``src``,
    ``backend_app``, ``scripts``, ``tests``, ``alembic`` and ``deploy``), and
    untracked cache code cannot ship. If a future package needs a dot-directory,
    this rule has to be revisited deliberately rather than by appending one more
    cache name.
    """
    collected: list[Path] = []
    for directory, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            name
            for name in dirnames
            if not name.startswith(".") and name not in _SKIPPED_NAMES
        )
        collected.extend(
            Path(directory, filename)
            for filename in sorted(filenames)
            if filename.endswith(".py")
        )
    return collected


def model_import_issues(py_files: list[Path], root: Path) -> list[str]:
    """Report any file that imports the models module by a bare path."""
    issues: list[str] = []

    for path in py_files:
        rel = path.relative_to(root)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = str(node.module or "")
                if module == "models":
                    issues.append(
                        f"{rel}:{node.lineno} imports models via `{module}`; use `src.models` only"
                    )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    name = str(alias.name or "")
                    if name == "models":
                        issues.append(
                            f"{rel}:{node.lineno} imports `{name}`; use `src.models` only"
                        )

    return issues


def test_models_import_path_is_consistent() -> None:
    """Prevent mapper collisions from mixed module import paths."""
    root = Path(__file__).resolve().parents[1]

    issues = model_import_issues(collect_python_files(root), root)

    assert not issues, "Model import path inconsistency detected:\n" + "\n".join(issues)


def test_a_stray_cache_directory_cannot_change_the_scan(tmp_path: Path) -> None:
    """The scan is hermetic: local caches must not alter its verdict."""

    package = tmp_path / "pkg"
    package.mkdir()
    (package / "ok.py").write_text("from src.models import User\n", encoding="utf-8")

    for stray in (
        ".uv-cache/requests",
        ".mypy_cache/3.11",
        "tmp/scratch",
        "node_modules/pkg",
        "__pycache__",
    ):
        directory = tmp_path / stray
        directory.mkdir(parents=True)
        (directory / "bad.py").write_text("from models import User\n", encoding="utf-8")

    collected = collect_python_files(tmp_path)

    assert [path.relative_to(tmp_path).as_posix() for path in collected] == [
        "pkg/ok.py"
    ]
    assert model_import_issues(collected, tmp_path) == []


def test_a_real_violation_is_still_detected(tmp_path: Path) -> None:
    """The pruning above must not turn the gate into a no-op."""

    package = tmp_path / "pkg"
    package.mkdir()
    (package / "bad.py").write_text("import models\n", encoding="utf-8")

    issues = model_import_issues(collect_python_files(tmp_path), tmp_path)

    assert len(issues) == 1
    assert "imports `models`" in issues[0]
