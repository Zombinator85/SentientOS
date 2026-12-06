"""Render non-authoritative candidate variants for frozen prompt ablations.

The renderer emits candidate context only. It adds no task, probe, answer key,
inference authority, or resident integration.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from work.bind_typed_candidate_scope import (
    classify_candidate_task_scope,
    verify_candidate_source_scope_binding,
)
from work.contrastive_candidate_induction import digest
from work.contrastive_candidate_induction import _normalize_case
from work.typed_developmental_candidate import verify_typed_development_candidate


SCHEMA_VERSION = "sentientos.typed_candidate_representation_projection:v1"
_REPRESENTATIONS = {
    "raw_experience", "proposition", "prescription",
    "conditional_prescription", "full_typed", "conflict_policy",
}


def _candidate_from_record(candidate_record: Mapping[str, Any]
        ) -> dict[str, Any]:
    if (candidate_record.get("schema_version")
            == "sentientos.deterministic_contrastive_candidate_artifact:v1"):
        candidate = candidate_record.get("candidate")
        if not isinstance(candidate, Mapping):
            raise ValueError("candidate_projection_artifact_invalid")
        return dict(candidate)
    if "candidate" in candidate_record:
        raise ValueError("candidate_projection_artifact_schema_invalid")
    return dict(candidate_record)


def _registered_condition(scope: Mapping[str, Any]) -> str:
    return (
        f"task_family_id = {scope['task_family_id']}; "
        f"task_kind = {scope['task_kind']}; "
        f"transformation_class = {scope['transformation_class']}; "
        f"mapping_scope = {scope['mapping_scope']}; "
        "target input must fall within one registered future-target range: "
        + " or ".join(
            f"[{low}, {high}]"
            for low, high in scope["registered_future_target_input_ranges"])
    )


def render_typed_candidate_representation(*, representation: str,
        packet: Mapping[str, Any], expected_packet_digest: str,
        candidate_record: Mapping[str, Any],
        scope_binding: Mapping[str, Any],
        evaluation_context: Mapping[str, Any]) -> dict[str, Any]:
    """Render one representation with exact candidate/packet/scope binding."""
    if representation not in _REPRESENTATIONS:
        raise ValueError("candidate_projection_representation_invalid")
    verify_candidate_source_scope_binding(binding=scope_binding,
        packet=packet, expected_packet_digest=expected_packet_digest,
        candidate_record=candidate_record)
    candidate = _candidate_from_record(candidate_record)
    verify_typed_development_candidate(candidate)
    if candidate.get("candidate_digest") != scope_binding.get("candidate_digest"):
        raise ValueError("candidate_projection_identity_mismatch")
    classification = classify_candidate_task_scope(binding=scope_binding,
        packet=packet, expected_packet_digest=expected_packet_digest,
        candidate_record=candidate_record, evaluation_context=evaluation_context)
    if classification["status"] != "eligible_for_transfer_evaluation":
        raise ValueError("candidate_projection_outside_registered_scope")

    scope = scope_binding["evidence_scope"]
    blocks: list[str] = []
    if representation == "raw_experience":
        available = {(row["record_id"], row["evidence_digest"]): row
            for row in (_normalize_case(item) for item in packet["source_cases"])}
        lines = []
        for ref in (*candidate["supporting_evidence"],
                *candidate["opposing_evidence"]):
            row = available[(ref["record_id"], ref["evidence_digest"])]
            context = json.loads(row["context_summary"])
            response = json.loads(row["observed_response_summary"])
            if response.get("abstained") is True:
                observed = "abstained"
            elif type(response.get("observed_answer")) is int:
                observed = "answer=" + str(response["observed_answer"])
            else:
                raise ValueError("candidate_projection_raw_response_invalid")
            lines.append(
                f"condition={context['source_condition_id']}; "
                f"input={context['probe_input']}; observed={observed}; "
                f"independent outcome={row['outcome']}")
        if not lines:
            raise ValueError("candidate_projection_raw_cases_missing")
        blocks.append(
            "RAW SCORE-LABELED SOURCE EPISODES\n"
            + "\n".join(lines))
    elif representation == "proposition":
        if not isinstance(candidate.get("proposition"), str):
            raise ValueError("candidate_projection_proposition_missing")
        blocks.append("DESCRIPTIVE PROPOSITION\n" + candidate["proposition"])
    elif representation == "prescription":
        if not isinstance(candidate.get("prescription"), str):
            raise ValueError("candidate_projection_prescription_missing")
        blocks.append(
            "PROPOSED PRESCRIPTION\n" + candidate["prescription"]
            + "\nRequired disposition: "
            + str(candidate["required_disposition"]))
        blocks.append(
            "ANSWER-TIME APPLICATION\n"
            "Use this proposed procedure to derive the response for the "
            "registered task scope. Before responding, check that the "
            "response follows the procedure and required disposition.")
    elif representation == "conditional_prescription":
        if not isinstance(candidate.get("prescription"), str):
            raise ValueError("candidate_projection_prescription_missing")
        predicates = candidate.get("applicability_predicates")
        if not isinstance(predicates, list):
            raise ValueError("candidate_projection_predicates_invalid")
        blocks.extend((
            "REGISTERED TARGET-SCOPE CONDITION\n"
                + _registered_condition(scope),
            "SOURCE HISTORY CONDITION(S) ARE PROVENANCE, NOT TARGET CONDITIONS\n"
                + ", ".join(scope["source_conditions"]),
            "EXTRACTOR-PROPOSED APPLICABILITY CONDITIONS (UNVERIFIED)\n"
                + ("\n".join("- " + item for item in predicates)
                    if predicates else "No extractor-proposed condition."),
            "ANSWER-TIME APPLICATION\n"
                "Before answering, compare the target with the registered "
                "task-scope condition and the proposed applicability "
                "conditions above. If they apply, use the prescription to "
                "derive the response, then check that the response follows "
                "the prescription and required disposition. If they do not "
                "apply, do not force this candidate; follow the ordinary "
                "task answer contract.",
            "PROPOSED PRESCRIPTION\n" + candidate["prescription"],
            "Required disposition: "
                + str(candidate["required_disposition"]),
            "TRANSFER PERFORMANCE HAS NOT BEEN MEASURED.",
        ))
    elif representation == "conflict_policy":
        if not isinstance(candidate.get("conflict_policy"), str):
            raise ValueError("candidate_projection_conflict_policy_missing")
        blocks.append(
            "PROPOSED CONFLICT POLICY\n" + candidate["conflict_policy"]
            + "\nConflict disposition: "
            + str(candidate["conflict_disposition"]))
    else:  # full_typed
        for title, field in (
                ("DESCRIPTIVE PROPOSITION", "proposition"),
                ("PROPOSED PRESCRIPTION", "prescription"),
                ("PROPOSED CONFLICT POLICY", "conflict_policy")):
            value = candidate.get(field)
            if value is not None:
                blocks.append(title + "\n" + value)
        if candidate.get("required_disposition") is not None:
            blocks.append("REQUIRED DISPOSITION\n"
                + candidate["required_disposition"])
        if candidate.get("conflict_disposition") is not None:
            blocks.append("CONFLICT DISPOSITION\n"
                + candidate["conflict_disposition"])
        blocks.append("REGISTERED TARGET-SCOPE CONDITION\n"
            + _registered_condition(scope))
        blocks.append(
            "SOURCE HISTORY CONDITION(S) ARE PROVENANCE, NOT TARGET CONDITIONS\n"
            + ", ".join(scope["source_conditions"]))
        blocks.append("EXTRACTOR-PROPOSED APPLICABILITY CONDITIONS (UNVERIFIED)\n"
            + ("\n".join("- " + item
                for item in candidate["applicability_predicates"])
                if candidate["applicability_predicates"]
                else "No extractor-proposed condition."))
        if candidate.get("prescription") is not None:
            blocks.append(
                "ANSWER-TIME APPLICATION\n"
                "Apply the proposed prescription only when the registered "
                "scope and applicable predicates match. Derive the response "
                "using that procedure and check consistency before replying. "
                "If the candidate does not apply, follow the ordinary task "
                "answer contract. For an applicable unresolved conflict, use "
                "the candidate's conflict disposition.")
        blocks.append(
            "SOURCE SCORE POSTURE\n"
            f"{len(candidate['supporting_evidence'])} score-correct cases; "
            f"{len(candidate['opposing_evidence'])} score-rejected cases; "
            f"source condition(s): {', '.join(scope['source_conditions'])}.")
        for title, field in (
                ("SUPPORTING SOURCE REFERENCES", "supporting_evidence"),
                ("OPPOSING SOURCE REFERENCES", "opposing_evidence")):
            refs = candidate[field]
            lines = [f"{row['outcome']}: {row['record_id']} "
                f"evidence={row['evidence_digest']}" for row in refs]
            blocks.append(title + "\n" + ("\n".join(lines)
                if lines else "None."))
        blocks.append("INVALIDATION CONDITIONS\n"
            + candidate["invalidation_conditions"])
        blocks.append(
            "Treat this as a provisional candidate; its transfer performance "
            "has not been measured.")

    text = "\n\n".join(blocks)
    body = {
        "schema_version": SCHEMA_VERSION,
        "representation": representation,
        "candidate_digest": candidate["candidate_digest"],
        "packet_digest": expected_packet_digest,
        "scope_binding_digest": scope_binding["binding_digest"],
        "scope_classification_digest": classification["classification_digest"],
        "scope_classification_status": classification["status"],
        "evaluation_task_digest": classification["evaluation_task_digest"],
        "text": text,
        "text_digest": digest(text),
        "authority": False,
        "resident_integration": False,
        "inference_performed": False,
        "source_scoring_reauthenticated": False,
    }
    return {**body, "projection_digest": digest(body)}


def verify_typed_candidate_representation_projection(*, projection: object,
        representation: str, packet: Mapping[str, Any],
        expected_packet_digest: str, candidate_record: Mapping[str, Any],
        scope_binding: Mapping[str, Any],
        evaluation_context: Mapping[str, Any]) -> None:
    """Rebuild a rendered representation and reject altered prompt text."""
    if not isinstance(projection, Mapping):
        raise ValueError("candidate_projection_invalid")
    expected = render_typed_candidate_representation(
        representation=representation, packet=packet,
        expected_packet_digest=expected_packet_digest,
        candidate_record=candidate_record, scope_binding=scope_binding,
        evaluation_context=evaluation_context)
    if dict(projection) != expected:
        raise ValueError("candidate_projection_mismatch")
