from __future__ import annotations

import pytest
import tools.score_boolean_procedure_cycle_independent as cycle_scorer
import tools.search_boolean_procedure_cycle_candidates as search
from sentientos.experimental_active_query_selection import (
    select_discriminating_probe,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_program_candidate,
)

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
    SEQUENCE_SEARCH_GRAMMAR,
    as_program_response,
    propose_cycle_candidate_pool,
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


def test_opt_in_fail_fast_preserves_proposal_and_counts_executed_rows():
    task = _task(0)
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    full = propose_next_cycle_candidate(acquisition_release=acquisition)
    trace = CycleSearchEventCapture(
        task_digest=acquisition["task_digest"],
        acquisition_release_digest=acquisition["release_digest"],
        strategy_policy_digest="sha256:" + "b" * 64,
        support_example_count=len(acquisition["examples"]))
    fail_fast = propose_next_cycle_candidate(
        acquisition_release=acquisition,
        enable_fail_fast_support_evaluation=True,
        event_observer=trace)

    assert fail_fast["status"] == full["status"] == "candidate_found"
    assert fail_fast["schema_version"] == search.SEARCH_SCHEMA_FAIL_FAST
    assert fail_fast["support_evaluation_mode"] == "fail_fast"
    assert as_program_response(search_result=fail_fast)["status"] == "candidate"
    assert fail_fast["candidate_program_digest"] == full[
        "candidate_program_digest"]
    assert fail_fast["candidate_evaluations"] == full["candidate_evaluations"]
    assert fail_fast["candidate_example_evaluations"] < full[
        "candidate_example_evaluations"]
    assert fail_fast["candidate_example_evaluations"] >= fail_fast[
        "candidate_evaluations"]
    assert fail_fast["candidate_example_evaluations"] <= (
        fail_fast["candidate_evaluations"] * len(acquisition["examples"]))
    trace_payload = trace.evidence_payload()
    assert trace_payload["schema_version"].endswith(":v2")
    assert trace_payload["candidate_example_evaluations"] == fail_fast[
        "candidate_example_evaluations"]
    assert search.verify_cycle_search_event_payload(
        payload=trace_payload, task_digest=acquisition["task_digest"],
        acquisition_release_digest=acquisition["release_digest"],
        strategy_policy_digest="sha256:" + "b" * 64,
        support_example_count=len(acquisition["examples"])) == trace_payload


def test_opt_in_fail_fast_preserves_complete_candidate_pool():
    acquisition = release_boolean_procedure_acquisition_examples(task=_task(0))
    full = propose_cycle_candidate_pool(acquisition_release=acquisition,
        maximum_support_fit_candidates=2)
    fail_fast = propose_cycle_candidate_pool(acquisition_release=acquisition,
        maximum_support_fit_candidates=2,
        enable_fail_fast_support_evaluation=True)

    assert fail_fast["status"] == full["status"]
    assert fail_fast["candidate_pool"] == full["candidate_pool"]
    assert fail_fast["candidate_evaluations"] == full["candidate_evaluations"]
    assert fail_fast["candidate_example_evaluations"] < full[
        "candidate_example_evaluations"]


def test_shared_prefix_execution_reuses_only_exact_prefix_states():
    first = {"op": "text_replace_after_token", "preceding_token": "a",
        "target_token": "b", "replacement": ""}
    second = {"op": "text_replace_after_token", "preceding_token": "b",
        "target_token": "a", "replacement": "x"}
    predicate = {"op": "text_length_parity", "parity": 0}
    programs = ([first, predicate], [first, second, predicate])
    cache = search.SharedPrefixExecutionCache(capacity=16)

    expected = []
    for program in programs:
        value = "a b"
        for operation in program:
            value = search._apply(value, operation)
        expected.append(value)

    observed = [cache.apply("a b", program) for program in programs]
    counters = cache.counters()

    assert observed == expected
    assert counters["prefix_cache_hits"] == 1
    assert counters["prefix_cache_misses"] == 1
    assert counters["prefix_operator_applications"] == 4
    assert counters["prefix_operator_applications_avoided"] == 1
    assert counters["prefix_operator_applications_without_cache"] == 5
    assert (counters["prefix_operator_applications"]
        + counters["prefix_operator_applications_avoided"]
        == counters["prefix_operator_applications_without_cache"])
    assert counters["prefix_cache_entries"] == 4


def test_shared_prefix_execution_reuses_precomputed_exact_digests():
    first = {"op": "text_replace_after_token", "preceding_token": "a",
        "target_token": "b", "replacement": ""}
    second = {"op": "text_replace_after_token", "preceding_token": "b",
        "target_token": "a", "replacement": "x"}
    predicate = {"op": "text_length_parity", "parity": 0}
    programs = ([first, predicate], [first, second, predicate])
    cache = search.SharedPrefixExecutionCache(capacity=8)
    input_value = "a b"
    input_digest = search._digest(input_value)

    observed = [cache.apply_with_digests(input_value, program,
        input_digest=input_digest,
        operation_digests=tuple(search._digest(operation)
            for operation in program)) for program in programs]
    expected = []
    for program in programs:
        value = input_value
        for operation in program:
            value = search._apply(value, operation)
        expected.append(value)

    assert observed == expected
    assert cache.counters()["prefix_cache_hits"] == 1
    with pytest.raises(ValueError,
            match="cycle_candidate_prefix_cache_digest_invalid"):
        cache.apply_with_digests(input_value, programs[0],
            input_digest=input_digest, operation_digests=("invalid",))


def test_shared_prefix_execution_falls_back_when_cache_is_full():
    first = {"op": "text_replace_after_token", "preceding_token": "a",
        "target_token": "b", "replacement": ""}
    predicate = {"op": "text_length_parity", "parity": 0}
    cache = search.SharedPrefixExecutionCache(capacity=1)
    expected = search._apply(search._apply("a b", first), predicate)

    assert cache.apply("a b", [first, predicate]) == expected
    counters = cache.counters()
    assert counters["prefix_cache_entries"] == 1
    assert counters["prefix_cache_capacity_bypasses"] == 1


def test_shared_prefix_search_preserves_first_proposal_and_reports_work():
    acquisition = release_boolean_procedure_acquisition_examples(task=_task(0))
    fail_fast = propose_next_cycle_candidate(acquisition_release=acquisition,
        enable_fail_fast_support_evaluation=True)
    shared_prefix = propose_next_cycle_candidate(
        acquisition_release=acquisition,
        enable_fail_fast_support_evaluation=True,
        enable_shared_prefix_execution=True)

    assert shared_prefix["schema_version"] == search.SEARCH_SCHEMA_SHARED_PREFIX
    assert shared_prefix["support_evaluation_mode"] == "fail_fast"
    assert shared_prefix["prefix_execution_mode"] == "shared_exact_prefix"
    assert shared_prefix["candidate_program_digest"] == fail_fast[
        "candidate_program_digest"]
    assert shared_prefix["candidate_evaluations"] == fail_fast[
        "candidate_evaluations"]
    assert shared_prefix["candidate_example_evaluations"] == fail_fast[
        "candidate_example_evaluations"]
    assert (shared_prefix["prefix_operator_applications"]
        + shared_prefix["prefix_operator_applications_avoided"] > 0)
    assert (shared_prefix["prefix_operator_applications"]
        + shared_prefix["prefix_operator_applications_avoided"]
        == shared_prefix["prefix_operator_applications_without_cache"])
    assert as_program_response(search_result=shared_prefix)["status"] == (
        "candidate")


def test_search_trace_verifier_preserves_v1_full_group_receipts():
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_search_trace:v1",
        "task_digest": "sha256:" + "a" * 64,
        "acquisition_release_digest": "sha256:" + "b" * 64,
        "strategy_policy_digest": "sha256:" + "c" * 64,
        "support_example_count": 3,
        "candidate_evaluations": 2,
        "candidate_example_evaluations": 6,
        "last_candidate_digest": "sha256:" + "d" * 64,
        "event_stream_digest": "sha256:" + "e" * 64,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False}
    payload = {**semantic, "payload_digest": search._digest(semantic)}

    assert search.verify_cycle_search_event_payload(
        payload=payload, task_digest=semantic["task_digest"],
        acquisition_release_digest=semantic["acquisition_release_digest"],
        strategy_policy_digest=semantic["strategy_policy_digest"],
        support_example_count=3) == payload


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


def test_model_free_search_can_propose_length_modulo_predicate():
    task = _task(0)
    task.update(task_id="modulo-search-task-v1",
        task_family_id="text-modulo-search-v1", input_type="text",
        program=[{"op": "text_length_modulo", "modulus": 3,
            "residue": 0}],
        probe_rows=[
            {"probe_id": "a1", "role": "acquisition", "input": "abc"},
            {"probe_id": "a2", "role": "acquisition", "input": "a"},
            {"probe_id": "a3", "role": "acquisition", "input": "abcd"},
            {"probe_id": "a4", "role": "acquisition", "input": "xyztuv"},
            {"probe_id": "q1", "role": "qualification", "input": "abcdef"},
            {"probe_id": "h1", "role": "heldout", "input": "abcdefghij"}])
    acquisition = release_boolean_procedure_acquisition_examples(task=task)

    result = propose_next_cycle_candidate(acquisition_release=acquisition)

    assert result["status"] == "candidate_found"
    assert result["grammar_id"] == SEARCH_GRAMMAR
    assert result["candidate_program"] == [
        {"op": "text_length_modulo", "modulus": 3, "residue": 0}]
    assert result["qualification_answers_accessed"] is False
    assert result["heldout_answers_accessed"] is False


def test_single_pass_pool_matches_restarts_and_feeds_existing_selector():
    task = _task(0)
    task.update(task_id="support-fit-pool-preflight-v1",
        task_family_id="support-fit-pool-preflight-v1",
        input_type="text",
        program=[{"op": "text_contains_literal", "value": "a"}],
        probe_rows=[
            {"probe_id": "a0", "role": "acquisition", "input": "a"},
            {"probe_id": "a1", "role": "acquisition", "input": "b"},
            {"probe_id": "q0", "role": "qualification", "input": "aa"},
            {"probe_id": "h0", "role": "heldout", "input": "bb"}])
    acquisition = release_boolean_procedure_acquisition_examples(task=task)

    pool = propose_cycle_candidate_pool(acquisition_release=acquisition,
        maximum_support_fit_candidates=3)

    excluded = []
    restarted = []
    repeated_enumerated = repeated_evaluated = 0
    for _ in range(3):
        result = propose_next_cycle_candidate(
            acquisition_release=acquisition,
            excluded_candidate_digests=excluded)
        assert result["status"] == "candidate_found"
        restarted.append(result["candidate_program"])
        excluded.append(result["candidate_program_digest"])
        repeated_enumerated += result["candidate_programs_enumerated"]
        repeated_evaluated += result["candidate_evaluations"]

    assert pool["status"] == "support_fit_pool_limit_reached"
    assert pool["candidate_pool_complete"] is False
    assert [row["candidate_program"] for row in pool["candidate_pool"]] == restarted
    assert pool["candidate_programs_enumerated"] == 5
    assert pool["candidate_evaluations"] == 5
    assert pool["candidate_example_evaluations"] == 10
    assert repeated_enumerated == 12
    assert repeated_evaluated == 9
    assert repeated_evaluated * len(acquisition["examples"]) == 18

    query_candidates = [build_experimental_program_candidate(
        candidate_id=f"fit-{index}",
        task_family_id=task["task_family_id"], input_type="text",
        output_type="boolean", program=row["candidate_program"],
        recurrence_context_id=task["recurrence_context_id"])
        for index, row in enumerate(pool["candidate_pool"])]
    selected = select_discriminating_probe(candidates=query_candidates,
        probe_pool=[{"probe_id": "probe-ba", "input": "ba"},
            {"probe_id": "probe-ab", "input": "ab"}])
    assert selected["program_probe_evaluations"] == 6
    assert selected["output_partition_count"] == 2
    assert pool["qualification_answers_accessed"] is False
    assert pool["heldout_answers_accessed"] is False
    assert selected["target_label_accessed"] is False


def test_candidate_pool_discards_partial_results_on_search_budget_exhaustion():
    task = _task(0)
    task.update(task_id="support-fit-pool-budget-v1",
        task_family_id="support-fit-pool-budget-v1",
        input_type="text",
        program=[{"op": "text_contains_literal", "value": "a"}],
        probe_rows=[
            {"probe_id": "a0", "role": "acquisition", "input": "a"},
            {"probe_id": "a1", "role": "acquisition", "input": "b"},
            {"probe_id": "q0", "role": "qualification", "input": "aa"},
            {"probe_id": "h0", "role": "heldout", "input": "bb"}])
    acquisition = release_boolean_procedure_acquisition_examples(task=task)

    result = propose_cycle_candidate_pool(acquisition_release=acquisition,
        maximum_support_fit_candidates=3, max_candidate_evaluations=1)

    assert result["status"] == "search_budget_exceeded"
    assert result["candidate_pool"] == []
    assert result["candidate_pool_complete"] is False
    assert result["candidate_evaluations"] == 1
    assert result["qualification_answers_accessed"] is False
    assert result["heldout_answers_accessed"] is False


def test_sequence_search_composes_an_allowlisted_text_source_procedure():
    source_program = [{"op": "text_replace_after_token",
        "preceding_token": "prior", "target_token": "alpha",
        "replacement": "xray"}]
    source_digest = "sha256:" + "c" * 64
    task = {
        "schema_version": cycle_scorer.TASK_SCHEMA_V2,
        "task_id": "sequence-search-task-v2",
        "task_family_id": "sequence-composition-search-v1",
        "input_type": "sequence_text",
        "program": [
            {"op": "sequence_map_text", "source_skill_id": "source-rule",
                "source_skill_digest": source_digest,
                "source_program_digest": cycle_scorer._digest(source_program),
                "program": source_program},
            {"op": "sequence_contains_literal", "value": "xray"}],
        "source_procedure_archive_digest": "sha256:" + "d" * 64,
        "source_skill_digests": [source_digest],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition",
                "input": ["prior alpha"]},
            {"probe_id": "a2", "role": "acquisition",
                "input": ["prior tail alpha"]},
            {"probe_id": "q1", "role": "qualification",
                "input": ["alpha prior"]},
            {"probe_id": "h1", "role": "heldout",
                "input": ["prior alpha tail"]},
        ],
    }
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    source = {"source_skill_id": "source-rule",
        "source_skill_digest": source_digest,
        "candidate_program": source_program,
        "candidate_program_digest": cycle_scorer._digest(source_program),
        "source_task_family_id": "independent-text-source-family",
        "source_context_id": "ctx_" + "e" * 64,
        "source_qualification_status": "target_validated",
        "target_applicability_established": False}
    excluded: list[str] = []
    for _ in range(100):
        result = propose_next_cycle_candidate(acquisition_release=acquisition,
            excluded_candidate_digests=excluded,
            library_candidates=[source])
        assert result["status"] == "candidate_found"
        if any(operation["op"] == "sequence_map_text"
                for operation in result["candidate_program"]):
            break
        excluded.append(result["candidate_program_digest"])
    else:
        pytest.fail("sequence search did not reach its allowlisted map family")
    assert result["grammar_id"] == SEQUENCE_SEARCH_GRAMMAR
    response = as_program_response(search_result=result)
    score = score_boolean_procedure_cycle_qualification(
        task=task, response=response)
    assert score["candidate_qualified"] is True, (result["candidate_program"],
        score["outcomes_by_role"])
    assert score["heldout_evaluated"] is False


def test_sequence_search_finds_a_joined_text_rule_without_a_library():
    task = {
        "schema_version": cycle_scorer.TASK_SCHEMA_V2,
        "task_id": "sequence-join-search-task-v2",
        "task_family_id": "sequence-join-search-family-v1",
        "input_type": "sequence_text",
        "program": [{"op": "sequence_join_whitespace"},
            {"op": "text_contains_literal", "value": "prior alpha"}],
        "source_procedure_archive_digest": "sha256:" + "d" * 64,
        "source_skill_digests": [],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition",
                "input": ["prior", "alpha"]},
            {"probe_id": "a2", "role": "acquisition",
                "input": ["prior", "tail"]},
            {"probe_id": "q1", "role": "qualification",
                "input": ["alpha", "prior"]},
            {"probe_id": "h1", "role": "heldout",
                "input": ["prior", "alpha", "tail"]},
        ],
    }
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    excluded: list[str] = []
    for _ in range(100):
        result = propose_next_cycle_candidate(acquisition_release=acquisition,
            excluded_candidate_digests=excluded)
        assert result["status"] == "candidate_found"
        assert result["grammar_id"] == SEQUENCE_SEARCH_GRAMMAR
        response = as_program_response(search_result=result)
        score = score_boolean_procedure_cycle_qualification(
            task=task, response=response)
        if score["candidate_qualified"]:
            break
        excluded.append(result["candidate_program_digest"])
    else:
        pytest.fail("primitive sequence search exhausted before qualification")
    assert score["candidate_qualified"] is True


def test_opt_in_failure_conflict_pruning_preserves_first_support_fit():
    prefix = {"op": "text_replace_after_token",
        "preceding_token": "a", "target_token": "b", "replacement": ""}
    suffix = {"op": "text_replace_after_token",
        "preceding_token": "b", "target_token": "a", "replacement": ""}
    task = _task(0)
    task.update(task_id="failure-conflict-native-search-v1",
        task_family_id="failure-conflict-native-search-v1", input_type="text",
        program=[prefix, suffix, {"op": "text_length_parity", "parity": 1}],
        probe_rows=[
            {"probe_id": f"a{index}", "role": "acquisition", "input": value}
            for index, value in enumerate(("a b", "a a", "b a", "b b",
                "a b a", "a b b", "b a a", "b a b", "a a a", "b b b",
                "a a b", "b b a"))] + [
            {"probe_id": "q1", "role": "qualification", "input": "a b a b"},
            {"probe_id": "h1", "role": "heldout", "input": "b a b a"}])
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    baseline = propose_next_cycle_candidate(acquisition_release=acquisition)
    trace = CycleSearchEventCapture(
        task_digest=acquisition["task_digest"],
        acquisition_release_digest=acquisition["release_digest"],
        strategy_policy_digest="sha256:" + "f" * 64,
        support_example_count=len(acquisition["examples"]))
    controlled = propose_next_cycle_candidate(acquisition_release=acquisition,
        enable_failure_conflict_pruning=True, event_observer=trace)
    uncached = propose_next_cycle_candidate(acquisition_release=acquisition,
        enable_failure_conflict_pruning=True,
        enable_failure_conflict_noop_cache=False)
    bounded = propose_next_cycle_candidate(acquisition_release=acquisition,
        enable_failure_conflict_pruning=True,
        max_failure_conflict_partial_operator_applications=0)

    assert baseline["status"] == controlled["status"] == "candidate_found"
    assert baseline["candidate_program_digest"] == controlled[
        "candidate_program_digest"]
    assert controlled["failure_conflict_pruning_enabled"] is True
    assert controlled["failure_conflict_explanations_derived"] > 0
    assert controlled["failure_conflict_applicability_checks"] > 0
    assert controlled["failure_conflict_candidate_programs_pruned"] > 0
    assert controlled["failure_conflict_noop_cache_hits"] > 0
    assert controlled["failure_conflict_noop_cache_misses"] > 0
    assert controlled["failure_conflict_noop_cache_hits"] + controlled[
        "failure_conflict_noop_cache_misses"] == controlled[
            "failure_conflict_applicability_checks"]
    assert controlled["failure_conflict_noop_cache_entries"] <= controlled[
        "failure_conflict_noop_cache_capacity"]
    assert controlled["candidate_evaluations"] < baseline["candidate_evaluations"]
    assert uncached["candidate_program_digest"] == controlled[
        "candidate_program_digest"]
    assert uncached["candidate_evaluations"] == controlled[
        "candidate_evaluations"]
    assert uncached["candidate_example_evaluations"] == controlled[
        "candidate_example_evaluations"]
    for field in ("failure_conflict_explanations_derived",
            "failure_conflict_applicability_checks",
            "failure_conflict_candidate_programs_pruned",
            "failure_conflict_partial_operator_applications"):
        assert uncached[field] == controlled[field]
    assert uncached["failure_conflict_noop_cache_enabled"] is False
    assert uncached["failure_conflict_noop_cache_capacity"] == 0
    assert uncached["failure_conflict_noop_cache_entries"] == 0
    assert uncached["failure_conflict_noop_cache_hits"] == 0
    assert uncached["failure_conflict_noop_cache_misses"] == 0
    assert controlled["candidate_example_evaluations"] == (
        controlled["candidate_evaluations"] * len(acquisition["examples"]))
    assert trace.evidence_payload()["candidate_evaluations"] == controlled[
        "candidate_evaluations"]
    assert controlled["qualification_answers_accessed"] is False
    assert controlled["heldout_answers_accessed"] is False
    assert bounded["candidate_program_digest"] == baseline[
        "candidate_program_digest"]
    assert bounded["candidate_evaluations"] == baseline[
        "candidate_evaluations"]
    assert bounded["failure_conflict_budget_exhausted"] is True
    assert bounded["failure_conflict_partial_operator_applications"] == 0


def test_one_failure_prunes_multiple_distinct_noop_suffixes_but_keeps_repair():
    first_rewrite = {"op": "text_replace_after_token",
        "preceding_token": "a", "target_token": "b", "replacement": ""}
    intermediate = search._apply("a b a", first_rewrite)
    predicate = {"op": "text_length_parity", "parity": 1}
    compensating_suffix = {"op": "text_replace_after_token",
        "preceding_token": "a", "target_token": "a", "replacement": ""}
    no_op_rewrite = {"op": "text_replace_after_token",
        "preceding_token": "a", "target_token": "c", "replacement": ""}
    no_op_suffix = {"op": "text_suffix", "value": ""}
    later_suffixes = [compensating_suffix, no_op_rewrite, no_op_suffix]

    conflicts, applicability_checks, partial_applications = (
        search._derive_noop_suffix_conflicts(
            intermediate=intermediate, predicate=predicate,
            expected_output=True, later_suffixes=later_suffixes))

    assert applicability_checks == len(later_suffixes)
    assert partial_applications == 1 + len(later_suffixes)
    assert conflicts == [no_op_rewrite, no_op_suffix]
    conflict_programs = [[first_rewrite, suffix, predicate]
        for suffix in conflicts]
    assert len({search._digest(program) for program in conflict_programs}) == 2
    assert all(search._apply(search._apply(intermediate, suffix), predicate)
        is False for suffix in conflicts)
    rewrite_program = [first_rewrite, no_op_rewrite, predicate]
    identity_program = [first_rewrite, no_op_suffix, predicate]
    rewrite_value = identity_value = "a c"
    for operation in rewrite_program:
        rewrite_value = search._apply(rewrite_value, operation)
    for operation in identity_program:
        identity_value = search._apply(identity_value, operation)
    assert rewrite_value is False
    assert identity_value is True
    assert search._apply(search._apply(intermediate, compensating_suffix),
        predicate) is True
    assert compensating_suffix not in conflicts


def test_failure_conflict_noop_cache_reuses_only_exact_state_suffix_checks():
    predicate = {"op": "text_length_parity", "parity": 0}
    suffix = {"op": "text_replace_after_token", "preceding_token": "b",
        "target_token": "a", "replacement": ""}
    cache: dict[tuple[str, str], bool] = {}
    cache_stats = {"hits": 0, "misses": 0, "capacity_bypasses": 0}

    first = search._derive_noop_suffix_conflicts(intermediate="a b",
        predicate=predicate, expected_output=True,
        later_suffixes=[suffix], no_op_cache=cache,
        cache_stats=cache_stats)
    second = search._derive_noop_suffix_conflicts(intermediate="a b",
        predicate=predicate, expected_output=True,
        later_suffixes=[suffix], no_op_cache=cache,
        cache_stats=cache_stats)
    different_state = search._derive_noop_suffix_conflicts(
        intermediate="a c b", predicate=predicate, expected_output=True,
        later_suffixes=[suffix], no_op_cache=cache,
        cache_stats=cache_stats)

    assert first == second == different_state
    assert cache_stats == {"hits": 1, "misses": 2,
        "capacity_bypasses": 0}


def test_failure_conflict_uses_precomputed_suffix_digests_for_cache_keys(
        monkeypatch):
    predicate = {"op": "text_length_parity", "parity": 0}
    suffix = {"op": "text_replace_after_token", "preceding_token": "b",
        "target_token": "a", "replacement": ""}
    suffix_digest = search._digest(suffix)
    cache: dict[tuple[str, str], bool] = {}

    def unexpected_digest(_value):
        pytest.fail("precomputed suffix digest was recomputed")

    monkeypatch.setattr(search, "_digest", unexpected_digest)
    result = search._derive_noop_suffix_conflicts(intermediate="a b",
        predicate=predicate, expected_output=True,
        later_suffixes=(suffix,), later_suffix_digests=(suffix_digest,),
        no_op_cache=cache)

    assert result == ([suffix], 1, 2)
    assert cache == {("a b", suffix_digest): True}


def test_failure_conflict_noop_cache_capacity_falls_back_to_exact_checks(
        monkeypatch):
    monkeypatch.setattr(search, "_MAX_FAILURE_CONFLICT_NOOP_CACHE_ENTRIES", 0)
    cache: dict[tuple[str, str], bool] = {}
    cache_stats = {"hits": 0, "misses": 0, "capacity_bypasses": 0}
    suffix = {"op": "text_suffix", "value": ""}
    first = search._derive_noop_suffix_conflicts(intermediate="a b",
        predicate={"op": "text_length_parity", "parity": 1},
        expected_output=False, later_suffixes=[suffix],
        no_op_cache=cache, cache_stats=cache_stats)
    second = search._derive_noop_suffix_conflicts(intermediate="a b",
        predicate={"op": "text_length_parity", "parity": 1},
        expected_output=False, later_suffixes=[suffix],
        no_op_cache=cache, cache_stats=cache_stats)

    assert first == second
    assert cache == {}
    assert cache_stats == {"hits": 0, "misses": 2,
        "capacity_bypasses": 2}


def test_text_noop_fast_path_matches_the_native_interpreter():
    values = ("", "a b", "a  b", "a\tb", "b a b", "a b a b")
    operations = (
        {"op": "text_suffix", "value": ""},
        {"op": "text_suffix", "value": "x"},
        {"op": "text_replace_after_token", "preceding_token": "a",
            "target_token": "b", "replacement": "b"},
        {"op": "text_replace_after_token", "preceding_token": "a",
            "target_token": "b", "replacement": "x"},
        {"op": "text_replace_after_token", "preceding_token": "b",
            "target_token": "a", "replacement": ""},
        {"op": "text_replace_after_token", "preceding_token": "missing",
            "target_token": "b", "replacement": "x"},
        {"op": "text_prefix", "value": "x"},
    )

    for value in values:
        for operation in operations:
            assert search._text_operation_is_noop(value, operation) is (
                search._apply(value, operation) == value)
