"""Freeze an answer-free applicability reference and aggregate selector scoring.

This CPU-only evaluator measures guideline-ID selection against labels prepared
from source applicability evidence. It never opens target answer keys or
outcomes. It does not authenticate source-record lineage or provider receipts;
those remain prerequisites for any real selector experiment.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from work.experience_induction_guideline_selection import (
    _IDENTIFIER,
    _SHA256,
    _sha,
    freeze_call_roster,
    verify_output,
    verify_request,
)
from work.negative_guidance_intervention import digest


REFERENCE_SCHEMA = "sentientos.experience_induction_applicability_reference:v1"
SCORE_SCHEMA = "sentientos.experience_induction_guideline_selection_score:v1"


def _request_rows(requests: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(requests, list) or not requests:
        raise ValueError("guideline_selection_reference_requests_invalid")
    verified = [verify_request(request) for request in requests]
    call_ids = [request["selector_call_id"] for request in verified]
    input_digests = [request["input_digest"] for request in verified]
    bank_digests = {request["bank_digest"] for request in verified}
    if (len(set(call_ids)) != len(call_ids)
            or len(set(input_digests)) != len(input_digests)
            or len(bank_digests) != 1):
        raise ValueError("guideline_selection_reference_roster_invalid")
    return sorted(verified, key=lambda row: row["selector_call_id"])


def _request_set_digest(requests: list[Mapping[str, Any]]) -> str:
    rows = _request_rows(requests)
    return digest([{
        "selector_call_id": row["selector_call_id"],
        "request_digest": row["request_digest"],
        "task_digest": row["task_digest"],
        "input_digest": row["input_digest"],
        "bank_digest": row["bank_digest"],
        "current_context_digest": row["current_context_digest"],
    } for row in rows])


def freeze_applicability_reference(*, requests: list[Mapping[str, Any]],
        applicable_guideline_ids_by_call: Mapping[str, list[str]],
        adjudication_basis_digest: str) -> dict[str, Any]:
    """Freeze per-context applicability labels without target outcome labels."""
    rows = _request_rows(requests)
    _sha(adjudication_basis_digest, field="adjudication_basis_digest")
    expected_call_ids = [row["selector_call_id"] for row in rows]
    if (not isinstance(applicable_guideline_ids_by_call, Mapping)
            or set(applicable_guideline_ids_by_call) != set(expected_call_ids)):
        raise ValueError("guideline_selection_reference_call_set_invalid")

    frozen_labels: list[dict[str, Any]] = []
    for request in rows:
        call_id = request["selector_call_id"]
        labels = applicable_guideline_ids_by_call[call_id]
        if not isinstance(labels, list):
            raise ValueError("guideline_selection_reference_labels_invalid")
        offered = set(request["candidate_ids"])
        if (any(not isinstance(identifier, str)
                or _IDENTIFIER.fullmatch(identifier) is None
                or identifier not in offered for identifier in labels)
                or len(set(labels)) != len(labels)):
            raise ValueError("guideline_selection_reference_labels_invalid")
        frozen_labels.append({
            "selector_call_id": call_id,
            "applicable_guideline_ids": sorted(labels),
        })

    body = {
        "schema_version": REFERENCE_SCHEMA,
        "status": "applicability_reference_frozen_before_selector_inference",
        "request_set_digest": _request_set_digest(rows),
        "bank_digest": rows[0]["bank_digest"],
        "adjudication_basis_digest": adjudication_basis_digest,
        "applicable_guideline_ids_by_call": frozen_labels,
        "answer_keys_opened": False,
        "target_outcomes_opened": False,
        "selector_outputs_opened": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    reference = {**body, "reference_digest": digest(body)}
    return reference


def _verify_reference(reference: Mapping[str, Any], *,
        requests: list[Mapping[str, Any]]) -> dict[str, Any]:
    expected_fields = {
        "schema_version", "status", "request_set_digest", "bank_digest",
        "adjudication_basis_digest", "applicable_guideline_ids_by_call",
        "answer_keys_opened", "target_outcomes_opened",
        "selector_outputs_opened", "candidate_authority",
        "resident_integration", "reference_digest",
    }
    if not isinstance(reference, Mapping) or set(reference) != expected_fields:
        raise ValueError("guideline_selection_reference_shape_invalid")
    body = dict(reference)
    recorded = body.pop("reference_digest")
    rows = _request_rows(requests)
    if (recorded != digest(body)
            or reference.get("schema_version") != REFERENCE_SCHEMA
            or reference.get("status")
                != "applicability_reference_frozen_before_selector_inference"
            or reference.get("request_set_digest") != _request_set_digest(rows)
            or reference.get("bank_digest") != rows[0]["bank_digest"]
            or not isinstance(reference.get("adjudication_basis_digest"), str)
            or _SHA256.fullmatch(reference["adjudication_basis_digest"]) is None
            or reference.get("answer_keys_opened") is not False
            or reference.get("target_outcomes_opened") is not False
            or reference.get("selector_outputs_opened") is not False
            or reference.get("candidate_authority") is not False
            or reference.get("resident_integration") is not False):
        raise ValueError("guideline_selection_reference_binding_invalid")
    label_rows = reference.get("applicable_guideline_ids_by_call")
    if not isinstance(label_rows, list) or len(label_rows) != len(rows):
        raise ValueError("guideline_selection_reference_call_set_invalid")
    expected_ids = [row["selector_call_id"] for row in rows]
    observed_ids: list[str] = []
    for request, label_row in zip(rows, label_rows):
        if (not isinstance(label_row, dict)
                or set(label_row) != {
                    "selector_call_id", "applicable_guideline_ids"}
                or label_row.get("selector_call_id")
                    != request["selector_call_id"]):
            raise ValueError("guideline_selection_reference_call_set_invalid")
        observed_ids.append(label_row["selector_call_id"])
        labels = label_row.get("applicable_guideline_ids")
        offered = set(request["candidate_ids"])
        if (not isinstance(labels, list)
                or any(not isinstance(identifier, str)
                    or _IDENTIFIER.fullmatch(identifier) is None
                    or identifier not in offered for identifier in labels)
                or labels != sorted(labels)
                or len(set(labels)) != len(labels)):
            raise ValueError("guideline_selection_reference_labels_invalid")
    if observed_ids != expected_ids:
        raise ValueError("guideline_selection_reference_call_set_invalid")
    return dict(reference)


def verify_frozen_selection_protocol(*, requests: list[Mapping[str, Any]],
        roster: Mapping[str, Any],
        reference: Mapping[str, Any]) -> dict[str, Any]:
    """Recompute the request roster and its pre-inference reference binding."""
    verified_requests = _request_rows(requests)
    verified_reference = _verify_reference(reference,
        requests=verified_requests)
    expected_roster = freeze_call_roster(verified_requests,
        applicability_reference_digest=verified_reference["reference_digest"])
    if not isinstance(roster, Mapping) or dict(roster) != expected_roster:
        raise ValueError("guideline_selection_roster_binding_invalid")
    return {
        "roster_digest": expected_roster["roster_digest"],
        "reference_digest": verified_reference["reference_digest"],
        "request_set_digest": verified_reference["request_set_digest"],
        "bank_digest": expected_roster["bank_digest"],
        "call_count": len(verified_requests),
    }


def score_guideline_selections(*, requests: list[Mapping[str, Any]],
        roster: Mapping[str, Any], reference: Mapping[str, Any],
        raw_outputs_by_call: Mapping[str, str]) -> dict[str, Any]:
    """Score only selector ID choices against the frozen context reference."""
    verified_requests = _request_rows(requests)
    protocol = verify_frozen_selection_protocol(requests=verified_requests,
        roster=roster, reference=reference)
    verified_reference = _verify_reference(reference, requests=verified_requests)
    call_ids = [row["selector_call_id"] for row in verified_requests]
    if (not isinstance(raw_outputs_by_call, Mapping)
            or set(raw_outputs_by_call) != set(call_ids)):
        raise ValueError("guideline_selection_output_call_set_invalid")
    labels_by_call = {
        row["selector_call_id"]: set(row["applicable_guideline_ids"])
        for row in verified_reference["applicable_guideline_ids_by_call"]
    }

    true_positive = false_positive = false_negative = true_negative = 0
    exact_set_match_count = selected_call_count = 0
    output_digests: list[dict[str, str]] = []
    for request in verified_requests:
        call_id = request["selector_call_id"]
        verified_output = verify_output(raw_outputs_by_call[call_id], request)
        selected = set(verified_output["selected_guideline_ids"])
        expected = labels_by_call[call_id]
        offered_count = len(request["candidate_ids"])
        true_positive += len(selected & expected)
        false_positive += len(selected - expected)
        false_negative += len(expected - selected)
        true_negative += offered_count - len(selected | expected)
        exact_set_match_count += int(selected == expected)
        selected_call_count += int(bool(selected))
        output_digests.append({
            "selector_call_id": call_id,
            "output_digest": verified_output["output_digest"],
        })

    decision_count = true_positive + false_positive + false_negative + true_negative
    precision_denominator = true_positive + false_positive
    recall_denominator = true_positive + false_negative
    specificity_denominator = true_negative + false_positive
    f1_denominator = 2 * true_positive + false_positive + false_negative
    score_body = {
        "schema_version": SCORE_SCHEMA,
        "status": "selector_applicability_scored_against_frozen_reference",
        "roster_digest": protocol["roster_digest"],
        "reference_digest": verified_reference["reference_digest"],
        "bank_digest": protocol["bank_digest"],
        "planned_call_count": len(call_ids),
        "scored_call_count": len(output_digests),
        "selected_call_count": selected_call_count,
        "abstained_call_count": len(call_ids) - selected_call_count,
        "exact_set_match_count": exact_set_match_count,
        "candidate_decision_count": decision_count,
        "true_positive_count": true_positive,
        "false_positive_count": false_positive,
        "false_negative_count": false_negative,
        "true_negative_count": true_negative,
        "precision": (true_positive / precision_denominator
            if precision_denominator else None),
        "recall": (true_positive / recall_denominator
            if recall_denominator else None),
        "specificity": (true_negative / specificity_denominator
            if specificity_denominator else None),
        "exact_set_match_rate": exact_set_match_count / len(call_ids),
        "f1": (2 * true_positive / f1_denominator if f1_denominator else None),
        "output_digest_set": digest(output_digests),
        "answer_keys_opened": False,
        "target_outcomes_opened": False,
        "selector_outputs_scored": True,
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**score_body, "score_digest": digest(score_body)}
