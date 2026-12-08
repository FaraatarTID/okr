"""Types, validation, and shared helpers for backend security state.

Split out of `backend_app.security_state` so the store implementations and the
store-resolution logic can share these definitions without importing each other.
Everything here is re-exported from `backend_app.security_state`.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from threading import Lock
from typing import Literal, Optional, Protocol

_LOGGER = logging.getLogger(__name__)
_SQLITE_ADAPTER_REGISTERED = False
_SQLITE_ADAPTER_LOCK = Lock()
_SESSION_CLEANUP_BATCH_SIZE = 100

# Created and owned by the `backend_security_state_tables` Alembic migration.
SECURITY_STATE_TABLES = (
    "backend_request_nonce",
    "backend_rate_limit_counter",
    "backend_distributed_state",
    "backend_idempotency_record",
)


class SecurityStateUnavailableError(RuntimeError):
    """Raised when security state backend is unavailable in fail-closed mode."""


SessionRegistryStatus = Literal["active", "revoked", "unknown"]


class SessionRegistrationConflictError(RuntimeError):
    """Raised when one session digest is registered with conflicting data."""


class ReservedSecurityStateKeyError(ValueError):
    """Raised when generic application state addresses internal registry data."""


def is_session_registry_state_key(key: str) -> bool:
    return str(key).startswith("session-registry:")


def _validate_generic_state_key(key: str) -> None:
    if is_session_registry_state_key(key):
        raise ReservedSecurityStateKeyError(
            "The session-registry state namespace is reserved."
        )


def _session_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Session timestamps must include a timezone.")
    return value.astimezone(timezone.utc)


def _session_datetime_text(value: datetime) -> str:
    return _session_datetime(value).isoformat(timespec="microseconds")


def _session_datetime_from_text(value: object) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Session timestamp is missing.")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Session timestamp has no timezone.")
    return parsed.astimezone(timezone.utc)


def _session_record(value: object) -> dict[str, object]:
    import json

    try:
        record = json.loads(str(value))
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("actor_id"), str)
            or not str(record.get("actor_id")).strip()
            or record.get("status") not in {"active", "revoked"}
        ):
            raise ValueError("Session record fields are invalid.")
        _session_datetime_from_text(record.get("expires_at"))
        return record
    except Exception as exc:
        raise SecurityStateUnavailableError(
            "Session registry record is malformed."
        ) from exc


def _validate_session_identity(
    *, session_digest: str, actor_id: str | None = None
) -> None:
    digest = str(session_digest or "")
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise ValueError("Session digest must be a lowercase SHA-256 hex digest.")
    if actor_id is not None and not str(actor_id).strip():
        raise ValueError("Session actor ID must not be empty.")


class SecurityStateStore(Protocol):
    def register_session(
        self, *, session_digest: str, actor_id: str, expires_at: datetime
    ) -> None: ...

    def check_session(
        self, *, session_digest: str, actor_id: str, now: datetime
    ) -> SessionRegistryStatus: ...

    def revoke_session(
        self, *, session_digest: str, now: datetime
    ) -> SessionRegistryStatus: ...

    def register_nonce_once(
        self,
        *,
        nonce: str,
        now_ts: int,
        window_seconds: int,
    ) -> bool:
        """Return True if nonce is newly registered, False if replayed."""

    def check_rate_limit(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        now_ts: Optional[float] = None,
    ) -> bool:
        """Return True if request is allowed, False if limit exceeded."""

    def get_app_state(self, key: str) -> Optional[str]:
        """Retrieve a distributed state value by key."""

    def set_app_state(self, key: str, value: str) -> None:
        """Set a distributed state value by key."""

    def reserve_idempotency_key(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        payload_hash: str,
        ttl_seconds: int,
    ) -> bool:
        """Atomically reserve an idempotency key. Returns True if newly reserved."""

    def load_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
    ) -> Optional[dict]:
        """Load an existing idempotency record (payload_hash + response)."""

    def store_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        response_json: str,
    ) -> None:
        """Store the response payload for a reserved idempotency key."""


def _utc_naive_from_epoch(epoch_seconds: float | int) -> datetime:
    return datetime.fromtimestamp(float(epoch_seconds), tz=timezone.utc).replace(
        tzinfo=None
    )


def _ensure_sqlite_datetime_adapter() -> None:
    """Register explicit sqlite datetime adapter to avoid deprecated default adapter."""
    global _SQLITE_ADAPTER_REGISTERED
    if _SQLITE_ADAPTER_REGISTERED:
        return
    with _SQLITE_ADAPTER_LOCK:
        if _SQLITE_ADAPTER_REGISTERED:
            return
        sqlite3.register_adapter(datetime, lambda value: value.isoformat(" "))
        _SQLITE_ADAPTER_REGISTERED = True
