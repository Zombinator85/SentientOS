from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from sentientos import resident_developmental_cognition as cognition
from work.join_history_prompt_exposure_score import join
from work.negative_guidance_intervention import digest

pytestmark = pytest.mark.no_legacy_skip


def _exposure_fixture(*, selection_matches: bool = True) -> dict[str, object]:
    record_id = "devrec-" + "1" * 24
    record_digest = digest({"record": 1})
    task_digest = digest({"task": 1})
    plan_digest = digest({"plan": 1})
    receipt_digest = digest({"receipt": 1}).removeprefix("sha256:")
    request_digest = digest({"request": 1}).removeprefix("sha256:")
    prompt_digest = "a" * 64
    output_digest = digest({"output": 1}).removeprefix("sha256:")
    projection: dict[str, object] = {
        "schema_version": "sentientos.task_family_history_prompt_projection:v36",
        "task_family_id": "registered-affine-family",
        "selected_record_count": 1,
        "task_relevant_record_count": 1,
        "records": [{
            "record_id": record_id,
            "record_digest": record_digest,
            "score_bound_source_score_digests": [digest({"source": 1})],
        }],
        "rejected_affine_guesses": [],
        "candidate_integer_affine_strategies": [],
        "accumulated_candidate_integer_affine_strategy": None,
        "governed_request_prompt_digest": prompt_digest,
        "prompt_binding_posture": "exact_governed_request_prompt_digest",
        "task_probe_input_count": 2,
        "task_probe_input_digest": task_digest,
    }
    projection["projection_digest"] = cognition._digest(projection)
    request = {
        "request_id": "lmreq-test",
        "request_digest": request_digest,
        "prompt_digest": prompt_digest,
        "upstream_evidence": {
            "objective_task_digest": task_digest,
            "objective_task_plan_digest": plan_digest,
            "task_family_history_prompt_projection": projection,
            "developmental_history_selection": {
                "selected_records": ([{
                    "record_id": record_id,
                    "record_digest": record_digest,
                }] if selection_matches else []),
            },
        },
    }
    observation = {
        "inference_receipt_id": "receipt-test",
        "inference_receipt_digest": receipt_digest,
        "request_digest": request_digest,
        "output_digest": output_digest,
        "active_model_identity": {"model": "fixed-model"},
    }
    receipt = {
        "receipt_id": "receipt-test",
        "receipt_digest": receipt_digest,
        "request": request,
    }
    owner = SimpleNamespace(
        verified_cognition_observation=lambda _id, _digest: observation,
        _verify_observation_invocation=lambda _observation: receipt,
    )
    exposure = cognition.ResidentDevelopmentalCognitionOwner.verified_history_prompt_exposure(
        owner, "observation-test", digest({"observation": 1}))
    return exposure


def test_exposure_projection_is_digest_bound_and_answer_free() -> None:
    exposure = _exposure_fixture()

    assert exposure["posture"] == "exact_governed_request_prompt_digest"
    assert exposure["task_binding_posture"] == "exact_task_plan_and_probe_set"
    assert exposure["authority"] is False
    assert exposure["exposure_claim"] == (
        "request_content_only_no_attention_or_causal_claim")
    assert exposure["records"][0]["record_digest"] == digest({"record": 1})
    assert not {"answer", "answers", "raw_model_output"}.intersection(exposure)
    assert cognition._digest({key: value for key, value in exposure.items()
        if key != "exposure_digest"}) == exposure["exposure_digest"]


def test_exposure_projection_rejects_selection_record_mismatch() -> None:
    with pytest.raises(cognition.ResidentDevelopmentalCognitionError,
            match="history_prompt_exposure_projection_invalid"):
        _exposure_fixture(selection_matches=False)


def test_writeback_history_exposure_is_opt_in_and_answer_free() -> None:
    record_id = "devrec-" + "2" * 24
    record_digest = digest({"retained record": 1})
    task_digest = digest({"task": "bound"})
    plan_digest = digest({"plan": "bound"})
    prompt_digest = "b" * 64
    projection: dict[str, object] = {
        "schema_version": "sentientos.task_family_history_prompt_projection:v36",
        "task_family_id": "registered-affine-family",
        "selected_record_count": 1,
        "task_relevant_record_count": 1,
        "records": [{
            "record_id": record_id,
            "record_digest": record_digest,
            "score_bound_source_score_digests": [digest({"source score": 1})],
        }],
        "rejected_affine_guesses": [],
        "candidate_integer_affine_strategies": [],
        "accumulated_candidate_integer_affine_strategy": None,
        "governed_request_prompt_digest": prompt_digest,
        "prompt_binding_posture": "exact_governed_request_prompt_digest",
        "task_probe_input_count": 2,
        "task_probe_input_digest": task_digest,
    }
    projection["projection_digest"] = cognition._digest(projection)
    selection = {"selected_records": [{
        "record_id": record_id, "record_digest": record_digest,
    }]}
    observation_id = "devcog-" + "3" * 24
    provenance = {
        "kind": cognition.COGNITION_LESSON_PROVENANCE_KIND,
        "observation_id": observation_id,
        "observation_digest": digest({"observation": 1}),
        "consumed_context": {"developmental_history_selection": selection},
        "source_request": {
            "prompt_digest": prompt_digest,
            "upstream_evidence": {
                "objective_task_digest": task_digest,
                "objective_task_plan_digest": plan_digest,
                "task_family_history_prompt_projection": projection,
            },
        },
    }
    record = SimpleNamespace(
        record_id="devrec-" + "4" * 24,
        record_digest=digest({"record": "candidate"}),
        created_at="2026-12-11T00:00:00+00:00",
        candidate={"transformation_provenance": provenance},
    )
    receipt = SimpleNamespace(
        receipt_id="devreceipt-test", receipt_digest=digest({"writeback": 1}))
    owner = SimpleNamespace(
        _composition_lock=lambda: nullcontext(),
        writeback=SimpleNamespace(
            inspect_completed_records=lambda: [(record, receipt)]),
        _recover_observation_ticks=lambda **_kwargs: {
            observation_id: {"active_model_identity": {"model": "fixed"}}},
        _verify_recovered_cognition_candidate=lambda *_args: None,
    )
    reference = [{"record_id": record.record_id,
        "record_digest": record.record_digest}]

    legacy = cognition.ResidentDevelopmentalCognitionOwner.verify_history_conditioned_writebacks(
        owner, reference)
    exposed = cognition.ResidentDevelopmentalCognitionOwner.verify_history_conditioned_writebacks(
        owner, reference, include_prompt_exposure=True)

    assert legacy[0]["schema_version"] == (
        "sentientos.history_conditioned_writeback_verification:v1")
    assert "task_family_prompt_exposure" not in legacy[0]
    assert exposed[0]["schema_version"] == (
        "sentientos.history_conditioned_writeback_verification:v2")
    lineage = exposed[0]["task_family_prompt_exposure"]
    assert lineage["posture"] == (
        "request_bound_projection_with_exact_target_task_binding")
    assert lineage["records"][0]["record_digest"] == record_digest
    assert lineage["authority"] is False
    assert not {"answer", "answers", "raw_model_output"}.intersection(lineage)


def test_score_join_requires_exact_invocation_and_exposure_digest() -> None:
    exposure = _exposure_fixture()
    score_body: dict[str, object] = {
        "schema_version": "sentientos.affine_vector_check_pair_score:v3",
        "inference_performed": True,
        "analysis_plan_digest": digest({"analysis": 1}),
        "learning_established": False,
        "probe_count": 2,
        "task_digest": exposure["objective_task_digest"],
        "by_arm": {
            "vector_check_omitted": {
                "receipt_digest": digest({"other receipt": 1}).removeprefix("sha256:"),
                "request_digest": digest({"other request": 1}).removeprefix("sha256:"),
                "objective_score_digest": digest({"other score": 1}),
                "answered_count": 2,
                "outcome_counts": {
                    "correct": 1, "repeated_rejected_error": 0,
                    "other_error": 1, "abstained": 0,
                },
            },
            "vector_check_present": {
                "receipt_digest": exposure["inference_receipt_digest"].removeprefix("sha256:"),
                "request_digest": exposure["request_digest"].removeprefix("sha256:"),
                "objective_score_digest": digest({"matched score": 1}),
                "answered_count": 1,
                "outcome_counts": {
                    "correct": 1, "repeated_rejected_error": 0,
                    "other_error": 0, "abstained": 1,
                },
            },
        },
    }
    score = {**score_body, "score_digest": digest(score_body)}

    joined = join(exposure, score)
    assert joined["matched_arm"] == "vector_check_present"
    assert joined["outcome_counts"] == {
        "abstained": 1, "correct": 1,
        "other_error": 0, "repeated_rejected_error": 0,
    }
    assert joined["causal_influence_established"] is False

    tampered_exposure = {**exposure, "task_family_id": "forged"}
    with pytest.raises(ValueError, match="exposure digest mismatch"):
        join(tampered_exposure, score)

    wrong_body = {key: value for key, value in score.items()
        if key != "score_digest"}
    wrong_body["by_arm"] = {
        arm: {**row, "receipt_digest": digest({"wrong": arm}).removeprefix("sha256:")}
        for arm, row in score["by_arm"].items()
    }
    wrong_receipt_score = {**wrong_body, "score_digest": digest(wrong_body)}
    with pytest.raises(ValueError, match="does not match exactly one"):
        join(exposure, wrong_receipt_score)
