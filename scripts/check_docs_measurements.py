#!/usr/bin/env python3
"""Keep the measured figures in the docs equal to the tree that produces them.

Two documentation blocks are generated, not typed:

`facade-cost` in `docs/compatibility-callers.md`
    How far `backend_app.main` still is from being removable: the test patch sites that
    target its names, per module that reads it through the facade.

`lint-baseline` in `docs/ruff-baseline.md`
    The size of the `BLE`/`S` ratchet recorded in `tests/ruff_baseline.json`.

Both figures were historically restated in prose and then went stale for weeks, because a
prose sentence has no way to notice that the measurement moved. The blocks are delimited by
`<!-- measured:<name>:start -->` / `<!-- measured:<name>:end -->` and this script is the only
thing that should edit them.

Usage:
    python scripts/check_docs_measurements.py
    python scripts/check_docs_measurements.py --write

`--check` (the default) prints a unified diff and exits non-zero when a block and the tree
disagree. `--write` regenerates the blocks in place.

Nothing here runs ruff, pytest or any subprocess: the counts are arithmetic over files that
are already committed, so the check is cheap enough to run in any lane.
"""

from __future__ import annotations

import argparse
import ast
import collections
import dataclasses
import difflib
import json
import sys
import textwrap
from pathlib import Path
from typing import Callable, TypedDict

ROOT = Path(__file__).resolve().parents[1]

# Modules that still reach the facade, in the order the table lists them.
FACADE_TARGETS: tuple[tuple[str, str], ...] = (
    ("`main_runtime_helpers.py`", "backend_app/main_runtime_helpers.py"),
    ("`main_workflow_handlers.py`", "backend_app/main_workflow_handlers.py"),
    ("`main_mutation_handlers.py`", "backend_app/main_mutation_handlers.py"),
    (
        "`read_query_helpers.py` (not in the first inventory)",
        "backend_app/read_query_helpers.py",
    ),
    ("`read_queries/*`", "backend_app/read_queries"),
    ("`routers/*`", "backend_app/routers"),
)

# A function that receives the facade as a parameter is still a facade reader; three of the
# six targets above never import it.
FACADE_PARAM_NAMES = frozenset({"main", "backend_main", "main_module"})

# How tests bind the facade before patching an attribute on it.
TEST_PATCH_ALIASES = frozenset({"backend_main", "main", "main_module", "_backend_main"})

TOP_NAMES = 4


@dataclasses.dataclass(frozen=True)
class FacadeRow:
    label: str
    names_read: int
    names_patched: int
    patch_sites: int


@dataclasses.dataclass(frozen=True)
class FacadeCost:
    rows: tuple[FacadeRow, ...]
    total_sites: int
    distinct_names: int
    test_files: int
    multi_line_sites: int
    delattr_sites: int
    alias_counts: dict[str, int]
    row_site_sum: int
    covered_sites: int
    uncovered_sites: int
    top_owned_name: str
    top_owned_count: int
    most_patched: tuple[tuple[str, int], ...]


# ---------------------------------------------------------------------------
# facade reads
# ---------------------------------------------------------------------------


def _is_resolver_call(node: ast.AST) -> bool:
    """`_resolve_backend_main()` and any sibling zero-argument accessor."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        name = func.id
    elif isinstance(func, ast.Attribute):
        name = func.attr
    else:
        return False
    return name.startswith("_resolve_") and "main" in name


def _facade_refs(tree: ast.Module) -> set[str]:
    """Names bound to the facade module anywhere in one file."""
    refs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "backend_app.main":
                    refs.add(alias.asname or "backend_app.main")
        elif isinstance(node, ast.ImportFrom) and node.module == "backend_app":
            for alias in node.names:
                if alias.name == "main":
                    refs.add(alias.asname or "main")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = node.args
            for arg in (*args.posonlyargs, *args.args, *args.kwonlyargs):
                if arg.arg in FACADE_PARAM_NAMES:
                    refs.add(arg.arg)
            for extra in (args.vararg, args.kwarg):
                if extra is not None and extra.arg in FACADE_PARAM_NAMES:
                    refs.add(extra.arg)
        elif isinstance(node, ast.Assign) and _is_resolver_call(node.value):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    refs.add(target.id)
    refs.discard("backend_app.main")
    return refs


def names_read_through_facade(path: Path) -> collections.Counter[str]:
    """Attribute names one module or router reads through the facade."""
    found: collections.Counter[str] = collections.Counter()
    if path.is_dir():
        sources = sorted(path.glob("*.py"))
    else:
        sources = [path]
    for source in sources:
        tree = ast.parse(source.read_text(encoding="utf-8"))
        refs = _facade_refs(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name) and node.value.id in refs:
                    found[node.attr] += 1
                elif _is_resolver_call(node.value):
                    found[node.attr] += 1
            elif isinstance(node, ast.Call):
                func = node.func
                if not (isinstance(func, ast.Name) and func.id == "getattr"):
                    continue
                if len(node.args) < 2:
                    continue
                target, name = node.args[0], node.args[1]
                if isinstance(name, ast.Constant) and isinstance(name.value, str):
                    if (
                        isinstance(target, ast.Name) and target.id in refs
                    ) or _is_resolver_call(target):
                        found[name.value] += 1
    return found


# ---------------------------------------------------------------------------
# test patch sites
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class PatchSites:
    by_name: collections.Counter[str]
    by_alias: collections.Counter[str]
    files: frozenset[str]
    multi_line: int
    delattr: int


def collect_patch_sites() -> PatchSites:
    """Every `monkeypatch.setattr(facade_alias, "<name>", ...)` under `tests/`."""
    by_name: collections.Counter[str] = collections.Counter()
    by_alias: collections.Counter[str] = collections.Counter()
    files: set[str] = set()
    multi_line = 0
    delattr = 0

    for source in sorted((ROOT / "tests").rglob("*.py")):
        try:
            tree = ast.parse(source.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover - the suite parses these already
            continue
        aliases = set(TEST_PATCH_ALIASES)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "backend_app.main":
                        aliases.add(alias.asname or "backend_app.main")
            elif isinstance(node, ast.ImportFrom) and node.module == "backend_app.main":
                for alias in node.names:
                    aliases.add(alias.asname or alias.name)
        aliases.discard("backend_app.main")

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if not (
                isinstance(func, ast.Attribute) and func.attr in {"setattr", "delattr"}
            ):
                continue
            if not (
                isinstance(func.value, ast.Name) and func.value.id == "monkeypatch"
            ):
                continue
            if len(node.args) < 2:
                continue
            target, name = node.args[0], node.args[1]
            if not (isinstance(target, ast.Name) and target.id in aliases):
                continue
            if not (isinstance(name, ast.Constant) and isinstance(name.value, str)):
                continue
            if func.attr == "delattr":
                delattr += 1
                continue
            by_name[name.value] += 1
            by_alias[target.id] += 1
            files.add(source.relative_to(ROOT).as_posix())
            if getattr(node, "end_lineno", node.lineno) != node.lineno:
                multi_line += 1

    return PatchSites(by_name, by_alias, frozenset(files), multi_line, delattr)


# ---------------------------------------------------------------------------
# measurements
# ---------------------------------------------------------------------------


def measure_facade_cost() -> FacadeCost:
    patch = collect_patch_sites()
    rows: list[FacadeRow] = []
    union_read: set[str] = set()

    for label, relative in FACADE_TARGETS:
        read = names_read_through_facade(ROOT / relative)
        union_read |= set(read)
        patched = sorted(set(read) & set(patch.by_name))
        rows.append(
            FacadeRow(
                label=label,
                names_read=len(read),
                names_patched=len(patched),
                patch_sites=sum(patch.by_name[name] for name in patched),
            )
        )

    covered = sum(count for name, count in patch.by_name.items() if name in union_read)
    owned = {
        name: count for name, count in patch.by_name.items() if name not in union_read
    }
    top_owned_name, top_owned_count = max(
        owned.items(), key=lambda item: (item[1], item[0])
    )
    most_patched = sorted(patch.by_name.items(), key=lambda item: (-item[1], item[0]))[
        :TOP_NAMES
    ]

    return FacadeCost(
        rows=tuple(rows),
        total_sites=sum(patch.by_name.values()),
        distinct_names=len(patch.by_name),
        test_files=len(patch.files),
        multi_line_sites=patch.multi_line,
        delattr_sites=patch.delattr,
        alias_counts=dict(patch.by_alias),
        row_site_sum=sum(row.patch_sites for row in rows),
        covered_sites=covered,
        uncovered_sites=sum(patch.by_name.values()) - covered,
        top_owned_name=top_owned_name,
        top_owned_count=top_owned_count,
        most_patched=tuple(most_patched),
    )


class LintBaseline(TypedDict):
    """The counts the `lint-baseline` block reports, summed from the ratchet file."""

    files: int
    total: int
    ble: int
    bandit: int
    rules: list[str]
    ble_outside: int
    ble_inside: int


def measure_lint_baseline() -> LintBaseline:
    baseline = json.loads((ROOT / "tests" / "ruff_baseline.json").read_text("utf-8"))[
        "files"
    ]
    totals: collections.Counter[str] = collections.Counter()
    ble_outside = 0
    ble_inside = 0

    for path, rules in baseline.items():
        for rule, count in rules.items():
            totals[rule] += int(count)
        if "BLE001" in rules:
            if path.replace("\\", "/").startswith("tests/"):
                ble_inside += int(rules["BLE001"])
            else:
                ble_outside += int(rules["BLE001"])

    return {
        "files": len(baseline),
        "total": sum(totals.values()),
        "ble": totals["BLE001"],
        "bandit": sum(count for rule, count in totals.items() if rule.startswith("S")),
        "rules": sorted(rule for rule in totals if rule.startswith("S")),
        "ble_outside": ble_outside,
        "ble_inside": ble_inside,
    }


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------


def _join_and(pairs: tuple[tuple[str, int], ...]) -> str:
    rendered = [f"`{name}` ({count})" for name, count in pairs]
    if len(rendered) == 1:
        return rendered[0]
    return f"{', '.join(rendered[:-1])} and {rendered[-1]}"


_NUMBER_WORDS = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
)


def _count_word(count: int) -> str:
    return _NUMBER_WORDS[count] if 0 <= count < len(_NUMBER_WORDS) else str(count)


def _wrap(text: str, width: int = 118) -> str:
    """Prose in these docs is hard-wrapped; the table below is not."""
    return textwrap.fill(" ".join(text.split()), width=width, break_long_words=False)


def render_facade_cost() -> str:
    cost = measure_facade_cost()

    aliases = ", ".join(f"`{name}`" for name in sorted(cost.alias_counts))
    delattr_note = (
        "none is a `delattr`"
        if cost.delattr_sites == 0
        else (f"{cost.delattr_sites} are `delattr` calls")
    )
    headline = (
        f"**{cost.total_sites} sites on {cost.distinct_names} distinct names in "
        f"{cost.test_files} test files.** They target the {aliases} alias"
        f"{'' if len(cost.alias_counts) == 1 else 'es'}, {delattr_note}, and "
        f"{cost.multi_line_sites} are multi-line calls."
    )

    table = [
        "| Module | Names read through the facade | Of those, patched by tests | Patch sites |"
    ]
    table.append("|---|---|---|---|")
    for row in cost.rows:
        table.append(
            f"| {row.label} | {row.names_read} | {row.names_patched} | {row.patch_sites} |"
        )

    overlap = (
        "The columns overlap: one patch site can target a name that several modules read, so the "
        f"rows sum to {cost.row_site_sum}, not to the {cost.total_sites} total."
    )
    ownership = (
        f"Of those {cost.total_sites} sites, {cost.covered_sites} target a name one of these "
        f"{_count_word(len(cost.rows))} modules reads; the other {cost.uncovered_sites} patch names "
        f"the facade owns itself, chiefly `{cost.top_owned_name}` ({cost.top_owned_count})."
    )
    top = f"The most patched names are {_join_and(cost.most_patched)}."

    return "\n\n".join(
        [
            _wrap(headline),
            "\n".join(table),
            _wrap(overlap),
            _wrap(ownership),
            _wrap(top),
        ]
    )


def render_lint_baseline() -> str:
    data = measure_lint_baseline()
    rules = ", ".join(f"`{rule}`" for rule in data["rules"])
    return _wrap(
        f"{data['total']} findings in {data['files']} files: {data['ble']} `BLE001` and "
        f"{data['bandit']} `S` findings ({rules}). Of the `BLE001`, {data['ble_outside']} are "
        f"outside `tests/` and {data['ble_inside']} inside."
    )


# ---------------------------------------------------------------------------
# blocks
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class MeasuredBlock:
    name: str
    path: Path
    render: Callable[[], str]

    @property
    def display_path(self) -> str:
        try:
            return self.path.relative_to(ROOT).as_posix()
        except ValueError:  # pragma: no cover - only when given an absolute temp path
            return self.path.name

    @property
    def start_marker(self) -> str:
        return f"<!-- measured:{self.name}:start -->"

    @property
    def end_marker(self) -> str:
        return f"<!-- measured:{self.name}:end -->"


BLOCKS: tuple[MeasuredBlock, ...] = (
    MeasuredBlock(
        "facade-cost", ROOT / "docs" / "compatibility-callers.md", render_facade_cost
    ),
    MeasuredBlock(
        "lint-baseline", ROOT / "docs" / "ruff-baseline.md", render_lint_baseline
    ),
)


def extract_block(text: str, block: MeasuredBlock) -> str:
    """The text between a block's markers, without the markers themselves."""
    start = text.find(block.start_marker)
    end = text.find(block.end_marker)
    if start == -1 or end == -1 or end < start:
        raise ValueError(
            f"{block.display_path}: missing '{block.start_marker}' / '{block.end_marker}' pair"
        )
    return text[start + len(block.start_marker) : end]


def replace_block(text: str, block: MeasuredBlock, body: str) -> str:
    current = extract_block(text, block)
    start = text.find(block.start_marker) + len(block.start_marker)
    return text[:start] + "\n" + body.strip("\n") + "\n" + text[start + len(current) :]


def differences(documented: str, rendered: str) -> list[str]:
    """A unified diff between a documented block and the tree, or [] when equal."""
    documented_lines = documented.strip().splitlines()
    rendered_lines = rendered.strip().splitlines()
    if documented_lines == rendered_lines:
        return []
    return list(
        difflib.unified_diff(
            documented_lines,
            rendered_lines,
            fromfile="documented",
            tofile="measured from the tree",
            lineterm="",
            n=2,
        )
    )


def check_all() -> list[str]:
    """Every disagreement between a documented block and the tree."""
    problems: list[str] = []
    for block in BLOCKS:
        try:
            text = block.path.read_text(encoding="utf-8")
        except OSError as exc:
            problems.append(f"{block.display_path}: cannot read: {exc}")
            continue
        try:
            documented = extract_block(text, block)
        except ValueError as exc:
            problems.append(str(exc))
            continue
        diff = differences(documented, block.render())
        if diff:
            problems.append(
                f"{block.display_path}: the '{block.name}' block no longer matches the tree\n"
                + "\n".join(diff)
            )
    return problems


def write_text_lf(path: Path, text: str) -> None:
    """Write with LF endings regardless of platform, matching `.gitattributes`."""
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def write_all() -> list[str]:
    for block in BLOCKS:
        text = block.path.read_text(encoding="utf-8")
        try:
            updated = replace_block(text, block, block.render())
        except ValueError as exc:
            return [str(exc)]
        try:
            write_text_lf(block.path, updated)
        except OSError as exc:
            return [
                f"{block.display_path}: cannot write: {exc}. "
                "Regenerate where the file is writable, or check its permissions."
            ]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Regenerate the blocks in place instead of checking them.",
    )
    args = parser.parse_args(argv)

    if args.write:
        errors = write_all()
        if errors:
            print("[FAIL] Cannot regenerate the measured blocks:")
            print("\n".join(errors))
            return 1
        print(f"[PASS] Regenerated {len(BLOCKS)} measured block(s).")
        return 0

    problems = check_all()
    if problems:
        print("[FAIL] A measured documentation block is stale:")
        print("\n".join(problems))
        print("Fix: python scripts/check_docs_measurements.py --write")
        return 1
    print(f"[PASS] {len(BLOCKS)} measured documentation block(s) match the tree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
