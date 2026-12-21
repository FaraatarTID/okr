from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from backend_app.schema_models.common import (
    VariationType,
    ExperimentStatusType,
    ExperimentDecisionType,
    ExpectedEffectDirectionType,
)


class CheckInCreateRequest(BaseModel):
    kr_id: int = Field(..., gt=0)
    value: float = Field(..., ge=-1000000, le=1000000)
    confidence: int = Field(..., ge=0, le=10)
    comment: str = Field(default="", max_length=2000)
    variation_type: VariationType
    special_cause_note: Optional[str] = Field(default=None, max_length=1000)
    experiment_id: Optional[int] = Field(default=None, gt=0)
    actor_username: Optional[str] = None


class CheckInMutationView(BaseModel):
    id: int
    key_result_id: int
    value: float
    confidence_score: int
    comment: Optional[str] = None
    variation_type: Optional[VariationType] = None
    special_cause_note: Optional[str] = None
    experiment_id: Optional[int] = None
    created_at: Optional[datetime] = None


class ExperimentCreateRequest(BaseModel):
    key_result_id: int = Field(..., gt=0)
    cycle_id: int = Field(..., gt=0)
    hypothesis: str = Field(..., min_length=1, max_length=5000)
    change_description: str = Field(..., min_length=1, max_length=5000)
    start_at: Optional[datetime] = None
    expected_effect_direction: Optional[ExpectedEffectDirectionType] = None
    expected_effect_size: Optional[float] = None
    actor_username: Optional[str] = None


class ExperimentUpdateFields(BaseModel):
    """Typed validation schema for Experiment update payloads."""

    model_config = ConfigDict(extra="forbid")

    hypothesis: Optional[str] = Field(default=None, min_length=1, max_length=5000)
    change_description: Optional[str] = Field(
        default=None, min_length=1, max_length=5000
    )
    start_at: Optional[Union[datetime, int, str]] = None
    end_at: Optional[Union[datetime, int, str]] = None
    status: Optional[str] = Field(default=None, max_length=32)
    decision: Optional[str] = Field(default=None, max_length=32)
    decision_rationale: Optional[str] = Field(default=None, max_length=4000)
    expected_effect_direction: Optional[str] = Field(default=None, max_length=32)
    expected_effect_size: Optional[float] = None


class ExperimentUpdateRequest(BaseModel):
    """Request wrapper for experiment updates (validates inner dict with ExperimentUpdateFields)."""

    updates: Dict[str, Any] = Field(default_factory=dict)
    actor_username: Optional[str] = None


class ExperimentCloseRequest(BaseModel):
    decision: ExperimentDecisionType
    rationale: str = Field(default="", max_length=4000)
    actor_username: Optional[str] = None


class ExperimentMutationView(BaseModel):
    id: int
    key_result_id: int
    cycle_id: int
    created_by: str
    hypothesis: str
    change_description: str
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    status: ExperimentStatusType
    decision: Optional[ExperimentDecisionType] = None
    decision_rationale: Optional[str] = None
    expected_effect_direction: Optional[ExpectedEffectDirectionType] = None
    expected_effect_size: Optional[float] = None
    created_at: Optional[datetime] = None


class RetrospectiveCreateRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    cycle_id: Optional[int] = Field(default=None, gt=0)
    week_start_date: datetime
    content: str = Field(..., min_length=1, max_length=10000)
    sentiment: Optional[str] = Field(default=None, max_length=128)
    actor_username: Optional[str] = None


class RetrospectiveMutationView(BaseModel):
    id: int
    user_id: int
    cycle_id: Optional[int] = None
    week_start_date: datetime
    content: str
    sentiment: Optional[str] = None
    created_at: Optional[datetime] = None


class RetroExperimentOutcomeUpsertRequest(BaseModel):
    experiment_id: int = Field(..., gt=0)
    decision: ExperimentDecisionType
    rationale: Optional[str] = Field(default=None, max_length=4000)
    actor_username: Optional[str] = None


class RetroExperimentOutcomeView(BaseModel):
    id: int
    retrospective_id: int
    experiment_id: int
    decision: ExperimentDecisionType
    rationale: Optional[str] = None
    created_at: Optional[datetime] = None
