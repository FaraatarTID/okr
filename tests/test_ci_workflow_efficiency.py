from __future__ import annotations

from pathlib import Path


WORKFLOW = Path(".github/workflows/ci.yml")


def test_ci_has_scoped_change_classes_and_required_aggregate() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    for name in ("migration", "runtime", "contracts", "topology"):
        assert f"{name}: ${{{{ steps.filter.outputs.{name} }}}}" in text
    for job in (
        "migration-quality:",
        "contracts-quality:",
        "deployment-topology-quality:",
        "ci-result:",
    ):
        assert job in text
    assert "needs.migration-quality.result" in text
    assert "needs.contracts-quality.result" in text
    assert "needs.deployment-topology-quality.result" in text


def test_ci_caches_uv_and_playwright_dependencies() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "enable-cache: true" in text
    assert "cache: npm" in text
    assert "spa-web/.next/cache" in text


def test_ci_path_filters_apply_exclusions_before_matching() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    # dorny/paths-filter's default `some` quantifier treats `!` patterns as
    # positive matches, which made the negated `unclassified` filter true for
    # every PR and ran every lane. Only the exclude-aware quantifier avoids that.
    assert "predicate-quantifier: some-with-excludes" in text
    unclassified = text.split("            unclassified:", 1)[1].split(
        "          predicate-quantifier:", 1
    )[0]
    assert "- '**'" in unclassified
    assert "- '!package-lock.json'" in unclassified


def test_node_image_builds_run_for_dependency_manifest_changes() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    for path in (
        "'package.json'",
        "'package-lock.json'",
        "'spa-web/package.json'",
        "'spa-bff/package.json'",
    ):
        container_filter = text.split("            containers:", 1)[1].split(
            "            docs:", 1
        )[0]
        assert path in container_filter

    assert "containers: ${{ steps.filter.outputs.containers }}" in text
    assert "  container-quality:" in text
    assert "needs.container-quality.result" in text
    assert "--file spa-web/Dockerfile" in text
    assert "--file spa-bff/Dockerfile" in text


def test_ci_installs_the_bff_drill_from_the_root_workspace_lockfile() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    assert "npm ci --prefix spa-bff" not in text


def test_contract_quality_runs_for_every_openapi_boundary_input() -> None:
    text = WORKFLOW.read_text(encoding="utf-8")

    # The contract lane must run for a backend schema implementation change,
    # SPA typed-wrapper change, BFF policy/proxy change, and its own generator.
    # Otherwise one layer can become stale while only an unrelated lane runs.
    for path in (
        "'backend_app/**'",
        "'spa-web/src/lib/api/**'",
        "'spa-bff/src/**'",
        "'scripts/generate_spa_operation_routes.py'",
    ):
        assert path in text

    contract_block = text.split("  contracts-quality:", 1)[1].split(
        "  deployment-topology-quality:", 1
    )[0]
    for gate in (
        "scripts/check_openapi_drift.py",
        "scripts/generate_bff_allowlist.py --check",
        "scripts/generate_spa_operation_routes.py --check",
        "scripts/check_spa_api_contract_boundary.py",
        "npm --prefix spa-web run check:gen:api",
        "npm --prefix spa-bff run check:gen:api",
    ):
        assert gate in contract_block
