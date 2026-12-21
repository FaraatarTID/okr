"""Domain read-query handlers.

Called by backend_app.read_query_helpers.read_query_payload; the facade owns
scope validation and dependency injection.
"""

from __future__ import annotations

from typing import Any


def handle_cycles_all(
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
    cycles = main._visible_cycles_for_scope(scope, list(main.get_all_cycles() or []))
    if main._scope_role(scope) == "member":
        if not cycles:
            cycles = main._visible_cycles_for_scope(
                scope, list(main.get_active_cycles() or [])
            )
        primary = main._pick_primary_active_cycle(
            [c for c in cycles if bool(getattr(c, "is_active", False))],
            scope,
        )
        cycles = [primary] if primary is not None else []
    return {
        "cycles": [
            payload
            for payload in (serialize_cycle(cycle) for cycle in cycles)
            if payload is not None
        ]
    }


def handle_cycles_active(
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
    cycles = main._visible_cycles_for_scope(scope, list(main.get_active_cycles() or []))
    if main._scope_role(scope) == "member":
        primary = main._pick_primary_active_cycle(cycles, scope)
        cycles = [primary] if primary is not None else []
    return {
        "cycles": [
            payload
            for payload in (serialize_cycle(cycle) for cycle in cycles)
            if payload is not None
        ]
    }


def handle_weekly_plan_active(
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
    date_value = (
        main._coerce_datetime(params.get("date"), field_name="date")
        if params.get("date")
        else None
    )
    plan = main.get_active_weekly_plan(user_id, date=date_value)
    return {"weekly_plan": serialize_weekly_plan(plan)}
