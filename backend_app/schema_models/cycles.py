from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class CycleCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    start_date: datetime
    end_date: datetime
    is_active: bool = True
    owner_manager_id: Optional[int] = Field(default=None, gt=0)
    actor_username: Optional[str] = None


class CycleUpdateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    start_date: datetime
    end_date: datetime
    is_active: bool
    owner_manager_id: Optional[int] = Field(default=None, gt=0)
    actor_username: Optional[str] = None


class CycleMutationView(BaseModel):
    id: int
    title: str
    start_date: datetime
    end_date: datetime
    is_active: bool
    owner_manager_id: Optional[int] = None


class CycleDeleteResponse(BaseModel):
    id: int
    deleted: bool
