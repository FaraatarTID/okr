"""Startup has to perform the repair, not merely offer a function that could.

The sibling test in ``test_password_persistence.py`` calls the helper directly, which
proves the repair works. This one enters the application lifespan, so deleting the
call from ``build_main_app`` - or gating it behind a condition - fails here.

Migrations and the runtime preflight are stubbed because both touch process-level
state; the repair itself runs for real against the isolated database.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from tests import _test_credentials


def test_the_lifespan_repairs_a_placeholder_admin(isolated_db, monkeypatch):
    from src.crud import (
        User,
        UserRole,
        get_session_context,
        hash_password,
        select,
        verify_password,
    )

    monkeypatch.setenv("OKR_ENV", "test")
    monkeypatch.delenv("OKR_RUNTIME_ENV", raising=False)
    password = (
        "Okr-"
        + _test_credentials.credential_password("lifespan_admin_repair", length=12)
        + "!9"
    )
    monkeypatch.setenv("OKR_BOOTSTRAP_ADMIN_PASSWORD", password)

    with get_session_context() as session:
        session.add(
            User(
                username="admin",
                password_hash=hash_password("admin"),
                must_change_password=False,
                password_changed_at=None,
                display_name="Administrator",
                role=UserRole.ADMIN,
            )
        )
        session.commit()

    from src import crud_auth_users

    captured: list[dict] = []
    original_audit_log = crud_auth_users.audit_log

    def _capture(*args, **kwargs):
        captured.append({"args": args, "kwargs": kwargs})
        return original_audit_log(*args, **kwargs)

    monkeypatch.setattr(crud_auth_users, "audit_log", _capture)

    import backend_app.main as backend_main

    monkeypatch.setattr(backend_main, "init_database", lambda: None, raising=True)
    monkeypatch.setattr(
        backend_main, "validate_runtime_preflight", lambda: None, raising=True
    )

    with TestClient(backend_main.create_app()):
        pass

    with get_session_context() as session:
        admin = session.exec(select(User).where(User.username == "admin")).first()
        assert verify_password("admin", admin.password_hash) is False
        assert verify_password(password, admin.password_hash) is True
        assert admin.must_change_password is True
        assert admin.token_version == 2


def test_the_repair_audit_event_names_the_user_and_carries_no_secret(
    isolated_db, monkeypatch
):
    """Operators have to be able to see the repair happened, and to whom."""

    from src.crud import (
        User,
        UserRole,
        get_session_context,
        hash_password,
    )

    monkeypatch.setenv("OKR_ENV", "test")
    monkeypatch.delenv("OKR_RUNTIME_ENV", raising=False)
    password = (
        "Okr-"
        + _test_credentials.credential_password("lifespan_admin_repair", length=12)
        + "!9"
    )
    monkeypatch.setenv("OKR_BOOTSTRAP_ADMIN_PASSWORD", password)

    with get_session_context() as session:
        session.add(
            User(
                username="admin",
                password_hash=hash_password("admin"),
                must_change_password=False,
                password_changed_at=None,
                display_name="Administrator",
                role=UserRole.ADMIN,
            )
        )
        session.commit()

    from src import crud_auth_users

    captured: list[dict] = []
    original_audit_log = crud_auth_users.audit_log

    def _capture(*args, **kwargs):
        captured.append({"args": args, "kwargs": kwargs})
        return original_audit_log(*args, **kwargs)

    monkeypatch.setattr(crud_auth_users, "audit_log", _capture)

    import backend_app.main as backend_main

    monkeypatch.setattr(backend_main, "init_database", lambda: None, raising=True)
    monkeypatch.setattr(
        backend_main, "validate_runtime_preflight", lambda: None, raising=True
    )

    with TestClient(backend_main.create_app()):
        pass

    repairs = [
        call
        for call in captured
        if (call["kwargs"].get("details") or {}).get(
            "placeholder_bootstrap_password_reset"
        )
    ]
    assert repairs, "expected a placeholder_bootstrap_password_reset audit event"

    details = repairs[0]["kwargs"]["details"]
    assert isinstance(details.get("user_id"), int)

    serialized = json.dumps(details)
    assert password not in serialized
    assert "$2b$" not in serialized
    assert "password_hash" not in serialized
