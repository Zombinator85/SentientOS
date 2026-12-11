"""Create a private, non-authoritative answer candidate from verified support.

The module makes four stages explicit: evidence admission, rule induction,
applicability checking, and answer computation. It reads only the public held-
out request and never opens the scoring key. The output stays in private
experimental custody and cannot enter resident cognition by this mechanism.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

_PUBLIC_REQUEST_COMMON_FIELDS = frozenset({
    "schema_version", "task_descriptor", "target_support_examples",
    "target_probes_included", "answer_keys_included", "candidate_authority",
    "resident_integration",
})
_PUBLIC_DESCRIPTOR_REQUIRED_FIELDS = frozenset({
    "task_digest", "task_digest_posture", "question", "answer_format",
    "probe_inputs", "probe_count", "task_family_id", "family_posture",
    "requires_task_family_history",
})
_PUBLIC_DESCRIPTOR_OPTIONAL_FIELDS = frozenset({
    "history_task_family_ids", "history_prompt_identity_policy",
    "response_schema_version",
})
_AFFINE_PLAN_FIELDS = frozenset({
    "schema_version", "family_contract_version", "task_digest",
    "source_packet_digest", "source_verification_audit_digest",
    "source_task_count", "source_task_bindings",
    "source_probe_count", "source_target_probe_overlap_count",
    "prior_target_block_count", "prior_target_probe_count",
    "prior_target_probe_set_digest", "prior_target_probe_overlap_count",
    "prior_target_bindings", "source_support_probe_overlap_count",
    "target_probe_count", "target_probe_set_digest",
    "target_support_example_count", "target_support_example_digest",
    "support_target_probe_overlap_count", "answer_function_identifiability",
    "target_public_request_file_sha256", "private_key_file_sha256",
    "private_task_request_digest", "target_keys_separate_from_request",
    "target_request_exposed_to_candidate_induction", "inference_performed",
    "candidate_authority", "heldout_evaluation_performed", "plan_digest",
})
_MODULAR_PLAN_FIELDS = frozenset({
    "schema_version", "task_digest", "task_family_id", "target_probe_count",
    "target_support_example_count", "target_support_example_digest",
    "target_public_request_file_sha256", "private_key_file_sha256",
    "target_keys_separate_from_request",
    "target_request_exposed_to_candidate_induction",
    "source_target_probe_overlap_count", "support_target_probe_overlap_count",
    "inference_performed", "heldout_evaluation_performed",
    "candidate_authority", "resident_integration", "plan_digest",
})
_CANDIDATE_FIELDS = frozenset({
    "schema_version", "status", "target_request_digest", "target_task_digest",
    "descriptive_evidence", "applicability", "prescriptive_rule",
    "computed_answers", "computed_answer_digest", "candidate_authority",
    "resident_integration", "candidate_digest",
})


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("support_rule_candidate_input_invalid")
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("support_rule_candidate_duplicate_json_key")
            result[key] = item
        return result
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("support_rule_candidate_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("support_rule_candidate_json_invalid")
    return value


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("support_rule_candidate_custody_invalid")
    path = path.resolve(strict=True)
    if not path.is_dir() or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("support_rule_candidate_custody_invalid")
    return path


def _load_bound_request(heldout_root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    plan = _read(heldout_root / "heldout-plan.json")
    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    request_path = heldout_root / "target-request" / "target-request.json"
    request = _read(request_path)
    support = request.get("target_support_examples")
    descriptor = request.get("task_descriptor", {})
    family = descriptor.get("task_family_id") if isinstance(descriptor, dict) else None
    probe_inputs = descriptor.get("probe_inputs") if isinstance(
        descriptor, dict) else None
    probe_set_digest = (_digest(sorted(probe_inputs))
        if isinstance(probe_inputs, list)
        and all(type(value) is int for value in probe_inputs) else None)
    if family == "integer_affine_prediction":
        expected_plan_fields = _AFFINE_PLAN_FIELDS
        expected_plan_schema = "sentientos.experience_induction_heldout_plan:v1"
    elif family == "integer_modular_residue_classification":
        expected_plan_fields = _MODULAR_PLAN_FIELDS
        expected_plan_schema = "sentientos.modular_residue_rule_fixture_plan:v1"
    else:
        expected_plan_fields = frozenset()
        expected_plan_schema = None
    if (set(plan) != expected_plan_fields
            or plan.get("schema_version") != expected_plan_schema
            or plan_digest != _digest(plan_body)
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or plan.get("task_digest") != descriptor.get("task_digest")
            or plan.get("target_probe_count") != 12
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("target_request_exposed_to_candidate_induction") is not False
            or (family == "integer_affine_prediction"
                and (plan.get("family_contract_version") not in {4, 5}
                    or plan.get("target_probe_set_digest")
                        != probe_set_digest
                    or plan.get("answer_function_identifiability")
                        != "two_distinct_affine_support_pairs"))
            or (family == "integer_modular_residue_classification"
                and (plan.get("task_family_id") != family
                    or plan.get("resident_integration") is not False))
            or type(plan.get("source_target_probe_overlap_count")) is not int
            or plan.get("source_target_probe_overlap_count") != 0
            or type(plan.get("support_target_probe_overlap_count")) is not int
            or plan.get("support_target_probe_overlap_count") != 0
            or (family == "integer_affine_prediction"
                and (type(plan.get("prior_target_probe_overlap_count")) is not int
                    or plan.get("prior_target_probe_overlap_count") != 0
                    or type(plan.get("source_support_probe_overlap_count")) is not int
                    or plan.get("source_support_probe_overlap_count") != 0))
            or plan.get("inference_performed") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("candidate_authority") is not False
            or not isinstance(support, list) or len(support) < 2
            or plan.get("target_support_example_count") != len(support)
            or plan.get("target_support_example_digest") != _digest(support)
            or request.get("answer_keys_included") is not False):
        raise ValueError("support_rule_candidate_heldout_plan_binding_invalid")
    return plan, request


def _validated_request(request: dict[str, Any]
        ) -> tuple[str, str, list[int], list[dict[str, Any]], str]:
    descriptor = request.get("task_descriptor")
    support = request.get("target_support_examples")
    family = descriptor.get("task_family_id") if isinstance(descriptor, dict) else None
    request_fields = set(request)
    descriptor_fields = set(descriptor) if isinstance(descriptor, dict) else set()
    if family == "integer_affine_prediction":
        allowed_request_field_sets = (
            _PUBLIC_REQUEST_COMMON_FIELDS,
            _PUBLIC_REQUEST_COMMON_FIELDS | {"request_digest"})
        expected_request_schema = (
            "sentientos.experience_induction_heldout_request:v1")
    elif family == "integer_modular_residue_classification":
        modular_fields = _PUBLIC_REQUEST_COMMON_FIELDS | {
            "model_inference_performed"}
        allowed_request_field_sets = (modular_fields,
            modular_fields | {"request_digest"})
        expected_request_schema = (
            "sentientos.modular_residue_rule_fixture_request:v1")
    else:
        allowed_request_field_sets = ()
        expected_request_schema = None
    if (request_fields not in allowed_request_field_sets
            or descriptor_fields - _PUBLIC_DESCRIPTOR_REQUIRED_FIELDS
                - _PUBLIC_DESCRIPTOR_OPTIONAL_FIELDS
            or not _PUBLIC_DESCRIPTOR_REQUIRED_FIELDS <= descriptor_fields
            or request.get("schema_version")
                != expected_request_schema
            or request.get("target_probes_included") is not True):
        raise ValueError("support_rule_candidate_public_request_schema_invalid")
    if (not isinstance(descriptor, dict)
            or family not in {"integer_affine_prediction",
                "integer_modular_residue_classification"}
            or descriptor.get("probe_count") != 12
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False
            or (family == "integer_modular_residue_classification"
                and request.get("model_inference_performed") is not False)
            or not isinstance(support, list) or len(support) < 2
            or (family == "integer_affine_prediction" and len(support) != 2)
            or (family == "integer_modular_residue_classification"
                and len(support) > 16)):
        raise ValueError("support_rule_candidate_scope_not_applicable")
    probes = descriptor.get("probe_inputs")
    if (not isinstance(probes, list) or len(probes) != 12
            or any(type(value) is not int for value in probes)
            or len(set(probes)) != len(probes)):
        raise ValueError("support_rule_candidate_probe_contract_invalid")
    for row in support:
        if (not isinstance(row, dict)
                or set(row) != {"probe_input", "observed_answer", "evaluator_correct"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row.get("evaluator_correct") is not True):
            raise ValueError("support_rule_candidate_evidence_not_admissible")
        if (family == "integer_modular_residue_classification"
                and (not 0 <= row["probe_input"] <= 1_000_000
                    or not 0 <= row["observed_answer"] <= 31)):
            raise ValueError("support_rule_candidate_modular_evidence_out_of_range")
    if (family == "integer_modular_residue_classification"
            and any(not 0 <= value <= 1_000_000 for value in probes)):
        raise ValueError("support_rule_candidate_modular_probe_out_of_range")
    support_inputs = [row["probe_input"] for row in support]
    if (len(set(support_inputs)) != len(support_inputs)
            or set(probes).intersection(support_inputs)):
        raise ValueError("support_rule_candidate_support_probe_overlap")
    request_digest = _digest({key: value for key, value in request.items()
        if key != "request_digest"})
    if (descriptor.get("task_digest") is None
            or request.get("request_digest") not in (None, request_digest)):
        raise ValueError("support_rule_candidate_request_digest_invalid")
    return descriptor["task_digest"], family, probes, support, request_digest


def _validate_rule_support(family: str,
        support: list[dict[str, Any]]) -> None:
    if (family not in {"integer_affine_prediction",
            "integer_modular_residue_classification"}
            or not isinstance(support, list) or len(support) < 2
            or any(not isinstance(row, dict)
                or set(row) != {"probe_input", "observed_answer",
                    "evaluator_correct"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row.get("evaluator_correct") is not True
                for row in support)
            or len({row["probe_input"] for row in support}) != len(support)):
        raise ValueError("support_rule_candidate_evidence_not_admissible")
    if family == "integer_affine_prediction" and len(support) != 2:
        raise ValueError("support_rule_candidate_affine_support_count_invalid")
    if family == "integer_modular_residue_classification" and (
            len(support) > 16 or any(not 0 <= row["probe_input"] <= 1_000_000
                or not 0 <= row["observed_answer"] <= 31 for row in support)):
        raise ValueError("support_rule_candidate_modular_evidence_out_of_range")


def induce_prescriptive_rule(family: str,
        support: list[dict[str, Any]]) -> dict[str, Any]:
    """Fit a rule from admitted support rows, without access to target probes."""
    _validate_rule_support(family, support)
    if family == "integer_affine_prediction":
        (x1, y1), (x2, y2) = ((row["probe_input"], row["observed_answer"])
            for row in support)
        dx, dy = x2 - x1, y2 - y1
        if dy % dx:
            raise ValueError("support_rule_candidate_integer_slope_unidentified")
        multiplier = dy // dx
        offset = y1 - multiplier * x1
        if any(multiplier * row["probe_input"] + offset
                != row["observed_answer"] for row in support):
            raise ValueError("support_rule_candidate_support_verification_failed")
        return {"hypothesis_class": "integer_affine",
            "multiplier": multiplier, "offset": offset,
            "verified_on_all_support_rows": True}
    matching_moduli = [modulus for modulus in range(2, 33)
        if all(row["observed_answer"] == row["probe_input"] % modulus
            for row in support)]
    if len(matching_moduli) != 1:
        raise ValueError("support_rule_candidate_modulus_not_uniquely_identified")
    return {"hypothesis_class": "integer_modular_residue",
        "modulus": matching_moduli[0], "verified_on_all_support_rows": True}


def apply_prescriptive_rule(family: str, rule: dict[str, Any],
        support: list[dict[str, Any]], probes: list[int]) -> list[int]:
    """Apply a support-verified rule to probes after induction is complete."""
    _validate_rule_support(family, support)
    if (not isinstance(probes, list) or not probes
            or any(type(probe) is not int for probe in probes)
            or len(set(probes)) != len(probes)
            or set(probes).intersection(
                row["probe_input"] for row in support)
            or not isinstance(rule, dict)
            or rule.get("verified_on_all_support_rows") is not True):
        raise ValueError("support_rule_candidate_application_inputs_invalid")
    if family == "integer_affine_prediction":
        if (set(rule) != {"hypothesis_class", "multiplier", "offset",
                    "verified_on_all_support_rows"}
                or rule.get("hypothesis_class") != "integer_affine"
                or type(rule.get("multiplier")) is not int
                or type(rule.get("offset")) is not int
                or any(rule["multiplier"] * row["probe_input"]
                    + rule["offset"] != row["observed_answer"]
                    for row in support)):
            raise ValueError("support_rule_candidate_application_rule_invalid")
        return [rule["multiplier"] * probe + rule["offset"]
            for probe in probes]
    if family == "integer_modular_residue_classification":
        matching_moduli = [modulus for modulus in range(2, 33)
            if all(row["observed_answer"] == row["probe_input"] % modulus
                for row in support)]
        if (set(rule) != {"hypothesis_class", "modulus",
                    "verified_on_all_support_rows"}
                or rule.get("hypothesis_class") != "integer_modular_residue"
                or type(rule.get("modulus")) is not int
                or len(matching_moduli) != 1
                or rule["modulus"] != matching_moduli[0]
                or any(not 0 <= probe <= 1_000_000 for probe in probes)):
            raise ValueError("support_rule_candidate_application_rule_invalid")
        return [probe % rule["modulus"] for probe in probes]
    raise ValueError("support_rule_candidate_application_family_invalid")


def derive_candidate(request: dict[str, Any]) -> dict[str, Any]:
    """Derive from support, then separately apply to the bound task probes."""
    task_digest, family, probes, support, request_digest = _validated_request(request)
    rule = induce_prescriptive_rule(family, support)
    answers = apply_prescriptive_rule(family, rule, support, probes)
    body = {
        "schema_version": "sentientos.verified_support_rule_application_candidate:v1",
        "status": "verified_support_rule_applied_to_target_probes",
        "target_request_digest": request_digest,
        "target_task_digest": task_digest,
        "descriptive_evidence": {
            "kind": "evaluator_verified_positive_examples",
            "support_example_count": len(support),
            "support_digest": _digest(support),
            "all_rows_verified": True,
        },
        "applicability": {
            "task_family_id": family,
            "task_digest": task_digest,
            "probe_count": len(probes),
            "supports_disjoint_from_probes": True,
            "status": "applicable_to_bound_task_only",
        },
        "prescriptive_rule": rule,
        "computed_answers": answers,
        "computed_answer_digest": _digest(answers),
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**body, "candidate_digest": _digest(body)}


def verify_candidate(candidate: dict[str, Any], request: dict[str, Any]) -> dict[str, Any]:
    """Recheck the evidence, applicability, rule, and every computed answer."""
    task_digest, family, probes, support, request_digest = _validated_request(request)
    body = dict(candidate)
    recorded = body.pop("candidate_digest", None)
    rule = candidate.get("prescriptive_rule")
    applicability = candidate.get("applicability")
    evidence = candidate.get("descriptive_evidence")
    answers = candidate.get("computed_answers")
    if (not isinstance(candidate, dict)
            or set(candidate) != _CANDIDATE_FIELDS
            or recorded != _digest(body)
            or candidate.get("schema_version")
                != "sentientos.verified_support_rule_application_candidate:v1"
            or candidate.get("status") != "verified_support_rule_applied_to_target_probes"
            or candidate.get("target_request_digest") != request_digest
            or candidate.get("target_task_digest") != task_digest
            or not isinstance(rule, dict) or not isinstance(applicability, dict)
            or not isinstance(evidence, dict)
            or set(evidence) != {"kind", "support_example_count", "support_digest",
                "all_rows_verified"}
            or set(applicability) != {"task_family_id", "task_digest",
                "probe_count", "supports_disjoint_from_probes", "status"}
            or candidate.get("candidate_authority") is not False
            or candidate.get("resident_integration") is not False
            or evidence.get("support_digest") != _digest(support)
            or evidence.get("support_example_count") != len(support)
            or evidence.get("all_rows_verified") is not True
            or applicability.get("task_digest") != task_digest
            or applicability.get("task_family_id") != family
            or applicability.get("probe_count") != len(probes)
            or applicability.get("supports_disjoint_from_probes") is not True
            or applicability.get("status") != "applicable_to_bound_task_only"
            or rule.get("verified_on_all_support_rows") is not True
            or not isinstance(answers, list) or len(answers) != len(probes)
            or any(type(value) is not int for value in answers)
            or candidate.get("computed_answer_digest") != _digest(answers)):
        raise ValueError("support_rule_candidate_verification_failed")
    try:
        recomputed = apply_prescriptive_rule(family, rule, support, probes)
    except ValueError as exc:
        raise ValueError("support_rule_candidate_verification_failed") from exc
    if answers != recomputed:
        raise ValueError("support_rule_candidate_verification_failed")
    return {"status": "support_rule_candidate_verified",
        "candidate_digest": recorded,
        "computed_answer_digest": candidate["computed_answer_digest"],
        "probe_count": len(probes), "answer_values_included": False,
        "candidate_authority": False, "resident_integration": False}


def prepare(*, heldout_root: Path, output_path: Path) -> dict[str, Any]:
    heldout_root = _private_directory(heldout_root)
    plan, request = _load_bound_request(heldout_root)
    if (plan.get("inference_performed") is not False
            or plan.get("heldout_evaluation_performed") is not False):
        raise ValueError("support_rule_candidate_must_precede_inference")
    candidate = derive_candidate(request)
    verify_candidate(candidate, request)
    output_path = output_path.absolute()
    parent = _private_directory(output_path.parent)
    if output_path.exists() or output_path.is_symlink():
        raise ValueError("support_rule_candidate_output_must_be_new")
    output_path = parent / output_path.name
    raw = _canonical(candidate) + b"\n"
    fd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if output_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        output_path.unlink(missing_ok=True)
        raise ValueError("support_rule_candidate_output_not_private")
    return {"status": candidate["status"],
        "candidate_digest": candidate["candidate_digest"],
        "computed_answer_digest": candidate["computed_answer_digest"],
        "probe_count": len(candidate["computed_answers"]),
        "answer_values_included": False, "answer_key_read": False,
        "candidate_authority": False, "resident_integration": False,
        "output_path": str(output_path)}


def verify(*, heldout_root: Path, candidate_path: Path) -> dict[str, Any]:
    heldout_root = _private_directory(heldout_root)
    _load_bound_request(heldout_root)
    candidate_path = candidate_path.resolve(strict=True)
    _private_directory(candidate_path.parent)
    candidate = _read(candidate_path)
    request = _read(heldout_root / "target-request" / "target-request.json")
    return verify_candidate(candidate, request)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--heldout-root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    v = sub.add_parser("verify")
    v.add_argument("--heldout-root", type=Path, required=True)
    v.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    result = (prepare(heldout_root=args.heldout_root, output_path=args.output)
        if args.action == "prepare" else verify(heldout_root=args.heldout_root,
            candidate_path=args.candidate))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
