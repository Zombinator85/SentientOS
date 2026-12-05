"""Answer-key-blind shadow gate for task-local relation applicability.

The caller must first reconstruct and verify the historical and task-local
evidence receipts, then pass only evaluator-correct integer pairs. This pure
decision function has no interface for query inputs, answer keys, or model
outputs; it returns counts and a status, never relation or answer values.
It applies the same absolute coefficient bound as the resident parser. It is
experimental tooling and is not connected to resident response flow.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from work.task_local_anchor_evidence import (
    MIN_TASK_LOCAL_ANCHORS,
    is_plan_bound_task_local_anchor_evidence,
    is_verified_task_local_anchor_evidence)
from work.negative_guidance_intervention import digest


MIN_DISTINCT_HISTORY_INPUTS = 3
MIN_DISTINCT_TASK_ANCHOR_INPUTS = MIN_TASK_LOCAL_ANCHORS
MAX_RELATION_COEFFICIENT_ABS = 1_000_000
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_DECISION_FIELDS = {
    "schema_version", "status", "history_positive_count",
    "history_distinct_input_count", "history_fit_count",
    "task_anchor_count", "task_anchor_distinct_input_count",
    "task_anchor_fit_count", "required_history_distinct_input_count",
    "required_task_anchor_distinct_input_count",
    "maximum_relation_coefficient_absolute_value",
    "applicability_posture", "shadow_only", "authority",
    "gate_decision_digest",
}
_DECISION_PROVENANCE_FIELDS = {
    "history_evidence_digest", "candidate_source_digest",
    "candidate_source_kind",
    "task_anchor_source_task_digest", "task_anchor_evidence_digest",
    "task_anchor_verification_posture",
}
_DECISION_STATUSES = {
    "not_projected_evidence_invalid",
    "not_projected_history_evidence_unverified",
    "not_projected_task_anchor_evidence_unverified",
    "not_projected_candidate_relation_out_of_bounds",
    "not_projected_history_support_insufficient",
    "not_projected_candidate_history_mismatch",
    "not_projected_history_anchor_input_overlap",
    "not_projected_task_anchor_duplicate_input",
    "not_projected_task_anchor_support_insufficient",
    "not_projected_task_anchor_candidate_mismatch",
    "candidate_fits_available_evidence_shadow_only",
}


def _finalize_decision(body: dict[str, Any]) -> dict[str, Any]:
    """Attach a stable receipt digest over the count-only gate result."""
    semantic = dict(body)
    semantic.pop("gate_decision_digest", None)
    body["gate_decision_digest"] = digest(semantic)
    return body


def verify_frozen_task_local_decision(*, decision: object,
        expected_decision_digest: str,
        expected_history_evidence_digest: str,
        expected_candidate_source_digest: str,
        expected_candidate_source_kind: str,
        expected_task_digest: str,
        expected_anchor_evidence_digest: str) -> None:
    """Verify a count-only gate receipt against its pre-scoring commitment.

    This checks receipt integrity and shape only. It does not verify history
    provenance, candidate provenance, or the semantic truth of the counts.
    Those source bindings belong in the frozen cohort plan and upstream
    receipt readers.
    """
    if (not isinstance(decision, Mapping)
            or not isinstance(expected_decision_digest, str)
            or _DIGEST.fullmatch(expected_decision_digest) is None
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in (expected_history_evidence_digest,
                    expected_candidate_source_digest, expected_task_digest,
                    expected_anchor_evidence_digest))
            or not isinstance(expected_candidate_source_kind, str)
            or expected_candidate_source_kind not in {
                "validated_model_receipt", "predeclared_fixture_relation"}
            or decision.get("schema_version") !=
                "sentientos.task_local_relation_applicability:v3"
            or not _DECISION_FIELDS.issubset(decision)
            or set(decision) - _DECISION_FIELDS - _DECISION_PROVENANCE_FIELDS
            or decision.get("gate_decision_digest") !=
                expected_decision_digest
            or not _DECISION_PROVENANCE_FIELDS.issubset(decision)
            or decision.get("shadow_only") is not True
            or decision.get("authority") is not False
            or not isinstance(decision.get("status"), str)
            or decision.get("status") not in _DECISION_STATUSES
            or not isinstance(decision.get("applicability_posture"), str)
            or decision.get("applicability_posture") not in (
                "not_established", "candidate_fit_to_available_evidence_only")
            or decision.get("required_history_distinct_input_count") !=
                MIN_DISTINCT_HISTORY_INPUTS
            or decision.get("required_task_anchor_distinct_input_count") !=
                MIN_DISTINCT_TASK_ANCHOR_INPUTS
            or decision.get("maximum_relation_coefficient_absolute_value") !=
                MAX_RELATION_COEFFICIENT_ABS):
        raise ValueError("task_local_gate_decision_shape_invalid")
    provenance_present = _DECISION_PROVENANCE_FIELDS.intersection(decision)
    if provenance_present and provenance_present != _DECISION_PROVENANCE_FIELDS:
        raise ValueError("task_local_gate_decision_provenance_incomplete")
    if ("task_anchor_verification_posture" in decision
            and decision["task_anchor_verification_posture"] !=
                "recomputed_from_salted_objective_task_oracle"
            and decision["task_anchor_verification_posture"] !=
                "preflight_envelope_digest_bound_no_oracle_replay"):
        raise ValueError("task_local_gate_decision_provenance_invalid")
    expected_source_digests = {
        "history_evidence_digest": expected_history_evidence_digest,
        "candidate_source_digest": expected_candidate_source_digest,
        "task_anchor_source_task_digest": expected_task_digest,
        "task_anchor_evidence_digest": expected_anchor_evidence_digest,
    }
    for field_name, expected in expected_source_digests.items():
        if decision.get(field_name) != expected:
            raise ValueError("task_local_gate_decision_source_binding_mismatch")
    if decision.get("candidate_source_kind") != expected_candidate_source_kind:
        raise ValueError("task_local_gate_decision_source_binding_mismatch")
    for field_name in (
            "task_anchor_source_task_digest", "task_anchor_evidence_digest"):
        if field_name in decision and (
                not isinstance(decision[field_name], str)
                or _DIGEST.fullmatch(decision[field_name]) is None):
            raise ValueError("task_local_gate_decision_provenance_invalid")
    for field_name in (
            "history_positive_count", "history_distinct_input_count",
            "history_fit_count", "task_anchor_count",
            "task_anchor_distinct_input_count", "task_anchor_fit_count"):
        value = decision[field_name]
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("task_local_gate_decision_count_invalid")
    for count_name, fit_name in (
            ("history_positive_count", "history_fit_count"),
            ("task_anchor_count", "task_anchor_fit_count")):
        count, fit = decision[count_name], decision[fit_name]
        if fit is not None and (count is None or fit > count):
            raise ValueError("task_local_gate_decision_fit_count_invalid")
    for count_name, distinct_name in (
            ("history_positive_count", "history_distinct_input_count"),
            ("task_anchor_count", "task_anchor_distinct_input_count")):
        count, distinct = decision[count_name], decision[distinct_name]
        if distinct is not None and (count is None or distinct > count):
            raise ValueError("task_local_gate_decision_distinct_count_invalid")
    semantic = dict(decision)
    recorded_digest = semantic.pop("gate_decision_digest")
    if (digest(semantic) != recorded_digest
            or recorded_digest != expected_decision_digest):
        raise ValueError("task_local_gate_decision_digest_mismatch")


def _integer_pairs(value: object) -> list[tuple[int, int]] | None:
    if (not isinstance(value, (list, tuple))
            or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                or type(pair[0]) is not int or type(pair[1]) is not int
                for pair in value)):
        return None
    return [(pair[0], pair[1]) for pair in value]


def assess_task_local_applicability(*,
        candidate_relation: object,
        history_positive_pairs: object,
        history_evidence_verified: object,
        task_anchor_pairs: object,
        task_anchor_evidence_verified: object) -> dict[str, Any]:
    """Return a count-only pass/withhold decision for one candidate relation.

    The verification flags are assertions by the receipt-checking caller;
    this function does not parse or validate evidence receipts. A caller must
    bind each pair list to its verified source record before invoking this
    function. Historical support and task-local anchors must be disjoint in
    their input values. Duplicate task-anchor inputs fail closed. A pass means
    only that the candidate fits the available finite evidence; it is not a
    proof that the relation applies to unseen query inputs. A task-family ID
    or free-text operator applicability basis is not receipt verification and
    must not set either verification flag.
    """
    body: dict[str, Any] = {
        "schema_version": "sentientos.task_local_relation_applicability:v3",
        "status": "not_projected_evidence_invalid",
        "history_positive_count": None,
        "history_distinct_input_count": None,
        "history_fit_count": None,
        "task_anchor_count": None,
        "task_anchor_distinct_input_count": None,
        "task_anchor_fit_count": None,
        "required_history_distinct_input_count": (
            MIN_DISTINCT_HISTORY_INPUTS),
        "required_task_anchor_distinct_input_count": (
            MIN_DISTINCT_TASK_ANCHOR_INPUTS),
        "maximum_relation_coefficient_absolute_value": (
            MAX_RELATION_COEFFICIENT_ABS),
        "applicability_posture": "not_established",
        "shadow_only": True,
        "authority": False,
    }
    if history_evidence_verified is not True:
        body["status"] = "not_projected_history_evidence_unverified"
        return _finalize_decision(body)
    if task_anchor_evidence_verified is not True:
        body["status"] = "not_projected_task_anchor_evidence_unverified"
        return _finalize_decision(body)
    if (not isinstance(candidate_relation, (list, tuple))
            or len(candidate_relation) != 2
            or type(candidate_relation[0]) is not int
            or type(candidate_relation[1]) is not int):
        return _finalize_decision(body)
    if any(abs(coefficient) > MAX_RELATION_COEFFICIENT_ABS
            for coefficient in candidate_relation):
        body["status"] = "not_projected_candidate_relation_out_of_bounds"
        return _finalize_decision(body)
    history_pairs = _integer_pairs(history_positive_pairs)
    anchor_pairs = _integer_pairs(task_anchor_pairs)
    if history_pairs is None or anchor_pairs is None:
        return _finalize_decision(body)

    multiplier, offset = candidate_relation
    history_inputs = {probe for probe, _ in history_pairs}
    anchor_inputs = [probe for probe, _ in anchor_pairs]
    distinct_anchor_inputs = set(anchor_inputs)
    history_fit_count = sum(answer == multiplier * probe + offset
        for probe, answer in history_pairs)
    anchor_fit_count = sum(answer == multiplier * probe + offset
        for probe, answer in anchor_pairs)
    body.update({
        "history_positive_count": len(history_pairs),
        "history_distinct_input_count": len(history_inputs),
        "history_fit_count": history_fit_count,
        "task_anchor_count": len(anchor_pairs),
        "task_anchor_distinct_input_count": len(distinct_anchor_inputs),
        "task_anchor_fit_count": anchor_fit_count,
    })

    if len(history_inputs) < MIN_DISTINCT_HISTORY_INPUTS:
        body["status"] = "not_projected_history_support_insufficient"
    elif history_fit_count != len(history_pairs):
        body["status"] = "not_projected_candidate_history_mismatch"
    elif history_inputs.intersection(distinct_anchor_inputs):
        body["status"] = "not_projected_history_anchor_input_overlap"
    elif len(anchor_inputs) != len(distinct_anchor_inputs):
        body["status"] = "not_projected_task_anchor_duplicate_input"
    elif len(distinct_anchor_inputs) < MIN_DISTINCT_TASK_ANCHOR_INPUTS:
        body["status"] = "not_projected_task_anchor_support_insufficient"
    elif anchor_fit_count != len(anchor_pairs):
        body["status"] = "not_projected_task_anchor_candidate_mismatch"
    else:
        body["status"] = "candidate_fits_available_evidence_shadow_only"
        body["applicability_posture"] = (
            "candidate_fit_to_available_evidence_only")
    return _finalize_decision(body)


def assess_verified_task_local_applicability(*,
        candidate_relation: object,
        history_positive_pairs: object,
        history_evidence_verified: object,
        history_evidence_digest: str,
        candidate_source_digest: str,
        candidate_source_kind: str,
        task_anchor_evidence: object) -> dict[str, Any]:
    """Use only an oracle-replayed anchor object for the task-local gate."""
    if not is_verified_task_local_anchor_evidence(task_anchor_evidence):
        return assess_task_local_applicability(
            candidate_relation=candidate_relation,
            history_positive_pairs=history_positive_pairs,
            history_evidence_verified=history_evidence_verified,
            task_anchor_pairs=None,
            task_anchor_evidence_verified=False)
    if (not isinstance(history_evidence_digest, str)
            or _DIGEST.fullmatch(history_evidence_digest) is None):
        return assess_task_local_applicability(
            candidate_relation=candidate_relation,
            history_positive_pairs=history_positive_pairs,
            history_evidence_verified=False,
            task_anchor_pairs=task_anchor_evidence.examples,
            task_anchor_evidence_verified=True)
    if (not isinstance(candidate_source_digest, str)
            or _DIGEST.fullmatch(candidate_source_digest) is None
            or not isinstance(candidate_source_kind, str)
            or candidate_source_kind not in {
                "validated_model_receipt", "predeclared_fixture_relation"}):
        return assess_task_local_applicability(
            candidate_relation=None,
            history_positive_pairs=history_positive_pairs,
            history_evidence_verified=history_evidence_verified,
            task_anchor_pairs=task_anchor_evidence.examples,
            task_anchor_evidence_verified=True)
    decision = assess_task_local_applicability(
        candidate_relation=candidate_relation,
        history_positive_pairs=history_positive_pairs,
        history_evidence_verified=history_evidence_verified,
        task_anchor_pairs=task_anchor_evidence.examples,
        task_anchor_evidence_verified=True)
    decision["history_evidence_digest"] = history_evidence_digest
    decision["candidate_source_digest"] = candidate_source_digest
    decision["candidate_source_kind"] = candidate_source_kind
    decision["task_anchor_source_task_digest"] = (
        task_anchor_evidence.task_digest)
    decision["task_anchor_evidence_digest"] = (
        task_anchor_evidence.evidence_digest)
    decision["task_anchor_verification_posture"] = (
        task_anchor_evidence.verification_posture)
    return _finalize_decision(decision)


def assess_plan_bound_task_local_applicability(*,
        candidate_relation: object,
        history_positive_pairs: object,
        history_evidence_verified: object,
        history_evidence_digest: str,
        candidate_source_digest: str,
        candidate_source_kind: str,
        task_anchor_evidence: object) -> dict[str, Any]:
    """Gate on digest-bound anchors without claiming oracle truth verification."""
    if not is_plan_bound_task_local_anchor_evidence(task_anchor_evidence):
        return assess_task_local_applicability(
            candidate_relation=candidate_relation,
            history_positive_pairs=history_positive_pairs,
            history_evidence_verified=history_evidence_verified,
            task_anchor_pairs=None,
            task_anchor_evidence_verified=False)
    if (not isinstance(history_evidence_digest, str)
            or _DIGEST.fullmatch(history_evidence_digest) is None
            or not isinstance(candidate_source_digest, str)
            or _DIGEST.fullmatch(candidate_source_digest) is None
            or not isinstance(candidate_source_kind, str)
            or candidate_source_kind not in {
                "validated_model_receipt", "predeclared_fixture_relation"}):
        return assess_task_local_applicability(
            candidate_relation=None,
            history_positive_pairs=history_positive_pairs,
            history_evidence_verified=False,
            task_anchor_pairs=task_anchor_evidence.examples,
            task_anchor_evidence_verified=True)
    decision = assess_task_local_applicability(
        candidate_relation=candidate_relation,
        history_positive_pairs=history_positive_pairs,
        history_evidence_verified=history_evidence_verified,
        task_anchor_pairs=task_anchor_evidence.examples,
        task_anchor_evidence_verified=True)
    decision.update({
        "history_evidence_digest": history_evidence_digest,
        "candidate_source_digest": candidate_source_digest,
        "candidate_source_kind": candidate_source_kind,
        "task_anchor_source_task_digest": task_anchor_evidence.task_digest,
        "task_anchor_evidence_digest": task_anchor_evidence.evidence_digest,
        "task_anchor_verification_posture": (
            task_anchor_evidence.verification_posture),
    })
    return _finalize_decision(decision)
