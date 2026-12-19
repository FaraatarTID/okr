from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import time
from typing import Any

from src.services.app_shell_runtime import (
    serialize_cycle,
    serialize_user,
    serialize_weekly_plan,
)
from src.observability import record_timing
from src.serialization_helpers import _enum_value


@contextmanager
def _timed_phase(name: str):
    started_at = time.perf_counter()
    try:
        yield
    finally:
        record_timing(name, (time.perf_counter() - started_at) * 1000)


def get_read_query_allowed_kinds() -> set[str]:
    """Kinds the read endpoint will dispatch.

    `mindmap.children` used to be listed here while not being implemented: it fell
    through to "Unsupported read query kind", so it was advertised surface area that
    could only fail. It is removed rather than implemented speculatively; it should
    come back together with a scoped implementation and a test that covers it.
    """
    return {
        "audit.summary",
        "users.by_username",
        "users.by_id",
        "users.all",
        "users.team_members",
        "teams.all",
        "teams.by_id",
        "cycles.all",
        "cycles.active",
        "weekly_plan.active",
        "node.get",
        "node.detect_type",
        "krs.by_cycle",
        "krs.needing_checkin",
        "experiments.for_kr",
        "experiments.active_for_kr",
        "experiments.for_retro_window",
        "ritual.snapshot",
        "retros.user",
        "retros.team",
        "initiatives.by_cycle",
        # Deprecated compatibility kind.
        "tasks.by_cycle",
        "work_logs.by_range",
        "work_logs.by_initiative",
        # Deprecated compatibility kind.
        "work_logs.by_task",
        "alignments.context",
        "mindmap.root",
    }


# --- Read scope policy (deny-by-default) ------------------------------------
#
# Every readable kind must declare how its actor scope is enforced. A kind missing
# from this policy is refused, so a read kind cannot serve unscoped data by
# omission. This is deliberately NOT an allow-list of kinds that do get checked:
# that shape was the defect, because it made "forgot to register the kind" a
# silent, reachable, unscoped read.
_ADMIN_ONLY_READ_KINDS = frozenset({"audit.summary", "users.all"})
_USER_ID_PARAM_READ_KINDS = frozenset(
    {"users.by_id", "weekly_plan.active", "retros.user", "work_logs.by_range"}
)
_USERNAME_PARAM_READ_KINDS = frozenset({"users.by_username"})
_MANAGER_ID_PARAM_READ_KINDS = frozenset({"users.team_members", "retros.team"})
# Row-level scoping: the id in the request is not itself inside the actor's scope,
# so the implementation filters the rows it returns.
_ROW_SCOPED_READ_KINDS = frozenset(
    {
        "node.get",
        "node.detect_type",
        "work_logs.by_initiative",
        "work_logs.by_task",
        "experiments.for_kr",
        "experiments.active_for_kr",
        "alignments.context",
        "mindmap.root",
        "krs.by_cycle",
        "initiatives.by_cycle",
        "tasks.by_cycle",
        "experiments.for_retro_window",
        "cycles.all",
        "cycles.active",
        "teams.all",
        "teams.by_id",
    }
)
# `ritual.snapshot` fans out into sub-queries that each apply their own actor scope.
_SELF_SCOPED_READ_KINDS = frozenset({"ritual.snapshot"})
# `krs.needing_checkin` needs two predicates, in the order its TCP branch applies
# them: the username (400 when absent, then authorized), then the cycle.
_USERNAME_AND_CYCLE_READ_KINDS = frozenset({"krs.needing_checkin"})

_READ_SCOPE_POLICY = frozenset(
    _ADMIN_ONLY_READ_KINDS
    | _USER_ID_PARAM_READ_KINDS
    | _USERNAME_PARAM_READ_KINDS
    | _MANAGER_ID_PARAM_READ_KINDS
    | _ROW_SCOPED_READ_KINDS
    | _USERNAME_AND_CYCLE_READ_KINDS
    | _SELF_SCOPED_READ_KINDS
)


def get_read_scope_policy_kinds() -> frozenset:
    """Kinds with a declared actor-scope rule.

    Kept public so a test can assert it equals `get_read_query_allowed_kinds()`.
    That equality is the deny-by-default guarantee: a read kind cannot be served
    without a scope rule, because allow-listing it is not enough.
    """
    return _READ_SCOPE_POLICY


def _team_visible_for_scope(team: Any, scope: dict) -> bool:
    """Teams are scoped to the actor's own membership; admins see every team.

    Teams are not global reference data: a member may read the team they belong to,
    and nothing else.
    """
    if bool(scope.get("is_admin", False)):
        return True
    actor_team_id = scope.get("team_id")
    if actor_team_id is None:
        return False
    team_id = team.get("id") if isinstance(team, dict) else getattr(team, "id", None)
    if team_id is None:
        return False
    try:
        return int(team_id) == int(actor_team_id)
    except (TypeError, ValueError):
        return False


def _validate_read_scope(
    *, kind: str, params: dict, actor: str, main: Any
) -> dict[str, Any]:
    """Resolve the actor scope and refuse anything the policy does not permit.

    Runs before dispatch.

    This is deny-by-default on purpose. The previous version enumerated the kinds
    it checked, which made the list itself the defect: a read kind reached
    production readable and unscoped simply by not being added to it.

    Row-scoped kinds are returned with their scope so the implementation can
    filter rows in its branch.
    """
    scope = main._resolve_scope_for_actor(actor)
    if kind in _SELF_SCOPED_READ_KINDS:
        # The database function takes `p_username`, so the actor is applied inside
        # the query rather than by this layer.
        return scope
    if kind in _ADMIN_ONLY_READ_KINDS:
        if not bool(scope.get("is_admin", False)):
            raise main.HTTPException(
                status_code=403, detail="Admin privileges required."
            )
        return scope
    if kind in _USER_ID_PARAM_READ_KINDS:
        main._require_allowed_user_id(
            scope,
            main._coerce_int(params.get("user_id"), field_name="user_id"),
        )
        return scope
    if kind in _USERNAME_PARAM_READ_KINDS:
        main._require_allowed_username(scope, str(params.get("username") or "").strip())
        return scope
    if kind in _MANAGER_ID_PARAM_READ_KINDS:
        main._require_allowed_user_id(
            scope,
            main._coerce_int(params.get("manager_id"), field_name="manager_id"),
        )
        return scope
    if kind in _USERNAME_AND_CYCLE_READ_KINDS:
        username = str(params.get("user_id") or "").strip()
        if not username:
            raise main.HTTPException(status_code=400, detail="user_id is required.")
        main._require_allowed_username(scope, username)
        return scope
    if kind in _ROW_SCOPED_READ_KINDS:
        return scope
    # No declared rule: refuse, rather than execute and return whatever the
    # underlying query happens to select.
    raise main.HTTPException(
        status_code=403,
        detail=f"Read query kind '{kind}' has no declared actor scope.",
    )


def read_query_payload(
    *,
    kind: str,
    params: dict,
    actor: str,
    main: Any,
    allowed_kinds: set[str] | None = None,
) -> dict:
    kind = str(kind or "").strip()
    allowed = (
        allowed_kinds if allowed_kinds is not None else get_read_query_allowed_kinds()
    )
    user_serializer = getattr(main, "_serialize_user", serialize_user)
    if kind not in allowed:
        raise main.HTTPException(
            status_code=400,
            detail=f"Unsupported read query kind: {kind}",
        )

    # Actor scope is validated once, before any dispatch.
    scope: dict[str, Any] | None = None
    try:
        with _timed_phase("scope"):
            scope = _validate_read_scope(
                kind=kind,
                params=params,
                actor=actor,
                main=main,
            )
    except main.HTTPException:
        raise
    except Exception:  # scope resolution itself is unavailable; retried below
        scope = None

    if kind == "ritual.snapshot":
        cycle_id = main._coerce_int(params.get("cycle_id"), field_name="cycle_id")
        user_id = params.get("user_id")
        review_params = {
            "cycle_id": cycle_id,
            "window_start": params.get("window_start"),
            "window_end": params.get("window_end"),
        }
        query_params = {
            # krs.needing_checkin uses the actor username as user_id for its
            # existing authorization and query contract.
            "user_id": actor,
            "cycle_id": cycle_id,
            "days_threshold": params.get("days_threshold", 7),
        }
        return {
            "key_results": read_query_payload(
                kind="krs.needing_checkin",
                params=query_params,
                actor=actor,
                main=main,
                allowed_kinds=allowed,
            ).get("key_results", []),
            "weekly_plan": read_query_payload(
                kind="weekly_plan.active",
                params={"user_id": user_id, "date": params.get("date")},
                actor=actor,
                main=main,
                allowed_kinds=allowed,
            ).get("weekly_plan"),
            "retros": read_query_payload(
                kind="retros.user",
                params={"user_id": user_id, "cycle_id": cycle_id},
                actor=actor,
                main=main,
                allowed_kinds=allowed,
            ).get("retros", []),
            "work_logs": read_query_payload(
                kind="work_logs.by_range",
                params={
                    "user_id": user_id,
                    "start_date": params.get("window_start"),
                    "end_date": params.get("window_end"),
                },
                actor=actor,
                main=main,
                allowed_kinds=allowed,
            ).get("work_logs", []),
            "experiments": read_query_payload(
                kind="experiments.for_retro_window",
                params=review_params,
                actor=actor,
                main=main,
                allowed_kinds=allowed,
            ).get("experiments", []),
        }

    if scope is None:
        # Scope resolution above failed; retry it here so the transport error
        # surfaces from the same call the handler depends on.
        scope = main._resolve_scope_for_actor(actor)

    if kind == "audit.summary":
        if not bool(scope.get("is_admin", False)):
            raise main.HTTPException(
                status_code=403, detail="Admin privileges required."
            )
        days = main._coerce_int(params.get("days", 30), field_name="days")
        if days < 1 or days > 365:
            raise main.HTTPException(
                status_code=400, detail="days must be between 1 and 365."
            )
        recent_limit = main._coerce_int(
            params.get("recent_limit", 20), field_name="recent_limit"
        )
        if recent_limit < 1 or recent_limit > 100:
            raise main.HTTPException(
                status_code=400, detail="recent_limit must be between 1 and 100."
            )
        filters: dict[str, Any] = {}
        for key in (
            "action",
            "entity",
            "actor",
            "actor_role",
            "target_type",
            "correlation_id",
            "request_id",
        ):
            value = params.get(key)
            if value is not None and str(value).strip():
                filters[key] = str(value).strip()
        for key in (
            "actor_user_id",
            "actor_team_id",
            "target_id",
            "target_owner_id",
            "target_team_id",
        ):
            if params.get(key) is not None:
                filters[key] = main._coerce_int(params.get(key), field_name=key)
        if params.get("result") is not None and str(params.get("result")).strip():
            filters["result"] = str(params.get("result")).strip()
        with main.get_session_context() as session:
            return main.summarize_audit_events(
                session,
                days=days,
                recent_limit=recent_limit,
                **filters,
            )

    if kind == "users.by_username":
        username = str(params.get("username") or "").strip()
        if not username:
            return {"user": None}
        user = main.get_user_by_username(username)
        user_payload = user_serializer(user)
        if user_payload is None:
            return {"user": None}
        main._require_allowed_user_id(scope, int(user_payload["id"]))
        return {"user": user_payload}

    if kind == "users.by_id":
        user_id = main._coerce_int(params.get("user_id"), field_name="user_id")
        main._require_allowed_user_id(scope, user_id)
        return {"user": user_serializer(main.get_user_by_id(user_id))}

    if kind == "users.all":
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

    if kind == "users.team_members":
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

    if kind == "teams.all":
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

    if kind == "teams.by_id":
        team_id = main._coerce_int(params.get("team_id"), field_name="team_id")
        team = main.get_team_by_id(team_id)
        if team is not None and not _team_visible_for_scope(team, scope):
            # Report it as absent rather than forbidden: a 403 would confirm that
            # the team exists, which is the disclosure the filter is here to avoid.
            team = None
        return {"team": main._serialize_team(team)}

    if kind == "cycles.all":
        cycles = main._visible_cycles_for_scope(
            scope, list(main.get_all_cycles() or [])
        )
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

    if kind == "cycles.active":
        cycles = main._visible_cycles_for_scope(
            scope, list(main.get_active_cycles() or [])
        )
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

    if kind == "weekly_plan.active":
        user_id = main._coerce_int(params.get("user_id"), field_name="user_id")
        main._require_allowed_user_id(scope, user_id)
        date_value = (
            main._coerce_datetime(params.get("date"), field_name="date")
            if params.get("date")
            else None
        )
        plan = main.get_active_weekly_plan(user_id, date=date_value)
        return {"weekly_plan": serialize_weekly_plan(plan)}

    if kind == "node.get":
        node_id = main._coerce_int(params.get("node_id"), field_name="node_id")
        requested_node_type = main._normalize_node_type(
            str(params.get("node_type") or "")
        )
        node = main.get_node(node_id, requested_node_type, actor_username=actor)
        payload = main._serialize_node_for_type(requested_node_type, node)
        if payload is None:
            return {"node": None}
        owner_id = main._node_owner_id(requested_node_type, payload)
        if owner_id is not None:
            main._require_allowed_user_id(scope, owner_id)
        return {"node": payload}

    if kind == "node.detect_type":
        node_id = main._coerce_int(params.get("node_id"), field_name="node_id")
        for label in ("INITIATIVE", "TASK", "KEY_RESULT", "OBJECTIVE", "GOAL"):
            candidate = main.get_node(node_id, label, actor_username=actor)
            if candidate:
                return {"node_type": label}
        return {"node_type": None}

    if kind == "krs.by_cycle":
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
        krs = list(
            main.get_all_krs_by_cycle(cycle_id, limit=limit, offset=offset) or []
        )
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

    if kind in {"initiatives.by_cycle", "tasks.by_cycle"}:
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
                main.get_all_initiatives_by_cycle(
                    cycle_id, limit=limit, offset=offset
                )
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

    if kind == "work_logs.by_range":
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
        logs = list(
            main.get_work_logs_by_date_range(user_id, start_date, end_date) or []
        )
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

    if kind in {"work_logs.by_initiative", "work_logs.by_task"}:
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

    if kind == "krs.needing_checkin":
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

    if kind == "experiments.active_for_kr":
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

    if kind == "experiments.for_kr":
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

    if kind == "experiments.for_retro_window":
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

    if kind == "retros.user":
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

    if kind == "retros.team":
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

    if kind == "alignments.context":
        objective_id = main._coerce_int(
            params.get("objective_id"), field_name="objective_id"
        )
        objective_node = main.get_node(objective_id, "OBJECTIVE", actor_username=actor)
        if not objective_node:
            return {
                "parents": [],
                "children": [],
                "all_objectives": [],
                "edges": [],
                "available_goals": [],
                "available_key_results": [],
                "objective_links": [],
            }
        with main.get_session_context() as session:
            from src.domain.alignment import get_alignment_neighbors
            from src.models import ObjectiveAlignmentLink

            parents, children = get_alignment_neighbors(session, int(objective_id))
            edge_rows = list(
                session.exec(
                    main.select(main.AlignmentEdge).where(
                        (main.AlignmentEdge.parent_id == int(objective_id))
                        | (main.AlignmentEdge.child_id == int(objective_id))
                    )
                ).all()
            )
            all_objectives = list(
                session.exec(
                    main.select(main.Objective)
                    .where(main.Objective.id != int(objective_id))
                    .limit(500)
                ).all()
            )
            available_goals = list(
                session.exec(main.select(main.Goal).limit(500)).all()
            )
            available_krs = list(
                session.exec(main.select(main.KeyResult).limit(500)).all()
            )
            try:
                from src.models import ObjectiveAlignmentLink

                obj_links = list(
                    session.exec(
                        main.select(ObjectiveAlignmentLink).where(
                            ObjectiveAlignmentLink.objective_id == int(objective_id)
                        )
                    ).all()
                )
                # Filter to only unlinked entities
                # Also exclude the current objective's parent goal (linked via FK)
                parent_goal_id = None
                goal = getattr(objective_node, "goal", None)
                if goal:
                    parent_goal_id = getattr(goal, "id", None)
                linked_goal_ids = {
                    lnk.linked_entity_id
                    for lnk in obj_links
                    if lnk.linked_entity_type == "goal"
                }
                if parent_goal_id:
                    linked_goal_ids.add(parent_goal_id)
                # Exclude KRs that are children of this objective (linked via FK)
                linked_kr_ids = {
                    lnk.linked_entity_id
                    for lnk in obj_links
                    if lnk.linked_entity_type == "key_result"
                }
                child_krs = list(
                    session.exec(
                        main.select(main.KeyResult).where(
                            main.KeyResult.objective_id == int(objective_id)
                        )
                    ).all()
                )
                for kr in child_krs:
                    kr_id = getattr(kr, "id", None)
                    if kr_id:
                        linked_kr_ids.add(kr_id)
                available_goals = [
                    g
                    for g in available_goals
                    if getattr(g, "id", None) not in linked_goal_ids
                ]
                available_krs = [
                    kr
                    for kr in available_krs
                    if getattr(kr, "id", None) not in linked_kr_ids
                ]
            except Exception:
                main._LOGGER.warning(
                    "Failed to load alignment links for objective_id=%s; falling back to empty",
                    objective_id,
                    exc_info=True,
                )
                obj_links = []

        return {
            "parents": [
                payload
                for payload in (
                    main._serialize_objective(
                        parent,
                        include_key_results=False,
                        include_goal=False,
                    )
                    for parent in parents
                )
                if payload is not None
            ],
            "children": [
                payload
                for payload in (
                    main._serialize_objective(
                        child,
                        include_key_results=False,
                        include_goal=False,
                    )
                    for child in children
                )
                if payload is not None
            ],
            "all_objectives": [
                payload
                for payload in (
                    main._serialize_objective(
                        objective,
                        include_key_results=False,
                        include_goal=False,
                    )
                    for objective in all_objectives
                )
                if payload is not None
            ],
            "edges": [
                {
                    "id": int(getattr(edge, "id")),
                    "parent_id": int(getattr(edge, "parent_id")),
                    "child_id": int(getattr(edge, "child_id")),
                    "alignment_type": str(
                        _enum_value(getattr(edge, "alignment_type", "SUPPORTS"))
                    ),
                }
                for edge in edge_rows
                if getattr(edge, "id", None) is not None
            ],
            "available_goals": [
                {
                    "id": int(getattr(g, "id")),
                    "title": str(getattr(g, "title", "") or ""),
                }
                for g in available_goals
                if getattr(g, "id", None) is not None
            ],
            "available_key_results": [
                {
                    "id": int(getattr(kr, "id")),
                    "title": str(getattr(kr, "title", "") or ""),
                }
                for kr in available_krs
                if getattr(kr, "id", None) is not None
            ],
            "objective_links": [
                {
                    "id": int(getattr(link, "id")),
                    "objective_id": int(getattr(link, "objective_id")),
                    "linked_entity_type": str(getattr(link, "linked_entity_type")),
                    "linked_entity_id": int(getattr(link, "linked_entity_id")),
                    "direction": str(getattr(link, "direction")),
                    "created_at": getattr(link, "created_at", None),
                    "created_by": getattr(link, "created_by", None),
                }
                for link in obj_links
                if getattr(link, "id", None) is not None
            ],
        }

    if kind == "mindmap.root":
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
            node_payload = main._serialize_node_for_type(
                resolved_node_type, scoped_node
            )
        return {"node": node_payload, "node_type": resolved_node_type}

    raise main.HTTPException(status_code=404, detail="Unsupported read query kind.")


_ALLOWED_READ_QUERY_KINDS = get_read_query_allowed_kinds()


__all__ = [
    "_ALLOWED_READ_QUERY_KINDS",
    "get_read_query_allowed_kinds",
    "read_query_payload",
]
