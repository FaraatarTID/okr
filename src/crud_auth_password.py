"""Password hashing and bootstrap admin password policy.

Split out of `src.crud_auth_helpers`, which remains the public entry point and
re-exports every name below so existing callers and monkeypatch targets keep working.
"""

from __future__ import annotations

import os

import bcrypt

from src.domain.password_policy import (
    is_production_runtime,
    password_exceeds_bcrypt_limit,
    validate_password_bytes,
    validate_password_policy,
)


_BOOTSTRAP_ADMIN_PASSWORD_PLACEHOLDERS = {
    "CHANGE_ME",
    "CHANGE_ME_BOOTSTRAP_ADMIN_PASSWORD",
    "CHANGE_ME_STRONG_BOOTSTRAP_PASSWORD",
    "YOUR_STRONG_BOOTSTRAP_PASSWORD",
    "REPLACE_ME",
}
# Passwords an earlier build would accept as the administrator's own password and
# never ask anyone to change. Not part of the deny-list above, because a configured
# bootstrap password of "admin" is already refused by the length policy; these are
# only for finding accounts that already exist with one of them.
_LEGACY_FALLBACK_ADMIN_PASSWORDS = {"admin"}


def auth_throttle_fail_open_allowed_from_crud(*, crud_module) -> bool:
    if is_production_runtime():
        return False
    return crud_module.get_bool_config(
        "OKR_AUTH_ALLOW_THROTTLE_FAIL_OPEN",
        default=False,
    )


def is_placeholder_bootstrap_admin_password(value: str) -> bool:
    normalized = str(value or "").strip().upper()
    if not normalized:
        return False
    return normalized in _BOOTSTRAP_ADMIN_PASSWORD_PLACEHOLDERS


def resolve_bootstrap_admin_password_from_crud(*, crud_module) -> str:
    configured = str(os.getenv(crud_module._BOOTSTRAP_ADMIN_PASSWORD_ENV, "")).strip()
    if configured:
        if is_placeholder_bootstrap_admin_password(configured):
            if is_production_runtime():
                raise RuntimeError(
                    f"{crud_module._BOOTSTRAP_ADMIN_PASSWORD_ENV} is still a "
                    "placeholder. Set it to a strong password, or set "
                    "OKR_ENV=development for a disposable local stack."
                )
            configured = ""
    if configured:
        validate_password_policy(
            configured,
            field_name="Bootstrap admin password",
            strict=True,
        )
        return configured

    if is_production_runtime():
        raise RuntimeError(
            "Production requires "
            f"{crud_module._BOOTSTRAP_ADMIN_PASSWORD_ENV} with a strong password. "
            "Set it, or set OKR_ENV=development for a disposable local stack."
        )

    return "admin"


def legacy_placeholder_bootstrap_admin_passwords() -> tuple[str, ...]:
    return tuple(
        sorted(
            _BOOTSTRAP_ADMIN_PASSWORD_PLACEHOLDERS | _LEGACY_FALLBACK_ADMIN_PASSWORDS
        )
    )


def hash_password_from_crud(*, password: str) -> str:
    # Belt and braces with `validate_password_policy`: this is the function that would
    # raise bcrypt's own ValueError, and its callers include the bootstrap and repair
    # paths that build a hash outside the request schemas. Raising the policy's message
    # here means every route to an over-long hash fails with an answer the caller can
    # act on rather than an opaque 500.
    validate_password_bytes(password)
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password_from_crud(*, password: str, password_hash: str) -> bool:
    # bcrypt raises beyond 72 bytes instead of comparing. Letting that escape made
    # POST /v1/auth/login an unauthenticated 500 -- and because the caller only reaches
    # this function once it has found the user row (`user and user.is_active and
    # verify_password(...)`), the 500 was returned for existing accounts and
    # AUTH_INVALID_CREDENTIALS for unknown ones. That difference is a username
    # enumeration oracle, so the failure mode matters as much as the status code.
    #
    # No password that long can be correct: `validate_password_bytes` refuses one at
    # every point where a password is set, so a stored hash is always of a value within
    # the limit. Returning False keeps the answer identical to any other wrong password.
    if password_exceeds_bcrypt_limit(password):
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
