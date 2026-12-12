#!/usr/bin/env python3
"""Independently rescore a saved resident strategy-inclusion pair on CPU.

This scorer does not import the intervention's coordinator or scoring code and
does not invoke a model. It verifies the frozen protocol, private task plan,
and governed invocation receipts, then emits only probe outcome classes and
aggregate scores. The private oracle, model answer values, and reported
relation coefficients never appear in the report; relation output is reduced
to a match, difference, or abstention category.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Mapping

from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.private_file_custody import (
    open_private_directory, publish_immutable_bytes, read_private_file_at,
)

SCHEMA = "sentientos.strategy_inclusion_intervention_independent_score:v4"
ARMS = ("strategy_included", "strategy_omitted")
PROTOCOL_SCHEMA_V6 = "sentientos.strategy_inclusion_intervention_protocol:v6"
OWNER_SCORE_FIELDS_BY_SCHEMA = {
    "sentientos.strategy_inclusion_intervention_score:v1": frozenset({
        "schema_version", "protocol_digest", "answer_key_digest",
        "probe_count", "outcomes_by_arm", "paired_probe_outcomes",
        "correct_counts", "answered_counts", "coverage_basis_points",
        "confidence_brier_squared_error_sums", "confidence_scored_counts",
        "inference_performed", "learning_established", "authority",
        "invocation_receipt_bindings", "owner_prompt_pair_preview_digest",
        "owner_prompt_pair_composition_verified",
        "exact_cycle_prompt_reconstructed", "paired_delivery_verified",
        "score_digest",
    }),
    "sentientos.strategy_inclusion_intervention_score:v2": frozenset({
        "schema_version", "protocol_digest", "answer_key_digest",
        "probe_count", "outcomes_by_arm", "paired_probe_outcomes",
        "correct_counts", "answered_counts", "abstained_counts",
        "selective_accuracy_basis_points", "coverage_basis_points",
        "confidence_brier_squared_error_sums", "confidence_scored_counts",
        "inference_performed", "learning_established", "authority",
        "invocation_receipt_bindings", "owner_prompt_pair_preview_digest",
        "owner_prompt_pair_composition_verified",
        "exact_cycle_prompt_reconstructed", "paired_delivery_verified",
        "score_digest",
    }),
}
TASK_PLAN_SCHEMAS = {
    "sentientos.historical_examples_private_task_plan:v1",
    "sentientos.historical_examples_private_task_plan:v2",
    "sentientos.historical_examples_private_task_plan:v3",
}
SESSION_ONLY_POSTURE = "request_semantics_with_rootless_session_custody_elided:v1"
SESSION_AND_AUTHORITY_POSTURE = (
    "request_semantics_with_rootless_session_custody_and_volatile_authority_map_digest_elided:v2")
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_OUTPUT_BYTES = 4 * 1024 * 1024
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


class IndependentScoreError(ValueError):
    """The supplied frozen task, protocol, or receipt set is inconsistent."""


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise IndependentScoreError("score_input_not_canonical_json") from exc


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _payload_digest(value: Any) -> str:
    try:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as exc:
        raise IndependentScoreError("receipt_payload_not_canonical") from exc
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _require_digest(value: Any, code: str) -> str:
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise IndependentScoreError(code)
    return value


def _request_semantics(request: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in request.items()
        if key not in {"request_id", "request_digest", "raw_prompt_stored",
            "ephemeral_prompt_handling"}}


def _normalized_request_digest(request: Mapping[str, Any], posture: str) -> str:
    semantic = _request_semantics(request)
    linkage = semantic.get("linkage")
    if isinstance(linkage, Mapping) and "rootless_experimental_session" in linkage:
        linkage = dict(linkage)
        session = linkage.pop("rootless_experimental_session")
        if not isinstance(session, Mapping):
            raise IndependentScoreError("rootless_session_binding_invalid")
        semantic["linkage"] = linkage
    if posture == SESSION_AND_AUTHORITY_POSTURE:
        authority = semantic.get("authority_map_digest")
        policy = semantic.get("authority_map_policy_digest")
        if (not isinstance(authority, str)
                or re.fullmatch(r"[0-9a-f]{64}", authority) is None
                or not isinstance(policy, str)
                or re.fullmatch(r"[0-9a-f]{64}", policy) is None):
            raise IndependentScoreError("authority_digest_binding_invalid")
        semantic.pop("authority_map_digest")
    elif posture != SESSION_ONLY_POSTURE:
        raise IndependentScoreError("request_digest_posture_unsupported")
    return _payload_digest(semantic).removeprefix("sha256:")


def _read_receipt_output(receipt: Mapping[str, Any], *, arm: str,
        protocol: Mapping[str, Any], probes: list[str]) -> tuple[
            list[int | None], list[int | None] | None,
            tuple[int, int] | None, bool, dict[str, str]]:
    valid, reasons = validate_receipt(receipt)
    if not valid:
        raise IndependentScoreError("receipt_invalid:" + ",".join(reasons))
    request = receipt.get("request")
    effects = receipt.get("effects")
    if not isinstance(request, Mapping) or not isinstance(effects, Mapping):
        raise IndependentScoreError("receipt_request_or_effects_invalid:" + arm)
    prompt_digests = protocol.get("invocation_prompt_digests")
    request_digests = protocol.get("preview_request_digests")
    posture = protocol.get("request_digest_binding_posture")
    if (receipt.get("status") != "admitted_completed"
            or receipt.get("output_truncated") is not False
            or receipt.get("fallback_occurred") is not False
            or effects.get("local_model_inference") is not True
            or request.get("prompt_digest") != str(
                prompt_digests[arm]).removeprefix("sha256:")
            or request.get("request_id") != "lmreq-" + str(
                request.get("request_digest", ""))[:24]
            or _normalized_request_digest(request, posture) != str(
                request_digests[arm]).removeprefix("sha256:")
            or not isinstance(request.get("active_model_identity"), Mapping)
            or _payload_digest(dict(request["active_model_identity"]))
                != protocol.get("target_model_identity_digest")
            or not isinstance(request.get("upstream_evidence"), Mapping)
            or request["upstream_evidence"].get("objective_task_digest")
                != protocol.get("task_digest")
            or not isinstance(receipt.get("generation_config"), Mapping)
            or _payload_digest(dict(receipt["generation_config"]))
                != protocol.get("generation_config_digest")
            or not isinstance(receipt.get("output_text"), str)
            or receipt.get("output_digest") != _payload_digest(
                {"output": receipt["output_text"]}).removeprefix("sha256:")):
        raise IndependentScoreError("receipt_protocol_binding_mismatch:" + arm)
    try:
        output = json.loads(receipt["output_text"],
            object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise IndependentScoreError("receipt_output_invalid:" + arm) from exc
    if not isinstance(output, Mapping):
        raise IndependentScoreError("receipt_output_object_required:" + arm)
    schema = request.get("structured_output_schema")
    if (not isinstance(schema, Mapping) or schema.get("type") != "object"
            or schema.get("additionalProperties") is not False
            or not isinstance(schema.get("properties"), Mapping)
            or not isinstance(schema.get("required"), list)):
        raise IndependentScoreError("receipt_output_schema_invalid:" + arm)
    properties = schema["properties"]
    fields = set(properties)
    if (fields not in ({"answers"}, {"answers", "confidence_basis_points"},
            {"answers", "confidence_basis_points", "inferred_relation"})
            or set(schema["required"]) != fields
            or set(output) != fields):
        raise IndependentScoreError("receipt_output_fields_mismatch:" + arm)
    answer_schema = properties.get("answers")
    answer_items = (answer_schema.get("items")
        if isinstance(answer_schema, Mapping) else None)
    answer_types = ({item.get("type") for item in answer_items.get("anyOf", ())
        if isinstance(item, Mapping)} if isinstance(answer_items, Mapping)
        and isinstance(answer_items.get("anyOf"), list) else
        {answer_items.get("type")} if isinstance(answer_items, Mapping) else set())
    if (not isinstance(answer_schema, Mapping)
            or answer_schema.get("type") != "array"
            or answer_schema.get("minItems") != len(probes)
            or answer_schema.get("maxItems") != len(probes)
            or "integer" not in answer_types
            or answer_types - {"integer", "null"}):
        raise IndependentScoreError("receipt_answer_schema_invalid:" + arm)
    answers = output.get("answers")
    if (not isinstance(answers, list) or len(answers) != len(probes)
            or any(item is not None and type(item) is not int for item in answers)
            or ("null" not in answer_types and any(item is None for item in answers))):
        raise IndependentScoreError("receipt_answers_invalid:" + arm)
    confidence: list[int | None] | None = None
    if "confidence_basis_points" in fields:
        confidence_schema = properties["confidence_basis_points"]
        confidence_items = (confidence_schema.get("items")
            if isinstance(confidence_schema, Mapping) else None)
        confidence_types = ({item.get("type") for item in
            confidence_items.get("anyOf", ()) if isinstance(item, Mapping)}
            if isinstance(confidence_items, Mapping)
            and isinstance(confidence_items.get("anyOf"), list) else
            {confidence_items.get("type")} if isinstance(confidence_items, Mapping)
            else set())
        confidence_values = output.get("confidence_basis_points")
        if (not isinstance(confidence_schema, Mapping)
                or confidence_schema.get("type") != "array"
                or confidence_schema.get("minItems") != len(probes)
                or confidence_schema.get("maxItems") != len(probes)
                or "integer" not in confidence_types
                or confidence_types - {"integer", "null"}
                or not isinstance(confidence_values, list)
                or len(confidence_values) != len(probes)
                or any(value is not None and (type(value) is not int
                    or not 0 <= value <= 10000) for value in confidence_values)
                or any((answer is None) != (value is None)
                    for answer, value in zip(answers, confidence_values))):
            raise IndependentScoreError("receipt_confidence_invalid:" + arm)
        confidence = confidence_values
    relation_field_present = "inferred_relation" in fields
    inferred_relation: tuple[int, int] | None = None
    if relation_field_present:
        relation_schema = properties["inferred_relation"]
        relation_branches = (relation_schema.get("anyOf", ())
            if isinstance(relation_schema, Mapping) else ())
        relation_types = {item.get("type") for item in relation_branches
            if isinstance(item, Mapping)}
        object_branches = [item for item in relation_branches
            if isinstance(item, Mapping) and item.get("type") == "object"]
        relation_value = output.get("inferred_relation")
        if (not isinstance(relation_schema, Mapping)
                or not isinstance(relation_schema.get("anyOf"), list)
                or relation_types != {"object", "null"}
                or len(relation_branches) != 2
                or len(object_branches) != 1
                or set(object_branches[0]) != {"type", "properties",
                    "required", "additionalProperties"}
                or not isinstance(object_branches[0].get("properties"), Mapping)
                or set(object_branches[0]["properties"]) != {
                    "multiplier", "offset"}
                or object_branches[0].get("required") != [
                    "multiplier", "offset"]
                or object_branches[0].get("additionalProperties") is not False
                or any(not isinstance(object_branches[0]["properties"].get(key),
                    Mapping) or object_branches[0]["properties"][key].get(
                        "type") != "integer"
                    for key in ("multiplier", "offset"))):
            raise IndependentScoreError(
                "receipt_inferred_relation_schema_invalid:" + arm)
        if relation_value is not None:
            if (not isinstance(relation_value, Mapping)
                    or set(relation_value) != {"multiplier", "offset"}
                    or type(relation_value.get("multiplier")) is not int
                    or type(relation_value.get("offset")) is not int
                    or abs(relation_value["multiplier"]) > 1_000_000
                    or abs(relation_value["offset"]) > 1_000_000):
                raise IndependentScoreError(
                    "receipt_inferred_relation_invalid:" + arm)
            inferred_relation = (relation_value["multiplier"],
                relation_value["offset"])
    bindings = {
        "receipt_id": str(receipt.get("receipt_id")),
        "receipt_digest": str(receipt.get("receipt_digest")),
        "request_id": str(request.get("request_id")),
        "request_digest": str(request.get("request_digest")),
        "preview_request_digest": str(request_digests[arm]),
        "output_digest": str(receipt.get("output_digest")),
        "prompt_digest": str(request.get("prompt_digest")),
    }
    return answers, confidence, inferred_relation, relation_field_present, bindings


def _task_answer_key(task_plan: Mapping[str, Any], protocol: Mapping[str, Any]
        ) -> dict[str, int]:
    task = task_plan.get("task_specification")
    if not isinstance(task, Mapping):
        raise IndependentScoreError("private_task_invalid")
    multiplier, offset = task.get("multiplier"), task.get("offset")
    if type(multiplier) is not int or type(offset) is not int:
        raise IndependentScoreError("private_task_relation_invalid")
    probes = task.get("probe_inputs")
    if probes is None and type(task.get("probe_input")) is int:
        probes = [task["probe_input"]]
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or len(probes) != len(protocol.get("probe_binding_digests", ()))
            or len(set(probes)) != len(probes)):
        raise IndependentScoreError("private_task_probe_binding_invalid")
    expected_bindings = [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": protocol["task_digest"],
        "probe_index": index, "probe_input": probe,
    }) for index, probe in enumerate(probes)]
    if expected_bindings != protocol.get("probe_binding_digests"):
        raise IndependentScoreError("private_task_probe_commitment_mismatch")
    return {binding: multiplier * probe + offset for binding, probe in zip(
        protocol["probe_binding_digests"], probes)}


def score_pair(*, protocol: Mapping[str, Any], task_plan: Mapping[str, Any],
        receipts_by_arm: Mapping[str, Mapping[str, Any]],
        expected_protocol_digest: str,
        owner_score: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Recompute answer-free scores from exact saved protocol and receipts."""
    if (not isinstance(protocol, Mapping)
            or protocol.get("schema_version") != PROTOCOL_SCHEMA_V6
            or protocol.get("conditions") not in (list(ARMS), list(reversed(ARMS)))
            or protocol.get("intervention") !=
                "remove_only_top_level_accumulated_candidate_strategy"
            or protocol.get("changed_context_fields") !=
                ["task_family_accumulated_candidate_strategy"]
            or protocol.get("exact_pair_verified") is not True
            or protocol.get("owner_prompt_pair_composition_verified") is not True
            or protocol.get("inference_performed") is not False
            or protocol.get("learning_established") is not False
            or protocol.get("authority") is not False):
        raise IndependentScoreError("protocol_contract_invalid")
    claimed_protocol_digest = _require_digest(protocol.get("protocol_digest"),
        "protocol_digest_invalid")
    if _digest({key: value for key, value in protocol.items()
            if key != "protocol_digest"}) != claimed_protocol_digest:
        raise IndependentScoreError("protocol_digest_mismatch")
    if _require_digest(expected_protocol_digest,
            "expected_protocol_digest_invalid") != claimed_protocol_digest:
        raise IndependentScoreError("protocol_preregistration_digest_mismatch")
    prompt_digests = protocol.get("invocation_prompt_digests")
    preview_digests = protocol.get("preview_request_digests")
    if (not isinstance(prompt_digests, Mapping)
            or set(prompt_digests) != set(ARMS)
            or not isinstance(preview_digests, Mapping)
            or set(preview_digests) != set(ARMS)
            or any(not isinstance(value, str) or _SHA256.fullmatch(value) is None
                for value in (*prompt_digests.values(), *preview_digests.values()))):
        raise IndependentScoreError("protocol_arm_bindings_invalid")
    probes = protocol.get("probe_binding_digests")
    if (not isinstance(probes, list) or not probes
            or len(probes) > 128 or len(set(probes)) != len(probes)
            or any(not isinstance(value, str) or _SHA256.fullmatch(value) is None
                for value in probes)):
        raise IndependentScoreError("protocol_probe_bindings_invalid")
    for field in ("target_model_identity_digest", "task_digest",
            "generation_config_digest", "generation_budget_digest",
            "snapshot_digest", "strategy_digest", "history_set_digest",
            "baseline_context_digest", "strategy_omitted_context_digest",
            "baseline_context_serialization_digest",
            "strategy_omitted_context_serialization_digest",
            "owner_prompt_pair_preview_digest"):
        _require_digest(protocol.get(field), "protocol_binding_invalid:" + field)
    if (not isinstance(protocol.get("task_family_id"), str)
            or not protocol["task_family_id"]
            or not isinstance(protocol.get("snapshot_id"), str)
            or not protocol["snapshot_id"]
            or protocol.get("baseline_context_digest") != protocol.get(
                "baseline_context_serialization_digest")
            or protocol.get("strategy_omitted_context_digest") != protocol.get(
                "strategy_omitted_context_serialization_digest")):
        raise IndependentScoreError("protocol_context_binding_invalid")
    history_ids = protocol.get("history_record_ids")
    history_digests = protocol.get("history_record_digests")
    if (not isinstance(history_ids, list)
            or not isinstance(history_digests, list)
            or len(history_ids) != len(history_digests)
            or len(set(history_ids)) != len(history_ids)
            or any(not isinstance(value, str) or not value or len(value) > 256
                for value in history_ids)
            or any(not isinstance(value, str) or _SHA256.fullmatch(value) is None
                for value in history_digests)
            or _digest({"record_ids": history_ids,
                "record_digests": history_digests}) != protocol.get(
                    "history_set_digest")):
        raise IndependentScoreError("protocol_history_binding_invalid")
    ticks = protocol.get("owner_execution_tick_ids")
    if (not isinstance(ticks, Mapping) or set(ticks) != set(ARMS)
            or len(set(ticks.values())) != len(ARMS)
            or any(not isinstance(value, str) or not value or len(value) > 256
                for value in ticks.values())):
        raise IndependentScoreError("protocol_execution_tick_binding_invalid")
    if not isinstance(task_plan, Mapping):
        raise IndependentScoreError("private_task_plan_binding_invalid")
    planschema = task_plan.get("schema_version")
    if (planschema not in TASK_PLAN_SCHEMAS
            or task_plan.get("task_digest") != protocol.get("task_digest")
            or task_plan.get("authority") is not False):
        raise IndependentScoreError("private_task_plan_binding_invalid")
    expected_plan_fields = {"schema_version", "task_digest", "task_specification",
        "task_commitment_nonce", "authority", "task_plan_digest",
        "journal_record_digest"}
    if planschema == "sentientos.historical_examples_private_task_plan:v3":
        expected_plan_fields.add("response_schema_version")
    if task_plan.get("history_prompt_identity_policy") is not None:
        expected_plan_fields.add("history_prompt_identity_policy")
        if task_plan.get("history_prompt_identity_policy") != (
                "matched_cross_model_identity_omitted:v1"):
            raise IndependentScoreError("private_task_identity_policy_invalid")
    if (set(task_plan) != expected_plan_fields
            or not isinstance(task_plan.get("task_commitment_nonce"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                task_plan["task_commitment_nonce"]) is None
            or (planschema == "sentientos.historical_examples_private_task_plan:v3"
                and task_plan.get("response_schema_version") !=
                    "sentientos.integer_prediction_response_with_inferred_relation:v2")):
        raise IndependentScoreError("private_task_plan_shape_invalid")
    plan_record_digest = _require_digest(task_plan.get("journal_record_digest"),
        "private_task_journal_digest_invalid")
    plan_semantic = {key: value for key, value in task_plan.items()
        if key != "journal_record_digest"}
    if _digest(plan_semantic) != plan_record_digest:
        raise IndependentScoreError("private_task_journal_digest_mismatch")
    claimed_plan_digest = _require_digest(plan_semantic.pop("task_plan_digest", None),
        "private_task_plan_digest_invalid")
    if (_digest(plan_semantic) != claimed_plan_digest
            or claimed_plan_digest != protocol.get("private_task_plan_digest")):
        raise IndependentScoreError("private_task_plan_digest_mismatch")
    task_specification = task_plan.get("task_specification")
    if (not isinstance(task_specification, Mapping)
            or task_specification.get("task_family_id") != protocol.get("task_family_id")
            or task_specification.get("requires_task_family_history") is not True
            or task_specification.get("oracle_scope") !=
                "deterministic_fixture_not_physical_measurement"):
        raise IndependentScoreError("private_task_descriptor_mismatch")
    task_schema = task_specification.get("schema_version")
    task_fields = {"schema_version", "multiplier", "offset", "oracle_scope"}
    if task_schema == "sentientos.affine_prediction_task:v1":
        task_fields.add("probe_input")
    elif task_schema == "sentientos.affine_prediction_task_suite:v2":
        task_fields.add("probe_inputs")
    elif task_schema in {
            "sentientos.affine_prediction_task_family_suite:v3",
            "sentientos.affine_prediction_task_family_suite:v4",
            "sentientos.affine_prediction_task_family_suite:v5",
            "sentientos.affine_prediction_task_family_suite:v6"}:
        task_fields.update({"probe_inputs", "task_family_id",
            "requires_task_family_history"})
        if task_schema == "sentientos.affine_prediction_task_family_suite:v6":
            task_fields.add("history_task_family_ids")
    else:
        raise IndependentScoreError("private_task_schema_unsupported")
    if set(task_specification) != task_fields:
        raise IndependentScoreError("private_task_specification_shape_invalid")
    answer_key = _task_answer_key(task_plan, protocol)
    if _digest(answer_key) != protocol.get("answer_key_digest"):
        raise IndependentScoreError("private_answer_key_commitment_mismatch")
    if owner_score is not None and not isinstance(owner_score, Mapping):
        raise IndependentScoreError("owner_score_object_required")
    if not isinstance(receipts_by_arm, Mapping) or set(receipts_by_arm) != set(ARMS):
        raise IndependentScoreError("receipt_arm_inventory_invalid")
    raw_probe_inputs = task_specification.get("probe_inputs")
    if raw_probe_inputs is None and type(task_specification.get("probe_input")) is int:
        raw_probe_inputs = [task_specification["probe_input"]]
    if (not isinstance(raw_probe_inputs, list)
            or len(raw_probe_inputs) != len(probes)
            or any(type(value) is not int for value in raw_probe_inputs)):
        raise IndependentScoreError("private_task_probe_inputs_invalid")

    outcomes: dict[str, list[dict[str, str]]] = {}
    answers_by_arm: dict[str, list[int | None]] = {}
    receipt_bindings: dict[str, dict[str, str]] = {}
    brier_sums: dict[str, int] = {}
    confidence_counts: dict[str, int] = {}
    correct_counts: dict[str, int] = {}
    answered_counts: dict[str, int] = {}
    relation_outcomes: dict[str, str] = {}
    wrong_input_copy_counts: dict[str, int] = {}
    expected_relation = (task_specification.get("multiplier"),
        task_specification.get("offset"))
    expects_inferred_relation = (planschema ==
        "sentientos.historical_examples_private_task_plan:v3")
    for arm in ARMS:
        (answers, confidence, inferred_relation, relation_field_present,
            binding) = _read_receipt_output(
            receipts_by_arm[arm], arm=arm, protocol=protocol, probes=probes)
        if relation_field_present is not expects_inferred_relation:
            raise IndependentScoreError(
                "receipt_response_contract_mismatch:" + arm)
        if relation_field_present:
            relation_outcomes[arm] = (
                "abstained" if inferred_relation is None else
                "matches_task" if inferred_relation == expected_relation else
                "repeats_input_copy_rule" if inferred_relation == (1, 0) else
                "differs_from_task")
        answers_by_arm[arm] = list(answers)
        rows: list[dict[str, str]] = []
        brier = 0
        for index, (probe, answer) in enumerate(zip(probes, answers)):
            category = ("abstained" if answer is None else
                "correct" if answer == answer_key[probe] else "incorrect")
            row: dict[str, str | int] = {
                "probe_binding_digest": probe, "outcome": category}
            if confidence is not None and confidence[index] is not None:
                target = 10000 if category == "correct" else 0
                contribution = (confidence[index] - target) ** 2
                brier += contribution
                row["brier_squared_error_basis_points_squared"] = contribution
            rows.append(row)
        outcomes[arm] = rows
        wrong_input_copy_counts[arm] = sum(
            answer is not None and answer == probe_input
                and answer != answer_key[probe]
            for probe, probe_input, answer in zip(
                probes, raw_probe_inputs, answers))
        receipt_bindings[arm] = binding
        correct_counts[arm] = sum(row["outcome"] == "correct" for row in rows)
        answered_counts[arm] = sum(row["outcome"] != "abstained" for row in rows)
        brier_sums[arm] = brier
        confidence_counts[arm] = (sum(value is not None for value in confidence)
            if confidence is not None else 0)
    paired = [{"probe_binding_digest": probe,
        "strategy_included": outcomes["strategy_included"][index]["outcome"],
        "strategy_omitted": outcomes["strategy_omitted"][index]["outcome"]}
        for index, probe in enumerate(probes)]
    answer_relation_counts = {
        "both_abstained": 0,
        "included_abstained": 0,
        "omitted_abstained": 0,
        "same_answer": 0,
        "different_answers": 0,
    }
    paired_answer_relations = []
    for index, probe in enumerate(probes):
        included_answer = answers_by_arm["strategy_included"][index]
        omitted_answer = answers_by_arm["strategy_omitted"][index]
        if included_answer is None and omitted_answer is None:
            relation = "both_abstained"
        elif included_answer is None:
            relation = "included_abstained"
        elif omitted_answer is None:
            relation = "omitted_abstained"
        elif included_answer == omitted_answer:
            relation = "same_answer"
        else:
            relation = "different_answers"
        answer_relation_counts[relation] += 1
        paired_answer_relations.append({
            "probe_binding_digest": probe,
            "answer_relation": relation,
        })
    if relation_outcomes and set(relation_outcomes) != set(ARMS):
        raise IndependentScoreError("receipt_inferred_relation_arm_mismatch")
    base_score: dict[str, Any] = {
        "schema_version": "sentientos.strategy_inclusion_intervention_score:v2",
        "protocol_digest": claimed_protocol_digest,
        "answer_key_digest": _digest(answer_key),
        "probe_count": len(probes), "outcomes_by_arm": outcomes,
        "paired_probe_outcomes": paired, "correct_counts": correct_counts,
        "answered_counts": answered_counts,
        "abstained_counts": {arm: len(probes) - answered_counts[arm] for arm in ARMS},
        "selective_accuracy_basis_points": {arm: (
            correct_counts[arm] * 10000 // answered_counts[arm]
            if answered_counts[arm] else None) for arm in ARMS},
        "coverage_basis_points": {arm: answered_counts[arm] * 10000 // len(probes)
            for arm in ARMS},
        "confidence_brier_squared_error_sums": brier_sums,
        "confidence_scored_counts": confidence_counts,
        "inference_performed": True, "learning_established": False,
        "authority": False,
    }
    base_score["score_digest"] = _digest(base_score)
    owner_score_schema = (owner_score.get("schema_version")
        if isinstance(owner_score, Mapping) else
        "sentientos.strategy_inclusion_intervention_score:v2")
    owner_fields = OWNER_SCORE_FIELDS_BY_SCHEMA.get(owner_score_schema)
    if owner_fields is None:
        raise IndependentScoreError("owner_score_schema_unsupported")
    score_fields = owner_fields - {
        "invocation_receipt_bindings", "owner_prompt_pair_preview_digest",
        "owner_prompt_pair_composition_verified",
        "exact_cycle_prompt_reconstructed", "paired_delivery_verified",
        "score_digest",
    }
    semantic_score = {key: base_score[key] for key in score_fields}
    semantic_score["schema_version"] = owner_score_schema
    semantic_score.update({
        "invocation_receipt_bindings": receipt_bindings,
        "owner_prompt_pair_preview_digest": protocol[
            "owner_prompt_pair_preview_digest"],
        "owner_prompt_pair_composition_verified": True,
        "exact_cycle_prompt_reconstructed": True,
        "paired_delivery_verified": True,
        "learning_established": False,
    })
    owner_equivalent = {**semantic_score, "score_digest": _digest(semantic_score)}
    owner_match: bool | None = None
    owner_mismatch_fields: list[str] | None = None
    if owner_score is not None:
        owner_mismatch_fields = sorted(
            key for key in set(owner_score) | set(owner_equivalent)
            if key not in owner_score or key not in owner_equivalent
            or owner_score[key] != owner_equivalent[key])
        owner_match = (set(owner_score) == owner_fields
            and dict(owner_score) == owner_equivalent)
    report_semantic = {
        "schema_version": SCHEMA,
        "protocol_digest": claimed_protocol_digest,
        "private_task_plan_digest": claimed_plan_digest,
        "owner_score_digest": (owner_score.get("score_digest")
            if isinstance(owner_score, Mapping) else None),
        "owner_score_schema_version": (owner_score.get("schema_version")
            if isinstance(owner_score, Mapping) else None),
        "recomputed_owner_score_digest": owner_equivalent["score_digest"],
        "owner_score_exact_match": owner_match,
        "owner_score_mismatch_fields": owner_mismatch_fields,
        "outcome_summary": {arm: {
            "correct": correct_counts[arm], "answered": answered_counts[arm],
            "abstained": len(probes) - answered_counts[arm],
            "probe_outcomes": outcomes[arm]} for arm in ARMS},
        "paired_probe_outcomes": paired,
        "paired_answer_relations": paired_answer_relations,
        "paired_answer_relation_counts": answer_relation_counts,
        "confidence_brier_squared_error_sums": brier_sums,
        "confidence_scored_counts": confidence_counts,
        "reported_relation_outcome_by_arm": (relation_outcomes
            if relation_outcomes else None),
        "wrong_input_copy_answer_counts_by_arm": wrong_input_copy_counts,
        "receipt_bindings": receipt_bindings,
        "scorer_source_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "inference_performed": True,
        "learning_established": False,
        "authority": False,
    }
    return {**report_semantic, "independent_score_digest": _digest(report_semantic)}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise IndependentScoreError("duplicate_json_key:" + key)
        result[key] = value
    return result


def _read_object(path: Path) -> tuple[dict[str, Any], bytes]:
    if os.name != "posix":
        raise IndependentScoreError("private_score_io_requires_posix_custody")
    directory_fd: int | None = None
    try:
        directory_fd = open_private_directory(path.parent, create=False)
        raw = read_private_file_at(directory_fd, path.name,
            max_bytes=MAX_INPUT_BYTES, require_private_mode=True)
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise IndependentScoreError("input_json_invalid:" + path.name) from exc
    except OSError as exc:
        raise IndependentScoreError("input_missing_or_unsafe:" + path.name) from exc
    finally:
        if directory_fd is not None:
            os.close(directory_fd)
    if not isinstance(value, dict):
        raise IndependentScoreError("input_object_required:" + path.name)
    return value, raw


def _write_private(path: Path, value: Mapping[str, Any]) -> None:
    if os.name != "posix":
        raise IndependentScoreError("private_score_io_requires_posix_custody")
    data = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    if len(data) > MAX_OUTPUT_BYTES:
        raise IndependentScoreError("score_report_size_limit_exceeded")
    directory_fd: int | None = None
    try:
        directory_fd = open_private_directory(path.parent, create=False)
        publish_immutable_bytes(path, data, max_bytes=MAX_OUTPUT_BYTES,
            collision_code="independent_score_output_conflict")
    except OSError as exc:
        raise IndependentScoreError("independent_score_output_unavailable") from exc
    finally:
        if directory_fd is not None:
            os.close(directory_fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--task-plan", type=Path, required=True)
    parser.add_argument("--included-receipt", type=Path, required=True)
    parser.add_argument("--omitted-receipt", type=Path, required=True)
    parser.add_argument("--owner-score", type=Path)
    parser.add_argument("--expected-protocol-digest", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        protocol, protocol_raw = _read_object(args.protocol)
        plan, plan_raw = _read_object(args.task_plan)
        included, included_raw = _read_object(args.included_receipt)
        omitted, omitted_raw = _read_object(args.omitted_receipt)
        owner_score = None
        owner_score_raw = None
        if args.owner_score:
            owner_score, owner_score_raw = _read_object(args.owner_score)
        report = score_pair(protocol=protocol, task_plan=plan,
            receipts_by_arm={"strategy_included": included,
                "strategy_omitted": omitted}, owner_score=owner_score,
            expected_protocol_digest=args.expected_protocol_digest)
        report["input_artifact_sha256"] = {
            "protocol": hashlib.sha256(protocol_raw).hexdigest(),
            "task_plan": hashlib.sha256(plan_raw).hexdigest(),
            "strategy_included_receipt": hashlib.sha256(included_raw).hexdigest(),
            "strategy_omitted_receipt": hashlib.sha256(omitted_raw).hexdigest(),
        }
        if owner_score_raw is not None:
            report["input_artifact_sha256"]["owner_score"] = hashlib.sha256(
                owner_score_raw).hexdigest()
        report_semantic = {key: value for key, value in report.items()
            if key != "independent_score_digest"}
        report["independent_score_digest"] = _digest(report_semantic)
        _write_private(args.output, report)
        print(json.dumps({"status": "independent_score_written",
            "path": str(args.output),
            "independent_score_digest": report["independent_score_digest"],
            "owner_score_exact_match": report["owner_score_exact_match"],
            "learning_established": False, "authority": False}, sort_keys=True))
        return 0
    except (OSError, TypeError, ValueError) as exc:
        print(json.dumps({"status": "independent_score_failed",
            "reason": str(exc), "learning_established": False,
            "authority": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
