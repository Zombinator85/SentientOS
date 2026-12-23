from __future__ import annotations

import json
from typing import Any

import pytest

from sentientos.cross_family_feedback_transfer_preflight import (
    make_cross_family_feedback_transfer_preflight,
    verify_cross_family_feedback_transfer_preflight,
)
from sentientos.resident_developmental_cognition import (
    _cross_family_feedback_applicability_proof,
    _cross_family_feedback_applicability_prompt_projection,
    _candidate_integer_affine_strategy_from_history,
    _execute_cross_family_feedback_applicability_proof,
    _verify_cross_family_feedback_applicability_proof,
)

pytestmark = pytest.mark.no_legacy_skip


def _history() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    packets: list[dict[str, Any]] = []
    bindings: list[dict[str, Any]] = []
    for run_index, start in enumerate((20, 30)):
        record_id = f"record-{run_index}"
        record_digest = "sha256:" + f"{run_index + 1:064x}"
        run_id = f"run-{run_index}"
        run_digest = "sha256:" + f"{run_index + 11:064x}"
        task_digest = "sha256:" + f"{run_index + 21:064x}"
        score_digest = "sha256:" + f"{run_index + 31:064x}"
        feedback_digest = "sha256:" + f"{run_index + 41:064x}"
        source_fact_id = f"fact-{run_index}"
        context_id = "ctx_" + f"{run_index + 1:064x}"
        rows = [{
            "probe_input": start + index,
            "source_feedback_answer": 2 * (start + index) + 1,
            "source_feedback_digest": feedback_digest,
        } for index in range(3)]
        experience = {
            "task_family_id": "integer_affine_prediction",
            "model_identity_relation": "model_identity_unbound",
            "candidate_integer_affine_strategy_withheld": None,
            "candidate_integer_affine_strategy_source_outcomes_unsettled": None,
            "source_feedback_policy": (
                "deterministic_source_evaluator_feedback_after_attempt:v1"),
            "source_feedback_examples": rows,
            "source_feedback_observation_count": len(rows),
            "source_feedback_digest": feedback_digest,
            "source_recurrence_context_id": context_id,
            "source_recurrence_context_status": "stable",
            "controlled_task_effect": {
                "effect_classification": "history_favorable",
                "posture": "complete_comparable_condition_scores",
            },
            "source_fact_id": source_fact_id,
            "source_run_id": run_id,
            "source_run_digest": run_digest,
            "source_task_digest": task_digest,
            "source_score_digest": score_digest,
            "source_active_model_identity_digest": None,
            "source_active_model_identity": None,
            "model_identity_binding_posture": "source_model_identity_unbound",
            "evaluator": "deterministic_exact_integer_suite_oracle_v2",
            "historical_only": True,
            "current_truth": False,
            "authority": False,
            "examples": [],
        }
        packets.append({
            "record_id": record_id,
            "record_digest": record_digest,
            "task_relevant_experience": [experience],
        })
        bindings.append({
            "record_id": record_id,
            "record_digest": record_digest,
            "source_fact_id": source_fact_id,
            "source_run_id": run_id,
            "source_run_digest": run_digest,
            "source_task_digest": task_digest,
            "source_score_digest": score_digest,
            "source_feedback_digest": feedback_digest,
            "source_feedback_observation_count": len(rows),
            "source_recurrence_context_id": context_id,
            "source_recurrence_context_status": "stable",
        })
    return packets, bindings


def _target(task_family_id: str, digest: str) -> dict[str, Any]:
    return {
        "task_family_id": task_family_id,
        "task_digest": digest * 64,
        "task_digest_posture": "salted_private_oracle_commitment:v3",
        "family_posture": "operator_declared_protocol_bound",
        "requires_task_family_history": True,
        "history_task_family_ids": [],
        "recurrence_context_id": "ctx_" + "f" * 64,
        "recurrence_context_status": "stable",
    }


def test_cross_family_feedback_proof_binds_owner_sources_and_exact_registry_mapping() -> None:
    packets, bindings = _history()
    candidate = _candidate_integer_affine_strategy_from_history(
        packets, task_family_id="integer_affine_prediction")
    assert candidate is not None
    assert candidate["relation"] == "output = 2 * input + 1"

    proof = _cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "a"),
        source_record_bindings=bindings,
    )

    assert proof is not None
    assert proof["relation"] == "output = 2 * input + 1"
    assert proof["candidate_selection_work"] == {
        "schema_version": "sentientos.cross_family_candidate_selection_work:v1",
        "history_packet_scans": 2,
        "task_experience_scans": 2,
        "source_feedback_observations_fit": 6,
        "candidate_relation_fit_attempts": 1,
        "candidate_example_checks": 6,
        "candidate_target_mapping_checks": 1,
        "wall_clock_cost_measured": False,
        "complete_lifecycle_cost": False,
    }
    assert proof["source_task_family_id"] == "integer_affine_prediction"
    assert proof["source_record_count"] == 2
    assert proof["source_feedback_observation_count"] == 6
    assert proof["supporting_distinct_input_count"] == 6
    assert proof["raw_source_answers_included"] is False
    assert proof["target_answers_inspected"] is False
    assert proof["held_out_transfer_evaluated"] is False
    assert proof["learning_established"] is False
    assert proof["authority"] is False
    assert all("source_feedback_answer" not in str(item)
        for item in proof["source_record_bindings"])
    assert _verify_cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "a"),
        proof=proof,
    ) == proof
    projection = _cross_family_feedback_applicability_prompt_projection(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "a"),
        proof=proof,
    )
    assert projection is not None
    assert projection["relation"] == "output = 2 * input + 1"
    assert projection["target_task_digest"] == "a" * 64
    assert projection["proof_digest"] == proof["proof_digest"]
    assert projection["use_policy"] == (
        "caller_must_bind_target_probes_before_fallible_relation_application")
    assert projection["raw_source_answers_included"] is False
    assert projection["target_answers_inspected"] is False
    assert projection["held_out_transfer_evaluated"] is False
    assert projection["learning_established"] is False
    assert projection["authority"] is False
    assert "source_feedback_answer" not in str(projection)
    assert _execute_cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "a"),
        proof=proof,
        probe_inputs=(7, 8, 9),
    ) == [15, 17, 19]
    assert _execute_cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "a"),
        proof=proof,
        probe_inputs=(10,),
    ) is None

    tampered_proof = {**proof, "relation": "output = 3 * input - 2"}
    assert _verify_cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "b"),
        proof=tampered_proof,
    ) is None
    assert _cross_family_feedback_applicability_prompt_projection(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "b"),
        proof=tampered_proof,
    ) is None


def test_cross_family_feedback_proof_rejects_mapping_binding_and_context_drift() -> None:
    packets, bindings = _history()
    assert _cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_secondary_mapping_v1", "b"),
        source_record_bindings=bindings,
    ) is None

    wrong_feedback = [dict(item) for item in bindings]
    wrong_feedback[0]["source_feedback_digest"] = "sha256:" + "f" * 64
    assert _cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "c"),
        source_record_bindings=wrong_feedback,
    ) is None

    changed_context = [dict(item) for item in bindings]
    changed_context[0]["source_recurrence_context_status"] = "changed"
    assert _cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "d"),
        source_record_bindings=changed_context,
    ) is None

    incomplete_sources = bindings[:1]
    assert _cross_family_feedback_applicability_proof(
        history=packets,
        target_task_descriptor=_target(
            "rootless_integer_affine_transfer_low_range_v6", "e"),
        source_record_bindings=incomplete_sources,
    ) is None


def test_cross_family_preflight_freezes_answer_free_present_withheld_prompt_pair() -> None:
    packets, bindings = _history()
    target = _target("rootless_integer_affine_transfer_low_range_v6", "a")
    proof = _cross_family_feedback_applicability_proof(
        history=packets, target_task_descriptor=target,
        source_record_bindings=bindings)
    assert proof is not None
    args = {
        "history": packets, "target_task_descriptor": target,
        "proof": proof, "target_probe_inputs": (7, 8, 9),
        "protocol_id": "cross-family-v1",
        "protocol_digest": "sha256:" + "a" * 64,
        "implementation_revision": "b" * 40,
        "implementation_source_digest": "sha256:" + "c" * 64,
    }
    preflight = make_cross_family_feedback_transfer_preflight(**args)
    assert verify_cross_family_feedback_transfer_preflight(
        preflight=preflight, **args) == preflight
    assert preflight["source_answers_included"] is False
    assert preflight["target_answers_included"] is False
    assert preflight["held_out_transfer_evaluated"] is False
    assert preflight["model_inference_performed"] is False
    assert preflight["learning_established"] is False
    assert preflight["candidate_selection_cost_status"] == (
        "bounded_deterministic_counts_recorded")
    assert preflight["candidate_selection_work"] == proof[
        "candidate_selection_work"]
    present, withheld = preflight["prompt_pair"]
    assert present["condition_id"] == "cross_family_feedback_present"
    assert withheld["condition_id"] == "cross_family_feedback_withheld"
    present_prompt = json.loads(present["prompt"])
    withheld_prompt = json.loads(withheld["prompt"])
    present_base = dict(present_prompt)
    withheld_base = dict(withheld_prompt)
    present_base.pop("candidate_applicability")
    withheld_base.pop("candidate_applicability")
    assert present_base == withheld_base
    assert present_prompt["target_task"] == withheld_prompt["target_task"]
    assert present_prompt["target_task"]["probe_inputs"] == [7, 8, 9]
    assert present_prompt["candidate_applicability"]["relation"] == (
        "output = 2 * input + 1")
    assert withheld_prompt["candidate_applicability"] is None
    assert "source_feedback_answer" not in present["prompt"]
    assert "record-0" not in present["prompt"]
    tampered = {**preflight, "target_answers_included": True}
    with pytest.raises(ValueError, match="artifact_mismatch"):
        verify_cross_family_feedback_transfer_preflight(
            preflight=tampered, **args)


def test_cross_family_preflight_rejects_source_probe_reuse_and_bad_target_range() -> None:
    packets, bindings = _history()
    target = _target("rootless_integer_affine_transfer_low_range_v6", "a")
    proof = _cross_family_feedback_applicability_proof(
        history=packets, target_task_descriptor=target,
        source_record_bindings=bindings)
    assert proof is not None
    args = {
        "history": packets, "target_task_descriptor": target,
        "proof": proof, "protocol_id": "cross-family-v1",
        "protocol_digest": "sha256:" + "a" * 64,
        "implementation_revision": "b" * 40,
        "implementation_source_digest": "sha256:" + "c" * 64,
    }
    with pytest.raises(ValueError, match="target_probe_out_of_range"):
        make_cross_family_feedback_transfer_preflight(
            **args, target_probe_inputs=(10,))

    same_context_target = {**target,
        "recurrence_context_id": bindings[0]["source_recurrence_context_id"]}
    with pytest.raises(ValueError, match="source_target_overlap"):
        make_cross_family_feedback_transfer_preflight(
            **{**args, "target_task_descriptor": same_context_target},
            target_probe_inputs=(7, 8, 9))

    overlap_history = [dict(packet) for packet in packets]
    overlap_history[0] = dict(packets[0])
    overlap_experience = dict(
        overlap_history[0]["task_relevant_experience"][0])
    overlap_rows = [dict(row) for row in overlap_experience[
        "source_feedback_examples"]]
    overlap_rows[0]["probe_input"] = 7
    overlap_rows[0]["source_feedback_answer"] = 15
    overlap_experience["source_feedback_examples"] = overlap_rows
    overlap_history[0]["task_relevant_experience"] = [overlap_experience]
    overlap_proof = _cross_family_feedback_applicability_proof(
        history=overlap_history, target_task_descriptor=target,
        source_record_bindings=bindings)
    assert overlap_proof is not None
    with pytest.raises(ValueError, match="source_target_overlap"):
        make_cross_family_feedback_transfer_preflight(
            **{**args, "history": overlap_history, "proof": overlap_proof},
            target_probe_inputs=(7, 8, 9))
