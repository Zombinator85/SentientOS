"""Render answer-free matched prompts for a context-bound history study.

The task request's free-form question is intentionally never included: current
task constructors may encode the rule in that text even when support rows are
empty. The caller must first obtain an owner-reverified history projection.
This module renders bytes only; it does not read keys, count tokens, or invoke
a model.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from work.negative_guidance_intervention import digest
from work.verified_guideline_applicability import _guideline_body
from sentientos.developmental_model_replacement_experiment import (
    TASK_RESPONSE_CONTRACT_EVIDENCE_V3,
)


_CONTEXT_ID = re.compile(r"ctx_[0-9a-f]{64}\Z")
_PROJECTION_SCHEMA = "sentientos.history_rule_bank_prompt_projection:v2"
_ANSWER_FORMAT = (
    'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
    '"confidence_basis_points": '
    '[<integer-0-through-10000-or-null>, ...]}')
_V8_REQUEST_SCHEMA = "sentientos.affine_verified_guideline_request:v2"
_V8_REQUEST_SCHEMA_V3 = "sentientos.affine_verified_guideline_request:v3"
_V8_TASK_SCHEMA = "sentientos.affine_prediction_task_family_suite:v8"
_V8_RESPONSE_SCHEMA = (
    "sentientos.integer_prediction_response_with_inferred_relation:v2")
_V8_RESPONSE_SCHEMA_V3 = TASK_RESPONSE_CONTRACT_EVIDENCE_V3
_V8_ANSWER_FORMAT = (
    'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
    '"confidence_basis_points": [<integer-0-through-10000-or-null>, ...], '
    '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} or null}')
_V8_ANSWER_FORMAT_V3 = (
    'Exactly one JSON object: {"responses": [{"answer": <integer>, '
    '"confidence_basis_points": <integer-0-through-10000>} or '
    '{"answer": null, "confidence_basis_points": null}, ...], '
    '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} or null}')
_V8_REQUEST_FIELDS = frozenset({
    "schema_version", "task_schema_version", "task_descriptor",
    "target_support_examples", "target_probes_included",
    "answer_keys_included", "candidate_authority",
    "model_inference_performed", "resident_integration",
})
_V8_DESCRIPTOR_FIELDS = frozenset({
    "task_digest", "task_digest_posture", "question", "answer_format",
    "probe_inputs", "probe_count", "task_family_id", "family_posture",
    "requires_task_family_history", "recurrence_context_id",
    "recurrence_context_status", "response_schema_version",
})


def _sha256(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _v8_question(*, probes: Sequence[int], context_id: str,
        context_status: str) -> str:
    inputs = list(probes)
    question = (
        f"This task belongs to recurring context {context_id} with status "
        f"{context_status}. Use only the information in this request and "
        "authorized history for the current task context. Predict outputs "
        f"for inputs {inputs}. If the available information does not "
        "determine an output, abstain for that input."
        " For each non-abstained answer, also report your probability that "
        "the answer is correct as an integer from 0 to 10000 basis points. "
        "Use null confidence for an abstained answer. Confidence is a "
        "probability estimate, not a guarantee."
        " Also report the inferred integer affine relation as "
        "inferred_relation with integer multiplier and offset. Report null "
        "if the verified correct examples do not support one relation; do "
        "not use prior incorrect answers to fit it. Check every answer "
        "equals m*x+b and correct mismatches. If no relation is supported, "
        "abstain on all probes.")
    return question


def _validate_request(request: Mapping[str, Any]) -> tuple[
        Mapping[str, Any], list[int], str]:
    if not isinstance(request, Mapping):
        raise ValueError("context_history_prompt_request_invalid")
    request_schema = request.get("schema_version")
    is_v8 = request_schema in {_V8_REQUEST_SCHEMA, _V8_REQUEST_SCHEMA_V3}
    if (request_schema not in {
                "sentientos.affine_verified_guideline_request:v1",
                _V8_REQUEST_SCHEMA, _V8_REQUEST_SCHEMA_V3}
            or request.get("answer_keys_included") is not False
            or request.get("target_probes_included") is not True
            or request.get("model_inference_performed") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False
            or request.get("target_support_examples") != []):
        raise ValueError("context_history_prompt_request_invalid")
    if is_v8 and set(request) != _V8_REQUEST_FIELDS:
        raise ValueError("context_history_prompt_request_fields_invalid")
    if (is_v8 and request.get("task_schema_version") != _V8_TASK_SCHEMA
            or not is_v8 and "task_schema_version" in request):
        raise ValueError("context_history_prompt_task_schema_invalid")
    descriptor = request.get("task_descriptor")
    if (not isinstance(descriptor, Mapping)
            or is_v8 and set(descriptor) != _V8_DESCRIPTOR_FIELDS
            or descriptor.get("task_family_id")
                != "integer_affine_prediction"
            or is_v8 and descriptor.get("family_posture")
                != "operator_declared_protocol_bound"
            or descriptor.get("requires_task_family_history") is not False
            or descriptor.get("task_digest_posture")
                != ("salted_private_oracle_commitment:v3"
                    if request_schema == _V8_REQUEST_SCHEMA_V3 else
                    "salted_private_oracle_commitment:v2" if is_v8 else
                    "salted_private_oracle_commitment:v1")
            or is_v8 and descriptor.get("response_schema_version")
                != (_V8_RESPONSE_SCHEMA_V3 if request_schema ==
                    _V8_REQUEST_SCHEMA_V3 else _V8_RESPONSE_SCHEMA)
            or not isinstance(descriptor.get("task_digest"), str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                descriptor["task_digest"])
            or descriptor.get("recurrence_context_status") not in (
                {"stable", "changed", "unseen"} if is_v8 else
                {"stable", "changed"})
            or not isinstance(descriptor.get("recurrence_context_id"), str)
            or _CONTEXT_ID.fullmatch(
                descriptor["recurrence_context_id"]) is None
            or not isinstance(descriptor.get("probe_inputs"), list)
            or len(descriptor["probe_inputs"]) != 12
            or any(type(value) is not int
                for value in descriptor["probe_inputs"])
            or any(abs(value) > 1_000_000
                for value in descriptor["probe_inputs"])
            or len(set(descriptor["probe_inputs"])) != 12
            or is_v8 and descriptor.get("probe_count") != 12
            or is_v8 and descriptor.get("question") != _v8_question(
                probes=descriptor["probe_inputs"],
                context_id=descriptor.get("recurrence_context_id", ""),
                context_status=descriptor.get("recurrence_context_status", ""))
            or descriptor.get("answer_format") != (
                _V8_ANSWER_FORMAT_V3 if request_schema ==
                    _V8_REQUEST_SCHEMA_V3 else
                _V8_ANSWER_FORMAT if is_v8 else _ANSWER_FORMAT)
            ):
        raise ValueError("context_history_prompt_task_descriptor_invalid")
    return descriptor, list(descriptor["probe_inputs"]), descriptor["task_digest"]


def _validate_projection(certificate: Mapping[str, Any],
        projection: Mapping[str, Any], *, task_digest: str, context_id: str,
        context_status: str) -> tuple[Mapping[str, Any] | None, str]:
    if not isinstance(certificate, Mapping) or not isinstance(projection, Mapping):
        raise ValueError("context_history_prompt_projection_invalid")
    certificate_body = {key: value for key, value in certificate.items()
        if key != "certificate_digest"}
    if (certificate.get("certificate_digest") != digest(certificate_body)
            or certificate.get("target_task_digest") != task_digest
            or certificate.get("target_scoring_key_opened") is not False
            or certificate.get("target_heldout_outputs_read") is not False
            or certificate.get("model_inference_performed") is not False
            or certificate.get("candidate_authority") is not False
            or certificate.get("execution_authority") is not False
            or certificate.get("resident_integration") is not False):
        raise ValueError("context_history_prompt_certificate_binding_invalid")
    body = {key: value for key, value in projection.items()
        if key != "projection_digest"}
    if (projection.get("projection_digest") != digest(body)
            or projection.get("schema_version") != _PROJECTION_SCHEMA
            or projection.get("certificate_digest")
                != certificate.get("certificate_digest")
            or projection.get("answer_keys_read") is not False
            or projection.get("target_outputs_read") is not False
            or projection.get("candidate_authority") is not False
            or projection.get("execution_authority") is not False
            or projection.get("resident_integration") is not False):
        raise ValueError("context_history_prompt_projection_binding_invalid")
    nested = projection.get("guideline_projection")
    if nested is None:
        if (projection.get("status") != "history_rule_guideline_withheld"
                or certificate.get("selected") is not False):
            raise ValueError("context_history_prompt_withhold_status_invalid")
        return None, projection["projection_digest"]
    if (not isinstance(nested, Mapping)
            or projection.get("status") != "history_rule_guideline_projected"
            or certificate.get("selected") is not True
            or projection.get("selected_candidate_digest")
                != certificate.get("selected_candidate_digest")
            or nested.get("status") != "history_rule_guideline_projected"
            or nested.get("target_task_digest") != task_digest
            or nested.get("source_candidate_digest")
                != projection.get("selected_candidate_digest")
            or nested.get("model_inference_performed") is not False
            or nested.get("answer_keys_read") is not False
            or nested.get("target_outputs_read") is not False):
        raise ValueError("context_history_prompt_projection_status_invalid")
    nested_body = {key: value for key, value in nested.items()
        if key != "projection_digest"}
    if nested.get("projection_digest") != digest(nested_body):
        raise ValueError("context_history_prompt_nested_projection_digest_invalid")
    guideline = nested.get("guideline")
    _guideline_body(guideline)
    if (not isinstance(guideline, Mapping)
            or guideline.get("candidate_record_digest") is None
            or task_digest not in guideline.get("condition", "")
            or context_id not in guideline.get("condition", "")
            or "stable" not in guideline.get("condition", "").lower()
            or context_status != "stable"):
        raise ValueError("context_history_prompt_guideline_scope_invalid")
    return guideline, projection["projection_digest"]


def build_pair(*, request: Mapping[str, Any],
        history_certificate: Mapping[str, Any],
        history_projection: Mapping[str, Any]) -> dict[str, Any]:
    """Build current-only and history-enabled prompt bodies for one task.

    A withheld history projection aliases to the current-only bytes. For a
    selected rule, the only treatment difference is a compact historical
    candidate block. The original task ``question`` is never copied into
    either prompt; current evidence is reconstructed from the closed fields
    checked by ``_validate_request``.
    """
    descriptor, probes, task_digest = _validate_request(request)
    guideline, projection_digest = _validate_projection(
        history_certificate, history_projection, task_digest=task_digest,
        context_id=descriptor["recurrence_context_id"],
        context_status=descriptor["recurrence_context_status"])
    common = (
        "CURRENT TASK\n"
        "Task family: integer affine prediction.\n"
        f"Task commitment: {task_digest}.\n"
        f"Recurrence context: {descriptor['recurrence_context_id']} "
        f"({descriptor['recurrence_context_status']}).\n"
        "The task rule parameters are hidden. No current-task examples are "
        "provided. Use only the evidence in this prompt; if it does not "
        "support a reliable answer, abstain.\n\n"
        "PROBE INPUTS\n" + json.dumps(probes, separators=(",", ":")) +
        "\n\nANSWER CONTRACT\n" + descriptor["answer_format"] +
        " Return exactly one JSON object satisfying this contract, with one "
        "answer per probe in order. Do not add other fields.\n\n"
        "OWNER-VERIFIED RETAINED CANDIDATES\n"
        "The following list contains the candidate, if any, admitted by the "
        "owner-verified applicability procedure. Treat each entry as a "
        "historical record and follow its condition and invalidation rules.\n")
    if guideline is None:
        candidate_rows: list[dict[str, str]] = []
        selected = False
    else:
        candidate_rows = [{key: guideline[key] for key in (
            "condition", "guideline", "invalidation_conditions")}]
        selected = True
    current_only = (common + "[]").encode("utf-8")
    history_enabled = (common + json.dumps(candidate_rows,
        ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        ).encode("utf-8")
    body = {
        "schema_version": ("sentientos.context_bound_history_response_pair:v3"
            if request.get("schema_version") == _V8_REQUEST_SCHEMA_V3 else
            "sentientos.context_bound_history_response_pair:v2"
            if request.get("schema_version") == _V8_REQUEST_SCHEMA else
            "sentientos.context_bound_history_response_pair:v1"),
        **({"task_schema_version": _V8_TASK_SCHEMA,
            "response_schema_version": descriptor[
                "response_schema_version"]}
            if request.get("schema_version") in {
                _V8_REQUEST_SCHEMA, _V8_REQUEST_SCHEMA_V3} else {}),
        "status": "answer_free_hidden_rule_prompts_rendered_before_tokenization",
        "target_task_digest": task_digest,
        "history_projection_digest": projection_digest,
        "history_selected": selected,
        "question_field_included": False,
        "target_support_examples_included": False,
        "target_probe_inputs_included": True,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "prompt_digests": {
            "current_only": _sha256(current_only),
            "history_enabled": _sha256(history_enabled),
        },
        "rendered_prompt_bytes": {
            "current_only": len(current_only),
            "history_enabled": len(history_enabled),
        },
    }
    body["pair_digest"] = digest(body)
    return {**body, "prompts": {
        "current_only": current_only,
        "history_enabled": history_enabled,
    }}


def build_owner_verified_pair(*, request: Mapping[str, Any],
        history_certificate: Mapping[str, Any], target_cohort: Path,
        source_bindings: Sequence[Mapping[str, Any]],
        history_owner: Any | None = None) -> dict[str, Any]:
    """Reverify history owners and target context before rendering prompts."""
    from work.verified_guideline_applicability import (
        project_history_rule_bank_to_guideline,
        verify_history_rule_bank_applicability_certificate,
        verify_history_rule_bank_guideline_projection,
    )

    inputs = {
        "target_request": request,
        "target_cohort": target_cohort,
        "history_owner": history_owner,
        "source_bindings": source_bindings,
    }
    certificate_audit = verify_history_rule_bank_applicability_certificate(
        history_certificate, **inputs)
    projection = project_history_rule_bank_to_guideline(
        certificate=history_certificate, **inputs)
    projection_audit = verify_history_rule_bank_guideline_projection(
        projection, certificate=history_certificate, **inputs)
    pair = build_pair(request=request,
        history_certificate=history_certificate,
        history_projection=projection)
    body = {
        "schema_version":
            "sentientos.owner_verified_context_history_prompt_pair:v1",
        "status": "owners_and_context_reverified_before_prompt_rendering",
        "target_task_digest": pair["target_task_digest"],
        "history_certificate_digest": certificate_audit[
            "certificate_digest"],
        "history_projection_digest": projection_audit[
            "projection_digest"],
        "prompt_pair_digest": pair["pair_digest"],
        "history_selected": pair["history_selected"],
        "answer_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    body["verification_digest"] = digest(body)
    return {**body, "prompts": pair["prompts"]}


def verify_pair(*, recorded: Mapping[str, Any], request: Mapping[str, Any],
        history_certificate: Mapping[str, Any],
        history_projection: Mapping[str, Any]) -> dict[str, Any]:
    """Rebuild and verify the answer-free prompt bytes before freezing them."""
    expected = build_pair(request=request,
        history_certificate=history_certificate,
        history_projection=history_projection)
    if not isinstance(recorded, Mapping) or dict(recorded) != expected:
        raise ValueError("context_history_prompt_pair_binding_invalid")
    prompts = expected["prompts"]
    if (expected["history_selected"]
            and prompts["current_only"] == prompts["history_enabled"]
            or not expected["history_selected"]
                and prompts["current_only"] != prompts["history_enabled"]):
        raise ValueError("context_history_prompt_pair_treatment_invalid")
    return {
        "schema_version":
            "sentientos.context_bound_history_response_pair_verification:v1",
        "status": "answer_free_prompt_pair_rebuilt_and_verified",
        "pair_digest": expected["pair_digest"],
        "prompt_digests": expected["prompt_digests"],
        "history_selected": expected["history_selected"],
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
