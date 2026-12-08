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

# bcrypt hashes at most 72 bytes and, since 4.1, raises instead of truncating anything
# longer. Versions before that silently hashed the first 72 bytes, so a password and its
# 72-byte prefix were the same credential.
#
# The limit is BYTES, not characters, and the two are not interchangeable: a character
# outside ASCII costs more than one byte, so `"س" * 40` is 40 characters but 80 bytes and
# is over the limit, while a 40-character ASCII password is not. Checking `len(value)`
# here would pass passwords bcrypt then refuses, which is how this produced a 500 rather
# than a validation message.
_BCRYPT_MAX_PASSWORD_BYTES = 72


def password_byte_length(password: str) -> int:
    """The length bcrypt sees, which is what its limit applies to."""

    return len(str(password or "").encode("utf-8"))


def password_exceeds_bcrypt_limit(password: str) -> bool:
    return password_byte_length(password) > _BCRYPT_MAX_PASSWORD_BYTES


def _password_limit_detail(value: str) -> str:
    """Explain an over-limit password in the terms the person typing it can check.

    A byte count alone is not actionable: someone who typed 40 characters is told they
    are over a limit of 72 and reasonably concludes the message is wrong. Naming both
    counts shows which one ran out, and the note is conditional so an all-ASCII password
    (where the two agree) is not given an irrelevant explanation.
    """

    characters = len(value)
    length = password_byte_length(value)
    detail = f"this one is {characters} characters and {length} bytes"
    if characters == length:
        return detail
    return f"{detail}; characters outside ASCII use more than one byte each"


def validate_password_bytes(password: str, *, field_name: str = "Password") -> None:
    """Refuse a password the hash function cannot take whole.

    This is not a policy choice, so it is enforced in every environment and ahead of the
    strict-mode gate below: a relaxed install must still not accept a password that
    cannot be hashed.
    """

    if password_exceeds_bcrypt_limit(password):
        raise ValueError(
            f"{field_name} must be at most {_BCRYPT_MAX_PASSWORD_BYTES} bytes "
            f"({_password_limit_detail(password)})."
        )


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

    # Ahead of the strict gate on purpose. `hashpw` raises beyond 72 bytes whatever the
    # policy says, so a relaxed environment that skipped this would accept the password
    # at the API boundary and then fail inside the hash call, which is a 500 rather than
    # a validation message the caller can act on.
    validate_password_bytes(value, field_name=field_name)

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
