"""Domain read-query handlers.

Called by backend_app.read_query_helpers.read_query_payload; the facade owns
scope validation and dependency injection.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


def handle_work_logs_by_range(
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
    start_date = main._coerce_datetime(
        params.get("start_date"),
        field_name="start_date",
    )
    end_date = main._coerce_datetime(
        params.get("end_date"),
        field_name="end_date",
    )
    if start_date and end_date:
        range_days = (end_date - start_date).days
        if range_days > 90:
            raise main.HTTPException(
                status_code=400,
                detail="Date range must not exceed 90 days.",
            )
    logs = list(main.get_work_logs_by_date_range(user_id, start_date, end_date) or [])
    return {
        "work_logs": [
            payload
            for payload in (
                main._serialize_work_log(work_log, include_task=True)
                for work_log in logs
            )
            if payload is not None
        ]
    }


def handle_work_logs_by_initiative(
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
    legacy_kind = kind == "work_logs.by_task"
    if legacy_kind:
        initiative_id = main._coerce_int(params.get("task_id"), field_name="task_id")
    else:
        raw_id = params.get("initiative_id")
        if raw_id is None:
            raw_id = params.get("task_id")
        initiative_id = main._coerce_int(raw_id, field_name="initiative_id")
    initiative_node = main.get_node(
        initiative_id,
        "TASK" if legacy_kind else "INITIATIVE",
        actor_username=actor,
    )
    if not initiative_node:
        return {"work_logs": []}
    work_logs = sorted(
        list(getattr(initiative_node, "work_logs", []) or []),
        key=lambda row: getattr(row, "start_time", datetime.min),
        reverse=True,
    )
    return {
        "work_logs": [
            payload
            for payload in (
                main._serialize_work_log(work_log, include_task=False)
                for work_log in work_logs
            )
            if payload is not None
        ]
    }


def handle_krs_needing_checkin(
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
    username = str(params.get("user_id") or "").strip()
    if not username:
        raise main.HTTPException(status_code=400, detail="user_id is required.")
    main._require_allowed_username(scope, username)
    cycle_id = main._resolve_effective_cycle_id_for_scope(
        scope,
        main._coerce_int(params.get("cycle_id"), field_name="cycle_id"),
    )
    if cycle_id is None:
        raise main.HTTPException(status_code=400, detail="cycle_id is required.")
    days_threshold = main._coerce_int(
        params.get("days_threshold", 7),
        field_name="days_threshold",
    )
    krs = list(
        main.get_krs_needing_checkin(
            user_id=username,
            cycle_id=cycle_id,
            days_threshold=days_threshold,
        )
        or []
    )
    return {
        "key_results": [
            payload
            for payload in (
                main._serialize_key_result(
                    key_result,
                    include_tasks=False,
                    include_check_ins=False,
                    include_objective=False,
                )
                for key_result in krs
            )
            if payload is not None
        ]
    }


def handle_experiments_active_for_kr(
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
    key_result_id = main._coerce_int(
        params.get("key_result_id"),
        field_name="key_result_id",
    )
    experiments = list(
        main.get_active_experiments_for_kr(
            key_result_id=key_result_id,
            actor_username=actor,
        )
        or []
    )
    return {
        "experiments": [
            payload
            for payload in (
                main._serialize_experiment(experiment) for experiment in experiments
            )
            if payload is not None
        ]
    }


def handle_experiments_for_kr(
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
    key_result_id = main._coerce_int(
        params.get("key_result_id"),
        field_name="key_result_id",
    )
    experiments = list(
        main.list_experiments_for_kr(
            key_result_id=key_result_id,
            actor_username=actor,
        )
        or []
    )
    return {
        "experiments": [
            payload
            for payload in (
                main._serialize_experiment(experiment) for experiment in experiments
            )
            if payload is not None
        ]
    }


def handle_experiments_for_retro_window(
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
    window_start = main._coerce_datetime(
        params.get("window_start"),
        field_name="window_start",
    )
    window_end = main._coerce_datetime(
        params.get("window_end"),
        field_name="window_end",
    )
    experiments = list(
        main.list_experiments_for_retro_window(
            cycle_id=cycle_id,
            window_start=window_start,
            window_end=window_end,
            actor_username=actor,
        )
        or []
    )
    return {
        "experiments": [
            payload
            for payload in (
                main._serialize_experiment(experiment) for experiment in experiments
            )
            if payload is not None
        ]
    }


def handle_retros_user(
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
    cycle_id_raw = params.get("cycle_id")
    requested_cycle_id = (
        main._coerce_int(cycle_id_raw, field_name="cycle_id")
        if cycle_id_raw is not None
        else None
    )
    cycle_id = main._resolve_effective_cycle_id_for_scope(
        scope,
        requested_cycle_id,
        required=False,
    )
    retros = list(
        main.get_user_retrospectives(user_id=user_id, cycle_id=cycle_id) or []
    )
    return {
        "retros": [
            payload
            for payload in (
                main._serialize_retro(retro, include_user=False) for retro in retros
            )
            if payload is not None
        ]
    }


def handle_retros_team(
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
    cycle_id_raw = params.get("cycle_id")
    requested_cycle_id = (
        main._coerce_int(cycle_id_raw, field_name="cycle_id")
        if cycle_id_raw is not None
        else None
    )
    cycle_id = main._resolve_effective_cycle_id_for_scope(
        scope,
        requested_cycle_id,
        required=False,
    )
    retros = list(
        main.get_team_retrospectives(manager_id=manager_id, cycle_id=cycle_id) or []
    )
    with main.get_session_context() as session:
        users_by_id: dict[int, Any] = {
            int(getattr(user, "id")): user
            for user in (
                session.exec(
                    main.select(main.User).where(
                        main.User.manager_id == int(manager_id)
                    )
                ).all()
            )
            if getattr(user, "id", None) is not None
        }
    serialized_retros = []
    for retro in retros:
        payload = main._serialize_retro(retro, include_user=False)
        if payload is None:
            continue
        user_payload = user_serializer(
            users_by_id.get(int(payload.get("user_id") or 0))
        )
        payload["user"] = user_payload
        serialized_retros.append(payload)
    return {"retros": serialized_retros}
