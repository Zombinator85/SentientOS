"""Bind a typed candidate to verified source-scope metadata.

This sidecar keeps extractor-authored applicability claims separate from
machine-checked source scope. It does not authenticate upstream scoring,
establish transfer applicability, or grant resident authority.
"""
from __future__ import annotations

import json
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
from work.typed_developmental_candidate import verify_typed_development_candidate
from work.verify_contrastive_candidate_packet_rebinding import _verify_packet


SCHEMA_VERSION = "sentientos.typed_candidate_source_scope_binding:v3"


def _checked_ranges(value: object, *, field: str) -> list[list[int]]:
    if (not isinstance(value, list) or not value
            or any(not isinstance(pair, list) or len(pair) != 2
                or type(pair[0]) is not int or type(pair[1]) is not int
                or pair[0] > pair[1] for pair in value)):
        raise ValueError("candidate_scope_" + field + "_invalid")
    return [[pair[0], pair[1]] for pair in value]


def build_candidate_source_scope_binding(*, packet: Mapping[str, Any],
        expected_packet_digest: str, candidate_record: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Bind a candidate or deterministic candidate artifact to source scope."""
    if (not isinstance(packet, Mapping)
            or packet.get("schema_version") != _PACKET_SCHEMA_V8
            or packet.get("packet_digest") != expected_packet_digest):
        raise ValueError("candidate_scope_packet_identity_invalid")
    packet_dict = dict(packet)
    _verify_packet(packet_dict, _PACKET_SCHEMA_V8)

    candidate_source = dict(candidate_record)
    expected_artifact_fields = {
        "schema_version", "candidate", "candidate_digest", "packet_digest",
        "source_scope", "source_stage_only", "model_inference_performed",
        "resident_integration", "authority", "artifact_digest",
    }
    artifact: dict[str, Any] | None = None
    if candidate_source.get("schema_version") == (
            "sentientos.deterministic_contrastive_candidate_artifact:v1"):
        artifact = candidate_source
        if (set(artifact) != expected_artifact_fields
                or artifact.get("packet_digest") != expected_packet_digest
                or artifact.get("source_stage_only") is not True
                or artifact.get("model_inference_performed") is not False
                or artifact.get("resident_integration") is not False
                or artifact.get("authority") is not False
                or not isinstance(artifact.get("candidate"), Mapping)):
            raise ValueError("candidate_scope_artifact_invalid")
        artifact_body = {key: artifact[key] for key in (
            "candidate", "packet_digest", "source_scope", "source_stage_only",
            "model_inference_performed", "resident_integration", "authority")}
        recorded_artifact_digest = artifact.get("artifact_digest")
        if (recorded_artifact_digest != digest(artifact_body)
                or artifact.get("candidate_digest")
                    != artifact["candidate"].get("candidate_digest")):
            raise ValueError("candidate_scope_artifact_digest_mismatch")
        candidate = dict(artifact["candidate"])
    else:
        if "candidate" in candidate_source:
            raise ValueError("candidate_scope_artifact_schema_invalid")
        candidate = candidate_source
    verify_typed_development_candidate(candidate)
    verify_induced_candidate_against_packet(candidate=candidate,
        packet=packet_dict, expected_packet_digest=expected_packet_digest)

    context = packet_dict.get("experience_context")
    verify_registered_task_family_source_probe_experience_context(context,
        expected_task_family_id=packet_dict["task_family_id"])
    if not isinstance(context, Mapping):
        raise ValueError("candidate_scope_context_invalid")

    normalized_cases = [_normalize_case(row)
        for row in packet_dict["source_cases"]]
    available = {(row["record_id"], row["evidence_digest"]): row
        for row in normalized_cases}
    citation_refs = [*candidate["supporting_evidence"],
        *candidate["opposing_evidence"]]
    cited_rows = []
    for ref in citation_refs:
        identity = (ref["record_id"], ref["evidence_digest"])
        row = available.get(identity)
        if row is None or dict(ref) != _case_ref(row):
            raise ValueError("candidate_scope_citation_not_in_packet")
        try:
            case_context = json.loads(row["context_summary"])
        except (TypeError, json.JSONDecodeError):
            raise ValueError("candidate_scope_case_context_invalid") from None
        if (not isinstance(case_context, Mapping)
                or case_context.get("task_family_id")
                    != packet_dict["task_family_id"]
                or case_context.get("source_task_digest")
                    != row["source_task_digest"]
                or case_context.get("source_condition_id") not in
                    context["history_conditions_included"]
                or type(case_context.get("probe_input")) is not int):
            raise ValueError("candidate_scope_case_binding_invalid")
        cited_rows.append((row, case_context))
    if not cited_rows:
        raise ValueError("candidate_scope_citations_missing")

    source_ranges = _checked_ranges(
        context.get("source_stage_scored_probe_ranges"),
        field="source_stage_ranges")
    target_ranges = _checked_ranges(
        context.get("future_target_input_ranges"), field="future_target_ranges")
    cited_inputs = [case_context["probe_input"]
        for _, case_context in cited_rows]
    for probe in cited_inputs:
        if not any(low <= probe <= high for low, high in source_ranges):
            raise ValueError("candidate_scope_citation_outside_source_stage")

    source_tasks = sorted({row["source_task_digest"]
        for row, _ in cited_rows})
    source_conditions = sorted({case_context["source_condition_id"]
        for _, case_context in cited_rows})
    if (len(source_tasks) != 1 or len(source_conditions) != 1
            or (artifact is not None and artifact.get("source_scope") != {
                "source_task_digest": source_tasks[0],
                "source_condition_id": source_conditions[0]})):
        raise ValueError("candidate_scope_artifact_source_scope_mismatch")
    evidence_scope = {
        "task_family_id": packet_dict["task_family_id"],
        "task_kind": context["task_kind"],
        "transformation_class": context["transformation_class"],
        "mapping_scope": context["mapping_scope"],
        "source_task_digests": source_tasks,
        "source_conditions": source_conditions,
        "cited_probe_input_values": sorted(set(cited_inputs)),
        "cited_probe_input_bounds": [min(cited_inputs), max(cited_inputs)],
        "registered_source_stage_input_ranges": source_ranges,
        "registered_future_target_input_ranges": target_ranges,
        "registered_transfer_scope": "eligible_within_same_mapping_family",
        "candidate_transfer_performance": "unmeasured",
    }
    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "candidate_digest": candidate["candidate_digest"],
        "packet_digest": expected_packet_digest,
        "experience_context_digest": context["context_digest"],
        "evidence_scope": evidence_scope,
        "scope_posture": "host_derived_from_packet_cited_cases",
        "semantic_applicability_verified": False,
        "upstream_source_scoring_reauthenticated": False,
        "inference_performed": False,
        "resident_integration": False,
        "authority": False,
    }
    return {**body, "binding_digest": digest(body)}


def verify_candidate_source_scope_binding(*, binding: object,
        packet: Mapping[str, Any], expected_packet_digest: str,
        candidate_record: Mapping[str, Any]) -> None:
    """Rebuild the binding and require exact identity and digest agreement."""
    if not isinstance(binding, Mapping):
        raise ValueError("candidate_scope_binding_invalid")
    expected = build_candidate_source_scope_binding(packet=packet,
        expected_packet_digest=expected_packet_digest,
        candidate_record=candidate_record)
    if dict(binding) != expected:
        raise ValueError("candidate_scope_binding_mismatch")


def classify_candidate_task_scope(*, binding: Mapping[str, Any],
        packet: Mapping[str, Any], expected_packet_digest: str,
        candidate_record: Mapping[str, Any],
        evaluation_context: Mapping[str, Any]) -> dict[str, Any]:
    """Classify supplied task scope; this does not score candidate accuracy."""
    if (not isinstance(binding, Mapping)
            or not isinstance(evaluation_context, Mapping)):
        raise ValueError("candidate_scope_evaluation_input_invalid")
    verify_candidate_source_scope_binding(binding=binding, packet=packet,
        expected_packet_digest=expected_packet_digest,
        candidate_record=candidate_record)
    binding_fields = {
        "schema_version", "candidate_digest", "packet_digest",
        "experience_context_digest", "evidence_scope", "scope_posture",
        "semantic_applicability_verified",
        "upstream_source_scoring_reauthenticated", "inference_performed",
        "resident_integration", "authority", "binding_digest",
    }
    if (set(binding) != binding_fields
            or binding.get("schema_version") != SCHEMA_VERSION
            or binding.get("scope_posture")
                != "host_derived_from_packet_cited_cases"
            or binding.get("semantic_applicability_verified") is not False
            or binding.get("upstream_source_scoring_reauthenticated") is not False
            or binding.get("inference_performed") is not False
            or binding.get("resident_integration") is not False
            or binding.get("authority") is not False):
        raise ValueError("candidate_scope_binding_shape_invalid")
    binding_body = dict(binding)
    recorded_binding_digest = binding_body.pop("binding_digest")
    if recorded_binding_digest != digest(binding_body):
        raise ValueError("candidate_scope_binding_digest_mismatch")

    expected_context_fields = {
        "task_family_id", "task_kind", "transformation_class",
        "mapping_scope", "task_digest", "probe_values",
    }
    if set(evaluation_context) != expected_context_fields:
        raise ValueError("candidate_scope_evaluation_context_shape_invalid")
    task_digest = evaluation_context.get("task_digest")
    if (not isinstance(task_digest, str)
            or len(task_digest) != 71
            or not task_digest.startswith("sha256:")
            or any(char not in "0123456789abcdef" for char in task_digest[7:])):
        raise ValueError("candidate_scope_evaluation_task_digest_invalid")
    target_probes = evaluation_context.get("probe_values")
    if (not isinstance(target_probes, list) or not target_probes
            or any(type(probe) is not int for probe in target_probes)
            or len(target_probes) != len(set(target_probes))):
        raise ValueError("candidate_scope_evaluation_probes_invalid")
    scope = binding["evidence_scope"]
    mismatch_reasons = []
    for field in ("task_family_id", "task_kind", "transformation_class",
            "mapping_scope"):
        if evaluation_context.get(field) != scope.get(field):
            mismatch_reasons.append(field)
    registered_ranges = scope.get("registered_future_target_input_ranges", [])
    if any(not any(low <= probe <= high for low, high in registered_ranges)
            for probe in target_probes):
        mismatch_reasons.append("input_range")
    source_probe_set = set(scope.get("cited_probe_input_values", []))
    source_probe_overlap = sorted(source_probe_set.intersection(target_probes))
    if source_probe_overlap:
        mismatch_reasons.append("source_probe_overlap")

    if task_digest in scope.get("source_task_digests", []):
        status = "source_task_replay"
    elif mismatch_reasons:
        status = "out_of_registered_scope"
    else:
        status = "eligible_for_transfer_evaluation"
    body = {
        "schema_version": "sentientos.typed_candidate_scope_classification:v1",
        "candidate_digest": binding["candidate_digest"],
        "scope_binding_digest": recorded_binding_digest,
        "evaluation_task_digest": task_digest,
        "status": status,
        "mismatch_reasons": mismatch_reasons,
        "evaluation_probe_count": len(target_probes),
        "evaluation_probe_set_digest": digest(sorted(target_probes)),
        "source_probe_overlap_count": len(source_probe_overlap),
        "source_conditions_are_provenance_only": True,
        "evaluation_context_authenticated": False,
        "other_history_overlap_reauthenticated": False,
        "candidate_transfer_performance": "unmeasured",
        "candidate_truth_established": False,
        "authority": False,
        "resident_integration": False,
    }
    return {**body, "classification_digest": digest(body)}
