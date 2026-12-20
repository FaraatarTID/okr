from __future__ import annotations

from pathlib import Path

from scripts import verify_action_pin_consistency as action_pins


WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"


def _workflow_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def _passes_curl_retries(workflow: str) -> bool:
    """Whether a workflow passes `curl-retries` to the Cosign installer.

    Matches a YAML key line rather than a bare substring, so a comment explaining
    why the input is not used does not itself count as using it.
    """
    return any(
        line.strip().startswith("curl-retries:") for line in workflow.splitlines()
    )


def test_ci_classifies_backend_frontend_and_shared_changes() -> None:
    text = _workflow_text()

    assert "uses: dorny/paths-filter@v4" in text
    assert "backend:" in text
    assert "frontend:" in text
    assert "shared:" in text
    assert "unclassified:" in text
    assert "'backend_app/**'" in text
    assert "'spa-web/**'" in text
    assert "'spa-bff/**'" in text
    assert "'.github/**'" in text
    assert "'deploy/**'" in text
    assert "- '!spa-web/**'" in text


def test_workflows_use_node24_setup_uv_action() -> None:
    workflows = WORKFLOW.parent.glob("*.yml")
    # Match every setup-uv reference, not just the correct owner: a misspelled
    # `actions/setup-uv@v7` is still a Dependabot dependency that cannot be
    # resolved upstream (the job fails with git_dependencies_not_reachable).
    setup_uv_uses = [
        line.strip().removeprefix("- ")
        for workflow in workflows
        for line in workflow.read_text(encoding="utf-8").splitlines()
        if line.strip().removeprefix("- ").startswith("uses:") and "setup-uv@" in line
    ]

    assert setup_uv_uses
    assert all(line == "uses: astral-sh/setup-uv@v7" for line in setup_uv_uses)


def test_ci_has_a_documentation_only_lane() -> None:
    text = _workflow_text()

    assert "docs: ${{ steps.filter.outputs.docs }}" in text
    assert "              - 'docs/**'" in text
    assert "              - '**/*.md'" in text
    assert "  docs-quality:" in text
    assert "if: ${{ needs.changes.outputs.docs == 'true' }}" in text


def test_release_workflows_ignore_documentation_only_pushes() -> None:
    root = WORKFLOW.parents[1]
    for name in ("publish-ghcr.yml", "docker-deploy.yml", "darkube-prerelease.yml"):
        workflow = (root / "workflows" / name).read_text(encoding="utf-8")
        assert "paths-ignore:" in workflow
        assert "      - 'docs/**'" in workflow
        assert "      - '**/*.md'" in workflow


def test_release_workflows_use_supported_cosign_installer_line() -> None:
    root = WORKFLOW.parents[1]
    # Which commit is allowed is zizmor's job (unpinned-uses decides the policy,
    # ref-version-mismatch checks the annotation upstream). This asserts the
    # operational half no off-the-shelf audit covers: the signer, the verifier
    # and the rollback path must all be running the same one.
    assert action_pins.audit(root / "workflows") == []
    release_workflows = (
        "publish-ghcr.yml",
        "verify-ghcr-signatures.yml",
        "promote-production.yml",
        "rollback-production.yml",
    )
    for name in release_workflows:
        workflow = (root / "workflows" / name).read_text(encoding="utf-8")
        # `curl-retries` is not an input `sigstore/cosign-installer` accepts; GitHub
        # reports the valid inputs as cosign-release, install-dir and use-sudo. This
        # assertion previously required the line to be PRESENT, which certified an
        # install retry that never occurred. It now requires the inert input to stay
        # out, so the same false assurance cannot be reintroduced. Matching a key
        # rather than a bare substring keeps the explanation comments legitimate.
        assert not _passes_curl_retries(workflow)
        assert "run: cosign version" in workflow
        assert "sigstore/cosign-installer@v3." not in workflow


def test_cosign_health_workflow_exercises_the_same_installer_contract() -> None:
    root = WORKFLOW.parents[1]
    workflow = (root / "workflows" / "cosign-health.yml").read_text(encoding="utf-8")
    # Manual-only by design: the scheduled run was background CI noise for a solo
    # maintainer, so the workflow stays available as a dispatched health check.
    assert "workflow_dispatch:" in workflow
    assert "schedule:" not in workflow
    references = [
        reference
        for reference in action_pins.collect_references(root / "workflows")
        if reference.workflow == "cosign-health.yml"
        and reference.action == action_pins.COSIGN_ACTION
    ]
    assert len(references) == 1
    assert references[0].hash_pinned
    assert references[0].version is not None
    # The dispatched health job is the only runner allowed to reach the network,
    # so the online half of the pinning policy has to be wired there - and it has
    # to stay paired with the cross-workflow check, or the two drift apart.
    assert "zizmor .github/workflows/" in workflow
    assert "python3 scripts/verify_action_pin_consistency.py" in workflow
    # See the note in the release-workflow test: the input is not accepted by the
    # action, so asserting its presence asserted nothing real.
    assert not _passes_curl_retries(workflow)
    assert "cosign version" in workflow


def test_publishing_workflows_do_not_read_the_actions_cache() -> None:
    """A cache that a pull request can populate must not be read by a publisher.

    The poisoning path is cross-workflow: a `pull_request` run fills the cache,
    then a release run restores it and builds the image from attacker-chosen
    state. zizmor's `cache-poisoning` audit enforces this; the test keeps the
    property from being undone the next time zizmor.yml is edited.
    """
    root = WORKFLOW.parents[1]
    for name in ("darkube-prerelease.yml", "docker-deploy.yml"):
        lines = (root / "workflows" / name).read_text(encoding="utf-8").splitlines()
        text = "\n".join(lines)
        for forbidden in (
            "cache: pip",
            "cache: npm",
            "cache: yarn",
            "cache: pnpm",
            "actions/cache",
        ):
            assert forbidden not in text, (
                f"{name} reads the Actions cache via {forbidden}"
            )
        for index, line in enumerate(lines):
            if "astral-sh/setup-uv" not in line:
                continue
            # setup-uv caches by default, so the opt-out has to be declared.
            assert "enable-cache: false" in "\n".join(lines[index + 1 : index + 4]), (
                f"{name}:{index + 1} lets setup-uv restore a cache"
            )


def test_heavy_jobs_escalate_shared_changes_and_skip_unrelated_areas() -> None:
    text = _workflow_text()

    migration_condition = "needs.changes.outputs.migration == 'true' || needs.changes.outputs.shared == 'true' || needs.changes.outputs.unclassified == 'true'"
    runtime_condition = "needs.changes.outputs.runtime == 'true' || needs.changes.outputs.shared == 'true' || needs.changes.outputs.unclassified == 'true'"
    frontend_condition = "needs.changes.outputs.frontend == 'true' || needs.changes.outputs.shared == 'true' || needs.changes.outputs.unclassified == 'true'"

    assert text.count("needs: changes") >= 3
    assert text.count(migration_condition) >= 1
    assert text.count(runtime_condition) >= 1
    assert text.count(frontend_condition) >= 2
    assert "  ci-result:" in text
    assert "if: always()" in text
    assert "intentionally skipped matrix jobs are neutral" in text
