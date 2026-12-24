from __future__ import annotations

import base64
from typing import Any

import pytest

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
)
from sentientos.durable_developmental_learning_experiment import (
    DURABLE_LEARNING_SCORING_RUBRIC_DIGEST,
    DurableDevelopmentalLearningProtocolStore,
    DurableDevelopmentalLearningRunner,
    _PROTOCOL_SCHEMA_V5,
    _build_durable_learning_protocol_artifact,
    evaluate_durable_learning_acquisition_efficiency_prefix,
    make_durable_learning_acquisition_efficiency_plan,
    make_durable_learning_feedback_record,
    verify_durable_learning_acquisition_efficiency_plan,
    verify_durable_learning_acquisition_efficiency_terminal_decision,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_strategy_feedback_trace_receipt,
    build_strategy_execution_receipt,
    build_strategy_outcome_receipt_bundle,
)
import sentientos.durable_developmental_learning_experiment as durable_learning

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


def _strategy_receipt_bundle(task_digest: str) -> dict[str, Any]:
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
        event_capture_payload=payload)


def _protocol() -> dict[str, Any]:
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

    scorer_public_key = base64.urlsafe_b64encode(bytes(range(32))).decode(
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
        tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    protocol = _protocol()
    task_digest = protocol["acquisition_task_digests"][0]

    class _ReceiptVerifier:
        def __call__(self, **_kwargs: Any) -> dict[str, Any]:
            return {}

    store = DurableDevelopmentalLearningProtocolStore(
        tmp_path, invocation_receipt_verifier=_ReceiptVerifier())
    store.persist(protocol)
    durable_outcome_id = "devexp-durable-learning-outcome-" + "a" * 24
    durable_outcome = {"outcome_id": durable_outcome_id,
        "protocol_id": protocol["protocol_id"], "phase": "acquisition",
        "condition": _CONDITIONS[0], "task_digest": task_digest,
        "invocation_receipt_id": "lmrec-" + "b" * 24,
        "invocation_receipt_digest": "c" * 64}
    monkeypatch.setattr(store, "load_outcome",
        lambda _protocol, _outcome_id: dict(durable_outcome))
    bundle = _strategy_receipt_bundle(task_digest)
    arguments = {"protocol": protocol, "condition": _CONDITIONS[0],
        "durable_outcome_id": durable_outcome_id,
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
