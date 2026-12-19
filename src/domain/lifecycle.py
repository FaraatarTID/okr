"""
Domain logic for OKR lifecycle states (Draft, Active, Grading, Archived).
"""

from typing import List, Set, Dict
from src.models import InitiativeStatus, LifecycleState, TaskStatus

# Allowed transitions for a state machine approach
ALLOWED_TRANSITIONS: Dict[LifecycleState, Set[LifecycleState]] = {
    LifecycleState.DRAFT: {LifecycleState.ACTIVE},
    LifecycleState.ACTIVE: {LifecycleState.GRADING, LifecycleState.DRAFT},
    LifecycleState.GRADING: {LifecycleState.ARCHIVED, LifecycleState.ACTIVE},
    LifecycleState.ARCHIVED: {LifecycleState.ACTIVE},  # Allow recovery if needed
}

# Allowed execution transitions for InitiativeStatus.
ALLOWED_INITIATIVE_TRANSITIONS: Dict[InitiativeStatus, Set[InitiativeStatus]] = {
    InitiativeStatus.TODO: {InitiativeStatus.IN_PROGRESS, InitiativeStatus.BLOCKED},
    InitiativeStatus.IN_PROGRESS: {
        InitiativeStatus.DONE,
        InitiativeStatus.BLOCKED,
        InitiativeStatus.TODO,
    },
    InitiativeStatus.DONE: {InitiativeStatus.TODO},  # Allow reopening
    InitiativeStatus.BLOCKED: {
        InitiativeStatus.TODO,
        InitiativeStatus.IN_PROGRESS,
    },
}

# Deprecated compatibility alias for ALLOWED_INITIATIVE_TRANSITIONS.
ALLOWED_TASK_TRANSITIONS = ALLOWED_INITIATIVE_TRANSITIONS


def validate_transition(
    current_state: LifecycleState, next_state: LifecycleState
) -> bool:
    """Check if a transition between states is allowed."""
    if current_state == next_state:
        return True
    return next_state in ALLOWED_TRANSITIONS.get(current_state, set())


def validate_initiative_transition(
    current_status: InitiativeStatus, next_status: InitiativeStatus
) -> bool:
    """Check whether an initiative execution status transition is allowed."""
    if current_status == next_status:
        return True
    return next_status in ALLOWED_INITIATIVE_TRANSITIONS.get(current_status, set())


def validate_task_transition(
    current_status: InitiativeStatus, next_status: InitiativeStatus
) -> bool:
    """Deprecated compatibility alias for validate_initiative_transition."""
    return validate_initiative_transition(current_status, next_status)


def get_allowed_transitions(current_state: LifecycleState) -> List[LifecycleState]:
    """Return a list of states that can be transitioned to from the current state."""
    return list(ALLOWED_TRANSITIONS.get(current_state, set()))


def get_state_color(state: LifecycleState) -> str:
    """Return a color hex for the state UI."""
    colors = {
        LifecycleState.DRAFT: "#9E9E9E",  # Gray
        LifecycleState.ACTIVE: "#2196F3",  # Blue
        LifecycleState.GRADING: "#FF9800",  # Orange
        LifecycleState.ARCHIVED: "#607D8B",  # Blue Grey
    }
    return colors.get(state, "#000000")


STATE_HINTS: Dict[LifecycleState, str] = {
    LifecycleState.DRAFT: "Drafting phase. Objective is not yet being tracked for progress.",
    LifecycleState.ACTIVE: "Active phase. Progress and scoring are currently tracked.",
    LifecycleState.GRADING: "Quarterly review. Reflection and final scoring adjustment time.",
    LifecycleState.ARCHIVED: "Closed. Read-only historical record.",
}

STATE_ICONS: Dict[LifecycleState, str] = {
    LifecycleState.DRAFT: "📝",
    LifecycleState.ACTIVE: "🚀",
    LifecycleState.GRADING: "⚖️",
    LifecycleState.ARCHIVED: "📁",
}


def cascade_state_change(objective_state: LifecycleState) -> LifecycleState:
    """Determine the child KR state based on the parent Objective state."""
    # Simple mapping: KRs usually follow the Objective
    return objective_state
