# ruff: noqa: E402
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator

from backend_app.path_setup import ensure_shared_src_on_path

ensure_shared_src_on_path()

from src.domain.password_policy import validate_password_policy

from backend_app.schema_models.common import RoleType


class InternalSessionRegisterRequest(BaseModel):
    session_id: str = Field(..., min_length=16, max_length=512)
    actor_id: int = Field(..., gt=0)
    expires_at: datetime


class InternalSessionRevokeRequest(BaseModel):
    session_id: str = Field(..., min_length=16, max_length=512)


class InternalSessionRegistryResponse(BaseModel):
    status: Literal["registered", "revoked"]


class InternalIdentityExchangeRequest(BaseModel):
    """Verified claims relayed over the signed BFF hop.

    ``email_verified`` is deliberately not typed ``bool``: a ``bool`` field would
    coerce ``"true"`` and ``1`` into ``True`` and destroy the distinction the
    exchange gate exists to enforce. Only a literal JSON ``true`` is accepted; the
    refusal code says which of absent, non-boolean and false it was.
    """

    issuer: str = Field(..., min_length=1, max_length=512)
    subject: str = Field(..., min_length=1, max_length=512)
    email_verified: Union[bool, str, int, None] = Field(
        default=None,
        description=(
            "The verified email_verified claim exactly as observed in the ID token. "
            "Only a literal boolean true is accepted."
        ),
    )


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=8, max_length=512)
    role: RoleType = "member"
    display_name: Optional[str] = Field(default=None, max_length=256)
    manager_id: Optional[int] = Field(default=None, gt=0)
    team_id: Optional[int] = Field(default=None, gt=0)
    must_change_password: bool = False
    actor_username: Optional[str] = None

    @field_validator("password")
    @classmethod
    def _validate_password_policy(cls, value: str) -> str:
        validate_password_policy(value, field_name="Password")
        return value


class UserUpdateRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=256)
    role: Optional[RoleType] = None
    manager_id: Optional[int] = Field(default=None, gt=0)
    team_id: Optional[int] = Field(default=None, gt=0)
    is_active: Optional[bool] = None
    actor_username: Optional[str] = None


class UserPasswordResetRequest(BaseModel):
    new_password: str = Field(..., min_length=8, max_length=512)
    require_change: bool = False
    actor_username: Optional[str] = None

    @field_validator("new_password")
    @classmethod
    def _validate_new_password_policy(cls, value: str) -> str:
        validate_password_policy(value, field_name="New password")
        return value


class UserMutationView(BaseModel):
    id: int
    username: str
    display_name: Optional[str] = None
    role: RoleType
    manager_id: Optional[int] = None
    team_id: Optional[int] = None
    is_active: bool
    must_change_password: bool


class UserPasswordResetResponse(BaseModel):
    user_id: int
    reset: bool


class TeamCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    actor_username: Optional[str] = None


class TeamUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    actor_username: Optional[str] = None


class TeamMutationView(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class TeamDeleteResponse(BaseModel):
    id: int
    deleted: bool


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=512)


class AuthUserView(BaseModel):
    id: int
    username: str
    display_name: str
    role: RoleType
    team_id: Optional[int] = None
    manager_id: Optional[int] = None
    must_change_password: bool
    token_version: Optional[int] = None


class AuthLoginResponse(BaseModel):
    success: bool
    user: Optional[AuthUserView] = None
    error_code: Optional[str] = None
    detail: Optional[str] = None
    retry_after_seconds: Optional[int] = None
    lock_scope: Optional[Literal["user", "ip", "both"]] = None


class AuthSessionResponse(AuthUserView):
    pass


class InternalIdentityExchangeResponse(BaseModel):
    """The bound account, in the same shape ``/v1/auth/me`` returns.

    Reusing ``AuthUserView`` is deliberate: the BFF feeds this straight into its
    session mint, so there is no second lookup, no parallel projection, and no
    window in which the account could change between resolution and mint. ``role``
    and ``token_version`` are the database row's values - never the ID token's - so
    an identity provider cannot assert its own privilege. The projection appears
    only on success; refusals still carry a bare code.
    """

    user: AuthUserView


class AuthPasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=512)
    new_password: str = Field(..., min_length=8, max_length=512)

    @field_validator("new_password")
    @classmethod
    def _validate_new_password_policy(cls, value: str) -> str:
        validate_password_policy(value, field_name="New password")
        return value


class AuthPasswordChangeResponse(BaseModel):
    updated: bool
