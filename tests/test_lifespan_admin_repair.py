"""Startup has to perform the repair, not merely offer a function that could.

The sibling test in ``test_password_persistence.py`` calls the helper directly, which
proves the repair works. This one enters the application lifespan, so deleting the
call from ``build_main_app`` - or gating it behind a condition - fails here.

Migrations and the runtime preflight are stubbed because both touch process-level
state; the repair itself runs for real against the isolated database.
"""

from __future__ import annotations

from fastapi.testclient import TestClient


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
    monkeypatch.setenv("OKR_BOOTSTRAP_ADMIN_PASSWORD", "ConfiguredAdminPassword!2026")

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
        assert (
            verify_password("ConfiguredAdminPassword!2026", admin.password_hash) is True
        )
        assert admin.must_change_password is True
        assert admin.token_version == 2
