from __future__ import annotations

from pathlib import Path

from scripts import check_docs_hq_links as checker


def test_iter_markdown_links_skips_inline_and_fenced_code() -> None:
    text = "\n".join(
        [
            "`Documentation HQ: [README](...)`",
            "",
            "```markdown",
            "[missing](missing.md)",
            "```",
            "",
            "A [real link](docs/guide.md).",
        ]
    )

    assert list(checker._iter_markdown_links(text)) == [(7, "docs/guide.md")]


def test_relative_links_must_resolve_to_tracked_paths(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(checker, "ROOT", tmp_path)
    docs = tmp_path / "docs"
    docs.mkdir()
    doc = docs / "guide.md"
    doc.write_text(
        "[tracked](tracked.md)\n"
        "[local only](local-only.md)\n"
        "[repo root](../)\n"
        "`[example](...)`\n",
        encoding="utf-8",
    )
    (docs / "tracked.md").write_text("tracked\n", encoding="utf-8")
    (docs / "local-only.md").write_text("local only\n", encoding="utf-8")

    errors = checker._validate_relative_links(
        [doc], {"docs", "docs/guide.md", "docs/tracked.md"}
    )

    assert len(errors) == 1
    assert "local-only.md" in errors[0]
    assert "untracked path" in errors[0]
