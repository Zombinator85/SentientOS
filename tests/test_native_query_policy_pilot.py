from __future__ import annotations

import copy

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
)
from tools.score_boolean_procedure_cycle_independent import TASK_SCHEMA
from work.native_query_policy_pilot import (
    build_matched_query_policy_inventory,
    create_matched_query_policy_feedback_packet,
    current_query_policy_pilot_scorer_digest,
    freeze_matched_query_policy_pilot_bundle,
    verify_matched_query_policy_pilot_bundle,
    verify_matched_query_policy_inventory,
)


def _task() -> dict:
    return {
        "schema_version": TASK_SCHEMA,
        "task_id": "query-pilot-cpu-fixture-v1",
        "task_family_id": "query-pilot-cpu-fixture-v1",
        "input_type": "text",
        "program": [{"op": "text_contains_literal", "value": "a"}],
        "recurrence_context_id": "ctx_" + "1" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "2" * 64,
        "probe_rows": [
            {"probe_id": "support-a", "role": "acquisition", "input": "a"},
            {"probe_id": "support-b", "role": "acquisition", "input": "b"},
            {"probe_id": "qualification", "role": "qualification", "input": "aa"},
            {"probe_id": "heldout", "role": "heldout", "input": "bb"},
        ],
    }


def test_inventory_binds_same_pool_and_disjoint_queries_to_both_policies():
    inventory = build_matched_query_policy_inventory(task=_task(),
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"},
            {"probe_id": "query-ab", "input": "ab"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1)

    verified = verify_matched_query_policy_inventory(task=_task(),
        inventory=inventory)
    assert inventory["candidate_count"] == 3
    assert inventory["candidate_pool_complete"] is False
    assert inventory["grammar_representable"] is True
    assert inventory["target_in_bounded_pool"] is True
    assert inventory["query_arm_eligible"] is True
    assert inventory["candidate_example_evaluations"] == (
        inventory["candidate_evaluations"] * inventory["support_label_count"])
    assert verified["matched_candidate_inventory"] is True
    assert verified["matched_query_pool"] is True
    assert set(verified["arm_inputs"]) == {
        QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT}
    max_arm = verified["arm_inputs"][QUERY_POLICY_MAX_ENTROPY]
    split_arm = verified["arm_inputs"][QUERY_POLICY_FIRST_SPLIT]
    assert max_arm["candidates"] == split_arm["candidates"]
    assert max_arm["acquisition_probe_pool"] == split_arm[
        "acquisition_probe_pool"]
    assert max_arm["max_feedback_labels"] == split_arm[
        "max_feedback_labels"] == 1


def test_inventory_rejects_query_overlap_with_any_scored_task_input():
    with pytest.raises(ValueError, match="query_policy_pilot_probe_overlap"):
        build_matched_query_policy_inventory(task=_task(),
            query_probe_pool=[{"probe_id": "query-heldout", "input": "bb"}],
            maximum_support_fit_candidates=3, max_feedback_labels=1)


def test_query_arm_is_ineligible_when_selector_evaluation_bound_is_exceeded(
        monkeypatch):
    import work.native_query_policy_pilot as pilot

    monkeypatch.setattr(pilot, "MAX_QUERY_PROGRAM_EVALUATIONS", 2)
    inventory = pilot.build_matched_query_policy_inventory(task=_task(),
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"},
            {"probe_id": "query-ab", "input": "ab"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1)
    verified = pilot.verify_matched_query_policy_inventory(task=_task(),
        inventory=inventory)
    assert inventory["distinct_program_count"] == 3
    assert inventory["query_arm_eligible"] is False
    assert inventory["query_arm_eligibility_reason"] == (
        "selector_evaluation_bound_exceeded")
    assert verified["arm_inputs"] == {}


def test_inventory_verifier_rejects_changed_candidate_set():
    inventory = build_matched_query_policy_inventory(task=_task(),
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1)
    changed = copy.deepcopy(inventory)
    changed["candidates"].pop()
    with pytest.raises(ValueError, match="query_policy_pilot_inventory_invalid"):
        verify_matched_query_policy_inventory(task=_task(), inventory=changed)


def test_custodian_summary_separates_coverage_and_feedback_survival():
    from work.native_query_policy_pilot import (
        aggregate_custodian_coverage_diagnosis,
    )

    task = _task()
    inventory = build_matched_query_policy_inventory(task=task,
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1)
    target_digest = next(candidate["candidate_digest"]
        for candidate in inventory["candidates"]
        if candidate["program"] == task["program"])
    summary = aggregate_custodian_coverage_diagnosis(rows=[{
        "task": task, "inventory": inventory, "feedback_label_count": 1,
        "surviving_candidate_digests": [target_digest],
    }])
    assert summary["grammar_representable_task_count"] == 1
    assert summary["target_in_bounded_pool_task_count"] == 1
    assert summary["multiple_target_hypotheses_in_bounded_pool_task_count"] == 1
    assert summary["target_survived_feedback_task_count"] == 1
    assert summary["survival_eligible_task_count"] == 1
    assert summary["post_feedback_ambiguous_task_count"] == 0
    assert summary["target_programs_revealed"] is False
    assert "task_id" not in summary and "candidate_digest" not in summary


def test_budget_exhaustion_is_distinct_from_grammar_and_pool_coverage():
    from work.native_query_policy_pilot import (
        aggregate_custodian_coverage_diagnosis,
    )

    task = _task()
    inventory = build_matched_query_policy_inventory(task=task,
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1,
        max_candidate_evaluations=1)
    assert inventory["candidate_pool_status"] == "search_budget_exceeded"
    assert inventory["grammar_representable"] is True
    assert inventory["target_in_bounded_pool"] is False
    assert inventory["query_arm_eligible"] is False
    summary = aggregate_custodian_coverage_diagnosis(rows=[{
        "task": task, "inventory": inventory, "feedback_label_count": 0,
        "surviving_candidate_digests": [],
    }])
    assert summary["grammar_representable_task_count"] == 1
    assert summary["target_in_bounded_pool_task_count"] == 0
    assert summary["target_absent_due_search_budget_task_count"] == 1
    assert summary["survival_unobserved_task_count"] == 1


def test_pool_limit_is_distinct_from_search_budget_and_grammar_absence():
    from work.native_query_policy_pilot import (
        aggregate_custodian_coverage_diagnosis,
    )

    task = _task()
    task["program"] = [{"op": "text_ends_with_literal", "value": "a"}]
    inventory = build_matched_query_policy_inventory(task=task,
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"}],
        maximum_support_fit_candidates=1, max_feedback_labels=1,
        max_candidate_evaluations=5000)
    summary = aggregate_custodian_coverage_diagnosis(rows=[{
        "task": task, "inventory": inventory, "feedback_label_count": 0,
        "surviving_candidate_digests": [],
    }])
    assert inventory["candidate_pool_status"] == "support_fit_pool_limit_reached"
    assert inventory["grammar_representable"] is True
    assert inventory["target_in_bounded_pool"] is False
    assert summary["target_absent_due_candidate_pool_limit_task_count"] == 1
    assert summary["target_absent_due_search_budget_task_count"] == 0
    assert summary["target_absent_due_grammar_limit_task_count"] == 0


def test_complete_pool_separates_grammar_absence_from_search_budget():
    from work.native_query_policy_pilot import (
        aggregate_custodian_coverage_diagnosis,
    )

    task = _task()
    task["program"] = [
        {"op": "text_replace_after_token", "preceding_token": "a",
            "target_token": "b", "replacement": ""},
        {"op": "text_length_modulo", "modulus": 5, "residue": 1},
    ]
    inventory = build_matched_query_policy_inventory(task=task,
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"}],
        maximum_support_fit_candidates=4096, max_feedback_labels=1,
        max_candidate_evaluations=5000)
    assert inventory["candidate_pool_status"] == "search_exhausted"
    assert inventory["candidate_pool_complete"] is True
    assert inventory["grammar_representable"] is False
    assert inventory["target_in_bounded_pool"] is False
    summary = aggregate_custodian_coverage_diagnosis(rows=[{
        "task": task, "inventory": inventory, "feedback_label_count": 0,
        "surviving_candidate_digests": [],
    }])
    assert summary["grammar_unrepresentable_task_count"] == 1
    assert summary["target_absent_due_grammar_limit_task_count"] == 1
    assert summary[
        "target_absent_despite_complete_representable_grammar_task_count"
    ] == 0
    assert summary["target_absent_due_search_budget_task_count"] == 0


def test_dynamic_inventory_uses_existing_signed_feedback_and_runner_replay():
    from work.binary_policy_history_acquisition import (
        advance_binary_policy_history_acquisition_session,
        begin_binary_policy_history_acquisition_session,
    )
    from work.binary_policy_history_baseline_scorer import (
        build_binary_policy_history_empty_history_selection,
        verify_binary_policy_history_feedback_receipt,
    )

    task = _task()
    inventory = build_matched_query_policy_inventory(task=task,
        query_probe_pool=[{"probe_id": "query-ba", "input": "ba"},
            {"probe_id": "query-ab", "input": "ab"}],
        maximum_support_fit_candidates=3, max_feedback_labels=1)
    verified = verify_matched_query_policy_inventory(task=task,
        inventory=inventory)
    policy_id = QUERY_POLICY_MAX_ENTROPY
    arm = verified["arm_inputs"][policy_id]
    freeze_digest = "sha256:" + "a" * 64
    selection, _, _, _ = build_binary_policy_history_empty_history_selection(
        candidates=arm["candidates"],
        acquisition_probe_pool=arm["acquisition_probe_pool"], task=task,
        freeze_digest=freeze_digest, default_strategy_id=policy_id)
    selection_digest = selection["selection_receipt_digest"]
    session = begin_binary_policy_history_acquisition_session(
        task_digest=inventory["task_digest"],
        task_family_id=inventory["task_family_id"],
        candidates=arm["candidates"],
        acquisition_probe_pool=arm["acquisition_probe_pool"],
        selected_query_policy_id=policy_id,
        policy_selection_receipt_digest=selection_digest,
        max_feedback_labels=1)
    pending = advance_binary_policy_history_acquisition_session(
        session=session)
    assert pending["feedback_request"] is not None

    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol_digest = "sha256:" + "b" * 64
    scorer_digest = "sha256:" + "c" * 64
    signing_key_id = "native-query-test-key"
    oracle_packet = create_matched_query_policy_feedback_packet(task=task,
        inventory=inventory, freeze_digest=freeze_digest,
        selected_query_policy_id=policy_id,
        policy_selection_receipt_digest=selection_digest,
        query=pending["feedback_request"]["query"], sequence_index=0,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest,
        signing_key_id=signing_key_id, signer=private_key.sign,
        public_key=public_key)
    assert oracle_packet["raw_target_output_released"] is False
    assert set(oracle_packet["feedback"]) == {
        "target_output_matches_prediction", "evidence_ref"}
    assert "target_output_value" not in oracle_packet["receipt"]["bindings"]

    def verify(*, evidence_ref, expected_bindings):
        return verify_binary_policy_history_feedback_receipt(
            evidence_ref=evidence_ref, expected_bindings=expected_bindings,
            receipt=oracle_packet["receipt"], protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest,
            signing_key_id=signing_key_id, public_key=public_key)

    advanced = advance_binary_policy_history_acquisition_session(
        session=pending["session"],
        feedback=oracle_packet["feedback"],
        feedback_evidence_verifier=verify)
    assert advanced["response"]["status"] in {"candidate", "abstained"}
    assert advanced["acquisition_receipt"]["feedback_label_count"] == 1


def test_frozen_bundle_verifies_global_query_disjointness_and_bindings():
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    first = _task()
    second = _task()
    second.update({"task_id": "query-pilot-cpu-fixture-v2",
        "custody_nonce": "3" * 64,
        "recurrence_context_id": "ctx_" + "4" * 64})
    pools = {
        boolean_procedure_task_digest(task=first): [
            {"probe_id": "first-query", "input": "x y"}],
        boolean_procedure_task_digest(task=second): [
            {"probe_id": "second-query", "input": "x z"}],
    }
    bundle = freeze_matched_query_policy_pilot_bundle(tasks=[first, second],
        query_probe_pools=pools, maximum_support_fit_candidates=3,
        max_feedback_labels=1, max_candidate_evaluations=5000,
        protocol_digest="sha256:" + "a" * 64,
        scorer_software_digest=current_query_policy_pilot_scorer_digest(),
        signing_key_id="native-query-test-key")
    verified = verify_matched_query_policy_pilot_bundle(bundle=bundle)
    assert verified["task_count"] == 2
    assert verified["global_query_task_disjointness_verified"] is True
    assert verified["query_arm_eligible_task_count"] == 2


def test_frozen_bundle_rejects_query_overlap_across_different_tasks():
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    first = _task()
    second = _task()
    second.update({"task_id": "query-pilot-cpu-fixture-v2",
        "custody_nonce": "3" * 64,
        "recurrence_context_id": "ctx_" + "4" * 64})
    pools = {
        boolean_procedure_task_digest(task=first): [
            {"probe_id": "first-query", "input": "shared query"}],
        boolean_procedure_task_digest(task=second): [
            {"probe_id": "second-query", "input": "shared query"}],
    }
    with pytest.raises(ValueError,
            match="query_policy_pilot_freeze_global_input_overlap"):
        freeze_matched_query_policy_pilot_bundle(tasks=[first, second],
            query_probe_pools=pools, maximum_support_fit_candidates=3,
            max_feedback_labels=1, max_candidate_evaluations=5000,
            protocol_digest="sha256:" + "a" * 64,
            scorer_software_digest=current_query_policy_pilot_scorer_digest(),
            signing_key_id="native-query-test-key")


def test_oracle_packet_route_replays_query_against_sealed_dynamic_bundle():
    from tools.score_boolean_procedure_cycle_packets import (
        _process_native_query_policy_pilot_feedback,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )
    from work.binary_policy_history_acquisition import (
        advance_binary_policy_history_acquisition_session,
        begin_binary_policy_history_acquisition_session,
    )
    from work.binary_policy_history_baseline_scorer import (
        build_binary_policy_history_empty_history_selection,
        verify_binary_policy_history_feedback_receipt,
    )

    task = _task()
    task_digest = boolean_procedure_task_digest(task=task)
    bundle = freeze_matched_query_policy_pilot_bundle(tasks=[task],
        query_probe_pools={task_digest: [
            {"probe_id": "query-ba", "input": "ba"},
            {"probe_id": "query-ab", "input": "ab"}]},
        maximum_support_fit_candidates=3, max_feedback_labels=1,
        max_candidate_evaluations=5000,
        protocol_digest="sha256:" + "a" * 64,
        scorer_software_digest=current_query_policy_pilot_scorer_digest(),
        signing_key_id="native-query-test-key")
    inventory = bundle["inventories"][0]
    policy_id = QUERY_POLICY_MAX_ENTROPY
    arm = verify_matched_query_policy_inventory(task=task,
        inventory=inventory)["arm_inputs"][policy_id]
    selection, _, _, _ = build_binary_policy_history_empty_history_selection(
        candidates=arm["candidates"],
        acquisition_probe_pool=arm["acquisition_probe_pool"], task=task,
        freeze_digest=bundle["freeze"]["freeze_digest"],
        default_strategy_id=policy_id)
    selection_digest = selection["selection_receipt_digest"]
    pending = advance_binary_policy_history_acquisition_session(session=(
        begin_binary_policy_history_acquisition_session(
            task_digest=task_digest, task_family_id=task["task_family_id"],
            candidates=arm["candidates"],
            acquisition_probe_pool=arm["acquisition_probe_pool"],
            selected_query_policy_id=policy_id,
            policy_selection_receipt_digest=selection_digest,
            max_feedback_labels=1)))
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    request = {
        "schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_feedback",
        "freeze_digest": bundle["freeze"]["freeze_digest"],
        "task_digest": task_digest, "task_family_id": task["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": selection_digest,
        "sequence_index": 0,
        "query": pending["feedback_request"]["query"],
    }
    packet = _process_native_query_policy_pilot_feedback(request=request,
        bundle=bundle, key=private_key, signing_key_id="native-query-test-key")
    receipt = packet["feedback_packet"]["receipt"]
    verified = verify_binary_policy_history_feedback_receipt(
        evidence_ref=packet["feedback_packet"]["feedback"]["evidence_ref"],
        expected_bindings=receipt["bindings"], receipt=receipt,
        protocol_digest=bundle["freeze"]["protocol_digest"],
        scorer_software_digest=bundle["freeze"]["scorer_software_digest"],
        signing_key_id="native-query-test-key", public_key=public_key)
    assert verified["verified"] is True
    assert packet["history_condition"] == "no-history"
    assert packet["target_output_value_accessed"] is False


def test_oracle_loader_resolves_dynamic_bundle_by_freeze_digest(
        monkeypatch, tmp_path):
    import json

    import tools.score_boolean_procedure_cycle_packets as packets
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    task = _task()
    task_digest = boolean_procedure_task_digest(task=task)
    bundle = freeze_matched_query_policy_pilot_bundle(tasks=[task],
        query_probe_pools={task_digest: [
            {"probe_id": "query-ba", "input": "ba"}]},
        maximum_support_fit_candidates=3, max_feedback_labels=1,
        max_candidate_evaluations=5000,
        protocol_digest="sha256:" + "a" * 64,
        scorer_software_digest=current_query_policy_pilot_scorer_digest(),
        signing_key_id="native-query-test-key")
    path = tmp_path / "native-query-policy-pilot-bundle-0123456789abcdef.json"
    path.write_text(json.dumps(bundle), encoding="utf-8")
    monkeypatch.setattr(packets, "PRIVATE", tmp_path)
    monkeypatch.setattr(packets, "BASELINE_BUNDLE_PATH",
        tmp_path / "missing-binary-history-baseline-bundle.json")
    monkeypatch.setattr(packets, "_read_json",
        lambda *, path, owner, group, mode: json.loads(path.read_text(
            encoding="utf-8")))

    loaded = packets._load_binary_history_bundle_for_freeze(
        freeze_digest=bundle["freeze"]["freeze_digest"])
    assert loaded == bundle
