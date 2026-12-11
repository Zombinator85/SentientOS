"""Answer-free, non-authoritative AutoGuide-style selector contracts.

This module prepares selector requests and verifies selected guideline IDs.
It performs no model calls, applicability scoring, or resident writeback.
The caller must independently verify that candidate_record_digest belongs to
the frozen source-audited bank before using build_request. The context guard
rejects forbidden structured field names; callers remain responsible for
reviewing free-text descriptions for answer or applicability-label leakage.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from sentientos.strict_json import strict_json_loads
from work.negative_guidance_intervention import digest


REQUEST_SCHEMA = "sentientos.experience_induction_guideline_selection_request:v2"
OUTPUT_SCHEMA = "sentientos.experience_induction_guideline_selection_output:v1"
SELECTOR_INSTRUCTION = (
    "Identify which, if any, of the supplied conditional guidelines apply to "
    "the current context. Return only JSON with one field, "
    "selected_guideline_ids, containing unique IDs copied from the supplied "
    "candidate list. Return an empty list when none apply or the context is "
    "insufficient. Do not predict answers, infer hidden outcomes, or create "
    "guidelines. The supplied applicability conditions are unverified claims; "
    "select only when the current context supports them.")
OUTPUT_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "selected_guideline_ids": {
            "type": "array", "minItems": 0, "maxItems": 24,
            "items": {"type": "string", "minLength": 1, "maxLength": 96},
            "uniqueItems": True,
        },
    },
    "required": ["selected_guideline_ids"],
    "additionalProperties": False,
}

_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9._:-]{0,95}\Z")
_CONTEXT_KEYS = frozenset({"task_family_id", "description", "observable_state"})
_CANDIDATE_KEYS = frozenset({"guideline_id", "condition", "guideline",
    "invalidation_conditions", "guideline_digest",
    "candidate_record_digest"})
_FORBIDDEN_CONTEXT_KEYS = frozenset({"answer", "answers", "answer_key",
    "target_answer", "target_answers", "expected", "expected_answer",
    "expected_answers", "gold_answer", "gold_answers", "outcome",
    "is_correct", "correct", "correctness", "applicability_label",
    "gold_context_id", "selected_guideline_ids"})


def _sha(value: object, *, field: str) -> str:
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise ValueError(f"guideline_selection_{field}_invalid")
    return value


def _text(value: object, *, field: str, maximum: int) -> str:
    if (not isinstance(value, str) or not value.strip()
            or len(value) > maximum or "\x00" in value):
        raise ValueError(f"guideline_selection_{field}_invalid")
    return value


def _json_bytes(value: Any) -> bytes:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise ValueError("guideline_selection_json_invalid") from None


def _context(value: object) -> dict[str, Any]:
    if not isinstance(value, Mapping) or set(value) != _CONTEXT_KEYS:
        raise ValueError("guideline_selection_context_shape_invalid")
    context = dict(value)
    _text(context["task_family_id"], field="task_family", maximum=128)
    _text(context["description"], field="context_description", maximum=2000)
    if not isinstance(context["observable_state"], Mapping):
        raise ValueError("guideline_selection_observable_state_invalid")
    state = dict(context["observable_state"])
    encoded = _json_bytes(state)
    if len(encoded) > 8000:
        raise ValueError("guideline_selection_observable_state_over_limit")
    pending: list[Any] = [state]
    while pending:
        item = pending.pop()
        if isinstance(item, Mapping):
            for key, child in item.items():
                if (isinstance(key, str)
                        and key.casefold() in _FORBIDDEN_CONTEXT_KEYS):
                    raise ValueError("guideline_selection_context_contains_label")
                pending.append(child)
        elif isinstance(item, list):
            pending.extend(item)
    return context


def _candidate(value: object) -> dict[str, str]:
    if not isinstance(value, Mapping) or set(value) != _CANDIDATE_KEYS:
        raise ValueError("guideline_selection_candidate_shape_invalid")
    candidate = dict(value)
    identifier = candidate["guideline_id"]
    if not isinstance(identifier, str) or _IDENTIFIER.fullmatch(identifier) is None:
        raise ValueError("guideline_selection_candidate_id_invalid")
    for field, maximum in (("condition", 1200), ("guideline", 1200),
            ("invalidation_conditions", 1200)):
        _text(candidate[field], field=field, maximum=maximum)
    body = {key: candidate[key] for key in (
        "guideline_id", "condition", "guideline", "invalidation_conditions")}
    expected = digest(body)
    if (candidate["guideline_digest"] != expected
            or not isinstance(candidate["candidate_record_digest"], str)
            or _SHA256.fullmatch(candidate["candidate_record_digest"]) is None):
        raise ValueError("guideline_selection_candidate_digest_invalid")
    return {key: candidate[key] for key in sorted(_CANDIDATE_KEYS)}


def candidate_bank_digest(candidates: list[Mapping[str, Any]]) -> str:
    """Digest the canonical complete offered bank, without authenticating origin."""
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 24:
        raise ValueError("guideline_selection_candidate_count_invalid")
    normalized = [_candidate(row) for row in candidates]
    normalized.sort(key=lambda row: row["guideline_id"])
    ids = [row["guideline_id"] for row in normalized]
    if len(set(ids)) != len(ids):
        raise ValueError("guideline_selection_candidate_ids_duplicate")
    return digest(normalized)


def build_request(*, selector_call_id: str, task_digest: str,
        input_digest: str, bank_digest: str, current_context: Mapping[str, Any],
        candidates: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Build a canonical answer-free request from a frozen candidate bank."""
    if not isinstance(selector_call_id, str) or _IDENTIFIER.fullmatch(
            selector_call_id) is None:
        raise ValueError("guideline_selection_call_id_invalid")
    _sha(task_digest, field="task_digest")
    _sha(input_digest, field="input_digest")
    _sha(bank_digest, field="bank_digest")
    context = _context(current_context)
    if not isinstance(candidates, list) or not 1 <= len(candidates) <= 24:
        raise ValueError("guideline_selection_candidate_count_invalid")
    normalized = [_candidate(row) for row in candidates]
    normalized.sort(key=lambda row: row["guideline_id"])
    ids = [row["guideline_id"] for row in normalized]
    if len(set(ids)) != len(ids):
        raise ValueError("guideline_selection_candidate_ids_duplicate")
    if bank_digest != candidate_bank_digest(normalized):
        raise ValueError("guideline_selection_bank_digest_mismatch")
    body = {
        "schema_version": REQUEST_SCHEMA,
        "status": "answer_free_guideline_selection_request_frozen",
        "selector_call_id": selector_call_id,
        "task_digest": task_digest,
        "input_digest": input_digest,
        "bank_digest": bank_digest,
        "current_context": context,
        "current_context_digest": digest(context),
        "candidate_guidelines": normalized,
        "candidate_ids": ids,
        "answer_values_included": False,
        "answer_keys_included": False,
        "applicability_labels_included": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    if len(_json_bytes(body)) > 24_000:
        raise ValueError("guideline_selection_request_over_limit")
    return {**body, "request_digest": digest(body)}


def verify_request(request: Mapping[str, Any]) -> dict[str, Any]:
    """Revalidate request integrity and its exact offered candidate set."""
    expected = {
        "schema_version", "status", "selector_call_id", "task_digest",
        "input_digest", "bank_digest", "current_context",
        "current_context_digest", "candidate_guidelines", "candidate_ids",
        "answer_values_included", "answer_keys_included",
        "applicability_labels_included", "candidate_authority",
        "resident_integration", "request_digest",
    }
    if not isinstance(request, Mapping) or set(request) != expected:
        raise ValueError("guideline_selection_request_shape_invalid")
    body = dict(request)
    recorded = body.pop("request_digest")
    if (recorded != digest(body)
            or request.get("schema_version") != REQUEST_SCHEMA
            or request.get("status") != "answer_free_guideline_selection_request_frozen"
            or request.get("answer_values_included") is not False
            or request.get("answer_keys_included") is not False
            or request.get("applicability_labels_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False):
        raise ValueError("guideline_selection_request_binding_invalid")
    context = _context(request.get("current_context"))
    if request.get("current_context_digest") != digest(context):
        raise ValueError("guideline_selection_context_digest_invalid")
    _sha(request.get("task_digest"), field="task_digest")
    _sha(request.get("input_digest"), field="input_digest")
    _sha(request.get("bank_digest"), field="bank_digest")
    if not isinstance(request.get("selector_call_id"), str) or _IDENTIFIER.fullmatch(
            request["selector_call_id"]) is None:
        raise ValueError("guideline_selection_call_id_invalid")
    rows = request.get("candidate_guidelines")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 24:
        raise ValueError("guideline_selection_candidate_count_invalid")
    candidates = [_candidate(row) for row in rows]
    ids = [row["guideline_id"] for row in candidates]
    if (len(set(ids)) != len(ids) or ids != sorted(ids)
            or request.get("candidate_ids") != ids
            or request.get("bank_digest") != candidate_bank_digest(candidates)
            or len(_json_bytes(request)) > 24_000):
        raise ValueError("guideline_selection_candidate_binding_invalid")
    return dict(request)


def render_selector_prompt(request: Mapping[str, Any]) -> bytes:
    """Render only current context and offered guideline text for the selector."""
    verified = verify_request(request)
    visible_candidates = [{
        "guideline_id": row["guideline_id"],
        "condition": row["condition"],
        "guideline": row["guideline"],
        "invalidation_conditions": row["invalidation_conditions"],
    } for row in verified["candidate_guidelines"]]
    visible = {
        "current_context": verified["current_context"],
        "candidate_guidelines": visible_candidates,
    }
    return (SELECTOR_INSTRUCTION + "\n\n"
        + _json_bytes(visible).decode("utf-8")).encode("utf-8")


def freeze_call_roster(requests: list[Mapping[str, Any]], *,
        applicability_reference_digest: str) -> dict[str, Any]:
    """Freeze calls and the independent applicability reference before inference."""
    if not isinstance(requests, list) or not requests:
        raise ValueError("guideline_selection_roster_empty")
    _sha(applicability_reference_digest, field="applicability_reference_digest")
    verified = [verify_request(request) for request in requests]
    call_ids = [request["selector_call_id"] for request in verified]
    input_digests = [request["input_digest"] for request in verified]
    bank_digests = {request["bank_digest"] for request in verified}
    if (len(set(call_ids)) != len(call_ids)
            or len(set(input_digests)) != len(input_digests)
            or len(bank_digests) != 1):
        raise ValueError("guideline_selection_roster_binding_invalid")
    ordered = sorted(verified, key=lambda request: request["selector_call_id"])
    calls = []
    for request in ordered:
        prompt = render_selector_prompt(request)
        calls.append({
            "selector_call_id": request["selector_call_id"],
            "request_digest": request["request_digest"],
            "selector_prompt_digest": "sha256:" + hashlib.sha256(
                prompt).hexdigest(),
            "selector_prompt_utf8_bytes": len(prompt),
            "task_digest": request["task_digest"],
            "input_digest": request["input_digest"],
            "bank_digest": request["bank_digest"],
            "current_context_digest": request["current_context_digest"],
            "candidate_ids": request["candidate_ids"],
            "candidate_guideline_digests": [row["guideline_digest"]
                for row in request["candidate_guidelines"]],
            "candidate_record_digests": [row["candidate_record_digest"]
                for row in request["candidate_guidelines"]],
        })
    body = {
        "schema_version": "sentientos.experience_induction_guideline_selection_roster:v4",
        "status": "answer_free_selector_call_roster_frozen_before_inference",
        "bank_digest": next(iter(bank_digests)),
        "applicability_reference_digest": applicability_reference_digest,
        "selector_instruction_digest": digest(SELECTOR_INSTRUCTION),
        "selector_output_schema_digest": digest(OUTPUT_JSON_SCHEMA),
        "planned_call_count": len(calls),
        "calls": calls,
        "answer_values_included": False,
        "answer_keys_included": False,
        "inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    if len(_json_bytes(body)) > 128_000:
        raise ValueError("guideline_selection_roster_over_limit")
    return {**body, "roster_digest": digest(body)}


def verify_output(raw_output: str, request: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Accept only unique IDs from this exact request, including abstention."""
    verified_request = verify_request(request)
    if not isinstance(raw_output, str) or len(raw_output.encode("utf-8")) > 8000:
        raise ValueError("guideline_selection_output_invalid")
    try:
        output = strict_json_loads(raw_output)
    except (UnicodeError, ValueError):
        raise ValueError("guideline_selection_output_json_invalid") from None
    if (not isinstance(output, dict)
            or set(output) != {"selected_guideline_ids"}
            or not isinstance(output["selected_guideline_ids"], list)
            or len(output["selected_guideline_ids"]) > len(
                verified_request["candidate_ids"])):
        raise ValueError("guideline_selection_output_shape_invalid")
    selected = output["selected_guideline_ids"]
    offered = set(verified_request["candidate_ids"])
    if (any(not isinstance(identifier, str)
            or _IDENTIFIER.fullmatch(identifier) is None
            or identifier not in offered for identifier in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("guideline_selection_output_ids_invalid")
    guideline_digest_by_id = {row["guideline_id"]: row["guideline_digest"]
        for row in verified_request["candidate_guidelines"]}
    result = {
        "schema_version": OUTPUT_SCHEMA,
        "status": "selector_ids_verified_non_authoritative",
        "request_digest": verified_request["request_digest"],
        "output_digest": "sha256:" + hashlib.sha256(
            raw_output.encode("utf-8")).hexdigest(),
        "selected_guideline_ids": selected,
        "selected_guideline_digests": [guideline_digest_by_id[identifier]
            for identifier in selected],
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**result, "selection_digest": digest(result)}
