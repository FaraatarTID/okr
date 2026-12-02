"""D8/D9: a verified identity binds to exactly one account, or mints nothing."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool
from sqlmodel import Session, select

from src.models import User
from src.saas import identity_binding
from src.saas.identity_binding import (
    EXTERNAL_IDENTITY_ALREADY_BOUND,
    EXTERNAL_IDENTITY_INACTIVE,
    EXTERNAL_IDENTITY_INCOMPLETE,
    EXTERNAL_IDENTITY_UNBOUND,
    EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT,
    SESSION_MINT_EMAIL_NOT_VERIFIED,
    SESSION_MINT_EMAIL_VERIFICATION_INVALID,
    SESSION_MINT_EMAIL_VERIFICATION_MISSING,
    IdentityBindingError,
    bind_external_identity,
    resolve_bound_user,
    resolve_verified_identity,
    unbind_external_identity,
)

ISSUER = "https://idp.example.com/realms/acme"
SUBJECT = "user-42"

MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "user_external_identity.py"
)


def _make_user(session: Session, username: str) -> User:
    user = User(username=username, password_hash="hash-not-used-here")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _id(user: User) -> int:
    """SQLModel types ``id`` as optional; a committed row always has one."""

    assert user.id is not None
    return user.id


# --- resolution ---------------------------------------------------------------


def test_an_unbound_account_is_refused_and_stays_unbound(isolated_db) -> None:
    with Session(isolated_db) as session:
        admin = _make_user(session, "admin")

        with pytest.raises(IdentityBindingError) as caught:
            resolve_bound_user(session, issuer=ISSUER, subject=SUBJECT)

        assert caught.value.code == EXTERNAL_IDENTITY_UNBOUND
        assert admin.issuer is None
        assert admin.external_subject is None


def test_a_bound_subject_resolves_to_its_account(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        resolved = resolve_bound_user(session, issuer=ISSUER, subject=SUBJECT)

        assert resolved.id == account.id


def test_the_binding_is_scoped_by_issuer(isolated_db) -> None:
    """The same subject string from two IdPs is two different people."""

    with Session(isolated_db) as session:
        first = _make_user(session, "alice")
        second = _make_user(session, "bob")
        bind_external_identity(
            session, user_id=_id(first), issuer="https://a.example.com", subject="same"
        )
        bind_external_identity(
            session, user_id=_id(second), issuer="https://b.example.com", subject="same"
        )

        assert (
            resolve_bound_user(
                session, issuer="https://a.example.com", subject="same"
            ).id
            == first.id
        )
        assert (
            resolve_bound_user(
                session, issuer="https://b.example.com", subject="same"
            ).id
            == second.id
        )


def test_an_inactive_account_fails_closed(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )
        account.is_active = False
        session.add(account)
        session.commit()

        with pytest.raises(IdentityBindingError) as caught:
            resolve_bound_user(session, issuer=ISSUER, subject=SUBJECT)

        assert caught.value.code == EXTERNAL_IDENTITY_INACTIVE


def test_a_blank_issuer_or_subject_is_refused(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        for issuer, subject in (("", SUBJECT), (ISSUER, "   "), (None, None)):
            with pytest.raises(IdentityBindingError) as caught:
                resolve_bound_user(session, issuer=issuer, subject=subject)
            assert caught.value.code == EXTERNAL_IDENTITY_INCOMPLETE


def test_a_subject_cannot_be_bound_to_two_accounts(isolated_db) -> None:
    with Session(isolated_db) as session:
        first = _make_user(session, "alice")
        second = _make_user(session, "bob")
        bind_external_identity(
            session, user_id=_id(first), issuer=ISSUER, subject=SUBJECT
        )

        with pytest.raises(IdentityBindingError) as caught:
            bind_external_identity(
                session, user_id=_id(second), issuer=ISSUER, subject=SUBJECT
            )

        assert caught.value.code == EXTERNAL_IDENTITY_ALREADY_BOUND
        assert (
            resolve_bound_user(session, issuer=ISSUER, subject=SUBJECT).id == first.id
        )


def test_an_account_cannot_be_rebound_to_a_second_identity(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        with pytest.raises(IdentityBindingError) as caught:
            bind_external_identity(
                session, user_id=_id(account), issuer=ISSUER, subject="different"
            )

        assert caught.value.code == EXTERNAL_IDENTITY_ALREADY_BOUND
        assert account.external_subject == SUBJECT


def test_binding_an_unknown_account_is_refused(isolated_db) -> None:
    with Session(isolated_db) as session:
        with pytest.raises(IdentityBindingError) as caught:
            bind_external_identity(
                session, user_id=424242, issuer=ISSUER, subject=SUBJECT
            )
        assert caught.value.code == EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT


def test_unbinding_returns_the_account_to_password_only(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        unbind_external_identity(session, user_id=_id(account))

        with pytest.raises(IdentityBindingError) as caught:
            resolve_bound_user(session, issuer=ISSUER, subject=SUBJECT)
        assert caught.value.code == EXTERNAL_IDENTITY_UNBOUND


def test_password_only_accounts_do_not_collide(isolated_db) -> None:
    """The unique index is partial, so many unbound accounts coexist."""

    with Session(isolated_db) as session:
        for name in ("admin", "operator", "auditor"):
            assert _make_user(session, name).external_subject is None

        assert len(session.exec(select(User)).all()) == 3


# --- D9: the claim gate before minting ---------------------------------------


@pytest.mark.parametrize(
    ("claim", "expected_code"),
    [
        (None, SESSION_MINT_EMAIL_VERIFICATION_MISSING),
        ("true", SESSION_MINT_EMAIL_VERIFICATION_INVALID),
        ("yes", SESSION_MINT_EMAIL_VERIFICATION_INVALID),
        (1, SESSION_MINT_EMAIL_VERIFICATION_INVALID),
        (False, SESSION_MINT_EMAIL_NOT_VERIFIED),
    ],
)
def test_minting_fails_closed_on_an_unverified_email(
    isolated_db, claim, expected_code
) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        with pytest.raises(IdentityBindingError) as caught:
            resolve_verified_identity(
                session, issuer=ISSUER, subject=SUBJECT, email_verified=claim
            )

        assert caught.value.code == expected_code


def test_minting_succeeds_for_a_verified_bound_subject(isolated_db) -> None:
    with Session(isolated_db) as session:
        account = _make_user(session, "alice")
        bind_external_identity(
            session, user_id=_id(account), issuer=ISSUER, subject=SUBJECT
        )

        resolved = resolve_verified_identity(
            session, issuer=ISSUER, subject=SUBJECT, email_verified=True
        )

        assert resolved.id == account.id


def test_minting_never_provisions_a_missing_account(isolated_db) -> None:
    """A verified email is not a licence to create or claim an account."""

    with Session(isolated_db) as session:
        _make_user(session, "admin")

        with pytest.raises(IdentityBindingError) as caught:
            resolve_verified_identity(
                session,
                issuer=ISSUER,
                subject="never-bound",
                email_verified=True,
            )

        assert caught.value.code == EXTERNAL_IDENTITY_UNBOUND
        assert len(session.exec(select(User)).all()) == 1


# --- the migration ------------------------------------------------------------


def _load_migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "user_external_identity_migration", MIGRATION_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(engine, *, upgrade: bool) -> None:
    migration = _load_migration()
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            (migration.upgrade if upgrade else migration.downgrade)()


@pytest.fixture()
def legacy_engine(tmp_path):
    """A database shaped like production before D8: no binding columns."""

    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}", poolclass=NullPool)
    with engine.begin() as connection:
        connection.execute(
            text(
                'CREATE TABLE "user" ('
                "id INTEGER PRIMARY KEY, "
                "username VARCHAR NOT NULL, "
                "password_hash VARCHAR NOT NULL)"
            )
        )
        connection.execute(
            text(
                'INSERT INTO "user" (id, username, password_hash) '
                "VALUES (1, 'admin', 'bootstrap-hash')"
            )
        )
    yield engine
    engine.dispose()


def test_upgrade_adds_the_binding_columns(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)

    columns = {column["name"] for column in inspect(legacy_engine).get_columns("user")}
    assert {"issuer", "external_subject"} <= columns


def test_upgrade_keeps_the_bootstrap_admin_unbound(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)

    with legacy_engine.connect() as connection:
        row = connection.execute(
            text('SELECT username, issuer, external_subject FROM "user" WHERE id = 1')
        ).one()

    assert row.username == "admin"
    assert row.issuer is None
    assert row.external_subject is None


def test_upgrade_adds_the_partial_unique_index(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)

    indexes = {index["name"] for index in inspect(legacy_engine).get_indexes("user")}
    assert "ux_user_external_identity" in indexes
    assert "ix_user_issuer" in indexes


def test_the_index_rejects_a_duplicate_binding(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)

    with pytest.raises(IntegrityError):
        with legacy_engine.begin() as connection:
            connection.execute(
                text(
                    'INSERT INTO "user" (id, username, password_hash) '
                    "VALUES (2, 'alice', 'h')"
                )
            )
            connection.execute(
                text('UPDATE "user" SET issuer = :issuer, external_subject = :subject'),
                {"issuer": ISSUER, "subject": SUBJECT},
            )


def test_the_index_permits_many_unbound_accounts(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)

    with legacy_engine.begin() as connection:
        for account_id in (2, 3):
            connection.execute(
                text(
                    'INSERT INTO "user" (id, username, password_hash) '
                    "VALUES (:id, :username, 'h')"
                ),
                {"id": account_id, "username": f"user{account_id}"},
            )

        count = connection.execute(text('SELECT count(*) FROM "user"')).scalar_one()

    assert count == 3


def test_downgrade_removes_the_binding_and_keeps_the_rows(legacy_engine) -> None:
    _run(legacy_engine, upgrade=True)
    _run(legacy_engine, upgrade=False)

    inspector = inspect(legacy_engine)
    assert {column["name"] for column in inspector.get_columns("user")} == {
        "id",
        "username",
        "password_hash",
    }
    with legacy_engine.connect() as connection:
        assert connection.execute(text('SELECT count(*) FROM "user"')).scalar_one() == 1


def test_binding_records_the_operator_in_the_audit_trail(
    isolated_db, monkeypatch
) -> None:
    calls: list[tuple[tuple, dict]] = []
    monkeypatch.setattr(
        identity_binding,
        "audit_log",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    with Session(isolated_db) as session:
        account = _make_user(session, "bound-operator")
        account_id = _id(account)
        bind_external_identity(
            session,
            user_id=account_id,
            issuer=ISSUER,
            subject=SUBJECT,
            actor="ops@example.com",
        )
        session.commit()

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ("external_identity.bind", "user")
    assert kwargs["actor"] == "ops@example.com"
    assert kwargs["details"] == {
        "issuer": ISSUER,
        "subject": SUBJECT,
        "success": True,
    }
    assert kwargs["target_type"] == "user"
    assert kwargs["target_id"] == account_id


def test_unbinding_records_the_operator_and_the_removed_identity(
    isolated_db, monkeypatch
) -> None:
    calls: list[tuple[tuple, dict]] = []
    monkeypatch.setattr(
        identity_binding,
        "audit_log",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    with Session(isolated_db) as session:
        account = _make_user(session, "unbound-operator")
        account_id = _id(account)
        bind_external_identity(
            session, user_id=account_id, issuer=ISSUER, subject=SUBJECT
        )
        session.commit()
        calls.clear()

        unbind_external_identity(session, user_id=account_id, actor="ops@example.com")
        session.commit()

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ("external_identity.unbind", "user")
    assert kwargs["actor"] == "ops@example.com"
    assert kwargs["details"] == {
        "issuer": ISSUER,
        "subject": SUBJECT,
        "success": True,
    }
    assert kwargs["target_id"] == account_id


def test_a_refused_binding_is_recorded_without_changing_state(
    isolated_db, monkeypatch
) -> None:
    calls: list[tuple[tuple, dict]] = []
    monkeypatch.setattr(
        identity_binding,
        "audit_log",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )

    with Session(isolated_db) as session:
        account = _make_user(session, "refused-binding")
        account_id = _id(account)
        with pytest.raises(IdentityBindingError) as caught:
            bind_external_identity(
                session,
                user_id=account_id,
                issuer=None,
                subject=SUBJECT,
                actor="ops@example.com",
            )
        assert caught.value.code == EXTERNAL_IDENTITY_INCOMPLETE
        session.rollback()

    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == ("external_identity.bind", "user")
    assert kwargs["actor"] == "ops@example.com"
    assert kwargs["details"]["success"] is False
    assert kwargs["details"]["code"] == EXTERNAL_IDENTITY_INCOMPLETE
    assert kwargs["target_id"] == account_id

    with Session(isolated_db) as session:
        stored = session.get(User, account_id)
        assert stored is not None
        assert stored.issuer is None
        assert stored.external_subject is None
