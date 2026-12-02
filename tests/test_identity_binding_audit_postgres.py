"""A refused binding's audit event survives the caller's rollback, on PostgreSQL.

What this proves, and what it does not
--------------------------------------
It proves that the failure event ``bind_external_identity`` writes is durably
committed *under normal operation* - the property ``get_session_context()``'s
commit-on-exit provides (``src/database.py:452-465``). It does **not** prove that
no audit event is ever lost: the database sink is best-effort by design and
swallows write failures (``src/audit.py:203``), so the guarantee is "normally
persists", not "cannot be lost". Two properties, two tests:
``tests/test_identity_binding.py`` pins emission and non-mutation with a patched
sink; this file pins durability with the real one. Stating the width here is the
point - a reader must not upgrade this test into a stronger claim than it earns.

Why PostgreSQL rather than the SQLite suite
-------------------------------------------
On SQLite the caller holds the single write lock, the sink's second session
blocks, and ``_write_audit_event_to_db``'s ``except Exception`` swallows the lock
- so the test would find no row and report a durability failure that is really an
artifact of the test environment. Postgres MVCC makes the two transactions
genuinely independent, so the assertion means what it says.
"""

from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from sqlmodel import Session, SQLModel, select

from postgres_test_support import DSN_ENV, REQUIRE_DSN_ENV, require_postgres_url
from src.models import AuditEvent, User
from src.saas.identity_binding import (
    EXTERNAL_IDENTITY_ALREADY_BOUND,
    IdentityBindingError,
    bind_external_identity,
)

pytestmark = [pytest.mark.integration, pytest.mark.postgres]

ISSUER = "https://idp.example.com/realms/durability"
ACTOR = "ops@example.com"


def _postgres_engine(monkeypatch):
    """Point the application engine at PostgreSQL so the real audit sink runs."""
    dsn = require_postgres_url("the identity-binding durability test")

    import src.database as database

    engine = create_engine(dsn, poolclass=NullPool)
    SQLModel.metadata.create_all(engine, checkfirst=True)
    monkeypatch.setattr(database, "_engine", engine, raising=False)
    return engine


def _username(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _make_user(session: Session, username: str) -> User:
    user = User(username=username, password_hash="hash-not-used-here")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _id(user: User) -> int:
    assert user.id is not None
    return user.id


@pytest.mark.parametrize("dsn", [None, "sqlite:///:memory:"])
def test_the_postgres_gate_fails_closed(monkeypatch, dsn) -> None:
    """The lane's own gate: a promised Postgres DSN must fail, not skip."""

    monkeypatch.setenv(REQUIRE_DSN_ENV, "true")
    if dsn is None:
        monkeypatch.delenv(DSN_ENV, raising=False)
    else:
        monkeypatch.setenv(DSN_ENV, dsn)

    with pytest.raises(RuntimeError) as caught:
        require_postgres_url("the identity-binding durability test")

    assert f"{DSN_ENV} must be set" in str(caught.value)


def test_a_refused_binding_survives_the_callers_rollback(monkeypatch) -> None:
    engine = _postgres_engine(monkeypatch)
    subject = f"subject-{uuid.uuid4().hex}"
    bound_username = _username("bound")
    target_username = _username("target")
    marker_username = _username("marker")

    with Session(engine) as session:
        bound = _make_user(session, bound_username)
        target = _make_user(session, target_username)
        bound.issuer = ISSUER
        bound.external_subject = subject
        session.add(bound)
        session.commit()
        target_id = _id(target)

    with Session(engine) as session:
        # Uncommitted work in the caller's transaction: the rollback below must
        # discard this row and leave the audit event alone. Without it, a
        # "rollback" that has nothing to roll back would prove nothing.
        marker = User(username=marker_username, password_hash="hash-not-used-here")
        session.add(marker)
        session.flush()

        with pytest.raises(IdentityBindingError) as caught:
            bind_external_identity(
                session,
                user_id=target_id,
                issuer=ISSUER,
                subject=subject,
                actor=ACTOR,
            )
        assert caught.value.code == EXTERNAL_IDENTITY_ALREADY_BOUND
        session.rollback()

    with Session(engine) as session:
        # Scoped to this run's target account, not to the action alone: the CI
        # job invokes pytest more than once against the same database, so a row
        # written by an earlier invocation would otherwise be counted here.
        events = session.exec(
            select(AuditEvent).where(
                AuditEvent.action == "external_identity.bind",
                AuditEvent.target_id == target_id,
            )
        ).all()
        assert len(events) == 1
        event = events[0]
        assert event.result == "failure"
        assert event.target_id == target_id
        details = json.loads(event.details_json)
        assert details["success"] is False
        assert details["code"] == EXTERNAL_IDENTITY_ALREADY_BOUND
        assert details["subject"] == subject

        assert (
            session.exec(select(User).where(User.username == marker_username)).first()
            is None
        ), "the caller's rollback must have discarded the marker row"

        stored = session.get(User, target_id)
        assert stored is not None
        assert stored.issuer is None
        assert stored.external_subject is None
