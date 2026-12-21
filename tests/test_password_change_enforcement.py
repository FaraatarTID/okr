"""The flag was stored for months and enforced nowhere; these pin the gate.

The gate lives in ``require_service_access``, the dependency every protected route binds,
because that is where a policy decision reaches every caller. Enforcing it lower (in
``_resolve_actor_scope``) is subtly wrong: that helper runs before any handler, so a
handler-level exemption is unreachable and a flagged account is locked out of the two
routes that exist to explain the flag and to clear it.

A route may reach the gate through a wrapper (``/v1/read/query`` goes through a timed
one), so the operations below are discovered from the marker the gate carries rather
than from the function's name. The sweep test then proves the discovered set is exactly
the set that refuses at runtime, which is what keeps a new wrapper from slipping out of
the contract.
"""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

import backend_app.main as backend_main
from backend_app.openapi_rotation import all_operations, password_gated_operations
from src.crud import User, UserRole, get_session_context, hash_password
from tests import _test_credentials
from tests.session_registry_test_support import (
    attach_registered_test_session,
    registered_test_session_headers,
)

from backend_app.scope_resolution import (
    ROTATION_REQUIRED_CODE,
    _resolve_actor_scope,
    password_rotation_allowed_for_path,
)

_FLAGGED_PASSWORD = _test_credentials.credential_password("enforcement", length=32)
_STEADY_PASSWORD = _test_credentials.credential_password(
    "enforcement_steady", length=32
)

API_OPERATIONS = sorted(all_operations(backend_main.app))

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def _user(username: str, password: str, *, must_change: bool) -> User:
    return User(
        username=username,
        password_hash=hash_password(password),
        must_change_password=must_change,
        password_changed_at=None,
        display_name=username.title(),
        role=UserRole.ADMIN,
        is_active=True,
        token_version=1,
    )


def _flagged_user() -> User:
    return _user("flagged", _FLAGGED_PASSWORD, must_change=True)


def _steady_user() -> User:
    return _user("steady", _STEADY_PASSWORD, must_change=False)


def _session_client(monkeypatch, user: User):
    """A real app client bound to a registered session for ``user``."""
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
        session.add(user)
        session.commit()
        created = session.exec(
            select(User).where(User.username == user.username)
        ).first()
        actor_id = int(created.id)

    with TestClient(backend_main.app) as client:
        client.headers.update({"x-okr-token-version": "1"})
        attach_registered_test_session(client, actor_id=actor_id)
        yield client


@pytest.fixture()
def flagged_client(monkeypatch, isolated_db):
    """A signed session for an account that must rotate its password."""
    yield from _session_client(monkeypatch, _flagged_user())


@pytest.fixture()
def steady_client(monkeypatch, isolated_db):
    """A signed session for an account with no pending rotation."""
    yield from _session_client(monkeypatch, _steady_user())


def _call(
    client: TestClient,
    method: str,
    path: str,
    *,
    actor: str = "flagged",
    payload: dict[str, object] | None = None,
):
    url = re.sub(r"\{[^}]+\}", "1", path)
    body = (
        payload if payload is not None else ({} if method in _WRITE_METHODS else None)
    )
    return client.request(method, url, headers={"X-OKR-Actor": actor}, json=body)


_READ_QUERY = {"kind": "users.by_username", "params": {}, "actor_username": ""}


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


def test_a_flagged_user_can_still_read_the_projection_that_explains_the_flag(
    flagged_client,
) -> None:
    response = flagged_client.get("/v1/auth/me", headers={"X-OKR-Actor": "flagged"})

    assert response.status_code == 200, response.text
    assert response.json()["must_change_password"] is True


def test_every_protected_operation_refuses_a_flagged_account(flagged_client) -> None:
    refused = set()
    for method, path in API_OPERATIONS:
        response = _call(flagged_client, method, path)
        if response.status_code == 403:
            assert response.json().get("detail") == ROTATION_REQUIRED_CODE, (
                method,
                path,
                response.text,
            )
            refused.add((method, path))

    # No operation may escape: whatever the gate protects must refuse, and whatever is
    # discovered as protected must be exactly that set (a wrapper that forgets the
    # marker shows up here as an operation that refuses but is not discovered).
    assert refused == password_gated_operations(backend_main.app), sorted(
        refused ^ password_gated_operations(backend_main.app)
    )


def test_the_openapi_contract_states_the_refusal_on_every_gated_operation() -> None:
    schema = backend_main.app.openapi()
    documented = {
        (method.upper(), path)
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        if isinstance(operation, dict) and "403" in (operation.get("responses") or {})
    }

    assert documented == password_gated_operations(backend_main.app)
    detail = schema["components"]["schemas"]["RotationRequiredError"]["properties"][
        "detail"
    ]
    assert detail["enum"] == [ROTATION_REQUIRED_CODE]
    assert not documented & {
        ("GET", "/v1/auth/me"),
        ("POST", "/v1/auth/change-password"),
    }


def test_an_unflagged_account_is_unaffected(steady_client) -> None:
    me = steady_client.get("/v1/auth/me", headers={"X-OKR-Actor": "steady"})
    read = _call(
        steady_client,
        "POST",
        "/v1/read/query",
        actor="steady",
        payload={
            **_READ_QUERY,
            "params": {"username": "steady"},
            "actor_username": "steady",
        },
    )

    assert me.status_code == 200, me.text
    assert me.json()["must_change_password"] is False
    assert read.status_code == 200, read.text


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


def test_clearing_the_flag_restores_access_to_everything_else(flagged_client) -> None:
    refused = _call(flagged_client, "POST", "/v1/read/query")
    assert refused.status_code == 403, refused.text

    changed = flagged_client.post(
        "/v1/auth/change-password",
        headers={"X-OKR-Actor": "flagged"},
        json={
            "current_password": _FLAGGED_PASSWORD,
            "new_password": _test_credentials.credential_password(
                "enforcement_restored", length=32
            ),
        },
    )
    assert changed.status_code == 200, changed.text

    # The password change ends every session minted before it, the caller's included.
    stale = flagged_client.get("/v1/auth/me", headers={"X-OKR-Actor": "flagged"})
    assert stale.status_code == 401, stale.text

    # Signing in again yields a session carrying the new token version.
    with get_session_context() as session:
        refreshed = session.exec(select(User).where(User.username == "flagged")).one()
    actor_id = int(flagged_client.headers["X-OKR-Session-Actor"])
    flagged_client.headers.update(
        registered_test_session_headers(
            actor_id=actor_id,
            session_id=f"test-session-registry-renewed-{actor_id:08d}",
        )
    )
    flagged_client.headers["x-okr-token-version"] = str(refreshed.token_version)

    me = flagged_client.get("/v1/auth/me", headers={"X-OKR-Actor": "flagged"})
    allowed = _call(
        flagged_client,
        "POST",
        "/v1/read/query",
        payload={
            **_READ_QUERY,
            "params": {"username": "flagged"},
            "actor_username": "flagged",
        },
    )

    assert me.status_code == 200, me.text
    assert me.json()["must_change_password"] is False
    assert allowed.status_code == 200, allowed.text
