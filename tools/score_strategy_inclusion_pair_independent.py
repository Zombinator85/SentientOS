#!/usr/bin/env python3
"""Independently rescore a saved resident strategy-inclusion pair on CPU.

This scorer does not import the intervention's coordinator or scoring code and
does not invoke a model. It verifies the frozen protocol, private task plan,
and governed invocation receipts, then emits only probe outcome classes and
aggregate scores. The private oracle and model answer values never appear in
the report.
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

SCHEMA = "sentientos.strategy_inclusion_intervention_independent_score:v3"
ARMS = ("strategy_included", "strategy_omitted")
PROTOCOL_SCHEMA_V6 = "sentientos.strategy_inclusion_intervention_protocol:v6"
PROTOCOL_SCHEMA_V7 = "sentientos.strategy_inclusion_intervention_protocol:v7"
TASK_FAMILY_SCHEMA_V7 = "sentientos.affine_prediction_task_family_suite:v7"
STRATEGY_PROJECTION_FACTOR_STATE_SCHEMA = (
    "sentientos.strategy_projection_factor_state:v1")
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


def _validate_strategy_projection_factor_state(value: Any) -> None:
    fields = {"schema_version", "applicability_proof_included",
        "per_probe_action_guidance_included"}
    if (not isinstance(value, Mapping) or set(value) != fields
            or value.get("schema_version") !=
                STRATEGY_PROJECTION_FACTOR_STATE_SCHEMA
            or type(value.get("applicability_proof_included")) is not bool
            or type(value.get("per_probe_action_guidance_included")) is not bool):
        raise IndependentScoreError("strategy_projection_factor_state_invalid")


def _validate_strategy_evidence_summary(value: Any, *,
        strategy_digest: Any) -> None:
    """Validate the versioned, answer-free source evidence summary independently."""
    fields_v2 = {
        "schema_version", "task_family_id", "history_task_family_ids",
        "supporting_distinct_input_count", "supporting_run_count",
        "independent_input_anchor_run_count", "cross_run_probe_overlap_count",
        "supporting_model_identity_count",
        "source_run_model_identity_relation_counts", "supporting_source_count",
        "comparison_unavailable_source_count", "posture",
        "performance_transfer_established", "learning_established",
        "historical_only", "current_truth", "authority", "strategy_digest",
        "relation_withheld", "supporting_answer_values_withheld"}
    fields_v3 = fields_v2 | {
        "supporting_evidence_regime", "source_feedback_observation_count"}
    fields_v4 = fields_v3 | {
        "single_run_source_feedback_posture",
        "independent_run_replication_required"}
    schema = value.get("schema_version") if isinstance(value, Mapping) else None
    expected_fields = (fields_v2 if schema ==
        "sentientos.accumulated_strategy_evidence_summary:v2" else
        fields_v3 if schema ==
        "sentientos.accumulated_strategy_evidence_summary:v3" else
        fields_v4 if schema ==
        "sentientos.accumulated_strategy_evidence_summary:v4" else None)
    single_run_feedback_candidate = (
        schema == "sentientos.accumulated_strategy_evidence_summary:v4"
        and value.get("supporting_evidence_regime") ==
            "verified_source_evaluator_feedback"
        and value.get("posture") ==
            "provisional_single_run_relation_fit_to_verified_source_feedback"
        and value.get("single_run_source_feedback_posture") ==
            "provisional_candidate_from_at_least_14_distinct_labels_in_one_stable_recurrence_context_attempt"
        and value.get("independent_run_replication_required") is True
        and type(value.get("supporting_distinct_input_count")) is int
        and value["supporting_distinct_input_count"] >= 14
        and type(value.get("supporting_run_count")) is int
        and value["supporting_run_count"] == 1
        and type(value.get("supporting_source_count")) is int
        and value["supporting_source_count"] == 1
        and type(value.get("independent_input_anchor_run_count")) is int
        and value["independent_input_anchor_run_count"] == 0
        and type(value.get("source_feedback_observation_count")) is int
        and value["source_feedback_observation_count"] >=
            value["supporting_distinct_input_count"])
    relations = (value.get("source_run_model_identity_relation_counts")
        if isinstance(value, Mapping) else None)
    if (not isinstance(value, Mapping) or expected_fields is None
            or set(value) != expected_fields
            or value.get("strategy_digest") != strategy_digest
            or not isinstance(value.get("task_family_id"), str)
            or not value["task_family_id"]
            or not isinstance(value.get("history_task_family_ids"), list)
            or not value["history_task_family_ids"]
            or any(not isinstance(item, str) or not item
                for item in value["history_task_family_ids"])
            or len(set(value["history_task_family_ids"])) !=
                len(value["history_task_family_ids"])
            or type(value.get("supporting_distinct_input_count")) is not int
            or value["supporting_distinct_input_count"] < 3
            or type(value.get("supporting_run_count")) is not int
            or value["supporting_run_count"] < 1
            or (value["supporting_run_count"] < 2
                and not single_run_feedback_candidate)
            or type(value.get("independent_input_anchor_run_count")) is not int
            or (value["independent_input_anchor_run_count"] != 2
                and not single_run_feedback_candidate)
            or type(value.get("cross_run_probe_overlap_count")) is not int
            or value["cross_run_probe_overlap_count"] < 0
            or type(value.get("supporting_model_identity_count")) is not int
            or value["supporting_model_identity_count"] < 0
            or not isinstance(relations, Mapping)
            or set(relations) != {"same_active_model_identity",
                "different_active_model_identity", "model_identity_unbound"}
            or any(type(item) is not int or item < 0
                for item in relations.values())
            or sum(relations.values()) != value["supporting_run_count"]
            or type(value.get("supporting_source_count")) is not int
            or value["supporting_source_count"] < 1
            or (value["supporting_source_count"] < 2
                and not single_run_feedback_candidate)
            or type(value.get("comparison_unavailable_source_count")) is not int
            or value["comparison_unavailable_source_count"] < 0
            or value["comparison_unavailable_source_count"] >
                value["supporting_source_count"]
            or value.get("performance_transfer_established") is not False
            or value.get("learning_established") is not False
            or value.get("historical_only") is not True
            or value.get("current_truth") is not False
            or value.get("authority") is not False
            or value.get("relation_withheld") is not True
            or value.get("supporting_answer_values_withheld") is not True):
        raise IndependentScoreError("strategy_evidence_summary_invalid")
    score_bound = (value.get("posture") ==
        "provisional_relation_fit_to_score_bound_examples_accumulated_across_runs")
    if schema == "sentientos.accumulated_strategy_evidence_summary:v2":
        valid_regime = score_bound
    else:
        regime = value.get("supporting_evidence_regime")
        feedback_count = value.get("source_feedback_observation_count")
        valid_regime = (
            score_bound
            and regime == "score_bound_correct_model_predictions"
            and type(feedback_count) is int and feedback_count == 0
            or regime == "verified_source_evaluator_feedback"
            and value.get("posture") ==
                "provisional_relation_fit_to_source_evaluator_feedback_accumulated_across_runs"
            and type(feedback_count) is int
            and feedback_count > 0
            or single_run_feedback_candidate)
    if not valid_regime:
        raise IndependentScoreError("strategy_evidence_summary_invalid")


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


def _receipt_output_digest(output: str) -> str:
    """Match LocalModelInvocationReceipt's bare-hex output digest encoding."""
    return _payload_digest({"output": output}).removeprefix("sha256:")


def _preflight_execution_protocol_rebindings(*, preflight_report: Mapping[str, Any],
        execution_protocol: Mapping[str, Any],
        verification: Mapping[str, Any]) -> list[str]:
    """Verify execution-only request rebinding against its checked preflight.

    The resident runner may rebind request semantics at execution while keeping
    the governed prompt pair and all task, model, history, and migration
    bindings fixed. Only the pair-preview digest and preview request digests may
    change; the preflight verifier remains bound to its original protocol.
    """
    preview_protocol = preflight_report.get("strategy_pair_protocol")
    if (not isinstance(preview_protocol, Mapping)
            or verification.get("protocol_digest") !=
                preview_protocol.get("protocol_digest")
            or verification.get("source_identity_migration_verified") is not True):
        raise IndependentScoreError("identity_migration_preflight_verification_failed")
    allowed = {"owner_prompt_pair_preview_digest", "preview_request_digests"}
    changed = {key for key in set(preview_protocol) | set(execution_protocol)
        if key != "protocol_digest"
        and preview_protocol.get(key) != execution_protocol.get(key)}
    if (changed != allowed
            or preview_protocol.get("invocation_prompt_digests") !=
                execution_protocol.get("invocation_prompt_digests")
            or preview_protocol.get("source_identity_migration_digest") !=
                execution_protocol.get("source_identity_migration_digest")):
        raise IndependentScoreError("execution_protocol_preflight_binding_mismatch")
    migration = preflight_report.get("source_identity_migration")
    if (not isinstance(migration, Mapping)
            or migration.get("migration_digest") !=
                execution_protocol.get("source_identity_migration_digest")):
        raise IndependentScoreError("execution_source_identity_migration_mismatch")
    return sorted(changed)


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
            list[int | None], list[int | None] | None, dict[str, str], str]:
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
            or receipt.get("output_digest") != _receipt_output_digest(
                receipt["output_text"])):
        raise IndependentScoreError("receipt_protocol_binding_mismatch:" + arm)
    try:
        output = json.loads(receipt["output_text"])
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
    confidence_expected = "confidence_basis_points" in fields
    if (fields not in ({"answers"}, {"answers", "confidence_basis_points"})
            or set(schema["required"]) != fields
            or "answers" not in output
            or (set(output) - fields)
            or (not confidence_expected and set(output) != fields)):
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
    if isinstance(answers, Mapping):
        if set(answers) != set(probes):
            raise IndependentScoreError("receipt_answers_invalid:" + arm)
        answers = [answers[probe] for probe in probes]
    if (not isinstance(answers, list) or len(answers) != len(probes)
            or any(item is not None and type(item) is not int for item in answers)
            or ("null" not in answer_types and any(item is None for item in answers))):
        raise IndependentScoreError("receipt_answers_invalid:" + arm)
    confidence: list[int | None] | None = None
    confidence_status = "not_requested"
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
        if "confidence_basis_points" not in output:
            confidence_status = "missing"
        elif (not isinstance(confidence_schema, Mapping)
                or confidence_schema.get("type") != "array"
                or confidence_schema.get("minItems") != len(probes)
                or confidence_schema.get("maxItems") != len(probes)
                or "integer" not in confidence_types
                or confidence_types - {"integer", "null"}):
            confidence_status = "invalid_values"
        elif (not isinstance(confidence_values, list)
                or len(confidence_values) != len(probes)
                or any(value is not None and type(value) is not int
                    for value in confidence_values)):
            confidence_status = "invalid_values"
        elif any(value is not None and not 0 <= value <= 10000
                for value in confidence_values):
            confidence_status = "out_of_range"
        elif any((answer is None) != (value is None)
                for answer, value in zip(answers, confidence_values)):
            confidence_status = "answer_confidence_mismatch"
        else:
            confidence = confidence_values
            confidence_status = "valid"
    bindings = {
        "receipt_id": str(receipt.get("receipt_id")),
        "receipt_digest": str(receipt.get("receipt_digest")),
        "request_id": str(request.get("request_id")),
        "request_digest": str(request.get("request_digest")),
        "preview_request_digest": str(request_digests[arm]),
        "output_digest": str(receipt.get("output_digest")),
        "prompt_digest": str(request.get("prompt_digest")),
    }
    return answers, confidence, bindings, confidence_status


def _task_probe_inputs(task_plan: Mapping[str, Any],
        protocol: Mapping[str, Any]) -> dict[str, int]:
    task = task_plan.get("task_specification")
    if not isinstance(task, Mapping):
        raise IndependentScoreError("private_task_invalid")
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
    return dict(zip(protocol["probe_binding_digests"], probes))


def _task_answer_key(task_plan: Mapping[str, Any], protocol: Mapping[str, Any]
        ) -> dict[str, int]:
    task = task_plan.get("task_specification")
    if not isinstance(task, Mapping):
        raise IndependentScoreError("private_task_invalid")
    multiplier, offset = task.get("multiplier"), task.get("offset")
    if type(multiplier) is not int or type(offset) is not int:
        raise IndependentScoreError("private_task_relation_invalid")
    probe_inputs = _task_probe_inputs(task_plan, protocol)
    return {binding: multiplier * probe_input + offset
        for binding, probe_input in probe_inputs.items()}


def _validate_task_specification(task_specification: Any, *,
        protocol: Mapping[str, Any]) -> None:
    """Validate the public task shape without importing task-owner code."""
    if (not isinstance(task_specification, Mapping)
            or task_specification.get("task_family_id") !=
                protocol.get("task_family_id")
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
    elif task_schema == TASK_FAMILY_SCHEMA_V7:
        task_fields.update({"probe_inputs", "task_family_id",
            "requires_task_family_history", "recurrence_context_id",
            "recurrence_context_status"})
        recurrence_context_id = task_specification.get(
            "recurrence_context_id")
        if (not isinstance(recurrence_context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}",
                    recurrence_context_id) is None
                or task_specification.get("recurrence_context_status") not in {
                    "stable", "changed"}):
            raise IndependentScoreError(
                "private_task_recurrence_context_invalid")
    else:
        raise IndependentScoreError("private_task_schema_unsupported")
    if set(task_specification) != task_fields:
        raise IndependentScoreError("private_task_specification_shape_invalid")


def _outcome_row(*, probe: str, answer: int | None,
        answer_key: Mapping[str, int], probe_inputs: Mapping[str, int]
        ) -> dict[str, Any]:
    """Return an answer-free outcome and exact wrong-input-copy diagnostic."""
    if probe not in answer_key or probe not in probe_inputs:
        raise IndependentScoreError("scored_probe_binding_missing")
    correct = answer is not None and answer == answer_key[probe]
    return {
        "probe_binding_digest": probe,
        "outcome": ("abstained" if answer is None else
            "correct" if correct else "incorrect"),
        "wrong_input_copy": (answer is not None
            and answer == probe_inputs[probe] and not correct),
    }


def score_pair(*, protocol: Mapping[str, Any], task_plan: Mapping[str, Any],
        receipts_by_arm: Mapping[str, Mapping[str, Any]],
        expected_protocol_digest: str,
        owner_score: Mapping[str, Any] | None = None,
        source_identity_migration_verified: bool = False) -> dict[str, Any]:
    """Recompute answer-free scores from exact saved protocol and receipts."""
    if (not isinstance(protocol, Mapping)
            or protocol.get("schema_version") not in {
                PROTOCOL_SCHEMA_V6, PROTOCOL_SCHEMA_V7}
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
    if (protocol.get("schema_version") == PROTOCOL_SCHEMA_V7
            and source_identity_migration_verified is not True):
        raise IndependentScoreError(
            "source_identity_migration_not_independently_verified")
    claimed_protocol_digest = _require_digest(protocol.get("protocol_digest"),
        "protocol_digest_invalid")
    if _digest({key: value for key, value in protocol.items()
            if key != "protocol_digest"}) != claimed_protocol_digest:
        raise IndependentScoreError("protocol_digest_mismatch")
    if "strategy_projection_factor_state" in protocol:
        try:
            _validate_strategy_projection_factor_state(
                protocol["strategy_projection_factor_state"])
        except IndependentScoreError as exc:
            raise IndependentScoreError(
                "strategy_projection_factor_state_invalid") from exc
    if ("strategy_evidence_summary" in protocol
            or protocol.get("owner_prompt_pair_preview_schema") ==
                "sentientos.objective_strategy_inclusion_prompt_pair_preview:v3"):
        _validate_strategy_evidence_summary(
            protocol.get("strategy_evidence_summary"),
            strategy_digest=protocol.get("strategy_digest"))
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
    if protocol.get("schema_version") == PROTOCOL_SCHEMA_V7:
        for field in ("source_model_identity_digest",
                "source_identity_migration_digest"):
            _require_digest(protocol.get(field),
                "protocol_binding_invalid:" + field)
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
    _validate_task_specification(task_specification, protocol=protocol)
    answer_key = _task_answer_key(task_plan, protocol)
    probe_inputs = _task_probe_inputs(task_plan, protocol)
    if _digest(answer_key) != protocol.get("answer_key_digest"):
        raise IndependentScoreError("private_answer_key_commitment_mismatch")
    if owner_score is not None and not isinstance(owner_score, Mapping):
        raise IndependentScoreError("owner_score_object_required")
    if not isinstance(receipts_by_arm, Mapping) or set(receipts_by_arm) != set(ARMS):
        raise IndependentScoreError("receipt_arm_inventory_invalid")

    outcomes: dict[str, list[dict[str, Any]]] = {}
    copy_diagnostics: dict[str, list[dict[str, Any]]] = {}
    receipt_bindings: dict[str, dict[str, str]] = {}
    brier_sums: dict[str, int] = {}
    confidence_counts: dict[str, int] = {}
    confidence_status_by_arm: dict[str, str] = {}
    correct_counts: dict[str, int] = {}
    answered_counts: dict[str, int] = {}
    for arm in ARMS:
        answers, confidence, binding, confidence_status = _read_receipt_output(
            receipts_by_arm[arm], arm=arm, protocol=protocol, probes=probes)
        confidence_status_by_arm[arm] = confidence_status
        rows: list[dict[str, Any]] = []
        copy_rows: list[dict[str, Any]] = []
        brier = 0
        for index, (probe, answer) in enumerate(zip(probes, answers)):
            classified = _outcome_row(probe=probe, answer=answer,
                answer_key=answer_key, probe_inputs=probe_inputs)
            category = classified["outcome"]
            row: dict[str, Any] = {
                "probe_binding_digest": probe, "outcome": category}
            copy_rows.append({
                "probe_binding_digest": probe,
                "wrong_input_copy": classified["wrong_input_copy"],
            })
            if confidence is not None and confidence[index] is not None:
                target = 10000 if category == "correct" else 0
                contribution = (confidence[index] - target) ** 2
                brier += contribution
                row["brier_squared_error_basis_points_squared"] = contribution
            rows.append(row)
        outcomes[arm] = rows
        copy_diagnostics[arm] = copy_rows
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
    wrong_input_copy_counts = {arm: sum(
        row["wrong_input_copy"] is True for row in copy_diagnostics[arm])
        for arm in ARMS}
    paired_copy_diagnostics = [{"probe_binding_digest": probe,
        "strategy_included": copy_diagnostics[
            "strategy_included"][index]["wrong_input_copy"],
        "strategy_omitted": copy_diagnostics[
            "strategy_omitted"][index]["wrong_input_copy"]}
        for index, probe in enumerate(probes)]
    base_score: dict[str, Any] = {
        "schema_version": "sentientos.strategy_inclusion_intervention_score:v3",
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
    if "strategy_projection_factor_state" in protocol:
        base_score["strategy_projection_factor_state"] = dict(
            protocol["strategy_projection_factor_state"])
    base_score["score_digest"] = _digest(base_score)
    semantic_score = {key: value for key, value in base_score.items()
        if key != "score_digest"}
    semantic_score.update({
        "invocation_receipt_bindings": receipt_bindings,
        "owner_prompt_pair_preview_digest": protocol[
            "owner_prompt_pair_preview_digest"],
        "owner_prompt_pair_composition_verified": True,
        "exact_cycle_prompt_reconstructed": True,
        "paired_delivery_verified": True,
        "learning_established": False,
        "confidence_output_status_by_arm": confidence_status_by_arm,
    })
    owner_equivalent = {**semantic_score, "score_digest": _digest(semantic_score)}
    owner_match: bool | None = None
    if owner_score is not None:
        owner_match = dict(owner_score) == owner_equivalent
    report_semantic = {
        "schema_version": SCHEMA,
        "protocol_digest": claimed_protocol_digest,
        "private_task_plan_digest": claimed_plan_digest,
        "owner_score_digest": (owner_score.get("score_digest")
            if isinstance(owner_score, Mapping) else None),
        "recomputed_owner_score_digest": owner_equivalent["score_digest"],
        "owner_score_exact_match": owner_match,
        "outcome_summary": {arm: {
            "correct": correct_counts[arm], "answered": answered_counts[arm],
            "abstained": len(probes) - answered_counts[arm],
            "probe_outcomes": outcomes[arm]} for arm in ARMS},
        "paired_probe_outcomes": paired,
        "wrong_input_copy_answer_counts_by_arm": wrong_input_copy_counts,
        "wrong_input_copy_probe_diagnostics_by_arm": copy_diagnostics,
        "paired_wrong_input_copy_diagnostics": paired_copy_diagnostics,
        "confidence_brier_squared_error_sums": brier_sums,
        "confidence_scored_counts": confidence_counts,
        "confidence_output_status_by_arm": confidence_status_by_arm,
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
    parser.add_argument("--preflight-report", type=Path)
    parser.add_argument("--journal-root", type=Path)
    parser.add_argument("--source-cycle-root", type=Path)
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
        migration_verified = False
        verification = None
        preflight_report = None
        preflight_report_raw = None
        execution_request_rebindings: list[str] = []
        if protocol.get("schema_version") == PROTOCOL_SCHEMA_V7:
            if not all((args.preflight_report, args.journal_root,
                    args.source_cycle_root)):
                raise IndependentScoreError(
                    "identity_migration_preflight_inputs_required")
            from scripts.verify_resident_strategy_inclusion_preflight import (
                _read_regular_json, _verify_preflight,
            )
            verification = _verify_preflight(
                report_path=args.preflight_report,
                journal_root=args.journal_root,
                cycle_root=args.source_cycle_root)
            preflight_report, preflight_report_raw = _read_regular_json(
                args.preflight_report, max_bytes=4 * 1024 * 1024)
            execution_request_rebindings = (
                _preflight_execution_protocol_rebindings(
                    preflight_report=preflight_report,
                    execution_protocol=protocol,
                    verification=verification))
            migration_verified = True
        report = score_pair(protocol=protocol, task_plan=plan,
            receipts_by_arm={"strategy_included": included,
                "strategy_omitted": omitted}, owner_score=owner_score,
            expected_protocol_digest=args.expected_protocol_digest,
            source_identity_migration_verified=migration_verified)
        report["input_artifact_sha256"] = {
            "protocol": hashlib.sha256(protocol_raw).hexdigest(),
            "task_plan": hashlib.sha256(plan_raw).hexdigest(),
            "strategy_included_receipt": hashlib.sha256(included_raw).hexdigest(),
            "strategy_omitted_receipt": hashlib.sha256(omitted_raw).hexdigest(),
        }
        if owner_score_raw is not None:
            report["input_artifact_sha256"]["owner_score"] = hashlib.sha256(
                owner_score_raw).hexdigest()
        if preflight_report_raw is not None:
            report["input_artifact_sha256"]["preflight_report"] = hashlib.sha256(
                preflight_report_raw).hexdigest()
            report["preflight_protocol_digest"] = verification[
                "protocol_digest"]
            report["execution_request_rebinding_fields"] = (
                execution_request_rebindings)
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
