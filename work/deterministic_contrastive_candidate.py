"""Build a deterministic affine-fit baseline from a verified v8 packet.

The result is a typed, non-authoritative workbench candidate. It must not be
treated as a resident memory update or as evidence of transfer performance.
"""
from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping
from typing import Any

from work.contrastive_candidate_induction import (
    _PACKET_SCHEMA_V8,
    _case_ref,
    _normalize_case,
    digest,
    verify_induced_candidate_against_packet,
)
from work.registered_task_family_context import (
    verify_registered_task_family_source_probe_experience_context,
)
from work.typed_developmental_candidate import create_typed_development_candidate
from work.verify_contrastive_candidate_packet_rebinding import _verify_packet


def _fit_affine(examples: list[tuple[int, int]]) -> tuple[int, int]:
    if len({x for x, _ in examples}) < 3:
        raise ValueError("deterministic_candidate_affine_support_too_small")
    ordered = sorted(examples)
    (x0, y0), (x1, y1) = ordered[:2]
    delta_x = x1 - x0
    delta_y = y1 - y0
    if delta_x == 0 or delta_y % delta_x:
        raise ValueError("deterministic_candidate_noninteger_slope")
    multiplier = delta_y // delta_x
    offset = y0 - multiplier * x0
    if any(y != multiplier * x + offset for x, y in ordered):
        raise ValueError("deterministic_candidate_inconsistent_affine_support")
    return multiplier, offset


def build_deterministic_contrastive_candidate(*, packet: Mapping[str, Any],
        expected_packet_digest: str) -> dict[str, Any]:
    """Fit a source-stage relation and bind support/opposition to packet cases.

    This function performs no inference. Call it only after the packet's
    receipt-bound source intake has been independently verified.
    """
    if (not isinstance(packet, Mapping)
            or packet.get("schema_version") != _PACKET_SCHEMA_V8
            or packet.get("packet_digest") != expected_packet_digest):
        raise ValueError("deterministic_candidate_packet_identity_invalid")
    packet_dict = dict(packet)
    _verify_packet(packet_dict, _PACKET_SCHEMA_V8)
    context = packet_dict.get("experience_context")
    verify_registered_task_family_source_probe_experience_context(
        context, expected_task_family_id=packet_dict.get("task_family_id"))

    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for value in packet_dict["source_cases"]:
        row = _normalize_case(value)
        case_context = json.loads(row["context_summary"])
        if (case_context.get("task_family_id") != packet_dict["task_family_id"]
                or case_context.get("source_task_digest")
                    != row["source_task_digest"]
                or case_context.get("source_condition_id") not in
                    context["history_conditions_included"]):
            raise ValueError("deterministic_candidate_case_scope_invalid")
        grouped[(row["source_task_digest"],
            case_context["source_condition_id"])].append(row)

    eligible: list[tuple[tuple[str, str], list[dict[str, str]],
            list[dict[str, str]]]] = []
    source_ranges = context["source_stage_scored_probe_ranges"]
    for scope, rows in grouped.items():
        support, opposition = [], []
        for row in rows:
            case_context = json.loads(row["context_summary"])
            probe = case_context.get("probe_input")
            if (type(probe) is not int or not any(
                    low <= probe <= high for low, high in source_ranges)):
                continue
            if row["outcome"] == "correct":
                support.append(row)
            elif row["outcome"] == "wrong":
                opposition.append(row)
        if len({json.loads(row["context_summary"])["probe_input"]
                for row in support}) >= 3 and opposition:
            eligible.append((scope, support, opposition))
    if not eligible:
        raise ValueError("deterministic_candidate_comparable_source_evidence_missing")
    scope, support, opposition = sorted(eligible,
        key=lambda item: (item[0], len(item[1]), len(item[2])))[0]

    support_examples = []
    for row in support:
        response = json.loads(row["observed_response_summary"])
        if (response.get("abstained") is True
                or type(response.get("observed_answer")) is not int):
            raise ValueError("deterministic_candidate_support_response_invalid")
        support_examples.append((
            json.loads(row["context_summary"])["probe_input"],
            response["observed_answer"]))
    multiplier, offset = _fit_affine(support_examples)

    # A score-rejected answer that agrees with the independently fitted rule
    # signals evidence inconsistency; never force that into an opposition role.
    for row in opposition:
        response = json.loads(row["observed_response_summary"])
        probe = json.loads(row["context_summary"])["probe_input"]
        observed = response.get("observed_answer")
        if type(observed) is int and observed == multiplier * probe + offset:
            raise ValueError("deterministic_candidate_score_fit_conflict")

    offset_term = f"+ {offset}" if offset >= 0 else f"- {abs(offset)}"
    relation = f"output = {multiplier} * input {offset_term}"
    ranges_text = " or ".join(
        f"[{bound[0]}, {bound[1]}]" for bound in source_ranges)
    family = packet_dict["task_family_id"]
    evidence_support = [_case_ref(row) for row in support]
    evidence_opposition = [_case_ref(row) for row in opposition]
    candidate = create_typed_development_candidate(
        kind="prescription",
        task_family_id=family,
        proposition=(f"{len(support_examples)} independently "
            f"score-correct source examples in one history condition fit "
            f"{relation}; same-condition score-rejected answers are retained "
            "as opposing context."),
        prescription=(f"For a task in the registered {family} family, use "
            f"{relation} as a provisional answer hypothesis. Source evidence "
            "does not establish transfer performance; score target-range "
            "answers independently and preserve any contradiction."),
        conflict_policy=None,
        conflict_disposition=None,
        applicability_predicates=[
            f"task_family_id equals {family}",
            f"direct source-stage support is registered for input range(s) "
                f"{ranges_text} and condition {scope[1]} only",
            "application to transfer-stage or future-target probes is an "
                "unverified hypothesis"],
        required_disposition="answer",
        supporting_evidence=evidence_support,
        opposing_evidence=evidence_opposition,
        invalidation_conditions=("New receipt-bound, independently scored "
            "same-family evidence contradicts the fitted relation; the task "
            "family registration changes; or held-out evaluation rejects "
            "the predicted relation."),
        induction_method="deterministic_fit")
    verify_induced_candidate_against_packet(candidate=candidate,
        packet=packet_dict, expected_packet_digest=expected_packet_digest)
    return {
        "schema_version": "sentientos.deterministic_contrastive_candidate_artifact:v1",
        "candidate": candidate,
        "candidate_digest": candidate["candidate_digest"],
        "packet_digest": expected_packet_digest,
        "source_scope": {"source_task_digest": scope[0],
            "source_condition_id": scope[1]},
        "source_stage_only": True,
        "model_inference_performed": False,
        "resident_integration": False,
        "authority": False,
        "artifact_digest": digest({
            "candidate": candidate,
            "packet_digest": expected_packet_digest,
            "source_scope": {"source_task_digest": scope[0],
                "source_condition_id": scope[1]},
            "source_stage_only": True,
            "model_inference_performed": False,
            "resident_integration": False,
            "authority": False}),
    }
