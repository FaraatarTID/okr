"""Real session-registry setup for actor-bound TestClient fixtures."""

from datetime import datetime, timezone
import hashlib


def registered_test_session_headers(
    *, actor_id: int = 1, session_id: str | None = None
) -> dict[str, str]:
    """Return one real registered session binding without bypassing backend auth.

    A caller that needs a genuinely new session after an account change passes a
    distinct ``session_id``; the default keeps the original deterministic binding.
    """
    from backend_app.security_state import register_session

    resolved_session_id = (
        session_id or f"test-session-registry-actor-binding-{actor_id:08d}"
    )
    register_session(
        session_digest=hashlib.sha256(resolved_session_id.encode("ascii")).hexdigest(),
        actor_id=str(actor_id),
        expires_at=datetime(2099, 1, 1, tzinfo=timezone.utc),
    )
    return {
        "X-OKR-Session-Id": resolved_session_id,
        "X-OKR-Session-Actor": str(actor_id),
    }


def attach_registered_test_session(client, *, actor_id: int = 1) -> None:
    """Attach a registered actor session to a client default header set."""
    client.headers.update(registered_test_session_headers(actor_id=actor_id))
