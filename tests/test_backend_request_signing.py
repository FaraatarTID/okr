import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from fastapi.testclient import TestClient

from src.utils.crypto_utils import body_digest_hex, canonical_signing_payload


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
    context: dict[str, str] | None = None,
) -> str:
    # The real builder, not a copy of its format: a test that rebuilds the payload by
    # hand agrees with whatever the test author believed, so a slot the server added
    # would go unnoticed here while the server kept enforcing it.
    payload = canonical_signing_payload(
        method=method,
        path=path,
        query=query,
        context=context,
        timestamp=timestamp,
        nonce=nonce,
        body_digest=body_digest_hex(body or b""),
        session_id=_SESSION_ID,
        session_actor=_SESSION_ACTOR,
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
    body = b'{"task_id":7,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-replay-1")

    first = client.post("/v1/timer/start", content=body, headers=headers)
    second = client.post("/v1/timer/start", content=body, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 401
    assert "replay" in str(second.json().get("detail", "")).lower()


def _signed_headers(
    *,
    body: bytes,
    query: str = "",
    nonce: str,
    secret: str = "test-signing-secret",
    context: dict[str, str] | None = None,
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
            context=context,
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


def test_rewriting_the_forwarded_client_ip_invalidates_the_signature(monkeypatch):
    # The forwarded IP keys the per-client rate limit and the login lockout. It used to
    # cross the BFF-to-backend hop unsigned, so a rewrite there changed an enforcement
    # decision without touching the signature.
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(
        body=body,
        nonce="nonce-client-ip-rewritten",
        context={"x-okr-client-ip": "203.0.113.7"},
    )
    headers["X-OKR-Client-IP"] = "198.51.100.9"

    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_dropping_a_signed_context_header_invalidates_the_signature(monkeypatch):
    # Absence is signed too: removing a header must not be a way to escape its slot.
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(
        body=body,
        nonce="nonce-client-ip-dropped",
        context={"x-okr-client-ip": "203.0.113.7"},
    )

    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_adding_an_unsigned_context_header_invalidates_the_signature(monkeypatch):
    # The mirror case: a signature computed without the header does not authorize a
    # request that suddenly carries one.
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-client-ip-added")
    headers["X-OKR-Client-IP"] = "203.0.113.7"

    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_rewriting_the_idempotency_key_invalidates_the_signature(monkeypatch):
    # The idempotency key decides whether a mutation is a retry or a fresh request.
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(
        body=body,
        nonce="nonce-idempotency-rewritten",
        context={"x-okr-idempotency-key": "idem-original"},
    )
    headers["X-OKR-Idempotency-Key"] = "idem-attacker"

    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert "signature" in str(response.json().get("detail", "")).lower()


def test_a_signed_context_header_is_accepted(monkeypatch):
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(
        body=body,
        nonce="nonce-context-accepted",
        context={
            "x-okr-client-ip": "203.0.113.7",
            "x-okr-idempotency-key": "idem-abc-123",
        },
    )
    headers["X-OKR-Client-IP"] = "203.0.113.7"
    headers["X-OKR-Idempotency-Key"] = "idem-abc-123"

    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 200
    assert int(response.json()["task_id"]) == 42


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


# --- The remaining payload slots -------------------------------------------------
#
# An audit found that six of the nine slots the payload folds in had no test that
# mutates *that* slot: method, path, timestamp, body digest, session id, session actor.
# They were enforced, but nothing failed if the backend stopped folding one in, so the
# enforcement was held by inspection rather than by a red test. Each case below signs
# request A and sends request B differing in exactly one slot.
#
# `test_rewriting_the_session_assertions_is_a_signature_failure_not_an_actor_mismatch`
# is deliberately not just "expects 401": the existing session test asserted 401 and
# stayed green when the backend stopped signing `session_actor`, because the later
# actor-mismatch gate produced the same status for a different reason. That is the
# vacuous shape this audit was looking for, so the replacement asserts the detail says
# *signature*.


def _signature_detail(response) -> str:
    return str(response.json().get("detail", ""))


def _signature_refused(response) -> bool:
    return "signature" in _signature_detail(response).lower()


def test_a_body_swapped_after_signing_invalidates_the_signature(monkeypatch):
    """The body digest is the slot a proxy could rewrite to change what is executed."""
    client = _make_client(monkeypatch)
    signed = b'{"task_id":42,"user_id":"alice"}'
    sent = b'{"task_id":43,"user_id":"alice"}'
    headers = _signed_headers(body=signed, nonce="nonce-body-swapped")

    # The positive control. Without it this test passes on the mutation it exists to
    # catch: neutralise the body slot and every signature mismatches, so the tampered
    # request is refused for the wrong reason and the bare 401 assertion stays green.
    # The same request, unmodified, must get through first.
    clean = client.post("/v1/timer/start", content=signed, headers=headers)
    assert clean.status_code == 200, _signature_detail(clean)

    response = client.post("/v1/timer/start", content=sent, headers=headers)

    assert response.status_code == 401
    assert _signature_refused(response)


def test_a_path_changed_after_signing_invalidates_the_signature(monkeypatch):
    """Both paths must exist, or routing answers before signing and proves nothing.

    /v1/timer/start and /v1/timer/stop are both registered, so a 405/404 here would be
    a routing artefact rather than evidence about the payload.
    """
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-path-changed")

    clean = client.post("/v1/timer/start", content=body, headers=headers)
    assert clean.status_code == 200, _signature_detail(clean)

    response = client.post("/v1/timer/stop", content=body, headers=headers)

    assert response.status_code == 401
    assert _signature_refused(response)


def test_a_method_changed_after_signing_invalidates_the_signature(monkeypatch):
    """/v1/state/{key} answers GET and POST, so the method swap reaches the verifier.

    A route that accepts only one method returns 405 before signing runs, which would
    read as a pass without testing the slot. The control here is "past the signature
    gate" rather than 200: the state route runs an admin check after signing, and the
    point of the control is only that the signature was accepted.
    """
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'

    # `_signed_headers` always signs POST with the timer body, so the clean GET must be
    # signed here explicitly — otherwise the control fails for the very mismatch it is
    # meant to establish as meaningful. Distinct nonces keep the control from being
    # confounded by replay state, which is recorded only after the signature check but
    # would still turn a second use of one nonce into an ambiguous result.
    def _get_headers(*, timestamp: str, nonce: str) -> dict[str, str]:
        return {
            "X-OKR-Actor": "alice",
            "X-OKR-Session-Id": _SESSION_ID,
            "X-OKR-Session-Actor": _SESSION_ACTOR,
            "X-OKR-Timestamp": timestamp,
            "X-OKR-Nonce": nonce,
            "X-OKR-Signature": _sign_request(
                secret="test-signing-secret",
                method="GET",
                path="/v1/state/audit-key",
                timestamp=timestamp,
                nonce=nonce,
                body=b"",
            ),
        }

    timestamp = str(int(time.time()))
    # Sign for GET, send GET: any status except a signature refusal means the method was
    # folded into the payload. Under a mutation pinning the method, this becomes a
    # signature refusal and the test fails here rather than passing vacuously below.
    clean = client.get(
        "/v1/state/audit-key",
        headers=_get_headers(timestamp=timestamp, nonce="nonce-method-control"),
    )
    assert not _signature_refused(clean), _signature_detail(clean)

    # Signed as GET, sent as POST: the route exists for both methods, so this reaches
    # the verifier instead of dying as a 405.
    swapped = client.post(
        "/v1/state/audit-key",
        content=body,
        headers=_get_headers(timestamp=timestamp, nonce="nonce-method-swapped"),
    )

    assert swapped.status_code == 401
    assert _signature_refused(swapped)


def test_a_timestamp_rewritten_after_signing_invalidates_the_signature(monkeypatch):
    """The timestamp is what bounds replay, so a rewrite must not be free."""
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-timestamp-rewritten")

    clean = client.post("/v1/timer/start", content=body, headers=headers)
    assert clean.status_code == 200, _signature_detail(clean)

    headers["X-OKR-Timestamp"] = str(int(headers["X-OKR-Timestamp"]) + 1)
    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert _signature_refused(response)


def test_rewriting_the_session_assertions_is_a_signature_failure_not_an_actor_mismatch(
    monkeypatch,
):
    """Distinguishes the signature gate from the actor gate that also answers 401.

    `session_actor` is signed, so rewriting it must fail at the signature. The existing
    test of this behaviour passed with the slot unsigned, because `verify_session` then
    rejected the mismatch with the same 401 — a green test that proved nothing about the
    slot. Asserting the detail names the signature is what makes this one real, and the
    control proves the unmodified request would otherwise have been accepted.
    """
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-session-actor-rewritten")

    clean = client.post("/v1/timer/start", content=body, headers=headers)
    assert clean.status_code == 200, _signature_detail(clean)

    headers["X-OKR-Session-Actor"] = "18"
    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert _signature_refused(response)


def test_rewriting_the_session_id_is_a_signature_failure(monkeypatch):
    """The session id is signed as well as the actor assertion."""
    client = _make_client(monkeypatch)
    body = b'{"task_id":42,"user_id":"alice"}'
    headers = _signed_headers(body=body, nonce="nonce-session-id-rewritten")

    clean = client.post("/v1/timer/start", content=body, headers=headers)
    assert clean.status_code == 200, _signature_detail(clean)

    headers["X-OKR-Session-Id"] = "a-different-session"
    response = client.post("/v1/timer/start", content=body, headers=headers)

    assert response.status_code == 401
    assert _signature_refused(response)


def test_the_session_assertions_are_signed_rather_than_only_compared(monkeypatch):
    """Directly asserts the slot is in the payload, independent of any HTTP path.

    The behavioural tests above can be satisfied by a later gate; this one cannot. It
    fails the moment `canonical_signing_payload` stops taking the session slots, which
    is the specific way the enforcement could be lost without any status code changing.
    """
    from src.utils.crypto_utils import canonical_signing_payload

    common = dict(
        method="POST",
        path="/v1/timer/start",
        timestamp="1700000000",
        nonce="0123456789abcdef",
        body_digest="deadbeef",
    )
    baseline = canonical_signing_payload(**common)
    with_actor = canonical_signing_payload(
        **common, session_id="sid-1", session_actor="1"
    )
    other_actor = canonical_signing_payload(
        **common, session_id="sid-1", session_actor="2"
    )

    assert baseline != with_actor, "session slots are absent from the payload"
    assert with_actor != other_actor, "session_actor is not folded into the payload"
