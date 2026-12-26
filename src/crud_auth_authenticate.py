"""Authentication entry points, including the detailed failure path.

This slice depends on the password, throttle, database, audit and contract
modules directly. `src.crud_auth_helpers` re-exports every name below so existing
callers keep working.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Optional

from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlmodel import select

from src.audit import audit_log
from src.crud_auth_password import (
    auth_throttle_fail_open_allowed_from_crud,
    hash_password_from_crud,
    verify_password_from_crud,
)
from src.crud_auth_throttle import (
    clear_auth_throttle_state_from_crud,
    get_auth_throttle_states_from_crud,
    is_auth_throttle_operational_error_from_crud,
    is_auth_throttle_schema_operational_error_from_crud,
    new_auth_throttle_state_from_crud,
    normalize_client_ip_from_crud,
    normalize_throttle_username_from_crud,
    prepare_throttle_state_for_check_from_crud,
    record_failed_auth_attempt_from_crud,
)
from src.database import get_session_context
from src.domain.crud_contracts import (
    AUTH_IP_MAX_ATTEMPTS,
    AUTH_IP_WINDOW_SECONDS,
    AUTH_LOCKOUT_SECONDS,
    AUTH_USER_MAX_ATTEMPTS,
    AUTH_USER_WINDOW_SECONDS,
)
from src.models import User
from src.utils.time_utils import utc_now_naive


@lru_cache(maxsize=1)
def _dummy_hash() -> str:
    # Not a credential: a throwaway value hashed once so unknown usernames still pay
    # a real bcrypt verification for timing parity.
    return hash_password_from_crud(password="unused-timing-equaliser-A1!")  # noqa: S106


def authenticate_user_from_crud(
    *,
    username: str,
    password: str,
    client_ip: Optional[str] = None,
):
    return authenticate_user_detailed_from_crud(
        username=username,
        password=password,
        client_ip=client_ip,
    )["user"]


def authenticate_user_without_throttle_from_crud(
    *,
    session,
    username: str,
    password: str,
    normalized_username: str,
    normalized_ip: Optional[str],
) -> Dict[str, Any]:
    user = session.exec(select(User).where(User.username == username)).first()
    password_ok = verify_password_from_crud(
        password=password,
        password_hash=user.password_hash if user else _dummy_hash(),
    )
    if user and user.is_active and password_ok:
        audit_log(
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

    audit_log(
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
    username: str,
    password: str,
    client_ip: Optional[str] = None,
) -> Dict[str, Any]:
    now = utc_now_naive()
    normalized_username = normalize_throttle_username_from_crud(username=username)
    normalized_ip = normalize_client_ip_from_crud(client_ip=client_ip)

    with get_session_context() as session:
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
            user_state, ip_state = get_auth_throttle_states_from_crud(
                session=session,
                normalized_username=normalized_username,
                normalized_ip=normalized_ip,
            )

            user_lock_remaining = (
                prepare_throttle_state_for_check_from_crud(
                    state=user_state,
                    now=now,
                    window_seconds=AUTH_USER_WINDOW_SECONDS,
                )
                if user_state
                else 0
            )
            ip_lock_remaining = (
                prepare_throttle_state_for_check_from_crud(
                    state=ip_state,
                    now=now,
                    window_seconds=AUTH_IP_WINDOW_SECONDS,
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
                audit_log(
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

            user = session.exec(select(User).where(User.username == username)).first()
            password_ok = verify_password_from_crud(
                password=password,
                password_hash=user.password_hash if user else _dummy_hash(),
            )
            if user and user.is_active and password_ok:
                user_state_changed = clear_auth_throttle_state_from_crud(
                    state=user_state, now=now
                )
                ip_state_changed = clear_auth_throttle_state_from_crud(
                    state=ip_state, now=now
                )
                if user_state and user_state_changed:
                    session.add(user_state)
                if ip_state and ip_state_changed:
                    session.add(ip_state)

                audit_log(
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
                user_state = new_auth_throttle_state_from_crud(
                    scope="user",
                    identifier=normalized_username,
                    now=now,
                )
            if normalized_ip and ip_state is None:
                ip_state = new_auth_throttle_state_from_crud(
                    scope="ip",
                    identifier=normalized_ip,
                    now=now,
                )

            user_lock_remaining = (
                record_failed_auth_attempt_from_crud(
                    state=user_state,
                    now=now,
                    window_seconds=AUTH_USER_WINDOW_SECONDS,
                    max_attempts=AUTH_USER_MAX_ATTEMPTS,
                    lockout_seconds=AUTH_LOCKOUT_SECONDS,
                )
                if user_state
                else 0
            )
            ip_lock_remaining = (
                record_failed_auth_attempt_from_crud(
                    state=ip_state,
                    now=now,
                    window_seconds=AUTH_IP_WINDOW_SECONDS,
                    max_attempts=AUTH_IP_MAX_ATTEMPTS,
                    lockout_seconds=AUTH_LOCKOUT_SECONDS,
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
                audit_log(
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

            audit_log(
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
        except OperationalError as exc:
            session.rollback()
            fallback_reason = (
                "auth_throttle_schema_error"
                if is_auth_throttle_schema_operational_error_from_crud(exc=exc)
                else (
                    "auth_throttle_operational_error"
                    if is_auth_throttle_operational_error_from_crud(exc=exc)
                    else "auth_operational_error"
                )
            )
            if (
                is_auth_throttle_operational_error_from_crud(exc=exc)
                and not auth_throttle_fail_open_allowed_from_crud()
            ):
                audit_log(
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
            audit_log(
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
                return authenticate_user_without_throttle_from_crud(
                    session=session,
                    username=username,
                    password=password,
                    normalized_username=normalized_username,
                    normalized_ip=normalized_ip,
                )
            except OperationalError:
                raise exc
