from __future__ import annotations

from pathlib import Path

import pytest

from work import variable_mapping_source_execution_schedule as source_schedule

pytestmark = pytest.mark.no_legacy_skip


@pytest.mark.parametrize("schema", [
    "sentientos.variable_mapping_source_cohort_plan:v6",
    "sentientos.variable_mapping_source_cohort_plan:v8",
])
def test_build_schedules_complete_batched_and_source_feedback_cohorts(
        monkeypatch: pytest.MonkeyPatch, schema: str) -> None:
    slots = [{
        "pair_id": f"variable-mapping-{pair_index:02d}",
        "source_run_index": run_index,
        "plan_path": f"source-task-plans/pair-{pair_index:02d}-run-{run_index}.json",
        "plan_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "a" * 60,
        "run_id": f"source-{pair_index:02d}-{run_index}",
        "task_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "b" * 60,
        "request_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "c" * 60,
    } for run_index in (1, 2, 3) for pair_index in range(1, 19)]
    cohort = {
        "schema_version": schema,
        "pair_count": 18,
        "source_slot_count": 54,
        "source_slots": slots,
        "cohort_plan_digest": "sha256:" + "d" * 64,
        "roster_digest": "sha256:" + "e" * 64,
        "source_history_boundary_digest": "sha256:" + "f" * 64,
        "source_repository_revision": "1" * 40,
        "model_configuration": {"model": "pinned"},
        "execution_limits": {"inference_timeout_seconds": 300},
    }
    monkeypatch.setattr(source_schedule, "load_verified_source_cohort_plan",
        lambda **_kwargs: cohort)

    schedule = source_schedule.build(
        cohort_plan_path=Path("private/cohort-plan.json"),
        roster_path=Path("private/roster.json"),
        key_path=Path("private/key"))

    assert schedule["cohort_plan_digest"] == cohort["cohort_plan_digest"]
    assert schedule["source_slot_count"] == 54
    assert schedule["planned_model_invocation_count"] == 162
    assert [batch["source_slot_count"] for batch in schedule["batches"]] == [18, 18, 18]
    assert all(batch["planned_model_invocation_count"] == 54
        for batch in schedule["batches"])
    assert schedule["inference_performed"] is False


def test_build_rejects_non_batched_source_cohort_schema(
        monkeypatch: pytest.MonkeyPatch) -> None:
    cohort = {
        "schema_version": "sentientos.variable_mapping_source_cohort_plan:v7",
        "pair_count": 18,
        "source_slot_count": 54,
        "source_slots": [],
    }
    monkeypatch.setattr(source_schedule, "load_verified_source_cohort_plan",
        lambda **_kwargs: cohort)

    with pytest.raises(ValueError,
            match="source_execution_schedule_requires_complete_batched_cohort"):
        source_schedule.build(
            cohort_plan_path=Path("private/cohort-plan.json"),
            roster_path=Path("private/roster.json"),
            key_path=Path("private/key"))


def test_build_freezes_one_source_attempt_as_exploratory_pilot(
        monkeypatch: pytest.MonkeyPatch) -> None:
    slots = [{
        "pair_id": f"variable-mapping-{pair_index:02d}",
        "source_run_index": run_index,
        "plan_path": f"source-task-plans/pair-{pair_index:02d}-run-{run_index}.json",
        "plan_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "a" * 60,
        "run_id": f"source-{pair_index:02d}-{run_index}",
        "task_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "b" * 60,
        "request_digest": f"sha256:{pair_index:02x}{run_index:02x}" + "c" * 60,
    } for run_index in (1, 2, 3) for pair_index in range(1, 19)]
    cohort = {
        "schema_version": "sentientos.variable_mapping_source_cohort_plan:v8",
        "pair_count": 18,
        "source_slot_count": 54,
        "source_slots": slots,
        "cohort_plan_digest": "sha256:" + "d" * 64,
        "roster_digest": "sha256:" + "e" * 64,
        "source_history_boundary_digest": "sha256:" + "f" * 64,
        "source_repository_revision": "1" * 40,
        "model_configuration": {"model": "pinned"},
        "execution_limits": {"inference_timeout_seconds": 300},
    }
    monkeypatch.setattr(source_schedule, "load_verified_source_cohort_plan",
        lambda **_kwargs: cohort)
    pair_id = source_schedule._focus_pair_id(cohort["cohort_plan_digest"])

    schedule = source_schedule.build(
        cohort_plan_path=Path("private/cohort-plan.json"),
        roster_path=Path("private/roster.json"),
        key_path=Path("private/key"), focused_pair_id=pair_id,
        focused_source_run_index=1)

    assert schedule["schema_version"] == source_schedule.SINGLE_SOURCE_SCHEDULE_SCHEMA
    assert schedule["focused_pair_id"] == pair_id
    assert schedule["source_run_index"] == 1
    assert schedule["cohort_source_runs_per_pair"] == 3
    assert schedule["single_source_exploratory_pilot"] is True
    assert schedule["source_slot_count"] == 1
    assert schedule["planned_model_invocation_count"] == 3
    assert len(schedule["batches"]) == 1
    assert schedule["batches"][0]["slots"][0]["source_run_index"] == 1
    assert schedule["inference_performed"] is False
