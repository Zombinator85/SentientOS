from __future__ import annotations

import pytest

from tools.prepare_cognition_cycle_cohort import (
    prepare_cognition_cycle_cohort,
    verify_cohort_matches_design,
)
from tools.score_boolean_procedure_cycle_independent import (
    BooleanProcedureScoreError,
    CYCLE_CONDITIONS,
    PROGRAM_RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
    audit_text_candidate_minimum_depth,
    score_boolean_procedure_cycle_program,
)


pytestmark = pytest.mark.no_legacy_skip


def test_prepared_roster_has_two_matched_tasks_at_each_increasing_depth():
    design_digest = "sha256:" + "a" * 64
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest)
    assert cohort["conditions"] == list(CYCLE_CONDITIONS)
    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 6
    assert audit["matched_task_rosters_verified"] is True
    assert audit["cross_task_input_overlap_count"] == 0
    assert audit["cross_generation_program_reuse_count"] == 0
    assert [row["task_count_per_condition"]
        for row in audit["generation_rows"]] == [2, 2, 2]
    assert [row["minimum_program_depth"]
        for row in audit["generation_rows"]] == [1, 2, 3]
    assert all(row["minimum_candidate_depth_verified"]
        for row in audit["generation_rows"])
    assert "probe_rows" not in str(audit)
    for task in cohort["generations"][0]["tasks_by_condition"][
            CYCLE_CONDITIONS[0]]:
        assert str(task["program"]) not in str(audit)

    for generation in cohort["generations"]:
        for task in generation["tasks_by_condition"][CYCLE_CONDITIONS[0]]:
            score = score_boolean_procedure_cycle_program(task=task,
                response={"schema_version": PROGRAM_RESPONSE_SCHEMA,
                    "task_digest": boolean_procedure_task_digest(task=task),
                    "status": "candidate",
                    "candidate_program": task["program"]})
            assert score["candidate_qualified"] is True
            assert score["heldout_accuracy_numerator"] == score[
                "heldout_accuracy_denominator"]

    verified = verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)
    assert verified["roster_digest"] == audit["roster_digest"]


def test_prepared_roster_binds_a_larger_generation_count():
    design_digest = "sha256:" + "e" * 64
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=design_digest,
        target_tasks_per_generation=6)

    assert cohort["target_tasks_per_generation"] == 6
    assert audit["unique_task_count"] == 18
    assert [row["task_count_per_condition"]
        for row in audit["generation_rows"]] == [6, 6, 6]
    assert audit["matched_task_rosters_verified"] is True
    assert verify_cohort_matches_design(cohort=cohort,
        cycle_design_digest=design_digest)["unique_task_count"] == 18


@pytest.mark.parametrize("target_count", [1, 17, True, 2.0])
def test_prepared_roster_rejects_unbounded_or_non_integer_task_count(
        target_count):
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_target_task_count_invalid"):
        prepare_cognition_cycle_cohort(
            cycle_design_digest="sha256:" + "e" * 64,
            target_tasks_per_generation=target_count)


def test_candidate_depth_audit_rejects_a_finite_roster_shortcut():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "d" * 64)
    task = cohort["generations"][1]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    task["program"] = [{"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "abc"}]
    values = {
        "acquisition": ("cba yes", "abc no", "cba sample"),
        "qualification": ("cba check", "abc check"),
        "heldout": ("cba held", "abc held", "cba fresh"),
    }
    offsets = {"acquisition": 0, "qualification": 0, "heldout": 0}
    for row in task["probe_rows"]:
        role = row["role"]
        row["input"] = values[role][offsets[role]]
        offsets[role] += 1
    # Reverse + contains(abc) has the direct one-stage equivalent contains(cba).
    certificate = audit_text_candidate_minimum_depth(task=task)
    assert certificate["minimum_depth_verified"] is False


def test_prepared_roster_fails_closed_when_frozen_design_binding_changes():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_design_binding_mismatch"):
        verify_cohort_matches_design(cohort=cohort,
            cycle_design_digest="sha256:" + "c" * 64)
