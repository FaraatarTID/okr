"""The one place a ``User`` row becomes the authenticated-session projection.

Three routes return ``AuthUserView`` - ``/v1/auth/login``, ``/v1/auth/me`` and the
signed identity exchange - and building it in three places let them drift. A row
with a NULL ``display_name`` (the column is nullable) produced three behaviours:

* login built the projection from the raw serializer, and the NULL failed
  ``AuthUserView`` validation, so the login request returned a server error;
* ``/v1/auth/me`` substituted an empty string, which validates but is refused by
  the BFF's session normalizer, so the account could not keep a session;
* the exchange substituted the username, which is the behaviour that works.

The rule belongs in one place, not in whichever route remembered it: an absent or
blank display name falls back to the username, which is deterministic, unique and
always present. Every caller goes through :func:`build_session_projection`.
"""

from __future__ import annotations

from typing import Any

from backend_app.schemas import AuthUserView
from src.services.app_shell_runtime import serialize_user


class SessionProjectionError(ValueError):
    """The row could not produce a projection; the caller should not mint."""


def build_session_projection(user: Any) -> AuthUserView:
    """Return the session projection for ``user``, normalized in one place."""

    serialized = serialize_user(user)
    if not serialized:
        raise SessionProjectionError("User row could not be serialized.")
    display_name = str(serialized.get("display_name") or "").strip()
    if not display_name:
        username = str(serialized.get("username") or "").strip()
        if not username:
            raise SessionProjectionError("User row has no username to project.")
        serialized["display_name"] = username
    return AuthUserView.model_validate(serialized)
