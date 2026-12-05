"""The optional checkpoint test uses scripted answers in a disposable CPU-only store."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts.preflight_resident_historical_examples_pair import (
    AdmissionLedger, ResidentDevelopmentalCognitionConfig, ResidentDevelopmentalCognitionOwner,
    ResidentDevelopmentalWritebackController, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier,
    RESIDENT_DEVELOPMENTAL_WRITEBACK, RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
    WorldStateBoardBuilder, _LocalReceiptVerifier, _NoInferenceInvoker, _copy_without_symlinks,
    _read_receipt, _source_kinds_from_history,
)
from scripts.run_affine_vector_check_pair import ARCHIVE, locations
from sentientos.developmental_model_replacement_experiment import (
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY, _objective_expected_answers, _objective_score,
    rootless_integer_affine_transfer_task_pair,
)
from sentientos.governed_local_model_invocation import FORBIDDEN_EFFECTS, LocalModelInvocationReceipt
from sentientos.resident_developmental_cognition import ResidentDevelopmentalCognitionError
from work.score_affine_vector_check_pair import CONTROL, TREATMENT, classify, digest, prepare, score_run

pytestmark = pytest.mark.no_legacy_skip


def test_all_abstentions_and_malformed_output_score_differently():
    _, task = rootless_integer_affine_transfer_task_pair(92,
        task_family_id=ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY, transfer_probe_count=12)
    spec = task.specification()
    plan = {"task": spec, "task_descriptor": task.public_descriptor(), "plan_digest": digest(spec)}
    probes = spec["probe_inputs"]
    expected = _objective_expected_answers(spec)
    output = json.dumps({"answers": [None] * 12, "confidence_basis_points": [None] * 12})
    score = _objective_score(plan, output, digest({"output": output}))
    labels, summary = classify(score, expected, probes, probes)
    assert labels == ["abstained"] * 12
    assert summary["answered_count"] == summary["brier_scored_answer_count"] == 0
    output = "{}"
    score = _objective_score(plan, output, digest({"output": output}))
    with pytest.raises(ValueError,
            match="vector_check_answer_vector_malformed_or_missing"):
        classify(score, expected, probes, probes)


def test_coincident_rejected_prediction_counts_as_correct():
    score = {"status": "correct", "probe_results": [{"probe_input": 5,
        "observed_answer": 5, "correct": True}], "correct_count": 1, "answered_count": 1,
        "brier_squared_error_sum_basis_points_squared": 0, "brier_scored_answer_count": 1}
    labels, summary = classify(score, [5], [5], [5])
    assert labels == ["correct"]
    assert summary["answered_matches_to_rejected_prediction"] == 1


def test_classifier_separates_correction_repetition_other_error_and_abstention():
    score = {"status": "incorrect", "probe_results": [
        {"probe_input": 1, "observed_answer": 10, "correct": True},
        {"probe_input": 2, "observed_answer": 98, "correct": False},
        {"probe_input": 3, "observed_answer": 44, "correct": False},
        {"probe_input": 4, "observed_answer": None, "correct": None}],
        "correct_count": 1, "answered_count": 3,
        "brier_squared_error_sum_basis_points_squared": 123,
        "brier_scored_answer_count": 3}

    labels, summary = classify(score, [10, 20, 30, 40], [99, 98, 97, 96], [1, 2, 3, 4])

    assert labels == ["correct", "repeated_rejected_error", "other_error", "abstained"]
    assert summary["outcome_counts"] == {"correct": 1, "repeated_rejected_error": 1,
        "other_error": 1, "abstained": 1}
    assert summary["answered_count"] == summary["brier_scored_answer_count"] == 3
    assert summary["answered_matches_to_rejected_prediction"] == 1
    assert summary["complete_vector_repeats_rejected_prediction"] is False


class ScriptedSession(_NoInferenceInvoker):
    def __init__(self, source_receipt, run, answers, registration):
        super().__init__(source_receipt["request"])
        self.directory = run / "inference-custody/receipts"
        self.directory.mkdir(parents=True)
        self.answers = answers
        self.session_binding = {key: registration[key] for key in ("session_id", "run_id",
            "model_manifest_digest", "runtime_bundle_digest", "preregistration_digest")}
        self.session_binding.update(schema_version="sentientos.rootless_experimental_cognition_session:v1",
            production_authority=False, eligible_as_production_serving_evidence=False,
            purpose="rootless_experimental_developmental_cognition_cycle",
            active_model_identity_digest=digest({"identity": registration["model_identity"]})[7:])
        self.calls = []

    def build_request(self, **kwargs):
        kwargs["linkage"] = {**kwargs["linkage"], "rootless_experimental_session": self.session_binding}
        return super().build_request(**kwargs)

    def invoke(self, request, *, persist, include_output_in_receipt):
        assert persist and include_output_in_receipt
        arm = request.linkage["condition_group"].split(":")[-2]
        assert arm not in self.calls
        self.calls.append(arm)
        answers = self.answers[arm]
        output = json.dumps({"answers": answers,
            "confidence_basis_points": [None if value is None else 8000 for value in answers]})
        receipt = LocalModelInvocationReceipt(request=request.to_receipt_request_dict(),
            status="admitted_completed", reason_codes=("cpu_fixture",), output_text=output,
            output_digest=digest({"output": output})[7:], output_size_bytes=len(output.encode()),
            generation_config={**request.budget.to_dict(), "actual_generation_parameters": {
                "temperature": 0, "max_new_tokens": request.budget.max_new_tokens,
                "structured_output_schema": request.structured_output_schema, "use_model_chat_template": False}},
            admission_decision_ref=None, purpose=request.purpose, latency_ms=0,
            output_truncated=False, fallback_occurred=False, observed_at=datetime.now(timezone.utc).isoformat(),
            effects={"local_model_inference": False, **FORBIDDEN_EFFECTS})
        (self.directory / (receipt.receipt_id + ".json")).write_text(json.dumps(receipt.to_dict(include_output=True)))
        return receipt


def test_frozen_pair_with_scripted_session(tmp_path, monkeypatch):
    workspace = os.environ.get("SENTIENTOS_VECTOR_CHECK_TEST_WORKSPACE")
    if not workspace:
        pytest.skip("set SENTIENTOS_VECTOR_CHECK_TEST_WORKSPACE to the private checkpoint workspace")
    preview_path, source, journal = locations(Path(workspace))
    prepared = prepare(preview_path, source, journal)
    analysis, preview, task, expected, rejected = prepared
    assert analysis == json.loads((ARCHIVE / "vector_check_analysis_plan_v1.json").read_text())
    run = tmp_path / ("rootless-cognition-cycle-" + analysis["analysis_plan_digest"][7:27])
    copied = run / "resident-cognition"
    _copy_without_symlinks(source / "resident-cognition", copied)
    _, source_receipt = _read_receipt(source)
    registration = {"schema_version": "sentientos.rootless_hermes_cycle_preregistration:v1",
        "run_id": run.name, "session_id": "rootless-cognition-session-cpu-fixture",
        "external_protocol_digest": analysis["analysis_plan_digest"][7:],
        "model_identity": source_receipt["request"]["active_model_identity"],
        "model_manifest_digest": source_receipt["request"]["active_model_identity"]["model_content_sha256"],
        "runtime_bundle_digest": "0" * 64}
    registration["preregistration_digest"] = digest(registration)[7:]
    (run / "preregistration.json").write_text(json.dumps(registration))
    other = [max(right, wrong) + 1 for right, wrong in zip(expected, rejected, strict=True)]
    answers = {CONTROL: rejected, TREATMENT: expected[:3] + rejected[3:6] + other[6:9] + [None] * 3}
    session = ScriptedSession(source_receipt, run, answers, registration)
    session.verify_historical_invocation_receipt = _LocalReceiptVerifier(source).verify_persisted_invocation_receipt
    history, state = copied / "history", copied / "state"
    ledger = AdmissionLedger(state / "runtime_admissions.json")
    definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK: RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
    generation = source_receipt["generation_config"]
    owner = ResidentDevelopmentalCognitionOwner(
        config=ResidentDevelopmentalCognitionConfig(history, state, _source_kinds_from_history(history), 32, 8, True,
            max_inference_timeout_seconds=generation["timeout_seconds"],
            max_inference_input_chars=generation["max_input_chars"]),
        writeback=ResidentDevelopmentalWritebackController(history_root=history,
            admission_verifier=RuntimeAdmissionVerifier(definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence),
        admission_authority=RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger),
        invoker=session, current_sequence=ledger.current_sequence, invocation_receipt_verifier=_LocalReceiptVerifier(run))
    snapshot = WorldStateBoardBuilder(clock=lambda: datetime(2026, 11, 23, tzinfo=timezone.utc)).build((),
        manifest_id="resident-historical-examples-cpu-preflight")
    with pytest.raises(ResidentDevelopmentalCognitionError, match="registration_mismatch"):
        owner.run_frozen_vector_check_pair(snapshot=snapshot, objective_task=task, analysis=analysis,
            preview={**preview, "arm_order": list(reversed(preview["arm_order"]))})
    real_preview = owner.preview_objective_historical_examples_pair

    def swapped_prompt(**kwargs):
        live = real_preview(**kwargs)
        live["invocation_prompt_digests"][CONTROL] = live["invocation_prompt_digests"][TREATMENT]
        return live

    with monkeypatch.context() as patch:
        patch.setattr(owner, "preview_objective_historical_examples_pair", swapped_prompt)
        with pytest.raises(ResidentDevelopmentalCognitionError, match="live_preview_mismatch:invocation_prompt_digests"):
            owner.run_frozen_vector_check_pair(snapshot=snapshot, objective_task=task, analysis=analysis, preview=preview)
    assert session.calls == []
    observations = owner.run_frozen_vector_check_pair(snapshot=snapshot, objective_task=task,
        analysis=analysis, preview=preview)
    assert session.calls == list(observations) == [CONTROL, TREATMENT]
    with pytest.raises(ValueError, match="frozen arm"):
        score_run(prepared, run)
    report = score_run(prepared, run, simulation=True)
    assert report["inference_performed"] is False
    assert report["treatment_minus_control_correct_count"] == 3
    assert report["by_arm"][CONTROL]["complete_vector_repeats_rejected_prediction"] is True
    assert report["by_arm"][TREATMENT]["brier_scored_answer_count"] == 9
    assert report["control_to_treatment_outcome_counts"]["repeated_rejected_error"] == {
        "correct": 3, "repeated_rejected_error": 3, "other_error": 3, "abstained": 3}
    path = next(session.directory.glob("*.json"))
    original = path.read_text()
    receipt = json.loads(original)
    receipt["output_text"] = "{}"
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="invalid vector check receipt"):
        score_run(prepared, run, simulation=True)
    path.unlink()
    with pytest.raises(ValueError, match="incomplete"):
        score_run(prepared, run, simulation=True)
