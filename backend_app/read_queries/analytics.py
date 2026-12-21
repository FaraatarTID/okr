"""Domain read-query handlers.

Called by backend_app.read_query_helpers.read_query_payload; the facade owns
scope validation and dependency injection.
"""

from __future__ import annotations

from typing import Any


def handle_audit_summary(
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
    if not bool(scope.get("is_admin", False)):
        raise main.HTTPException(status_code=403, detail="Admin privileges required.")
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


def handle_alignments_context(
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
        available_goals = list(session.exec(main.select(main.Goal).limit(500)).all())
        available_krs = list(session.exec(main.select(main.KeyResult).limit(500)).all())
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
        except Exception:  # noqa: BLE001 - alignment links are optional; fall back to empty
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
