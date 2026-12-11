"""A bounded executable-candidate object for experimental cognition work.

This workbench module represents only integer affine and modular rules in a
small, explicit DSL. It does not execute generated Python, open scoring keys,
write resident memory, or grant execution authority. A unique fit means unique
within the registered hypothesis class; it is not proof of truth outside the
bound task or of cross-task applicability. V2 separates executable mechanism
identity from the evidence-bound candidate identity.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Mapping, Sequence


SCHEMA_V1 = "sentientos.executable_developmental_candidate:v1"
SCHEMA = "sentientos.executable_developmental_candidate:v2"
DSL = "sentientos.integer_rule_dsl:v1"
REFERENCE_VERIFIER_ID = (
    "sentientos.executable_developmental_candidate.reference_interpreter")
REFERENCE_VERIFIER_VERSION = "v1"
AFFINE_FAMILY = "integer_affine_prediction"
MODULAR_FAMILY = "integer_modular_residue_classification"
_FAMILIES = frozenset({AFFINE_FAMILY, MODULAR_FAMILY})
_AFFINE_MULTIPLIER_RANGE = (-32, 32)
_AFFINE_OFFSET_RANGE = (-256, 256)
_MODULUS_RANGE = (2, 32)
_FORBIDDEN_FIELDS = frozenset({
    "multiplier", "offset", "modulus", "expected_probe_outputs",
    "answer_key", "commitment_nonce", "task_commitment_nonce", "nonce",
})
_PUBLIC_REQUEST_FIELDS = frozenset({
    "schema_version", "answer_keys_included", "candidate_authority",
    "model_inference_performed", "resident_integration",
    "target_probes_included", "target_support_examples", "task_descriptor",
    "request_digest",
})
_PUBLIC_DESCRIPTOR_FIELDS = frozenset({
    "answer_format", "family_posture", "probe_count", "probe_inputs",
    "question", "requires_task_family_history", "task_digest",
    "task_digest_posture", "task_family_id", "recurrence_context_id",
    "recurrence_context_status",
})
_REQUIRED_FALSE_POSTURE_FIELDS = (
    "answer_keys_included", "candidate_authority",
)
_OPTIONAL_FALSE_POSTURE_FIELDS = (
    "model_inference_performed", "resident_integration",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _is_sha256_digest(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(
        r"sha256:[0-9a-f]{64}", value) is not None


def _rule_key(rule: Mapping[str, Any]) -> bytes:
    return _canonical(dict(rule))


def _contains_forbidden_field(value: Any) -> bool:
    if isinstance(value, Mapping):
        return (bool(_FORBIDDEN_FIELDS.intersection(value))
            or any(_contains_forbidden_field(item) for item in value.values()))
    if isinstance(value, (list, tuple)):
        return any(_contains_forbidden_field(item) for item in value)
    return False


def evaluate(rule: Mapping[str, Any], value: int) -> int:
    """Evaluate one admitted DSL node; reject all unknown operators/fields."""
    if type(value) is not int:
        raise ValueError("executable_candidate_input_must_be_integer")
    if rule.get("dsl") != DSL:
        raise ValueError("executable_candidate_dsl_invalid")
    operator = rule.get("operator")
    if operator == "integer_affine" and set(rule) == {
            "dsl", "operator", "multiplier", "offset"}:
        multiplier, offset = rule.get("multiplier"), rule.get("offset")
        if (type(multiplier) is not int or type(offset) is not int
                or not _AFFINE_MULTIPLIER_RANGE[0] <= multiplier
                    <= _AFFINE_MULTIPLIER_RANGE[1]
                or not _AFFINE_OFFSET_RANGE[0] <= offset
                    <= _AFFINE_OFFSET_RANGE[1]):
            raise ValueError("executable_candidate_affine_parameters_invalid")
        return multiplier * value + offset
    if operator == "integer_modular_residue" and set(rule) == {
            "dsl", "operator", "modulus"}:
        modulus = rule.get("modulus")
        if (type(modulus) is not int
                or not _MODULUS_RANGE[0] <= modulus <= _MODULUS_RANGE[1]):
            raise ValueError("executable_candidate_modulus_invalid")
        return value % modulus
    raise ValueError("executable_candidate_rule_not_in_dsl")


def _validated_request(request: Mapping[str, Any]
        ) -> tuple[dict[str, Any], str, list[int], list[dict[str, Any]], str]:
    descriptor = request.get("task_descriptor")
    support = request.get("target_support_examples")
    if not isinstance(descriptor, Mapping) or not isinstance(support, list):
        raise ValueError("executable_candidate_request_contract_invalid")
    if (_contains_forbidden_field(request)
            or not set(request).issubset(_PUBLIC_REQUEST_FIELDS)
            or not set(descriptor).issubset(_PUBLIC_DESCRIPTOR_FIELDS)
            or any(request.get(field) is not False
                for field in _REQUIRED_FALSE_POSTURE_FIELDS)
            or any(field in request and request.get(field) is not False
                for field in _OPTIONAL_FALSE_POSTURE_FIELDS)
            or request.get("target_probes_included") is not True):
        raise ValueError("executable_candidate_request_private_posture_invalid")
    family = descriptor.get("task_family_id")
    task_digest = descriptor.get("task_digest")
    probes = descriptor.get("probe_inputs")
    context_id = descriptor.get("recurrence_context_id")
    context_status = descriptor.get("recurrence_context_status")
    if (context_id is not None
            and (not isinstance(context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
                or context_status not in {"stable", "changed"})):
        raise ValueError("executable_candidate_recurrence_context_invalid")
    if context_id is None and context_status is not None:
        raise ValueError("executable_candidate_recurrence_context_invalid")
    if (not isinstance(family, str) or family not in _FAMILIES
            or not _is_sha256_digest(task_digest)
            or not isinstance(probes, list) or not probes
            or ("probe_count" in descriptor
                and (type(descriptor.get("probe_count")) is not int
                    or descriptor.get("probe_count") != len(probes)))
            or any(type(value) is not int for value in probes)
            or len(probes) != len(set(probes))
            or not isinstance(support, list) or len(support) < 2
            or len(support) > 16):
        raise ValueError("executable_candidate_request_scope_invalid")
    checked_support = []
    for row in support:
        if (not isinstance(row, dict)
                or set(row) != {"probe_input", "observed_answer",
                    "evaluator_correct"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row.get("evaluator_correct") is not True):
            raise ValueError("executable_candidate_support_evidence_invalid")
        checked_support.append(dict(row))
    support_inputs = [row["probe_input"] for row in checked_support]
    if (len(set(support_inputs)) != len(support_inputs)
            or set(support_inputs).intersection(probes)):
        raise ValueError("executable_candidate_support_probe_overlap")
    if family == MODULAR_FAMILY and any(
            not 0 <= value <= 1_000_000
            for value in support_inputs + probes):
        raise ValueError("executable_candidate_modular_input_out_of_range")
    request_digest = _digest({key: value for key, value in request.items()
        if key != "request_digest"})
    supplied_digest = request.get("request_digest")
    if supplied_digest is not None and supplied_digest != request_digest:
        raise ValueError("executable_candidate_request_digest_invalid")
    return dict(descriptor), family, list(probes), checked_support, request_digest


def _compatible_rules(family: str,
        support: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Enumerate all rules in the declared finite DSL family that fit support."""
    if family == AFFINE_FAMILY:
        (x1, y1), (x2, y2) = ((row["probe_input"], row["observed_answer"])
            for row in support[:2])
        dx, dy = x2 - x1, y2 - y1
        if dx == 0 or dy % dx:
            return []
        multiplier = dy // dx
        offset = y1 - multiplier * x1
        if (not _AFFINE_MULTIPLIER_RANGE[0] <= multiplier
                <= _AFFINE_MULTIPLIER_RANGE[1]
                or not _AFFINE_OFFSET_RANGE[0] <= offset
                    <= _AFFINE_OFFSET_RANGE[1]):
            return []
        rule = {"dsl": DSL, "operator": "integer_affine",
            "multiplier": multiplier, "offset": offset}
        return [rule] if all(evaluate(rule, row["probe_input"])
            == row["observed_answer"] for row in support) else []
    if family == MODULAR_FAMILY:
        return [{"dsl": DSL, "operator": "integer_modular_residue",
            "modulus": modulus} for modulus in range(
                _MODULUS_RANGE[0], _MODULUS_RANGE[1] + 1)
            if all(evaluate({"dsl": DSL,
                    "operator": "integer_modular_residue",
                    "modulus": modulus}, row["probe_input"])
                == row["observed_answer"] for row in support)]
    raise ValueError("executable_candidate_hypothesis_family_unsupported")


def induce(request: Mapping[str, Any]) -> dict[str, Any]:
    """Induce a candidate or preserve ambiguity inside the declared DSL."""
    descriptor, family, probes, support, request_digest = _validated_request(request)
    rules = _compatible_rules(family, support)
    if not rules:
        return {"status": "no_rule_in_declared_dsl_fits_support",
            "task_digest": descriptor["task_digest"],
            "hypothesis_class": family, "compatible_rule_count": 0,
            "candidate": None, "candidate_authority": False,
            "resident_integration": False}
    if len(rules) != 1:
        return {"status": "ambiguous_within_declared_dsl",
            "task_digest": descriptor["task_digest"],
            "hypothesis_class": family,
            "compatible_rule_count": len(rules),
            "compatible_rules": rules,
            "compatible_rule_set_digest": _digest(rules),
            "counterexample_search": "not_performed_no_development_oracle",
            "candidate": None, "candidate_authority": False,
            "resident_integration": False}
    rule = rules[0]
    body = {
        "schema_version": SCHEMA,
        "status": "bounded_executable_candidate_proposed",
        "candidate_kind": "integer_rule",
        "mechanism": rule,
        # This identity follows executable semantics across different evidence
        # packets and proposers. It does not imply shared qualification or scope.
        "mechanism_digest": _digest(rule),
        "activation": {
            "task_family_id": family,
            "task_digest": descriptor["task_digest"],
            "permitted_probe_set_digest": _digest(sorted(probes)),
            "applicability_posture": "exact_task_only",
            **({"recurrence_context_id": descriptor[
                    "recurrence_context_id"],
                "recurrence_context_status": descriptor[
                    "recurrence_context_status"]}
                if descriptor.get("recurrence_context_id") is not None else {}),
        },
        "termination_conditions": [
            "task_family_mismatch", "task_digest_mismatch",
            "probe_outside_bound_task", "counterexample_recorded",
            "candidate_retired"],
        "source_evidence": {
            "request_digest": request_digest,
            "support_digest": _digest(support),
            "support_count": len(support),
            "evidence_posture": "task_bound_positive_support_rows",
        },
        "counterexample_search": {"status": "not_performed",
            "counterexample_count": None},
        "qualification": {
            "status": "preliminary_support_fit_only",
            "compatible_rule_count_in_declared_dsl": 1,
            "reference_interpreter_checked": True,
            "verifier_id": REFERENCE_VERIFIER_ID,
            "verifier_version": REFERENCE_VERIFIER_VERSION,
            "independent_heldout_score_digest": None,
        },
        "uncertainty": (
            "Unique only within the declared bounded DSL and exact task. "
            "Support agreement does not establish truth outside that task."),
        "proposer": {"kind": "deterministic_bounded_inducer:v1",
            "model_identity": None},
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    candidate = {**body, "candidate_digest": _digest(body)}
    return {"status": "unique_bounded_candidate_induced",
        "task_digest": descriptor["task_digest"],
        "compatible_rule_count": 1,
        "candidate_digest": candidate["candidate_digest"],
        "candidate": candidate,
        "candidate_authority": False,
        "resident_integration": False}


def verify_record(candidate: Mapping[str, Any]) -> None:
    """Check a v1/v2 candidate digest, mechanism identity, and DSL shape."""
    body = dict(candidate)
    recorded = body.pop("candidate_digest", None)
    activation = candidate.get("activation")
    qualification = candidate.get("qualification")
    schema = candidate.get("schema_version")
    expected_fields = {
        "schema_version", "status", "candidate_kind", "mechanism",
        "activation", "termination_conditions", "source_evidence",
        "counterexample_search", "qualification", "uncertainty",
        "proposer", "candidate_authority", "execution_authority",
        "resident_integration", "candidate_digest",
    }
    if schema == SCHEMA:
        expected_fields.add("mechanism_digest")
    if (set(candidate) != expected_fields
            or recorded != _digest(body)
            or schema not in {SCHEMA_V1, SCHEMA}
            or candidate.get("status") != "bounded_executable_candidate_proposed"
            or candidate.get("candidate_kind") != "integer_rule"
            or not isinstance(activation, Mapping)
            or not isinstance(qualification, Mapping)
            or type(qualification.get(
                "compatible_rule_count_in_declared_dsl")) is not int
            or qualification.get("compatible_rule_count_in_declared_dsl") != 1
            or candidate.get("candidate_authority") is not False
            or candidate.get("execution_authority") is not False
            or candidate.get("resident_integration") is not False
            or activation.get("applicability_posture") != "exact_task_only"
            or activation.get("task_family_id") not in _FAMILIES
            or not isinstance(activation.get("task_digest"), str)
            or not isinstance(activation.get("permitted_probe_set_digest"), str)
            or schema == SCHEMA and (
                candidate.get("mechanism_digest")
                    != _digest(candidate.get("mechanism"))
                or qualification.get("verifier_id") != REFERENCE_VERIFIER_ID
                or qualification.get("verifier_version")
                    != REFERENCE_VERIFIER_VERSION)):
        raise ValueError("executable_candidate_verification_failed")
    context_id = activation.get("recurrence_context_id")
    context_status = activation.get("recurrence_context_status")
    if (context_id is not None
            and (not isinstance(context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
                or context_status not in {"stable", "changed"})):
        raise ValueError("executable_candidate_verification_failed")
    if context_id is None and context_status is not None:
        raise ValueError("executable_candidate_verification_failed")
    evaluate(candidate.get("mechanism", {}), 0)


def verify(candidate: Mapping[str, Any], request: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Recompute the bounded fit and verify candidate provenance and digest."""
    verify_record(candidate)
    induced = induce(request)
    expected_candidate = induced.get("candidate")
    if (induced.get("status") != "unique_bounded_candidate_induced"
            or not isinstance(expected_candidate, Mapping)):
        raise ValueError("executable_candidate_verification_failed")
    if candidate.get("schema_version") == SCHEMA_V1:
        expected_candidate = dict(expected_candidate)
        expected_candidate.pop("candidate_digest")
        expected_candidate.pop("mechanism_digest")
        expected_candidate["schema_version"] = SCHEMA_V1
        legacy_qualification = dict(expected_candidate["qualification"])
        legacy_qualification.pop("verifier_id")
        legacy_qualification.pop("verifier_version")
        expected_candidate["qualification"] = legacy_qualification
        expected_candidate["candidate_digest"] = _digest(expected_candidate)
    if candidate != expected_candidate:
        raise ValueError("executable_candidate_verification_failed")
    return {"status": "bounded_executable_candidate_fit_recomputed",
        "candidate_digest": candidate["candidate_digest"],
        "mechanism_digest": candidate.get("mechanism_digest",
            _digest(candidate["mechanism"])),
        "semantic_validity": "reference_interpreter_checked",
        "support_consistency": "support_fit_recomputed_within_declared_dsl",
        "applicability": "exact_task_only",
        "heldout_score_opened": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False}


def applicability(candidate: Mapping[str, Any], *,
        request: Mapping[str, Any], task_family_id: object,
        task_digest: object,
        probe_inputs: list[int] | tuple[int, ...]) -> dict[str, Any]:
    """Return PASS/FAIL/UNKNOWN after recomputing candidate provenance."""
    verify(candidate, request)
    activation = candidate.get("activation")
    if not isinstance(activation, Mapping):
        return {"decision": "UNKNOWN", "reason": "activation_contract_missing"}
    if task_family_id != activation.get("task_family_id"):
        return {"decision": "FAIL", "reason": "task_family_mismatch"}
    if not isinstance(task_digest, str) or not task_digest:
        return {"decision": "UNKNOWN", "reason": "task_digest_missing"}
    if task_digest != activation.get("task_digest"):
        return {"decision": "UNKNOWN", "reason": "unqualified_new_task_digest"}
    if (not isinstance(probe_inputs, (list, tuple))
            or any(type(value) is not int for value in probe_inputs)):
        return {"decision": "UNKNOWN", "reason": "probe_inputs_invalid"}
    allowed_digest = activation.get("permitted_probe_set_digest")
    if _digest(sorted(probe_inputs)) != allowed_digest:
        return {"decision": "FAIL", "reason": "probe_set_outside_bound_task"}
    return {"decision": "PASS", "reason": "exact_bound_task_and_probe_set"}


def find_disagreement_witness(left: Mapping[str, Any],
        right: Mapping[str, Any], *, domain_min: int,
        domain_max: int) -> dict[str, Any]:
    """Find an input where two DSL candidates disagree, without an oracle.

    The finite domain must be supplied by a development contract. This helper
    never reads target probes, target answers, or scoring keys. A witness only
    proves that the hypotheses differ there; it does not say which is correct.
    """
    if (type(domain_min) is not int or type(domain_max) is not int
            or domain_min > domain_max or domain_max - domain_min > 1_000_000):
        raise ValueError("executable_candidate_witness_domain_invalid")
    left_digest, right_digest = _digest(dict(left)), _digest(dict(right))
    for value in range(domain_min, domain_max + 1):
        left_value = evaluate(left, value)
        right_value = evaluate(right, value)
        if left_value != right_value:
            return {"status": "disagreement_witness_found",
                "input": value,
                "left_prediction": left_value,
                "right_prediction": right_value,
                "left_candidate_digest": left_digest,
                "right_candidate_digest": right_digest,
                "predictions_differ": True,
                "oracle_consulted": False}
    return {"status": "no_disagreement_in_finite_domain",
        "domain_min": domain_min, "domain_max": domain_max,
        "left_candidate_digest": left_digest,
        "right_candidate_digest": right_digest,
        "oracle_consulted": False}


def execute(candidate: Mapping[str, Any], *, request: Mapping[str, Any],
        task_family_id: object, task_digest: object,
        probe_inputs: list[int] | tuple[int, ...]) -> dict[str, Any]:
    """Execute only after provenance verification and applicability PASS."""
    decision = applicability(candidate, request=request,
        task_family_id=task_family_id,
        task_digest=task_digest, probe_inputs=probe_inputs)
    if decision["decision"] != "PASS":
        return {"status": "execution_withheld",
            "applicability": decision["decision"],
            "reason": decision["reason"], "answers": None}
    values = [evaluate(candidate["mechanism"], value)
        for value in probe_inputs]
    return {"status": "candidate_executed_for_bound_task",
        "applicability": decision["decision"],
        "answers": values, "answer_digest": _digest(values),
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False}
