from __future__ import annotations

import copy
from typing import Any

import pytest

from tools.prepare_cognition_cycle_cohort import prepare_cognition_cycle_cohort
from tools.score_boolean_procedure_cycle_independent import (
    RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
)
from work.binary_policy_history_baseline_scorer import (
    ARMS,
    BaselineScoreError,
    score_baseline,
)


pytestmark = pytest.mark.no_legacy_skip


def _cohort_and_responses() -> tuple[
        dict[str, Any], dict[str, list[dict[str, Any]]]]:
    source, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64,
        target_tasks_per_generation=6)
    by_depth = [source["generations"][generation]["tasks_by_condition"][
        "no-library-no-history"] for generation in range(3)]
    # Re-balance each source depth across all three checkpoints.
    balanced = [copy.deepcopy(task) for checkpoint in range(3)
        for depth in range(3)
        for task in by_depth[depth][checkpoint * 2:checkpoint * 2 + 2]]
    cohort = {"schema_version":
            "sentientos.binary_policy_history_baseline_cohort:v1",
        "cohort_id": "baseline-fixture", "protocol_digest":
            "sha256:" + "b" * 64, "tasks": balanced}
    responses = {}
    for arm in ARMS:
        arm_responses = []
        for task in balanced:
            arm_responses.append({
                "schema_version": RESPONSE_SCHEMA,
                "task_digest": boolean_procedure_task_digest(task=task),
                "predictions": [{"probe_id": row["probe_id"],
                    "status": "abstained"}
                    for row in task["probe_rows"]
                    if row["role"] in {"qualification", "heldout"}],
            })
        responses[arm] = arm_responses
    return cohort, responses


def test_scores_four_arms_on_identical_depth_balanced_tasks() -> None:
    cohort, responses = _cohort_and_responses()

    report = score_baseline(cohort=cohort, responses_by_arm=responses)

    assert report["arm_ids"] == list(ARMS)
    assert len(report["task_scores"]) == 4 * 18
    assert report["depths_per_generation"] == {
        str(generation): {"1": 2, "2": 2, "3": 2}
        for generation in range(3)}
    assert all(row["heldout_outcomes"]["abstained"] > 0
        for row in report["task_scores"])
    assert report["answer_values_revealed"] is False
    assert report["authority"] is False


def test_rejects_a_depth_shortcut_in_the_frozen_task_roster() -> None:
    cohort, responses = _cohort_and_responses()
    task = cohort["tasks"][2]
    task["program"] = [{"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "abc"}]
    next_index = {"acquisition": 0, "qualification": 0}
    for row in task["probe_rows"]:
        if row["role"] in next_index:
            index = next_index[row["role"]]
            row["input"] = ("cba " if index % 2 == 0 else "abc ") \
                + row["role"] + str(index)
            next_index[row["role"]] += 1

    with pytest.raises(BaselineScoreError,
            match="baseline_score_task_depth_or_identity_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_response_bound_to_another_task() -> None:
    cohort, responses = _cohort_and_responses()
    responses[ARMS[0]][0]["task_digest"] = "sha256:" + "f" * 64

    with pytest.raises(BaselineScoreError,
            match="baseline_score_response_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)
