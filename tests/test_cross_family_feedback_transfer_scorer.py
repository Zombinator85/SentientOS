from __future__ import annotations

import json

import pytest

from work.score_cross_family_feedback_transfer import (
    _digest,
    _sha_text,
    score_cross_family_feedback_pair,
)

pytestmark = pytest.mark.no_legacy_skip


def _bundle():
    task = {
        "task_family_id": "rootless_integer_affine_transfer_low_range_v6",
        "task_digest": "a" * 64,
        "probe_inputs": [7, 8, 9],
    }
    projection = {
        "schema_version": (
            "sentientos.cross_family_feedback_applicability_prompt_projection:v1"),
        "target_task_family_id": task["task_family_id"],
        "target_task_digest": task["task_digest"],
        "relation": "output = 2 * input + 1",
        "proof_digest": "sha256:" + "b" * 64,
        "raw_source_answers_included": False,
        "target_answers_inspected": False,
        "authority": False,
    }
    common = {
        "schema_version": "sentientos.cross_family_feedback_target_prompt:v1",
        "instruction": "Use a supplied rule; otherwise abstain.",
        "target_task": task,
    }
    present_prompt = json.dumps({**common, "candidate_applicability": projection},
        sort_keys=True, separators=(",", ":"))
    withheld_prompt = json.dumps({**common, "candidate_applicability": None},
        sort_keys=True, separators=(",", ":"))
    pair = [
        {"condition_id": "cross_family_feedback_present",
            "prompt": present_prompt, "prompt_digest": _sha_text(present_prompt),
            "candidate_projection_digest": _digest(projection)},
        {"condition_id": "cross_family_feedback_withheld",
            "prompt": withheld_prompt, "prompt_digest": _sha_text(withheld_prompt),
            "candidate_projection_digest": None},
    ]
    selection_work = {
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
    body = {
        "schema_version": "sentientos.cross_family_feedback_transfer_preflight:v2",
        "protocol_id": "protocol-01", "protocol_digest": "sha256:" + "c" * 64,
        "implementation_revision": "d" * 40,
        "implementation_source_digest": "sha256:" + "e" * 64,
        "target_task_family_id": task["task_family_id"],
        "target_task_digest": task["task_digest"],
        "target_recurrence_context_id": "ctx_" + "f" * 64,
        "target_recurrence_context_status": "stable",
        "target_probe_inputs": task["probe_inputs"],
        "target_probe_set_digest": _digest(task["probe_inputs"]),
        "source_proof_digest": projection["proof_digest"],
        "source_record_bindings_digest": "sha256:" + "1" * 64,
        "source_record_count": 2, "source_feedback_observation_count": 6,
        "supporting_distinct_input_count": 6,
        "candidate_selection_work": selection_work,
        "candidate_selection_work_digest": _digest(selection_work),
        "source_target_probe_overlap_count": 0,
        "prompt_pair": pair,
        "source_answers_included": False, "target_answers_included": False,
        "held_out_transfer_evaluated": False, "model_inference_performed": False,
        "candidate_selection_cost_status": "bounded_deterministic_counts_recorded",
        "learning_established": False, "authority": False,
    }
    preflight = {**body, "preflight_digest": _digest(body)}
    key_body = {
        "schema_version": "sentientos.cross_family_feedback_transfer_private_key:v1",
        "preflight_digest": preflight["preflight_digest"],
        "target_task_digest": task["task_digest"],
        "target_probe_set_digest": preflight["target_probe_set_digest"],
        "expected_outputs": [15, 17, 19],
    }
    private_key = {**key_body, "key_digest": _digest(key_body)}
    arms = [
        {"condition_id": "cross_family_feedback_present",
            "prompt_digest": pair[0]["prompt_digest"],
            "response_json": '{"predictions":[15,17,19]}',
            "response_digest": _sha_text('{"predictions":[15,17,19]}')},
        {"condition_id": "cross_family_feedback_withheld",
            "prompt_digest": pair[1]["prompt_digest"],
            "response_json": '{"predictions":[null,null,null]}',
            "response_digest": _sha_text('{"predictions":[null,null,null]}')},
    ]
    run_result = {
        "schema_version": "sentientos.cross_family_feedback_transfer_run_result:v1",
        "preflight_digest": preflight["preflight_digest"], "arms": arms,
    }
    return preflight, private_key, run_result


def test_independent_scorer_scores_outputs_without_publishing_answer_values() -> None:
    preflight, private_key, run_result = _bundle()
    report = score_cross_family_feedback_pair(
        preflight=preflight, private_key=private_key, run_result=run_result)
    present, withheld = report["arms"]
    assert (present["exact_count"], present["denominator"]) == (3, 3)
    assert (withheld["exact_count"], withheld["denominator"]) == (0, 3)
    assert present["abstention_count"] == 0
    assert withheld["abstention_count"] == 3
    assert report["invocation_authenticity_verified"] is False
    assert report["source_proof_independently_reverified"] is False
    assert report["transfer_causally_established"] is False
    assert report["durable_learning_established"] is False
    assert "expected_outputs" not in json.dumps(report)


def test_independent_scorer_rejects_result_and_key_binding_drift() -> None:
    preflight, private_key, run_result = _bundle()
    changed_result = {**run_result, "arms": [dict(arm)
        for arm in run_result["arms"]]}
    changed_result["arms"][0]["prompt_digest"] = "sha256:" + "0" * 64
    with pytest.raises(ValueError, match="prompt_binding_invalid"):
        score_cross_family_feedback_pair(preflight=preflight,
            private_key=private_key, run_result=changed_result)

    changed_key = {**private_key, "expected_outputs": [14, 17, 19]}
    with pytest.raises(ValueError, match="private_key_invalid"):
        score_cross_family_feedback_pair(preflight=preflight,
            private_key=changed_key, run_result=run_result)


def test_independent_scorer_rejects_answer_fields_in_prompt() -> None:
    preflight, private_key, run_result = _bundle()
    mutated = json.loads(preflight["prompt_pair"][0]["prompt"])
    mutated["answer_key"] = [15, 17, 19]
    raw = json.dumps(mutated, sort_keys=True, separators=(",", ":"))
    pair = [dict(preflight["prompt_pair"][0]),
        dict(preflight["prompt_pair"][1])]
    pair[0]["prompt"] = raw
    pair[0]["prompt_digest"] = _sha_text(raw)
    body = {key: value for key, value in preflight.items()
        if key != "preflight_digest"}
    body["prompt_pair"] = pair
    changed_preflight = {**body, "preflight_digest": _digest(body)}
    changed_result = {**run_result,
        "preflight_digest": changed_preflight["preflight_digest"]}
    changed_key_body = {key: value for key, value in private_key.items()
        if key != "key_digest"}
    changed_key_body["preflight_digest"] = changed_preflight["preflight_digest"]
    changed_key = {**changed_key_body, "key_digest": _digest(changed_key_body)}
    with pytest.raises(ValueError, match="private_field_in_prompt"):
        score_cross_family_feedback_pair(preflight=changed_preflight,
            private_key=changed_key, run_result=changed_result)
