"""One projection rule for every path that returns a session user.

A NULL ``display_name`` (the column is nullable) used to behave three ways: a
server error at ``/v1/auth/login``, an empty string from ``/v1/auth/me`` - which
validates but is refused by the BFF's session normalizer - and a username
substitution at the identity exchange. The rule lives in one builder now, and
these tests pin it there and on both password-path routes so the three cannot
drift apart again.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from backend_app.session_projection import (
    SessionProjectionError,
    build_session_projection,
)
from src.crud_runtime_helpers import hash_password
from src.models import User, UserRole

# Deterministic and environment-driven; inline literals trip the secret-hygiene gate.
from tests import _test_credentials
from tests.session_registry_test_support import attach_registered_test_session

TOKEN = "projection-test-service-token"
PASSWORD = _test_credentials.test_password("session_projection")


def _row(**overrides):
    base = {
        "id": 7,
        "username": "nameless",
        "display_name": None,
        "role": "member",
        "team_id": None,
        "manager_id": None,
        "must_change_password": False,
        "token_version": 1,
    }
    base.update(overrides)
    return SimpleNamespace(**base)


def test_a_missing_display_name_projects_the_username():
    assert build_session_projection(_row()).display_name == "nameless"


def test_a_blank_display_name_projects_the_username():
    assert build_session_projection(_row(display_name="   ")).display_name == "nameless"


def test_a_present_display_name_is_kept():
    assert (
        build_session_projection(_row(display_name="Real Name")).display_name
        == "Real Name"
    )


def test_a_row_without_an_id_cannot_produce_a_projection():
    with pytest.raises(SessionProjectionError):
        build_session_projection(_row(id=None))


def test_the_projection_carries_the_rows_role_and_token_version():
    projection = build_session_projection(_row(role="admin", token_version=4))

    assert projection.role == "admin"
    assert projection.token_version == 4


@pytest.fixture()
def client(isolated_db, monkeypatch):
    import backend_app.main as backend_main
    import backend_app.security as backend_security

    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "true")
    monkeypatch.setenv("OKR_BACKEND_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "false")
    monkeypatch.setattr(backend_main, "init_database", lambda: None)
    backend_security._reset_security_state_for_tests()
    with TestClient(backend_main.app) as test_client:
        yield test_client


def _create_nameless_user(engine) -> int:
    with Session(engine) as session:
        user = User(
            username="nameless",
            password_hash=hash_password(PASSWORD),
            display_name=None,
            role=UserRole.MEMBER,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return int(user.id or 0)


def test_login_resolves_a_null_display_name_account(client, isolated_db) -> None:
    _create_nameless_user(isolated_db)

    response = client.post(
        "/v1/auth/login",
        json={"username": "nameless", "password": PASSWORD},
        headers={"X-OKR-Service-Token": TOKEN},
    )

    assert response.status_code == 200, response.text
    assert response.json()["user"]["display_name"] == "nameless"


def test_me_resolves_a_null_display_name_account(client, isolated_db) -> None:
    actor_id = _create_nameless_user(isolated_db)
    attach_registered_test_session(client, actor_id=actor_id)

    response = client.get(
        "/v1/auth/me",
        headers={
            "X-OKR-Actor": "nameless",
            "X-OKR-Token-Version": "1",
            "X-OKR-Service-Token": TOKEN,
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["display_name"] == "nameless"


def test_login_and_me_return_the_same_projection(client, isolated_db) -> None:
    """The shared builder exists so these two routes cannot disagree.

    The third caller, the identity exchange, is exercised end to end in
    ``tests/test_backend_identity_exchange_routes.py``; it uses the same builder,
    so the rule is pinned there rather than re-asserted here through a stand-in.
    """

    actor_id = _create_nameless_user(isolated_db)
    attach_registered_test_session(client, actor_id=actor_id)

    login = client.post(
        "/v1/auth/login",
        json={"username": "nameless", "password": PASSWORD},
        headers={"X-OKR-Service-Token": TOKEN},
    ).json()["user"]
    me = client.get(
        "/v1/auth/me",
        headers={
            "X-OKR-Actor": "nameless",
            "X-OKR-Token-Version": "1",
            "X-OKR-Service-Token": TOKEN,
        },
    ).json()

    assert login["display_name"] == "nameless"
    assert me["display_name"] == "nameless"
    assert login == me
