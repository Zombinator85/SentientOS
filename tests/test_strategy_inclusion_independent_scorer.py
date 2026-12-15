from __future__ import annotations

import pytest

from tools.score_strategy_inclusion_pair_independent import (
    IndependentScoreError,
    _digest,
    _outcome_row,
    _task_probe_inputs,
    _validate_task_specification,
)
from tools import score_strategy_inclusion_pair_independent as independent_scorer
from work import strategy_inclusion_intervention as strategy_intervention
from sentientos.local_model_authority import digest_payload

pytestmark = pytest.mark.no_legacy_skip


def _probe_bindings(task_digest: str, probes: list[int]) -> list[str]:
    return [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": task_digest,
        "probe_index": index,
        "probe_input": probe,
    }) for index, probe in enumerate(probes)]


def test_task_probe_inputs_reconstructs_only_committed_probe_bindings() -> None:
    task_digest = "sha256:" + "1" * 64
    probes = [5, 8]
    bindings = _probe_bindings(task_digest, probes)
    task_plan = {"task_specification": {"probe_inputs": probes}}
    protocol = {"task_digest": task_digest,
        "probe_binding_digests": bindings}

    assert _task_probe_inputs(task_plan, protocol) == dict(zip(bindings, probes))


def test_task_probe_inputs_rejects_probe_binding_substitution() -> None:
    task_digest = "sha256:" + "2" * 64
    probes = [5, 8]
    bindings = _probe_bindings(task_digest, probes)
    task_plan = {"task_specification": {"probe_inputs": [8, 5]}}
    protocol = {"task_digest": task_digest,
        "probe_binding_digests": bindings}

    with pytest.raises(IndependentScoreError,
            match="private_task_probe_commitment_mismatch"):
        _task_probe_inputs(task_plan, protocol)


def test_recurrence_bound_family_v7_task_specification_is_scoreable() -> None:
    task_digest = _digest({"task": "recurrence-bound-v7"})
    probes = [101, 104]
    task_specification = {
        "schema_version": independent_scorer.TASK_FAMILY_SCHEMA_V7,
        "multiplier": 2,
        "offset": 1,
        "probe_inputs": probes,
        "task_family_id": "fixture-recurrence-family",
        "requires_task_family_history": True,
        "recurrence_context_id": "ctx_" + "c" * 64,
        "recurrence_context_status": "stable",
        "oracle_scope": "deterministic_fixture_not_physical_measurement",
    }

    _validate_task_specification(task_specification,
        protocol={"task_family_id": "fixture-recurrence-family"})
    bindings = _probe_bindings(task_digest, probes)
    protocol = {"task_digest": task_digest,
        "probe_binding_digests": bindings}
    plan = {"task_specification": task_specification}

    assert _task_probe_inputs(plan, protocol) == dict(zip(bindings, probes))
    assert independent_scorer._task_answer_key(plan, protocol) == {
        binding: 2 * probe + 1
        for binding, probe in zip(bindings, probes)}


def test_recurrence_bound_family_v7_rejects_invalid_context_and_extra_fields() -> None:
    task_specification = {
        "schema_version": independent_scorer.TASK_FAMILY_SCHEMA_V7,
        "multiplier": 2,
        "offset": 1,
        "probe_inputs": [101, 104],
        "task_family_id": "fixture-recurrence-family",
        "requires_task_family_history": True,
        "recurrence_context_id": "ctx_" + "c" * 64,
        "recurrence_context_status": "unseen",
        "oracle_scope": "deterministic_fixture_not_physical_measurement",
    }
    protocol = {"task_family_id": "fixture-recurrence-family"}

    with pytest.raises(IndependentScoreError,
            match="private_task_recurrence_context_invalid"):
        _validate_task_specification(task_specification, protocol=protocol)

    valid = {**task_specification, "recurrence_context_status": "stable",
        "history_task_family_ids": ["fixture-recurrence-family"]}
    with pytest.raises(IndependentScoreError,
            match="private_task_specification_shape_invalid"):
        _validate_task_specification(valid, protocol=protocol)


def test_wrong_input_copy_diagnostic_separates_wrong_copy_from_other_outcomes() -> None:
    wrong_copy = _outcome_row(probe="p1", answer=5,
        answer_key={"p1": 11}, probe_inputs={"p1": 5})
    correct_copy = _outcome_row(probe="p2", answer=7,
        answer_key={"p2": 7}, probe_inputs={"p2": 7})
    wrong_noncopy = _outcome_row(probe="p3", answer=10,
        answer_key={"p3": 15}, probe_inputs={"p3": 8})
    abstention = _outcome_row(probe="p4", answer=None,
        answer_key={"p4": 17}, probe_inputs={"p4": 8})

    assert [(row["outcome"], row["wrong_input_copy"]) for row in (
        wrong_copy, correct_copy, wrong_noncopy, abstention)] == [
            ("incorrect", True), ("correct", False),
            ("incorrect", False), ("abstained", False)]


def test_receipt_output_digest_matches_governed_receipt_encoding() -> None:
    output = '{"answers":[7]}'
    digest = independent_scorer._receipt_output_digest(output)

    assert digest == digest_payload({"output": output})
    assert len(digest) == 64
    assert not digest.startswith("sha256:")


def test_independent_scorer_validates_factor_state_without_coordinator() -> None:
    factor_state = {
        "schema_version": "sentientos.strategy_projection_factor_state:v1",
        "applicability_proof_included": True,
        "per_probe_action_guidance_included": False,
    }
    independent_scorer._validate_strategy_projection_factor_state(factor_state)
    with pytest.raises(IndependentScoreError,
            match="strategy_projection_factor_state_invalid"):
        independent_scorer._validate_strategy_projection_factor_state({
            **factor_state, "applicability_proof_included": 1})


def test_evidence_summary_binds_feedback_and_legacy_prediction_regimes() -> None:
    strategy_digest = _digest({"strategy": "feedback"})
    common = {
        "task_family_id": "integer_affine_prediction",
        "history_task_family_ids": ["integer_affine_prediction"],
        "supporting_distinct_input_count": 6,
        "supporting_run_count": 2,
        "independent_input_anchor_run_count": 2,
        "cross_run_probe_overlap_count": 0,
        "supporting_model_identity_count": 1,
        "source_run_model_identity_relation_counts": {
            "same_active_model_identity": 2,
            "different_active_model_identity": 0,
            "model_identity_unbound": 0,
        },
        "supporting_source_count": 2,
        "comparison_unavailable_source_count": 0,
        "performance_transfer_established": False,
        "learning_established": False,
        "historical_only": True,
        "current_truth": False,
        "authority": False,
        "strategy_digest": strategy_digest,
        "relation_withheld": True,
        "supporting_answer_values_withheld": True,
    }
    feedback_summary = {
        "schema_version": "sentientos.accumulated_strategy_evidence_summary:v3",
        **common,
        "supporting_evidence_regime": "verified_source_evaluator_feedback",
        "source_feedback_observation_count": 3,
        "posture": (
            "provisional_relation_fit_to_source_evaluator_feedback_accumulated_across_runs"),
    }

    strategy_intervention._validate_strategy_evidence_summary(
        feedback_summary, strategy_digest=strategy_digest)
    independent_scorer._validate_strategy_evidence_summary(
        feedback_summary, strategy_digest=strategy_digest)

    legacy_summary = {
        "schema_version": "sentientos.accumulated_strategy_evidence_summary:v2",
        **common,
        "posture": (
            "provisional_relation_fit_to_score_bound_examples_accumulated_across_runs"),
    }
    strategy_intervention._validate_strategy_evidence_summary(
        legacy_summary, strategy_digest=strategy_digest)
    independent_scorer._validate_strategy_evidence_summary(
        legacy_summary, strategy_digest=strategy_digest)

    with pytest.raises(IndependentScoreError,
            match="strategy_evidence_summary_invalid"):
        independent_scorer._validate_strategy_evidence_summary({
            **feedback_summary, "source_feedback_observation_count": 0,
        }, strategy_digest=strategy_digest)


@pytest.mark.parametrize(("task_schema", "plan_schema", "response_schema",
        "task_extra"), [
    ("sentientos.affine_prediction_task_family_suite:v3",
        "sentientos.historical_examples_private_task_plan:v3",
        "sentientos.integer_prediction_response_with_inferred_relation:v2", {}),
    (independent_scorer.TASK_FAMILY_SCHEMA_V7,
        "sentientos.historical_examples_private_task_plan:v1", None, {
            "recurrence_context_id": "ctx_" + "c" * 64,
            "recurrence_context_status": "stable",
        }),
])
def test_factor_state_survives_independent_score_and_exact_owner_comparison(
        monkeypatch, task_schema, plan_schema, response_schema,
        task_extra) -> None:
    arms = independent_scorer.ARMS
    task_digest = _digest({"task": "factor-state-parity"})
    family = "fixture-factor-family"
    probes = [5, 8]
    task_spec = {
        "schema_version": task_schema,
        "multiplier": 2, "offset": 1, "probe_inputs": probes,
        "task_family_id": family, "requires_task_family_history": True,
        "oracle_scope": "deterministic_fixture_not_physical_measurement",
        **task_extra,
    }
    plan_base = {
        "schema_version": plan_schema,
        "task_digest": task_digest, "task_specification": task_spec,
        "task_commitment_nonce": "a" * 64, "authority": False,
        **({"response_schema_version": response_schema}
            if response_schema is not None else {}),
    }
    plan_digest = _digest(plan_base)
    plan_with_digest = {**plan_base, "task_plan_digest": plan_digest}
    task_plan = {**plan_with_digest,
        "journal_record_digest": _digest(plan_with_digest)}
    bindings = _probe_bindings(task_digest, probes)
    history_ids, history_digests = ["record-1"], [_digest({"record": 1})]
    factor_state = {
        "schema_version": "sentientos.strategy_projection_factor_state:v1",
        "applicability_proof_included": True,
        "per_probe_action_guidance_included": False,
    }
    strategy_digest = _digest({"strategy": 1})
    evidence_summary = {
        "schema_version": "sentientos.accumulated_strategy_evidence_summary:v3",
        "task_family_id": family,
        "history_task_family_ids": [family],
        "supporting_distinct_input_count": 6,
        "supporting_run_count": 2,
        "independent_input_anchor_run_count": 2,
        "cross_run_probe_overlap_count": 0,
        "supporting_model_identity_count": 1,
        "source_run_model_identity_relation_counts": {
            "same_active_model_identity": 2,
            "different_active_model_identity": 0,
            "model_identity_unbound": 0,
        },
        "supporting_source_count": 2,
        "comparison_unavailable_source_count": 0,
        "supporting_evidence_regime": "verified_source_evaluator_feedback",
        "source_feedback_observation_count": 6,
        "posture": (
            "provisional_relation_fit_to_source_evaluator_feedback_accumulated_across_runs"),
        "performance_transfer_established": False,
        "learning_established": False,
        "historical_only": True,
        "current_truth": False,
        "authority": False,
        "strategy_digest": strategy_digest,
        "relation_withheld": True,
        "supporting_answer_values_withheld": True,
    }
    protocol = {
        "schema_version": independent_scorer.PROTOCOL_SCHEMA_V6,
        "conditions": list(arms),
        "intervention": "remove_only_top_level_accumulated_candidate_strategy",
        "changed_context_fields": ["task_family_accumulated_candidate_strategy"],
        "exact_pair_verified": True,
        "owner_prompt_pair_composition_verified": True,
        "inference_performed": False, "learning_established": False,
        "authority": False,
        "invocation_prompt_digests": {arm: _digest({"prompt": arm})
            for arm in arms},
        "preview_request_digests": {arm: _digest({"request": arm})
            for arm in arms},
        "probe_binding_digests": bindings,
        "task_digest": task_digest, "task_family_id": family,
        "target_model_identity_digest": _digest({"model": 1}),
        "generation_config_digest": _digest({"generation": 1}),
        "generation_budget_digest": _digest({"budget": 1}),
        "snapshot_id": "fixture-snapshot",
        "snapshot_digest": _digest({"snapshot": 1}),
        "strategy_digest": strategy_digest,
        "strategy_evidence_summary": evidence_summary,
        "history_record_ids": history_ids,
        "history_record_digests": history_digests,
        "history_set_digest": _digest({"record_ids": history_ids,
            "record_digests": history_digests}),
        "baseline_context_digest": _digest({"context": "included"}),
        "strategy_omitted_context_digest": _digest({"context": "omitted"}),
        "baseline_context_serialization_digest": _digest(
            {"context": "included"}),
        "strategy_omitted_context_serialization_digest": _digest(
            {"context": "omitted"}),
        "owner_prompt_pair_preview_digest": _digest({"preview": 1}),
        "owner_prompt_pair_preview_schema": (
            "sentientos.objective_strategy_inclusion_prompt_pair_preview:v3"),
        "owner_execution_tick_ids": {arm: "tick-" + arm for arm in arms},
        "private_task_plan_digest": plan_digest,
        "answer_key_digest": _digest({binding: 2 * probe + 1
            for binding, probe in zip(bindings, probes)}),
        "strategy_projection_factor_state": factor_state,
    }
    protocol["protocol_digest"] = _digest(protocol)
    answer_key = {binding: 2 * probe + 1
        for binding, probe in zip(bindings, probes)}
    predictions = {
        "strategy_included": {bindings[0]: 11, bindings[1]: None},
        "strategy_omitted": {bindings[0]: 10, bindings[1]: 17},
    }
    receipt_bindings = {arm: {
        "receipt_id": "receipt-" + arm,
        "receipt_digest": _digest({"receipt": arm}),
        "request_id": "request-" + arm,
        "request_digest": _digest({"request": arm}),
        "preview_request_digest": protocol["preview_request_digests"][arm],
        "output_digest": _digest({"output": arm}),
        "prompt_digest": protocol["invocation_prompt_digests"][arm],
    } for arm in arms}

    monkeypatch.setattr(strategy_intervention,
        "validate_strategy_inclusion_protocol", lambda *, protocol: None)
    owner_base = strategy_intervention.score_strategy_inclusion_pair(
        protocol=protocol, answer_key=answer_key, predictions=predictions)
    owner_semantic = {key: value for key, value in owner_base.items()
        if key != "score_digest"}
    owner_semantic.update({
        "invocation_receipt_bindings": receipt_bindings,
        "owner_prompt_pair_preview_digest":
            protocol["owner_prompt_pair_preview_digest"],
        "owner_prompt_pair_composition_verified": True,
        "exact_cycle_prompt_reconstructed": True,
        "paired_delivery_verified": True,
        "learning_established": False,
        "confidence_output_status_by_arm": {
            arm: "not_requested" for arm in arms},
    })
    owner_score = {**owner_semantic, "score_digest": _digest(owner_semantic)}

    def read_receipt(_receipt, *, arm, protocol, probes):
        return (list(predictions[arm].values()), None,
            receipt_bindings[arm], "not_requested")

    monkeypatch.setattr(independent_scorer, "_read_receipt_output", read_receipt)
    report = independent_scorer.score_pair(protocol=protocol,
        task_plan=task_plan, receipts_by_arm={arm: {} for arm in arms},
        expected_protocol_digest=protocol["protocol_digest"],
        owner_score=owner_score)

    assert report["owner_score_exact_match"] is True
    assert report["recomputed_owner_score_digest"] == owner_score["score_digest"]


def test_v7_execution_rebinding_keeps_prompt_and_migration_bound() -> None:
    preview = {
        "protocol_digest": "sha256:" + "1" * 64,
        "owner_prompt_pair_preview_digest": "sha256:" + "2" * 64,
        "preview_request_digests": {"strategy_included": "sha256:" + "3" * 64,
            "strategy_omitted": "sha256:" + "4" * 64},
        "invocation_prompt_digests": {"strategy_included": "sha256:" + "5" * 64,
            "strategy_omitted": "sha256:" + "6" * 64},
        "source_identity_migration_digest": "sha256:" + "7" * 64,
        "task_digest": "sha256:" + "8" * 64,
    }
    execution = {**preview,
        "protocol_digest": "sha256:" + "9" * 64,
        "owner_prompt_pair_preview_digest": "sha256:" + "a" * 64,
        "preview_request_digests": {"strategy_included": "sha256:" + "b" * 64,
            "strategy_omitted": "sha256:" + "c" * 64}}
    report = {"strategy_pair_protocol": preview,
        "source_identity_migration": {
            "migration_digest": preview["source_identity_migration_digest"]}}
    verification = {"protocol_digest": preview["protocol_digest"],
        "source_identity_migration_verified": True}

    assert independent_scorer._preflight_execution_protocol_rebindings(
        preflight_report=report, execution_protocol=execution,
        verification=verification) == [
            "owner_prompt_pair_preview_digest", "preview_request_digests"]


def test_v7_execution_rebinding_rejects_prompt_or_migration_changes() -> None:
    preview = {
        "protocol_digest": "sha256:" + "1" * 64,
        "owner_prompt_pair_preview_digest": "sha256:" + "2" * 64,
        "preview_request_digests": {"strategy_included": "sha256:" + "3" * 64,
            "strategy_omitted": "sha256:" + "4" * 64},
        "invocation_prompt_digests": {"strategy_included": "sha256:" + "5" * 64,
            "strategy_omitted": "sha256:" + "6" * 64},
        "source_identity_migration_digest": "sha256:" + "7" * 64,
        "task_digest": "sha256:" + "8" * 64,
    }
    report = {"strategy_pair_protocol": preview,
        "source_identity_migration": {
            "migration_digest": preview["source_identity_migration_digest"]}}
    verification = {"protocol_digest": preview["protocol_digest"],
        "source_identity_migration_verified": True}
    execution = {**preview, "protocol_digest": "sha256:" + "9" * 64,
        "owner_prompt_pair_preview_digest": "sha256:" + "a" * 64,
        "preview_request_digests": {"strategy_included": "sha256:" + "b" * 64,
            "strategy_omitted": "sha256:" + "c" * 64},
        "invocation_prompt_digests": {"strategy_included": "sha256:" + "d" * 64,
            "strategy_omitted": "sha256:" + "e" * 64}}

    with pytest.raises(IndependentScoreError,
            match="execution_protocol_preflight_binding_mismatch"):
        independent_scorer._preflight_execution_protocol_rebindings(
            preflight_report=report, execution_protocol=execution,
            verification=verification)


def test_malformed_confidence_does_not_discard_answer_scoring(monkeypatch) -> None:
    probes = ["probe-1", "probe-2", "probe-3"]
    predictions = {"probe-1": 7, "probe-2": None, "probe-3": 13}
    confidence, status = strategy_intervention._normalize_confidence_for_scoring(
        [9000, 6000, 8500], probes, predictions=predictions)

    assert confidence == {}
    assert status == "answer_confidence_mismatch"

    monkeypatch.setattr(strategy_intervention,
        "validate_strategy_inclusion_protocol", lambda *, protocol: None)
    protocol = {
        "schema_version": strategy_intervention.LEGACY_SCHEMA_VERSION,
        "protocol_digest": "sha256:" + "a" * 64,
        "probe_binding_digests": probes,
    }
    score = strategy_intervention.score_strategy_inclusion_pair(
        protocol=protocol,
        answer_key={"probe-1": 7, "probe-2": 11, "probe-3": 17},
        predictions={
            "strategy_included": predictions,
            "strategy_omitted": predictions,
        },
        confidence_basis_points={
            "strategy_included": confidence,
            "strategy_omitted": confidence,
        },
    )

    assert score["correct_counts"] == {
        "strategy_included": 1, "strategy_omitted": 1}
    assert score["answered_counts"] == {
        "strategy_included": 2, "strategy_omitted": 2}
    assert score["abstained_counts"] == {
        "strategy_included": 1, "strategy_omitted": 1}


def test_independent_scorer_keeps_answers_when_confidence_conflicts(monkeypatch) -> None:
    probes = ["probe-1", "probe-2"]
    model_identity = {"model": "test-model"}
    generation_config = {"temperature": 0}
    prompt_digest = "a" * 64
    task_digest = "sha256:" + "b" * 64
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["answers", "confidence_basis_points"],
        "properties": {
            "answers": {"type": "array", "minItems": 2, "maxItems": 2,
                "items": {"anyOf": [{"type": "integer"},
                    {"type": "null"}]}},
            "confidence_basis_points": {"type": "array", "minItems": 2,
                "maxItems": 2, "items": {"anyOf": [
                    {"type": "integer"}, {"type": "null"}]}},
        },
    }
    request = {
        "request_id": "lmreq-" + "c" * 24,
        "request_digest": "c" * 64,
        "prompt_digest": prompt_digest,
        "active_model_identity": model_identity,
        "upstream_evidence": {"objective_task_digest": task_digest},
        "structured_output_schema": schema,
    }
    posture = independent_scorer.SESSION_ONLY_POSTURE
    request_binding = independent_scorer._normalized_request_digest(
        request, posture)
    output_text = '{"answers":[7,null],"confidence_basis_points":[9000,6000]}'
    receipt = {
        "request": request,
        "effects": {"local_model_inference": True},
        "status": "admitted_completed",
        "output_truncated": False,
        "fallback_occurred": False,
        "generation_config": generation_config,
        "output_text": output_text,
        "output_digest": independent_scorer._receipt_output_digest(output_text),
        "receipt_id": "receipt-test",
        "receipt_digest": "digest-test",
    }
    protocol = {
        "invocation_prompt_digests": {"strategy_included":
            "sha256:" + prompt_digest},
        "preview_request_digests": {"strategy_included":
            "sha256:" + request_binding},
        "request_digest_binding_posture": posture,
        "target_model_identity_digest":
            independent_scorer._payload_digest(model_identity),
        "task_digest": task_digest,
        "generation_config_digest":
            independent_scorer._payload_digest(generation_config),
    }
    monkeypatch.setattr(independent_scorer, "validate_receipt",
        lambda receipt: (True, []))

    answers, confidence, _bindings, confidence_status = (
        independent_scorer._read_receipt_output(
            receipt, arm="strategy_included", protocol=protocol,
            probes=probes))

    assert answers == [7, None]
    assert confidence is None
    assert confidence_status == "answer_confidence_mismatch"

