"""Project answer-free context from a registered objective task family."""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
)
from work.negative_guidance_intervention import digest


CONTEXT_SCHEMA = "sentientos.registered_objective_task_family_context:v1"
EXPERIENCE_CONTEXT_SCHEMA = "sentientos.registered_task_family_experience_context:v1"
SOURCE_PROBE_EXPERIENCE_CONTEXT_SCHEMA = (
    "sentientos.registered_task_family_source_probe_experience_context:v1")
_CONTEXT_FIELDS = {
    "schema_version", "task_family_id", "task_kind", "transformation_class",
    "mapping_scope", "source_input_ranges", "target_input_ranges",
    "mapping_values_included", "target_probe_values_included",
    "task_answer_values_included", "context_digest",
}
_EXPERIENCE_CONTEXT_FIELDS = {
    "schema_version", "task_family_id", "task_kind", "transformation_class",
    "mapping_scope", "demonstration_input_ranges",
    "historical_probe_input_ranges", "future_target_input_ranges",
    "historical_evidence_role", "history_conditions_included",
    "mapping_values_included", "observed_response_values_included",
    "answer_keys_included", "future_target_probe_values_included",
    "future_task_digest_disjointness_required", "context_digest",
}
_SOURCE_PROBE_EXPERIENCE_CONTEXT_FIELDS = {
    "schema_version", "task_family_id", "task_kind", "transformation_class",
    "mapping_scope", "demonstration_input_ranges",
    "source_stage_scored_probe_ranges", "transfer_stage_scored_probe_ranges",
    "future_target_input_ranges", "historical_evidence_role",
    "history_conditions_included", "mapping_values_included",
    "observed_response_values_included", "answer_keys_included",
    "future_target_probe_values_included",
    "future_task_digest_disjointness_required", "context_digest",
}


def build_registered_task_family_context(task_family_id: str) -> dict[str, Any]:
    """Return registered task semantics without oracle parameters or probe values."""
    if not isinstance(task_family_id, str):
        raise ValueError("registered_task_family_context_unavailable")
    mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(task_family_id)
    ranges = FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES.get(task_family_id)
    if (mapping is None or ranges is None
            or len(ranges) != 2
            or any(not isinstance(row, tuple) or len(row) != 2
                or any(type(value) is not int for value in row)
                for row in ranges)):
        raise ValueError("registered_task_family_context_unavailable")

    body = {
        "schema_version": CONTEXT_SCHEMA,
        "task_family_id": task_family_id,
        "task_kind": "integer_input_output_prediction",
        "transformation_class": "fixed_integer_affine_mapping",
        "mapping_scope": "one_hidden_mapping_shared_within_registered_family",
        "source_input_ranges": [list(ranges[0])],
        "target_input_ranges": [list(ranges[1])],
        "mapping_values_included": False,
        "target_probe_values_included": False,
        "task_answer_values_included": False,
    }
    return {**body, "context_digest": digest(body)}


def verify_registered_task_family_context(value: object, *,
        expected_task_family_id: str) -> None:
    """Recompute context from the trusted registry and require exact equality."""
    if (not isinstance(value, Mapping) or set(value) != _CONTEXT_FIELDS
            or value.get("task_family_id") != expected_task_family_id):
        raise ValueError("registered_task_family_context_invalid")
    try:
        expected = build_registered_task_family_context(expected_task_family_id)
    except (TypeError, ValueError):
        raise ValueError("registered_task_family_context_invalid") from None
    if dict(value) != expected:
        raise ValueError("registered_task_family_context_digest_mismatch")


def build_registered_task_family_experience_context(
        task_family_id: str) -> dict[str, Any]:
    """Describe prior scored transfer probes separately from future targets."""
    base = build_registered_task_family_context(task_family_id)
    body = {
        "schema_version": EXPERIENCE_CONTEXT_SCHEMA,
        "task_family_id": task_family_id,
        "task_kind": base["task_kind"],
        "transformation_class": base["transformation_class"],
        "mapping_scope": base["mapping_scope"],
        "demonstration_input_ranges": base["source_input_ranges"],
        "historical_probe_input_ranges": base["target_input_ranges"],
        "future_target_input_ranges": base["target_input_ranges"],
        "historical_evidence_role": "independently_scored_prior_transfer_probes",
        "history_conditions_included": ["history_present", "history_withheld"],
        "mapping_values_included": False,
        "observed_response_values_included": True,
        "answer_keys_included": False,
        "future_target_probe_values_included": False,
        "future_task_digest_disjointness_required": True,
    }
    return {**body, "context_digest": digest(body)}


def verify_registered_task_family_experience_context(value: object, *,
        expected_task_family_id: str) -> None:
    """Recompute historical/future ranges from the trusted family registry."""
    if (not isinstance(value, Mapping)
            or set(value) != _EXPERIENCE_CONTEXT_FIELDS
            or value.get("schema_version") != EXPERIENCE_CONTEXT_SCHEMA
            or value.get("task_family_id") != expected_task_family_id):
        raise ValueError("registered_task_family_experience_context_invalid")
    try:
        expected = build_registered_task_family_experience_context(
            expected_task_family_id)
    except (TypeError, ValueError):
        raise ValueError("registered_task_family_experience_context_invalid") from None
    if dict(value) != expected:
        raise ValueError("registered_task_family_experience_context_digest_mismatch")


def build_registered_task_family_source_probe_experience_context(
        task_family_id: str) -> dict[str, Any]:
    """Separate source-range scoring, transfer scoring, and future targets."""
    base = build_registered_task_family_context(task_family_id)
    body = {
        "schema_version": SOURCE_PROBE_EXPERIENCE_CONTEXT_SCHEMA,
        "task_family_id": task_family_id,
        "task_kind": base["task_kind"],
        "transformation_class": base["transformation_class"],
        "mapping_scope": base["mapping_scope"],
        "demonstration_input_ranges": base["source_input_ranges"],
        "source_stage_scored_probe_ranges": base["source_input_ranges"],
        "transfer_stage_scored_probe_ranges": base["target_input_ranges"],
        "future_target_input_ranges": base["target_input_ranges"],
        "historical_evidence_role": (
            "independently_scored_source_and_transfer_stage_behavior"),
        "history_conditions_included": [
            "history_present", "history_withheld", "history_restored"],
        "mapping_values_included": False,
        "observed_response_values_included": True,
        "answer_keys_included": False,
        "future_target_probe_values_included": False,
        "future_task_digest_disjointness_required": True,
    }
    return {**body, "context_digest": digest(body)}


def verify_registered_task_family_source_probe_experience_context(
        value: object, *, expected_task_family_id: str) -> None:
    """Recompute source/transfer/target range roles from the family registry."""
    if (not isinstance(value, Mapping)
            or set(value) != _SOURCE_PROBE_EXPERIENCE_CONTEXT_FIELDS
            or value.get("schema_version") !=
                SOURCE_PROBE_EXPERIENCE_CONTEXT_SCHEMA
            or value.get("task_family_id") != expected_task_family_id):
        raise ValueError("registered_source_probe_experience_context_invalid")
    try:
        expected = build_registered_task_family_source_probe_experience_context(
            expected_task_family_id)
    except (TypeError, ValueError):
        raise ValueError("registered_source_probe_experience_context_invalid") from None
    if dict(value) != expected:
        raise ValueError("registered_source_probe_experience_context_digest_mismatch")


def build_variable_mapping_source_experience_context(
        task_family_id: str, source_cases: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Bind variable-mapping source episodes without assuming one shared map."""
    if task_family_id != "integer_affine_prediction" or not isinstance(
            source_cases, list) or len(source_cases) < 2:
        raise ValueError("variable_mapping_source_context_inputs_invalid")
    by_task: dict[str, list[int]] = {}
    for case in source_cases:
        if not isinstance(case, Mapping):
            raise ValueError("variable_mapping_source_context_case_invalid")
        try:
            context = json.loads(case["context_summary"])
        except (KeyError, TypeError, json.JSONDecodeError):
            raise ValueError("variable_mapping_source_context_case_invalid") from None
        task_digest = case.get("source_task_digest")
        probe = context.get("probe_input")
        if (context.get("task_family_id") != task_family_id
                or context.get("source_task_digest") != task_digest
                or context.get("source_condition_id") != "history_present"
                or not isinstance(task_digest, str)
                or len(task_digest) != 71 or not task_digest.startswith("sha256:")
                or type(probe) is not int):
            raise ValueError("variable_mapping_source_context_case_scope_invalid")
        by_task.setdefault(task_digest, []).append(probe)
    if len(by_task) < 2:
        raise ValueError("variable_mapping_source_context_requires_distinct_tasks")
    source_tasks = [{
        "source_task_digest": task_digest,
        "source_probe_input_range": [min(probes), max(probes)],
        "source_probe_count": len(probes),
    } for task_digest, probes in sorted(by_task.items())]
    body = {
        "schema_version": "sentientos.variable_mapping_source_experience_context:v1",
        "task_family_id": task_family_id,
        "task_kind": "integer_input_output_prediction",
        "transformation_class": "integer_affine_mapping",
        "mapping_scope": "one_hidden_mapping_per_source_task_digest",
        "source_tasks": source_tasks,
        "historical_evidence_role": "independently_scored_source_stage_probes",
        "history_conditions_included": ["history_present"],
        "mapping_values_included": False,
        "observed_response_values_included": True,
        "answer_keys_included": False,
        "future_target_probe_values_included": False,
        "future_target_task_digest_disjointness_required": True,
    }
    return {**body, "context_digest": digest(body)}


def verify_variable_mapping_source_experience_context(value: object, *,
        expected_task_family_id: str,
        source_cases: list[Mapping[str, Any]]) -> None:
    """Rebuild the per-task source scope from cases and require exact equality."""
    if not isinstance(value, Mapping):
        raise ValueError("variable_mapping_source_context_invalid")
    try:
        expected = build_variable_mapping_source_experience_context(
            expected_task_family_id, source_cases)
    except (TypeError, ValueError):
        raise ValueError("variable_mapping_source_context_invalid") from None
    if dict(value) != expected:
        raise ValueError("variable_mapping_source_context_digest_mismatch")
