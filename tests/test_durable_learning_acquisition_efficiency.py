from __future__ import annotations

import base64
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
)
from sentientos.durable_developmental_learning_experiment import (
    DURABLE_LEARNING_SCORING_RUBRIC_DIGEST,
    DurableDevelopmentalLearningProtocolStore,
    DurableDevelopmentalLearningRunner,
    _PROTOCOL_SCHEMA_V5,
    _fixture_plan,
    _build_durable_learning_protocol_artifact,
    create_durable_learning_score_attestation,
    evaluate_durable_learning_acquisition_efficiency_prefix,
    make_durable_learning_outcome,
    make_durable_learning_acquisition_efficiency_plan,
    make_durable_learning_feedback_record,
    verify_durable_learning_acquisition_efficiency_plan,
    verify_durable_learning_outcome,
    verify_durable_learning_acquisition_efficiency_terminal_decision,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_strategy_feedback_trace_receipt,
    build_strategy_execution_receipt,
    build_strategy_outcome_receipt_bundle,
    select_strategy_from_verified_receipt_bundles,
)
import sentientos.durable_developmental_learning_experiment as durable_learning
import work.support_fit_history_selection as support_fit_history_selection

pytestmark = pytest.mark.no_legacy_skip

_CONDITIONS = (
    "relevant_experience_available",
    "relevant_experience_withheld",
)
_FEEDBACK_POLICY_DIGEST = "a" * 64


def _strategy_evidence_proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _strategy_receipt_bundle(task_digest: str, *,
        candidate_selection_digest: str | None = None) -> dict[str, Any]:
    from sentientos.local_model_authority import digest_payload
    def tagged(value: Any) -> str:
        return "sha256:" + digest_payload(value)
    capture = StrategyFeedbackEventCapture()
    capture("source_feedback_label", {"feedback_index": 0,
        "input_digest": tagged({"input": "source"}),
        "expected_output_digest": tagged({"expected": "target"}),
        "recurrence_context_id": "ctx_" + "a" * 64})
    payload = capture.evidence_payload()
    trace = build_strategy_feedback_trace_receipt(
        record_id="strategy-history-source-1", strategy_id="strategy-test",
        strategy_revision_digest=tagged({"revision": 1}),
        source_task_digest=task_digest,
        task_profile_digest=tagged({"profile": 1}),
        procedure_archive_digest=tagged({"archive": 1}),
        event_rows=payload["event_rows"],
        evidence_ref={"evidence_id": "strategy-event-payload-1",
            "evidence_digest": payload["payload_digest"],
            "evidence_type": "verified_strategy_feedback_trace"},
        evidence_verifier=_strategy_evidence_proof)
    execution = build_strategy_execution_receipt(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=task_digest,
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        event_rows_digest=trace["event_rows_digest"], elapsed_ns=100,
        peak_memory_bytes=256,
        evidence_ref={"evidence_id": "strategy-execution-1",
            "evidence_digest": tagged({"execution": 1}),
            "evidence_type": "verified_strategy_execution_receipt"},
        evidence_verifier=_strategy_evidence_proof)
    return build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_receipt=execution,
        execution_evidence_verifier=_strategy_evidence_proof,
        termination_status="failed",
        outcome_evidence_ref={"evidence_id": "strategy-score-1",
            "evidence_digest": tagged({"score": 1}),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_strategy_evidence_proof,
        event_capture_payload=payload,
        candidate_selection_digest=candidate_selection_digest)


def _protocol(*, scorer_public_key: bytes | None = None) -> dict[str, Any]:
    acquisition = [
        ObjectivePredictionTask(2, 1, 101),
        ObjectivePredictionTask(3, 2, 102),
    ]
    delayed = [
        ObjectivePredictionTask(2, 1, 201),
        ObjectivePredictionTask(3, 2, 202),
    ]
    tasks_by_phase = {"acquisition": acquisition, "delayed_probe": delayed}
    prompt_bindings: dict[str, dict[str, dict[str, str]]] = {}
    for phase, tasks in tasks_by_phase.items():
        bindings = {
            task.public_descriptor()["task_digest"]:
                (f"{len(phase):02x}" * 32)
            for task in tasks
        }
        prompt_bindings[phase] = {
            condition: dict(bindings) for condition in _CONDITIONS
        }

    scorer_public_key = base64.urlsafe_b64encode(
        bytes(range(32)) if scorer_public_key is None else scorer_public_key).decode(
        "ascii").rstrip("=")
    return _build_durable_learning_protocol_artifact(
        acquisition_tasks=acquisition,
        delayed_probe_tasks=delayed,
        baseline_history_state_digest="sha256:" + "b" * 64,
        acquisition_experience_digests=["sha256:" + "c" * 64],
        feedback_policy_digest=_FEEDBACK_POLICY_DIGEST,
        prompt_digest_bindings=prompt_bindings,
        software_revision_digest="d" * 64,
        serving_model_identity={"fixture": "deterministic-test-only"},
        scorer_public_key=scorer_public_key,
        scorer_software_digest="e" * 64,
        generation_config_digest="f" * 64,
        scoring_rubric_digest=DURABLE_LEARNING_SCORING_RUBRIC_DIGEST,
        minimum_delay_seconds=1,
        protocol_nonce="1" * 64,
        _protocol_schema=_PROTOCOL_SCHEMA_V5,
    )


def _feedback_by_task(protocol: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {
        task_digest: [
            make_durable_learning_feedback_record(
                source_id=f"feedback-{index}-a",
                feedback_policy_digest=_FEEDBACK_POLICY_DIGEST,
                content={"result": "incorrect", "sequence": 1},
            ),
            *(
                [make_durable_learning_feedback_record(
                    source_id=f"feedback-{index}-b",
                    feedback_policy_digest=_FEEDBACK_POLICY_DIGEST,
                    content={"result": "correct", "sequence": 2},
                )]
                if index == 0 else []
            ),
        ]
        for index, task_digest in enumerate(protocol["acquisition_task_digests"])
    }


def _plan(protocol: dict[str, Any]) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    feedback = _feedback_by_task(protocol)
    plan = make_durable_learning_acquisition_efficiency_plan(
        protocol=protocol,
        feedback_records_by_task=feedback,
        feedback_policy_preflight=lambda **_kwargs: True,
        mastery_accuracy_basis_points=9_000,
        minimum_task_count=1,
        maximum_task_count=2,
    )
    return plan, feedback


def test_efficiency_plan_binds_feedback_per_task_and_round_trips_immutably(
        tmp_path: Any) -> None:
    protocol = _protocol()
    plan, feedback = _plan(protocol)
    checked = verify_durable_learning_acquisition_efficiency_plan(
        protocol=protocol, plan=plan)
    assert checked == plan
    assert [len(feedback[task]) for task in plan["task_digests"]] == [2, 1]
    assert [len(plan["feedback_digests_by_task"][task])
        for task in plan["task_digests"]] == [2, 1]

    class _ReceiptVerifier:
        def __call__(self, **_kwargs: Any) -> dict[str, Any]:
            return {}

        @staticmethod
        def verify_feedback_batch(**_kwargs: Any) -> bool:
            return True

    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=_ReceiptVerifier())
    store.persist(protocol)
    plan_id = store.persist_acquisition_efficiency_plan(
        protocol=protocol, plan=plan, feedback_records_by_task=feedback)
    assert plan_id == plan["plan_id"]
    assert store.load_acquisition_efficiency_plan(
        protocol=protocol, plan_id=plan_id) == plan
    # Exercise the second content-addressed artifact prefix used by the same
    # governed run store, without pretending this fixture is a valid decision.
    store._store._write_immutable(
        store._store.runs /
        ("devexp-durable-learning-efficiency-decision-" + "f" * 24 + ".json"),
        {"authority": False},
    )

    tampered = {**plan, "minimum_task_count": 2}
    with pytest.raises(ValueError):
        store.persist_acquisition_efficiency_plan(
            protocol=protocol, plan=tampered,
            feedback_records_by_task=feedback)


def test_strategy_outcome_bundle_persists_with_exact_durable_task_linkage(
        tmp_path: Any) -> None:
    signing_key = Ed25519PrivateKey.generate()
    public_key = signing_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol = _protocol(scorer_public_key=public_key)
    task_digest = protocol["acquisition_task_digests"][0]
    condition = _CONDITIONS[0]
    output = '{"answers":[203,205]}'
    feedback = _feedback_by_task(protocol)[task_digest]
    feedback_digests = [row["feedback_digest"] for row in feedback]
    feedback_refs = [{"source_id": row["feedback_source_id"],
        "feedback_digest": row["feedback_digest"]} for row in feedback]

    class _ReceiptVerifier:
        def __call__(self, **kwargs: Any) -> dict[str, Any]:
            return {
                "receipt_identity_verified": True,
                "receipt_id": kwargs["receipt_id"],
                "receipt_digest": kwargs["receipt_digest"],
                "prompt_digest": kwargs["expected_prompt_digest"],
                "output_digest": kwargs["expected_output_digest"],
                "output_text": output,
                "retained_state_digest": kwargs["retained_state_digest"],
                "retained_state_record_refs": [],
                "retained_state_digest_verified": True,
                "serving_model_identity_digest": protocol[
                    "serving_model_identity_digest"],
                "generation_config_digest": protocol[
                    "generation_config_digest"],
                "status": "admitted_completed",
                "output_truncated": False,
                "fallback_occurred": False,
                "event_time_verified": True,
                "event_time_posture": (
                    "invocation_receipt_observed_at_digest_bound"),
                "event_time": "2026-01-01T00:00:00Z",
                "probe_start_gate_id": kwargs["probe_start_gate_id"],
                "probe_start_gate_digest": kwargs[
                    "probe_start_gate_digest"],
                "feedback_policy_execution_verified": kwargs[
                    "feedback_policy_execution_verified"],
                "preceding_feedback_refs": feedback_refs,
                "prompt_content_verified": True,
                "history_absence_verified": False,
            }

    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=_ReceiptVerifier())
    store.persist(protocol)
    prompt_digest = protocol["prompt_digest_bindings"]["acquisition"][
        condition][task_digest]
    attempt_id = store.begin_invocation_attempt(protocol,
        phase="acquisition", condition=condition,
        task_digest=task_digest, prompt_digest=prompt_digest)
    from sentientos.developmental_model_replacement_experiment import (
        _objective_score,
    )
    from sentientos.local_model_authority import digest_payload
    task_row = next(row for row in protocol["acquisition_tasks"]
        if row["task_digest"] == task_digest)
    task_plan = _fixture_plan(protocol, task_row)
    output_digest = digest_payload({"output": output})
    score = _objective_score(task_plan, output, output_digest)
    attestation = create_durable_learning_score_attestation(
        protocol=protocol, task_plan=task_plan, output_digest=output_digest,
        score=score, signer=signing_key.sign)
    durable_outcome = make_durable_learning_outcome(protocol=protocol,
        phase="acquisition", condition=condition, task_digest=task_digest,
        prompt_digest=prompt_digest, invocation_attempt_id=attempt_id,
        invocation_receipt_id="lmrec-" + "b" * 24,
        invocation_receipt_digest="c" * 64,
        invocation_receipt_verifier=store._receipt_verifier,
        score=score, scorer_attestation=attestation,
        retained_state_digest=protocol["baseline_history_state_digest"],
        available_experience_digests=list(
            protocol["acquisition_experience_digests"]),
        preceding_feedback_digests=feedback_digests, output=output)
    store.persist_outcome(protocol, durable_outcome)
    assert durable_outcome["feedback_policy_execution_verified"] is True
    assert durable_outcome["preceding_feedback_refs"] == feedback_refs
    tampered_outcome = {**durable_outcome,
        "preceding_feedback_refs": [{"source_id": "other-source",
            "feedback_digest": feedback_digests[0]}, *feedback_refs[1:]]}
    with pytest.raises(ValueError,
            match="durable_learning_outcome_feedback_ref_mismatch"):
        verify_durable_learning_outcome(protocol, tampered_outcome,
            invocation_receipt_verifier=store._receipt_verifier)
    bundle = _strategy_receipt_bundle(task_digest)
    arguments = {"protocol": protocol, "condition": _CONDITIONS[0],
        "durable_outcome_id": durable_outcome["outcome_id"],
        "receipt_bundle": bundle,
        "feedback_trace_evidence_verifier": _strategy_evidence_proof,
        "execution_evidence_verifier": _strategy_evidence_proof,
        "outcome_evidence_verifier": _strategy_evidence_proof}

    envelope = store.persist_strategy_outcome_receipt_bundle(**arguments)
    loaded = store.load_strategy_outcome_receipt_bundle(
        protocol=protocol, envelope_id=envelope["envelope_id"],
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof)
    assert loaded == envelope
    assert loaded["task_digest"] == task_digest
    assert loaded["invocation_receipt_id"] == durable_outcome[
        "invocation_receipt_id"]
    assert loaded["strategy_receipt_bundle"]["event_capture_payload"] == (
        bundle["event_capture_payload"])
    with pytest.raises(ValueError,
            match="durable_learning_strategy_receipt_outcome_binding_invalid"):
        store.persist_strategy_outcome_receipt_bundle(**{
            **arguments, "condition": _CONDITIONS[1]})


def test_procedural_strategy_bundle_persists_without_model_invocation(
        tmp_path: Any, monkeypatch: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    task_digest = protocol["acquisition_task_digests"][0]
    assert store.load_outcomes(protocol, phase="acquisition") == []
    assert store.load_procedural_strategy_history_receipt_bundles(
        protocol=protocol, condition=_CONDITIONS[0], history_task_digests=[],
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof) == []
    arguments = {"protocol": protocol, "condition": _CONDITIONS[0],
        "task_digest": task_digest,
        "receipt_bundle": _strategy_receipt_bundle(task_digest),
        "feedback_trace_evidence_verifier": _strategy_evidence_proof,
        "execution_evidence_verifier": _strategy_evidence_proof,
        "outcome_evidence_verifier": _strategy_evidence_proof}

    envelope = store.persist_procedural_strategy_outcome_receipt_bundle(
        **arguments)
    monkeypatch.setattr(support_fit_history_selection,
        "build_history_selected_support_fit_attempt_receipt_bundle",
        lambda **_kwargs: arguments["receipt_bundle"])
    attempt_envelope = store.persist_procedural_strategy_attempt(
        protocol=protocol, condition=_CONDITIONS[0],
        attempt_result={"source_task_digest": task_digest},
        history_selection_inputs={}, record_id="procedural-store-runner-v1",
        feedback_trace_evidence_ref={
            "evidence_id": "attempt-trace-v1",
            "evidence_digest": "sha256:" + "a" * 64,
            "evidence_type": "verified_strategy_feedback_trace"},
        execution_evidence_ref={
            "evidence_id": "attempt-execution-v1",
            "evidence_digest": "sha256:" + "b" * 64,
            "evidence_type": "verified_strategy_execution_receipt"},
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof)
    assert attempt_envelope == envelope
    loaded = store.load_procedural_strategy_outcome_receipt_bundle(
        protocol=protocol, envelope_id=envelope["envelope_id"],
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof)
    assert loaded == envelope
    assert loaded["task_digest"] == task_digest
    assert "durable_outcome_id" not in loaded
    assert store.load_outcomes(protocol, phase="acquisition") == []
    history_bundles = store.load_procedural_strategy_history_receipt_bundles(
        protocol=protocol, condition=_CONDITIONS[0],
        history_task_digests=[task_digest],
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof)
    assert history_bundles == [loaded["strategy_receipt_bundle"]]
    history_record = history_bundles[0]["outcome_record"]
    history_selection = select_strategy_from_verified_receipt_bundles(
        strategy_revision_digests={history_record["strategy_id"]:
            history_record["strategy_revision_digest"]},
        default_strategy_id=history_record["strategy_id"],
        task_profile_digest=history_record["task_profile_digest"],
        procedure_archive_digest=history_record["procedure_archive_digest"],
        outcome_receipt_bundles=history_bundles,
        history_inventory_evidence_ref={
            "evidence_id": "procedural-history-prefix-v1",
            "evidence_digest": "sha256:" + "9" * 64,
            "evidence_type": "frozen_strategy_outcome_inventory"},
        history_inventory_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof,
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof)
    assert history_selection["selection_record"]["selected_strategy_id"] == (
        history_record["strategy_id"])
    with pytest.raises(ValueError,
            match="durable_learning_procedural_history_receipt_missing"):
        store.load_procedural_strategy_history_receipt_bundles(
            protocol=protocol, condition=_CONDITIONS[1],
            history_task_digests=[task_digest],
            feedback_trace_evidence_verifier=_strategy_evidence_proof,
            execution_evidence_verifier=_strategy_evidence_proof,
            outcome_evidence_verifier=_strategy_evidence_proof)

    with pytest.raises(ValueError,
            match="durable_learning_procedural_history_receipt_missing"):
        store.load_procedural_strategy_history_receipt_bundles(
            protocol=protocol, condition=_CONDITIONS[0],
            history_task_digests=protocol["acquisition_task_digests"],
            feedback_trace_evidence_verifier=_strategy_evidence_proof,
            execution_evidence_verifier=_strategy_evidence_proof,
            outcome_evidence_verifier=_strategy_evidence_proof)
    with pytest.raises(ValueError,
            match="durable_learning_procedural_history_future_receipt_present"):
        store.load_procedural_strategy_history_receipt_bundles(
            protocol=protocol, condition=_CONDITIONS[0],
            history_task_digests=[],
            feedback_trace_evidence_verifier=_strategy_evidence_proof,
            execution_evidence_verifier=_strategy_evidence_proof,
            outcome_evidence_verifier=_strategy_evidence_proof)

    wrong_task = protocol["acquisition_task_digests"][1]
    with pytest.raises(ValueError,
            match="durable_learning_procedural_strategy_receipt_task_mismatch"):
        store.persist_procedural_strategy_outcome_receipt_bundle(**{
            **arguments, "task_digest": wrong_task})


def test_runner_entrypoint_captures_then_persists_strategy_attempt(
        tmp_path: Any, monkeypatch: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    task_digest = protocol["acquisition_task_digests"][0]
    attempt_result = {"source_task_digest": task_digest,
        "event_capture_payload": {"captured_inside_runner": True}}
    run_calls: dict[str, Any] = {}
    receipt_bundle = _strategy_receipt_bundle(task_digest)
    builder_calls: dict[str, Any] = {}

    def run_attempt(**kwargs: Any) -> dict[str, Any]:
        run_calls.update(kwargs)
        return attempt_result

    def build_receipt_bundle(**kwargs: Any) -> dict[str, Any]:
        builder_calls.update(kwargs)
        return receipt_bundle

    monkeypatch.setattr(support_fit_history_selection,
        "run_history_selected_support_fit_attempt", run_attempt)
    monkeypatch.setattr(support_fit_history_selection,
        "build_history_selected_support_fit_attempt_receipt_bundle",
        build_receipt_bundle)
    qualification_context = {"target_task_digest": task_digest}
    search_inputs = {"frozen_search": "inputs"}
    history_inputs = {"frozen_history": "inputs"}
    qualification_evaluator = object()
    qualification_evidence_verifier = object()
    receipt_verifier = _strategy_evidence_proof
    evidence_ref = {"evidence_id": "captured-operation",
        "evidence_digest": "sha256:" + "a" * 64,
        "evidence_type": "verified_strategy_feedback_trace"}

    result = store.run_and_persist_procedural_strategy_attempt(
        protocol=protocol, condition=_CONDITIONS[0],
        search_inputs=search_inputs,
        history_selection_inputs=history_inputs,
        qualification_context=qualification_context,
        qualification_evaluator=qualification_evaluator,
        qualification_evidence_verifier=qualification_evidence_verifier,
        record_id="captured-support-fit-run-v1",
        feedback_trace_evidence_ref=evidence_ref,
        execution_evidence_ref=evidence_ref,
        feedback_trace_evidence_verifier=receipt_verifier,
        execution_evidence_verifier=receipt_verifier,
        outcome_evidence_verifier=receipt_verifier,
        maximum_events=32)

    assert result["strategy_receipt_bundle"] == receipt_bundle
    assert store.load_procedural_strategy_outcome_receipt_bundle(
        protocol=protocol, envelope_id=result["envelope_id"],
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof) == result
    assert run_calls == {"search_inputs": search_inputs,
        "history_selection_inputs": history_inputs,
        "qualification_context": qualification_context,
        "qualification_evaluator": qualification_evaluator,
        "qualification_evidence_verifier": qualification_evidence_verifier,
        "preselection_history_recheck": None,
        "maximum_events": 32}
    assert builder_calls["attempt_result"] is attempt_result
    assert builder_calls["history_selection_inputs"] is history_inputs


def test_history_runner_loads_only_the_precommitted_store_prefix(
        tmp_path: Any, monkeypatch: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    task_digests = protocol["acquisition_task_digests"]
    first_task, next_task = task_digests[:2]
    first_bundle = _strategy_receipt_bundle(first_task,
        candidate_selection_digest=("sha256:" + "c" * 64))
    first_envelope = store.persist_procedural_strategy_outcome_receipt_bundle(
        protocol=protocol, condition=_CONDITIONS[0], task_digest=first_task,
        receipt_bundle=first_bundle,
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof)

    run_calls: dict[str, Any] = {}
    second_bundle = _strategy_receipt_bundle(next_task,
        candidate_selection_digest=("sha256:" + "d" * 64))

    def run_attempt(**kwargs: Any) -> dict[str, Any]:
        run_calls.update(kwargs)
        return {"source_task_digest": next_task}

    def build_receipt_bundle(**_kwargs: Any) -> dict[str, Any]:
        return second_bundle

    monkeypatch.setattr(support_fit_history_selection,
        "run_history_selected_support_fit_attempt", run_attempt)
    monkeypatch.setattr(support_fit_history_selection,
        "build_history_selected_support_fit_attempt_receipt_bundle",
        build_receipt_bundle)
    history_inputs = {"frozen_inventory": "custodian-bound"}
    evidence_ref = {"evidence_id": "captured-operation-next",
        "evidence_digest": "sha256:" + "e" * 64,
        "evidence_type": "verified_strategy_feedback_trace"}

    result = store.run_and_persist_procedural_strategy_attempt_from_stored_history(
        protocol=protocol, condition=_CONDITIONS[0],
        history_task_digests=[first_task], search_inputs={},
        history_selection_inputs=history_inputs,
        qualification_context={"target_task_digest": next_task},
        qualification_evaluator=object(),
        qualification_evidence_verifier=object(),
        record_id="captured-support-fit-next-v1",
        feedback_trace_evidence_ref=evidence_ref,
        execution_evidence_ref=evidence_ref,
        feedback_trace_evidence_verifier=_strategy_evidence_proof,
        execution_evidence_verifier=_strategy_evidence_proof,
        outcome_evidence_verifier=_strategy_evidence_proof,
        maximum_events=32)

    assert run_calls["history_selection_inputs"]["history_records"] == [
        first_bundle["outcome_record"]]
    recheck = run_calls["preselection_history_recheck"]
    assert recheck["work_kind"] == "stored_history_prefix_recheck"
    assert recheck["bundle_count"] == 1
    assert recheck["elapsed_ns"] >= 0
    assert recheck["prefix_digest"].startswith("sha256:")
    assert run_calls["history_selection_inputs"]["frozen_inventory"] == (
        "custodian-bound")
    assert "history_records" not in history_inputs
    assert result["strategy_receipt_bundle"] == second_bundle
    assert first_envelope["strategy_receipt_bundle"] == first_bundle
    assert first_envelope["task_digest"] == first_task


def test_history_runner_rejects_nonsequential_or_caller_selected_history(
        tmp_path: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    first_task, next_task = protocol["acquisition_task_digests"][:2]
    common = {"protocol": protocol,
        "condition": _CONDITIONS[0],
        "search_inputs": {},
        "history_selection_inputs": {},
        "qualification_context": {"target_task_digest": next_task},
        "qualification_evaluator": object(),
        "qualification_evidence_verifier": object(),
        "record_id": "captured-support-fit-invalid-v1",
        "feedback_trace_evidence_ref": {"evidence_id": "trace",
            "evidence_digest": "sha256:" + "a" * 64,
            "evidence_type": "verified_strategy_feedback_trace"},
        "execution_evidence_ref": {"evidence_id": "execution",
            "evidence_digest": "sha256:" + "b" * 64,
            "evidence_type": "verified_strategy_execution_receipt"},
        "feedback_trace_evidence_verifier": _strategy_evidence_proof,
        "execution_evidence_verifier": _strategy_evidence_proof,
        "outcome_evidence_verifier": _strategy_evidence_proof}

    with pytest.raises(ValueError,
            match="durable_learning_procedural_history_runner_prefix_invalid"):
        store.run_and_persist_procedural_strategy_attempt_from_stored_history(
            **common, history_task_digests=[])

    with pytest.raises(ValueError,
            match="durable_learning_procedural_history_runner_prefix_invalid"):
        store.run_and_persist_procedural_strategy_attempt_from_stored_history(
            **{**common,
                "history_selection_inputs": {"history_records": []}},
            history_task_digests=[first_task])


def test_runner_entrypoint_rejects_unbound_task_before_attempt(
        tmp_path: Any, monkeypatch: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    run_called = False

    def run_attempt(**_kwargs: Any) -> dict[str, Any]:
        nonlocal run_called
        run_called = True
        return {}

    monkeypatch.setattr(support_fit_history_selection,
        "run_history_selected_support_fit_attempt", run_attempt)
    with pytest.raises(ValueError,
            match="durable_learning_procedural_attempt_task_binding_invalid"):
        store.run_and_persist_procedural_strategy_attempt(
            protocol=protocol, condition=_CONDITIONS[0],
            search_inputs={}, history_selection_inputs={},
            qualification_context={
                "target_task_digest": "sha256:" + "0" * 64},
            qualification_evaluator=lambda **_kwargs: {},
            qualification_evidence_verifier=lambda **_kwargs: True,
            record_id="unbound-support-fit-run-v1",
            feedback_trace_evidence_ref={}, execution_evidence_ref={},
            feedback_trace_evidence_verifier=lambda **_kwargs: True,
            execution_evidence_verifier=lambda **_kwargs: True,
            outcome_evidence_verifier=lambda **_kwargs: True)
    assert run_called is False


def test_withheld_history_runner_rejects_caller_supplied_history(
        tmp_path: Any, monkeypatch: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    run_called = False

    def run_attempt(**_kwargs: Any) -> dict[str, Any]:
        nonlocal run_called
        run_called = True
        return {}

    monkeypatch.setattr(support_fit_history_selection,
        "run_history_selected_support_fit_attempt", run_attempt)
    with pytest.raises(ValueError,
            match="durable_learning_withheld_history_inputs_invalid"):
        store.run_and_persist_procedural_strategy_attempt(
            protocol=protocol, condition=_CONDITIONS[1],
            search_inputs={}, history_selection_inputs={
                "history_records": [{"caller_supplied": True}]},
            qualification_context={"target_task_digest":
                protocol["acquisition_task_digests"][0]},
            qualification_evaluator=lambda **_kwargs: {},
            qualification_evidence_verifier=lambda **_kwargs: True,
            record_id="withheld-history-contamination-v1",
            feedback_trace_evidence_ref={}, execution_evidence_ref={},
            feedback_trace_evidence_verifier=lambda **_kwargs: True,
            execution_evidence_verifier=lambda **_kwargs: True,
            outcome_evidence_verifier=lambda **_kwargs: True)
    assert run_called is False


def test_withheld_history_persistence_rejects_caller_supplied_history(
        tmp_path: Any) -> None:
    protocol = _protocol()
    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=lambda **_kwargs: {})
    store.persist(protocol)
    with pytest.raises(ValueError,
            match="durable_learning_withheld_history_inputs_invalid"):
        store.persist_procedural_strategy_attempt(
            protocol=protocol, condition=_CONDITIONS[1],
            attempt_result={"source_task_digest":
                protocol["acquisition_task_digests"][0]},
            history_selection_inputs={"history_records": [
                {"caller_supplied": True}]},
            record_id="withheld-history-persist-v1",
            feedback_trace_evidence_ref={}, execution_evidence_ref={},
            feedback_trace_evidence_verifier=lambda **_kwargs: True,
            execution_evidence_verifier=lambda **_kwargs: True,
            outcome_evidence_verifier=lambda **_kwargs: True)


def test_efficiency_plan_rejects_missing_tasks_and_invalid_feedback_digests() -> None:
    protocol = _protocol()
    feedback = _feedback_by_task(protocol)
    missing_task = dict(feedback)
    missing_task.pop(protocol["acquisition_task_digests"][0])
    with pytest.raises(ValueError, match="efficiency_plan_input_invalid"):
        make_durable_learning_acquisition_efficiency_plan(
            protocol=protocol,
            feedback_records_by_task=missing_task,
            feedback_policy_preflight=lambda **_kwargs: True,
            mastery_accuracy_basis_points=9_000,
            minimum_task_count=1,
            maximum_task_count=2,
        )

    first_task = protocol["acquisition_task_digests"][0]
    feedback[first_task][0]["feedback_digest"] = "sha256:" + "0" * 64
    with pytest.raises(ValueError, match="feedback_schedule_invalid"):
        make_durable_learning_acquisition_efficiency_plan(
            protocol=protocol,
            feedback_records_by_task=feedback,
            feedback_policy_preflight=lambda **_kwargs: True,
            mastery_accuracy_basis_points=9_000,
            minimum_task_count=1,
            maximum_task_count=2,
        )


def test_prefix_decision_reports_accuracy_and_receipt_costs_without_learning_claim(
        monkeypatch: pytest.MonkeyPatch) -> None:
    protocol = _protocol()
    plan, _feedback = _plan(protocol)
    task_digest = plan["task_digests"][0]
    feedback_digests = plan["feedback_digests_by_task"][task_digest]

    def verify_prefix(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        return {"authority": False, "condition_task_counts": {key: 1
            for key in _CONDITIONS}}

    def cost_observation(*, outcome: dict[str, Any], **_kwargs: Any) -> dict[str, Any]:
        base = 100 if outcome["condition"] == _CONDITIONS[0] else 200
        return {
            "receipt_id": outcome["invocation_receipt_id"],
            "receipt_digest": "sha256:" + str(base // 100) * 64,
            "prompt_tokens": base,
            "completion_tokens": 20,
            "backend_duration_ns": base * 10,
            "latency_ms": 5,
        }

    monkeypatch.setattr(durable_learning,
        "verify_durable_learning_acquisition_prefix_outcomes", verify_prefix)
    monkeypatch.setattr(durable_learning,
        "_durable_learning_outcome_cost_observation", cost_observation)
    outcomes = [
        {
            "phase": "acquisition",
            "condition": condition,
            "task_digest": task_digest,
            "preceding_feedback_digests": feedback_digests,
            "invocation_receipt_id": f"receipt-{index}",
            "score": {"probe_count": 10, "correct_count": correct},
        }
        for index, (condition, correct) in enumerate(zip(_CONDITIONS, (9, 8)))
    ]

    decision = evaluate_durable_learning_acquisition_efficiency_prefix(
        protocol=protocol, plan=plan, outcomes=outcomes,
        invocation_receipt_verifier=lambda **_kwargs: {})

    available = decision["condition_decisions"][_CONDITIONS[0]]
    withheld = decision["condition_decisions"][_CONDITIONS[1]]
    assert available["disposition"] == "stop_mastery_threshold"
    assert available["accuracy_basis_points"] == 9_000
    assert available["cost"]["prompt_tokens"]["total"] == 100
    assert available["cost"]["evaluator_feedback_records_disclosed"] == 2
    assert withheld["disposition"] == "continue"
    assert withheld["next_task_digest"] == plan["task_digests"][1]
    assert withheld["cost"]["prompt_tokens"]["total"] == 200
    assert decision["source_history_acquisition_cost"]["status"] == "not_included"
    with pytest.raises(ValueError, match="decision_not_terminal"):
        verify_durable_learning_acquisition_efficiency_terminal_decision(
            protocol=protocol, plan=plan, outcomes=outcomes,
            decision=decision, invocation_receipt_verifier=lambda **_kwargs: {})


def test_terminal_decision_requires_both_conditions_to_stop_and_disclaims_learning(
        monkeypatch: pytest.MonkeyPatch) -> None:
    protocol = _protocol()
    plan, _feedback = _plan(protocol)
    task_digest = plan["task_digests"][0]
    feedback_digests = plan["feedback_digests_by_task"][task_digest]
    monkeypatch.setattr(durable_learning,
        "verify_durable_learning_acquisition_prefix_outcomes",
        lambda *_args, **_kwargs: {"authority": False})
    monkeypatch.setattr(durable_learning,
        "_durable_learning_outcome_cost_observation",
        lambda **kwargs: {
            "receipt_id": kwargs["outcome"]["invocation_receipt_id"],
            "receipt_digest": "sha256:" + "1" * 64,
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "backend_duration_ns": 100,
            "latency_ms": 1,
        })
    outcomes = [
        {
            "phase": "acquisition",
            "condition": condition,
            "task_digest": task_digest,
            "preceding_feedback_digests": feedback_digests,
            "invocation_receipt_id": f"terminal-{index}",
            "score": {"probe_count": 10, "correct_count": 10},
        }
        for index, condition in enumerate(_CONDITIONS)
    ]
    decision = evaluate_durable_learning_acquisition_efficiency_prefix(
        protocol=protocol, plan=plan, outcomes=outcomes,
        invocation_receipt_verifier=lambda **_kwargs: {})

    verification = verify_durable_learning_acquisition_efficiency_terminal_decision(
        protocol=protocol, plan=plan, outcomes=outcomes,
        decision=decision, invocation_receipt_verifier=lambda **_kwargs: {})
    assert verification["terminal"] is True
    assert verification["delayed_probes_authorized"] is False
    assert verification["learning_established"] is False

    tampered = {**decision, "authority": True}
    with pytest.raises(ValueError, match="decision_mismatch"):
        verify_durable_learning_acquisition_efficiency_terminal_decision(
            protocol=protocol, plan=plan, outcomes=outcomes,
            decision=tampered, invocation_receipt_verifier=lambda **_kwargs: {})


def test_adaptive_step_selects_only_the_first_frozen_task_without_model_calls(
        monkeypatch: pytest.MonkeyPatch) -> None:
    protocol = _protocol()
    plan, feedback = _plan(protocol)
    task_digest = plan["task_digests"][0]
    run_calls: list[dict[str, Any]] = []
    persisted_decisions: list[dict[str, Any]] = []

    class _ReceiptVerifier:
        def __call__(self, **_kwargs: Any) -> dict[str, Any]:
            return {}

        @staticmethod
        def verify_feedback_batch(**_kwargs: Any) -> bool:
            return True

    class _Store:
        @staticmethod
        def load_acquisition_efficiency_plan(**_kwargs: Any) -> dict[str, Any]:
            return plan

        def persist_acquisition_efficiency_terminal_decision(
                self, **kwargs: Any) -> str:
            persisted_decisions.append(dict(kwargs["decision"]))
            return kwargs["decision"]["decision_id"]

    class _ExperienceSource:
        @staticmethod
        def records_for_prompt(**_kwargs: Any) -> list[dict[str, Any]]:
            return [{}]

    monkeypatch.setattr(durable_learning, "build_durable_learning_prompt",
        lambda **_kwargs: "{}")
    monkeypatch.setattr(durable_learning, "verify_durable_learning_prompt",
        lambda *_args, **_kwargs: {})
    monkeypatch.setattr(durable_learning,
        "verify_durable_learning_acquisition_prefix_outcomes",
        lambda *_args, **_kwargs: {"authority": False})
    monkeypatch.setattr(durable_learning,
        "_durable_learning_outcome_cost_observation",
        lambda **kwargs: {
            "receipt_id": kwargs["outcome"]["invocation_receipt_id"],
            "receipt_digest": "sha256:" + "2" * 64,
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "backend_duration_ns": 100,
            "latency_ms": 1,
        })

    runner = object.__new__(DurableDevelopmentalLearningRunner)
    runner._store = _Store()
    runner._receipt_verifier = _ReceiptVerifier()
    runner._require_retention_eligible_protocol = lambda *_args, **_kwargs: None
    runner._verify_condition_branch_bindings = lambda *_args, **_kwargs: None
    runner._verify_protocol_is_persisted = lambda *_args, **_kwargs: None
    runner._experience_source_for = lambda _condition: _ExperienceSource()
    runner._existing_outcomes = lambda *_args, **_kwargs: {}

    def fake_run_acquisition(**kwargs: Any) -> list[dict[str, Any]]:
        run_calls.append(kwargs)
        assert kwargs["task_digests_by_condition"] == {
            condition: [task_digest] for condition in _CONDITIONS}
        assert set(kwargs["feedback_records_by_task"]) == {task_digest}
        return [
            {
                "phase": "acquisition",
                "condition": condition,
                "task_digest": task_digest,
                "preceding_feedback_digests": plan[
                    "feedback_digests_by_task"][task_digest],
                "invocation_receipt_id": f"stub-{index}",
                "score": {"probe_count": 10, "correct_count": 10},
            }
            for index, condition in enumerate(_CONDITIONS)
        ]

    runner.run_acquisition = fake_run_acquisition
    result = runner.run_acquisition_efficiency_step(
        protocol=protocol, plan=plan, feedback_records_by_task=feedback)

    assert len(run_calls) == 1
    assert result["newly_verified_outcomes"] == 2
    assert result["terminal_verification"]["terminal"] is True
    assert result["terminal_verification"]["learning_established"] is False
    assert len(persisted_decisions) == 1
