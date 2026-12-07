"""Verify answer-free v3-to-v4 contrastive packet artifact bindings.

This validates file integrity and cross-artifact references only. It does not
independently authenticate the claims in the prior source audit, rescore source
examples, establish transfer applicability, or validate a model-generated
candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from work.contrastive_candidate_induction import (
    _INSTRUCTIONS_BY_PACKET_SCHEMA,
    _MAX_CASES,
    _PACKET_SCHEMA_V6,
    _PACKET_SCHEMA_V7,
    _PACKET_SCHEMA_V8,
    _PACKET_SCHEMA_V9,
    _PACKET_SCHEMA_V5,
    _FAILURE_OUTCOMES,
    _UNCLASSIFIED_OUTCOMES,
    _SUCCESS_OUTCOMES,
    _normalize_case,
    digest,
)
from work.registered_task_family_context import (
    verify_registered_task_family_experience_context,
    verify_registered_task_family_source_probe_experience_context,
    verify_variable_mapping_source_experience_context,
    verify_registered_task_family_context,
)


def _read_json(path: Path) -> dict[str, Any]:
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected_json_object:{path.name}")
    return value


def _semantic_digest(value: dict[str, Any], field: str) -> str:
    semantic = dict(value)
    recorded = semantic.pop(field, None)
    actual = digest(semantic)
    if recorded != actual:
        raise ValueError(f"{field}_mismatch")
    return actual


def _verify_packet(packet: dict[str, Any], expected_schema: str) -> None:
    if packet.get("schema_version") != expected_schema:
        raise ValueError("packet_schema_mismatch")
    expected_fields = {
        "schema_version", "task_family_id", "source_cases",
        "source_cases_digest", "success_case_count", "failure_case_count",
        "source_verification_posture", "held_out_material_included",
        "answer_keys_included", "candidate_authority", "resident_integration",
        "token_budget_posture", "request_digest", "request_utf8_bytes",
        "request", "packet_digest",
    }
    if expected_schema == _PACKET_SCHEMA_V5:
        expected_fields.add("applicability_context")
    elif expected_schema in {_PACKET_SCHEMA_V6, _PACKET_SCHEMA_V7}:
        expected_fields.add("experience_context")
    elif expected_schema in {_PACKET_SCHEMA_V8, _PACKET_SCHEMA_V9}:
        expected_fields.add("experience_context")
    if set(packet) != expected_fields:
        raise ValueError("packet_fields_invalid")
    _semantic_digest(packet, "packet_digest")
    request = packet.get("request")
    if not isinstance(request, dict):
        raise ValueError("packet_request_invalid")
    source_packet_fields = (
        "schema_version", "task_family_id", "source_cases",
        "source_cases_digest", "success_case_count", "failure_case_count",
        "source_verification_posture", "held_out_material_included",
        "answer_keys_included", "candidate_authority", "resident_integration",
        "token_budget_posture",
    )
    source_packet = {key: packet[key] for key in source_packet_fields}
    if expected_schema == _PACKET_SCHEMA_V5:
        context = packet["applicability_context"]
        verify_registered_task_family_context(context,
            expected_task_family_id=packet["task_family_id"])
        source_packet["applicability_context"] = context
    elif expected_schema in {_PACKET_SCHEMA_V6, _PACKET_SCHEMA_V7}:
        context = packet["experience_context"]
        verify_registered_task_family_experience_context(context,
            expected_task_family_id=packet["task_family_id"])
        source_packet["experience_context"] = context
    elif expected_schema == _PACKET_SCHEMA_V8:
        context = packet["experience_context"]
        verify_registered_task_family_source_probe_experience_context(context,
            expected_task_family_id=packet["task_family_id"])
        source_packet["experience_context"] = context
    elif expected_schema == _PACKET_SCHEMA_V9:
        context = packet["experience_context"]
        verify_variable_mapping_source_experience_context(context,
            expected_task_family_id=packet["task_family_id"],
            source_cases=packet["source_cases"])
        source_packet["experience_context"] = context
    expected_request = {
        "instruction": _INSTRUCTIONS_BY_PACKET_SCHEMA[expected_schema],
        "source_packet": source_packet,
    }
    if request != expected_request:
        raise ValueError("packet_request_binding_mismatch")
    if packet.get("request_digest") != digest(request):
        raise ValueError("packet_request_digest_mismatch")
    encoded = json.dumps(request, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    if packet.get("request_utf8_bytes") != len(encoded):
        raise ValueError("packet_request_size_mismatch")
    cases = packet.get("source_cases")
    if not isinstance(cases, list) or packet.get("source_cases_digest") != digest(cases):
        raise ValueError("packet_source_cases_digest_mismatch")
    if expected_schema in {_PACKET_SCHEMA_V6, _PACKET_SCHEMA_V7,
            _PACKET_SCHEMA_V8, _PACKET_SCHEMA_V9}:
        rows = [_normalize_case(row) for row in cases]
        if (not 2 <= len(rows) <= _MAX_CASES
                or rows != sorted(rows, key=lambda row: (
                    row["record_id"], row["evidence_digest"]))
                or (expected_schema not in {_PACKET_SCHEMA_V7,
                        _PACKET_SCHEMA_V8, _PACKET_SCHEMA_V9}
                    and any(row["outcome"] in _UNCLASSIFIED_OUTCOMES
                        for row in rows))
                or len({(row["record_id"], row["evidence_digest"])
                    for row in rows}) != len(rows)
                or sum(row["outcome"] in _SUCCESS_OUTCOMES for row in rows)
                    != packet.get("success_case_count")
                or sum(row["outcome"] in _FAILURE_OUTCOMES for row in rows)
                    != packet.get("failure_case_count")):
            raise ValueError("experience_packet_cases_invalid")
        context = packet["experience_context"]
        if expected_schema == _PACKET_SCHEMA_V9:
            ranges_by_task = {item["source_task_digest"]:
                item["source_probe_input_range"]
                for item in context["source_tasks"]}
        else:
            ranges = (context["source_stage_scored_probe_ranges"]
                + context["transfer_stage_scored_probe_ranges"]
                if expected_schema == _PACKET_SCHEMA_V8 else
                context["historical_probe_input_ranges"])
        allowed_conditions = set(context["history_conditions_included"])
        for row in rows:
            case_context = json.loads(row["context_summary"])
            response = json.loads(row["observed_response_summary"])
            probe_input = case_context.get("probe_input")
            if (case_context.get("task_family_id") != packet["task_family_id"]
                    or case_context.get("source_task_digest") !=
                        row["source_task_digest"]
                    or case_context.get("source_condition_id") not in
                        allowed_conditions
                    or type(probe_input) is not int
                    or (expected_schema == _PACKET_SCHEMA_V9 and
                        (row["source_task_digest"] not in ranges_by_task or
                            not ranges_by_task[row["source_task_digest"]][0]
                                <= probe_input <=
                                ranges_by_task[row["source_task_digest"]][1]))
                    or (expected_schema != _PACKET_SCHEMA_V9 and not any(
                        type(bounds) is list and len(bounds) == 2
                        and bounds[0] <= probe_input <= bounds[1]
                        for bounds in ranges))
                    or response.get("independent_evaluator_outcome") !=
                        row["outcome"]):
                raise ValueError("experience_packet_case_context_invalid")
    if (packet.get("held_out_material_included") is not False
            or packet.get("answer_keys_included") is not False
            or packet.get("candidate_authority") is not False
            or packet.get("resident_integration") is not False):
        raise ValueError("packet_boundary_flag_invalid")


def verify_rebinding(*, prior_packet_path: Path, prior_audit_path: Path,
        original_audit_path: Path,
        packet_path: Path, rebinding_path: Path, prompt_path: Path,
        token_audit_path: Path) -> dict[str, Any]:
    prior_packet = _read_json(prior_packet_path)
    prior_audit = _read_json(prior_audit_path)
    original_audit = _read_json(original_audit_path)
    packet = _read_json(packet_path)
    rebinding = _read_json(rebinding_path)
    token_audit = _read_json(token_audit_path)

    _verify_packet(prior_packet,
        "sentientos.contrastive_candidate_induction_packet:v3")
    _verify_packet(packet,
        "sentientos.contrastive_candidate_induction_packet:v4")
    if prior_packet.get("source_cases") != packet.get("source_cases"):
        raise ValueError("source_cases_changed")
    if prior_packet.get("source_cases_digest") != packet.get("source_cases_digest"):
        raise ValueError("source_cases_digest_changed")

    original_audit_digest = _semantic_digest(original_audit, "audit_digest")
    original_checks = original_audit.get("checks")
    if (original_audit.get("schema_version") !=
            "sentientos.contrastive_candidate_source_audit:v1"
            or not isinstance(original_checks, dict) or not original_checks
            or any(value is not True for value in original_checks.values())
            or original_audit.get("packet_digest") != prior_packet.get("packet_digest")
            or original_audit.get("held_out_material_opened") is not False
            or original_audit.get("answer_values_included") is not False
            or original_audit.get("raw_model_output_included") is not False
            or original_audit.get("model_inference_performed") is not False):
        raise ValueError("original_source_audit_binding_invalid")

    prior_audit_digest = _semantic_digest(prior_audit, "audit_digest")
    checks = prior_audit.get("checks")
    if (prior_audit.get("schema_version") !=
            "sentientos.contrastive_candidate_source_audit:v2"
            or not isinstance(checks, dict) or not checks
            or any(value is not True for value in checks.values())
            or prior_audit.get("packet_digest") != prior_packet.get("packet_digest")
            or prior_audit.get("prior_audit_digest") != original_audit_digest
            or prior_audit.get("packet_case_count") != len(prior_packet["source_cases"])
            or prior_audit.get("held_out_material_opened") is not False
            or prior_audit.get("answer_values_included") is not False
            or prior_audit.get("model_inference_performed") is not False):
        raise ValueError("prior_source_audit_binding_invalid")

    rebinding_digest = _semantic_digest(rebinding, "rebinding_digest")
    expected_bindings = {
        "schema_version": "sentientos.contrastive_candidate_source_audit_rebinding:v1",
        "prior_packet_digest": prior_packet["packet_digest"],
        "prior_source_audit_digest": prior_audit_digest,
        "new_packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "source_case_count": len(packet["source_cases"]),
        "prior_audit_checks_passed": len(checks),
        "bindings_verified": {
            "prior_packet_digest_recomputes": True,
            "prior_audit_digest_recomputes": True,
            "prior_audit_binds_prior_packet": True,
            "source_cases_digest_unchanged": True,
            "new_packet_uses_v4_instruction": True,
        },
        "answer_keys_included": False,
        "answer_values_included": False,
        "held_out_material_included": False,
        "model_inference_performed": False,
    }
    if {key: value for key, value in rebinding.items()
            if key != "rebinding_digest"} != expected_bindings:
        raise ValueError("rebinding_receipt_fields_mismatch")

    prompt_bytes = prompt_path.read_bytes()
    prompt_digest = "sha256:" + hashlib.sha256(prompt_bytes).hexdigest()
    _semantic_digest(token_audit, "audit_digest")
    if (token_audit.get("schema_version") !=
            "sentientos.contrastive_candidate_prompt_token_audit:v2"
            or token_audit.get("packet_digest") != packet.get("packet_digest")
            or token_audit.get("request_digest") != packet.get("request_digest")
            or token_audit.get("request_utf8_bytes") != packet.get("request_utf8_bytes")
            or token_audit.get("prompt_digest") != prompt_digest
            or token_audit.get("prompt_utf8_bytes") != len(prompt_bytes)
            or token_audit.get("answer_keys_included") is not False
            or token_audit.get("held_out_material_included") is not False
            or token_audit.get("inference_performed") is not False
            or type(token_audit.get("token_count")) is not int
            or type(token_audit.get("model_context_tokens")) is not int
            or token_audit["token_count"] > token_audit["model_context_tokens"]):
        raise ValueError("token_audit_binding_invalid")

    return {
        "status": "artifact_bindings_verified",
        "prior_packet_digest": prior_packet["packet_digest"],
        "prior_audit_digest": prior_audit_digest,
        "original_audit_digest": original_audit_digest,
        "v4_packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "source_case_count": len(packet["source_cases"]),
        "rebinding_digest": rebinding_digest,
        "prompt_digest": prompt_digest,
        "token_count": token_audit["token_count"],
        "model_context_tokens": token_audit["model_context_tokens"],
        "claim_authentication": "not_performed",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-packet", type=Path, required=True)
    parser.add_argument("--prior-audit", type=Path, required=True)
    parser.add_argument("--original-audit", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--rebinding", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--token-audit", type=Path, required=True)
    args = parser.parse_args()
    result = verify_rebinding(
        prior_packet_path=args.prior_packet,
        prior_audit_path=args.prior_audit,
        original_audit_path=args.original_audit,
        packet_path=args.packet,
        rebinding_path=args.rebinding,
        prompt_path=args.prompt,
        token_audit_path=args.token_audit,
    )
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
