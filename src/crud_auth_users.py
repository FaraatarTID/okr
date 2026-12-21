"""User creation, user reads, and node/owner authorization.

Split out of `src.crud_auth_helpers`, which remains the public entry point and
re-exports every name below so existing callers and monkeypatch targets keep working.
"""

from __future__ import annotations

import time
from typing import Optional


from src.crud_auth_password import legacy_placeholder_bootstrap_admin_passwords
from src.domain.password_policy import (
    validate_password_policy,
)


def create_user_from_crud(
    *,
    crud_module,
    username: str,
    password: str,
    role,
    display_name: str | None = None,
    manager_id: int | None = None,
    team_id: int | None = None,
    must_change_password: bool = False,
    actor_username: Optional[str] = None,
):
    validate_password_policy(password)
    if not isinstance(role, crud_module.UserRole):
        role = crud_module.UserRole(str(role))

    with crud_module.get_session_context() as session:
        if actor_username:
            crud_module._require_admin_actor(session, actor_username)

        enforce_manager_chain = bool(actor_username)
        manager_user = None
        if manager_id is not None:
            manager_user = session.get(crud_module.User, int(manager_id))
            if not manager_user or not bool(getattr(manager_user, "is_active", False)):
                raise ValueError("manager_id must reference an active user.")
            if getattr(manager_user, "role", None) not in (
                crud_module.UserRole.MANAGER,
                crud_module.UserRole.ADMIN,
            ):
                raise ValueError("manager_id must reference a manager or admin.")
        if (
            enforce_manager_chain
            and role == crud_module.UserRole.MEMBER
            and manager_id is None
        ):
            raise ValueError("Member users must have a manager_id.")

        user = crud_module.User(
            username=username,
            password_hash=crud_module.hash_password(password),
            must_change_password=must_change_password,
            password_changed_at=(
                None if must_change_password else crud_module.utc_now_naive()
            ),
            display_name=display_name or username,
            role=role,
            manager_id=manager_id,
            team_id=team_id,
        )
        session.add(user)
        try:
            session.commit()
        except crud_module.IntegrityError as exc:
            session.rollback()
            raise ValueError(f"Could not create user '{username}'.") from exc
        session.refresh(user)
        crud_module.audit_log(
            "create",
            "user",
            actor=actor_username or username,
            details={"role": role.value, "target_user_id": user.id},
        )
        return user


def get_user_by_username_from_crud(*, crud_module, username: str):
    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.User).where(
            crud_module.User.username == username
        )
        return session.exec(statement).first()


def get_user_by_id_from_crud(*, crud_module, user_id: int):
    with crud_module.get_session_context() as session:
        return session.get(crud_module.User, user_id)


def get_all_users_from_crud(*, crud_module):
    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.User).order_by(
            crud_module.User.username
        )
        return list(session.exec(statement).all())


def get_team_members_from_crud(*, crud_module, manager_id: int):
    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.User).where(
            crud_module.User.manager_id == manager_id
        )
        return list(session.exec(statement).all())


def get_user_goals_from_crud(*, crud_module, username: str, cycle_id: int):
    with crud_module.get_session_context() as session:
        user = session.exec(
            crud_module.select(crud_module.User).where(
                crud_module.User.username == username
            )
        ).first()
        if not user:
            return []

        statement = (
            crud_module.select(crud_module.Goal)
            .where(
                crud_module.Goal.owner_id == user.id,
                crud_module.Goal.cycle_id == cycle_id,
            )
            .options(
                crud_module.selectinload(crud_module.Goal.objectives).selectinload(
                    crud_module.Objective.key_results
                )
            )
        )
        return session.exec(statement).all()


def get_user_goals_simple_from_crud(
    *,
    crud_module,
    user_id: str,
    cycle_id: Optional[int] = None,
):
    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.Goal).where(
            crud_module._goal_owner_predicate_by_username(user_id)
        )
        if cycle_id:
            statement = statement.where(crud_module.Goal.cycle_id == cycle_id)
        goals = session.exec(statement).all()
        return list(goals)


def goal_owner_predicate_by_username_from_crud(*, crud_module, username: str):
    return crud_module.domain_auth._goal_owner_predicate_by_username(username)


def goal_owner_predicate_by_user_id_from_crud(*, crud_module, user_id: int):
    return crud_module.domain_auth._goal_owner_predicate_by_user_id(user_id)


def timer_owner_predicate_by_username_from_crud(*, crud_module, username: str):
    return crud_module.domain_auth._timer_owner_predicate_by_username(username)


def can_manage_goal_from_crud(*, crud_module, session, actor, goal) -> bool:
    return crud_module.domain_auth._can_manage_goal(session, actor, goal)


def can_manage_owner_from_crud(
    *, crud_module, session, actor, owner_id: Optional[int]
) -> bool:
    return crud_module.domain_auth._can_manage_owner(session, actor, owner_id)


def resolve_goal_for_node_from_crud(
    *,
    crud_module,
    session,
    node_id: int,
    node_type_upper: str,
):
    return crud_module.domain_auth._resolve_goal_for_node(
        session,
        node_type=node_type_upper,
        node_id=node_id,
    )


def authorize_node_mutation_from_crud(
    *,
    crud_module,
    session,
    node_type: str,
    node_id: int,
    actor_username: Optional[str],
):
    return crud_module.domain_auth._authorize_node_mutation(
        session,
        node_type=node_type,
        node_id=node_id,
        actor_username=actor_username,
    )


def authorize_node_scoped_access_from_crud(
    *,
    crud_module,
    session,
    node_type: str,
    node_id: int,
    actor_username: Optional[str],
):
    return crud_module.domain_auth._authorize_node_scoped_access(
        session,
        node_type=node_type,
        node_id=node_id,
        actor_username=actor_username,
    )


def require_actor_user_from_crud(
    *, crud_module, session, actor_username: Optional[str]
):
    return crud_module.domain_auth._require_actor_user(session, actor_username)


def require_admin_actor_from_crud(
    *, crud_module, session, actor_username: Optional[str]
):
    actor = crud_module._require_actor_user(session, actor_username)
    if actor.role != crud_module.UserRole.ADMIN:
        raise PermissionError("Admin privileges are required for this operation")
    return actor


def authorize_self_or_admin_from_crud(
    *,
    crud_module,
    session,
    actor_username: Optional[str],
    target_user_id: int,
):
    return crud_module.domain_auth._authorize_self_or_admin(
        session,
        actor_username=actor_username,
        target_user_id=target_user_id,
    )


def update_user_from_crud(
    *,
    crud_module,
    user_id: int,
    display_name: str | None = None,
    role=None,
    manager_id: int | None = None,
    team_id: int | None = None,
    is_active: bool | None = None,
    actor_username: Optional[str] = None,
):
    with crud_module.get_session_context() as session:
        if actor_username:
            crud_module._require_admin_actor(session, actor_username)

        user = session.get(crud_module.User, user_id)
        if not user:
            return None
        next_role = user.role
        if role is not None:
            if not isinstance(role, crud_module.UserRole):
                role = crud_module.UserRole(str(role))
            next_role = role
        next_manager_id = user.manager_id if manager_id is None else int(manager_id)

        if next_manager_id is not None:
            if int(next_manager_id) == int(user_id):
                raise ValueError("User cannot be their own manager.")
            manager_user = session.get(crud_module.User, int(next_manager_id))
            if not manager_user or not bool(getattr(manager_user, "is_active", False)):
                raise ValueError("manager_id must reference an active user.")
            if getattr(manager_user, "role", None) not in (
                crud_module.UserRole.MANAGER,
                crud_module.UserRole.ADMIN,
            ):
                raise ValueError("manager_id must reference a manager or admin.")
        if (
            actor_username
            and next_role == crud_module.UserRole.MEMBER
            and next_manager_id is None
        ):
            raise ValueError("Member users must have a manager_id.")

        if display_name is not None:
            user.display_name = display_name
        if role is not None:
            user.role = role
        if manager_id is not None:
            user.manager_id = manager_id
        if team_id is not None:
            user.team_id = team_id
        if is_active is not None:
            user.is_active = is_active
        session.add(user)
        session.commit()
        session.refresh(user)
        crud_module.audit_log(
            "update",
            "user",
            actor=actor_username or user.username,
            details={"user_id": user_id},
        )
        return user


def reset_user_password_from_crud(
    *,
    crud_module,
    user_id: int,
    new_password: str,
    require_change: bool = False,
    actor_username: Optional[str] = None,
) -> bool:
    validate_password_policy(new_password)

    username = None
    try:
        with crud_module.get_session_context() as session:
            if actor_username:
                crud_module._authorize_self_or_admin(
                    session,
                    actor_username=actor_username,
                    target_user_id=int(user_id),
                )

            user = session.get(crud_module.User, user_id)
            if not user:
                return False
            username = user.username
            user.password_hash = crud_module.hash_password(new_password)
            # Invalidate every session minted before this reset. The scope resolver
            # compares the request's token_version with this row on every request, so
            # bumping it revokes old sessions everywhere at once - including the
            # caller's own session when they change their own password.
            user.token_version = int(getattr(user, "token_version", 1) or 1) + 1
            user.must_change_password = bool(require_change)
            user.password_changed_at = (
                None if require_change else crud_module.utc_now_naive()
            )
            session.add(user)
            session.flush()
            session.refresh(user)

        with crud_module.get_session_context() as verify_session:
            persisted = verify_session.get(crud_module.User, user_id)
            if not persisted:
                return False
            if not crud_module.verify_password(new_password, persisted.password_hash):
                return False
            if bool(persisted.must_change_password) != bool(require_change):
                return False

        crud_module.audit_log(
            "reset_password",
            "user",
            actor=actor_username or username,
            details={"user_id": user_id, "verified": True},
        )
        return True
    except PermissionError:
        raise
    except Exception:
        crud_module.audit_log(
            "reset_password_failed",
            "user",
            actor=actor_username or username,
            details={"user_id": user_id, "error": "internal error"},
        )
        return False


def ensure_admin_exists_once_from_crud(*, crud_module) -> bool:
    bootstrap_admin_password = crud_module._resolve_bootstrap_admin_password()

    with crud_module.get_session_context() as session:
        statement = crud_module.select(crud_module.User)
        existing = session.exec(statement).first()
        if not existing:
            admin = crud_module.User(
                username="admin",
                password_hash=crud_module.hash_password(bootstrap_admin_password),
                must_change_password=True,
                password_changed_at=None,
                display_name="Administrator",
                role=crud_module.UserRole.ADMIN,
            )
            session.add(admin)
            session.commit()
            crud_module.audit_log(
                "create",
                "user",
                actor="admin",
                details={"role": crud_module.UserRole.ADMIN.value},
            )
            return True
        admin = session.exec(
            crud_module.select(crud_module.User).where(
                crud_module.User.username == "admin"
            )
        ).first()
        # A placeholder hash is never acceptable, whatever the flag says: an earlier
        # build created administrator rows with the fallback password and left
        # must_change_password behind as an advisory.
        if admin:
            placeholder_passwords = legacy_placeholder_bootstrap_admin_passwords()
            was_created_with_placeholder = any(
                crud_module.verify_password(placeholder_password, admin.password_hash)
                for placeholder_password in placeholder_passwords
            )
            if was_created_with_placeholder and not crud_module.verify_password(
                bootstrap_admin_password,
                admin.password_hash,
            ):
                admin.password_hash = crud_module.hash_password(
                    bootstrap_admin_password
                )
                admin.password_changed_at = None
                admin.must_change_password = True
                # Closing the front door is not enough: a session opened with the
                # placeholder still holds a token_version the scope resolver accepts.
                # Bumping it, in the same transaction as the hash, invalidates them.
                admin.token_version = int(getattr(admin, "token_version", 1) or 1) + 1
                session.add(admin)
                session.commit()
                crud_module.audit_log(
                    "update",
                    "user",
                    actor="admin",
                    details={
                        "placeholder_bootstrap_password_reset": True,
                        "user_id": admin.id,
                    },
                )
                return True
        if (
            admin
            and crud_module.verify_password(
                bootstrap_admin_password,
                admin.password_hash,
            )
            and not admin.must_change_password
        ):
            admin.must_change_password = True
            admin.password_changed_at = None
            session.add(admin)
            session.commit()
            crud_module.audit_log(
                "update",
                "user",
                actor="admin",
                details={"forced_password_change": True},
            )
    return False


def ensure_admin_exists_from_crud(*, crud_module) -> bool:
    last_exc = None
    for attempt in range(1, crud_module.ADMIN_BOOTSTRAP_MAX_RETRIES + 1):
        try:
            return crud_module._ensure_admin_exists_once()
        except crud_module.OperationalError as exc:
            last_exc = exc
            if (
                attempt >= crud_module.ADMIN_BOOTSTRAP_MAX_RETRIES
                or not crud_module._is_transient_connection_operational_error(exc)
            ):
                raise
            time.sleep(crud_module.ADMIN_BOOTSTRAP_RETRY_DELAY_SECONDS * attempt)
    if last_exc is not None:
        raise last_exc
    return False
