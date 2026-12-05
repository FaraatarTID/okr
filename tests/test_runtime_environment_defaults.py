"""Runtime environment defaults: relaxed behaviour must be asked for by name.

Every case here fails if the runtime check goes back to naming the production
environments and treating the rest as development, which is what allowed an unset
`OKR_ENV` in a container to hand out the bootstrap password `admin`.
"""

from __future__ import annotations

import pytest

from src.crud import _BOOTSTRAP_ADMIN_PASSWORD_ENV
from src.crud_auth_helpers import resolve_bootstrap_admin_password_from_crud
from src.domain.password_policy import (
    is_production_runtime,
    runtime_env_name,
    strict_password_policy_enabled,
    validate_password_policy,
)

_ENVIRONMENT_VARIABLES = (
    "OKR_ENV",
    "OKR_RUNTIME_ENV",
    "NODE_ENV",
    "OKR_DEPLOYMENT_PROFILE",
    "OKR_SAAS_MODE",
    "OKR_ENFORCE_STRONG_PASSWORD_POLICY",
    _BOOTSTRAP_ADMIN_PASSWORD_ENV,
)


@pytest.fixture
def clean_environment(monkeypatch):
    for name in _ENVIRONMENT_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.fixture
def crud_module():
    import src.crud as crud

    return crud


def test_the_suite_declares_its_own_environment():
    # conftest sets OKR_ENV=test. Without that line every module would inherit the
    # fail-closed production default, and the suite would need real bootstrap
    # credentials or would fail for the right reason at the wrong time. This pins the
    # declaration rather than the accident.
    assert runtime_env_name() == "test"
    assert is_production_runtime() is False


def test_an_unset_environment_is_production(clean_environment):
    assert runtime_env_name() == "production"
    assert is_production_runtime() is True


@pytest.mark.parametrize(
    "value",
    ["staging", "prd", "prod", "production", "prerelease", "qa", "stg", ""],
)
def test_unrecognised_environment_names_are_production(clean_environment, value):
    clean_environment.setenv("OKR_ENV", value)

    assert is_production_runtime() is True


@pytest.mark.parametrize("value", ["development", "dev", "local", "test", "testing"])
def test_explicit_development_environments_are_not_production(clean_environment, value):
    clean_environment.setenv("OKR_ENV", value)

    assert is_production_runtime() is False


def test_the_customer_facing_profile_overrides_a_development_label(clean_environment):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_DEPLOYMENT_PROFILE", "single_tenant_saas")

    # A single-tenant install must not be weaker than production because someone
    # labelled the environment development.
    assert is_production_runtime() is True


@pytest.mark.parametrize("profile", ["saas", "control_plane", " SINGLE_TENANT_SAAS "])
def test_other_customer_facing_profiles_are_production(clean_environment, profile):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_DEPLOYMENT_PROFILE", profile)

    assert is_production_runtime() is True


def test_saas_mode_overrides_a_development_label(clean_environment):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_SAAS_MODE", "true")

    assert is_production_runtime() is True


def test_bootstrap_admin_password_is_required_by_default(
    clean_environment, crud_module
):
    with pytest.raises(RuntimeError, match="Bootstrap admin password|requires"):
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)


def test_bootstrap_admin_password_is_required_in_staging(
    clean_environment, crud_module
):
    clean_environment.setenv("OKR_ENV", "staging")

    with pytest.raises(RuntimeError):
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)


def test_bootstrap_admin_fallback_requires_explicit_development(
    clean_environment, crud_module
):
    clean_environment.setenv("OKR_ENV", "development")

    assert (
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module) == "admin"
    )


def test_the_fallback_is_refused_in_a_single_tenant_profile(
    clean_environment, crud_module
):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_DEPLOYMENT_PROFILE", "single_tenant_saas")

    with pytest.raises(RuntimeError):
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)


def test_password_policy_is_strict_by_default(clean_environment):
    assert strict_password_policy_enabled() is True

    with pytest.raises(ValueError, match="at least"):
        validate_password_policy("weakpass")


def test_password_policy_is_relaxed_only_in_explicit_development(clean_environment):
    clean_environment.setenv("OKR_ENV", "development")

    assert strict_password_policy_enabled() is False
    validate_password_policy("weakpass")


@pytest.mark.parametrize(
    "placeholder",
    ["CHANGE_ME", "YOUR_STRONG_BOOTSTRAP_PASSWORD", "replace_me"],
)
def test_a_placeholder_bootstrap_password_is_refused_in_production(
    clean_environment, crud_module, placeholder
):
    # The placeholder branch runs before strength validation, so this holds for both
    # a short placeholder and one long enough to otherwise pass the policy.
    clean_environment.setenv(_BOOTSTRAP_ADMIN_PASSWORD_ENV, placeholder)

    with pytest.raises(RuntimeError, match="placeholder"):
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)


def test_a_weak_bootstrap_password_is_refused_before_hashing(
    clean_environment, crud_module
):
    clean_environment.setenv(_BOOTSTRAP_ADMIN_PASSWORD_ENV, "weakpass")

    with pytest.raises(ValueError, match="at least"):
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)


def test_a_conflicting_environment_alias_fails_closed(clean_environment):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_RUNTIME_ENV", "production")

    # Two names disagreeing is a misconfiguration, so the strict reading wins.
    assert runtime_env_name() == "production"
    assert is_production_runtime() is True


def test_a_consistent_environment_alias_is_honoured(clean_environment):
    clean_environment.setenv("OKR_ENV", "development")
    clean_environment.setenv("OKR_RUNTIME_ENV", "development")

    assert is_production_runtime() is False


def test_node_env_is_the_last_resort(clean_environment):
    clean_environment.setenv("NODE_ENV", "development")

    assert runtime_env_name() == "development"
    assert is_production_runtime() is False


def test_backend_settings_apply_the_same_rule():
    from backend_app.config import _is_production_runtime

    # The settings module used to keep its own allow-list, so an unset environment
    # got a strict password policy but memory security state and a loopback bind.
    assert _is_production_runtime("staging") is True
    assert _is_production_runtime("") is True
    assert _is_production_runtime("production") is True
    assert _is_production_runtime("development") is False
    assert _is_production_runtime("test") is False


def test_the_startup_error_names_the_missing_variable_and_the_escape_hatch(
    clean_environment, crud_module
):
    with pytest.raises(RuntimeError) as missing:
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)
    assert "OKR_BOOTSTRAP_ADMIN_PASSWORD" in str(missing.value)
    assert "OKR_ENV=development" in str(missing.value)

    clean_environment.setenv(_BOOTSTRAP_ADMIN_PASSWORD_ENV, "CHANGE_ME")
    with pytest.raises(RuntimeError) as placeholder:
        resolve_bootstrap_admin_password_from_crud(crud_module=crud_module)
    assert "OKR_BOOTSTRAP_ADMIN_PASSWORD" in str(placeholder.value)
    assert "OKR_ENV=development" in str(placeholder.value)


def test_two_development_names_are_not_a_conflict(clean_environment):
    # CI exports OKR_RUNTIME_ENV=dev; the suite exports OKR_ENV=test. Both say the same
    # thing about the runtime, so the pair is not ambiguous.
    clean_environment.setenv("OKR_ENV", "test")
    clean_environment.setenv("OKR_RUNTIME_ENV", "dev")

    assert runtime_env_name() == "test"
    assert is_production_runtime() is False


def test_a_development_against_production_pair_still_fails_closed(clean_environment):
    clean_environment.setenv("OKR_ENV", "test")
    clean_environment.setenv("OKR_RUNTIME_ENV", "staging")

    assert is_production_runtime() is True
