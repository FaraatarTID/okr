from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from backend_app.schema_models.common import NodeType


class GoalCreateRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=5000)
    cycle_id: Optional[int] = Field(default=None, gt=0)
    strategy_tags: Optional[Union[str, List[str]]] = None
    actor_username: Optional[str] = None


class ObjectiveCreateRequest(BaseModel):
    goal_id: int = Field(..., gt=0)
    title: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=5000)
    weight: Optional[float] = Field(default=None, ge=0)
    actor_username: Optional[str] = None


class KeyResultCreateRequest(BaseModel):
    objective_id: int = Field(..., gt=0)
    title: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=5000)
    target_value: float = 100.0
    unit: str = Field(default="%", max_length=32)
    initiative_tags: Optional[Union[str, List[str]]] = None
    weight: Optional[float] = Field(default=None, ge=0)
    actor_username: Optional[str] = None


class InitiativeCreateRequest(BaseModel):
    """Create deliberate change work that serves one Key Result.

    Initiatives may have estimates, ownership, a timer and work logs. They do
    not carry outcome progress; effort is tracked separately.
    """

    key_result_id: int = Field(..., gt=0)
    title: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=5000)
    estimated_minutes: int = Field(default=0, ge=0, le=100000)
    start_date: Optional[datetime] = None
    deadline: Optional[datetime] = None
    assignee_id: Optional[int] = Field(default=None, gt=0)
    actor_username: Optional[str] = None


class TaskCreateRequest(InitiativeCreateRequest):
    """Deprecated compatibility schema for ``/v1/nodes/task``."""


class NodeUpdateRequest(BaseModel):
    updates: Dict[str, Any] = Field(default_factory=dict)
    actor_username: Optional[str] = None


class NodeMutationView(BaseModel):
    id: int
    node_type: NodeType
    title: str
    description: Optional[str] = None
    """Deprecated compatibility mirror of effort_ratio for initiatives.

    Outcome progress for goals/objectives/key results. For initiatives this
    legacy field mirrors effort_ratio for compatibility; new clients should
    read effort_ratio.
    """

    progress: Optional[int] = Field(
        default=None,
        deprecated=True,
        description="Deprecated alias for effort_ratio on initiatives.",
    )
    effort_ratio: Optional[int] = None
    owner_id: Optional[int] = None
    updated_at: Optional[datetime] = None


class NodeDeleteResponse(BaseModel):
    id: int
    node_type: NodeType
    deleted: bool


class GoalUpdateRequest(BaseModel):
    """Typed validation schema for Goal update payloads."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    progress: Optional[int] = Field(default=None, ge=0, le=100)
    cycle_id: Optional[int] = Field(default=None, gt=0)
    strategy_tags: Optional[Union[str, List[str]]] = None
    is_expanded: Optional[bool] = None
    deadline: Optional[Union[datetime, int, str]] = None


class ObjectiveUpdateRequest(BaseModel):
    """Typed validation schema for Objective update payloads."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    progress: Optional[int] = Field(default=None, ge=0, le=100)
    score_mode: Optional[str] = Field(default=None, max_length=32)
    weight: Optional[float] = Field(default=None, ge=0)
    is_expanded: Optional[bool] = None
    deadline: Optional[Union[datetime, int, str]] = None
    state: Optional[str] = Field(default=None, max_length=32)
    final_reflection: Optional[str] = Field(default=None, max_length=5000)


class KeyResultUpdateRequest(BaseModel):
    """Typed validation schema for Key Result update payloads."""

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    progress: Optional[int] = Field(default=None, ge=0, le=100)
    start_value: Optional[float] = None
    target_value: Optional[float] = None
    current_value: Optional[float] = None
    metric_type: Optional[str] = Field(default=None, max_length=32)
    unit: Optional[str] = Field(default=None, max_length=32)
    weight: Optional[float] = Field(default=None, ge=0)
    initiative_tags: Optional[Union[str, List[str]]] = None
    ai_analysis: Optional[Union[str, Dict[str, Any]]] = None
    is_expanded: Optional[bool] = None
    deadline: Optional[Union[datetime, int, str]] = None
    state: Optional[str] = Field(default=None, max_length=32)
    final_reflection: Optional[str] = Field(default=None, max_length=5000)


class InitiativeUpdateRequest(BaseModel):
    """Typed validation schema for Initiative updates.

    ``effort_ratio`` is time spent versus estimate and may exceed 100.
    ``progress`` is accepted only as a deprecated alias for that effort field.
    """

    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    effort_ratio: Optional[int] = Field(default=None, ge=0)
    progress: Optional[int] = Field(
        default=None,
        ge=0,
        deprecated=True,
        description="Deprecated alias for effort_ratio.",
    )
    status: Optional[str] = Field(default=None, max_length=32)
    estimated_minutes: Optional[int] = Field(default=None, ge=0, le=100000)
    start_date: Optional[Union[datetime, int, str]] = None
    deadline: Optional[Union[datetime, int, str]] = None
    assignee_id: Optional[int] = Field(default=None, gt=0)
    is_expanded: Optional[bool] = None


class TaskUpdateRequest(InitiativeUpdateRequest):
    """Deprecated compatibility schema for Task node updates."""
