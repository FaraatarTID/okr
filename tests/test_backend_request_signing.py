import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from src.utils.crypto_utils import canonical_query_string


_SESSION_ID = "request-signing-test-session"
_SESSION_ACTOR = "1"


def _sign_request(
    *,
    secret: str,
    method: str,
    path: str,
    timestamp: str,
    nonce: str,
    body: bytes,
    query: str = "",
) -> str:
    body_digest = hashlib.sha256(body or b"").hexdigest()
    payload = "\n".join(
        [
            str(method).upper(),
            path,
            f"query:{canonical_query_string(query).encode().hex()}",
            timestamp,
            nonce,
            body_digest,
            f"session_id:{_SESSION_ID.encode().hex()}",
            f"session_actor:{_SESSION_ACTOR.encode().hex()}",
        ]
    )
    return hmac.new(
        secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _make_client(monkeypatch):
    import backend_app.main as backend_main
    import backend_app.security as backend_security
    import backend_app.security_state as security_state

    monkeypatch.setenv("OKR_ENV", "development")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "false")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "true")
    monkeypatch.setenv("OKR_BACKEND_SIGNING_SECRET", "test-signing-secret")
    monkeypatch.setenv("OKR_BACKEND_SECURITY_STATE_BACKEND", "memory")
    monkeypatch.setattr(backend_main, "init_database", lambda: None)
    backend_security._reset_security_state_for_tests()
    security_state.register_session(
        session_digest=hashlib.sha256(_SESSION_ID.encode()).hexdigest(),
        actor_id=_SESSION_ACTOR,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )

    monkeypatch.setattr(
        backend_main,
        "start_timer",
        lambda task_id, actor: SimpleNamespace(
            id=1,
            task_id=task_id,
            start_time=datetime.now(timezone.utc).replace(tzinfo=None),
        ),
    )
    monkeypatch.setattr(
        backend_security,
        "_resolve_current_actor_scope",
        lambda actor, token_version: {
            "actor_id": 1,
            "actor_username": actor,
            "role": "member",
        },
    )
    client = TestClient(backend_main.app)
    client.headers.update({"x-okr-token-version": "1"})
    return client


def test_signed_request_is_accepted(monkeypatch):
    client = _make_client(monkeypatch)
    secret = "test-signing-secret"

    payload = {"task_id": 42, "user_id": "alice"}
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    timestamp = str(int(time.time()))
    nonce = "nonce-a1"
    signature = _sign_request(
        secret=secret,
        method="POST",
        path="/v1/timer/start",
        timestamp=timestamp,
        nonce=nonce,
        body=body,
    )

    response = client.post(
        "/v1/timer/start",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-OKR-Actor": "alice",
            "X-OKR-Session-Id": _SESSION_ID,
            "X-OKR-Session-Actor": _SESSION_ACTOR,
            "X-OKR-Timestamp": timestamp,
            "X-OKR-Nonce": nonce,
            "X-OKR-Signature": signature,
        },
    )
    assert response.status_code == 200
    assert int(response.json()["task_id"]) == 42


def test_replay_nonce_is_rejected(monkeypatch):
    client = _make_client(monkeypatch)
    secret = "test-signing-secret"

    payload = {"task_id": 7, "user_id": "alice"}
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    timestamp = str(int(time.time()))
    nonce = "nonce-replay-1"
    signature = _sign_request(
        secret=secret,
        method="POST",
        path="/v1/timer/start",
        timestamp=timestamp,
        nonce=nonce,
        body=body,
    )
    headers = {
        "Content-Type": "application/json",
        "X-OKR-Actor": "alice",
        "X-OKR-Session-Id": _SESSION_ID,
        "X-OKR-Session-Actor": _SESSION_ACTOR,
        "X-OKR-Timestamp": timestamp,
        "X-OKR-Nonce": nonce,
        "X-OKR-Signature": signature,
    }

    first = client.post("/v1/timer/start", content=body, headers=headers)
    second = client.post("/v1/timer/start", content=body, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 401
    assert "replay" in str(second.json().get("detail", "")).lower()


def _signed_headers(
    *, body: bytes, query: str = "", nonce: str, secret: str = "test-signing-secret"
) -> dict[str, str]:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-OKR-Actor": "alice",
        "X-OKR-Session-Id": _SESSION_ID,
        "X-OKR-Session-Actor": _SESSION_ACTOR,
        "X-OKR-Timestamp": timestamp,
        "X-OKR-Nonce": nonce,
        "X-OKR-Signature": _sign_request(
            secret=secret,
            method="POST",
            path="/v1/timer/start",
            timestamp=timestamp,
            nonce=nonce,
            body=body,
            query=query,
        ),
    }


def test_changing_the_query_string_invalidates_the_signature(monkeypatch):
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, query="?limit=10", nonce="nonce-query-changed")

    response = client.post("/v1/timer/start?limit=999", content=body, headers=headers)

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_a_signature_that_ignores_the_query_does_not_authorize_one(monkeypatch):
    # The reported gap: a path-only signature used to cover a request that carried
    # filters, so anything between the BFF and the backend could rewrite them.
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, query="", nonce="nonce-query-absent")

    response = client.post(
        "/v1/timer/start?scope=everything&limit=999", content=body, headers=headers
    )

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_reordered_query_parameters_keep_the_signature_valid(monkeypatch):
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(
        body=body, query="?limit=10&status=queued", nonce="nonce-query-reordered"
    )

    response = client.post(
        "/v1/timer/start?status=queued&limit=10", content=body, headers=headers
    )

    assert response.status_code == 200


def test_missing_signature_headers_are_rejected(monkeypatch):
    client = _make_client(monkeypatch)

    response = client.post(
        "/v1/timer/start",
        json={"task_id": 12, "user_id": "alice"},
        headers={"X-OKR-Actor": "alice"},
    )
    assert response.status_code == 401


def test_production_requires_distributed_security_state_backend(monkeypatch):
    import backend_app.main as backend_main
    import backend_app.security as backend_security

    monkeypatch.setenv("OKR_ENV", "production")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_TOKEN", "true")
    monkeypatch.setenv("OKR_BACKEND_SERVICE_TOKEN", "prod-valid-token-123456789012")
    monkeypatch.setenv("OKR_BACKEND_ENFORCE_REQUEST_SIGNING", "true")
    secret = "test-signing-secret-long-enough-for-production"
    monkeypatch.setenv("OKR_BACKEND_SIGNING_SECRET", secret)
    monkeypatch.setenv("OKR_BACKEND_SECURITY_STATE_BACKEND", "memory")
    monkeypatch.setenv(
        "OKR_DATABASE_URL",
        "postgresql+psycopg://user:pass@db.example.com:5432/postgres",
    )
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(backend_main, "init_database", lambda: None)
    backend_security._reset_security_state_for_tests()

    client = TestClient(backend_main.app, raise_server_exceptions=False)

    payload = {"task_id": 9, "user_id": "alice"}
    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    timestamp = str(int(time.time()))
    nonce = "nonce-prod-db-required"
    signature = _sign_request(
        secret=secret,
        method="POST",
        path="/v1/timer/start",
        timestamp=timestamp,
        nonce=nonce,
        body=body,
    )

    response = client.post(
        "/v1/timer/start",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-OKR-Service-Token": "prod-valid-token-123456789012",
            "X-OKR-Actor": "alice",
            "X-OKR-Session-Id": _SESSION_ID,
            "X-OKR-Session-Actor": _SESSION_ACTOR,
            "X-OKR-Timestamp": timestamp,
            "X-OKR-Nonce": nonce,
            "X-OKR-Signature": signature,
        },
    )
    assert response.status_code == 500
