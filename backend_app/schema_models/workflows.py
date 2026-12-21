from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class WeeklyPlanCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    start_date: datetime
    end_date: datetime
    p1: str = Field(..., min_length=1, max_length=1000)
    p2: Optional[str] = Field(default=None, max_length=1000)
    p3: Optional[str] = Field(default=None, max_length=1000)
    actor_username: Optional[str] = None


class WeeklyPlanMutationView(BaseModel):
    id: int
    user_id: int
    week_start_date: datetime
    week_end_date: datetime
    priority_1: str
    priority_2: Optional[str] = None
    priority_3: Optional[str] = None
    created_at: Optional[datetime] = None
    is_active: bool


class AlignmentCreateRequest(BaseModel):
    parent_id: int = Field(..., gt=0)
    child_id: int = Field(..., gt=0)
    alignment_type: str = Field(default="SUPPORTS", min_length=1, max_length=64)
    actor_username: Optional[str] = None


class AlignmentMutationView(BaseModel):
    id: int
    parent_id: int
    child_id: int
    alignment_type: str
    created_at: Optional[datetime] = None
    created_by: Optional[str] = None


class AlignmentDeleteResponse(BaseModel):
    id: int
    deleted: bool


class ObjectiveAlignmentLinkCreateRequest(BaseModel):
    objective_id: int = Field(..., gt=0)
    linked_entity_type: Literal["goal", "key_result"]
    linked_entity_id: int = Field(..., gt=0)
    direction: Literal["parent", "child"]
    actor_username: Optional[str] = None


class ObjectiveAlignmentLinkMutationView(BaseModel):
    id: int
    objective_id: int
    linked_entity_type: str
    linked_entity_id: int
    direction: str
    created_at: Optional[datetime] = None
    created_by: Optional[str] = None


class ObjectiveAlignmentLinkDeleteResponse(BaseModel):
    id: int
    deleted: bool


class WorkLogDeleteResponse(BaseModel):
    id: int
    deleted: bool
