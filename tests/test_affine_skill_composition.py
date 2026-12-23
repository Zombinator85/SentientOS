from __future__ import annotations

import hashlib
import json

import pytest

from sentientos.affine_skill_composition import (
    AffineSkillCompositionError,
    affine_skill_from_retained_record,
    build_experimental_context_transfer_protocol,
    enumerate_ordered_compositions,
    select_composed_relation,
)


def _skill(skill_id: str, multiplier: int, offset: int, digit: str,
        context: str = "ctx_" + "f" * 64):
    return {
        "skill_id": skill_id,
        "record_digest": "sha256:" + digit * 64,
        "source_task_digest": "sha256:" + digit * 64,
        "recurrence_context_id": context,
        "epistemic_status": "untrusted_historical_interpretation_candidate",
        "relation": {"multiplier": multiplier, "offset": offset},
    }


def _digest(value) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _retained_record(*,
        interpretation: str = "The rule is output = 37 * input + 41",
        observations=None):
    selected_facts = [{
        "payload": {
            "objective_task_descriptor": {
                "task_digest": "sha256:" + "3" * 64,
                "task_family_id": "integer_affine_prediction",
                "training_evidence_provenance": (
                    "deterministic_fixture_oracle_not_physical_measurement"),
                "recurrence_context_id": "ctx_" + "a" * 64,
                "synthetic_training_observations": observations or [
                    {"input": 0, "output": 41},
                    {"input": 1, "output": 78},
                ],
            }
        }
    }]
    candidate_semantic = {
        "interpretation": interpretation,
        "epistemic_status": "untrusted_historical_interpretation_candidate",
        "selected_facts": selected_facts,
    }
    candidate_digest = _digest(candidate_semantic)
    candidate = {
        **candidate_semantic,
        "candidate_id": "devcand-" + candidate_digest.removeprefix(
            "sha256:")[:24],
        "candidate_digest": candidate_digest,
    }
    record_semantic = {
        "candidate": candidate,
        "current_truth": False,
        "authority": False,
        "policy": False,
        "canonical_explicit_user_retention": False,
        "schema_version": "sentientos.resident_developmental_writeback:v1",
        "epistemic_posture": "historical_interpretation_not_current_truth",
    }
    record_digest = _digest(record_semantic)
    return {
        **record_semantic,
        "record_id": "devrec-" + record_digest.removeprefix("sha256:")[:24],
        "record_digest": record_digest,
    }


def test_retained_record_adapter_verifies_identity_and_preserves_status() -> None:
    record = _retained_record()
    skill = affine_skill_from_retained_record(record)

    assert skill["skill_id"] == record["record_id"]
    assert skill["record_digest"] == record["record_digest"]
    assert skill["relation"] == {"multiplier": 37, "offset": 41}
    assert skill["epistemic_status"] == (
        "untrusted_historical_interpretation_candidate")


def test_retained_record_adapter_rejects_digest_tampering_and_rule_mismatch() -> None:
    tampered = _retained_record()
    tampered["candidate"]["interpretation"] = "output = 37 * input + 42"
    with pytest.raises(AffineSkillCompositionError,
            match="retained_affine_record_identity_invalid"):
        affine_skill_from_retained_record(tampered)

    mismatch = _retained_record(observations=[
        {"input": 0, "output": 40},
        {"input": 1, "output": 77},
    ])
    with pytest.raises(AffineSkillCompositionError,
            match="retained_affine_interpretation_source_mismatch"):
        affine_skill_from_retained_record(mismatch)


def test_ordered_compositions_apply_second_relation_after_first() -> None:
    candidates = enumerate_ordered_compositions([
        _skill("scale_then_shift", 101, 103, "1"),
        _skill("triple_then_add", 107, 109, "2"),
    ])

    by_order = {tuple(row["source_skill_ids"]): row for row in candidates}
    assert by_order[("scale_then_shift", "triple_then_add")]["relation"] == {
        "multiplier": 10807, "offset": 11130}
    assert by_order[("triple_then_add", "scale_then_shift")]["relation"] == {
        "multiplier": 10807, "offset": 11112}
    assert all(row["authority"] is False
        and row["production_eligible"] is False for row in candidates)


def test_two_support_rows_select_composed_relation_without_order_input() -> None:
    skills = [_skill("A", 101, 103, "1"), _skill("B", 107, 109, "2")]

    selected = select_composed_relation(skills=skills,
        evaluator_feedback=[
            {"probe_input": 5, "source_feedback_answer": 65165, "recurrence_context_id": "ctx_" + "f" * 64},
            {"probe_input": 9, "source_feedback_answer": 108393, "recurrence_context_id": "ctx_" + "f" * 64},
        ])

    assert selected["status"] == "unique_composed_relation_matches_support"
    assert selected["relation"] == {"multiplier": 10807, "offset": 11130}
    assert selected["support_count"] == 2
    assert selected["candidate_count"] == 2
    assert selected["matched_compositions"][0]["source_skill_ids"] == ["A", "B"]
    assert selected["authority"] is False
    assert selected["epistemic_status"] == "provisional_experimental_composition"
    assert selected["matched_compositions"][0]["source_epistemic_statuses"] == [
        "untrusted_historical_interpretation_candidate",
        "untrusted_historical_interpretation_candidate"]
    assert selected["production_eligible"] is False
    assert selected["persistent_write_performed"] is False


def test_one_feedback_label_can_select_a_unique_composition_order() -> None:
    skills = [_skill("A", 19, 23, "1"), _skill("B", 29, 31, "2")]

    selected = select_composed_relation(skills=skills,
        evaluator_feedback=[{
            "probe_input": 7,
            "source_feedback_answer": 4555,
            "recurrence_context_id": "ctx_" + "f" * 64,
        }])

    assert selected["status"] == "unique_composed_relation_matches_support"
    assert selected["relation"] == {"multiplier": 551, "offset": 698}
    assert selected["support_count"] == 1
    assert selected["support_mode"] == "single_label_candidate_discrimination"
    assert selected["matched_compositions"][0]["source_skill_ids"] == ["A", "B"]
    assert selected["authority"] is False
    assert selected["production_eligible"] is False


def test_one_feedback_label_that_hits_an_intersection_remains_ambiguous() -> None:
    skills = [
        _skill("A", 5, 0, "1"),
        _skill("B", 7, 0, "2"),
        _skill("C", 5, 2, "3"),
    ]

    selected = select_composed_relation(skills=skills,
        evaluator_feedback=[{
            "probe_input": 0,
            "source_feedback_answer": 2,
            "recurrence_context_id": "ctx_" + "f" * 64,
        }])

    assert selected["status"] == "ambiguous_composed_candidates"
    assert selected["relation"] is None
    assert selected["support_count"] == 1
    assert selected["support_mode"] == "single_label_candidate_discrimination"


def test_unrelated_support_and_repeated_inputs_do_not_select_a_composition() -> None:
    skills = [_skill("A", 101, 103, "1"), _skill("B", 107, 109, "2")]

    unmatched = select_composed_relation(skills=skills,
        evaluator_feedback=[
            {"probe_input": 5, "source_feedback_answer": 65166, "recurrence_context_id": "ctx_" + "f" * 64},
            {"probe_input": 9, "source_feedback_answer": 108394, "recurrence_context_id": "ctx_" + "f" * 64},
        ])
    assert unmatched["status"] == "no_composed_candidate_matches_support"
    assert unmatched["relation"] is None

    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_feedback_inputs_repeated"):
        select_composed_relation(skills=skills,
            evaluator_feedback=[
                {"probe_input": 5, "source_feedback_answer": 65165, "recurrence_context_id": "ctx_" + "f" * 64},
                {"probe_input": 5, "source_feedback_answer": 65165, "recurrence_context_id": "ctx_" + "f" * 64},
            ])


def test_duplicate_source_identity_and_invalid_feedback_are_rejected() -> None:
    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_identity_invalid"):
        enumerate_ordered_compositions([
            _skill("A", 101, 103, "1"), _skill("B", 107, 109, "1")])

    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_feedback_row_invalid"):
        select_composed_relation(
            skills=[_skill("A", 101, 103, "1"), _skill("B", 107, 109, "2")],
            evaluator_feedback=[
                {"probe_input": True, "source_feedback_answer": 65165},
                {"probe_input": 9, "source_feedback_answer": 108393, "recurrence_context_id": "ctx_" + "f" * 64},
            ])


def test_cross_context_skills_are_blocked_without_explicit_protocol() -> None:
    skills = [
        _skill("A", 101, 103, "1", "ctx_" + "a" * 64),
        _skill("B", 107, 109, "2", "ctx_" + "b" * 64),
    ]
    assert enumerate_ordered_compositions(skills) == []


def test_feedback_cannot_select_composition_from_another_source_context() -> None:
    context_a, context_b = "ctx_" + "a" * 64, "ctx_" + "b" * 64
    skills = [
        _skill("A1", 2, 1, "1", context_a),
        _skill("A2", 3, 2, "2", context_a),
        _skill("B1", 5, 1, "3", context_b),
        _skill("B2", 7, 3, "4", context_b),
    ]

    selected = select_composed_relation(skills=skills,
        evaluator_feedback=[{
            "probe_input": 0,
            "source_feedback_answer": 10,
            "recurrence_context_id": context_a,
        }])

    assert selected["status"] == "no_composed_candidate_matches_support"
    assert selected["relation"] is None
    assert selected["candidate_count"] == 2
    assert selected["matched_compositions"] == []


def test_unprotocolled_selection_rejects_mixed_feedback_contexts() -> None:
    context_a, context_b = "ctx_" + "a" * 64, "ctx_" + "b" * 64
    skills = [
        _skill("A1", 2, 1, "1", context_a),
        _skill("A2", 3, 2, "2", context_a),
        _skill("B1", 5, 1, "3", context_b),
        _skill("B2", 7, 3, "4", context_b),
    ]

    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_feedback_context_mismatch"):
        select_composed_relation(skills=skills,
            evaluator_feedback=[
                {"probe_input": 0, "source_feedback_answer": 5,
                    "recurrence_context_id": context_a},
                {"probe_input": 1, "source_feedback_answer": 11,
                    "recurrence_context_id": context_b},
            ])


def test_frozen_cross_context_protocol_scopes_composition_and_feedback() -> None:
    context_a, context_b, target_context = (
        "ctx_" + "a" * 64, "ctx_" + "b" * 64, "ctx_" + "c" * 64)
    skills = [
        _skill("A", 101, 103, "1", context_a),
        _skill("B", 107, 109, "2", context_b),
    ]
    protocol = build_experimental_context_transfer_protocol(
        experiment_id="affine-composition-pilot-v1",
        target_recurrence_context_id=target_context,
        allowed_source_context_pairs=[[context_a, context_b]],
    )

    selected = select_composed_relation(skills=skills,
        evaluator_feedback=[
            {"probe_input": 5, "source_feedback_answer": 65165,
                "recurrence_context_id": target_context},
            {"probe_input": 9, "source_feedback_answer": 108393,
                "recurrence_context_id": target_context},
        ], context_transfer_protocol=protocol)

    assert selected["status"] == "unique_composed_relation_matches_support"
    assert selected["relation"] == {"multiplier": 10807, "offset": 11130}
    match = selected["matched_compositions"][0]
    assert match["source_recurrence_context_ids"] == [context_a, context_b]
    assert match["target_recurrence_context_id"] == target_context
    assert match["context_transfer_protocol_digest"] == protocol["protocol_digest"]
    assert selected["authority"] is False


def test_cross_context_protocol_digest_and_target_context_are_enforced() -> None:
    context_a, context_b, target_context = (
        "ctx_" + "a" * 64, "ctx_" + "b" * 64, "ctx_" + "c" * 64)
    skills = [
        _skill("A", 101, 103, "1", context_a),
        _skill("B", 107, 109, "2", context_b),
    ]
    protocol = build_experimental_context_transfer_protocol(
        experiment_id="affine-composition-pilot-v1",
        target_recurrence_context_id=target_context,
        allowed_source_context_pairs=[[context_a, context_b]],
    )
    tampered = {**protocol, "experiment_id": "other-study"}
    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_context_protocol_digest_invalid"):
        enumerate_ordered_compositions(skills,
            context_transfer_protocol=tampered)

    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_feedback_context_mismatch"):
        select_composed_relation(skills=skills,
            evaluator_feedback=[
                {"probe_input": 5, "source_feedback_answer": 65165,
                    "recurrence_context_id": context_a},
                {"probe_input": 9, "source_feedback_answer": 108393,
                    "recurrence_context_id": context_a},
            ], context_transfer_protocol=protocol)


def test_skill_composition_rejects_coefficient_overflow() -> None:
    with pytest.raises(AffineSkillCompositionError,
            match="affine_skill_composition_out_of_range"):
        enumerate_ordered_compositions([
            _skill("A", 1_000_000, 0, "1"),
            _skill("B", 1_000_000, 0, "2"),
        ])
