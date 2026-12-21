from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from backend_app.schema_models.common import (
    NodeType,
    RoleType,
    ExperimentStatusType,
    ExperimentDecisionType,
    ExpectedEffectDirectionType,
)


class AtlasSnapshotRequest(BaseModel):
    cycle_id: int = Field(..., gt=0)
    owner_ids: Optional[List[int]] = Field(default=None, max_length=200)
    include_analysis: bool = False
    actor_username: Optional[str] = None
    include_legacy_mirrors: bool = Field(
        default=True,
        description="Include deprecated task/progress mirrors for legacy clients.",
    )
    known_revision: Optional[str] = Field(
        default=None,
        max_length=128,
        description="Last snapshot revision; unchanged snapshots return a lightweight delta.",
    )


class LeadershipMetricsRequest(BaseModel):
    cycle_id: int = Field(..., gt=0)
    usernames: Optional[List[str]] = Field(default=None, max_length=200)
    actor_username: Optional[str] = None


class AtlasInitiativeSnapshotResponse(BaseModel):
    """Initiative effort and execution data inside an Atlas snapshot.

    ``effort_ratio`` is time spent vs estimate (can exceed 100). The
    deprecated ``progress`` mirror is only sent to legacy callers and never
    means outcome movement.
    """

    model_config = ConfigDict(extra="allow")

    id: int
    title: str = ""
    description: str = ""
    effort_ratio: float = 0
    progress: Optional[float] = Field(
        default=None,
        deprecated=True,
        description="Deprecated effort mirror; omitted for canonical clients.",
    )
    deadline: Optional[datetime] = None
    timer_started_at: Optional[datetime] = None
    status: str = ""
    total_time_spent: int = 0
    estimated_minutes: int = 0
    assignee_id: Optional[int] = None


class AtlasTaskSnapshotResponse(AtlasInitiativeSnapshotResponse):
    """Deprecated compatibility schema for initiative snapshot rows."""


class AtlasKeyResultSnapshotResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: str = ""
    description: str = ""
    progress: float = 0
    ai_overall_score: Optional[float] = None
    ai_deadline_state: Optional[str] = None
    start_value: Optional[float] = None
    target_value: Optional[float] = None
    current_value: Optional[float] = None
    metric_type: Optional[str] = None
    weight: Optional[float] = None
    unit: Optional[str] = None
    ai_analysis: Optional[str] = None
    analysis_updated_at: Optional[datetime] = None
    initiatives: List[AtlasInitiativeSnapshotResponse] = Field(default_factory=list)
    # Deprecated compatibility mirror of initiatives for older clients.
    tasks: List[AtlasTaskSnapshotResponse] = Field(
        default_factory=list,
        deprecated=True,
        description="Deprecated alias for initiatives.",
    )


class AtlasObjectiveSnapshotResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: str = ""
    description: str = ""
    progress: float = 0
    score_mode: Optional[str] = None
    weight: Optional[float] = None
    key_results: List[AtlasKeyResultSnapshotResponse] = Field(default_factory=list)


class AtlasGoalSnapshotResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: str = ""
    description: str = ""
    progress: float = 0
    owner_id: int = 0
    objectives: List[AtlasObjectiveSnapshotResponse] = Field(default_factory=list)


class AtlasSnapshotResponse(BaseModel):
    goals: List[AtlasGoalSnapshotResponse] = Field(default_factory=list)
    users_map: Dict[Union[str, int], str] = Field(default_factory=dict)
    revision: str = Field(
        default="",
        description="Opaque content revision; send it back as known_revision.",
    )
    unchanged: bool = Field(
        default=False,
        description="True when the response is only a lightweight revision acknowledgement.",
    )


class LeadershipMetricsResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    hygiene_pct: Optional[float] = None
    avg_confidence: Optional[float] = None
    at_risk_count: Optional[int] = None
    total_krs: Optional[int] = None
    at_risk: Optional[List[Dict[str, Any]]] = None
    member_progress: Optional[List[Dict[str, Any]]] = None
    member_deadlines: Optional[List[Dict[str, Any]]] = None
    heatmap_data: Optional[List[Dict[str, Any]]] = None


class ReadQueryRequest(BaseModel):
    kind: str = Field(..., min_length=1, max_length=128)
    params: Dict[str, Any] = Field(default_factory=dict)
    actor_username: Optional[str] = None


class ReadQueryKeyResultView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: Optional[str] = None
    progress: Optional[float] = None
    current_value: Optional[float] = None
    target_value: Optional[float] = None
    start_value: Optional[float] = None
    unit: Optional[str] = None
    metric_type: Optional[str] = None
    objective: Optional[Dict[str, Any]] = None


class ReadQueryWeeklyPlanView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    user_id: int
    week_start_date: Optional[datetime] = None
    week_end_date: Optional[datetime] = None
    priority_1: str
    priority_2: Optional[str] = None
    priority_3: Optional[str] = None
    is_active: Optional[bool] = None


class ReadQueryWorkLogView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    initiative_id: Optional[int] = None
    task_id: Optional[int] = Field(
        default=None, deprecated=True, description="Deprecated alias for initiative_id."
    )
    duration_minutes: Optional[float] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    summary: Optional[str] = None
    initiative: Optional[Dict[str, Any]] = None
    task: Optional[Dict[str, Any]] = Field(
        default=None, deprecated=True, description="Deprecated alias for initiative."
    )


class ReadQueryRetroView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    user_id: Optional[int] = None
    cycle_id: Optional[int] = None
    week_start_date: Optional[datetime] = None
    content: Optional[str] = None
    sentiment: Optional[str] = None
    created_at: Optional[datetime] = None


class ReadQueryExperimentView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    key_result_id: int
    cycle_id: int
    created_by: Optional[str] = None
    hypothesis: Optional[str] = None
    change_description: Optional[str] = None
    status: Optional[ExperimentStatusType] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    decision: Optional[ExperimentDecisionType] = None
    decision_rationale: Optional[str] = None
    expected_effect_direction: Optional[ExpectedEffectDirectionType] = None
    expected_effect_size: Optional[float] = None
    created_at: Optional[datetime] = None


class ReadQueryInitiativeView(BaseModel):
    """Initiative row returned by initiative read queries.

    ``effort_ratio`` is a time-based effort measure, not outcome progress.
    """

    model_config = ConfigDict(extra="allow")

    id: int
    key_result_id: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    effort_ratio: Optional[float] = None
    progress: Optional[float] = Field(
        default=None, deprecated=True, description="Deprecated alias for effort_ratio."
    )
    status: Optional[str] = None
    start_date: Optional[datetime] = None
    deadline: Optional[datetime] = None
    created_at: Optional[datetime] = None
    assignee_id: Optional[int] = None
    estimated_minutes: Optional[float] = None
    total_time_spent: Optional[float] = None
    key_result: Optional[Dict[str, Any]] = None


class ReadQueryTaskView(ReadQueryInitiativeView):
    """Deprecated compatibility schema for initiative read rows."""


class ReadQueryCycleView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    title: str
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_active: bool
    owner_manager_id: Optional[int] = None


class ReadQueryUserView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    username: str
    role: RoleType
    display_name: Optional[str] = None
    manager_id: Optional[int] = None
    team_id: Optional[int] = None
    is_active: Optional[bool] = None
    must_change_password: Optional[bool] = None


class ReadQueryTeamView(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: int
    name: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None


class ReadQueryResponse(BaseModel):
    """Typed common sections returned by the discriminator-based read API.

    The endpoint serves several query kinds, so unrelated sections remain
    optional and unknown top-level fields are preserved for compatibility.
    """

    model_config = ConfigDict(extra="allow")

    key_results: Optional[List[ReadQueryKeyResultView]] = None
    weekly_plan: Optional[ReadQueryWeeklyPlanView] = None
    retros: Optional[List[ReadQueryRetroView]] = None
    work_logs: Optional[List[ReadQueryWorkLogView]] = None
    experiments: Optional[List[ReadQueryExperimentView]] = None
    initiatives: Optional[List[ReadQueryInitiativeView]] = None
    # Deprecated compatibility mirror of initiatives.
    tasks: Optional[List[ReadQueryTaskView]] = Field(
        default=None, deprecated=True, description="Deprecated alias for initiatives."
    )
    users: Optional[List[ReadQueryUserView]] = None
    teams: Optional[List[ReadQueryTeamView]] = None
    cycles: Optional[List[ReadQueryCycleView]] = None


class AiAnalyzeNodeRequest(BaseModel):
    node_id: int = Field(..., gt=0)
    node_type: NodeType = "KEY_RESULT"
    actor_username: Optional[str] = None


class AiTeamCoachRequest(BaseModel):
    team_data: Dict[str, Any] = Field(default_factory=dict)
    actor_username: Optional[str] = None


class AiStrategyPulseRequest(BaseModel):
    cycle_id: int = Field(..., gt=0)
    subject_username: Optional[str] = Field(default=None, min_length=1, max_length=128)
    cycle_title: Optional[str] = Field(default=None, max_length=255)
    days: int = Field(default=14, ge=7, le=90)
    actor_username: Optional[str] = None


class AiAnalyzeNodeResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    efficiency_score: Optional[float] = None
    effectiveness_score: Optional[float] = None
    overall_score: Optional[float] = None
    deadline_warnings: Optional[List[str]] = None
    gap_analysis: Optional[str] = None
    quality_assessment: Optional[str] = None
    proposed_initiatives: Optional[List[Union[str, Dict[str, Any]]]] = None
    # Deprecated compatibility name.
    proposed_tasks: Optional[List[Union[str, Dict[str, Any]]]] = Field(
        default=None,
        deprecated=True,
        description="Deprecated alias for proposed_initiatives.",
    )
    summary: Optional[str] = None
    analyzed_at: Optional[str] = None


class AiTeamCoachResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    coaching: Optional[Dict[str, Any]] = None


class AiStrategyPulseResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    subject_username: Optional[str] = None
    cycle_id: Optional[int] = None
    burnout_snapshot: Optional[Dict[str, Any]] = None
    strategy_gaps: Optional[List[Dict[str, Any]]] = None
    predictive_outlook: Optional[Dict[str, Any]] = None
    burnout_risk: Optional[str] = None
    gap_signals: Optional[List[str]] = None
    portfolio_actions: Optional[List[str]] = None
