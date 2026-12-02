"""Resolve a verified external identity to a local account (D8).

The identity provider decides *who* the caller is; this module decides *which*
local account that subject owns. The mapping is explicit data stored on
``user.(issuer, external_subject)``. It is never inferred from an email
address, a username, or a directory lookup, because those are exactly the
shortcuts that let one person assume another person's account:

* an email mutates and can be recycled by the provider, so it is not an
  identity key, and ``username`` happening to equal an email is a coincidence
  the original design mistook for a contract;
* nothing is provisioned just in time. A subject that has not been bound
  explicitly is refused, so an IdP misconfiguration cannot silently create or
  claim an account.

Every refusal raises :class:`IdentityBindingError` carrying a stable ``code``.
Codes name the refusal only; they never repeat the subject or the address, so
they are safe to log and to assert on in tests.
"""

from __future__ import annotations

from typing import Any, NoReturn

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from src.audit import audit_log
from src.models import User

# Binding refusals (verified identity -> local account).
EXTERNAL_IDENTITY_UNBOUND = "EXTERNAL_IDENTITY_UNBOUND"
EXTERNAL_IDENTITY_INACTIVE = "EXTERNAL_IDENTITY_INACTIVE"
EXTERNAL_IDENTITY_INCOMPLETE = "EXTERNAL_IDENTITY_INCOMPLETE"
EXTERNAL_IDENTITY_ALREADY_BOUND = "EXTERNAL_IDENTITY_ALREADY_BOUND"
EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT = "EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT"

# Mint refusals (the claim gate that runs before a session is issued).
SESSION_MINT_EMAIL_VERIFICATION_MISSING = "SESSION_MINT_EMAIL_VERIFICATION_MISSING"
SESSION_MINT_EMAIL_VERIFICATION_INVALID = "SESSION_MINT_EMAIL_VERIFICATION_INVALID"
SESSION_MINT_EMAIL_NOT_VERIFIED = "SESSION_MINT_EMAIL_NOT_VERIFIED"


class IdentityBindingError(Exception):
    """A verified identity that must not become a session.

    ``code`` is stable and safe to log: it names the refusal, never the subject
    or the address.
    """

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _required(value: str | None, field: str) -> str:
    key = (value or "").strip()
    if not key:
        raise IdentityBindingError(
            EXTERNAL_IDENTITY_INCOMPLETE,
            f"the verified identity has no {field}",
        )
    return key


def _require_verified_email(value: Any) -> None:
    """Require a literal boolean ``true``.

    ``None`` (claim absent), a non-boolean such as ``"true"`` or ``1``, and an
    explicit ``false`` are three different failures, so they get three codes.
    """

    if value is None:
        raise IdentityBindingError(
            SESSION_MINT_EMAIL_VERIFICATION_MISSING,
            "the ID token carries no email_verified claim",
        )
    if not isinstance(value, bool):
        raise IdentityBindingError(
            SESSION_MINT_EMAIL_VERIFICATION_INVALID,
            "the email_verified claim is not a boolean",
        )
    if value is not True:
        raise IdentityBindingError(
            SESSION_MINT_EMAIL_NOT_VERIFIED,
            "the email_verified claim is false",
        )


def resolve_bound_user(
    session: Session,
    *,
    issuer: str | None,
    subject: str | None,
) -> User:
    """Return the account bound to ``(issuer, subject)`` or refuse.

    The lookup is an exact match on both halves of the pair. Matching on the
    subject alone would let two providers hand out the same subject string and
    land on one account.
    """

    issuer_key = _required(issuer, "issuer")
    subject_key = _required(subject, "subject")

    statement = select(User).where(
        User.issuer == issuer_key,
        User.external_subject == subject_key,
    )
    user = session.exec(statement).first()
    if user is None:
        raise IdentityBindingError(
            EXTERNAL_IDENTITY_UNBOUND,
            "no account is bound to this subject",
        )
    if not user.is_active:
        raise IdentityBindingError(
            EXTERNAL_IDENTITY_INACTIVE,
            "the account bound to this subject is inactive",
        )
    return user


def resolve_verified_identity(
    session: Session,
    *,
    issuer: str | None,
    subject: str | None,
    email_verified: Any,
) -> User:
    """Turn verified IdP claims into a local account, or mint nothing.

    This is the single server-side entry point for the OIDC path: the claim
    gate runs first, then the binding lookup. Both are fail-closed, and neither
    writes anything, so a refused caller leaves no partial account behind.
    """

    _require_verified_email(email_verified)
    return resolve_bound_user(session, issuer=issuer, subject=subject)


def _refuse_operator_action(
    action: str,
    code: str,
    detail: str,
    *,
    actor: str | None,
    issuer: str | None,
    subject: str | None,
    user_id: int,
    cause: BaseException | None = None,
) -> NoReturn:
    """Record a refused operator action, then raise.

    A refused bind changes no state but is still security-relevant: someone tried
    to attach an external identity to an account, and the shape of the attempt
    (duplicate, unknown account, incomplete pair) is what an investigation needs.
    The refusal is audited with ``result=failure`` rather than disappearing into
    an exception the caller might swallow.
    """

    audit_log(
        action,
        "user",
        actor=actor,
        details={
            "issuer": issuer,
            "subject": subject,
            "success": False,
            "code": code,
        },
        target_type="user",
        target_id=user_id,
    )
    raise IdentityBindingError(code, detail) from cause


def bind_external_identity(
    session: Session,
    *,
    user_id: int,
    issuer: str | None,
    subject: str | None,
    actor: str | None = None,
) -> User:
    """Bind an existing account to a verified subject.

    Deliberately an operator action rather than something the login path can
    trigger: provisioning stays out of band until a real IdP has been verified
    against production. The operator is recorded, because a binding grants an
    external identity access to a real account.

    This function and :func:`unbind_external_identity` are the only writers of
    ``user.issuer`` and ``user.external_subject``. Any future writer (JIT
    provisioning, an admin route) must inherit the blank-half validation below:
    the partial index cannot reject ``(NULL, 'sub')``, because Postgres treats
    NULLs as distinct.
    """

    try:
        issuer_key = _required(issuer, "issuer")
        subject_key = _required(subject, "subject")
    except IdentityBindingError as error:
        _refuse_operator_action(
            "external_identity.bind",
            error.code,
            str(error),
            actor=actor,
            issuer=issuer,
            subject=subject,
            user_id=user_id,
            cause=error,
        )

    user = session.get(User, user_id)
    if user is None:
        _refuse_operator_action(
            "external_identity.bind",
            EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT,
            "no account exists for the requested id",
            actor=actor,
            issuer=issuer_key,
            subject=subject_key,
            user_id=user_id,
        )
    if user.external_subject is not None or user.issuer is not None:
        _refuse_operator_action(
            "external_identity.bind",
            EXTERNAL_IDENTITY_ALREADY_BOUND,
            "the account already has an external identity",
            actor=actor,
            issuer=issuer_key,
            subject=subject_key,
            user_id=user_id,
        )

    already_bound = session.exec(
        select(User.id).where(
            User.issuer == issuer_key,
            User.external_subject == subject_key,
        )
    ).first()
    if already_bound is not None:
        _refuse_operator_action(
            "external_identity.bind",
            EXTERNAL_IDENTITY_ALREADY_BOUND,
            "another account is already bound to this subject",
            actor=actor,
            issuer=issuer_key,
            subject=subject_key,
            user_id=user_id,
        )

    user.issuer = issuer_key
    user.external_subject = subject_key
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:  # concurrent bind of the same subject
        session.rollback()
        _refuse_operator_action(
            "external_identity.bind",
            EXTERNAL_IDENTITY_ALREADY_BOUND,
            "another account is already bound to this subject",
            actor=actor,
            issuer=issuer_key,
            subject=subject_key,
            user_id=user_id,
            cause=error,
        )

    audit_log(
        "external_identity.bind",
        "user",
        actor=actor,
        details={"issuer": issuer_key, "subject": subject_key, "success": True},
        target_type="user",
        target_id=user.id,
    )
    return user


def unbind_external_identity(
    session: Session, *, user_id: int, actor: str | None = None
) -> User:
    """Remove a binding, returning the account to its password-only state."""

    user = session.get(User, user_id)
    if user is None:
        _refuse_operator_action(
            "external_identity.unbind",
            EXTERNAL_IDENTITY_UNKNOWN_ACCOUNT,
            "no account exists for the requested id",
            actor=actor,
            issuer=None,
            subject=None,
            user_id=user_id,
        )
    previous_issuer = user.issuer
    previous_subject = user.external_subject
    user.issuer = None
    user.external_subject = None
    session.add(user)
    session.flush()

    audit_log(
        "external_identity.unbind",
        "user",
        actor=actor,
        details={
            "issuer": previous_issuer,
            "subject": previous_subject,
            "success": True,
        },
        target_type="user",
        target_id=user.id,
    )
    return user
