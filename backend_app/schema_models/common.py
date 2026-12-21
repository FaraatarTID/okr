"""Shared literal type aliases for backend API schemas."""

from __future__ import annotations

from typing import Literal


NodeType = Literal["GOAL", "OBJECTIVE", "KEY_RESULT", "INITIATIVE", "TASK"]
RoleType = Literal["admin", "manager", "member"]
VariationType = Literal["COMMON_CAUSE", "SPECIAL_CAUSE"]
ExperimentStatusType = Literal["PLANNED", "RUNNING", "DECIDED"]
ExperimentDecisionType = Literal["ADOPT", "REVERT", "ITERATE", "UNKNOWN"]
ExpectedEffectDirectionType = Literal["UP", "DOWN"]
