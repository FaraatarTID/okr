"""Atlas snapshot contract: canonical payloads and revision identity."""

from datetime import timedelta

from conftest import utc_now_naive


def _seed_snapshot_tree():
    from src.crud import (
        create_cycle,
        create_goal,
        create_initiative,
        create_key_result,
        create_objective,
        create_user,
    )

    user = create_user("atlas_snapshot_user", "snapshot-pass")
    cycle = create_cycle(
        "Snapshot Cycle",
        start_date=utc_now_naive() - timedelta(days=5),
        end_date=utc_now_naive() + timedelta(days=25),
    )
    goal = create_goal(
        user.username,
        title="Snapshot Goal",
        cycle_id=cycle.id,
        actor_username=user.username,
    )
    objective = create_objective(
        goal.id,
        title="Snapshot Objective",
        actor_username=user.username,
    )
    key_result = create_key_result(
        objective.id,
        title="Snapshot KR",
        target_value=100,
        unit="%",
        actor_username=user.username,
    )
    initiative = create_initiative(
        key_result.id,
        title="Snapshot Initiative",
        estimated_minutes=30,
        actor_username=user.username,
    )
    return user, cycle, key_result, initiative


def test_canonical_snapshot_omits_legacy_mirrors_and_keeps_same_revision(isolated_db):
    from src.database import get_session_context
    from src.domain.read_queries import build_atlas_scope_snapshot

    user, cycle, key_result, initiative = _seed_snapshot_tree()

    with get_session_context() as session:
        canonical = build_atlas_scope_snapshot(
            session,
            cycle_id=int(cycle.id),
            owner_ids=[int(user.id)],
            include_analysis=False,
            include_legacy_mirrors=False,
        )
        legacy = build_atlas_scope_snapshot(
            session,
            cycle_id=int(cycle.id),
            owner_ids=[int(user.id)],
            include_analysis=False,
            include_legacy_mirrors=True,
        )

    from src.crud import create_cycle

    assert canonical["revision"] != legacy["revision"]
    canonical_again = build_atlas_scope_snapshot(
        session,
        cycle_id=int(cycle.id),
        owner_ids=[int(user.id)],
        include_analysis=False,
        include_legacy_mirrors=False,
    )
    assert canonical_again["revision"] == canonical["revision"]

    unfiltered = build_atlas_scope_snapshot(
        session,
        cycle_id=int(cycle.id),
        owner_ids=None,
        include_analysis=False,
        include_legacy_mirrors=False,
    )
    assert unfiltered["goals"] == canonical["goals"]
    assert unfiltered["revision"] != canonical["revision"]

    cycle_a = create_cycle(
        "Empty Cycle A",
        start_date=utc_now_naive() - timedelta(days=5),
        end_date=utc_now_naive() + timedelta(days=25),
    )
    cycle_b = create_cycle(
        "Empty Cycle B",
        start_date=utc_now_naive() - timedelta(days=5),
        end_date=utc_now_naive() + timedelta(days=25),
    )
    empty_a = build_atlas_scope_snapshot(
        session,
        cycle_id=int(cycle_a.id),
        owner_ids=None,
        include_analysis=False,
        include_legacy_mirrors=False,
    )
    empty_b = build_atlas_scope_snapshot(
        session,
        cycle_id=int(cycle_b.id),
        owner_ids=None,
        include_analysis=False,
        include_legacy_mirrors=False,
    )
    assert empty_a["goals"] == empty_b["goals"]
    assert empty_a["revision"] != empty_b["revision"]
    canonical_kr = canonical["goals"][0]["objectives"][0]["key_results"][0]
    legacy_kr = legacy["goals"][0]["objectives"][0]["key_results"][0]
    assert canonical_kr["id"] == int(key_result.id)
    assert "tasks" not in canonical_kr
    canonical_initiative = canonical_kr["initiatives"][0]
    assert canonical_initiative["id"] == int(initiative.id)
    assert "progress" not in canonical_initiative
    assert canonical_initiative["effort_ratio"] == 0

    legacy_initiative = legacy_kr["tasks"][0]
    assert legacy_kr["tasks"] == legacy_kr["initiatives"]
    assert legacy_initiative["id"] == canonical_initiative["id"]
    assert legacy_initiative["progress"] == legacy_initiative["effort_ratio"]
