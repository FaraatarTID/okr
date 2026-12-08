"""Shared backend security state (nonce replay + rate limits).

This module is the public entry point. The store implementations live in
`security_state_memory` and `security_state_database`, and their shared types live
in `security_state_contracts`; the names below are re-exported so existing imports
keep working.
"""

from __future__ import annotations

import os
from datetime import datetime
from threading import Lock
from typing import Optional

from backend_app.config import BackendSettings, get_backend_settings
from backend_app.security_state_contracts import (  # noqa: F401
    SECURITY_STATE_TABLES,
    ReservedSecurityStateKeyError,
    SecurityStateStore,
    SecurityStateUnavailableError,
    SessionRegistrationConflictError,
    SessionRegistryStatus,
    _session_datetime,
    _session_datetime_from_text,
    _session_datetime_text,
    _session_record,
    _validate_generic_state_key,
    _validate_session_identity,
    is_session_registry_state_key,
)
from backend_app.security_state_database import DatabaseSecurityStateStore
from backend_app.security_state_memory import InMemorySecurityStateStore

_PRODUCTION_ENV_NAMES = {"prod", "production"}
_memory_store = InMemorySecurityStateStore()
_store_lock = Lock()
_cached_store: SecurityStateStore | None = None
_cached_signature: tuple[str, str, int, str] | None = None


def _resolve_database_url() -> str:
    return str(os.getenv("OKR_DATABASE_URL") or os.getenv("DATABASE_URL") or "").strip()


def _is_production(settings: BackendSettings) -> bool:
    return str(settings.runtime_env or "").strip().lower() in _PRODUCTION_ENV_NAMES


def _store_signature(settings: BackendSettings) -> tuple[str, str, int, str]:
    return (
        str(settings.runtime_env or "").strip().lower(),
        str(settings.security_state_backend or "").strip().lower(),
        int(settings.security_state_cleanup_seconds),
        _resolve_database_url(),
    )


def _build_store(settings: BackendSettings) -> SecurityStateStore:
    backend = str(settings.security_state_backend or "memory").strip().lower()
    if backend == "memory":
        return _memory_store

    try:
        return DatabaseSecurityStateStore(
            database_url=_resolve_database_url(),
            cleanup_interval_seconds=int(settings.security_state_cleanup_seconds),
        )
    except SecurityStateUnavailableError:
        if not _is_production(settings):
            return _memory_store
        raise


def _get_store() -> SecurityStateStore:
    global _cached_store, _cached_signature

    settings = get_backend_settings()
    signature = _store_signature(settings)
    with _store_lock:
        if _cached_store is not None and _cached_signature == signature:
            return _cached_store
        if isinstance(_cached_store, DatabaseSecurityStateStore):
            _cached_store.dispose()
        _cached_store = _build_store(settings)
        _cached_signature = signature
        return _cached_store


def _fallback_to_memory_store() -> InMemorySecurityStateStore:
    global _cached_store, _cached_signature
    with _store_lock:
        if isinstance(_cached_store, DatabaseSecurityStateStore):
            _cached_store.dispose()
        _cached_store = _memory_store
        _cached_signature = None
        return _memory_store


def register_nonce_once(
    *,
    nonce: str,
    now_ts: int,
    window_seconds: int,
) -> bool:
    settings = get_backend_settings()
    try:
        store = _get_store()
        return store.register_nonce_once(
            nonce=nonce,
            now_ts=now_ts,
            window_seconds=window_seconds,
        )
    except SecurityStateUnavailableError:
        if _is_production(settings):
            raise
        store = _fallback_to_memory_store()
        return store.register_nonce_once(
            nonce=nonce,
            now_ts=now_ts,
            window_seconds=window_seconds,
        )


def check_rate_limit_window(
    *,
    key: str,
    limit: int,
    window_seconds: int,
) -> bool:
    settings = get_backend_settings()
    try:
        store = _get_store()
        return store.check_rate_limit(
            key=key,
            limit=limit,
            window_seconds=window_seconds,
        )
    except SecurityStateUnavailableError:
        if _is_production(settings):
            raise
        store = _fallback_to_memory_store()
        return store.check_rate_limit(
            key=key,
            limit=limit,
            window_seconds=window_seconds,
        )


def get_app_state(key: str) -> Optional[str]:
    """Retrieve shared application state across all cluster nodes."""
    _validate_generic_state_key(key)
    try:
        return _get_store().get_app_state(key)
    except SecurityStateUnavailableError:
        return _fallback_to_memory_store().get_app_state(key)


def _shared_app_state_store() -> SecurityStateStore:
    """Return the configured provider only, rejecting dev-mode factory fallback."""
    settings = get_backend_settings()
    backend = str(settings.security_state_backend or "memory").strip().lower()
    store = _get_store()
    expected_type = {
        "memory": InMemorySecurityStateStore,
        "database": DatabaseSecurityStateStore,
    }.get(backend)
    if expected_type is None or not isinstance(store, expected_type):
        raise SecurityStateUnavailableError(
            "Configured shared application state provider is unavailable."
        )
    return store


def get_shared_app_state(key: str) -> Optional[str]:
    """Read shared state without falling back to process-local memory."""
    _validate_generic_state_key(key)
    store = _shared_app_state_store()
    if isinstance(store, DatabaseSecurityStateStore):
        return store.get_app_state_strict(key)
    return store.get_app_state(key)


def _session_store() -> SecurityStateStore:
    settings = get_backend_settings()
    backend = str(settings.security_state_backend or "memory").strip().lower()
    store = _get_store()
    if backend == "database" and not isinstance(store, DatabaseSecurityStateStore):
        raise SecurityStateUnavailableError(
            "Configured database session registry is unavailable."
        )
    return store


def register_session(
    *, session_digest: str, actor_id: str, expires_at: datetime
) -> None:
    """Atomically register a session using the configured security-state provider."""
    _session_store().register_session(
        session_digest=session_digest,
        actor_id=actor_id,
        expires_at=expires_at,
    )


def check_session(
    *, session_digest: str, actor_id: str, now: datetime
) -> SessionRegistryStatus:
    """Return registry state; provider failures propagate as unavailable errors."""
    return _session_store().check_session(
        session_digest=session_digest,
        actor_id=actor_id,
        now=now,
    )


def revoke_session(*, session_digest: str, now: datetime) -> SessionRegistryStatus:
    """Atomically revoke a session using the configured security-state provider."""
    return _session_store().revoke_session(session_digest=session_digest, now=now)


def set_app_state(key: str, value: str) -> None:
    """Update shared application state across all cluster nodes."""
    _validate_generic_state_key(key)
    try:
        _get_store().set_app_state(key, value)
    except SecurityStateUnavailableError:
        settings = get_backend_settings()
        if _is_production(settings):
            raise
        _fallback_to_memory_store().set_app_state(key, value)


def set_shared_app_state(key: str, value: str) -> None:
    """Write shared state using only the explicitly configured provider."""
    _validate_generic_state_key(key)
    _shared_app_state_store().set_app_state(key, value)


def reserve_idempotency_key(
    *,
    scope: str,
    actor: str,
    key: str,
    payload_hash: str,
    ttl_seconds: int = 86400,
) -> bool:
    """Atomically reserve an idempotency key. Returns True if newly reserved."""
    settings = get_backend_settings()
    try:
        return _get_store().reserve_idempotency_key(
            scope=scope,
            actor=actor,
            key=key,
            payload_hash=payload_hash,
            ttl_seconds=ttl_seconds,
        )
    except SecurityStateUnavailableError:
        if _is_production(settings):
            raise
        return _fallback_to_memory_store().reserve_idempotency_key(
            scope=scope,
            actor=actor,
            key=key,
            payload_hash=payload_hash,
            ttl_seconds=ttl_seconds,
        )


def load_idempotent_response(
    *,
    scope: str,
    actor: str,
    key: str,
) -> Optional[dict]:
    """Load an existing idempotency record."""
    try:
        return _get_store().load_idempotent_response(scope=scope, actor=actor, key=key)
    except SecurityStateUnavailableError:
        return _fallback_to_memory_store().load_idempotent_response(
            scope=scope,
            actor=actor,
            key=key,
        )


def store_idempotent_response(
    *,
    scope: str,
    actor: str,
    key: str,
    response_json: str,
) -> None:
    """Store the response payload for a reserved idempotency key."""
    try:
        _get_store().store_idempotent_response(
            scope=scope,
            actor=actor,
            key=key,
            response_json=response_json,
        )
    except SecurityStateUnavailableError:
        settings = get_backend_settings()
        if _is_production(settings):
            raise
        _fallback_to_memory_store().store_idempotent_response(
            scope=scope,
            actor=actor,
            key=key,
            response_json=response_json,
        )


def reset_security_state_for_tests() -> None:
    global _cached_store, _cached_signature
    with _store_lock:
        if isinstance(_cached_store, DatabaseSecurityStateStore):
            _cached_store.dispose()
        _cached_store = None
        _cached_signature = None
    _memory_store.clear()
