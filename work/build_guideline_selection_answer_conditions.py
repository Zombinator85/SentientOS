"""Render matched all-guidelines, selected-guidelines, and no-guideline prompts.

The caller supplies the already-frozen common task evidence and answer
contract. This builder changes only the guideline-list payload, omits opaque
IDs from model-visible text, and does not invoke a model or tokenizer.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from work.experience_induction_guideline_selection import (
    verify_output,
    verify_request,
)
from work.negative_guidance_intervention import digest
from work.score_experience_induction_guideline_selection import (
    verify_frozen_selection_protocol,
)


CONDITIONS = ("no_guidelines", "all_guidelines", "selected_guidelines")
_MAX_COMMON_BYTES = 1_000_000
_GUIDELINE_INTRO = (
    "CONDITIONAL EXPERIENCE GUIDELINES\n"
    "These are unverified proposals. Apply a guideline only when its stated "
    "condition is supported by the current task context and evidence. Ignore "
    "it when the condition is absent, contradicted, or uncertain. Verify any "
    "proposed action against the current task evidence.\n")


def _raw_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _guideline_payload(rows: list[Mapping[str, Any]]) -> bytes:
    visible = [{
        "condition": row["condition"],
        "guideline": row["guideline"],
        "invalidation_conditions": row["invalidation_conditions"],
    } for row in rows]
    return json.dumps({"guidelines": visible}, ensure_ascii=False,
        sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def build_matched_conditions(*, requests: list[Mapping[str, Any]],
        roster: Mapping[str, Any], applicability_reference: Mapping[str, Any],
        request: Mapping[str, Any], raw_selector_output: str, common_prefix: bytes,
        common_suffix: bytes,
        neutral_padding_by_condition: Mapping[str, bytes] | None = None
        ) -> tuple[dict[str, bytes], dict[str, Any]]:
    """Build three prompts whose only treatment difference is guideline list."""
    protocol = verify_frozen_selection_protocol(requests=requests,
        roster=roster, reference=applicability_reference)
    verified_request = verify_request(request)
    matching_requests = [verify_request(row) for row in requests
        if isinstance(row, Mapping)
        and row.get("selector_call_id") == verified_request["selector_call_id"]]
    if (len(matching_requests) != 1
            or matching_requests[0] != verified_request):
        raise ValueError("guideline_selection_request_not_in_frozen_roster")
    selection = verify_output(raw_selector_output, verified_request)
    if (not isinstance(common_prefix, bytes) or not isinstance(common_suffix, bytes)
            or len(common_prefix) + len(common_suffix) > _MAX_COMMON_BYTES):
        raise ValueError("guideline_selection_common_prompt_invalid")
    padding = (dict(neutral_padding_by_condition)
        if neutral_padding_by_condition is not None else
        {condition: b"" for condition in CONDITIONS})
    if (set(padding) != set(CONDITIONS)
            or any(not isinstance(value, bytes) or len(value) > _MAX_COMMON_BYTES
                for value in padding.values())):
        raise ValueError("guideline_selection_neutral_padding_invalid")

    candidates = verified_request["candidate_guidelines"]
    selected_ids = set(selection["selected_guideline_ids"])
    selected_rows = [row for row in candidates
        if row["guideline_id"] in selected_ids]
    condition_rows = {
        "no_guidelines": [],
        "all_guidelines": candidates,
        "selected_guidelines": selected_rows,
    }
    prompts: dict[str, bytes] = {}
    rendered_ids: dict[str, list[str]] = {}
    payload_digests: dict[str, str] = {}
    prompt_digests: dict[str, str] = {}
    for condition in CONDITIONS:
        payload = _guideline_payload(condition_rows[condition])
        prompt = (common_prefix + b"\n\n" + _GUIDELINE_INTRO.encode("utf-8")
            + payload + b"\n\n" + common_suffix + padding[condition])
        prompts[condition] = prompt
        rendered_ids[condition] = [row["guideline_id"]
            for row in condition_rows[condition]]
        payload_digests[condition] = _raw_digest(payload)
        prompt_digests[condition] = _raw_digest(prompt)

    body = {
        "schema_version": "sentientos.guideline_selection_answer_conditions:v1",
        "status": "matched_guideline_conditions_rendered_without_inference",
        "selector_request_digest": verified_request["request_digest"],
        "selector_output_digest": selection["output_digest"],
        "selector_selection_digest": selection["selection_digest"],
        "roster_digest": protocol["roster_digest"],
        "applicability_reference_digest": protocol["reference_digest"],
        "bank_digest": verified_request["bank_digest"],
        "common_prefix_digest": _raw_digest(common_prefix),
        "common_suffix_digest": _raw_digest(common_suffix),
        "neutral_padding_by_condition": {
            condition: {"byte_length": len(padding[condition]),
                "sha256": _raw_digest(padding[condition])}
            for condition in CONDITIONS},
        "condition_order": list(CONDITIONS),
        "guideline_ids_by_condition": rendered_ids,
        "guideline_payload_digests": payload_digests,
        "prompt_digests": prompt_digests,
        "candidate_authority": False,
        "resident_integration": False,
        "model_inference_performed": False,
        "answer_keys_opened": False,
        "target_outcomes_opened": False,
    }
    return prompts, {**body, "conditions_digest": digest(body)}


def verify_matched_conditions(*, prompts: Mapping[str, bytes],
        receipt: Mapping[str, Any], requests: list[Mapping[str, Any]],
        roster: Mapping[str, Any], applicability_reference: Mapping[str, Any],
        request: Mapping[str, Any], raw_selector_output: str, common_prefix: bytes,
        common_suffix: bytes,
        neutral_padding_by_condition: Mapping[str, bytes] | None = None
        ) -> dict[str, Any]:
    """Re-render and verify all prompt bytes and treatment bindings."""
    expected_prompts, expected_receipt = build_matched_conditions(
        requests=requests, roster=roster,
        applicability_reference=applicability_reference, request=request,
        raw_selector_output=raw_selector_output,
        common_prefix=common_prefix, common_suffix=common_suffix,
        neutral_padding_by_condition=neutral_padding_by_condition)
    if (not isinstance(prompts, Mapping)
            or set(prompts) != set(CONDITIONS)
            or any(not isinstance(prompts[name], bytes)
                or prompts[name] != expected_prompts[name]
                for name in CONDITIONS)
            or not isinstance(receipt, Mapping)
            or dict(receipt) != expected_receipt):
        raise ValueError("guideline_selection_condition_binding_invalid")
    return {
        "schema_version":
            "sentientos.guideline_selection_answer_conditions_verification:v1",
        "status": "matched_guideline_condition_prompts_reverified",
        "conditions_digest": expected_receipt["conditions_digest"],
        "roster_digest": expected_receipt["roster_digest"],
        "applicability_reference_digest": expected_receipt[
            "applicability_reference_digest"],
        "prompt_digests": expected_receipt["prompt_digests"],
        "condition_count": len(CONDITIONS),
        "answer_keys_opened": False,
        "target_outcomes_opened": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
