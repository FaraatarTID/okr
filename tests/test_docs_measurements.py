"""The measured documentation blocks must equal the tree that produces them.

`docs/compatibility-callers.md` and `docs/ruff-baseline.md` restate figures computed from the
repository. They went stale for weeks when nothing recomputed them, so
`scripts/check_docs_measurements.py` owns the blocks and this file keeps the check inside the
ordinary suite rather than only in the docs lane.
"""

from __future__ import annotations

import scripts.check_docs_measurements as measurements


def test_measured_blocks_match_the_tree() -> None:
    problems = measurements.check_all()
    assert problems == [], "\n".join(problems)


def test_every_block_has_a_marker_pair() -> None:
    for block in measurements.BLOCKS:
        text = block.path.read_text(encoding="utf-8")
        assert block.start_marker in text, f"{block.display_path}: start marker missing"
        assert block.end_marker in text, f"{block.display_path}: end marker missing"


def test_a_changed_number_is_reported() -> None:
    """Fail-first: the comparison has to notice a wrong figure, or it proves nothing."""
    rendered = "175 sites on 58 distinct names in 18 test files."
    assert measurements.differences(rendered, rendered) == []

    diff = measurements.differences(rendered, rendered.replace("175", "201"))
    assert diff, "a different total must produce a diff"
    assert any("201" in line for line in diff)


def test_extract_block_rejects_a_missing_pair() -> None:
    block = measurements.BLOCKS[0]
    try:
        measurements.extract_block("no markers here", block)
    except ValueError as exc:
        assert block.start_marker in str(exc)
    else:  # pragma: no cover - the raise is the expected path
        raise AssertionError("a missing marker pair must raise")


def test_parameter_passed_facade_is_still_counted() -> None:
    """`read_query_helpers.py` never imports the facade; it takes it as `main: Any`.

    An import-only scan reports zero reads for that file, which is the mistake the first
    version of the cost table made. Keep this pinned.
    """
    read = measurements.names_read_through_facade(
        measurements.ROOT / "backend_app" / "read_query_helpers.py"
    )
    assert read, "a facade passed as a parameter still produces facade reads"
    assert "HTTPException" in read or "get_session_context" in read


def test_routers_reaching_the_facade_are_counted() -> None:
    read = measurements.names_read_through_facade(
        measurements.ROOT / "backend_app" / "routers"
    )
    assert read, "routers receive the facade through register_*_routes(router, main)"
    assert "require_service_access" in read
