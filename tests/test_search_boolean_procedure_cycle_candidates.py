from __future__ import annotations

import pytest

from tools.prepare_cognition_cycle_cohort import (
    prepare_cognition_cycle_cohort,
)
from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    PROGRAM_RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_qualification,
)
from tools.search_boolean_procedure_cycle_candidates import (
    CycleSearchEventCapture,
    SEARCH_GRAMMAR,
    as_program_response,
    propose_next_cycle_candidate,
)


pytestmark = pytest.mark.no_legacy_skip


def _task(generation: int):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    return cohort["generations"][generation]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]


@pytest.mark.parametrize("generation", [0, 1, 2])
def test_model_free_search_proposes_a_support_fit_candidate(generation: int):
    task = _task(generation)
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    trace = CycleSearchEventCapture(
        task_digest=acquisition["task_digest"],
        acquisition_release_digest=acquisition["release_digest"],
        strategy_policy_digest="sha256:" + "b" * 64,
        support_example_count=len(acquisition["examples"]))
    result = propose_next_cycle_candidate(acquisition_release=acquisition,
        event_observer=trace)
    assert result["status"] == "candidate_found"
    assert result["grammar_id"] == SEARCH_GRAMMAR
    assert result["acquisition_release_digest"] == acquisition["release_digest"]
    assert result["candidate_program"]
    assert result["candidate_evaluations"] > 0
    assert result["candidate_example_evaluations"] == (
        result["candidate_evaluations"] * len(acquisition["examples"]))
    trace_payload = trace.evidence_payload()
    assert trace_payload["candidate_evaluations"] == result[
        "candidate_evaluations"]
    assert trace_payload["candidate_example_evaluations"] == result[
        "candidate_example_evaluations"]
    assert trace_payload["last_candidate_digest"] == result[
        "candidate_program_digest"]
    assert result["qualification_answers_accessed"] is False
    assert result["heldout_answers_accessed"] is False

    excluded = []
    for _ in range(100):
        response = as_program_response(search_result=result)
        assert response["schema_version"] == PROGRAM_RESPONSE_SCHEMA
        assert response["task_digest"] == boolean_procedure_task_digest(task=task)
        qualification = score_boolean_procedure_cycle_qualification(task=task,
            response=response)
        if qualification["candidate_qualified"]:
            break
        excluded.append(result["candidate_program_digest"])
        result = propose_next_cycle_candidate(acquisition_release=acquisition,
            excluded_candidate_digests=excluded)
        assert result["status"] == "candidate_found"
    assert qualification["candidate_qualified"] is True
    assert qualification["heldout_evaluated"] is False


def test_candidate_search_refuses_modified_acquisition_release():
    acquisition = release_boolean_procedure_acquisition_examples(task=_task(0))
    acquisition["examples"][0]["expected_output"] = not acquisition[
        "examples"][0]["expected_output"]
    with pytest.raises(ValueError,
            match="cycle_candidate_acquisition_release_digest_mismatch"):
        propose_next_cycle_candidate(acquisition_release=acquisition)

    with_extra_material = release_boolean_procedure_acquisition_examples(
        task=_task(0))
    with_extra_material["heldout_answers"] = [True]
    with pytest.raises(ValueError,
            match="cycle_candidate_acquisition_release_invalid"):
        propose_next_cycle_candidate(acquisition_release=with_extra_material)


def test_candidate_search_enforces_budget_and_strategy_permutation():
    acquisition = release_boolean_procedure_acquisition_examples(task=_task(0))
    budgeted = propose_next_cycle_candidate(acquisition_release=acquisition,
        max_candidate_evaluations=1)
    assert budgeted["status"] == "search_budget_exceeded"
    assert budgeted["candidate_evaluations"] == 1
    with pytest.raises(ValueError, match="cycle_candidate_search_policy_invalid"):
        propose_next_cycle_candidate(acquisition_release=acquisition,
            strategy_order=("text_literal_predicate",))
