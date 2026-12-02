"""The one fail-closed gate for tests that promise PostgreSQL coverage.

Two rules live here, both learned the hard way (P0-5):

1. Read ``OKR_TEST_POSTGRES_URL``, never ``OKR_DATABASE_URL``: ``tests/conftest.py``
   overwrites the latter with ``sqlite:///:memory:`` at import, so reading it can
   never find a database and the suite looks configured while testing nothing.
2. When ``OKR_REQUIRE_TEST_POSTGRES_URL`` is truthy, an absent or non-PostgreSQL
   DSN fails instead of skipping. A permanently skipped test that leaves CI green
   is the defect P0-5 records, so the lane that promises coverage must break.

The gate's own fail-closed behaviour is pinned by
``tests/test_identity_binding_audit_postgres.py::test_the_postgres_gate_fails_closed``.
"""

from __future__ import annotations

import os

import pytest

DSN_ENV = "OKR_TEST_POSTGRES_URL"
REQUIRE_DSN_ENV = "OKR_REQUIRE_TEST_POSTGRES_URL"

_TRUTHY = {"1", "true", "yes", "on"}


def _requires_postgres() -> bool:
    return (os.getenv(REQUIRE_DSN_ENV) or "").strip().lower() in _TRUTHY


def require_postgres_url(purpose: str) -> str:
    """Return the PostgreSQL DSN, or skip unless this lane promises coverage."""
    value = (os.getenv(DSN_ENV) or "").strip()
    if value.lower().startswith("postgresql+psycopg://"):
        return value
    if _requires_postgres():
        raise RuntimeError(
            f"{DSN_ENV} must be set to a postgresql+psycopg:// DSN when "
            f"{REQUIRE_DSN_ENV}=true; {purpose} cannot skip."
        )
    pytest.skip(f"{DSN_ENV} must be a postgresql+psycopg:// DSN for {purpose}.")
    # pytest.skip always raises; this line only satisfies the type checker.
    raise AssertionError("unreachable")
