"""Response validation and task-level analysis for context-bound history v8."""
from __future__ import annotations

import json
import hashlib
from collections.abc import Mapping, Sequence
from math import comb
from typing import Any


ARMS = ("current_only", "history_enabled")
PROBE_COUNT = 12
RESPONSE_FIELDS = frozenset({
    "answers", "confidence_basis_points", "inferred_relation"})
OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["answers", "confidence_basis_points", "inferred_relation"],
    "additionalProperties": False,
    "properties": {
        "answers": {
            "type": "array",
            "minItems": PROBE_COUNT,
            "maxItems": PROBE_COUNT,
            "items": {"anyOf": [
                {"type": "integer"}, {"type": "null"}]},
        },
        "confidence_basis_points": {
            "type": "array",
            "minItems": PROBE_COUNT,
            "maxItems": PROBE_COUNT,
            "items": {"anyOf": [
                {"type": "integer", "minimum": 0, "maximum": 10000},
                {"type": "null"},
            ]},
        },
        "inferred_relation": {
            "anyOf": [
                {"type": "object",
                    "required": ["multiplier", "offset"],
                    "additionalProperties": False,
                    "properties": {
                        "multiplier": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                        "offset": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                    }},
                {"type": "null"},
            ],
        },
    },
}

OUTPUT_SCHEMA_V3: dict[str, Any] = {
    "type": "object",
    "required": ["responses", "inferred_relation"],
    "additionalProperties": False,
    "properties": {
        "responses": {
            "type": "array",
            "minItems": PROBE_COUNT,
            "maxItems": PROBE_COUNT,
            "items": {"anyOf": [
                {"type": "object",
                    "required": ["answer", "confidence_basis_points"],
                    "additionalProperties": False,
                    "properties": {
                        "answer": {"type": "integer"},
                        "confidence_basis_points": {"type": "integer",
                            "minimum": 0, "maximum": 10000},
                    }},
                {"type": "object",
                    "required": ["answer", "confidence_basis_points"],
                    "additionalProperties": False,
                    "properties": {
                        "answer": {"type": "null"},
                        "confidence_basis_points": {"type": "null"},
                    }},
            ]},
        },
        "inferred_relation": {
            "anyOf": [
                {"type": "object",
                    "required": ["multiplier", "offset"],
                    "additionalProperties": False,
                    "properties": {
                        "multiplier": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                        "offset": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                    }},
                {"type": "null"},
            ],
        },
    },
}


def output_schema_for(response_contract_version: int) -> dict[str, Any]:
    if response_contract_version == 2:
        return OUTPUT_SCHEMA
    if response_contract_version == 3:
        return OUTPUT_SCHEMA_V3
    raise ValueError("v8_response_contract_version_unsupported")


def output_schema_digest() -> str:
    canonical = json.dumps(OUTPUT_SCHEMA, ensure_ascii=False,
        sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def output_schema_digest_for(response_contract_version: int) -> str:
    schema = output_schema_for(response_contract_version)
    canonical = json.dumps(schema, ensure_ascii=False,
        sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def parse_response(raw: str) -> dict[str, Any]:
    """Validate one complete response-contract-v2 JSON object."""
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("v8_response_duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(raw, object_pairs_hook=unique_object,
            parse_constant=lambda _token: (_ for _ in ()).throw(
                ValueError("v8_response_nonfinite_json_number")))
    except (TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v8_response_json_invalid") from exc
    if not isinstance(value, dict) or set(value) != RESPONSE_FIELDS:
        raise ValueError("v8_response_fields_invalid")
    answers = value.get("answers")
    confidence = value.get("confidence_basis_points")
    relation = value.get("inferred_relation")
    if (not isinstance(answers, list) or len(answers) != PROBE_COUNT
            or not isinstance(confidence, list)
            or len(confidence) != PROBE_COUNT):
        raise ValueError("v8_response_vector_shape_invalid")
    for answer, certainty in zip(answers, confidence, strict=True):
        if answer is not None and type(answer) is not int:
            raise ValueError("v8_response_answer_invalid")
        if (certainty is not None
                and (type(certainty) is not int or not 0 <= certainty <= 10000)):
            raise ValueError("v8_response_confidence_invalid")
        if (answer is None) != (certainty is None):
            raise ValueError("v8_response_abstention_confidence_mismatch")
    if relation is not None and (
            not isinstance(relation, dict)
            or set(relation) != {"multiplier", "offset"}
            or type(relation.get("multiplier")) is not int
            or type(relation.get("offset")) is not int
            or abs(relation["multiplier"]) > 1_000_000
            or abs(relation["offset"]) > 1_000_000):
        raise ValueError("v8_response_inferred_relation_invalid")
    return value


def parse_response_v3(raw: str) -> dict[str, Any]:
    """Validate paired answer/confidence items and normalize to v2 vectors."""
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("v8_response_duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(raw, object_pairs_hook=unique_object,
            parse_constant=lambda _token: (_ for _ in ()).throw(
                ValueError("v8_response_nonfinite_json_number")))
    except (TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v8_response_json_invalid") from exc
    if not isinstance(value, dict) or set(value) != {
            "responses", "inferred_relation"}:
        raise ValueError("v8_response_fields_invalid")
    responses = value.get("responses")
    relation = value.get("inferred_relation")
    if not isinstance(responses, list) or len(responses) != PROBE_COUNT:
        raise ValueError("v8_response_vector_shape_invalid")
    answers: list[int | None] = []
    confidence: list[int | None] = []
    for item in responses:
        if (not isinstance(item, dict)
                or set(item) != {"answer", "confidence_basis_points"}):
            raise ValueError("v8_response_pair_fields_invalid")
        answer = item["answer"]
        certainty = item["confidence_basis_points"]
        if answer is None and certainty is None:
            pass
        elif (type(answer) is int and type(certainty) is int
                and 0 <= certainty <= 10000):
            pass
        else:
            raise ValueError("v8_response_pair_invalid")
        answers.append(answer)
        confidence.append(certainty)
    if relation is not None and (
            not isinstance(relation, dict)
            or set(relation) != {"multiplier", "offset"}
            or type(relation.get("multiplier")) is not int
            or type(relation.get("offset")) is not int
            or abs(relation["multiplier"]) > 1_000_000
            or abs(relation["offset"]) > 1_000_000):
        raise ValueError("v8_response_inferred_relation_invalid")
    return {"answers": answers,
        "confidence_basis_points": confidence,
        "inferred_relation": relation}


def parse_response_for(raw: str, response_contract_version: int
        ) -> dict[str, Any]:
    if response_contract_version == 2:
        return parse_response(raw)
    if response_contract_version == 3:
        return parse_response_v3(raw)
    raise ValueError("v8_response_contract_version_unsupported")


def score_responses_v3(*, expected: Sequence[int], probes: Sequence[int],
        responses: Mapping[str, str], true_relation: Mapping[str, int]
        ) -> dict[str, Any]:
    """Normalize contract-v3 pairs, then use the established V8 metrics."""
    if not isinstance(responses, Mapping) or set(responses) != set(ARMS):
        raise ValueError("v8_score_inputs_invalid")
    normalized: dict[str, str] = {}
    for arm in ARMS:
        parsed = parse_response_v3(responses[arm])
        normalized[arm] = json.dumps(parsed, ensure_ascii=False,
            separators=(",", ":"), allow_nan=False)
    return score_responses(expected=expected, probes=probes,
        responses=normalized, true_relation=true_relation)


def score_responses(*, expected: Sequence[int], probes: Sequence[int],
        responses: Mapping[str, str], true_relation: Mapping[str, int]
        ) -> dict[str, Any]:
    """Score a validated matched pair without retaining answers or truth."""
    if (not isinstance(expected, Sequence)
            or isinstance(expected, (str, bytes))
            or not isinstance(probes, Sequence)
            or isinstance(probes, (str, bytes))
            or len(expected) != PROBE_COUNT or len(probes) != PROBE_COUNT
            or any(type(value) is not int for value in expected)
            or any(type(value) is not int for value in probes)
            or not isinstance(responses, Mapping)
            or set(responses) != set(ARMS)
            or not isinstance(true_relation, Mapping)
            or set(true_relation) != {"multiplier", "offset"}
            or any(type(true_relation.get(field)) is not int
                for field in ("multiplier", "offset"))
            or list(expected) != [
                true_relation["multiplier"] * probe
                    + true_relation["offset"] for probe in probes]):
        raise ValueError("v8_score_inputs_invalid")
    parsed = {arm: parse_response(responses[arm]) for arm in ARMS}
    per_arm: dict[str, Any] = {}
    for arm in ARMS:
        answers = parsed[arm]["answers"]
        confidence = parsed[arm]["confidence_basis_points"]
        correct = sum(answer is not None and answer == target
            for answer, target in zip(answers, expected, strict=True))
        abstentions = sum(answer is None for answer in answers)
        answered = PROBE_COUNT - abstentions
        wrong = answered - correct
        relation = parsed[arm]["inferred_relation"]
        relation_consistent = (None if relation is None else sum(
            answer is not None and answer
                == relation["multiplier"] * probe + relation["offset"]
            for answer, probe in zip(answers, probes, strict=True)))
        per_arm[arm] = {
            "probe_count": PROBE_COUNT,
            "answered_count": answered,
            "abstention_count": abstentions,
            "correct_count": correct,
            "wrong_count": wrong,
            "accuracy_all_probes": correct / PROBE_COUNT,
            "accuracy_answered_probes": correct / answered if answered else None,
            "input_copy_count": sum(answer is not None and answer == probe
                for answer, probe in zip(answers, probes, strict=True)),
            "input_copy_wrong_count": sum(answer is not None and answer == probe
                and answer != target for answer, probe, target
                in zip(answers, probes, expected, strict=True)),
            "mean_confidence_basis_points_answered": (
                sum(value for value in confidence if value is not None) / answered
                if answered else None),
            "inferred_relation_present": relation is not None,
            "inferred_relation_correct": (None if relation is None else
                relation == dict(true_relation)),
            "inferred_relation_answer_consistency_count": relation_consistent,
        }
    return {
        "per_arm": per_arm,
        "history_minus_current_only": {
            field: per_arm["history_enabled"][field]
                - per_arm["current_only"][field]
            for field in ("answered_count", "abstention_count",
                "correct_count", "wrong_count", "input_copy_count",
                "input_copy_wrong_count")
        },
        "raw_answers_included": False,
        "target_outputs_included": False,
    }


def exact_one_sided_sign_test(*, wins: int, losses: int) -> dict[str, Any]:
    """Return the exact one-sided sign-test result among non-tied tasks."""
    if (type(wins) is not int or type(losses) is not int
            or wins < 0 or losses < 0):
        raise ValueError("v8_sign_test_counts_invalid")
    non_ties = wins + losses
    p_value = (sum(comb(non_ties, value)
        for value in range(wins, non_ties + 1)) / (2 ** non_ties)
        if non_ties else 1.0)
    return {
        "test": "one_sided_exact_sign_test",
        "alternative": "history_enabled_has_higher_task_accuracy",
        "history_wins": wins,
        "history_losses": losses,
        "ties_excluded": None,
        "non_tied_task_count": non_ties,
        "p_value": p_value,
        "alpha": 0.025,
        "reject_null": p_value <= 0.025,
        "population_inference_across_memories": False,
    }


def summarize_task_results(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate task-level paired scores; probes are never treated as n."""
    if (not isinstance(rows, Sequence) or isinstance(rows, (str, bytes))
            or len(rows) != 64):
        raise ValueError("v8_score_task_roster_invalid")
    wins = losses = ties = 0
    task_digests: set[str] = set()
    per_task: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("v8_score_task_row_invalid")
        task_digest = row.get("task_digest")
        current = row.get("current_only_correct_count")
        history = row.get("history_enabled_correct_count")
        if (not isinstance(task_digest, str) or not task_digest
                or task_digest in task_digests
                or type(current) is not int or not 0 <= current <= PROBE_COUNT
                or type(history) is not int or not 0 <= history <= PROBE_COUNT):
            raise ValueError("v8_score_task_result_invalid")
        task_digests.add(task_digest)
        outcome = "win" if history > current else (
            "loss" if history < current else "tie")
        wins += outcome == "win"
        losses += outcome == "loss"
        ties += outcome == "tie"
        per_task.append({
            "task_digest": task_digest,
            "current_only_correct_count": current,
            "history_enabled_correct_count": history,
            "history_minus_control_correct_count": history - current,
            "outcome": outcome,
        })
    sign_test = exact_one_sided_sign_test(wins=wins, losses=losses)
    sign_test["ties_excluded"] = ties
    return {
        "task_count": len(rows),
        "history_wins": wins,
        "history_losses": losses,
        "ties": ties,
        "sign_test": sign_test,
        "task_results": per_task,
        "probe_answers_are_not_independent_units": True,
        "claim_scope": (
            "conditional effect of one verified memory on its owner context"),
    }
