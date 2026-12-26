"""Team management helpers for phased extraction from crud.py."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from src.audit import audit_log
from src.crud_auth_users import require_admin_actor_from_crud
from src.database import get_session_context
from src.models import Team, User


def create_team_from_crud(
    *,
    name: str,
    description: Optional[str] = None,
    actor_username: Optional[str] = None,
):
    if not str(name or "").strip():
        raise ValueError("Team name is required.")

    with get_session_context() as session:
        if actor_username:
            require_admin_actor_from_crud(
                session=session,
                actor_username=actor_username,
            )

        team = Team(name=name, description=description)
        session.add(team)
        try:
            session.commit()
            session.refresh(team)
            audit_log(
                "create_team",
                "team",
                actor=actor_username,
                details={"name": name, "id": team.id},
            )
            return team
        except IntegrityError:
            session.rollback()
            raise ValueError(f"Team with name '{name}' already exists.")


def get_all_teams_from_crud():
    with get_session_context() as session:
        return session.exec(select(Team)).all()


def get_team_by_id_from_crud(*, team_id: int):
    with get_session_context() as session:
        return session.get(Team, team_id)


def update_team_from_crud(
    *,
    team_id: int,
    actor_username: Optional[str] = None,
    updates=None,
):
    updates = dict(updates or {})
    with get_session_context() as session:
        if actor_username:
            require_admin_actor_from_crud(
                session=session,
                actor_username=actor_username,
            )

        team = session.get(Team, team_id)
        if not team:
            return None

        for key, value in updates.items():
            if hasattr(team, key):
                setattr(team, key, value)

        session.add(team)
        try:
            session.commit()
            session.refresh(team)
            audit_log(
                "update_team",
                "team",
                actor=actor_username,
                details={"id": team_id, "updates": updates},
            )
            return team
        except IntegrityError:
            session.rollback()
            raise ValueError("Update failed, likely duplicate name.")


def delete_team_from_crud(
    *,
    team_id: int,
    actor_username: Optional[str] = None,
) -> bool:
    with get_session_context() as session:
        if actor_username:
            require_admin_actor_from_crud(
                session=session,
                actor_username=actor_username,
            )

        team = session.get(Team, team_id)
        if not team:
            return False

        member_check = session.exec(select(User).where(User.team_id == team_id)).first()
        if member_check:
            raise ValueError(
                "Cannot delete team with assigned members. Reassign them first."
            )

        session.delete(team)
        session.commit()
        audit_log(
            "delete_team",
            "team",
            actor=actor_username,
            details={"id": team_id},
        )
        return True
