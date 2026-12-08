"""Shared-database security state store.

Split out of `backend_app.security_state`; re-exported from there.
"""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any, Optional

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

from backend_app.config import get_backend_settings
from backend_app.security_state_contracts import (
    SECURITY_STATE_TABLES,
    SecurityStateUnavailableError,
    SessionRegistrationConflictError,
    SessionRegistryStatus,
    _LOGGER,
    _SESSION_CLEANUP_BATCH_SIZE,
    _ensure_sqlite_datetime_adapter,
    _session_datetime,
    _session_datetime_from_text,
    _session_datetime_text,
    _session_record,
    _utc_naive_from_epoch,
    _validate_generic_state_key,
    _validate_session_identity,
)
from src.db_url import is_postgres_url, normalize_database_url, postgres_connect_args


class DatabaseSecurityStateStore:
    """Distributed security state backed by the shared application database."""

    def __init__(
        self, *, database_url: str, cleanup_interval_seconds: int = 60
    ) -> None:
        safe_database_url = normalize_database_url(database_url)
        if not safe_database_url:
            raise SecurityStateUnavailableError(
                "Distributed security state backend requires OKR_DATABASE_URL."
            )
        if safe_database_url.lower().startswith("sqlite"):
            _ensure_sqlite_datetime_adapter()

        settings = get_backend_settings()
        kwargs: dict[str, Any] = {}
        if is_postgres_url(safe_database_url):
            kwargs["connect_args"] = postgres_connect_args()
            if settings.security_state_db_use_null_pool:
                kwargs["poolclass"] = NullPool
            else:
                kwargs["pool_size"] = settings.security_state_db_pool_size
                kwargs["max_overflow"] = settings.security_state_db_max_overflow
                kwargs["pool_timeout"] = settings.security_state_db_pool_timeout
                kwargs["pool_recycle"] = settings.security_state_db_pool_recycle
                kwargs["pool_use_lifo"] = True
        else:
            kwargs["poolclass"] = NullPool

        self._engine = create_engine(
            safe_database_url,
            pool_pre_ping=True,
            **kwargs,
        )
        self._cleanup_interval_seconds = max(1, int(cleanup_interval_seconds))
        self._schema_ready = False
        self._schema_lock = Lock()
        self._cleanup_lock = Lock()
        self._last_cleanup_at = 0.0
        self._session_cleanup_cursor: str | None = None

    def dispose(self) -> None:
        try:
            self._engine.dispose()
        except Exception as exc:  # noqa: BLE001 - best-effort shutdown path; logged at debug, nothing to recover
            _LOGGER.debug("Database security state dispose failed: %s", exc)

    def _session_state_key(self, session_digest: str) -> str:
        _validate_session_identity(session_digest=session_digest)
        return f"session-registry:{session_digest}"

    def _cleanup_expired_sessions(
        self, conn, now_dt: datetime, cursor: str | None
    ) -> str | None:
        lock_clause = (
            " FOR UPDATE SKIP LOCKED" if conn.dialect.name == "postgresql" else ""
        )

        def select_page(after_key: str | None):
            key_clause = " AND state_key > :after_key" if after_key is not None else ""
            parameters = {
                "prefix": "session-registry:%",
                "limit": _SESSION_CLEANUP_BATCH_SIZE,
            }
            if after_key is not None:
                parameters["after_key"] = after_key
            return conn.execute(
                text(
                    "SELECT state_key, state_value FROM backend_distributed_state "  # noqa: S608 - only the module-built key_clause/lock_clause fragments are spliced in; every value is a bound parameter
                    "WHERE state_key LIKE :prefix"
                    f"{key_clause} ORDER BY state_key ASC LIMIT :limit{lock_clause}"
                ),
                parameters,
            ).all()

        rows = select_page(cursor)
        if not rows and cursor is not None:
            # Wrap at the end so retained early keys cannot pin the sweep forever.
            rows = select_page(None)
        if not rows:
            return None
        now_aware = now_dt.replace(tzinfo=timezone.utc)
        for row in rows:
            try:
                record = _session_record(row[1])
                expires_at = _session_datetime_from_text(record["expires_at"])
            except SecurityStateUnavailableError:
                # Preserve malformed data so its direct registry check fails closed.
                continue
            if expires_at < now_aware:
                conn.execute(
                    text(
                        "DELETE FROM backend_distributed_state "
                        "WHERE state_key = :key AND state_value = :value"
                    ),
                    {"key": str(row[0]), "value": row[1]},
                )
        return str(rows[-1][0])

    def _load_session_for_update(self, conn, key: str):
        lock_clause = " FOR UPDATE" if conn.dialect.name == "postgresql" else ""
        return conn.execute(
            text(
                "SELECT state_value FROM backend_distributed_state "  # noqa: S608 - lock_clause is a fixed string chosen from the dialect name; the key is a bound parameter
                f"WHERE state_key = :key{lock_clause}"
            ),
            {"key": key},
        ).first()

    def _write_session_record(self, conn, key: str, record: dict[str, object]) -> None:
        import json

        conn.execute(
            text(
                "UPDATE backend_distributed_state SET state_value = :value, "
                "updated_at = :updated_at WHERE state_key = :key"
            ),
            {
                "key": key,
                "value": json.dumps(record, separators=(",", ":")),
                "updated_at": _utc_naive_from_epoch(time.time()),
            },
        )

    def register_session(
        self, *, session_digest: str, actor_id: str, expires_at: datetime
    ) -> None:
        self._ensure_schema()
        _validate_session_identity(session_digest=session_digest, actor_id=actor_id)
        expiry = _session_datetime_text(expires_at)
        key = self._session_state_key(session_digest)
        import json

        cleanup_now = time.time()
        self._cleanup_if_due(
            now_dt=_utc_naive_from_epoch(cleanup_now), now_ts=cleanup_now
        )

        try:
            with self._engine.begin() as conn:
                row = self._load_session_for_update(conn, key)
                if row is None:
                    now_text = _session_datetime_text(datetime.now(timezone.utc))
                    value = json.dumps(
                        {
                            "actor_id": actor_id,
                            "expires_at": expiry,
                            "status": "active",
                            "created_at": now_text,
                            "revoked_at": None,
                        },
                        separators=(",", ":"),
                    )
                    inserted = conn.execute(
                        text(
                            "INSERT INTO backend_distributed_state "
                            "(state_key, state_value, updated_at) "
                            "VALUES (:key, :value, :updated_at) "
                            "ON CONFLICT(state_key) DO NOTHING"
                        ),
                        {
                            "key": key,
                            "value": value,
                            "updated_at": _utc_naive_from_epoch(time.time()),
                        },
                    )
                    if inserted.rowcount and int(inserted.rowcount) > 0:
                        return
                    row = self._load_session_for_update(conn, key)
                    if row is None:
                        raise SecurityStateUnavailableError(
                            "Session registry registration outcome is inconsistent."
                        )
                record = _session_record(row[0])
                if record["actor_id"] != actor_id or record["expires_at"] != expiry:
                    raise SessionRegistrationConflictError(
                        "Session digest is already registered with different data."
                    )
        except (SecurityStateUnavailableError, SessionRegistrationConflictError):
            raise
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Session registry registration is unavailable."
            ) from exc

    def check_session(
        self, *, session_digest: str, actor_id: str, now: datetime
    ) -> SessionRegistryStatus:
        self._ensure_schema()
        _validate_session_identity(session_digest=session_digest, actor_id=actor_id)
        instant = _session_datetime(now)
        key = self._session_state_key(session_digest)
        instant_ts = instant.timestamp()
        self._cleanup_if_due(
            now_dt=_utc_naive_from_epoch(instant_ts), now_ts=instant_ts
        )
        try:
            with self._engine.begin() as conn:
                row = self._load_session_for_update(conn, key)
                if row is None:
                    return "unknown"
                record = _session_record(row[0])
                if _session_datetime_from_text(record["expires_at"]) < instant:
                    conn.execute(
                        text(
                            "DELETE FROM backend_distributed_state "
                            "WHERE state_key = :key"
                        ),
                        {"key": key},
                    )
                    return "unknown"
                if record["actor_id"] != actor_id:
                    return "unknown"
                return record["status"]  # type: ignore[return-value]
        except SecurityStateUnavailableError:
            raise
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Session registry check is unavailable."
            ) from exc

    def revoke_session(
        self, *, session_digest: str, now: datetime
    ) -> SessionRegistryStatus:
        self._ensure_schema()
        _validate_session_identity(session_digest=session_digest)
        instant = _session_datetime(now)
        key = self._session_state_key(session_digest)
        instant_ts = instant.timestamp()
        self._cleanup_if_due(
            now_dt=_utc_naive_from_epoch(instant_ts), now_ts=instant_ts
        )
        try:
            with self._engine.begin() as conn:
                row = self._load_session_for_update(conn, key)
                if row is None:
                    return "unknown"
                record = _session_record(row[0])
                if _session_datetime_from_text(record["expires_at"]) < instant:
                    conn.execute(
                        text(
                            "DELETE FROM backend_distributed_state "
                            "WHERE state_key = :key"
                        ),
                        {"key": key},
                    )
                    return "unknown"
                if record["status"] != "revoked":
                    record["status"] = "revoked"
                    record["revoked_at"] = _session_datetime_text(instant)
                    self._write_session_record(conn, key, record)
                return "revoked"
        except SecurityStateUnavailableError:
            raise
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Session registry revocation is unavailable."
            ) from exc

    def _ensure_schema(self) -> None:
        """Verify the Alembic-managed tables exist (cached once they do).

        The tables are created by the ``backend_security_state_tables``
        migration; this store never issues DDL. A missing table is an
        operator error (migrations were not applied), reported clearly.
        """
        if self._schema_ready:
            return
        with self._schema_lock:
            if self._schema_ready:
                return
            try:
                with self._engine.connect() as conn:
                    inspector = inspect(conn)
                    missing = [
                        table
                        for table in SECURITY_STATE_TABLES
                        if not inspector.has_table(table)
                    ]
            except SQLAlchemyError as exc:
                raise SecurityStateUnavailableError(
                    "Distributed security state storage is unavailable."
                ) from exc
            if missing:
                _LOGGER.error(
                    "Security state tables missing: %s. Run `alembic upgrade head`.",
                    ", ".join(missing),
                )
                raise SecurityStateUnavailableError(
                    "Distributed security state tables are missing "
                    f"({', '.join(missing)}). Run `alembic upgrade head` "
                    "before starting the backend."
                )
            self._schema_ready = True

    def _cleanup_if_due(self, now_dt: datetime, now_ts: float) -> None:
        if (now_ts - float(self._last_cleanup_at)) < float(
            self._cleanup_interval_seconds
        ):
            return
        with self._cleanup_lock:
            if (now_ts - float(self._last_cleanup_at)) < float(
                self._cleanup_interval_seconds
            ):
                return
            try:
                session_cleanup_cursor = self._session_cleanup_cursor
                with self._engine.begin() as conn:
                    conn.execute(
                        text(
                            "DELETE FROM backend_request_nonce WHERE expires_at < :now_dt"
                        ),
                        {"now_dt": now_dt},
                    )
                    conn.execute(
                        text(
                            "DELETE FROM backend_rate_limit_counter WHERE expires_at < :now_dt"
                        ),
                        {"now_dt": now_dt},
                    )
                    conn.execute(
                        text(
                            "DELETE FROM backend_idempotency_record WHERE expires_at < :now_dt"
                        ),
                        {"now_dt": now_dt},
                    )
                    session_cleanup_cursor = self._cleanup_expired_sessions(
                        conn, now_dt, self._session_cleanup_cursor
                    )
            except SQLAlchemyError as exc:
                raise SecurityStateUnavailableError(
                    "Distributed security state cleanup failed."
                ) from exc
            self._session_cleanup_cursor = session_cleanup_cursor
            self._last_cleanup_at = float(now_ts)

    def register_nonce_once(
        self,
        *,
        nonce: str,
        now_ts: int,
        window_seconds: int,
    ) -> bool:
        self._ensure_schema()
        safe_nonce = str(nonce or "").strip()
        if not safe_nonce:
            return False

        now_dt = _utc_naive_from_epoch(int(now_ts))
        ttl_seconds = max(1, int(window_seconds))
        expires_at = now_dt + timedelta(seconds=ttl_seconds)
        nonce_hash = hashlib.sha256(safe_nonce.encode("utf-8")).hexdigest()
        self._cleanup_if_due(now_dt=now_dt, now_ts=float(now_ts))

        try:
            with self._engine.begin() as conn:
                result = conn.execute(
                    text(
                        """
                        INSERT INTO backend_request_nonce (nonce_hash, created_at, expires_at)
                        VALUES (:nonce_hash, :created_at, :expires_at)
                        ON CONFLICT(nonce_hash) DO NOTHING
                        """
                    ),
                    {
                        "nonce_hash": nonce_hash,
                        "created_at": now_dt,
                        "expires_at": expires_at,
                    },
                )
                return bool(result.rowcount and int(result.rowcount) > 0)
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Distributed nonce replay protection is unavailable."
            ) from exc

    def check_rate_limit(
        self,
        *,
        key: str,
        limit: int,
        window_seconds: int,
        now_ts: Optional[float] = None,
    ) -> bool:
        self._ensure_schema()
        safe_key = str(key or "").strip() or "unknown"
        safe_limit = max(1, int(limit))
        safe_window_seconds = max(1, int(window_seconds))
        now_float = float(now_ts if now_ts is not None else time.time())
        now_dt = _utc_naive_from_epoch(now_float)
        self._cleanup_if_due(now_dt=now_dt, now_ts=now_float)

        bucket_start = int(now_float // safe_window_seconds) * safe_window_seconds
        bucket_key = f"{safe_key}:{bucket_start}"
        bucket_expires = _utc_naive_from_epoch(bucket_start + safe_window_seconds + 1)

        try:
            with self._engine.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO backend_rate_limit_counter (bucket_key, count, expires_at)
                        VALUES (:bucket_key, 0, :expires_at)
                        ON CONFLICT(bucket_key) DO NOTHING
                        """
                    ),
                    {
                        "bucket_key": bucket_key,
                        "expires_at": bucket_expires,
                    },
                )
                result = conn.execute(
                    text(
                        """
                        UPDATE backend_rate_limit_counter
                        SET count = count + 1, expires_at = :expires_at
                        WHERE bucket_key = :bucket_key
                          AND count < :limit
                        """
                    ),
                    {
                        "bucket_key": bucket_key,
                        "limit": safe_limit,
                        "expires_at": bucket_expires,
                    },
                )
                return bool(result.rowcount and int(result.rowcount) > 0)
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Distributed rate limiter storage is unavailable."
            ) from exc

    def get_app_state(self, key: str) -> Optional[str]:
        return self._get_app_state(key, strict=False)

    def get_app_state_strict(self, key: str) -> Optional[str]:
        """Read app state while preserving provider failures for strict callers."""
        return self._get_app_state(key, strict=True)

    def _get_app_state(self, key: str, *, strict: bool) -> Optional[str]:
        _validate_generic_state_key(key)
        self._ensure_schema()
        try:
            with self._engine.connect() as conn:
                row = conn.execute(
                    text(
                        "SELECT state_value FROM backend_distributed_state WHERE state_key = :key"
                    ),
                    {"key": key},
                ).first()
                return str(row[0]) if row else None
        except SQLAlchemyError as exc:
            _LOGGER.debug("Failed to get distributed app state '%s': %s", key, exc)
            if strict:
                raise SecurityStateUnavailableError(
                    "Distributed application state is unavailable."
                ) from exc
            return None

    def set_app_state(self, key: str, value: str) -> None:
        _validate_generic_state_key(key)
        self._ensure_schema()
        now_dt = _utc_naive_from_epoch(time.time())
        try:
            with self._engine.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO backend_distributed_state (state_key, state_value, updated_at)
                        VALUES (:key, :value, :updated_at)
                        ON CONFLICT(state_key) DO UPDATE SET
                            state_value = EXCLUDED.state_value,
                            updated_at = EXCLUDED.updated_at
                        """
                    ),
                    {"key": key, "value": value, "updated_at": now_dt},
                )
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                f"Failed to set distributed app state '{key}'."
            ) from exc

    def reserve_idempotency_key(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        payload_hash: str,
        ttl_seconds: int,
    ) -> bool:
        self._ensure_schema()
        now_dt = _utc_naive_from_epoch(time.time())
        expires_at = now_dt + timedelta(seconds=max(1, int(ttl_seconds)))
        try:
            with self._engine.begin() as conn:
                result = conn.execute(
                    text(
                        """
                        INSERT INTO backend_idempotency_record
                            (scope, actor, idempotency_key, payload_hash, response_json, created_at, expires_at)
                        VALUES
                            (:scope, :actor, :key, :payload_hash, NULL, :now_dt, :expires_at)
                        ON CONFLICT (scope, actor, idempotency_key) DO NOTHING
                        """
                    ),
                    {
                        "scope": scope,
                        "actor": actor,
                        "key": key,
                        "payload_hash": payload_hash,
                        "now_dt": now_dt,
                        "expires_at": expires_at,
                    },
                )
                return bool(result.rowcount and int(result.rowcount) > 0)
        except SQLAlchemyError as exc:
            raise SecurityStateUnavailableError(
                "Distributed idempotency reservation is unavailable."
            ) from exc

    def load_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
    ) -> Optional[dict]:
        self._ensure_schema()
        try:
            with self._engine.connect() as conn:
                row = conn.execute(
                    text(
                        "SELECT payload_hash, response_json FROM backend_idempotency_record "
                        "WHERE scope = :scope AND actor = :actor AND idempotency_key = :key"
                    ),
                    {"scope": scope, "actor": actor, "key": key},
                ).first()
                if row is None:
                    return None
                result: dict = {"payload_hash": str(row[0])}
                if row[1] is not None:
                    import json as _json

                    try:
                        result["response"] = _json.loads(row[1])
                    except ValueError:
                        result["response"] = None
                else:
                    result["response"] = None
                return result
        except SQLAlchemyError as exc:
            _LOGGER.debug("Failed to load idempotent response: %s", exc)
            return None

    def store_idempotent_response(
        self,
        *,
        scope: str,
        actor: str,
        key: str,
        response_json: str,
    ) -> None:
        self._ensure_schema()
        try:
            with self._engine.begin() as conn:
                conn.execute(
                    text(
                        "UPDATE backend_idempotency_record SET response_json = :response "
                        "WHERE scope = :scope AND actor = :actor AND idempotency_key = :key"
                    ),
                    {
                        "scope": scope,
                        "actor": actor,
                        "key": key,
                        "response": response_json,
                    },
                )
        except SQLAlchemyError as exc:
            _LOGGER.debug("Failed to store idempotent response: %s", exc)
