"""verify_action_pin_consistency: hash pins stay single, annotated and complete."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import verify_action_pin_consistency as pins

COSIGN_SHA = "881c63bd87e38389154debd8331404ce7ca8a3ab"
OTHER_SHA = "756fe2d284c7292c4e9b62c8a28f1e5629c59532"
SSH_SHA = "029f5b4aeeeb58fdfe1410a5d17f967dacf36262"


def _uses(action: str, ref: str, version: str | None) -> str:
    comment = f" # {version}" if version else ""
    return f"        uses: {action}@{ref}{comment}\n"


def _workflows(
    tmp_path: Path, overrides: dict[str, tuple[str, str | None]] | None = None
) -> Path:
    """A workflow directory where every registered consumer installs Cosign."""
    overrides = overrides or {}
    workflow_dir = tmp_path / "workflows"
    workflow_dir.mkdir(parents=True, exist_ok=True)
    for name in pins.REQUIRED_COSIGN_WORKFLOWS:
        ref, version = overrides.get(name, (COSIGN_SHA, "v4.1.4"))
        (workflow_dir / name).write_text(
            "jobs:\n  installer:\n    steps:\n"
            "      - name: Install Cosign\n"
            + _uses(pins.COSIGN_ACTION, ref, version)
            + "      - name: Verify\n        run: cosign version\n",
            encoding="utf-8",
        )
    return workflow_dir


def _references(*entries: tuple[str, str, str | None]) -> list[pins.Reference]:
    return [
        pins.Reference(
            workflow=f"w{index}.yml", line=1, action=action, ref=ref, version=version
        )
        for index, (action, ref, version) in enumerate(entries, 1)
    ]


def test_the_repository_is_consistent() -> None:
    # No literal commit or version: this test has to survive the Dependabot bump
    # it is meant to allow, so it asserts the invariant only.
    assert pins.audit() == []


def test_there_is_something_to_audit() -> None:
    references = pins.collect_references()

    pinned = [reference for reference in references if reference.hash_pinned]
    assert pinned, "no hash-pinned references found: the audit would pass vacuously"
    assert {reference.action for reference in pinned} >= {pins.COSIGN_ACTION}


def test_the_main_entrypoint_passes_on_the_repository(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert pins.main([]) == 0
    assert "[ACTION-PINS]" in capsys.readouterr().out


def test_a_tag_reference_beside_a_hash_pin_is_rejected() -> None:
    references = _references(
        (pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4"),
        (pins.COSIGN_ACTION, "v4.1.4", None),
    )

    problems = pins.pin_problems(references)

    assert any("follows a movable tag" in problem for problem in problems)


def test_a_missing_annotation_is_rejected() -> None:
    references = _references((pins.COSIGN_ACTION, COSIGN_SHA, None))

    problems = pins.pin_problems(references)

    assert any("without a '# vX.Y.Z' annotation" in problem for problem in problems)


def test_an_annotation_that_is_not_a_release_tag_is_rejected() -> None:
    references = _references((pins.COSIGN_ACTION, COSIGN_SHA, "4.1"))

    problems = pins.pin_problems(references)

    assert any("is not a vX.Y.Z release tag" in problem for problem in problems)


def test_diverging_commits_are_rejected() -> None:
    references = _references(
        (pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4"),
        (pins.COSIGN_ACTION, OTHER_SHA, "v4.1.4"),
    )

    problems = pins.pin_problems(references)

    assert any(
        "pinned commit diverges across workflows" in problem for problem in problems
    )


def test_diverging_annotations_are_rejected() -> None:
    references = _references(
        (pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4"),
        (pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.3"),
    )

    problems = pins.pin_problems(references)

    assert any(
        "annotations diverge across workflows" in problem for problem in problems
    )


def test_tag_pinned_actions_are_out_of_scope() -> None:
    # Only an action that is hash-pinned somewhere has to be hash-pinned
    # everywhere; a plain version tag is a deliberate policy choice.
    references = _references(
        (pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4"),
        ("actions/checkout", "v7", None),
        ("appleboy/ssh-action", SSH_SHA, "v1.0.3"),
    )

    assert pins.pin_problems(references) == []


def test_a_registered_workflow_that_stops_installing_is_rejected() -> None:
    references = [
        pins.Reference("publish-ghcr.yml", 1, pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4")
    ]

    problems = pins.coverage_problems(
        references, required=("publish-ghcr.yml", "rollback-production.yml")
    )

    assert any("rollback-production.yml: does not install" in p for p in problems)


def test_an_unregistered_consumer_is_rejected() -> None:
    references = [
        pins.Reference("new-release.yml", 7, pins.COSIGN_ACTION, COSIGN_SHA, "v4.1.4")
    ]

    problems = pins.coverage_problems(references, required=("publish-ghcr.yml",))

    assert any("is not registered" in problem for problem in problems)
    assert any("publish-ghcr.yml: does not install" in p for p in problems)


def test_local_and_docker_references_are_ignored(tmp_path: Path) -> None:
    workflow = tmp_path / "release.yml"
    workflow.write_text(
        "steps:\n"
        "      - uses: actions/checkout@v7\n"
        f"      - uses: {pins.COSIGN_ACTION}@{COSIGN_SHA} # v4.1.4\n"
        "      - uses: ./local-action\n"
        "      - uses: docker://ubuntu:24.04\n",
        encoding="utf-8",
    )

    references = pins.find_references(workflow)

    assert [
        (reference.line, reference.action, reference.version)
        for reference in references
    ] == [
        (2, "actions/checkout", None),
        (3, pins.COSIGN_ACTION, "v4.1.4"),
    ]


def test_steps_written_as_a_single_list_item_are_parsed(tmp_path: Path) -> None:
    workflow = tmp_path / "release.yml"
    workflow.write_text(
        f"      - uses: {pins.COSIGN_ACTION}@{COSIGN_SHA} # v4.1.4\n",
        encoding="utf-8",
    )

    references = pins.find_references(workflow)

    assert len(references) == 1
    assert references[0].hash_pinned


def test_main_rejects_a_drifted_tree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    drifted = _workflows(tmp_path, {"publish-ghcr.yml": ("v4.1.4", None)})

    assert pins.main(["--workflow-dir", str(drifted)]) == 1
    assert "follows a movable tag" in capsys.readouterr().out


def test_main_rejects_an_incomplete_tree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    complete = _workflows(tmp_path)
    (complete / pins.REQUIRED_COSIGN_WORKFLOWS[0]).write_text(
        "jobs:\n  installer:\n    steps:\n      - run: echo hi\n", encoding="utf-8"
    )

    assert pins.main(["--workflow-dir", str(complete)]) == 1
    assert "does not install" in capsys.readouterr().out
