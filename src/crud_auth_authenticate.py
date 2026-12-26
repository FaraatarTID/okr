"""Authentication entry points, including the detailed failure path.

Split out of `src.crud_auth_helpers`, which remains the public entry point and
re-exports every name below so existing callers and monkeypatch targets keep working.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Optional

from sqlalchemy import text


@lru_cache(maxsize=1)
def _dummy_hash(crud_module) -> str:
    return crud_module.hash_password("unused-timing-equaliser-A1!")


def authenticate_user_from_crud(
    *,
    crud_module,
    username: str,
    password: str,
    client_ip: Optional[str] = None,
):
    return crud_module.authenticate_user_detailed(
        username,
        password,
        client_ip=client_ip,
    )["user"]


def authenticate_user_without_throttle_from_crud(
    *,
    crud_module,
    session,
    username: str,
    password: str,
    normalized_username: str,
    normalized_ip: Optional[str],
) -> Dict[str, Any]:
    user = session.exec(
        crud_module.select(crud_module.User).where(
            crud_module.User.username == username
        )
    ).first()
    password_ok = crud_module.verify_password(
        password, user.password_hash if user else _dummy_hash(crud_module)
    )
    if user and user.is_active and password_ok:
        crud_module.audit_log(
            "login",
            "user",
            actor=username,
            details={
                "success": True,
                "client_ip": normalized_ip,
                "auth_throttle_mode": "bypassed_due_to_schema_error",
            },
        )
        return {
            "user": user,
            "success": True,
            "error_code": None,
            "retry_after_seconds": 0,
            "lock_scope": None,
        }

    crud_module.audit_log(
        "login",
        "user",
        actor=normalized_username or username,
        details={
            "success": False,
            "reason": "invalid_credentials",
            "client_ip": normalized_ip,
            "auth_throttle_mode": "bypassed_due_to_schema_error",
        },
    )
    return {
        "user": None,
        "success": False,
        "error_code": "AUTH_INVALID_CREDENTIALS",
        "retry_after_seconds": 0,
        "lock_scope": None,
    }


def authenticate_user_detailed_from_crud(
    *,
    crud_module,
    username: str,
    password: str,
    client_ip: Optional[str] = None,
) -> Dict[str, Any]:
    now = crud_module.utc_now_naive()
    normalized_username = crud_module._normalize_throttle_username(username)
    normalized_ip = crud_module._normalize_client_ip(client_ip)

    with crud_module.get_session_context() as session:
        try:
            if session.get_bind().dialect.name == "postgresql":
                for key in (
                    f"auth:ip:{normalized_ip}" if normalized_ip else None,
                    f"auth:user:{normalized_username}",
                ):
                    if key:
                        session.execute(
                            text(
                                "SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"
                            ),
                            {"k": key},
                        )
            user_state, ip_state = crud_module._get_auth_throttle_states(
                session,
                normalized_username,
                normalized_ip,
            )

            user_lock_remaining = (
                crud_module._prepare_throttle_state_for_check(
                    user_state,
                    now,
                    crud_module.AUTH_USER_WINDOW_SECONDS,
                )
                if user_state
                else 0
            )
            ip_lock_remaining = (
                crud_module._prepare_throttle_state_for_check(
                    ip_state,
                    now,
                    crud_module.AUTH_IP_WINDOW_SECONDS,
                )
                if ip_state
                else 0
            )
            lock_remaining = max(user_lock_remaining, ip_lock_remaining)
            if lock_remaining > 0:
                lock_scope = (
                    "both"
                    if user_lock_remaining and ip_lock_remaining
                    else ("user" if user_lock_remaining else "ip")
                )
                error_code = (
                    "AUTH_LOCKED_BOTH"
                    if lock_scope == "both"
                    else (
                        "AUTH_LOCKED_USER" if lock_scope == "user" else "AUTH_LOCKED_IP"
                    )
                )
                crud_module.audit_log(
                    "login",
                    "user",
                    actor=normalized_username or username,
                    details={
                        "success": False,
                        "reason": "locked",
                        "error_code": error_code,
                        "lock_scope": lock_scope,
                        "retry_after_seconds": lock_remaining,
                        "client_ip": normalized_ip,
                    },
                )
                return {
                    "user": None,
                    "success": False,
                    "error_code": error_code,
                    "retry_after_seconds": lock_remaining,
                    "lock_scope": lock_scope,
                }

            user = session.exec(
                crud_module.select(crud_module.User).where(
                    crud_module.User.username == username
                )
            ).first()
            password_ok = crud_module.verify_password(
                password, user.password_hash if user else _dummy_hash(crud_module)
            )
            if user and user.is_active and password_ok:
                user_state_changed = crud_module._clear_auth_throttle_state(
                    user_state, now
                )
                ip_state_changed = crud_module._clear_auth_throttle_state(ip_state, now)
                if user_state and user_state_changed:
                    session.add(user_state)
                if ip_state and ip_state_changed:
                    session.add(ip_state)

                crud_module.audit_log(
                    "login",
                    "user",
                    actor=username,
                    details={"success": True, "client_ip": normalized_ip},
                )
                return {
                    "user": user,
                    "success": True,
                    "error_code": None,
                    "retry_after_seconds": 0,
                    "lock_scope": None,
                }

            if normalized_username and user_state is None:
                user_state = crud_module._new_auth_throttle_state(
                    "user",
                    normalized_username,
                    now,
                )
            if normalized_ip and ip_state is None:
                ip_state = crud_module._new_auth_throttle_state(
                    "ip",
                    normalized_ip,
                    now,
                )

            user_lock_remaining = (
                crud_module._record_failed_auth_attempt(
                    user_state,
                    now,
                    crud_module.AUTH_USER_WINDOW_SECONDS,
                    crud_module.AUTH_USER_MAX_ATTEMPTS,
                    crud_module.AUTH_LOCKOUT_SECONDS,
                )
                if user_state
                else 0
            )
            ip_lock_remaining = (
                crud_module._record_failed_auth_attempt(
                    ip_state,
                    now,
                    crud_module.AUTH_IP_WINDOW_SECONDS,
                    crud_module.AUTH_IP_MAX_ATTEMPTS,
                    crud_module.AUTH_LOCKOUT_SECONDS,
                )
                if ip_state
                else 0
            )

            if user_state:
                session.add(user_state)
            if ip_state:
                session.add(ip_state)

            lock_remaining = max(user_lock_remaining, ip_lock_remaining)
            if lock_remaining > 0:
                lock_scope = (
                    "both"
                    if user_lock_remaining and ip_lock_remaining
                    else ("user" if user_lock_remaining else "ip")
                )
                error_code = (
                    "AUTH_LOCKED_BOTH"
                    if lock_scope == "both"
                    else (
                        "AUTH_LOCKED_USER" if lock_scope == "user" else "AUTH_LOCKED_IP"
                    )
                )
                crud_module.audit_log(
                    "login",
                    "user",
                    actor=normalized_username or username,
                    details={
                        "success": False,
                        "reason": "locked",
                        "error_code": error_code,
                        "lock_scope": lock_scope,
                        "retry_after_seconds": lock_remaining,
                        "client_ip": normalized_ip,
                    },
                )
                return {
                    "user": None,
                    "success": False,
                    "error_code": error_code,
                    "retry_after_seconds": lock_remaining,
                    "lock_scope": lock_scope,
                }

            crud_module.audit_log(
                "login",
                "user",
                actor=normalized_username or username,
                details={
                    "success": False,
                    "reason": "invalid_credentials",
                    "client_ip": normalized_ip,
                },
            )
            return {
                "user": None,
                "success": False,
                "error_code": "AUTH_INVALID_CREDENTIALS",
                "retry_after_seconds": 0,
                "lock_scope": None,
            }
        except crud_module.OperationalError as exc:
            session.rollback()
            fallback_reason = (
                "auth_throttle_schema_error"
                if crud_module._is_auth_throttle_schema_operational_error(exc)
                else (
                    "auth_throttle_operational_error"
                    if crud_module._is_auth_throttle_operational_error(exc)
                    else "auth_operational_error"
                )
            )
            if (
                crud_module._is_auth_throttle_operational_error(exc)
                and not crud_module._auth_throttle_fail_open_allowed()
            ):
                crud_module.audit_log(
                    "login",
                    "user",
                    actor=normalized_username or username,
                    details={
                        "success": False,
                        "reason": "auth_throttle_temporarily_unavailable",
                        "error_code": "AUTH_TEMP_UNAVAILABLE",
                        "client_ip": normalized_ip,
                    },
                )
                return {
                    "user": None,
                    "success": False,
                    "error_code": "AUTH_TEMP_UNAVAILABLE",
                    "retry_after_seconds": 0,
                    "lock_scope": None,
                }
            crud_module.audit_log(
                "login",
                "user",
                actor=normalized_username or username,
                details={
                    "success": False,
                    "reason": fallback_reason,
                    "client_ip": normalized_ip,
                },
            )
            try:
                return crud_module._authenticate_user_without_throttle(
                    session=session,
                    username=username,
                    password=password,
                    normalized_username=normalized_username,
                    normalized_ip=normalized_ip,
                )
            except crud_module.OperationalError:
                raise exc
