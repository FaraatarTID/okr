"""The signed-hop identity exchange: what it resolves, and how it refuses.

The route is the backend half of the OIDC exchange, so the tests are written the
way the route is used: a signed service request, the real user table, and no
mocking of the resolver. The refusals matter more than the success path - an
exchange that resolves an unbound subject, or that accepts ``"true"`` as a
boolean, is the vulnerability this route exists to prevent.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from backend_app.schemas import AuthUserView
from src.models import User, UserRole
from src.utils.crypto_utils import body_digest_hex, canonical_signing_payload
from src.saas.identity_binding import (
    EXTERNAL_IDENTITY_INACTIVE,
    EXTERNAL_IDENTITY_UNBOUND,
)
from src.saas.identity_contract import (
    IDENTITY_EXCHANGE_EMAIL_NOT_VERIFIED,
    IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID,
    IDENTITY_EXCHANGE_EMAIL_VERIFICATION_MISSING,
)

SECRET = "t24-test-signing-secret"
TOKEN = "t24-test-service-token"
PATH = "/v1/internal/identity/exchange"
ISSUER = "https://idp.example.com/realms/exchange"


def _signature(
    method: str,
    path: str,
    body: bytes,
    timestamp: str,
    nonce: str,
    *,
    context: dict[str, str] | None = None,
) -> str:
    # `path` may carry a query string; the payload keeps the two in separate slots, so
    # the split happens once here rather than the query riding along in the path slot.
    path_only, _, query = path.partition("?")
    return hmac.new(
        SECRET.encode(),
        canonical_signing_payload(
            method=method,
            path=path_only,
            query=query,
            context=context,
            timestamp=timestamp,
            nonce=nonce,
            body_digest=body_digest_hex(body),
        ).encode(),
        hashlib.sha256,
    ).hexdigest()


def _post(
    client: TestClient, payload: dict, *, signed: bool = True, token: str = TOKEN
):
    body = json.dumps(payload).encode()
    timestamp = str(int(time.time()))
    nonce = f"nonce-{time.time_ns()}"
    headers = {"Content-Type": "application/json"}
    if signed:
        headers.update(
            {
                "X-OKR-Service-Token": token,
                "X-OKR-Timestamp": timestamp,
                "X-OKR-Nonce": nonce,
                "X-OKR-Signature": _signature("POST", PATH, body, timestamp, nonce),
            }
        )
    return client.post(PATH, content=body, headers=headers)


def _code(response) -> str:
    return response.json()["detail"]["code"]


@pytest.fixture()
def client(isolated_db, monkeypatch):
    import backend_app.main as backend_main
    import backend_app.security as backend_security

    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "true")
    monkeypatch.setenv("OKR_BACKEND_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "true")
    monkeypatch.setenv("OKR_BACKEND_SIGNING_SECRET", SECRET)
    monkeypatch.setattr(backend_main, "init_database", lambda: None)
    backend_security._reset_security_state_for_tests()
    with TestClient(backend_main.app) as test_client:
        yield test_client


def _bind(engine, *, subject: str, issuer: str = ISSUER, is_active: bool = True) -> int:
    with Session(engine) as session:
        user = User(
            username=f"bound-{subject[-8:]}",
            password_hash="hash-not-used-here",
            display_name=f"Bound {subject[-8:]}",
            role=UserRole.MEMBER,
            issuer=issuer,
            external_subject=subject,
            is_active=is_active,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        assert user.id is not None
        return int(user.id)


def _user_count(engine) -> int:
    with Session(engine) as session:
        return len(session.exec(select(User)).all())


def test_a_verified_pair_resolves_to_the_bound_account(client, isolated_db) -> None:
    user_id = _bind(isolated_db, subject="subject-resolve")

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-resolve", "email_verified": True},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    # The projection is /v1/auth/me's, field for field: the BFF feeds it straight
    # into its session mint, so a parallel shape here would be a second contract to
    # keep in sync. The id is the bound row's, not anything the caller supplied.
    assert set(body) == {"user"}
    assert set(body["user"]) == set(AuthUserView.model_fields)
    assert body["user"]["id"] == user_id
    assert body["user"]["username"]


def test_an_unbound_subject_is_refused_and_provisions_nothing(
    client, isolated_db
) -> None:
    before = _user_count(isolated_db)

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-nobody", "email_verified": True},
    )

    assert response.status_code == 403
    assert _code(response) == EXTERNAL_IDENTITY_UNBOUND
    assert _user_count(isolated_db) == before, "the exchange must not provision"
    assert "subject-nobody" not in response.text


def test_an_inactive_account_is_refused_rather_than_resolved(
    client, isolated_db
) -> None:
    _bind(isolated_db, subject="subject-inactive", is_active=False)

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-inactive", "email_verified": True},
    )

    assert response.status_code == 403
    assert _code(response) == EXTERNAL_IDENTITY_INACTIVE


@pytest.mark.parametrize(
    ("claim", "expected_code"),
    [
        ("absent", IDENTITY_EXCHANGE_EMAIL_VERIFICATION_MISSING),
        (None, IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID),
        ("true", IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID),
        ("yes", IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID),
        (1, IDENTITY_EXCHANGE_EMAIL_VERIFICATION_INVALID),
        (False, IDENTITY_EXCHANGE_EMAIL_NOT_VERIFIED),
    ],
)
def test_the_email_verification_gate_refuses_each_failure_mode(
    client, isolated_db, claim, expected_code
) -> None:
    _bind(isolated_db, subject="subject-gate")
    payload = {"issuer": ISSUER, "subject": "subject-gate"}
    if claim != "absent":
        payload["email_verified"] = claim

    response = _post(client, payload)

    assert response.status_code == 403
    assert _code(response) == expected_code


def test_a_bound_pair_without_the_claim_is_not_resolved(client, isolated_db) -> None:
    """The gate runs before lookup: a bound account does not rescue a refused claim."""

    _bind(isolated_db, subject="subject-bound-unverified")

    response = _post(client, {"issuer": ISSUER, "subject": "subject-bound-unverified"})

    assert response.status_code == 403
    assert _code(response) == IDENTITY_EXCHANGE_EMAIL_VERIFICATION_MISSING


def test_an_unsigned_request_never_reaches_the_resolver(client, isolated_db) -> None:
    _bind(isolated_db, subject="subject-unsigned")

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-unsigned", "email_verified": True},
        signed=False,
    )

    assert response.status_code in {401, 403}
    assert "user_id" not in response.text
    assert "user" not in response.json()


def test_a_wrong_service_token_is_refused(client, isolated_db) -> None:
    _bind(isolated_db, subject="subject-wrong-token")

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-wrong-token", "email_verified": True},
        token="not-the-configured-token",
    )

    assert response.status_code in {401, 403}
    assert "user_id" not in response.text
    assert "user" not in response.json()


def test_the_route_fails_closed_when_service_auth_is_not_configured(
    client, isolated_db, monkeypatch
) -> None:
    _bind(isolated_db, subject="subject-unconfigured")
    monkeypatch.delenv("OKR_BACKEND_SERVICE_TOKEN", raising=False)

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-unconfigured", "email_verified": True},
    )

    assert response.status_code == 503


def test_a_bound_account_without_a_display_name_still_mints(
    client, isolated_db
) -> None:
    """``display_name`` is nullable, but the BFF cannot mint a session without one.

    The exchange falls back to the username instead of refusing an account that
    exists, and the substitution is visible in the projection rather than silent.
    """

    with Session(isolated_db) as session:
        user = User(
            username="bound-nameless",
            password_hash="hash-not-used-here",
            issuer=ISSUER,
            external_subject="subject-nameless",
            is_active=True,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = int(user.id or 0)

    response = _post(
        client,
        {"issuer": ISSUER, "subject": "subject-nameless", "email_verified": True},
    )

    assert response.status_code == 200, response.text
    assert response.json()["user"]["id"] == user_id
    assert response.json()["user"]["display_name"] == "bound-nameless"


def test_the_issuer_is_part_of_the_lookup(client, isolated_db) -> None:
    """A subject bound at one issuer must not resolve at another."""

    _bind(isolated_db, subject="subject-shared", issuer="https://idp.example.com/a")

    response = _post(
        client,
        {
            "issuer": "https://idp.example.com/b",
            "subject": "subject-shared",
            "email_verified": True,
        },
    )

    assert response.status_code == 403
    assert _code(response) == EXTERNAL_IDENTITY_UNBOUND
