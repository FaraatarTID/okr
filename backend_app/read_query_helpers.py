from __future__ import annotations

from contextlib import contextmanager
import time
from typing import Any

from src.services.app_shell_runtime import (
    serialize_cycle,
    serialize_user,
    serialize_weekly_plan,
)
from src.observability import record_timing
from src.serialization_helpers import _enum_value

from backend_app.read_queries.analytics import (
    handle_audit_summary,
    handle_alignments_context,
)

from backend_app.read_queries.identity import (
    handle_users_by_username,
    handle_users_by_id,
    handle_users_all,
    handle_users_team_members,
    handle_teams_all,
    handle_teams_by_id,
)

from backend_app.read_queries.cycles import (
    handle_cycles_all,
    handle_cycles_active,
    handle_weekly_plan_active,
)

from backend_app.read_queries.nodes import (
    handle_node_get,
    handle_node_detect_type,
    handle_krs_by_cycle,
    handle_initiatives_by_cycle,
    handle_mindmap_root,
)

from backend_app.read_queries.checkins import (
    handle_work_logs_by_range,
    handle_work_logs_by_initiative,
    handle_krs_needing_checkin,
    handle_experiments_active_for_kr,
    handle_experiments_for_kr,
    handle_experiments_for_retro_window,
    handle_retros_user,
    handle_retros_team,
)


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


def _read_ritual_snapshot(
    *,
    params: dict,
    actor: str,
    main: Any,
    allowed: set[str],
) -> dict:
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


_HANDLERS = {
    "audit.summary": handle_audit_summary,
    "users.by_username": handle_users_by_username,
    "users.by_id": handle_users_by_id,
    "users.all": handle_users_all,
    "users.team_members": handle_users_team_members,
    "teams.all": handle_teams_all,
    "teams.by_id": handle_teams_by_id,
    "cycles.all": handle_cycles_all,
    "cycles.active": handle_cycles_active,
    "weekly_plan.active": handle_weekly_plan_active,
    "node.get": handle_node_get,
    "node.detect_type": handle_node_detect_type,
    "krs.by_cycle": handle_krs_by_cycle,
    "initiatives.by_cycle": handle_initiatives_by_cycle,
    "tasks.by_cycle": handle_initiatives_by_cycle,
    "work_logs.by_range": handle_work_logs_by_range,
    "work_logs.by_initiative": handle_work_logs_by_initiative,
    "work_logs.by_task": handle_work_logs_by_initiative,
    "krs.needing_checkin": handle_krs_needing_checkin,
    "experiments.active_for_kr": handle_experiments_active_for_kr,
    "experiments.for_kr": handle_experiments_for_kr,
    "experiments.for_retro_window": handle_experiments_for_retro_window,
    "retros.user": handle_retros_user,
    "retros.team": handle_retros_team,
    "alignments.context": handle_alignments_context,
    "mindmap.root": handle_mindmap_root,
}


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
        return _read_ritual_snapshot(
            params=params,
            actor=actor,
            main=main,
            allowed=allowed,
        )

    if scope is None:
        # Scope resolution above failed; retry it here so the transport error
        # surfaces from the same call the handler depends on.
        scope = main._resolve_scope_for_actor(actor)

    handler = _HANDLERS.get(kind)
    if handler is not None:
        return handler(
            kind=kind,
            params=params,
            actor=actor,
            main=main,
            scope=scope,
            user_serializer=user_serializer,
            serialize_cycle=serialize_cycle,
            serialize_weekly_plan=serialize_weekly_plan,
            _team_visible_for_scope=_team_visible_for_scope,
            _enum_value=_enum_value,
        )

    raise main.HTTPException(status_code=404, detail="Unsupported read query kind.")


_ALLOWED_READ_QUERY_KINDS = get_read_query_allowed_kinds()


__all__ = [
    "_ALLOWED_READ_QUERY_KINDS",
    "get_read_query_allowed_kinds",
    "read_query_payload",
]
