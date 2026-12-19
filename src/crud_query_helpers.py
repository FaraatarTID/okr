"""Read/query service helpers for phased extraction from crud.py."""

from __future__ import annotations

from typing import Optional


class UnscopedNodeReadError(RuntimeError):
    """Raised when a node read would circumvent actor authorization.

    `get_node_from_crud` previously authorized only `if node and actor_username`,
    so a caller that omitted (or lost) the actor silently received an unscoped
    node rather than an error. Omitting the actor is now refused unless the caller
    says `allow_unscoped=True`, which makes the exception explicit and greppable at
    the call site instead of an invisible default. `tests/test_crud_authorization.py`
    asserts both the refusal and that no call site relies on it.
    """


def get_node_from_crud(
    *,
    crud_module,
    node_id: int,
    node_type: str,
    actor_username: Optional[str] = None,
    allow_unscoped: bool = False,
):
    with crud_module.get_session_context() as session:
        nt = str(node_type or "KEY_RESULT").upper()
        node = None
        if nt == "GOAL":
            statement = (
                crud_module.select(crud_module.Goal)
                .where(crud_module.Goal.id == node_id)
                .options(
                    crud_module.selectinload(crud_module.Goal.objectives)
                    .selectinload(crud_module.Objective.key_results)
                    .selectinload(crud_module.KeyResult.initiatives),
                    # Eager-load parent cycle for detached access after close.
                    crud_module.selectinload(crud_module.Goal.cycle),
                )
            )
            node = session.exec(statement).first()
        elif nt == "OBJECTIVE":
            statement = (
                crud_module.select(crud_module.Objective)
                .where(crud_module.Objective.id == node_id)
                .options(
                    crud_module.selectinload(
                        crud_module.Objective.key_results
                    ).selectinload(crud_module.KeyResult.initiatives),
                    # Eager-load parent chain for detached access after close.
                    crud_module.selectinload(crud_module.Objective.goal).selectinload(
                        crud_module.Goal.cycle
                    ),
                )
            )
            node = session.exec(statement).first()
        elif nt in ("KEY_RESULT", "KEYRESULT"):
            statement = (
                crud_module.select(crud_module.KeyResult)
                .where(crud_module.KeyResult.id == node_id)
                .options(
                    crud_module.selectinload(crud_module.KeyResult.initiatives),
                    crud_module.selectinload(crud_module.KeyResult.check_ins),
                    # Eager-load the full parent chain so analysis code can
                    # traverse node.objective.goal.cycle after the session
                    # closes (avoids DetachedInstanceError).
                    crud_module.selectinload(crud_module.KeyResult.objective)
                    .selectinload(crud_module.Objective.goal)
                    .selectinload(crud_module.Goal.cycle),
                )
            )
            node = session.exec(statement).first()
        elif nt in {"TASK", "INITIATIVE"}:
            statement = (
                crud_module.select(crud_module.Initiative)
                .where(crud_module.Initiative.id == node_id)
                .options(
                    crud_module.selectinload(crud_module.Initiative.work_logs),
                    crud_module.selectinload(crud_module.Initiative.key_result)
                    .selectinload(crud_module.KeyResult.objective)
                    .selectinload(crud_module.Objective.goal),
                )
            )
            node = session.exec(statement).first()

        if node and actor_username:
            crud_module._authorize_node_scoped_access(
                session,
                node_type=nt,
                node_id=node_id,
                actor_username=actor_username,
            )
        elif node and not allow_unscoped:
            raise UnscopedNodeReadError(
                "get_node_from_crud requires actor_username so the node can be "
                "authorized; pass allow_unscoped=True only for a deliberate, "
                "reviewed unscoped read."
            )

        return node


def get_node_by_external_id_from_crud(*, crud_module, external_id: str):
    models = [
        crud_module.Goal,
        crud_module.Objective,
        crud_module.KeyResult,
        crud_module.Task,
    ]
    with crud_module.get_session_context() as session:
        for model_class in models:
            statement = crud_module.select(model_class).where(
                model_class.external_id == external_id
            )
            node = session.exec(statement).first()
            if node:
                return node, model_class
    return None, None


def get_dashboard_data_from_crud(
    *, crud_module, user_id: str, cycle_id: Optional[int] = None
):
    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.Goal).where(
            crud_module._goal_owner_predicate_by_username(user_id)
        )
        if cycle_id:
            statement = statement.where(crud_module.Goal.cycle_id == cycle_id)

        statement = statement.options(
            crud_module.selectinload(crud_module.Goal.objectives)
        )
        goals = session.exec(statement).all()

        dashboard_goals = []
        for goal in goals:
            dashboard_goals.append(
                crud_module.DashboardGoal(
                    id=goal.id,
                    title=goal.title,
                    progress=goal.progress,
                    objectives_count=len(goal.objectives),
                )
            )
        return dashboard_goals


def get_goal_tree_from_crud(*, crud_module, goal_id: int):
    with crud_module.get_session_context() as session:
        statement = (
            crud_module.select(crud_module.Goal)
            .where(crud_module.Goal.id == goal_id)
            .options(
                crud_module.selectinload(crud_module.Goal.objectives)
                .selectinload(crud_module.Objective.key_results)
                .selectinload(crud_module.KeyResult.initiatives)
                .selectinload(crud_module.Initiative.work_logs)
            )
        )
        return session.exec(statement).first()
