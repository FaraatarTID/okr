from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class TimerStartRequest(BaseModel):
    """Timer start request.

    ``initiative_id`` is canonical. ``task_id`` remains accepted during the
    Task -> Initiative compatibility window.
    """

    initiative_id: Optional[int] = Field(default=None, gt=0)
    task_id: Optional[int] = Field(
        default=None,
        gt=0,
        deprecated=True,
        description="Deprecated alias for initiative_id.",
    )
    user_id: Optional[str] = None


class TimerStopRequest(BaseModel):
    """Timer stop request (canonical initiative_id, legacy task_id accepted)."""

    initiative_id: Optional[int] = Field(default=None, gt=0)
    task_id: Optional[int] = Field(
        default=None,
        gt=0,
        deprecated=True,
        description="Deprecated alias for initiative_id.",
    )
    summary: Optional[str] = Field(default=None, max_length=5000)
    user_id: Optional[str] = None


class TimerStartResponse(BaseModel):
    work_log_id: int
    initiative_id: Optional[int] = None
    task_id: Optional[int] = Field(
        default=None, deprecated=True, description="Deprecated alias for initiative_id."
    )
    start_time: datetime


class TimerStopResponse(BaseModel):
    work_log_id: Optional[int] = None
    initiative_id: Optional[int] = None
    task_id: Optional[int] = Field(
        default=None, deprecated=True, description="Deprecated alias for initiative_id."
    )
    duration_minutes: int
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    summary: Optional[str] = None


class JobSubmitRequest(BaseModel):
    kind: Literal["pdf.weekly", "ai.generate_json"]
    payload: Dict[str, Any]
    actor_username: Optional[str] = None
    max_attempts: int = Field(default=2, ge=1, le=10)


class JobView(BaseModel):
    id: str
    kind: str
    status: str
    actor_username: Optional[str] = None
    team_id: Optional[int] = None
    attempts: int
    max_attempts: int
    cancel_requested: bool
    idempotency_key: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error_text: Optional[str] = None


class JobCancelResponse(BaseModel):
    id: str
    status: str
    cancel_requested: bool


class AdminAiHealthResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: Optional[str] = None
    provider: Optional[str] = None
    external_ai_allowed: Optional[bool] = None
    configured: Optional[bool] = None
    config_message: Optional[str] = None
    live_probe_enabled: Optional[bool] = None
    probe_ok: Optional[bool] = None
    probe_message: Optional[str] = None
    probe_payload: Optional[Dict[str, Any]] = None


class AdminPdfHealthResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    environment: Optional[str] = None
    platform: Optional[str] = None
    method: Optional[str] = None
    supported_method: Optional[bool] = None
    pdfshift_available: Optional[bool] = None
    playwright_available: Optional[bool] = None
    pdfshift_api_key_configured: Optional[bool] = None
    chromium_executable_detected: Optional[bool] = None
    chromium_executable_path: Optional[str] = None
    managed_cloud_runtime: Optional[bool] = None


class AdminDbRestoreResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    format: Optional[str] = None
    exported_at: Optional[str] = None
    restored_counts: Optional[Dict[str, int]] = None
    unknown_tables: Optional[List[str]] = None


class AdminDbRestoreRequest(BaseModel):
    """Validated envelope for an operator-supplied database backup."""

    model_config = ConfigDict(extra="allow")

    format: str = Field(..., min_length=1)
