"""Process-local security state store.

Split out of `backend_app.security_state`; re-exported from there.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from threading import Lock
from typing import Optional

from backend_app.security_state_contracts import (
    SessionRegistrationConflictError,
    SessionRegistryStatus,
    _session_datetime,
    _session_datetime_from_text,
    _session_datetime_text,
    _validate_generic_state_key,
    _validate_session_identity,
)


class InMemorySecurityStateStore:
    """Process-local fallback for non-production environments."""

    def __init__(self) -> None:
        self._nonce_seen: dict[str, int] = {}
        self._rate_events: dict[str, deque[float]] = defaultdict(deque)
        self._idem_records: dict[str, dict] = {}
        self._app_state: dict[str, str] = {}
        self._sessions: dict[str, dict[str, object]] = {}
        self._lock = Lock()

    def clear(self) -> None:
        with self._lock:
            self._nonce_seen.clear()
            self._rate_events.clear()
            self._idem_records.clear()
            self._sessions.clear()

    def register_session(
        self, *, session_digest: str, actor_id: str, expires_at: datetime
    ) -> None:
        _validate_session_identity(session_digest=session_digest, actor_id=actor_id)
        expiry = _session_datetime_text(expires_at)
        with self._lock:
            record = self._sessions.get(session_digest)
            if record is not None:
                if record["actor_id"] != actor_id or record["expires_at"] != expiry:
                    raise SessionRegistrationConflictError(
                        "Session digest is already registered with different data."
                    )
                return
            self._sessions[session_digest] = {
                "actor_id": actor_id,
                "expires_at": expiry,
                "status": "active",
                "created_at": _session_datetime_text(datetime.now(timezone.utc)),
                "revoked_at": None,
            }

    def check_session(
        self, *, session_digest: str, actor_id: str, now: datetime
    ) -> SessionRegistryStatus:
        _validate_session_identity(session_digest=session_digest, actor_id=actor_id)
        instant = _session_datetime(now)
        with self._lock:
            record = self._sessions.get(session_digest)
            if record is None:
                return "unknown"
            if _session_datetime_from_text(record["expires_at"]) < instant:
                del self._sessions[session_digest]
                return "unknown"
            if record["actor_id"] != actor_id:
                return "unknown"
            return record["status"]  # type: ignore[return-value]

    def revoke_session(
        self, *, session_digest: str, now: datetime
    ) -> SessionRegistryStatus:
        _validate_session_identity(session_digest=session_digest)
        instant = _session_datetime(now)
        with self._lock:
            record = self._sessions.get(session_digest)
            if record is None:
                return "unknown"
            if _session_datetime_from_text(record["expires_at"]) < instant:
                del self._sessions[session_digest]
                return "unknown"
            if record["status"] != "revoked":
                record["status"] = "revoked"
                record["revoked_at"] = _session_datetime_text(instant)
            return "revoked"

    def register_nonce_once(
        self,
        *,
        nonce: str,
        now_ts: int,
        window_seconds: int,
    ) -> bool:
        safe_nonce = str(nonce or "").strip()
        if not safe_nonce:
            return False
        cutoff = int(now_ts) - max(1, int(window_seconds))

        with self._lock:
            stale = [
                key
                for key, seen_at in self._nonce_seen.items()
                if int(seen_at) < cutoff
            ]
            for key in stale:
                self._nonce_seen.pop(key, None)

            seen_at = self._nonce_seen.get(safe_nonce)
            if seen_at is not None and int(seen_at) >= cutoff:
                return False
            self._nonce_seen[safe_nonce] = int(now_ts)
            return True

    def check_rate_limit(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        now_ts: Optional[float] = None,
    ) -> bool:
        now = float(now_ts if now_ts is not None else time.time())
        cutoff = now - float(max(1, int(window_seconds)))
        safe_limit = max(1, int(limit))
        safe_key = str(key or "").strip() or "unknown"

        with self._lock:
            q = self._rate_events[safe_key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= safe_limit:
                return False
            q.append(now)
            return True

    def get_app_state(self, key: str) -> Optional[str]:
        _validate_generic_state_key(key)
        with self._lock:
            return self._app_state.get(key)

    def set_app_state(self, key: str, value: str) -> None:
        _validate_generic_state_key(key)
        with self._lock:
            self._app_state[key] = str(value)

    def _idem_full_key(self, scope: str, actor: str, key: str) -> str:
        return f"{scope}:{actor}:{key}"

    def reserve_idempotency_key(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        payload_hash: str,
        ttl_seconds: int,
    ) -> bool:
        full_key = self._idem_full_key(scope, actor, key)
        now = time.time()
        with self._lock:
            existing = self._idem_records.get(full_key)
            if existing is not None:
                if float(existing.get("expires_at", 0)) > now:
                    return False
            self._idem_records[full_key] = {
                "payload_hash": payload_hash,
                "response": None,
                "created_at": now,
                "expires_at": now + max(1, int(ttl_seconds)),
            }
            return True

    def load_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
    ) -> Optional[dict]:
        full_key = self._idem_full_key(scope, actor, key)
        with self._lock:
            record = self._idem_records.get(full_key)
            if record is None:
                return None
            result = dict(record)
            resp = result.get("response")
            if isinstance(resp, str):
                try:
                    import json as _json

                    result["response"] = _json.loads(resp)
                except ValueError:
                    # Not JSON: keep the stored string; the caller only replays dict responses.
                    pass
            return result

    def store_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        response_json: str,
    ) -> None:
        full_key = self._idem_full_key(scope, actor, key)
        with self._lock:
            record = self._idem_records.get(full_key)
            if record is not None:
                record["response"] = response_json
