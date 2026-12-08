"""Login throttle state machine and transient-failure classification.

Split out of `src.crud_auth_helpers`, which remains the public entry point and
re-exports every name below so existing callers and monkeypatch targets keep working.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy import or_

from src.utils.time_utils import ensure_utc


def normalize_throttle_username_from_crud(*, username: str) -> str:
    return (username or "").strip().lower()


def normalize_client_ip_from_crud(*, client_ip: Optional[str]) -> Optional[str]:
    if not client_ip:
        return None
    value = str(client_ip).strip()
    if not value:
        return None
    if "," in value:
        value = value.split(",", 1)[0].strip()
    return value or None


def get_auth_throttle_states_from_crud(
    *,
    crud_module,
    session,
    normalized_username: str,
    normalized_ip: Optional[str],
):
    clauses = []
    if normalized_username:
        clauses.append(
            (crud_module.AuthThrottleState.scope == "user")
            & (crud_module.AuthThrottleState.identifier == normalized_username)
        )
    if normalized_ip:
        clauses.append(
            (crud_module.AuthThrottleState.scope == "ip")
            & (crud_module.AuthThrottleState.identifier == normalized_ip)
        )
    if not clauses:
        return None, None

    states = list(
        session.exec(
            crud_module.select(crud_module.AuthThrottleState).where(or_(*clauses))
        ).all()
    )
    user_state = None
    ip_state = None
    for state in states:
        scope = str(state.scope or "").lower()
        if scope == "user":
            user_state = state
        elif scope == "ip":
            ip_state = state
    return user_state, ip_state


def new_auth_throttle_state_from_crud(
    *,
    crud_module,
    scope: str,
    identifier: str,
    now,
):
    return crud_module.AuthThrottleState(
        scope=scope,
        identifier=identifier,
        failed_attempts=0,
        window_started_at=now,
    )


def remaining_lockout_seconds_from_crud(*, crud_module, state, now) -> int:
    if not state or not state.locked_until:
        return 0
    locked_until = ensure_utc(state.locked_until)
    checked_at = ensure_utc(now)
    if locked_until is None or checked_at is None:
        raise ValueError("auth throttle timestamps are required")
    delta = locked_until - checked_at
    remaining = int(delta.total_seconds())
    return remaining if remaining > 0 else 0


def prepare_throttle_state_for_check_from_crud(
    *,
    crud_module,
    state,
    now,
    window_seconds: int,
) -> int:
    remaining = crud_module._remaining_lockout_seconds(state, now)
    if remaining > 0:
        return remaining

    if state.locked_until is not None:
        state.locked_until = None
        state.failed_attempts = 0
        state.window_started_at = now
        state.updated_at = now
        return 0

    window_started = state.window_started_at or now
    checked_at = ensure_utc(now)
    window_start = ensure_utc(window_started)
    if checked_at is None or window_start is None:
        raise ValueError("auth throttle timestamps are required")
    if (checked_at - window_start).total_seconds() >= window_seconds:
        state.failed_attempts = 0
        state.window_started_at = now
        state.updated_at = now
    return 0


def record_failed_auth_attempt_from_crud(
    *,
    crud_module,
    state,
    now,
    window_seconds: int,
    max_attempts: int,
    lockout_seconds: int,
) -> int:
    crud_module._prepare_throttle_state_for_check(state, now, window_seconds)
    state.failed_attempts = int(state.failed_attempts or 0) + 1
    state.last_failed_at = now
    state.updated_at = now
    if state.failed_attempts >= max_attempts:
        state.locked_until = now + timedelta(seconds=lockout_seconds)
        state.failed_attempts = 0
        state.window_started_at = now
    return crud_module._remaining_lockout_seconds(state, now)


def clear_auth_throttle_state_from_crud(*, state, now) -> bool:
    if not state:
        return False
    if int(state.failed_attempts or 0) == 0 and state.locked_until is None:
        return False
    state.failed_attempts = 0
    state.window_started_at = now
    state.locked_until = None
    state.updated_at = now
    return True


def is_auth_throttle_operational_error_from_crud(*, exc) -> bool:
    statement = str(getattr(exc, "statement", "") or "").lower()
    message = str(getattr(exc, "orig", exc) or exc).lower()
    if "auth_throttle_state" in statement or "auth_throttle_state" in message:
        return True
    if "auth throttle" in message:
        return True
    schema_markers = (
        "auth_throttle",
        "ck_auth_throttle",
        "ux_auth_throttle",
        "ix_auth_throttle",
    )
    if any(marker in statement for marker in schema_markers):
        return True
    if any(marker in message for marker in schema_markers):
        return True
    return False


def is_auth_throttle_schema_operational_error_from_crud(*, exc) -> bool:
    statement = str(getattr(exc, "statement", "") or "").lower()
    message = str(getattr(exc, "orig", exc) or exc).lower()
    if "auth_throttle_state" not in statement and "auth_throttle_state" not in message:
        return False
    missing_schema_markers = (
        "no such table",
        "no such column",
        "has no column named",
        "does not exist",
        "undefined table",
        "undefined column",
    )
    return any(marker in message for marker in missing_schema_markers)


def is_transient_connection_operational_error_from_crud(*, exc) -> bool:
    message = str(getattr(exc, "orig", exc) or exc).lower()
    transient_markers = (
        "server closed the connection unexpectedly",
        "closed the connection unexpectedly",
        "connection reset by peer",
        "terminating connection",
        "could not connect to server",
        "connection refused",
        "connection timed out",
        "timeout expired",
        "too many connections",
        "eof detected",
        "ssl syscall error: eof detected",
    )
    return any(marker in message for marker in transient_markers)
