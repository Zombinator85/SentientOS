"""Independently score outputs from a frozen cross-family prompt pair.

This scorer uses only the standard library. It imports no SentientOS
acquisition, executor, preflight, or scoring implementation. It verifies the
preflight and output digests, then compares outputs with a separate answer-key
object supplied by evaluator custody. It does not authenticate model receipts.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any


_PREFLIGHT_SCHEMA = "sentientos.cross_family_feedback_transfer_preflight:v2"
_RESULT_SCHEMA = "sentientos.cross_family_feedback_transfer_run_result:v1"
_KEY_SCHEMA = "sentientos.cross_family_feedback_transfer_private_key:v1"


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _sha_text(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("cross_family_score_response_duplicate_key")
        result[key] = value
    return result


def _load_prompt(text: object) -> dict[str, Any]:
    if not isinstance(text, str) or len(text.encode("utf-8")) > 65_536:
        raise ValueError("cross_family_score_prompt_invalid")
    try:
        value = json.loads(text, object_pairs_hook=_reject_duplicate_keys,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("cross_family_score_prompt_nonfinite_number")))
    except (TypeError, ValueError) as exc:
        raise ValueError("cross_family_score_prompt_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("cross_family_score_prompt_invalid")
    return value


def _contains_private_answer_field(value: Any) -> bool:
    forbidden = {
        "answer", "answers", "answer_key", "expected_answers",
        "expected_outputs", "source_feedback_answer", "source_feedback_examples",
        "source_record_bindings", "developmental_history",
    }
    if isinstance(value, Mapping):
        return any(key in forbidden or _contains_private_answer_field(child)
            for key, child in value.items() if isinstance(key, str))
    if isinstance(value, list):
        return any(_contains_private_answer_field(item) for item in value)
    return False


def _validate_preflight(preflight: Mapping[str, Any]) -> tuple[
        str, list[Mapping[str, Any]], list[int]]:
    required = {
        "schema_version", "protocol_id", "protocol_digest",
        "implementation_revision", "implementation_source_digest",
        "target_task_family_id", "target_task_digest",
        "target_recurrence_context_id", "target_recurrence_context_status",
        "target_probe_inputs", "target_probe_set_digest", "source_proof_digest",
        "source_record_bindings_digest", "source_record_count",
        "source_feedback_observation_count", "supporting_distinct_input_count",
        "candidate_selection_work", "candidate_selection_work_digest",
        "source_target_probe_overlap_count", "prompt_pair",
        "source_answers_included", "target_answers_included",
        "held_out_transfer_evaluated", "model_inference_performed",
        "candidate_selection_cost_status", "learning_established", "authority",
        "preflight_digest",
    }
    if set(preflight) != required or preflight.get("schema_version") != _PREFLIGHT_SCHEMA:
        raise ValueError("cross_family_score_preflight_schema_invalid")
    body = {key: value for key, value in preflight.items()
        if key != "preflight_digest"}
    digest = _digest(body)
    probes = preflight.get("target_probe_inputs")
    pair = preflight.get("prompt_pair")
    selection_work = preflight.get("candidate_selection_work")
    selection_work_fields = {
        "schema_version", "history_packet_scans", "task_experience_scans",
        "source_feedback_observations_fit", "candidate_relation_fit_attempts",
        "candidate_example_checks", "candidate_target_mapping_checks",
        "wall_clock_cost_measured", "complete_lifecycle_cost",
    }
    if (preflight.get("preflight_digest") != digest
            or not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or not isinstance(pair, list) or len(pair) != 2
            or preflight.get("source_answers_included") is not False
            or preflight.get("target_answers_included") is not False
            or preflight.get("held_out_transfer_evaluated") is not False
            or preflight.get("model_inference_performed") is not False
            or preflight.get("learning_established") is not False
            or preflight.get("authority") is not False
            or preflight.get("source_target_probe_overlap_count") != 0
            or preflight.get("candidate_selection_cost_status")
                != "bounded_deterministic_counts_recorded"
            or not isinstance(selection_work, Mapping)
            or set(selection_work) != selection_work_fields
            or selection_work.get("schema_version") !=
                "sentientos.cross_family_candidate_selection_work:v1"
            or preflight.get("candidate_selection_work_digest")
                != _digest(dict(selection_work))
            or type(preflight.get("source_feedback_observation_count")) is not int
            or preflight["source_feedback_observation_count"] < 0
            or type(preflight.get("supporting_distinct_input_count")) is not int
            or preflight["supporting_distinct_input_count"] < 1
            or any(type(selection_work.get(key)) is not int
                or selection_work[key] < 0
                for key in ("history_packet_scans", "task_experience_scans",
                    "source_feedback_observations_fit",
                    "candidate_relation_fit_attempts",
                    "candidate_example_checks",
                    "candidate_target_mapping_checks"))
            or selection_work.get("candidate_relation_fit_attempts") != 1
            or selection_work.get("candidate_example_checks")
                != preflight.get("supporting_distinct_input_count")
            or selection_work.get("source_feedback_observations_fit")
                < preflight.get("supporting_distinct_input_count")
            or selection_work.get("candidate_target_mapping_checks") != 1
            or selection_work.get("wall_clock_cost_measured") is not False
            or selection_work.get("complete_lifecycle_cost") is not False):
        raise ValueError("cross_family_score_preflight_invalid")
    present, withheld = pair
    if (not isinstance(present, Mapping) or not isinstance(withheld, Mapping)
            or set(present) != {"condition_id", "prompt", "prompt_digest",
                "candidate_projection_digest"}
            or set(withheld) != {"condition_id", "prompt", "prompt_digest",
                "candidate_projection_digest"}
            or present.get("condition_id") != "cross_family_feedback_present"
            or withheld.get("condition_id") != "cross_family_feedback_withheld"
            or not isinstance(present.get("prompt"), str)
            or not isinstance(withheld.get("prompt"), str)
            or present.get("prompt_digest") != _sha_text(present["prompt"])
            or withheld.get("prompt_digest") != _sha_text(withheld["prompt"])):
        raise ValueError("cross_family_score_preflight_prompt_invalid")
    present_context = _load_prompt(present["prompt"])
    withheld_context = _load_prompt(withheld["prompt"])
    if (_contains_private_answer_field(present_context)
            or _contains_private_answer_field(withheld_context)):
        raise ValueError("cross_family_score_private_field_in_prompt")
    present_base, withheld_base = dict(present_context), dict(withheld_context)
    projection = present_base.pop("candidate_applicability", None)
    withheld_projection = withheld_base.pop("candidate_applicability", object())
    if (present_base != withheld_base or withheld_projection is not None
            or not isinstance(projection, Mapping)
            or present.get("candidate_projection_digest") != _digest(projection)
            or withheld.get("candidate_projection_digest") is not None
            or projection.get("proof_digest") != preflight.get("source_proof_digest")
            or projection.get("target_task_family_id")
                != preflight.get("target_task_family_id")
            or projection.get("target_task_digest")
                != preflight.get("target_task_digest")
            or projection.get("raw_source_answers_included") is not False
            or projection.get("target_answers_inspected") is not False
            or projection.get("authority") is not False):
        raise ValueError("cross_family_score_preflight_prompt_pair_mismatch")
    target = present_context.get("target_task")
    if (present_context.get("schema_version")
                != "sentientos.cross_family_feedback_target_prompt:v1"
            or not isinstance(target, Mapping)
            or target.get("task_family_id") != preflight.get("target_task_family_id")
            or target.get("task_digest") != preflight.get("target_task_digest")
            or target.get("probe_inputs") != probes
            or preflight.get("target_probe_set_digest") != _digest(probes)):
        raise ValueError("cross_family_score_target_prompt_binding_invalid")
    return digest, [present, withheld], probes


def score_cross_family_feedback_pair(*, preflight: object,
        run_result: object, private_key: object) -> dict[str, Any]:
    """Score a two-arm result without importing experiment implementation.

    The private key must be supplied by evaluator custody and must not be
    copied into the public report. Output correctness here is separate from
    source-proof validity, prompt delivery, and invocation authenticity.
    """
    if (not isinstance(preflight, Mapping)
            or preflight.get("schema_version") != _PREFLIGHT_SCHEMA
            or not isinstance(run_result, Mapping)
            or set(run_result) != {"schema_version", "preflight_digest", "arms"}
            or run_result.get("schema_version") != _RESULT_SCHEMA
            or not isinstance(private_key, Mapping)
            or set(private_key) != {"schema_version", "preflight_digest",
                "target_task_digest", "target_probe_set_digest",
                "expected_outputs", "key_digest"}
            or private_key.get("schema_version") != _KEY_SCHEMA):
        raise ValueError("cross_family_score_input_invalid")
    preflight_digest, prompt_pair, probes = _validate_preflight(preflight)
    if (preflight.get("preflight_digest") != preflight_digest
            or run_result.get("preflight_digest") != preflight_digest
            or private_key.get("preflight_digest") != preflight_digest
            or private_key.get("target_task_digest")
                != preflight.get("target_task_digest")
            or private_key.get("target_probe_set_digest")
                != preflight.get("target_probe_set_digest")):
        raise ValueError("cross_family_score_preflight_binding_invalid")
    key_body = {key: value for key, value in private_key.items()
        if key != "key_digest"}
    expected_outputs = private_key.get("expected_outputs")
    if (private_key.get("key_digest") != _digest(key_body)
            or not isinstance(expected_outputs, list)
            or len(expected_outputs) != len(probes)
            or any(type(value) is not int or abs(value) > 1_000_000
                for value in expected_outputs)):
        raise ValueError("cross_family_score_private_key_invalid")
    arms = run_result.get("arms")
    expected_conditions = (
        "cross_family_feedback_present", "cross_family_feedback_withheld")
    if (not isinstance(prompt_pair, list) or len(prompt_pair) != 2
            or not isinstance(arms, list) or len(arms) != 2
            or tuple(item.get("condition_id") for item in prompt_pair
                if isinstance(item, Mapping)) != expected_conditions
            or tuple(item.get("condition_id") for item in arms
                if isinstance(item, Mapping)) != expected_conditions):
        raise ValueError("cross_family_score_arm_order_invalid")
    scored_arms: list[dict[str, Any]] = []
    run_semantic = {key: value for key, value in run_result.items()
        if key != "run_result_digest"}
    run_result_digest = _digest(run_semantic)
    for planned, observed in zip(prompt_pair, arms, strict=True):
        if (not isinstance(planned, Mapping) or not isinstance(observed, Mapping)
                or set(observed) != {"condition_id", "prompt_digest",
                    "response_json", "response_digest"}
                or observed.get("condition_id") != planned.get("condition_id")
                or observed.get("prompt_digest") != planned.get("prompt_digest")):
            raise ValueError("cross_family_score_prompt_binding_invalid")
        raw = observed.get("response_json")
        if (not isinstance(raw, str) or len(raw.encode("utf-8")) > 16_384
                or observed.get("response_digest") != _sha_text(raw)):
            raise ValueError("cross_family_score_response_digest_invalid")
        try:
            parsed = json.loads(raw, object_pairs_hook=_reject_duplicate_keys,
                parse_constant=lambda value: (_ for _ in ()).throw(
                    ValueError("cross_family_score_nonfinite_number")))
        except (TypeError, ValueError) as exc:
            parsed = None
            parse_error: str | None = str(exc)
        else:
            parse_error = None
        raw_predictions = (parsed.get("predictions")
            if isinstance(parsed, Mapping) and set(parsed) == {"predictions"}
            else None)
        predictions = raw_predictions if isinstance(raw_predictions, list) else None
        valid = (predictions is not None
            and len(predictions) == len(expected_outputs)
            and all(value is None or type(value) is int
                and abs(value) <= 1_000_000 for value in predictions))
        values: list[Any] = (predictions if valid and predictions is not None
            else [None] * len(expected_outputs))
        correct_count = sum(value == expected
            for value, expected in zip(values, expected_outputs, strict=True))
        scored_arms.append({
            "condition_id": observed["condition_id"],
            "prompt_digest": observed["prompt_digest"],
            "response_digest": observed["response_digest"],
            "format_valid": valid,
            "parse_error": parse_error,
            "exact_count": correct_count,
            "abstention_count": sum(value is None for value in values),
            "denominator": len(expected_outputs),
        })
    body = {
        "schema_version": "sentientos.cross_family_feedback_independent_score:v1",
        "preflight_digest": preflight_digest,
        "run_result_digest": run_result_digest,
        "private_key_digest": private_key["key_digest"],
        "arms": scored_arms,
        "invocation_authenticity_verified": False,
        "source_proof_independently_reverified": False,
        "transfer_causally_established": False,
        "durable_learning_established": False,
        "authority": False,
    }
    return {**body, "score_digest": _digest(body)}


def write_score_report(*, report: Mapping[str, Any], output_path: str | Path) -> None:
    """Create a new score file without overwriting prior scorer output."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(dict(report), stream, ensure_ascii=False, indent=2,
            sort_keys=True, allow_nan=False)
        stream.write("\n")
