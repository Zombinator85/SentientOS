from __future__ import annotations

import pytest

from sentientos.developmental_model_replacement_experiment import (
    OBJECTIVE_SOURCE_FEEDBACK_POLICY, ObjectivePredictionTask,
)
from sentientos.objective_task_family_registry import (
    ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
)
from sentientos.resident_developmental_cognition import (
    _candidate_integer_affine_strategy_from_history,
)


pytestmark = pytest.mark.no_legacy_skip


def _source_packet(*, family: str, run_number: int, probe_inputs: list[int],
        multiplier: int, offset: int) -> dict[str, object]:
    run_digest = f"sha256:{run_number:064x}"
    source_identity_digest = "sha256:" + "a" * 64
    feedback_digest = f"sha256:{run_number + 10:064x}"
    feedback = [{
        "probe_input": value,
        "source_feedback_answer": multiplier * value + offset,
        "source_feedback_digest": feedback_digest,
    } for value in probe_inputs]
    return {
        "record_id": f"devrec-{run_number:024x}",
        "record_digest": f"sha256:{run_number + 20:064x}",
        "task_relevant_experience": [{
            "task_family_id": family,
            "model_identity_relation": "same_active_model_identity",
            "candidate_integer_affine_strategy_withheld": None,
            "candidate_integer_affine_strategy_source_outcomes_unsettled": None,
            "controlled_task_effect": {
                "effect_classification": "history_favorable",
                "posture": "verified_source_feedback_fixture",
            },
            "source_feedback_policy": OBJECTIVE_SOURCE_FEEDBACK_POLICY,
            "source_feedback_examples": feedback,
            "source_feedback_observation_count": len(feedback),
            "source_feedback_digest": feedback_digest,
            "source_fact_id": f"fact-{run_number}",
            "source_run_id": f"devexp-run-{run_number:024x}",
            "source_run_digest": run_digest,
            "source_task_digest": f"sha256:{run_number + 30:064x}",
            "source_score_digest": f"sha256:{run_number + 40:064x}",
            "source_active_model_identity_digest": source_identity_digest,
            "source_active_model_identity": None,
            "source_active_model_identity_projection_posture": (
                "verified_source_identity_map_omitted_digest_bound_to_record:v1"),
            "model_identity_binding_posture": "protocol_bound_source_identity",
            "target_active_model_identity_digest": source_identity_digest,
            "evaluator": "deterministic_exact_integer_suite_oracle_v2",
            "historical_only": True,
            "current_truth": False,
            "authority": False,
            "examples": [],
        }],
    }


def test_distinct_registered_lessons_coexist_without_cross_family_mixing() -> None:
    specifications = (
        (ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY, 2, 1, 1),
        (ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY, 3, -2, 3),
    )
    packets: list[dict[str, object]] = []
    for family, multiplier, offset, run_base in specifications:
        packets.extend((
            _source_packet(family=family, run_number=run_base,
                probe_inputs=[2, 3, 4], multiplier=multiplier, offset=offset),
            _source_packet(family=family, run_number=run_base + 1,
                probe_inputs=[5, 6, 7], multiplier=multiplier, offset=offset),
        ))

    candidates = {}
    for family, multiplier, offset, _run_base in specifications:
        candidate = _candidate_integer_affine_strategy_from_history(
            packets, task_family_id=family, history_task_family_ids=(family,))
        assert candidate is not None
        assert candidate["relation"] == (
            f"output = {multiplier} * input "
            f"{'+' if offset >= 0 else '-'} {abs(offset)}")
        assert candidate["supporting_run_count"] == 2
        assert candidate["supporting_distinct_input_count"] == 6
        assert candidate["supporting_evidence_regime"] == (
            "verified_source_evaluator_feedback")
        candidates[family] = candidate

    assert candidates[ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY][
        "relation"] != candidates[ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY][
            "relation"]
    assert _candidate_integer_affine_strategy_from_history(
        packets, task_family_id=ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
        history_task_family_ids=(
            ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
            ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY)) is None


def test_second_rule_family_uses_its_own_fixed_mapping_and_probe_roles() -> None:
    recurrence_context_id = "ctx_" + "a" * 64
    source = ObjectivePredictionTask(3, -2, 2, (3, 4),
        task_family_id=ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
        family_contract_version=7, response_contract_version=1,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status="stable")
    target = ObjectivePredictionTask(3, -2, 10, (11, 12),
        task_family_id=ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
        requires_task_family_history=True, family_contract_version=7,
        response_contract_version=1,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status="stable")

    assert source.specification()["probe_inputs"] == [2, 3, 4]
    assert target.specification()["probe_inputs"] == [10, 11, 12]
    with pytest.raises(ValueError, match="mapping_contract_mismatch"):
        ObjectivePredictionTask(2, 1, 2, (3, 4),
            task_family_id=ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY,
            family_contract_version=7).specification()
