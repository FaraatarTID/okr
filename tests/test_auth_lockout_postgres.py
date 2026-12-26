"""Concurrent login attempts on PostgreSQL must not bypass the lockout.

The failed-attempt counter is read, checked and written inside one transaction.
On SQLite that transaction is effectively serialised; on PostgreSQL two
concurrent logins for a username that has no throttle row yet both read
``None`` and both try to insert. Without a lock the burst either raises
``IntegrityError`` (which surfaces as an unhandled 500 through the BFF) or lets
guesses past the configured threshold.

``authenticate_user_detailed`` takes transaction-scoped advisory locks keyed on
the client IP and the normalised username before reading the counter, so the
read/check/write sequence is serialised per throttle key. This test drives the
real function from parallel threads against a throwaway PostgreSQL schema and
uses a distinct client IP per attempt, so only the per-username lock can make
the counter converge.

The DSN is read through ``postgres_test_support`` (``OKR_TEST_POSTGRES_URL``,
never the SQLite ``DATABASE_URL`` from ``tests/conftest.py``), so a missing DSN
skips locally and fails closed in CI when ``OKR_REQUIRE_TEST_POSTGRES_URL`` is
set.
"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from sqlmodel import Session, SQLModel, select

from postgres_test_support import require_postgres_url
from src.models import AuthThrottleState

pytestmark = [pytest.mark.integration, pytest.mark.postgres]

_PASSWORD = "Postgres-Auth-Lockout-Password-123!"


@pytest.fixture()
def isolated_postgres(monkeypatch):
    """A throwaway schema so this test's tables and rows cannot leak."""
    dsn = require_postgres_url("the authentication concurrency test")
    schema = f"auth_lockout_{uuid.uuid4().hex[:12]}"

    admin = create_engine(dsn, poolclass=NullPool)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))

    engine = create_engine(
        dsn,
        poolclass=NullPool,
        connect_args={"options": f"-c search_path={schema}"},
    )

    import src.crud_auth_authenticate as auth_module
    import src.database as database

    try:
        SQLModel.metadata.create_all(engine, checkfirst=True)
        monkeypatch.setattr(database, "_engine", engine, raising=False)
        monkeypatch.setattr(auth_module, "AUTH_USER_MAX_ATTEMPTS", 3, raising=True)
        monkeypatch.setattr(auth_module, "AUTH_USER_WINDOW_SECONDS", 300, raising=True)
        monkeypatch.setattr(auth_module, "AUTH_IP_MAX_ATTEMPTS", 100, raising=True)
        monkeypatch.setattr(auth_module, "AUTH_IP_WINDOW_SECONDS", 300, raising=True)
        monkeypatch.setattr(auth_module, "AUTH_LOCKOUT_SECONDS", 120, raising=True)
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin.dispose()


def test_parallel_wrong_passwords_converge_on_one_user_lockout(isolated_postgres):
    import src.crud as crud
    import src.crud_auth_authenticate as auth_module

    username = f"pg-auth-{uuid.uuid4().hex[:12]}"
    crud.create_user(username, _PASSWORD)

    attempts = 8
    client_ips = [f"198.51.100.{index}" for index in range(attempts)]

    def attempt(index: int) -> dict:
        return crud.authenticate_user_detailed(
            username, "Wrong-Password-123!", client_ip=client_ips[index]
        )

    with ThreadPoolExecutor(max_workers=attempts) as pool:
        # Any IntegrityError or other exception propagates and fails the test.
        results = list(pool.map(attempt, range(attempts)))

    codes = [result["error_code"] for result in results]
    assert all(result["success"] is False for result in results)
    assert (
        codes.count("AUTH_INVALID_CREDENTIALS")
        == auth_module.AUTH_USER_MAX_ATTEMPTS - 1
    )
    assert codes.count("AUTH_LOCKED_USER") == attempts - (
        auth_module.AUTH_USER_MAX_ATTEMPTS - 1
    )

    blocked = crud.authenticate_user_detailed(
        username, _PASSWORD, client_ip="198.51.100.200"
    )
    assert blocked["success"] is False
    assert blocked["error_code"] == "AUTH_LOCKED_USER"
    assert blocked["user"] is None

    with Session(isolated_postgres) as session:
        rows = session.exec(
            select(AuthThrottleState).where(
                AuthThrottleState.scope == "user",
                AuthThrottleState.identifier == username,
            )
        ).all()
        assert len(rows) == 1
        assert rows[0].locked_until is not None
        assert rows[0].failed_attempts == 0
