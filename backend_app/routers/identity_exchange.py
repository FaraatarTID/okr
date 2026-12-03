"""Private signed service operation: verified claims in, a bound account out.

This is the backend half of the OIDC exchange. The BFF verifies the ID token
(D1), then asks this route which local account the verified ``(issuer, subject)``
pair belongs to, and only then mints a session for that account. Splitting it
this way keeps the subject resolution, the ``email_verified`` gate and the
binding lookup on the server that owns the user table, behind a signature the
browser cannot forge.

The route is deliberately narrow, following ``/v1/internal/session-registry``:

* fixed purpose - one pair to one account, never a directory lookup;
* no write path - it cannot create, activate, link or unlink an account, so a
  failed exchange leaves nothing behind and no JIT provisioning is possible;
* refusals carry a stable code and nothing else - no subject, no email, no
  account name, because a refusal that echoes the input is a directory oracle;
* it is reachable only when service-token enforcement, request signing and both
  secrets are configured; otherwise the dependency returns 503 rather than
  falling open.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend_app.internal_service_auth import require_internal_service_access
from backend_app.schemas import (
    AuthUserView,
    InternalIdentityExchangeRequest,
    InternalIdentityExchangeResponse,
)
from src.database import get_session_context
from src.saas.identity_binding import IdentityBindingError, resolve_bound_user
from src.saas.identity_contract import IdentityClaimError, require_verified_email_claim
from src.services.app_shell_runtime import serialize_user

router = APIRouter(prefix="/v1/internal/identity", tags=["internal"])


def _refuse(code: str) -> HTTPException:
    """A machine-readable refusal that carries no claim, email or account detail."""

    return HTTPException(status_code=403, detail={"code": code})


@router.post(
    "/exchange",
    response_model=InternalIdentityExchangeResponse,
    description=(
        "Private service operation; requires service-token and request-signature "
        "headers. Resolves a verified (issuer, subject) pair to the bound local "
        "account and never provisions one."
    ),
)
async def exchange_internal_identity(
    payload: InternalIdentityExchangeRequest,
    _access: None = Depends(require_internal_service_access),
) -> InternalIdentityExchangeResponse:
    # The gate runs before any database work, so a refused claim never touches the
    # user table and the refusal cannot be confused with "no such account".
    try:
        require_verified_email_claim(
            payload.email_verified,
            present="email_verified" in payload.model_fields_set,
        )
    except IdentityClaimError as exc:
        raise _refuse(exc.code) from exc

    with get_session_context() as session:
        try:
            user = resolve_bound_user(
                session, issuer=payload.issuer, subject=payload.subject
            )
        except IdentityBindingError as exc:
            raise _refuse(exc.code) from exc
        if user.id is None:  # pragma: no cover - persisted rows always have an id
            raise _refuse("EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT")
        # The same projection ``/v1/auth/me`` returns, taken from the row this
        # session already holds: role and token_version come from the database, so
        # a token cannot assert its own privilege, and there is no second lookup
        # for the account to change between.
        serialized = serialize_user(user)
        if not serialized:  # pragma: no cover - a bound row always serializes
            raise _refuse("EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT")
        # ``display_name`` is nullable on the row while ``AuthUserView`` requires a
        # string, and the BFF refuses to mint a session without one. Falling back to
        # the username keeps a real bound account able to log in; refusing would
        # deny an account that exists over a cosmetic column. The password-login
        # path shares the nullable column but not this fallback, which is recorded
        # in docs/identity-binding.md rather than changed from here.
        if not serialized.get("display_name"):
            serialized["display_name"] = serialized.get("username") or ""
        return InternalIdentityExchangeResponse(
            user=AuthUserView.model_validate(serialized)
        )
