"""Authentication seams for the API transport."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, Request


async def require_authenticated_principal(request: Request) -> dict[str, str]:
    """Return the principal established by authentication middleware."""
    principal: Any = getattr(request.state, "authenticated_principal", None)
    if (
        not isinstance(principal, dict)
        or not str(principal.get("username") or "").strip()
    ):
        raise HTTPException(
            status_code=401, detail="Authenticated principal is required."
        )
    return principal
