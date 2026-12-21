"""Domain read-query handlers.

Called by backend_app.read_query_helpers.read_query_payload; the facade owns
scope validation and dependency injection.
"""

from __future__ import annotations

from typing import Any


def handle_users_by_username(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    username = str(params.get("username") or "").strip()
    if not username:
        return {"user": None}
    user = main.get_user_by_username(username)
    user_payload = user_serializer(user)
    if user_payload is None:
        return {"user": None}
    main._require_allowed_user_id(scope, int(user_payload["id"]))
    return {"user": user_payload}


def handle_users_by_id(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    user_id = main._coerce_int(params.get("user_id"), field_name="user_id")
    main._require_allowed_user_id(scope, user_id)
    return {"user": user_serializer(main.get_user_by_id(user_id))}


def handle_users_all(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    users = list(main.get_all_users() or [])
    owner_ids = {int(value) for value in (scope.get("owner_ids") or set())}
    if not bool(scope.get("is_admin", False)):
        users = [
            user for user in users if int(getattr(user, "id", 0) or 0) in owner_ids
        ]
    return {
        "users": [
            payload
            for payload in (user_serializer(user) for user in users)
            if payload is not None
        ]
    }


def handle_users_team_members(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    manager_id = main._coerce_int(params.get("manager_id"), field_name="manager_id")
    main._require_allowed_user_id(scope, manager_id)
    users = list(main.get_team_members(manager_id) or [])
    owner_ids = {int(value) for value in (scope.get("owner_ids") or set())}
    if not bool(scope.get("is_admin", False)):
        users = [
            user for user in users if int(getattr(user, "id", 0) or 0) in owner_ids
        ]
    return {
        "users": [
            payload
            for payload in (user_serializer(user) for user in users)
            if payload is not None
        ]
    }


def handle_teams_all(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    teams = list(main.get_all_teams() or [])
    return {
        "teams": [
            payload
            for payload in (
                main._serialize_team(team)
                for team in teams
                if _team_visible_for_scope(team, scope)
            )
            if payload is not None
        ]
    }


def handle_teams_by_id(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    scope: dict[str, Any],
    user_serializer: Any,
    serialize_cycle: Any,
    serialize_weekly_plan: Any,
    _team_visible_for_scope: Any,
    _enum_value: Any,
) -> dict:
    team_id = main._coerce_int(params.get("team_id"), field_name="team_id")
    team = main.get_team_by_id(team_id)
    if team is not None and not _team_visible_for_scope(team, scope):
        # Report it as absent rather than forbidden: a 403 would confirm that
        # the team exists, which is the disclosure the filter is here to avoid.
        team = None
    return {"team": main._serialize_team(team)}
