"""Experimental, non-authoritative contract for typed experience candidates.

This workbench-only schema adapts the proposition/prescription distinction
and explicit applicability/refinement metadata to SentientOS evidence
lineage. It validates shape and digest integrity only. It does not establish
that an extracted statement is true, that its evidence applies to a new task,
or that any prescription should govern resident cognition.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from work.negative_guidance_intervention import digest


SCHEMA_VERSION = "sentientos.typed_developmental_candidate:v3"
_LEGACY_SCHEMA_VERSION = "sentientos.typed_developmental_candidate:v2"
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KINDS = {"proposition", "prescription", "conflict_policy"}
_DISPOSITIONS = {"answer", "abstain", "not_applicable"}
_CONFLICT_DISPOSITIONS = {"abstain", "surface_conflict"}
_TEXT_LIMITS = {
    "proposition": 1200,
    "prescription": 1200,
    "conflict_policy": 1200,
    "invalidation_conditions": 600,
}


def _bounded_text(value: object, *, field: str, limit: int,
        allow_empty: bool = False) -> str:
    if (not isinstance(value, str) or len(value) > limit
            or (not allow_empty and not value.strip())):
        raise ValueError("typed_candidate_" + field + "_invalid")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("typed_candidate_" + field + "_invalid") from None
    return value


def _text_list(value: object, *, field: str, maximum: int,
        minimum: int = 0, item_limit: int = 500) -> list[str]:
    if (not isinstance(value, list) or not minimum <= len(value) <= maximum
            or any(not isinstance(item, str) or not item.strip()
                or len(item) > item_limit for item in value)
            or len(set(value)) != len(value)):
        raise ValueError("typed_candidate_" + field + "_invalid")
    for item in value:
        try:
            item.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("typed_candidate_" + field + "_invalid") from None
    return list(value)


def _evidence_refs(value: object, *, field: str,
        allowed_outcomes: set[str]) -> list[dict[str, str]]:
    if not isinstance(value, list) or not 1 <= len(value) <= 16:
        raise ValueError("typed_candidate_" + field + "_invalid")
    normalized: list[dict[str, str]] = []
    identities: set[tuple[str, str]] = set()
    for row in value:
        if (not isinstance(row, Mapping)
                or set(row) != {"record_id", "record_digest", "score_digest",
                    "evidence_digest", "source_task_digest", "outcome"}
                or any(not isinstance(row.get(key), str)
                    for key in ("record_id", "record_digest", "score_digest",
                    "evidence_digest", "source_task_digest", "outcome"))
                or not row["record_id"] or len(row["record_id"]) > 256
                or _SHA256.fullmatch(row["record_digest"]) is None
                or _SHA256.fullmatch(row["score_digest"]) is None
                or _SHA256.fullmatch(row["evidence_digest"]) is None
                or _SHA256.fullmatch(row["source_task_digest"]) is None
                or row["outcome"] not in allowed_outcomes):
            raise ValueError("typed_candidate_" + field + "_invalid")
        try:
            row["record_id"].encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("typed_candidate_" + field + "_invalid") from None
        identity = (row["record_id"], row["evidence_digest"])
        if identity in identities:
            raise ValueError("typed_candidate_duplicate_" + field)
        identities.add(identity)
        normalized.append({key: row[key] for key in (
            "record_id", "record_digest", "score_digest", "evidence_digest",
            "source_task_digest", "outcome")})
    return normalized


def create_typed_development_candidate(*, kind: str,
        task_family_id: str,
        proposition: str | None,
        prescription: str | None,
        conflict_policy: str | None,
        conflict_disposition: str | None,
        applicability_predicates: list[str],
        required_disposition: str | None,
        supporting_evidence: list[Mapping[str, Any]],
        opposing_evidence: list[Mapping[str, Any]],
        invalidation_conditions: str,
        induction_method: str,
        _schema_version: str = SCHEMA_VERSION) -> dict[str, Any]:
    """Create a digest-bound candidate without granting it behavioral authority."""
    if (not isinstance(_schema_version, str)
            or _schema_version not in (SCHEMA_VERSION, _LEGACY_SCHEMA_VERSION)):
        raise ValueError("typed_candidate_schema_version_invalid")
    if not isinstance(kind, str) or kind not in _KINDS:
        raise ValueError("typed_candidate_kind_invalid")
    if (not isinstance(task_family_id, str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", task_family_id) is None):
        raise ValueError("typed_candidate_task_family_invalid")
    try:
        task_family_id.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("typed_candidate_task_family_invalid") from None
    if (required_disposition is not None
            and (not isinstance(required_disposition, str)
                or required_disposition not in _DISPOSITIONS)):
        raise ValueError("typed_candidate_disposition_invalid")
    if (conflict_disposition is not None
            and (not isinstance(conflict_disposition, str)
                or conflict_disposition not in _CONFLICT_DISPOSITIONS)):
        raise ValueError("typed_candidate_conflict_disposition_invalid")
    if (not isinstance(induction_method, str)
            or induction_method not in {
                "contrastive_extraction", "deterministic_fit", "human_authored"}):
        raise ValueError("typed_candidate_induction_method_invalid")

    fields: dict[str, str | None] = {}
    for field in ("proposition", "prescription", "conflict_policy"):
        value = locals()[field]
        fields[field] = None if value is None else _bounded_text(
            value, field=field, limit=_TEXT_LIMITS[field])
    if fields[kind] is None:
        raise ValueError("typed_candidate_kind_content_missing")
    if ((fields["prescription"] is None) != (required_disposition is None)):
        raise ValueError("typed_candidate_disposition_content_mismatch")
    if ((fields["conflict_policy"] is None)
            != (conflict_disposition is None)):
        raise ValueError("typed_candidate_conflict_disposition_mismatch")

    support = _evidence_refs(supporting_evidence,
        field="supporting_evidence",
        allowed_outcomes={"correct", "appropriate_abstention"})
    opposition = (_evidence_refs(opposing_evidence,
        field="opposing_evidence",
        allowed_outcomes=(
            {"wrong", "inappropriate_abstention"}
            if _schema_version == _LEGACY_SCHEMA_VERSION else
            {"wrong", "wrong_copied_input", "invalid_output",
                "inappropriate_abstention"}))
        if opposing_evidence else [])
    if {(row["record_id"], row["evidence_digest"]) for row in support}.intersection(
            (row["record_id"], row["evidence_digest"]) for row in opposition):
        raise ValueError("typed_candidate_evidence_roles_overlap")

    body: dict[str, Any] = {
        "schema_version": _schema_version,
        "kind": kind,
        "task_family_id": task_family_id,
        "proposition": fields["proposition"],
        "prescription": fields["prescription"],
        "conflict_policy": fields["conflict_policy"],
        "conflict_disposition": conflict_disposition,
        "applicability_predicates": _text_list(
            applicability_predicates, field="applicability_predicates",
            maximum=8, minimum=0, item_limit=500),
        "required_disposition": required_disposition,
        "supporting_evidence": support,
        "opposing_evidence": opposition,
        "invalidation_conditions": _bounded_text(invalidation_conditions,
            field="invalidation_conditions",
            limit=_TEXT_LIMITS["invalidation_conditions"]),
        "induction_method": induction_method,
        "semantic_validation_posture": "unverified_candidate",
        "authority": False,
        "resident_integration": False,
    }
    body["candidate_digest"] = digest(body)
    return body


def verify_typed_development_candidate(candidate: object) -> None:
    """Verify the serialized contract's exact shape and content digest only."""
    expected_fields = {
        "schema_version", "kind", "task_family_id", "proposition", "prescription",
        "conflict_disposition",
        "conflict_policy", "applicability_predicates", "required_disposition",
        "supporting_evidence", "opposing_evidence", "invalidation_conditions",
        "induction_method", "semantic_validation_posture", "authority",
        "resident_integration", "candidate_digest",
    }
    if (not isinstance(candidate, Mapping) or set(candidate) != expected_fields
            or candidate.get("schema_version") not in {
                SCHEMA_VERSION, _LEGACY_SCHEMA_VERSION}
            or not isinstance(candidate.get("kind"), str)
            or candidate.get("kind") not in _KINDS
            or (candidate.get("required_disposition") is not None
                and (not isinstance(candidate.get("required_disposition"), str)
                    or candidate.get("required_disposition") not in _DISPOSITIONS))
            or (candidate.get("conflict_disposition") is not None
                and (not isinstance(candidate.get("conflict_disposition"), str)
                    or candidate.get("conflict_disposition")
                        not in _CONFLICT_DISPOSITIONS))
            or candidate.get("semantic_validation_posture") != "unverified_candidate"
            or candidate.get("authority") is not False
            or candidate.get("resident_integration") is not False
            or not isinstance(candidate.get("candidate_digest"), str)
            or _SHA256.fullmatch(candidate["candidate_digest"]) is None):
        raise ValueError("typed_candidate_shape_invalid")
    try:
        rebuilt = create_typed_development_candidate(
            kind=candidate["kind"],
            task_family_id=candidate["task_family_id"],
            proposition=candidate["proposition"],
            prescription=candidate["prescription"],
            conflict_policy=candidate["conflict_policy"],
            conflict_disposition=candidate["conflict_disposition"],
            applicability_predicates=candidate["applicability_predicates"],
            required_disposition=candidate["required_disposition"],
            supporting_evidence=candidate["supporting_evidence"],
            opposing_evidence=candidate["opposing_evidence"],
            invalidation_conditions=candidate["invalidation_conditions"],
            induction_method=candidate["induction_method"],
            _schema_version=candidate["schema_version"],
        )
    except (TypeError, ValueError):
        raise ValueError("typed_candidate_content_invalid") from None
    if dict(candidate) != rebuilt:
        raise ValueError("typed_candidate_digest_mismatch")
