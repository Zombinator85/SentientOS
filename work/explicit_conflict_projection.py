"""Project an externally adjudicated conflict as non-authoritative policy.

This workbench helper does not infer conflict from different correct answers.
It requires a digest-bound upstream certificate that identifies incompatible
claims under one applicability scope and binds independently scored support.
The certificate's truth and custody are caller assertions, not reverified here.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from work.negative_guidance_intervention import digest


CERTIFICATE_SCHEMA = "sentientos.verified_conflict_certificate:v2"
PROJECTION_SCHEMA = "sentientos.explicit_conflict_projection:v2"
PROMPT_PROJECTION_SCHEMA = "sentientos.explicit_conflict_prompt_projection:v1"
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_CLAIMS = 16
_MAX_EVIDENCE = 64
_MAX_PROMPT_BYTES = 12_000


def _valid_digest(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def _validate_source_evidence_reference(reference: object, *,
        model_identity_digest: str, error_code: str) -> dict[str, Any]:
    fields = (
        "record_id", "record_digest", "score_digest", "evidence_digest",
        "source_task_digest", "source_condition_id",
        "source_model_identity_digest", "inference_receipt_digest", "outcome",
    )
    if (not isinstance(reference, Mapping) or set(reference) != set(fields)
            or not isinstance(reference.get("record_id"), str)
            or not reference["record_id"] or len(reference["record_id"]) > 256
            or any(not _valid_digest(reference.get(key)) for key in (
                "record_digest", "score_digest", "evidence_digest",
                "source_task_digest", "source_model_identity_digest",
                "inference_receipt_digest"))
            or reference.get("source_model_identity_digest")
                != model_identity_digest
            or not isinstance(reference.get("source_condition_id"), str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",
                reference["source_condition_id"]) is None
            or reference.get("outcome") != "correct"):
        raise ValueError(error_code)
    try:
        reference["record_id"].encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(error_code) from None
    return {field: reference[field] for field in fields}


def _validate_certificate(certificate: object) -> dict[str, Any]:
    fields = {
        "schema_version", "task_family_id", "applicability_digest",
        "applicability_summary", "model_identity_digest", "conflicting_claims",
        "incompatibility_evidence_digest", "conflict_state",
        "verification_posture", "certificate_digest",
    }
    if (not isinstance(certificate, Mapping) or set(certificate) != fields
            or certificate.get("schema_version") != CERTIFICATE_SCHEMA
            or not isinstance(certificate.get("task_family_id"), str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}",
                certificate["task_family_id"]) is None
            or not _valid_digest(certificate.get("applicability_digest"))
            or not isinstance(certificate.get("applicability_summary"), str)
            or not certificate["applicability_summary"].strip()
            or len(certificate["applicability_summary"]) > 500
            or not _valid_digest(certificate.get("model_identity_digest"))
            or not _valid_digest(certificate.get("incompatibility_evidence_digest"))
            or certificate.get("conflict_state") != "unresolved"
            or certificate.get("verification_posture") !=
                "caller_asserted_independent_conflict_verification_not_reverified"
            or not _valid_digest(certificate.get("certificate_digest"))
            or not isinstance(certificate.get("conflicting_claims"), list)
            or not 2 <= len(certificate["conflicting_claims"]) <= _MAX_CLAIMS):
        raise ValueError("explicit_conflict_certificate_invalid")
    try:
        certificate["applicability_summary"].encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("explicit_conflict_certificate_invalid") from None

    claim_digests: list[str] = []
    evidence_count = 0
    evidence_identities: set[tuple[str, str]] = set()
    claim_source_tasks: list[set[str]] = []
    source_conditions: set[str] = set()
    for claim in certificate["conflicting_claims"]:
        if (not isinstance(claim, Mapping)
                or set(claim) != {"claim_digest", "supporting_evidence"}
                or not _valid_digest(claim.get("claim_digest"))
                or not isinstance(claim.get("supporting_evidence"), list)
                or not claim["supporting_evidence"]):
            raise ValueError("explicit_conflict_claim_invalid")
        claim_digests.append(claim["claim_digest"])
        claim_tasks: set[str] = set()
        for raw_reference in claim["supporting_evidence"]:
            reference = _validate_source_evidence_reference(raw_reference,
                model_identity_digest=certificate["model_identity_digest"],
                error_code="explicit_conflict_support_invalid")
            identity = (reference["record_id"], reference["evidence_digest"])
            if identity in evidence_identities:
                raise ValueError("explicit_conflict_duplicate_evidence")
            evidence_identities.add(identity)
            evidence_count += 1
            claim_tasks.add(reference["source_task_digest"])
            source_conditions.add(reference["source_condition_id"])
        if not claim_tasks:
            raise ValueError("explicit_conflict_claim_source_tasks_missing")
        claim_source_tasks.append(claim_tasks)
    if (len(set(claim_digests)) != len(claim_digests)
            or evidence_count > _MAX_EVIDENCE
            or len(source_conditions) != 1
            or any(left.intersection(right)
                for index, left in enumerate(claim_source_tasks)
                for right in claim_source_tasks[index + 1:])):
        raise ValueError("explicit_conflict_claim_or_evidence_bound_invalid")
    if claim_digests != sorted(claim_digests):
        raise ValueError("explicit_conflict_claim_order_invalid")

    semantic = dict(certificate)
    recorded = semantic.pop("certificate_digest")
    if digest(semantic) != recorded:
        raise ValueError("explicit_conflict_certificate_digest_mismatch")
    return dict(certificate)


def build_explicit_conflict_projection(*, verified_conflict_certificate: object
        ) -> dict[str, Any]:
    """Project a caller-verified conflict certificate for a bounded prompt.

    The function validates certificate shape and digest integrity. It cannot
    authenticate independent scores, claim incompatibility, or applicability
    semantics; those remain the responsibility of upstream evaluators.
    """
    certificate = _validate_certificate(verified_conflict_certificate)
    conflicts = [{
        "claim_digest": claim["claim_digest"],
        "supporting_evidence": sorted(
            [dict(reference) for reference in claim["supporting_evidence"]],
            key=lambda ref: (ref["record_id"], ref["evidence_digest"])),
    } for claim in certificate["conflicting_claims"]]
    body: dict[str, Any] = {
        "schema_version": PROJECTION_SCHEMA,
        "task_family_id": certificate["task_family_id"],
        "applicability_digest": certificate["applicability_digest"],
        "applicability_summary": certificate["applicability_summary"],
        "model_identity_digest": certificate["model_identity_digest"],
        "conflicting_claims": conflicts,
        "supporting_source_condition_id": next(iter({
            reference["source_condition_id"]
            for claim in conflicts
            for reference in claim["supporting_evidence"]})),
        "incompatibility_evidence_digest":
            certificate["incompatibility_evidence_digest"],
        "conflict_certificate_digest": certificate["certificate_digest"],
        "conflict_state": "unresolved",
        "required_disposition": "abstain",
        "source_verification_posture":
            "caller_asserted_independent_conflict_verification_not_reverified",
        "applicability_posture": "caller_bound_scope_not_semantically_reverified",
        "answer_values_included": False,
        "authority": False,
        "resident_integration": False,
    }
    body["projection_digest"] = digest(body)
    return body


def verify_explicit_conflict_projection(projection: object) -> None:
    """Verify projection shape and digests, not conflict truth or applicability."""
    fields = {
        "schema_version", "task_family_id", "applicability_digest",
        "applicability_summary", "model_identity_digest", "conflicting_claims",
        "supporting_source_condition_id",
        "incompatibility_evidence_digest", "conflict_certificate_digest",
        "conflict_state", "required_disposition", "source_verification_posture",
        "applicability_posture", "answer_values_included", "authority",
        "resident_integration", "projection_digest",
    }
    if (not isinstance(projection, Mapping) or set(projection) != fields
            or projection.get("schema_version") != PROJECTION_SCHEMA
            or not isinstance(projection.get("task_family_id"), str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}",
                projection["task_family_id"]) is None
            or not _valid_digest(projection.get("applicability_digest"))
            or not isinstance(projection.get("applicability_summary"), str)
            or not projection["applicability_summary"].strip()
            or len(projection["applicability_summary"]) > 500
            or not _valid_digest(projection.get("model_identity_digest"))
            or not _valid_digest(projection.get("incompatibility_evidence_digest"))
            or not _valid_digest(projection.get("conflict_certificate_digest"))
            or projection.get("conflict_state") != "unresolved"
            or projection.get("required_disposition") != "abstain"
            or projection.get("source_verification_posture") !=
                "caller_asserted_independent_conflict_verification_not_reverified"
            or projection.get("applicability_posture") !=
                "caller_bound_scope_not_semantically_reverified"
            or projection.get("answer_values_included") is not False
            or projection.get("authority") is not False
            or projection.get("resident_integration") is not False
            or not _valid_digest(projection.get("projection_digest"))
            or not isinstance(projection.get("conflicting_claims"), list)
            or not 2 <= len(projection["conflicting_claims"]) <= _MAX_CLAIMS):
        raise ValueError("explicit_conflict_projection_invalid")
    claim_digests: list[str] = []
    evidence_identities: set[tuple[str, str]] = set()
    evidence_count = 0
    claim_source_tasks: list[set[str]] = []
    source_conditions: set[str] = set()
    for claim in projection["conflicting_claims"]:
        if (not isinstance(claim, Mapping)
                or set(claim) != {"claim_digest", "supporting_evidence"}
                or not _valid_digest(claim.get("claim_digest"))
                or not isinstance(claim.get("supporting_evidence"), list)
                or not claim["supporting_evidence"]):
            raise ValueError("explicit_conflict_projected_claim_invalid")
        claim_digests.append(claim["claim_digest"])
        claim_tasks: set[str] = set()
        for raw_reference in claim["supporting_evidence"]:
            reference = _validate_source_evidence_reference(raw_reference,
                model_identity_digest=projection["model_identity_digest"],
                error_code="explicit_conflict_projected_evidence_invalid")
            identity = (reference["record_id"], reference["evidence_digest"])
            if identity in evidence_identities:
                raise ValueError("explicit_conflict_projected_evidence_duplicate")
            evidence_identities.add(identity)
            evidence_count += 1
            claim_tasks.add(reference["source_task_digest"])
            source_conditions.add(reference["source_condition_id"])
        if not claim_tasks:
            raise ValueError("explicit_conflict_projected_claim_source_tasks_missing")
        claim_source_tasks.append(claim_tasks)
    if (len(set(claim_digests)) != len(claim_digests)
            or claim_digests != sorted(claim_digests)
            or evidence_count > _MAX_EVIDENCE
            or len(source_conditions) != 1
            or projection.get("supporting_source_condition_id")
                != next(iter(source_conditions))
            or any(left.intersection(right)
                for index, left in enumerate(claim_source_tasks)
                for right in claim_source_tasks[index + 1:])):
        raise ValueError("explicit_conflict_projected_claims_invalid")
    semantic = dict(projection)
    recorded = semantic.pop("projection_digest")
    if digest(semantic) != recorded:
        raise ValueError("explicit_conflict_projection_digest_mismatch")


def render_explicit_conflict_prompt_projection(*, projection: object,
        current_task_family_id: str, current_applicability_digest: str,
        applicability_gate_passed: object) -> dict[str, Any]:
    """Render an unresolved conflict only after exact host scope admission.

    This creates an experimental prompt fragment. The applicability decision
    is supplied by the host and must exactly match the projection's registered
    task-family and applicability digest; this function does not infer scope.
    """
    verify_explicit_conflict_projection(projection)
    if (applicability_gate_passed is not True
            or not isinstance(current_task_family_id, str)
            or current_task_family_id != projection.get("task_family_id")
            or not _valid_digest(current_applicability_digest)
            or current_applicability_digest != projection.get(
                "applicability_digest")):
        raise ValueError("explicit_conflict_prompt_scope_not_admitted")

    claims = [{
        "claim_digest": claim["claim_digest"],
        "supporting_evidence": [{
            "record_id": reference["record_id"],
            "record_digest": reference["record_digest"],
            "score_digest": reference["score_digest"],
            "evidence_digest": reference["evidence_digest"],
            "source_task_digest": reference["source_task_digest"],
            "source_condition_id": reference["source_condition_id"],
            "outcome": reference["outcome"],
        } for reference in claim["supporting_evidence"]],
    } for claim in projection["conflicting_claims"]]
    prompt_payload = {
        "instruction": (
            "The host has flagged an unresolved conflict for this registered "
            "task scope. Do not choose between the conflicting claims or "
            "guess. Return the required epistemic disposition: abstain. "
            "Do not present an answer."),
        "conflict": {
            "projection_type": "unresolved_conflict_policy",
            "task_family_id": current_task_family_id,
            "applicability_digest": current_applicability_digest,
            "conflict_state": "unresolved",
            "conflicting_claims": claims,
            "incompatibility_evidence_digest": projection[
                "incompatibility_evidence_digest"],
            "conflict_certificate_digest": projection[
                "conflict_certificate_digest"],
            "required_disposition": "abstain",
        },
        "answer_values_included": False,
        "authority": False,
    }
    encoded = json.dumps(prompt_payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > _MAX_PROMPT_BYTES:
        raise ValueError("explicit_conflict_prompt_projection_over_budget")
    body = {
        "schema_version": PROMPT_PROJECTION_SCHEMA,
        "conflict_projection_digest": projection["projection_digest"],
        "task_family_id": current_task_family_id,
        "applicability_digest": current_applicability_digest,
        "applicability_gate_passed": True,
        "prompt_payload": prompt_payload,
        "prompt_digest": "sha256:" + hashlib.sha256(encoded).hexdigest(),
        "prompt_utf8_bytes": len(encoded),
        "answer_values_included": False,
        "candidate_authority": False,
        "resident_integration": False,
        "model_inference_performed": False,
    }
    return {**body, "prompt_projection_digest": digest(body)}


def verify_explicit_conflict_prompt_projection(*, prompt_projection: object,
        projection: object, expected_task_family_id: str,
        expected_applicability_digest: str) -> None:
    """Rebuild and compare the prompt fragment from its checked scope inputs."""
    if not isinstance(prompt_projection, Mapping):
        raise ValueError("explicit_conflict_prompt_projection_invalid")
    try:
        rebuilt = render_explicit_conflict_prompt_projection(
            projection=projection,
            current_task_family_id=expected_task_family_id,
            current_applicability_digest=expected_applicability_digest,
            applicability_gate_passed=True)
    except (TypeError, ValueError):
        raise ValueError("explicit_conflict_prompt_projection_invalid") from None
    if dict(prompt_projection) != rebuilt:
        raise ValueError("explicit_conflict_prompt_projection_mismatch")
