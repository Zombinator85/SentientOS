"""Frozen response and scoring contract for the one-target v7 history pair.

This module defines protocol values only. It does not read private target
keys, invoke a model, or grant a history candidate any authority.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


PAIR_DIGEST = "sha256:784ebb1d186b37f6c6590d6eedddcb4f691c0435688316f555bc82e00d2cab5c"
TASK_DIGEST = "sha256:bda1f0571471a50cfed281e33456ff820b7a1a9e82d6414f9f1da3547e0cd568"
ARMS = ("current_only", "history_enabled")
PROBE_COUNT = 12
CONTEXT_TOKENS = 8192
MAX_NEW_TOKENS = 1024
TEMPERATURE = 0.6
TOP_P = 0.9
REPEAT_PENALTY = 1.1
SEED = 42
GPU_LAYERS = 40
OLLAMA_CPU_THREADS = 5
MAX_INPUT_CHARS = 48_000
MAX_OUTPUT_CHARS = 8_000
TIMEOUT_SECONDS = 180
IMPLEMENTATION_FILES = (
    "sentientos/config.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "work/audit_v7_context_bound_prompt_fit.py",
    "work/freeze_v7_context_bound_history_pair_execution_plan.py",
    "work/run_v7_context_bound_history_pair.py",
    "work/score_context_bound_history_cpu_pair_roster.py",
    "work/score_v7_context_bound_history_pair.py",
    "work/v7_context_bound_history_pair_protocol.py",
)
MODEL_TAG = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
MODEL_BLOB_DIGEST = "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
MODEL_MANIFEST_DIGEST = "sha256:ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989"
TEMPLATE_DIGEST = "sha256:2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9"

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["answers", "confidence_basis_points"],
    "additionalProperties": False,
    "properties": {
        "answers": {
            "type": "array", "minItems": PROBE_COUNT,
            "maxItems": PROBE_COUNT,
            "items": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        },
        "confidence_basis_points": {
            "type": "array", "minItems": PROBE_COUNT,
            "maxItems": PROBE_COUNT,
            "items": {"anyOf": [
                {"type": "integer", "minimum": 0, "maximum": 10000},
                {"type": "null"},
            ]},
        },
    },
}


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()


def output_schema_digest() -> str:
    return digest(OUTPUT_SCHEMA)


def implementation_digests() -> dict[str, str]:
    repository = Path(__file__).resolve().parents[1]
    result: dict[str, str] = {}
    for relative in IMPLEMENTATION_FILES:
        path = repository / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("v7_pair_plan_implementation_missing")
        result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def fixed_arm_order() -> tuple[str, str]:
    """Choose a result-independent order from the frozen pair commitment."""
    return tuple(sorted(ARMS, key=lambda arm: hashlib.sha256(
        (PAIR_DIGEST + "|call-order|" + arm).encode("ascii")).digest()))


def expected_backend_request_options() -> dict[str, int | float]:
    """Return exact Ollama options frozen for the two-call pair."""
    return {
        "num_ctx": CONTEXT_TOKENS,
        "num_predict": MAX_NEW_TOKENS,
        "num_gpu": GPU_LAYERS,
        "temperature": TEMPERATURE,
        "top_p": TOP_P,
        "repeat_penalty": REPEAT_PENALTY,
        "num_thread": OLLAMA_CPU_THREADS,
        "seed": SEED,
    }


def freeze_execution_plan(*, rendered_fit_receipt: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Bind one result-independent pair execution and scoring protocol."""
    fit_body = {key: value for key, value in rendered_fit_receipt.items()
        if key != "receipt_digest"}
    if (rendered_fit_receipt.get("receipt_digest") != digest(fit_body)
            or fit_body.get("status")
                != "exact_sentientos_chat_prompts_fit_declared_context_and_reserve"
            or fit_body.get("prompt_pair_digest") != PAIR_DIGEST
            or fit_body.get("context_tokens") != CONTEXT_TOKENS
            or fit_body.get("generation_reserve_tokens") != MAX_NEW_TOKENS
            or fit_body.get("model_tag") != MODEL_TAG
            or fit_body.get("model_manifest_digest") != MODEL_MANIFEST_DIGEST
            or fit_body.get("template_digest") != TEMPLATE_DIGEST
            or fit_body.get("generation_settings_proposed_not_executed") != {
                "num_ctx": CONTEXT_TOKENS,
                "num_predict": MAX_NEW_TOKENS,
                "temperature": TEMPERATURE,
                "top_p": TOP_P,
                "repeat_penalty": REPEAT_PENALTY,
                "seed": SEED,
            }
            or fit_body.get("model_inference_performed") is not False
            or fit_body.get("scoring_keys_read") is not False
            or fit_body.get("target_outputs_read") is not False):
        raise ValueError("v7_pair_plan_prompt_fit_receipt_invalid")
    fit_arms = fit_body.get("arms")
    if (not isinstance(fit_arms, Mapping)
            or set(fit_arms) != set(ARMS)
            or any(fit_arms[arm].get("fits_declared_context_and_generation_reserve")
                is not True for arm in ARMS)):
        raise ValueError("v7_pair_plan_prompt_fit_arms_invalid")
    body = {
        "schema_version": "sentientos.v7_context_bound_history_pair_execution_plan:v6",
        "status": "two_call_pair_protocol_frozen_before_inference_with_implementation_fingerprints",
        "prompt_pair_digest": PAIR_DIGEST,
        "target_task_digest": TASK_DIGEST,
        "rendered_prompt_fit_receipt_digest": rendered_fit_receipt[
            "receipt_digest"],
        "prompt_digests": {arm: fit_arms[arm]["frozen_prompt_digest"]
            for arm in ARMS},
        "rendered_prompt_digests": {arm: fit_arms[arm][
            "rendered_prompt_digest"] for arm in ARMS},
        "model": {
            "tag": MODEL_TAG,
            "manifest_digest": MODEL_MANIFEST_DIGEST,
            "template_digest": TEMPLATE_DIGEST,
        },
        "generation": {
            "context_tokens": CONTEXT_TOKENS,
            "max_new_tokens": MAX_NEW_TOKENS,
            "temperature": TEMPERATURE,
            "top_p": TOP_P,
            "repetition_penalty": REPEAT_PENALTY,
            "seed": SEED,
            "gpu_layers": GPU_LAYERS,
        },
        "backend_request_options": expected_backend_request_options(),
        "invocation_budget": {
            "max_input_chars": MAX_INPUT_CHARS,
            "max_output_chars": MAX_OUTPUT_CHARS,
            "max_new_tokens": MAX_NEW_TOKENS,
            "timeout_seconds": TIMEOUT_SECONDS,
            "max_calls_per_correlation": 1,
        },
        "generation_settings_source": (
            "governed Ollama invocation temperature override is omitted for "
            "this developmental purpose; Ollama backend defaults apply: "
            "temperature=0.6, top_p=0.9, repeat_penalty=1.1; seed=42 is "
            "pinned by the rootless experimental Ollama profile"),
        "output_schema": OUTPUT_SCHEMA,
        "output_schema_digest": output_schema_digest(),
        "implementation_sha256": implementation_digests(),
        "arm_order": list(fixed_arm_order()),
        "planned_call_count": len(ARMS),
        "retry_count": 0,
        "failure_policy": "stop_after_first_failed_or_invalid_receipt; no_retry",
        "score_protocol": {
            "score_only_after_all_planned_receipts_validate": True,
            "validate_exact_json_shape_before_key_access": True,
            "report": ["answered_count", "abstention_count", "correct_count",
                "wrong_count", "accuracy_all_probes",
                "accuracy_answered_probes"],
            "comparison": "history_enabled_minus_current_only",
            "population_inference": False,
        },
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**body, "plan_digest": digest(body)}


def parse_response(raw: str) -> dict[str, Any]:
    """Validate the entire structured response and reject duplicate keys."""
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("v7_pair_response_duplicate_key")
            result[key] = value
        return result

    try:
        parsed = json.loads(raw, object_pairs_hook=unique_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                ValueError("v7_pair_response_nonfinite_number")))
    except (TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v7_pair_response_json_invalid") from exc
    if (not isinstance(parsed, dict)
            or set(parsed) != {"answers", "confidence_basis_points"}):
        raise ValueError("v7_pair_response_fields_invalid")
    answers = parsed.get("answers")
    confidence = parsed.get("confidence_basis_points")
    if (not isinstance(answers, list) or len(answers) != PROBE_COUNT
            or not isinstance(confidence, list)
            or len(confidence) != PROBE_COUNT):
        raise ValueError("v7_pair_response_vector_shape_invalid")
    for answer, confidence_value in zip(answers, confidence, strict=True):
        if answer is not None and type(answer) is not int:
            raise ValueError("v7_pair_response_answer_invalid")
        if (confidence_value is not None
                and (type(confidence_value) is not int
                    or not 0 <= confidence_value <= 10000)):
            raise ValueError("v7_pair_response_confidence_invalid")
        if (answer is None) != (confidence_value is None):
            raise ValueError("v7_pair_response_abstention_confidence_mismatch")
    return parsed


def score_responses(*, expected: Sequence[int], responses: Mapping[str, str]
        ) -> dict[str, Any]:
    """Score a complete pair only after receipt verification and key release."""
    if (not isinstance(expected, Sequence) or isinstance(expected, (str, bytes))
            or len(expected) != PROBE_COUNT
            or any(type(value) is not int for value in expected)
            or not isinstance(responses, Mapping) or set(responses) != set(ARMS)):
        raise ValueError("v7_pair_score_inputs_invalid")
    parsed = {arm: parse_response(responses[arm]) for arm in ARMS}
    per_arm: dict[str, Any] = {}
    for arm in ARMS:
        answers = parsed[arm]["answers"]
        correct = sum(answer is not None and answer == target
            for answer, target in zip(answers, expected, strict=True))
        abstentions = sum(answer is None for answer in answers)
        answered = PROBE_COUNT - abstentions
        wrong = answered - correct
        per_arm[arm] = {
            "probe_count": PROBE_COUNT,
            "answered_count": answered,
            "abstention_count": abstentions,
            "correct_count": correct,
            "wrong_count": wrong,
            "accuracy_all_probes": correct / PROBE_COUNT,
            "accuracy_answered_probes": (correct / answered
                if answered else None),
        }
    return {
        "schema_version": "sentientos.v7_context_bound_history_pair_score:v1",
        "status": "one_target_pair_scored_after_complete_receipt_validation",
        "prompt_pair_digest": PAIR_DIGEST,
        "target_task_digest": TASK_DIGEST,
        "per_arm": per_arm,
        "history_minus_current_only": {
            field: per_arm["history_enabled"][field]
                - per_arm["current_only"][field]
            for field in ("answered_count", "abstention_count",
                "correct_count", "wrong_count")
        },
        "answers_and_target_outputs_included": False,
        "candidate_authority": False,
        "resident_integration": False,
        "claim_scope": "single synthetic target case; no population inference",
    }
