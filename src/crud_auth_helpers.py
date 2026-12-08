"""Authentication and user-management service helpers for crud.py.

This module intentionally operates through a `crud_module` dependency handle.
That preserves monkeypatch behavior in tests and keeps `crud.py` import surface
stable while allowing phased extraction of large logic blocks.

The implementations live in `crud_auth_password`, `crud_auth_throttle`,
`crud_auth_users`, and `crud_auth_authenticate`. Every name is re-exported here so
callers and tests that patch through `crud_auth_helpers` keep working.
"""

from __future__ import annotations

import importlib
from typing import Optional


from src.crud_auth_authenticate import (  # noqa: F401
    authenticate_user_from_crud,
    authenticate_user_without_throttle_from_crud,
    authenticate_user_detailed_from_crud,
)
from src.crud_auth_password import (  # noqa: F401
    auth_throttle_fail_open_allowed_from_crud,
    is_placeholder_bootstrap_admin_password,
    resolve_bootstrap_admin_password_from_crud,
    legacy_placeholder_bootstrap_admin_passwords,
    hash_password_from_crud,
    verify_password_from_crud,
)
from src.crud_auth_throttle import (  # noqa: F401
    normalize_throttle_username_from_crud,
    normalize_client_ip_from_crud,
    get_auth_throttle_states_from_crud,
    new_auth_throttle_state_from_crud,
    remaining_lockout_seconds_from_crud,
    prepare_throttle_state_for_check_from_crud,
    record_failed_auth_attempt_from_crud,
    clear_auth_throttle_state_from_crud,
    is_auth_throttle_operational_error_from_crud,
    is_auth_throttle_schema_operational_error_from_crud,
    is_transient_connection_operational_error_from_crud,
)

from src.crud_auth_users import (  # noqa: F401
    create_user_from_crud,
    get_user_by_username_from_crud,
    get_user_by_id_from_crud,
    get_all_users_from_crud,
    get_team_members_from_crud,
    get_user_goals_from_crud,
    get_user_goals_simple_from_crud,
    goal_owner_predicate_by_username_from_crud,
    goal_owner_predicate_by_user_id_from_crud,
    timer_owner_predicate_by_username_from_crud,
    can_manage_goal_from_crud,
    can_manage_owner_from_crud,
    resolve_goal_for_node_from_crud,
    authorize_node_mutation_from_crud,
    authorize_node_scoped_access_from_crud,
    require_actor_user_from_crud,
    require_admin_actor_from_crud,
    authorize_self_or_admin_from_crud,
    update_user_from_crud,
    reset_user_password_from_crud,
    ensure_admin_exists_once_from_crud,
    ensure_admin_exists_from_crud,
)


def _crud_module_context():
    crud_module = importlib.import_module("src.crud")
    if crud_module is None:
        raise RuntimeError(
            "src.crud module is not available for CRUD auth helper context."
        )
    return crud_module


def _goal_owner_predicate_by_username(username: str):
    return goal_owner_predicate_by_username_from_crud(
        crud_module=_crud_module_context(),
        username=username,
    )


def _goal_owner_predicate_by_user_id(user_id: int):
    return goal_owner_predicate_by_user_id_from_crud(
        crud_module=_crud_module_context(),
        user_id=user_id,
    )


def _timer_owner_predicate_by_username(username: str):
    return timer_owner_predicate_by_username_from_crud(
        crud_module=_crud_module_context(),
        username=username,
    )


def _can_manage_goal(session, actor, goal) -> bool:
    return can_manage_goal_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        actor=actor,
        goal=goal,
    )


def _can_manage_owner(session, actor, owner_id: int | None) -> bool:
    return can_manage_owner_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        actor=actor,
        owner_id=owner_id,
    )


def _resolve_goal_for_node(session, node_type: str, node_id: int):
    return resolve_goal_for_node_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        node_id=node_id,
        node_type_upper=node_type,
    )


def _authorize_node_mutation(
    session, node_type: str, node_id: int, actor_username: Optional[str]
):
    return authorize_node_mutation_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        node_type=node_type,
        node_id=node_id,
        actor_username=actor_username,
    )


def _authorize_node_scoped_access(
    session, node_type: str, node_id: int, actor_username: Optional[str]
):
    return authorize_node_scoped_access_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        node_type=node_type,
        node_id=node_id,
        actor_username=actor_username,
    )


def get_user_goals(username: str, cycle_id: int):
    return get_user_goals_from_crud(
        crud_module=_crud_module_context(),
        username=username,
        cycle_id=cycle_id,
    )


def _require_actor_user(session, actor_username: Optional[str]):
    return require_actor_user_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        actor_username=actor_username,
    )


def _require_admin_actor(session, actor_username: Optional[str]):
    return require_admin_actor_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        actor_username=actor_username,
    )


def _authorize_self_or_admin(
    session, actor_username: Optional[str], target_user_id: int
):
    return authorize_self_or_admin_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        actor_username=actor_username,
        target_user_id=target_user_id,
    )


def _normalize_throttle_username(username: str) -> str:
    return normalize_throttle_username_from_crud(username=username)


def _normalize_client_ip(client_ip: Optional[str]) -> Optional[str]:
    return normalize_client_ip_from_crud(client_ip=client_ip)


def _get_auth_throttle_states(
    session, normalized_username: str, normalized_ip: Optional[str]
):
    return get_auth_throttle_states_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        normalized_username=normalized_username,
        normalized_ip=normalized_ip,
    )


def _new_auth_throttle_state(scope: str, identifier: str, now):
    return new_auth_throttle_state_from_crud(
        crud_module=_crud_module_context(),
        scope=scope,
        identifier=identifier,
        now=now,
    )


def _remaining_lockout_seconds(state, now) -> int:
    return remaining_lockout_seconds_from_crud(
        crud_module=_crud_module_context(),
        state=state,
        now=now,
    )


def _prepare_throttle_state_for_check(state, now, window_seconds: int) -> int:
    return prepare_throttle_state_for_check_from_crud(
        crud_module=_crud_module_context(),
        state=state,
        now=now,
        window_seconds=window_seconds,
    )


def _record_failed_auth_attempt(
    state,
    now,
    window_seconds: int,
    max_attempts: int,
    lockout_seconds: int,
) -> int:
    return record_failed_auth_attempt_from_crud(
        crud_module=_crud_module_context(),
        state=state,
        now=now,
        window_seconds=window_seconds,
        max_attempts=max_attempts,
        lockout_seconds=lockout_seconds,
    )


def _clear_auth_throttle_state(state, now) -> bool:
    return clear_auth_throttle_state_from_crud(
        state=state,
        now=now,
    )


def _is_auth_throttle_operational_error(exc) -> bool:
    return is_auth_throttle_operational_error_from_crud(exc=exc)


def _is_auth_throttle_schema_operational_error(exc) -> bool:
    return is_auth_throttle_schema_operational_error_from_crud(exc=exc)


def _is_transient_connection_operational_error(exc) -> bool:
    return is_transient_connection_operational_error_from_crud(exc=exc)


def _authenticate_user_without_throttle(
    session,
    username: str,
    password: str,
    normalized_username: str,
    normalized_ip: Optional[str],
):
    return authenticate_user_without_throttle_from_crud(
        crud_module=_crud_module_context(),
        session=session,
        username=username,
        password=password,
        normalized_username=normalized_username,
        normalized_ip=normalized_ip,
    )


def authenticate_user_detailed(
    username: str, password: str, client_ip: Optional[str] = None
):
    return authenticate_user_detailed_from_crud(
        crud_module=_crud_module_context(),
        username=username,
        password=password,
        client_ip=client_ip,
    )


def authenticate_user(username: str, password: str, client_ip: Optional[str] = None):
    return authenticate_user_from_crud(
        crud_module=_crud_module_context(),
        username=username,
        password=password,
        client_ip=client_ip,
    )


def ensure_admin_exists() -> bool:
    return ensure_admin_exists_from_crud(crud_module=_crud_module_context())


def ensure_admin_exists_once() -> bool:
    return ensure_admin_exists_once_from_crud(crud_module=_crud_module_context())
