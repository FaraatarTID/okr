"""Domain read-query handlers.

Called by backend_app.read_query_helpers.read_query_payload; the facade owns
scope validation and dependency injection.
"""

from __future__ import annotations

from typing import Any


def handle_node_get(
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
    node_id = main._coerce_int(params.get("node_id"), field_name="node_id")
    requested_node_type = main._normalize_node_type(str(params.get("node_type") or ""))
    node = main.get_node(node_id, requested_node_type, actor_username=actor)
    payload = main._serialize_node_for_type(requested_node_type, node)
    if payload is None:
        return {"node": None}
    owner_id = main._node_owner_id(requested_node_type, payload)
    if owner_id is not None:
        main._require_allowed_user_id(scope, owner_id)
    return {"node": payload}


def handle_node_detect_type(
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
    node_id = main._coerce_int(params.get("node_id"), field_name="node_id")
    for label in ("INITIATIVE", "TASK", "KEY_RESULT", "OBJECTIVE", "GOAL"):
        candidate = main.get_node(node_id, label, actor_username=actor)
        if candidate:
            return {"node_type": label}
    return {"node_type": None}


def handle_krs_by_cycle(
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
    cycle_id = main._resolve_effective_cycle_id_for_scope(
        scope,
        main._coerce_int(params.get("cycle_id"), field_name="cycle_id"),
    )
    if cycle_id is None:
        raise main.HTTPException(status_code=400, detail="cycle_id is required.")
    limit_raw = params.get("limit")
    offset_raw = params.get("offset", 0)
    limit = (
        main._coerce_int(limit_raw, field_name="limit")
        if limit_raw is not None
        else None
    )
    if limit is not None and (limit < 1 or limit > 500):
        raise main.HTTPException(
            status_code=400, detail="limit must be between 1 and 500."
        )
    offset = main._coerce_int(offset_raw, field_name="offset")
    krs = list(main.get_all_krs_by_cycle(cycle_id, limit=limit, offset=offset) or [])
    if not bool(scope.get("is_admin", False)):
        owner_ids = {int(value) for value in (scope.get("owner_ids") or set())}
        filtered = []
        for kr in krs:
            goal_owner_id = getattr(
                getattr(getattr(kr, "objective", None), "goal", None),
                "owner_id",
                None,
            )
            if goal_owner_id is not None and int(goal_owner_id) in owner_ids:
                filtered.append(kr)
        krs = filtered
    return {
        "key_results": [
            payload
            for payload in (
                main._serialize_key_result(
                    key_result,
                    include_tasks=False,
                    include_check_ins=False,
                    include_objective=True,
                )
                for key_result in krs
            )
            if payload is not None
        ]
    }


def handle_initiatives_by_cycle(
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
    legacy_kind = kind == "tasks.by_cycle"
    cycle_id = main._resolve_effective_cycle_id_for_scope(
        scope,
        main._coerce_int(params.get("cycle_id"), field_name="cycle_id"),
    )
    if cycle_id is None:
        raise main.HTTPException(status_code=400, detail="cycle_id is required.")
    limit_raw = params.get("limit")
    offset_raw = params.get("offset", 0)
    limit = (
        main._coerce_int(limit_raw, field_name="limit")
        if limit_raw is not None
        else None
    )
    if limit is not None and (limit < 1 or limit > 500):
        raise main.HTTPException(
            status_code=400, detail="limit must be between 1 and 500."
        )
    offset = main._coerce_int(offset_raw, field_name="offset")
    if legacy_kind:
        initiatives = list(
            main.get_all_tasks_by_cycle(cycle_id, limit=limit, offset=offset) or []
        )
    else:
        initiatives = list(
            main.get_all_initiatives_by_cycle(cycle_id, limit=limit, offset=offset)
            or []
        )
    initiatives = main._filter_tasks_for_scope(initiatives, scope)
    serialized = [
        payload
        for payload in (
            main._serialize_task(
                initiative,
                include_key_result=True,
                include_work_logs=False,
                minimal_parent_context=not main._task_goal_owner_in_scope(
                    initiative, scope
                ),
                legacy=legacy_kind,
            )
            for initiative in initiatives
        )
        if payload is not None
    ]
    return {
        "initiatives": serialized,
        # Deprecated compatibility mirror of initiatives.
        "tasks": serialized,
    }


def handle_mindmap_root(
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
    node_id = main._coerce_int(params.get("node_id"), field_name="node_id")
    node_type_raw = str(params.get("node_type") or "").strip()
    resolved_node_type = node_type_raw.upper() if node_type_raw else None
    if resolved_node_type is None:
        for label in ("GOAL", "OBJECTIVE", "KEY_RESULT", "INITIATIVE", "TASK"):
            candidate = main.get_node(node_id, label, actor_username=actor)
            if candidate:
                resolved_node_type = label
                break
    if not resolved_node_type:
        return {"node": None, "node_type": None}

    resolved_node_type = main._normalize_node_type(resolved_node_type)
    scoped_node = main.get_node(node_id, resolved_node_type, actor_username=actor)
    if not scoped_node:
        return {"node": None, "node_type": resolved_node_type}

    if resolved_node_type == "GOAL":
        full_goal = main.get_goal_tree(node_id)
        node_payload = main._serialize_goal(full_goal, include_objectives=True)
    elif resolved_node_type == "OBJECTIVE":
        node_payload = main._serialize_objective(
            scoped_node,
            include_key_results=True,
            include_goal=False,
        )
    elif resolved_node_type == "KEY_RESULT":
        node_payload = main._serialize_key_result(
            scoped_node,
            include_tasks=True,
            include_check_ins=False,
            include_objective=False,
        )
    elif resolved_node_type in {"INITIATIVE", "TASK"}:
        node_payload = main._serialize_task(
            scoped_node,
            include_key_result=False,
            include_work_logs=True,
        )
        if resolved_node_type == "TASK" and isinstance(node_payload, dict):
            node_payload = {
                **node_payload,
                "__tablename__": "task",
                "node_type": "TASK",
            }
    else:
        node_payload = main._serialize_node_for_type(resolved_node_type, scoped_node)
    return {"node": node_payload, "node_type": resolved_node_type}
