"""The flag was stored for months and enforced nowhere; these pin the gate.

The enforcement lives in ``_resolve_actor_scope`` because that is the one place every
authenticated route resolves the acting row, and it already carries the token-version
check. A test at this seam covers every caller at once.
"""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from src.crud import User, UserRole, get_session_context, hash_password
from tests import _test_credentials

from backend_app.scope_resolution import (
    ROTATION_REQUIRED_CODE,
    _resolve_actor_scope,
)


def _user(password_hash, *, must_change: bool) -> User:
    return User(
        username="flagged" if must_change else "ready",
        password_hash=password_hash,
        must_change_password=must_change,
        password_changed_at=None,
        display_name="Flagged" if must_change else "Ready",
        role=UserRole.MEMBER,
        is_active=True,
    )


def test_a_flagged_user_is_refused_with_the_rotation_code(isolated_db) -> None:
    with get_session_context() as session:
        session.add(
            _user(
                hash_password(
                    _test_credentials.credential_password("enforcement", length=32)
                ),
                must_change=True,
            )
        )
        session.commit()

        with pytest.raises(HTTPException) as excinfo:
            _resolve_actor_scope(session, "flagged")

    assert excinfo.value.status_code == 403
    assert excinfo.value.detail == ROTATION_REQUIRED_CODE


def test_the_change_password_route_can_still_resolve_the_actor(isolated_db) -> None:
    with get_session_context() as session:
        session.add(
            _user(
                hash_password(
                    _test_credentials.credential_password("enforcement", length=32)
                ),
                must_change=True,
            )
        )
        session.commit()

        scope = _resolve_actor_scope(
            session, "flagged", allow_password_change_required=True
        )

    assert scope["role"] is not None


def test_an_unflagged_user_is_unaffected(isolated_db) -> None:
    with get_session_context() as session:
        session.add(
            _user(
                hash_password(
                    _test_credentials.credential_password("enforcement", length=32)
                ),
                must_change=False,
            )
        )
        session.commit()

        scope = _resolve_actor_scope(session, "ready")

    assert scope["role"] is not None
