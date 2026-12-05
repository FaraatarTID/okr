"""Shared password policy helpers for auth and API validation."""

from __future__ import annotations

import os
from typing import Optional

from src.config_runtime import get_bool_config, get_config_value


# Environments that opt in to relaxed behaviour. Everything else - an unknown name,
# a misspelling, or an unset variable in a container - is treated as production.
_DEVELOPMENT_ENV_NAMES = {"development", "dev", "local", "test", "testing"}

# Customer-facing deployment profiles. The profile wins over the environment name,
# because a single-tenant install is production even when it was labelled otherwise.
_STRICT_DEPLOYMENT_PROFILES = {"single_tenant_saas", "saas", "control_plane"}

_DEFAULT_ENV_NAME = "production"
_STRONG_PASSWORD_MIN_LENGTH = 12


def deployment_profile_name() -> str:
    return str(get_config_value("OKR_DEPLOYMENT_PROFILE", "")).strip().lower()


def _environment_value(name: str) -> str:
    return str(os.getenv(name, "")).strip().lower()


def resolve_runtime_environment() -> str:
    """Resolve the runtime name from `OKR_ENV`, then `OKR_RUNTIME_ENV`, then `NODE_ENV`.

    A conflicting `OKR_ENV`/`OKR_RUNTIME_ENV` pair fails closed as production: two
    names disagreeing is a misconfiguration, and the strict reading is the safe one.
    """

    primary = _environment_value("OKR_ENV")
    alias = _environment_value("OKR_RUNTIME_ENV")
    if primary and alias and primary != alias:
        # Two names disagreeing fails closed only when they disagree about what the
        # runtime is. "test" and "dev" are both development, so picking either is
        # safe; development against production is the pair that cannot be guessed.
        if is_development_environment_name(primary) != is_development_environment_name(
            alias
        ):
            return _DEFAULT_ENV_NAME
        return primary
    for candidate in (primary, alias, _environment_value("NODE_ENV")):
        if candidate:
            return candidate
    return _DEFAULT_ENV_NAME


def is_development_environment_name(name: str) -> bool:
    return str(name or "").strip().lower() in _DEVELOPMENT_ENV_NAMES


def runtime_env_name() -> str:
    return resolve_runtime_environment()


def is_production_runtime() -> bool:
    """True unless the runtime explicitly declared a development environment.

    This fails closed on purpose. The previous rule named the production
    environments and treated everything else as development, so an unset `OKR_ENV`
    in a container - the compose default is `OKR_ENV=${OKR_ENV:-}` - and any
    unrecognised label such as `staging`, `prd` or `prerelease` silently got the
    bootstrap administrator password `admin` and no password policy at all.

    Now the relaxed path has to be asked for by name: `OKR_ENV=development`,
    `dev`, `local`, `test` or `testing`. A customer-facing deployment profile or
    `OKR_SAAS_MODE=true` overrides even that, so a single-tenant install cannot be
    weaker than a production one by choosing an environment label.
    """

    if deployment_profile_name() in _STRICT_DEPLOYMENT_PROFILES:
        return True
    if get_bool_config("OKR_SAAS_MODE", False):
        return True
    return not is_development_environment_name(runtime_env_name())


def strong_password_requirements_met(password: str) -> bool:
    return (
        any(ch.islower() for ch in password)
        and any(ch.isupper() for ch in password)
        and any(ch.isdigit() for ch in password)
        and any(not ch.isalnum() for ch in password)
    )


def strict_password_policy_enabled(*, strict: Optional[bool] = None) -> bool:
    if strict is not None:
        return bool(strict)
    return get_bool_config(
        "OKR_ENFORCE_STRONG_PASSWORD_POLICY",
        default=is_production_runtime(),
    )


def validate_password_policy(
    password: str,
    *,
    field_name: str = "Password",
    strict: Optional[bool] = None,
) -> None:
    value = str(password or "")
    if not value:
        raise ValueError(f"{field_name} is required.")

    if not strict_password_policy_enabled(strict=strict):
        return

    if len(value) < _STRONG_PASSWORD_MIN_LENGTH:
        raise ValueError(
            f"{field_name} must be at least {_STRONG_PASSWORD_MIN_LENGTH} characters."
        )
    if not strong_password_requirements_met(value):
        raise ValueError(
            f"{field_name} must include uppercase, lowercase, number, and symbol characters."
        )
