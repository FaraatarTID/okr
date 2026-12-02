"""verify_cosign_installer_pin: the installer pin stays immutable, single, honest."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import verify_cosign_installer_pin as pin_contract

PINNED = "881c63bd87e38389154debd8331404ce7ca8a3ab"
PREVIOUS = "756fe2d284c7292c4e9b62c8a28f1e5629c59532"
PIN_LINE = "        uses: sigstore/cosign-installer@{ref}{comment}\n"


def _pin(ref: str, version: str | None) -> str:
    return PIN_LINE.format(ref=ref, comment=f" # {version}" if version else "")


def _workflows(
    tmp_path: Path, overrides: dict[str, tuple[str, str | None]] | None = None
) -> Path:
    """A workflow directory where every registered consumer pins the installer."""
    overrides = overrides or {}
    workflow_dir = tmp_path / "workflows"
    workflow_dir.mkdir()
    for name in pin_contract.REQUIRED_WORKFLOWS:
        ref, version = overrides.get(name, (PINNED, "v4.1.4"))
        (workflow_dir / name).write_text(
            "jobs:\n  installer:\n    steps:\n"
            "      - name: Install Cosign\n"
            + _pin(ref, version)
            + "      - name: Verify\n"
            "        run: cosign version\n",
            encoding="utf-8",
        )
    return workflow_dir


class _FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self._body = json.dumps(payload).encode()

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def _pins(ref: str = PINNED, version: str | None = "v4.1.4") -> list[pin_contract.Pin]:
    return [
        pin_contract.Pin(name, 4, ref, version)
        for name in pin_contract.REQUIRED_WORKFLOWS
    ]


def test_the_repository_pins_one_commit_across_every_consumer() -> None:
    pins = pin_contract.collect_pins()

    # Deliberately no literal commit or version here: this test must survive the
    # Dependabot bump it is meant to allow, so it asserts the invariant only.
    assert pin_contract.structural_problems(pins) == []
    assert {pin.workflow for pin in pins} == set(pin_contract.REQUIRED_WORKFLOWS)
    assert len({pin.ref for pin in pins}) == 1
    assert all(pin.version is not None for pin in pins)


def test_the_main_entrypoint_passes_on_the_repository(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert pin_contract.main([]) == 0
    assert "[COSIGN-PIN]" in capsys.readouterr().out


def test_a_tag_reference_is_rejected() -> None:
    problems = pin_contract.structural_problems(_pins(ref="v4.1.4"))

    assert any("not a full 40-character commit SHA" in problem for problem in problems)


def test_a_missing_annotation_is_rejected() -> None:
    problems = pin_contract.structural_problems(_pins(version=None))

    assert any("missing the '# vX.Y.Z' annotation" in problem for problem in problems)


def test_an_annotation_that_is_not_a_release_tag_is_rejected() -> None:
    problems = pin_contract.structural_problems(_pins(version="4.1"))

    assert any("is not a vX.Y.Z release tag" in problem for problem in problems)


def test_diverging_commits_are_rejected() -> None:
    pins = _pins() + [pin_contract.Pin("publish-ghcr.yml", 9, PREVIOUS, "v4.1.4")]

    problems = pin_contract.structural_problems(pins)

    assert any("diverges across workflows" in problem for problem in problems)


def test_diverging_annotations_are_rejected() -> None:
    pins = _pins() + [pin_contract.Pin("publish-ghcr.yml", 9, PINNED, "v4.1.3")]

    problems = pin_contract.structural_problems(pins)

    assert any(
        "annotations diverge across workflows" in problem for problem in problems
    )


def test_an_unregistered_consumer_is_rejected() -> None:
    pins = _pins() + [pin_contract.Pin("new-release.yml", 7, PINNED, "v4.1.4")]

    problems = pin_contract.structural_problems(pins)

    assert any("is not registered" in problem for problem in problems)


def test_a_registered_workflow_that_stops_installing_is_rejected() -> None:
    missing = pin_contract.REQUIRED_WORKFLOWS[0]
    pins = [
        pin_contract.Pin(name, 4, PINNED, "v4.1.4")
        for name in pin_contract.REQUIRED_WORKFLOWS[1:]
    ]

    problems = pin_contract.structural_problems(pins)

    assert any(
        missing in problem and "does not install" in problem for problem in problems
    )


def test_pins_are_parsed_from_real_workflow_lines(tmp_path: Path) -> None:
    workflow = tmp_path / "release.yml"
    workflow.write_text(
        "steps:\n"
        "      - uses: actions/checkout@v7\n"
        f"      - uses: sigstore/cosign-installer@{PINNED} # v4.1.4\n"
        f"        uses: sigstore/cosign-installer@{PINNED}\n",
        encoding="utf-8",
    )

    pins = pin_contract.find_pins(workflow)

    assert [(pin.line, pin.ref, pin.version) for pin in pins] == [
        (3, PINNED, "v4.1.4"),
        (4, PINNED, None),
    ]


def test_the_annotation_has_to_match_the_tag_commit() -> None:
    pins = [pin_contract.Pin("publish-ghcr.yml", 4, PINNED, "v4.1.4")]

    assert pin_contract.tag_problems(pins, resolver=lambda _tag: PINNED) == []
    assert any(
        "is not the commit behind v4.1.4" in problem
        for problem in pin_contract.tag_problems(pins, resolver=lambda _tag: PREVIOUS)
    )


def test_a_tag_lookup_that_fails_is_a_violation() -> None:
    pins = [pin_contract.Pin("publish-ghcr.yml", 4, PINNED, "v4.1.4")]

    def _broken(_tag: str) -> str:
        raise OSError("network down")

    problems = pin_contract.tag_problems(pins, resolver=_broken)

    assert any("cannot resolve the tag" in problem for problem in problems)


def test_annotated_tags_are_followed_to_the_commit() -> None:
    seen: list[str] = []

    def opener(request: object) -> _FakeResponse:
        url = request.full_url  # type: ignore[attr-defined]
        seen.append(url)
        if url.endswith("/git/ref/tags/v4.1.4"):
            return _FakeResponse(
                {
                    "object": {
                        "type": "tag",
                        "sha": "0" * 40,
                        "url": "https://api.github.com/repos/sigstore/cosign-installer/git/tags/x",
                    }
                }
            )
        return _FakeResponse({"object": {"sha": PINNED}})

    assert pin_contract.tag_commit("v4.1.4", opener=opener) == PINNED
    assert len(seen) == 2


def test_main_rejects_a_drifted_tree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    drifted = _workflows(tmp_path, {"publish-ghcr.yml": ("v4.1.4", "v4.1.4")})

    assert pin_contract.main(["--workflow-dir", str(drifted)]) == 1
    assert "not a full 40-character commit SHA" in capsys.readouterr().out
