"""Regression: initiative effort and status never feed outcome scores.

In an OKR hierarchy only Key Result metric values move outcome progress.
Initiatives describe deliberate work serving a KR; their ``effort_ratio``
(time spent vs estimate) and execution ``status`` are operational signals.
This test pins that separation at the scoring boundary so time tracking or
"done" work can never silently become a KR/objective/goal score.
"""

from datetime import timedelta

import pytest
from sqlmodel import select

from conftest import utc_now_naive
from src.models import VariationType


def _seed_tree_with_check_in():
    from src.crud import (
        create_check_in,
        create_cycle,
        create_goal,
        create_key_result,
        create_objective,
        create_user,
    )

    user = create_user("initiative_semantics_user", "semantics-pass")
    cycle = create_cycle(
        "Semantics Cycle",
        start_date=utc_now_naive() - timedelta(days=10),
        end_date=utc_now_naive() + timedelta(days=80),
    )
    goal = create_goal(
        user.username,
        title="Semantics Goal",
        cycle_id=cycle.id,
        actor_username=user.username,
    )
    objective = create_objective(
        goal.id,
        title="Semantics Objective",
        actor_username=user.username,
    )
    key_result = create_key_result(
        objective.id,
        title="Semantics KR",
        target_value=100,
        unit="%",
        actor_username=user.username,
    )
    create_check_in(
        key_result.id,
        value=40,
        confidence=8,
        comment="Outcome moved to 40 from measured value.",
        actor_username=user.username,
        variation_type=VariationType.COMMON_CAUSE,
    )
    return user, goal, objective, key_result


def test_initiative_effort_ratio_is_not_outcome_progress():
    from src.models import Initiative, Task

    assert Task is Initiative
    columns = {column.name for column in Initiative.__table__.columns}
    assert "effort_ratio" in columns
    # The time-based measure must not be stored as outcome "progress".
    assert "progress" not in columns
    assert Initiative.__tablename__ == "initiative"


def test_initiative_status_effort_and_time_never_feed_kr_objective_goal_scores(
    isolated_db,
):
    from src.crud import (
        add_manual_log,
        calculate_progress,
        create_initiative,
        update_initiative,
        update_progress_chain,
    )
    from src.database import get_session_context
    from src.domain.scoring import (
        calculate_goal_score,
        calculate_kr_score,
        calculate_objective_score,
    )
    from src.models import Goal, InitiativeStatus, KeyResult, Objective

    user, goal, objective, key_result = _seed_tree_with_check_in()

    with get_session_context() as session:
        kr_before = session.get(KeyResult, key_result.id)
        obj_before = session.get(Objective, objective.id)
        goal_before = session.get(Goal, goal.id)
        assert kr_before.current_value == pytest.approx(40.0)
        baseline_kr_score = calculate_kr_score(
            current=kr_before.current_value,
            target=kr_before.target_value,
            start=kr_before.start_value,
            metric_type=kr_before.metric_type,
        )
        baseline_objective_score = calculate_objective_score(
            [baseline_kr_score], weighted=False
        )
        baseline_goal_score = calculate_goal_score(
            [baseline_objective_score], weights=None
        )
        baseline_outcome = (
            float(kr_before.current_value),
            int(kr_before.progress),
            int(obj_before.progress),
            int(goal_before.progress),
        )

    # Create an initiative with a 60 minute estimate, then mark it DONE with
    # extreme effort (400% of estimate) and 300 extra minutes logged.
    initiative = create_initiative(
        key_result.id,
        title="Launch change initiative",
        description="Deliberate work intended to move the KR.",
        estimated_minutes=60,
        actor_username=user.username,
    )
    update_initiative(
        initiative.id,
        status=InitiativeStatus.IN_PROGRESS,
        effort_ratio=200,
        estimated_minutes=30,
        actor_username=user.username,
    )
    update_initiative(
        initiative.id,
        status=InitiativeStatus.DONE,
        effort_ratio=400,
        actor_username=user.username,
    )
    add_manual_log(
        initiative.id,
        duration_minutes=300,
        note="Deep work",
        actor_username=user.username,
    )
    update_progress_chain(initiative.id)

    with get_session_context() as session:
        initiative_row = session.get(
            type(initiative), initiative.id
        )
        assert initiative_row.status == InitiativeStatus.DONE
        assert int(initiative_row.effort_ratio) >= 100

        kr_after = session.get(KeyResult, key_result.id)
        obj_after = session.get(Objective, objective.id)
        goal_after = session.get(Goal, goal.id)

        assert float(kr_after.current_value) == pytest.approx(
            baseline_outcome[0]
        )
        assert int(kr_after.progress) == baseline_outcome[1]
        assert int(obj_after.progress) == baseline_outcome[2]
        assert int(goal_after.progress) == baseline_outcome[3]

        after_kr_score = calculate_kr_score(
            current=kr_after.current_value,
            target=kr_after.target_value,
            start=kr_after.start_value,
            metric_type=kr_after.metric_type,
        )
        after_objective_score = calculate_objective_score(
            [after_kr_score], weighted=False
        )
        after_goal_score = calculate_goal_score(
            [after_objective_score], weights=None
        )
        assert after_kr_score == pytest.approx(baseline_kr_score)
        assert after_objective_score == pytest.approx(baseline_objective_score)
        assert after_goal_score == pytest.approx(baseline_goal_score)

        # The generic node read for an initiative returns its effort measure,
        # not a status-derived 100% outcome completion.
        assert calculate_progress(session, "initiative", initiative.id) == int(
            initiative_row.effort_ratio
        )
        assert calculate_progress(session, "task", initiative.id) == int(
            initiative_row.effort_ratio
        )


def test_outcome_score_changes_only_when_metric_value_changes(isolated_db):
    """Sanity check: a new check-in does move scores; initiative noise does not."""
    from src.crud import (
        add_manual_log,
        calculate_progress,
        create_check_in,
        create_initiative,
        update_initiative,
    )
    from src.database import get_session_context
    from src.domain.scoring import calculate_kr_score
    from src.models import InitiativeStatus, KeyResult

    user, _goal, _objective, key_result = _seed_tree_with_check_in()
    initiative = create_initiative(
        key_result.id,
        title="Noise initiative",
        estimated_minutes=15,
        actor_username=user.username,
    )
    update_initiative(
        initiative.id,
        status=InitiativeStatus.IN_PROGRESS,
        effort_ratio=999,
        actor_username=user.username,
    )
    update_initiative(
        initiative.id,
        status=InitiativeStatus.DONE,
        actor_username=user.username,
    )
    add_manual_log(
        initiative.id,
        duration_minutes=120,
        actor_username=user.username,
    )

    with get_session_context() as session:
        before = session.get(KeyResult, key_result.id)
        score_before = calculate_kr_score(
            current=before.current_value,
            target=before.target_value,
            start=before.start_value,
            metric_type=before.metric_type,
        )
        assert calculate_progress(session, "initiative", initiative.id) == 999

    create_check_in(
        key_result.id,
        value=70,
        confidence=9,
        comment="Measured outcome movement.",
        actor_username=user.username,
        variation_type=VariationType.COMMON_CAUSE,
    )

    with get_session_context() as session:
        after = session.get(KeyResult, key_result.id)
        assert float(after.current_value) == pytest.approx(70.0)
        score_after = calculate_kr_score(
            current=after.current_value,
            target=after.target_value,
            start=after.start_value,
            metric_type=after.metric_type,
        )
        assert score_after > score_before
        # And the initiative still contributes nothing to the KR metric.
        initiative_row = session.get(
            type(initiative), initiative.id
        )
        assert initiative_row.key_result_id == key_result.id
        assert initiative_row.effort_ratio == 999


def test_initiative_migration_round_trips_names_and_columns(tmp_path, monkeypatch):
    """The rename migration is reversible and keeps canonical schema names."""
    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    root = Path(__file__).resolve().parents[1]
    db_url = f"sqlite:///{tmp_path / 'initiative_migration.db'}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("OKR_DATABASE_URL", db_url)
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", db_url)
    config.set_main_option("script_location", str(root / "alembic"))

    command.upgrade(config, "head")
    inspector = inspect(create_engine(db_url))
    assert "initiative" in inspector.get_table_names()
    assert "task" not in inspector.get_table_names()
    assert "effort_ratio" in {
        column["name"] for column in inspector.get_columns("initiative")
    }
    assert "progress" not in {
        column["name"] for column in inspector.get_columns("initiative")
    }
    assert "initiative_id" in {
        column["name"] for column in inspector.get_columns("work_log")
    }

    command.downgrade(config, "user_external_identity")
    inspector = inspect(create_engine(db_url))
    assert "task" in inspector.get_table_names()
    assert "initiative" not in inspector.get_table_names()
    assert "progress" in {
        column["name"] for column in inspector.get_columns("task")
    }
    assert "task_id" in {
        column["name"] for column in inspector.get_columns("work_log")
    }

    command.upgrade(config, "head")
    inspector = inspect(create_engine(db_url))
    assert "initiative" in inspector.get_table_names()
    assert "effort_ratio" in {
        column["name"] for column in inspector.get_columns("initiative")
    }
    assert "initiative_id" in {
        column["name"] for column in inspector.get_columns("work_log")
    }
