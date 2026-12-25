from __future__ import annotations

import copy
import hashlib
import json

import pytest

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_feedback_attributed_strategy_outcome_receipt,
    build_strategy_feedback_trace_receipt,
    build_strategy_execution_receipt,
    build_strategy_outcome_receipt_bundle,
    reverify_receipt_bound_strategy_selection,
    select_strategy_from_verified_receipt_bundles,
    verify_feedback_attributed_strategy_outcome_receipt,
    verify_strategy_feedback_event_capture_payload,
    verify_strategy_feedback_trace_receipt,
    verify_strategy_outcome_receipt_bundle,
)

pytestmark = pytest.mark.no_legacy_skip


def test_event_capture_accepts_only_answer_free_observer_details():
    capture = StrategyFeedbackEventCapture(maximum_events=5)
    capture("pair_evaluation", {"pair_index": 0,
        "first_skill_digest": _digest("left"),
        "second_skill_digest": _digest("right")})
    capture("source_feedback_label", {"feedback_index": 0,
        "input_digest": _digest("input"),
        "expected_output_digest": _digest("expected-output"),
        "recurrence_context_id": "ctx_" + "a" * 64})
    capture("candidate_example_evaluation", {
        "candidate_digest": _digest("candidate"), "feedback_index": 0})
    capture("selection_work_unit", {"work_kind": "verified_history_outcome",
        "record_digest": _digest("history-record")})
    capture("qualification", {"program_digest": _digest("program"),
        "target_task_digest": _digest("target"),
        "qualification_evidence_digest": _digest("score-receipt"),
        "qualification_probe_count": 3})

    payload = capture.evidence_payload()
    assert len(capture.event_rows()) == 5
    assert payload["event_rows"] == capture.event_rows()
    assert payload["answer_values_recorded"] is False
    assert payload["heldout_answers_accessed"] is False
    assert "expected-output" not in json.dumps(payload)
    assert payload["payload_digest"] == _digest({key: value
        for key, value in payload.items() if key != "payload_digest"})
    assert verify_strategy_feedback_event_capture_payload(payload) == payload


def test_event_capture_rejects_raw_or_unrecognized_detail_fields():
    capture = StrategyFeedbackEventCapture()
    with pytest.raises(ValueError,
            match="strategy_feedback_event_capture_detail_invalid"):
        capture("pair_evaluation", {"pair_index": 0,
            "first_skill_digest": _digest("left"),
            "second_skill_digest": _digest("right"),
            "answer": "raw answer must not be stored"})


def test_event_capture_binds_history_prefix_recheck_costs():
    capture = StrategyFeedbackEventCapture()
    capture("history_prefix_recheck", {
        "prefix_digest": _digest("history-prefix"),
        "bundle_count": 3, "elapsed_ns": 456})
    payload = capture.evidence_payload()
    assert verify_strategy_feedback_event_capture_payload(payload) == payload
    with pytest.raises(ValueError,
            match="strategy_feedback_event_capture_detail_invalid"):
        capture("history_prefix_recheck", {
            "prefix_digest": _digest("history-prefix"),
            "bundle_count": True, "elapsed_ns": 456})


def test_event_capture_payload_verifier_rejects_tampered_details():
    capture = StrategyFeedbackEventCapture()
    capture("source_feedback_label", {"feedback_index": 0,
        "input_digest": _digest("input"),
        "expected_output_digest": _digest("expected-output"),
        "recurrence_context_id": "ctx_" + "a" * 64})
    tampered = copy.deepcopy(capture.evidence_payload())
    tampered["event_records"][0]["details"]["input_digest"] = _digest(
        "different-input")
    with pytest.raises(ValueError,
            match="strategy_feedback_event_capture_digest_mismatch"):
        verify_strategy_feedback_event_capture_payload(tampered)


def test_outcome_bundle_binds_captured_payload_to_verified_trace():
    capture = StrategyFeedbackEventCapture()
    capture("pair_evaluation", {"pair_index": 0,
        "first_skill_digest": _digest("left"),
        "second_skill_digest": _digest("right")})
    capture("source_feedback_label", {"feedback_index": 0,
        "input_digest": _digest("input"),
        "expected_output_digest": _digest("expected"),
        "recurrence_context_id": "ctx_" + "a" * 64})
    payload = capture.evidence_payload()
    trace = build_strategy_feedback_trace_receipt(
        record_id="captured-replay", strategy_id="strategy-a",
        strategy_revision_digest=_digest("strategy-a-v1"),
        source_task_digest=_digest("task"),
        task_profile_digest=_digest("profile"),
        procedure_archive_digest=_digest("archive"),
        event_rows=payload["event_rows"],
        evidence_ref={"evidence_id": "capture-payload-v1",
            "evidence_digest": payload["payload_digest"],
            "evidence_type": "verified_strategy_feedback_trace"},
        evidence_verifier=_proof)
    execution = _execution(trace)
    bundle = build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof,
        execution_receipt=execution,
        execution_evidence_verifier=_proof,
        termination_status="qualified",
        outcome_evidence_ref={"evidence_id": "capture-outcome-v1",
            "evidence_digest": _digest("capture-outcome"),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualified_procedure_digest=_digest("qualified"),
        event_capture_payload=payload)

    assert bundle["schema_version"] == (
        "sentientos.strategy_outcome_receipt_bundle:v2")
    assert bundle["event_capture_payload"] == payload
    assert verify_strategy_outcome_receipt_bundle(
        bundle=bundle, feedback_trace_evidence_verifier=_proof,
        execution_evidence_verifier=_proof,
        outcome_evidence_verifier=_proof) == bundle
    tampered = copy.deepcopy(bundle)
    tampered["event_capture_payload"]["event_rows"][0]["event_kind"] = (
        "source_feedback_label")
    with pytest.raises(ValueError,
            match="strategy_feedback_event_capture_payload_mismatch"):
        verify_strategy_outcome_receipt_bundle(
            bundle=tampered, feedback_trace_evidence_verifier=_proof,
            execution_evidence_verifier=_proof,
            outcome_evidence_verifier=_proof)


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _trace(*, record_id="replay-1", strategy_id="strategy-a",
        task_id="source-task-1", event_rows=None, verifier=_proof):
    return build_strategy_feedback_trace_receipt(
        record_id=record_id, strategy_id=strategy_id,
        strategy_revision_digest=_digest(strategy_id + "-v1"),
        source_task_digest=_digest(task_id),
        task_profile_digest=_digest("profile-1"),
        procedure_archive_digest=_digest("archive-1"),
        event_rows=event_rows if event_rows is not None else [
            {"event_index": 0, "event_digest": _digest("event-0"),
                "event_kind": "pair_evaluation", "occurred": True},
            {"event_index": 1, "event_digest": _digest("event-1"),
                "event_kind": "candidate_example_evaluation",
                "occurred": True},
            {"event_index": 2, "event_digest": _digest("event-2"),
                "event_kind": "source_feedback_label", "occurred": True},
            {"event_index": 3, "event_digest": _digest("event-3"),
                "event_kind": "source_feedback_label", "occurred": True},
            {"event_index": 4, "event_digest": _digest("event-4"),
                "event_kind": "source_feedback_label", "occurred": False},
            {"event_index": 5, "event_digest": _digest("event-5"),
                "event_kind": "selection_work_unit", "occurred": True},
            {"event_index": 6, "event_digest": _digest("event-6"),
                "event_kind": "qualification", "occurred": True},
        ],
        evidence_ref={"evidence_id": "trace-" + record_id,
            "evidence_digest": _digest("runner-trace-" + record_id),
            "evidence_type": "verified_strategy_feedback_trace"},
        evidence_verifier=verifier)


def _execution(trace, *, verifier=_proof):
    return build_strategy_execution_receipt(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=trace["source_task_digest"],
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        event_rows_digest=trace["event_rows_digest"], elapsed_ns=100,
        peak_memory_bytes=200,
        evidence_ref={"evidence_id": "execution-" + trace["record_id"],
            "evidence_digest": _digest("execution-receipt-"
                + trace["record_id"]),
            "evidence_type": "verified_strategy_execution_receipt"},
        evidence_verifier=verifier)


def _outcome(*, feedback_count=2):
    return build_acquisition_strategy_outcome_record(
        record_id="replay-1", strategy_id="strategy-a",
        strategy_revision_digest=_digest("strategy-a-v1"),
        source_task_digest=_digest("source-task-1"),
        task_profile_digest=_digest("profile-1"),
        procedure_archive_digest=_digest("archive-1"),
        termination_status="qualified", pair_evaluations=1,
        candidate_example_evaluations=1,
        feedback_label_count=feedback_count, selection_work_units=1,
        elapsed_ns=100, peak_memory_bytes=200,
        evidence_ref={"evidence_id": "score-1",
            "evidence_digest": _digest("score-receipt-1"),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=_proof)


def _bundle(*, record_id, strategy_id, task_id, status,
        expose_target_identity=False):
    trace = _trace(record_id=record_id, strategy_id=strategy_id,
        task_id=task_id)
    return build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof,
        execution_receipt=_execution(trace), execution_evidence_verifier=_proof,
        termination_status=status,
        outcome_evidence_ref={"evidence_id": "score-" + record_id,
            "evidence_digest": _digest("score-receipt-" + record_id),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualified_procedure_digest=(
            _digest("qualified-" + record_id)
            if status == "qualified" and expose_target_identity
            else None))


def test_trace_derives_count_only_from_delivered_source_labels():
    trace = _trace()
    assert trace["feedback_label_count"] == 2
    assert trace["event_count"] == 7
    assert trace["cost_counts"] == {
        "pair_evaluations": 1,
        "candidate_example_evaluations": 1,
        "feedback_label_count": 2,
        "selection_work_units": 1,
    }
    assert trace["answer_values_recorded"] is False
    assert trace["heldout_answers_accessed"] is False
    assert all(set(row) == {"event_index", "event_digest", "event_kind",
        "occurred"} for row in trace["event_rows"])


def test_trace_rejects_duplicate_event_digests():
    rows = [
        {"event_index": 0, "event_digest": _digest("same"),
            "event_kind": "source_feedback_label", "occurred": True},
        {"event_index": 1, "event_digest": _digest("same"),
            "event_kind": "source_feedback_label", "occurred": True},
    ]
    with pytest.raises(ValueError, match="event_invalid"):
        _trace(event_rows=rows)


def test_trace_rejects_answer_bearing_or_unknown_event_rows():
    rows = [{"event_index": 0, "event_digest": _digest("event"),
        "event_kind": "source_feedback_label", "occurred": True,
        "answer": 42}]
    with pytest.raises(ValueError, match="event_invalid"):
        _trace(event_rows=rows)


def test_trace_verification_detects_mutated_event_count():
    trace = _trace()
    trace["feedback_label_count"] = 3
    with pytest.raises(ValueError, match="digest_mismatch"):
        verify_strategy_feedback_trace_receipt(receipt=trace,
            evidence_verifier=_proof)


def test_attribution_binds_outcome_to_trace_and_reverifies_both():
    outcome = _outcome()
    trace = _trace()
    receipt = build_feedback_attributed_strategy_outcome_receipt(
        outcome_record=outcome, outcome_evidence_verifier=_proof,
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof)
    verified = verify_feedback_attributed_strategy_outcome_receipt(
        receipt=receipt, outcome_record=outcome,
        outcome_evidence_verifier=_proof, feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof)
    assert verified["feedback_label_count"] == 2
    assert verified["outcome_record_digest"] == outcome["record_digest"]
    assert verified["feedback_trace_digest"] == trace["record_digest"]
    assert verified["authority"] is False


def test_attribution_rejects_count_mismatch():
    with pytest.raises(ValueError, match="attribution_mismatch"):
        build_feedback_attributed_strategy_outcome_receipt(
            outcome_record=_outcome(feedback_count=3),
            outcome_evidence_verifier=_proof,
            feedback_trace_receipt=_trace(),
            feedback_trace_evidence_verifier=_proof)


def test_attribution_rejects_replay_or_strategy_mismatch():
    outcome = _outcome()
    trace = copy.deepcopy(_trace())
    trace["record_id"] = "other-replay"
    # The mutation also invalidates the bound trace digest and evidence proof.
    with pytest.raises(ValueError):
        build_feedback_attributed_strategy_outcome_receipt(
            outcome_record=outcome, outcome_evidence_verifier=_proof,
            feedback_trace_receipt=trace,
            feedback_trace_evidence_verifier=_proof)


def test_trace_requires_independent_verifier_binding():
    def wrong_proof(*, evidence_ref, expected_bindings):
        proof = _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "feedback_label_count": expected_bindings["feedback_label_count"] + 1}
        return proof

    with pytest.raises(ValueError, match="trace_unverified"):
        _trace(verifier=wrong_proof)


def test_outcome_bundle_derives_every_cost_from_verified_receipts():
    trace = _trace()
    execution = _execution(trace)
    bundle = build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof,
        execution_receipt=execution, execution_evidence_verifier=_proof,
        termination_status="qualified",
        outcome_evidence_ref={"evidence_id": "score-1",
            "evidence_digest": _digest("score-receipt-1"),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualified_procedure_digest=_digest("qualified-procedure"))
    outcome = bundle["outcome_record"]
    assert outcome["pair_evaluations"] == 1
    assert outcome["candidate_example_evaluations"] == 1
    assert outcome["feedback_label_count"] == 2
    assert outcome["selection_work_units"] == 1
    assert outcome["elapsed_ns"] == 100
    assert outcome["peak_memory_bytes"] == 200
    assert bundle["all_costs_receipt_derived"] is True
    assert bundle["authority"] is False
    assert verify_strategy_outcome_receipt_bundle(bundle=bundle,
        feedback_trace_evidence_verifier=_proof,
        execution_evidence_verifier=_proof,
        outcome_evidence_verifier=_proof) == bundle


def test_outcome_bundle_verification_rejects_tampered_cost():
    trace = _trace()
    bundle = build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof,
        execution_receipt=_execution(trace),
        execution_evidence_verifier=_proof,
        termination_status="qualified",
        outcome_evidence_ref={"evidence_id": "score-1",
            "evidence_digest": _digest("score-receipt-1"),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualified_procedure_digest=_digest("qualified-procedure"))
    bundle["outcome_record"]["pair_evaluations"] = 2
    with pytest.raises(ValueError):
        verify_strategy_outcome_receipt_bundle(bundle=bundle,
            feedback_trace_evidence_verifier=_proof,
            execution_evidence_verifier=_proof,
            outcome_evidence_verifier=_proof)


def test_outcome_bundle_rejects_execution_receipt_for_another_trace():
    trace = _trace()
    execution = _execution(trace)
    execution["event_rows_digest"] = _digest("different-trace")
    with pytest.raises(ValueError, match="digest_mismatch"):
        build_strategy_outcome_receipt_bundle(
            feedback_trace_receipt=trace,
            feedback_trace_evidence_verifier=_proof,
            execution_receipt=execution,
            execution_evidence_verifier=_proof,
            termination_status="qualified",
            outcome_evidence_ref={"evidence_id": "score-1",
                "evidence_digest": _digest("score-receipt-1"),
                "evidence_type": "independently_scored_strategy_outcome"},
            outcome_evidence_verifier=_proof,
            qualified_procedure_digest=_digest("qualified-procedure"))


def test_receipt_bundles_feed_existing_history_selector():
    revisions = {strategy: _digest(strategy + "-v1")
        for strategy in ("strategy-a", "strategy-b")}
    bundles = [
        _bundle(record_id="a-1", strategy_id="strategy-a",
            task_id="task-a-1", status="qualified"),
        _bundle(record_id="a-2", strategy_id="strategy-a",
            task_id="task-a-2", status="qualified"),
        _bundle(record_id="b-1", strategy_id="strategy-b",
            task_id="task-b-1", status="failed"),
        _bundle(record_id="b-2", strategy_id="strategy-b",
            task_id="task-b-2", status="failed"),
    ]
    selection_inputs = {
        "strategy_revision_digests": revisions,
        "default_strategy_id": "strategy-b",
        "task_profile_digest": _digest("profile-1"),
        "procedure_archive_digest": _digest("archive-1"),
        "outcome_receipt_bundles": bundles,
        "history_inventory_evidence_ref": {
            "evidence_id": "inventory-1",
            "evidence_digest": _digest("inventory-1"),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "history_inventory_verifier": _proof,
        "outcome_evidence_verifier": _proof,
        "feedback_trace_evidence_verifier": _proof,
        "execution_evidence_verifier": _proof,
    }
    selection = select_strategy_from_verified_receipt_bundles(
        **selection_inputs)
    assert selection["selection_record"]["selected_strategy_id"] == "strategy-a"
    assert selection["selection_record"]["history_record_count"] == 4
    assert len(selection["receipt_bundle_digests"]) == 4
    assert reverify_receipt_bound_strategy_selection(
        selection_receipt=selection, **selection_inputs) == selection


def test_receipt_bound_selection_rejects_duplicate_records():
    bundle = _bundle(record_id="duplicate", strategy_id="strategy-a",
        task_id="task-a", status="qualified")
    with pytest.raises(ValueError, match="duplicate_record"):
        select_strategy_from_verified_receipt_bundles(
            strategy_revision_digests={"strategy-a": _digest("strategy-a-v1")},
            default_strategy_id="strategy-a",
            task_profile_digest=_digest("profile-1"),
            procedure_archive_digest=_digest("archive-1"),
            outcome_receipt_bundles=[bundle, bundle],
            history_inventory_evidence_ref={"evidence_id": "inventory-1",
                "evidence_digest": _digest("inventory-1"),
                "evidence_type": "frozen_strategy_outcome_inventory"},
            history_inventory_verifier=_proof,
            outcome_evidence_verifier=_proof,
            feedback_trace_evidence_verifier=_proof,
            execution_evidence_verifier=_proof)


def test_receipt_bound_selection_rejects_outcomes_with_target_identity():
    bundle = _bundle(record_id="identity-bearing", strategy_id="strategy-a",
        task_id="task-a", status="qualified", expose_target_identity=True)

    def verifier_must_not_receive_target_identity(**_kwargs):
        raise AssertionError("target identity reached receipt verification")

    with pytest.raises(ValueError,
            match="receipt_bound_strategy_history_target_identity_exposed"):
        select_strategy_from_verified_receipt_bundles(
            strategy_revision_digests={"strategy-a": _digest("strategy-a-v1")},
            default_strategy_id="strategy-a",
            task_profile_digest=_digest("profile-1"),
            procedure_archive_digest=_digest("archive-1"),
            outcome_receipt_bundles=[bundle],
            history_inventory_evidence_ref={"evidence_id": "inventory-1",
                "evidence_digest": _digest("inventory-1"),
                "evidence_type": "frozen_strategy_outcome_inventory"},
            history_inventory_verifier=(
                verifier_must_not_receive_target_identity),
            outcome_evidence_verifier=(
                verifier_must_not_receive_target_identity),
            feedback_trace_evidence_verifier=(
                verifier_must_not_receive_target_identity),
            execution_evidence_verifier=(
                verifier_must_not_receive_target_identity))
