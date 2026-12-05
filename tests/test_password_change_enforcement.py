"""The flag was stored for months and enforced nowhere; these pin the gate.

The gate lives in ``require_service_access``, the one dependency every protected route
binds, because that is where a policy decision reaches every caller. Enforcing it lower
(in ``_resolve_actor_scope``) is subtly wrong: that helper runs before any handler, so a
handler-level exemption is unreachable and a flagged account is locked out of the two
routes that exist to explain the flag and to clear it. The tests below therefore go
through the real HTTP surface instead of the helper.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from src.crud import User, UserRole, get_session_context, hash_password
from tests import _test_credentials

from backend_app.scope_resolution import (
    ROTATION_REQUIRED_CODE,
    _resolve_actor_scope,
    password_rotation_allowed_for_path,
)

_FLAGGED_PASSWORD = _test_credentials.credential_password("enforcement", length=32)


def _flagged_user() -> User:
    return User(
        username="flagged",
        password_hash=hash_password(_FLAGGED_PASSWORD),
        must_change_password=True,
        password_changed_at=None,
        display_name="Flagged",
        role=UserRole.ADMIN,
        is_active=True,
        token_version=1,
    )


def test_the_scope_carries_the_flag_to_the_enforcement_point(isolated_db) -> None:
    with get_session_context() as session:
        session.add(_flagged_user())
        session.commit()

        scope = _resolve_actor_scope(session, "flagged")

    assert scope["must_change_password"] is True


@pytest.mark.parametrize(
    "path",
    ["/v1/auth/me", "/api/v1/auth/me", "/v1/auth/change-password"],
)
def test_the_escape_hatches_are_exempt_in_every_path_spelling(path: str) -> None:
    assert password_rotation_allowed_for_path(path) is True


@pytest.mark.parametrize(
    "path",
    [
        "/v1/read/query",
        "/v1/jobs",
        "/v1/auth/login",
        "/v1/auth/me/extra",
        "/v1/users",
    ],
)
def test_everything_else_is_gated(path: str) -> None:
    assert password_rotation_allowed_for_path(path) is False


@pytest.fixture()
def flagged_client(monkeypatch, isolated_db):
    """A real app client bound to a signed session for a flagged admin account."""
    import backend_app.main as backend_main
    from tests.session_registry_test_support import attach_registered_test_session

    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "false")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "false")
    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.setenv("NODE_ENV", "development")
    monkeypatch.setenv("OKR_BACKEND_SECURITY_STATE_BACKEND", "memory")
    monkeypatch.setenv("OKR_BACKEND_RATE_LIMIT_MAX_REQUESTS", "10000")
    monkeypatch.setenv("OKR_BACKEND_RATE_LIMIT_MAX_PREAUTH_REQUESTS", "10000")
    monkeypatch.setenv("OKR_DATA_ACCESS_MODE", "database")
    monkeypatch.setattr(backend_main, "init_database", lambda: None)

    with get_session_context() as session:
        session.add(_flagged_user())
        session.commit()
        flagged = session.exec(select(User).where(User.username == "flagged")).first()

    with TestClient(backend_main.app) as client:
        client.headers.update({"x-okr-token-version": "1"})
        attach_registered_test_session(client, actor_id=int(flagged.id))
        yield client


def test_a_flagged_user_can_still_read_the_projection_that_explains_the_flag(
    flagged_client,
) -> None:
    response = flagged_client.get("/v1/auth/me", headers={"X-OKR-Actor": "flagged"})

    assert response.status_code == 200, response.text
    assert response.json()["must_change_password"] is True


def test_a_flagged_user_is_refused_everywhere_else(flagged_client) -> None:
    response = flagged_client.post(
        "/v1/read/query",
        headers={"X-OKR-Actor": "flagged"},
        json={
            "kind": "users.by_username",
            "params": {"username": "flagged"},
            "actor_username": "flagged",
        },
    )

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == ROTATION_REQUIRED_CODE


def test_a_flagged_user_can_reach_the_route_that_clears_the_flag(
    flagged_client,
) -> None:
    response = flagged_client.post(
        "/v1/auth/change-password",
        headers={"X-OKR-Actor": "flagged"},
        json={
            "current_password": _FLAGGED_PASSWORD,
            "new_password": _test_credentials.credential_password(
                "enforcement_rotation", length=32
            ),
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == {"updated": True}
