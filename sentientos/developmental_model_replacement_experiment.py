"""Controlled same-context cognitive-model replacement observations.

This module owns evidence, not model activation.  Callers supply two already
governed endpoints; the experiment never changes either endpoint or any memory.
"""
from __future__ import annotations

import json
import hashlib
import hmac
import math
import os
import random
import re
import secrets
import stat
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Protocol, Sequence, cast

from .local_model_authority import digest_payload
from .persistent_epistemic_state import validate_cognitive_projection
from .self_model_lineage import (
    LINEAGE_ORDERING_RULE, build_lineage_manifest,
    explicit_lineage_components, valid_projection_claim_omission,
    valid_projection_lineage_omission,
)
from .longitudinal_self_model import (
    LEGACY_PROJECTION_SCHEMA, OLDER_PROJECTION_SCHEMA,
    PREVIOUS_PROJECTION_SCHEMA, PROJECTION_SCHEMA,
)
from .developmental_model_replacement_conditions import (
    CONDITION_ORDER, COUNTERBALANCED_CONDITION_ORDERS)
from .objective_task_family_registry import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
    ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_SOURCE_NEAR_TRANSFER_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
)
from .windows_handle_custody import (
    WindowsHandleCustodyError,
    ensure_private_child_directory,
    observe_private_directory_identity,
    read_regular_files,
)
from .windows_peer_replay_custody import (
    WindowsReplayCustodyError,
    publish_immutable_replay_bytes,
)

PURPOSE = "resident_developmental_model_replacement_experiment"
CONTEXT_SCHEMA = "sentientos.developmental_model_replacement_context:v1"
CONTEXT_SCHEMA_V2 = "sentientos.developmental_model_replacement_context:v2"
CONTEXT_SCHEMA_V3 = "sentientos.developmental_model_replacement_context:v3"
CONTEXT_BINDING_SCHEMA = "sentientos.developmental_model_replacement_context_binding:v1"
CONTEXT_BINDING_SCHEMA_V2 = "sentientos.developmental_model_replacement_context_binding:v2"
CONTEXT_BINDING_SCHEMA_V3 = "sentientos.developmental_model_replacement_context_binding:v3"
PROVENANCE_SCHEMA = "sentientos.model_development_provenance:v1"
PROTOCOL_SCHEMA = "sentientos.developmental_model_replacement_protocol:v1"
RUN_SCHEMA = "sentientos.developmental_model_replacement_run:v2"
LEGACY_CONDITION_START_SCHEMA = "sentientos.developmental_model_replacement_condition_start:v1"
POSITION_CONDITION_START_SCHEMA = "sentientos.developmental_model_replacement_condition_start:v2"
CONDITION_START_SCHEMA = "sentientos.developmental_model_replacement_condition_start:v3"
CONDITION_RESULT_SCHEMA = "sentientos.developmental_model_replacement_condition_result:v1"
MAX_PROVENANCE_ARTIFACT_BYTES = 262_144
MAX_PROVENANCE_CLAIMS = 128
MAX_PROTOCOL_ARTIFACT_BYTES = 1_048_576
MAX_CONTEXT_ARTIFACT_BYTES = 2_097_152
MAX_RUN_ARTIFACT_BYTES = 4_194_304
MAX_CONDITION_ARTIFACT_BYTES = 1_048_576
MAX_WORLD_STATE_PROJECTION_RECORDS = 48
FAMILY_TASK_SCHEMA_V3 = "sentientos.affine_prediction_task_family_suite:v3"
FAMILY_TASK_SCHEMA_V4 = "sentientos.affine_prediction_task_family_suite:v4"
FAMILY_TASK_SCHEMA_V5 = "sentientos.affine_prediction_task_family_suite:v5"
FAMILY_TASK_SCHEMA_V6 = "sentientos.affine_prediction_task_family_suite:v6"
FAMILY_TASK_SCHEMA_V7 = "sentientos.affine_prediction_task_family_suite:v7"
FAMILY_TASK_SCHEMA_V8 = "sentientos.affine_prediction_task_family_suite:v8"
FAMILY_TASK_SCHEMA_V9 = "sentientos.affine_prediction_task_family_suite:v9"
OBJECTIVE_SOURCE_FEEDBACK_POLICY = (
    "deterministic_source_evaluator_feedback_after_attempt:v1")
MODULAR_RESIDUE_TASK_SCHEMA_V1 = (
    "sentientos.modular_residue_prediction_task_suite:v1")
MODULAR_RESIDUE_TASK_FAMILY = "integer_modular_residue_classification"
TASK_RESPONSE_CONTRACT_V1 = "sentientos.integer_prediction_response:v1"
TASK_RESPONSE_CONTRACT_EVIDENCE_V2 = (
    "sentientos.integer_prediction_response_with_inferred_relation:v2")
TASK_RESPONSE_CONTRACT_EVIDENCE_V3 = (
    "sentientos.integer_prediction_response_per_probe_confidence:v3")
TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4 = (
    "sentientos.integer_prediction_response_actionability_diagnostic:v4")
# These public descriptors bind the low-entropy task to a private nonce. Legacy
# descriptors without one of these explicit postures remain cognition-ineligible.
SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES = frozenset({
    "salted_private_oracle_commitment:v1",
    "salted_private_oracle_commitment:v2",
    "salted_private_oracle_commitment:v3",
    "salted_private_oracle_commitment:v4",
})
OBJECTIVE_TASK_CONTRACT_BY_SCHEMA = MappingProxyType({
    "sentientos.affine_prediction_task:v1": (
        "affine_integer_prediction", "single_integer"),
    "sentientos.affine_prediction_task_suite:v2": (
        "affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V3: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V4: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V5: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V6: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V7: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V8: ("affine_integer_prediction", "integer_suite"),
    FAMILY_TASK_SCHEMA_V9: ("affine_integer_prediction", "integer_suite"),
    MODULAR_RESIDUE_TASK_SCHEMA_V1: (
        "integer_modular_residue_classification", "integer_suite"),
})
OBJECTIVE_INTEGER_SUITE_SCHEMAS = frozenset({
    "sentientos.affine_prediction_task_suite:v2",
    FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5,
    FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8,
    FAMILY_TASK_SCHEMA_V9,
    MODULAR_RESIDUE_TASK_SCHEMA_V1})
OBJECTIVE_PROBE_RESULT_TASK_SCHEMAS = frozenset({
    FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5,
    FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8,
    FAMILY_TASK_SCHEMA_V9,
    MODULAR_RESIDUE_TASK_SCHEMA_V1})


def _is_objective_integer_suite(schema: object) -> bool:
    return schema in OBJECTIVE_INTEGER_SUITE_SCHEMAS


def _has_objective_probe_results(schema: object) -> bool:
    return schema in OBJECTIVE_PROBE_RESULT_TASK_SCHEMAS


def _response_contract_version_from_descriptor(
        descriptor: Mapping[str, Any] | None) -> int:
    """Reconstruct the response schema from its plan-bound public descriptor."""
    if not isinstance(descriptor, Mapping):
        return 1
    schema = descriptor.get("response_schema_version")
    if schema is None:
        return 1
    if schema == TASK_RESPONSE_CONTRACT_EVIDENCE_V2:
        return 2
    if schema == TASK_RESPONSE_CONTRACT_EVIDENCE_V3:
        return 3
    if schema == TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4:
        return 4
    raise DevelopmentalModelReplacementError(
        "objective_task_response_contract_invalid")
VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY = "integer_affine_prediction"
def _prior_cognition_bindings(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and expose exact prior cognitive projections frozen in context."""
    self_model = payload.get("prior_self_model")
    epistemic = payload.get("prior_epistemic_state")
    tick_id, current_tick = payload.get("tick_id"), payload.get("current_tick")
    if self_model is not None or epistemic is not None:
        if (not isinstance(tick_id, str) or not tick_id or type(current_tick) is not int
                or current_tick < 0):
            raise DevelopmentalModelReplacementError("prior_cognition_tick_binding_invalid")
    result: dict[str, Any] = {
        "prior_self_model_projection_id": None,
        "prior_self_model_projection_digest": None,
        "prior_self_model_source_tick": None,
        "prior_epistemic_projection_id": None,
        "prior_epistemic_projection_digest": None,
        "prior_epistemic_source_tick": None,
        "prior_epistemic_state_ids": [],
        "prior_epistemic_state_digests": [],
        "prior_cognitive_context_posture": "not_bound",
    }
    bound = 0
    if self_model is not None:
        if not isinstance(self_model, Mapping):
            raise DevelopmentalModelReplacementError("prior_self_model_binding_invalid")
        semantic = {key: value for key, value in self_model.items()
            if key not in {"projection_id", "projection_digest"}}
        projection_schema = self_model.get("schema")
        if projection_schema not in {LEGACY_PROJECTION_SCHEMA,
                OLDER_PROJECTION_SCHEMA, PREVIOUS_PROJECTION_SCHEMA,
                PROJECTION_SCHEMA}:
            raise DevelopmentalModelReplacementError(
                "prior_self_model_projection_schema_invalid")
        claims = self_model.get("selected_claims")
        if projection_schema in {OLDER_PROJECTION_SCHEMA,
                PREVIOUS_PROJECTION_SCHEMA, PROJECTION_SCHEMA}:
            if (not isinstance(claims, (list, tuple))
                    or any(not isinstance(claim, Mapping) for claim in claims)
                    or any(not isinstance(claim.get(field), (list, tuple))
                        for claim in claims
                        for field in ("supersedes", "superseded_by"))):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_lineage_invalid")
            try:
                explicit_lineage_components(claims)
            except (KeyError, TypeError, ValueError) as exc:
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_lineage_invalid") from exc
            omitted_lineage_groups = self_model.get("omitted_lineage_groups", ())
            if (not isinstance(omitted_lineage_groups, (list, tuple))
                    or len(omitted_lineage_groups) > 256
                    or any(not valid_projection_lineage_omission(group)
                        for group in omitted_lineage_groups)):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_lineage_omissions_invalid")
            selected_ids_for_lineage = {claim.get("claim_id") for claim in claims}
            seen_lineage_omitted_ids: set[str] = set()
            for group in omitted_lineage_groups:
                group_ids = set(group["claim_ids"])
                if (group_ids & selected_ids_for_lineage
                        or group_ids & seen_lineage_omitted_ids):
                    raise DevelopmentalModelReplacementError(
                        "prior_self_model_lineage_omissions_invalid")
                seen_lineage_omitted_ids.update(group_ids)
        if projection_schema in {LEGACY_PROJECTION_SCHEMA,
                OLDER_PROJECTION_SCHEMA}:
            raw_lineage_groups = self_model.get("lineage_groups", ())
            if (self_model.get("lineage_ordering_rule") is not None
                    or raw_lineage_groups not in ((), [])
                    or self_model.get("lineage_groups_digest") is not None):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_projection_schema_invalid")
            for key in ("lineage_ordering_rule", "lineage_groups",
                    "lineage_groups_digest"):
                semantic.pop(key, None)
        if projection_schema == LEGACY_PROJECTION_SCHEMA:
            raw_lineage_omissions = self_model.get("omitted_lineage_groups", ())
            if raw_lineage_omissions not in ((), []):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_projection_schema_invalid")
        if projection_schema != PROJECTION_SCHEMA:
            raw_claim_omissions = self_model.get("omitted_claims", ())
            if raw_claim_omissions not in ((), []):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_projection_schema_invalid")
            semantic.pop("omitted_claims", None)
        if semantic.get("relevance_query_digest") is None:
            semantic.pop("relevance_query_digest", None)
        if not semantic.get("omitted_conflict_groups"):
            semantic.pop("omitted_conflict_groups", None)
        if not semantic.get("omitted_lineage_groups"):
            semantic.pop("omitted_lineage_groups", None)
        if (projection_schema == LEGACY_PROJECTION_SCHEMA
                and self_model.get("omitted_lineage_groups")):
            raise DevelopmentalModelReplacementError(
                "prior_self_model_projection_schema_invalid")
        claim_ids, claim_digests = self_model.get("selected_claim_ids"), self_model.get("selected_claim_digests")
        authority = self_model.get("authority")
        calculated = _digest(semantic)
        if projection_schema in {PREVIOUS_PROJECTION_SCHEMA, PROJECTION_SCHEMA}:
            try:
                expected_lineage_groups = build_lineage_manifest(claims)
            except (KeyError, TypeError, ValueError) as exc:
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_lineage_invalid") from exc
            raw_lineage_groups = self_model.get("lineage_groups")
            if (not isinstance(raw_lineage_groups, (list, tuple))
                    or self_model.get("lineage_ordering_rule") != LINEAGE_ORDERING_RULE
                    or tuple(raw_lineage_groups) != expected_lineage_groups
                    or self_model.get("lineage_groups_digest")
                        != _digest(list(expected_lineage_groups))):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_lineage_binding_invalid")
        if projection_schema == PROJECTION_SCHEMA:
            omitted_claims = self_model.get("omitted_claims")
            if (not isinstance(omitted_claims, (list, tuple))
                    or len(omitted_claims) > 256
                    or any(not valid_projection_claim_omission(item)
                        for item in omitted_claims)
                    or not isinstance(claim_ids, (list, tuple))
                    or any(not isinstance(item, str) or not item
                        for item in claim_ids)
                    or len({item["claim_id"] for item in omitted_claims})
                        != len(omitted_claims)
                    or {item["claim_id"] for item in omitted_claims}
                        & set(claim_ids)):
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_claim_omissions_invalid")
            grouped_omissions: set[str] = set()
            for field in ("omitted_conflict_groups", "omitted_lineage_groups"):
                groups = self_model.get(field, ())
                if (not isinstance(groups, (list, tuple))
                        or any(not isinstance(group, Mapping)
                            or not isinstance(group.get("claim_ids"), (list, tuple))
                            or any(not isinstance(item, str) or not item
                                for item in group.get("claim_ids", ()))
                            for group in groups)):
                    raise DevelopmentalModelReplacementError(
                        "prior_self_model_group_omissions_invalid")
                seen_in_category: set[str] = set()
                for group in groups:
                    group_ids = set(group["claim_ids"])
                    if seen_in_category & group_ids:
                        raise DevelopmentalModelReplacementError(
                            "prior_self_model_group_omissions_overlap")
                    seen_in_category.update(group_ids)
                    grouped_omissions.update(group_ids)
            if grouped_omissions & {item["claim_id"] for item in omitted_claims}:
                raise DevelopmentalModelReplacementError(
                    "prior_self_model_claim_omission_overlap")
        if (self_model.get("projection_digest") != calculated
                or self_model.get("projection_id") != "cognitive-self-model-" + calculated[7:31]
                or not isinstance(self_model.get("source_tick"), str)
                or self_model.get("source_tick") == tick_id
                or not isinstance(claims, (list, tuple)) or len(claims) > 64
                or any(not isinstance(item, Mapping) for item in claims)
                or not isinstance(claim_ids, (list, tuple))
                or not isinstance(claim_digests, (list, tuple)) or len(claim_ids) > 64
                or len(claim_ids) != len(claim_digests)
                or tuple(claim_ids) != tuple(str(item.get("claim_id", "")) for item in claims)
                or tuple(claim_digests) != tuple(str(item.get("semantic_digest", "")) for item in claims)
                or not isinstance(authority, Mapping) or any(authority.values())
                or self_model.get("current_truth") is not False
                or self_model.get("read_only") is not True
                or self_model.get("derived_evidence") is not True
                or self_model.get("interpretation") is not False):
            raise DevelopmentalModelReplacementError("prior_self_model_binding_invalid")
        result.update({"prior_self_model_projection_id": self_model["projection_id"],
            "prior_self_model_projection_digest": self_model["projection_digest"],
            "prior_self_model_source_tick": self_model["source_tick"]})
        bound += 1
    if epistemic is not None:
        if not isinstance(epistemic, Mapping):
            raise DevelopmentalModelReplacementError("prior_epistemic_state_binding_invalid")
        semantic_projection = epistemic.get("schema_version") is not None
        if semantic_projection:
            try:
                validate_cognitive_projection(epistemic, require_meaning=True)
            except (TypeError, ValueError, KeyError) as exc:
                raise DevelopmentalModelReplacementError(
                    "prior_epistemic_state_binding_invalid") from exc
        states = epistemic.get("states")
        if (type(epistemic.get("source_tick")) is not int or epistemic["source_tick"] >= current_tick
                or not isinstance(states, (list, tuple))
                or len(states) > (128 if semantic_projection else 64)):
            raise DevelopmentalModelReplacementError("prior_epistemic_state_binding_invalid")
        state_ids, state_digests = [], []
        for state in states:
            if not isinstance(state, Mapping):
                raise DevelopmentalModelReplacementError("prior_epistemic_state_binding_invalid")
            state_semantic = {key: value for key, value in state.items()
                if key not in {"state_id", "state_digest"}}
            state_digest = _digest(state_semantic)
            authority = state.get("authority")
            if (state.get("state_digest") != state_digest
                    or state.get("state_id") != "epistemic-state:" + state_digest[7:31]
                    or type(state.get("generation")) is not int
                    or not isinstance(authority, Mapping) or any(authority.values())):
                raise DevelopmentalModelReplacementError("prior_epistemic_state_binding_invalid")
            state_ids.append(state["state_id"])
            state_digests.append(state["state_digest"])
        bindings = {"source_tick": epistemic["source_tick"],
            "proposition_ids": epistemic.get("proposition_ids"),
            "state_ids": epistemic.get("state_ids"),
            "state_digests": epistemic.get("state_digests"),
            "generations": epistemic.get("generations"),
            "evidence_set_digests": epistemic.get("evidence_set_digests"),
            "states": states, "evidence_only": False, "prior_position_only": True,
            "current_truth": False, "authority": False, "policy": False, "goal": False}
        calculated = _digest(bindings)
        legacy_identity_valid = (epistemic.get("projection_digest") == calculated
            and epistemic.get("projection_id") == "epistemic-projection:" + calculated[7:31])
        if ((not semantic_projection and not legacy_identity_valid)
                or epistemic.get("evidence_only") is not False
                or epistemic.get("prior_position_only") is not True
                or epistemic.get("current_truth") is not False
                or epistemic.get("authority") is not False
                or epistemic.get("policy") is not False
                or epistemic.get("goal") is not False
                or tuple(epistemic.get("proposition_ids", ())) != tuple(
                    str(state.get("proposition_id", "")) for state in states)
                or tuple(epistemic.get("state_ids", ())) != tuple(state_ids)
                or tuple(epistemic.get("state_digests", ())) != tuple(state_digests)
                or tuple(epistemic.get("generations", ())) != tuple(
                    int(state.get("generation", -1)) for state in states)
                or tuple(epistemic.get("evidence_set_digests", ())) != tuple(
                    str(state.get("evidence_set_digest", "")) for state in states)):
            raise DevelopmentalModelReplacementError("prior_epistemic_state_binding_invalid")
        result.update({"prior_epistemic_projection_id": epistemic["projection_id"],
            "prior_epistemic_projection_digest": epistemic["projection_digest"],
            "prior_epistemic_source_tick": epistemic["source_tick"],
            "prior_epistemic_state_ids": list(state_ids),
            "prior_epistemic_state_digests": list(state_digests)})
        bound += 1
    result["prior_cognitive_context_posture"] = (
        "verified_prior_self_and_epistemic_projections" if bound == 2 else
        "verified_partial_prior_cognitive_context" if bound == 1 else "not_bound")
    return result


def _validate_prior_binding_manifest(value: Mapping[str, Any]) -> None:
    expected_keys = {"prior_self_model_projection_id", "prior_self_model_projection_digest",
        "prior_self_model_source_tick", "prior_epistemic_projection_id",
        "prior_epistemic_projection_digest", "prior_epistemic_source_tick",
        "prior_epistemic_state_ids", "prior_epistemic_state_digests",
        "prior_cognitive_context_posture"}
    if set(value) != expected_keys:
        raise DevelopmentalModelReplacementError("context_prior_binding_shape_invalid")
    self_bound = value.get("prior_self_model_projection_id") is not None
    epistemic_bound = value.get("prior_epistemic_projection_id") is not None
    for stem, bound in (("prior_self_model", self_bound), ("prior_epistemic", epistemic_bound)):
        identity, identity_digest, source_tick = (value.get(stem + suffix) for suffix in
            ("_projection_id", "_projection_digest", "_source_tick"))
        source_valid = (type(source_tick) is int and source_tick >= 0 if stem == "prior_epistemic"
            else isinstance(source_tick, str) and bool(source_tick))
        if bound != (isinstance(identity, str) and bool(identity)
                and isinstance(identity_digest, str) and bool(identity_digest) and source_valid):
            raise DevelopmentalModelReplacementError("context_prior_binding_identity_invalid")
    state_ids, state_digests = value.get("prior_epistemic_state_ids"), value.get("prior_epistemic_state_digests")
    if (not isinstance(state_ids, list) or not isinstance(state_digests, list)
            or len(state_ids) != len(state_digests) or len(state_ids) > 64
            or any(not isinstance(item, str) or not item for item in (*state_ids, *state_digests))
            or (not epistemic_bound and (state_ids or state_digests))):
        raise DevelopmentalModelReplacementError("context_prior_binding_state_lineage_invalid")
    posture = ("verified_prior_self_and_epistemic_projections" if self_bound and epistemic_bound else
        "verified_partial_prior_cognitive_context" if self_bound or epistemic_bound else "not_bound")
    if value.get("prior_cognitive_context_posture") != posture:
        raise DevelopmentalModelReplacementError("context_prior_binding_posture_invalid")


def _resource_receipt_binding(receipt: Mapping[str, Any]) -> dict[str, Any]:
    allocation = receipt.get("resource_allocation_digest")
    attempt = receipt.get("resource_attempt_id")
    consumption = receipt.get("resource_consumption_receipt_digests", ())
    linkage = receipt.get("resource_linkage_digest")
    if not isinstance(consumption, (list, tuple)):
        raise DevelopmentalModelReplacementError("inference_resource_linkage_invalid")
    values = tuple(consumption)
    if allocation is None and attempt is None and not values and linkage is None:
        return {"resource_allocation_digest": None, "resource_attempt_id": None,
            "resource_consumption_receipt_digests": [], "resource_linkage_digest": None,
            "resource_attribution_posture": "no_resource_linkage_supplied"}
    if (not isinstance(allocation, str) or len(allocation) != 64
            or any(character not in "0123456789abcdef" for character in allocation)
            or not isinstance(attempt, str) or not attempt.startswith("lmattempt-")
            or len(attempt) > 128
            or not values or any(not isinstance(item, str) or len(item) != 64
                or any(character not in "0123456789abcdef" for character in item)
                for item in values)
            or not isinstance(receipt.get("inference_receipt_digest"), str)
            or len(receipt["inference_receipt_digest"]) != 64
            or any(character not in "0123456789abcdef" for character in receipt["inference_receipt_digest"])
            or not isinstance(linkage, str)
            or len(linkage) != 64
            or any(character not in "0123456789abcdef" for character in linkage)
            or linkage != digest_payload({"receipt_digest": receipt.get("inference_receipt_digest"),
                "allocation_digest": allocation, "attempt_id": attempt,
                "consumption_receipt_digests": values})):
        raise DevelopmentalModelReplacementError("inference_resource_linkage_invalid")
    return {"resource_allocation_digest": allocation, "resource_attempt_id": attempt,
        "resource_consumption_receipt_digests": list(values),
        "resource_linkage_digest": linkage,
        "resource_attribution_posture": "linkage_digest_bound_ledger_reconciliation_pending"}


def _inference_event_time(value: Any) -> str | None:
    """Keep the receipt's historical timestamp text, or preserve unknown time."""
    if value is None:
        return None
    if not isinstance(value, str) or not value or len(value) > 64:
        raise DevelopmentalModelReplacementError("inference_event_time_invalid")
    if value.endswith("-00:00"):
        raise DevelopmentalModelReplacementError("inference_event_time_offset_unknown")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (OverflowError, ValueError) as exc:
        raise DevelopmentalModelReplacementError("inference_event_time_invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise DevelopmentalModelReplacementError("inference_event_time_timezone_required")
    return value


def _model_serving_receipt_reference(receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Preserve endpoint-supplied custody references without upgrading their trust posture."""
    keys = ("model_serving_receipt_id", "model_serving_receipt_digest", "model_serving_lifetime_id")
    values = tuple(receipt.get(key) for key in keys)
    if all(value is None for value in values):
        if "model_serving_receipt_posture" in receipt:
            raise DevelopmentalModelReplacementError("model_serving_receipt_posture_without_reference")
        return {}
    receipt_id, receipt_digest, lifetime_id = values
    if (not isinstance(receipt_id, str)
            or not receipt_id.startswith("experimental-serving-receipt-")
            or len(receipt_id) != len("experimental-serving-receipt-") + 24
            or not isinstance(receipt_digest, str) or len(receipt_digest) != 64
            or any(character not in "0123456789abcdef" for character in receipt_digest)
            or not isinstance(lifetime_id, str)
            or not lifetime_id.startswith("experimental-serving-lifetime-")
            or len(lifetime_id) > 256):
        raise DevelopmentalModelReplacementError("model_serving_receipt_reference_invalid")
    return {**dict(zip(keys, values)),
        "model_serving_receipt_posture": "endpoint_receipt_reference_only_not_independently_reverified"}


def _inference_failure_evidence(receipt: Mapping[str, Any]) -> dict[str, Any]:
    """Keep bounded receipt identities from a failed call, never generated text."""
    value: dict[str, Any] = {"status": "failed_or_incomplete_inference_receipt"}
    for key in ("status", "fallback_occurred", "request_id", "request_digest",
            "inference_receipt_id", "inference_receipt_digest", "output_digest",
            "resource_allocation_digest", "resource_attempt_id", "resource_linkage_digest"):
        item = receipt.get(key)
        if isinstance(item, (str, bool)) and (not isinstance(item, str) or len(item) <= 256):
            value[key] = item
    consumption = receipt.get("resource_consumption_receipt_digests")
    if isinstance(consumption, (tuple, list)) and len(consumption) <= 16:
        if all(isinstance(item, str) and len(item) <= 128 for item in consumption):
            value["resource_consumption_receipt_digests"] = list(consumption)
    return value
COMPARISONS = (
    "history_effect_model_a", "history_effect_model_b",
    "model_difference_with_history", "model_difference_without_history",
    "model_a_restoration",
)
NON_CLAIMS = (
    "model_independent_identity", "persistent_individuality", "sentience",
    "consciousness", "selfhood", "learning", "causal_closure",
)
DEFAULT_TRIAL_ID = "single-trial"
MAX_TRIAL_ID_LENGTH = 128
EPISTEMIC_POSTURES = frozenset({
    "locally_observed_identity", "source_bound_reported_claim",
    "operator_attested_claim", "cryptographically_bound_attestation", "unknown",
})


class DevelopmentalModelReplacementError(ValueError):
    """A fail-closed experimental-control or custody violation."""

    def __init__(self, code: str, *, evidence: Mapping[str, Any] | None = None) -> None:
        self.evidence = dict(evidence) if evidence is not None else None
        super().__init__(code)


def _finite_model_replacement_json_float(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise json.JSONDecodeError("nonfinite_number", value, 0)
    return parsed


def _reject_model_replacement_json_constant(value: str) -> None:
    raise json.JSONDecodeError("nonfinite_number", value, 0)


def _unique_model_replacement_json_object(
        pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise json.JSONDecodeError("duplicate_key", "", 0)
        result[key] = value
    return result


def _strict_model_replacement_json_loads(value: str, *,
        object_pairs_hook: Any = None) -> Any:
    """Decode persisted experiment data and model answers strictly."""
    return json.loads(value,
        object_pairs_hook=(object_pairs_hook or _unique_model_replacement_json_object),
        parse_float=_finite_model_replacement_json_float,
        parse_constant=_reject_model_replacement_json_constant)


def _digest(value: Any) -> str:
    return "sha256:" + cast(str, digest_payload(value))


def _is_sha256_digest(value: Any, *, allow_unprefixed: bool = False) -> bool:
    if not isinstance(value, str):
        return False
    if value.startswith("sha256:"):
        value = value[7:]
    elif not allow_unprefixed:
        return False
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def _history_projection_refs_match(record_ids: Any, record_digests: Any,
        projection: Any) -> bool:
    """Bind each frozen history payload row to its selected record reference."""
    if (not isinstance(record_ids, (list, tuple))
            or not isinstance(record_digests, (list, tuple))
            or not isinstance(projection, (list, tuple))
            or len(record_ids) != len(record_digests)
            or len(record_ids) != len(projection)
            or len(record_ids) > 64):
        return False
    return all(isinstance(row, Mapping)
        and row.get("record_id") == record_id
        and row.get("record_digest") == record_digest
        and all(key not in row or row.get(key) is False for key in (
            "current_truth", "authority", "policy", "goal",
            "grants_authority", "effect_authority",
            "canonical_explicit_user_retention"))
        and ("historical_only" not in row
            or row.get("historical_only") is True)
        and ("epistemic_posture" not in row
            or row.get("epistemic_posture") ==
                "historical_interpretation_not_current_truth")
        for record_id, record_digest, row in zip(
            record_ids, record_digests, projection))


def _current_projection_refs_match(fact_ids: Any, projection: Any) -> bool:
    """Bind selected current fact IDs to the exact facts in the frozen payload."""
    if (not isinstance(fact_ids, (list, tuple))
            or not isinstance(projection, Mapping)
            or len(fact_ids) > 64
            or any(not isinstance(item, str) or not item or len(item) > 256
                for item in fact_ids)
            or len(set(fact_ids)) != len(fact_ids)):
        return False
    facts = projection.get("facts")
    if (not isinstance(facts, (list, tuple)) or len(facts) != len(fact_ids)
            or len(fact_ids) > 64):
        return False
    projected_ids: list[str] = []
    for fact in facts:
        if not isinstance(fact, Mapping):
            return False
        fact_id = fact.get("fact_id")
        alternate_id = fact.get("id")
        if (fact_id is not None and alternate_id is not None
                and fact_id != alternate_id):
            return False
        selected_id = fact_id if fact_id is not None else alternate_id
        if (not isinstance(selected_id, str) or not selected_id
                or len(selected_id) > 256):
            return False
        projected_ids.append(selected_id)
    return (len(set(projected_ids)) == len(projected_ids)
        and set(projected_ids) == set(fact_ids))


def _current_fact_bindings(
        fact_ids: Sequence[str], projection: Mapping[str, Any]) -> list[dict[str, str]]:
    """Return ordered ID-to-row digest bindings without retaining row content."""
    facts = projection.get("facts")
    if (not isinstance(fact_ids, (list, tuple)) or len(fact_ids) > 64
            or any(not isinstance(item, str) or not item or len(item) > 256
                for item in fact_ids)
            or len(set(fact_ids)) != len(fact_ids)
            or not isinstance(facts, (list, tuple))
            or len(facts) != len(fact_ids)):
        raise DevelopmentalModelReplacementError("current_projection_fact_bindings_invalid")
    by_id: dict[str, str] = {}
    for fact in facts:
        if not isinstance(fact, Mapping):
            raise DevelopmentalModelReplacementError("current_projection_fact_bindings_invalid")
        fact_id = fact.get("fact_id")
        alternate_id = fact.get("id")
        if (fact_id is not None and alternate_id is not None
                and fact_id != alternate_id):
            raise DevelopmentalModelReplacementError("current_projection_fact_bindings_invalid")
        if fact_id is None:
            fact_id = alternate_id
        if (not isinstance(fact_id, str) or not fact_id or len(fact_id) > 256
                or fact_id in by_id):
            raise DevelopmentalModelReplacementError("current_projection_fact_bindings_invalid")
        by_id[fact_id] = _digest(dict(fact))
    if set(by_id) != set(fact_ids):
        raise DevelopmentalModelReplacementError("current_projection_fact_bindings_invalid")
    return [{"fact_id": fact_id, "fact_digest": by_id[fact_id]} for fact_id in fact_ids]


def _identity_payload(identity: "CognitiveModelIdentity") -> dict[str, Any]:
    value = asdict(identity)
    value.pop("identity_digest", None)
    return value


@dataclass(frozen=True)
class CognitiveModelIdentity:
    model_id: str
    semantic_artifact_identity: str
    model_content_sha256: str
    artifact_size_bytes: int | None
    sidecar_metadata_digest: str | None
    configuration_digest: str
    engine_runtime_family: str
    candidate_index: int | None
    active_production: bool
    fallback: bool
    authority_record_id: str
    authority_record_digest: str
    active_model_identity: Mapping[str, Any]
    active_model_identity_digest: str
    identity_digest: str = ""

    @classmethod
    def create(cls, **kwargs: Any) -> "CognitiveModelIdentity":
        raw = cls(**kwargs)
        return replace(raw, identity_digest=_digest(_identity_payload(raw)))

    def verify(self) -> None:
        required = (self.model_id, self.semantic_artifact_identity,
                    self.model_content_sha256, self.configuration_digest,
                    self.engine_runtime_family, self.authority_record_id,
                    self.authority_record_digest, self.active_model_identity_digest)
        if not all(required) or not self.active_production or self.fallback:
            raise DevelopmentalModelReplacementError("model_identity_not_production_eligible")
        if self.active_model_identity_digest != _digest(dict(self.active_model_identity)):
            raise DevelopmentalModelReplacementError("active_model_identity_digest_mismatch")
        observed = self.active_model_identity
        identity_bindings = {
            "semantic_artifact_identity": self.semantic_artifact_identity,
            "model_content_sha256": self.model_content_sha256,
            "artifact_size_bytes": self.artifact_size_bytes,
            "sidecar_metadata_digest": self.sidecar_metadata_digest,
            "configuration_digest": self.configuration_digest,
            "engine": self.engine_runtime_family,
            "candidate_index": self.candidate_index,
        }
        if (not isinstance(observed, Mapping)
                or any(observed.get(key) != value for key, value in identity_bindings.items())
                or observed.get("posture") != "production"
                or observed.get("fallback") is not False):
            raise DevelopmentalModelReplacementError("model_identity_active_observation_mismatch")
        if self.identity_digest != _digest(_identity_payload(self)):
            raise DevelopmentalModelReplacementError("model_identity_digest_mismatch")

    def semantic_key(self) -> tuple[str, str, str]:
        return (self.semantic_artifact_identity, self.model_content_sha256,
                self.configuration_digest)


@dataclass(frozen=True)
class ModelDevelopmentClaim:
    claim_id: str
    claim_digest: str
    subject_identity_digest: str
    relation_type: str
    claimed_parent_or_teacher: str | None
    evidence_kind: str
    source_reference: str | None
    evidence_digest: str | None
    epistemic_posture: str

    @classmethod
    def create(cls, **kwargs: Any) -> "ModelDevelopmentClaim":
        raw = cls("", "", **kwargs)
        payload = asdict(raw); payload.pop("claim_id"); payload.pop("claim_digest")
        digest = _digest(payload)
        return replace(raw, claim_id="model-claim-" + digest[7:31], claim_digest=digest)

    def verify(self, subject: CognitiveModelIdentity) -> None:
        subject.verify()
        self.verify_subject_digest(subject.identity_digest)

    def verify_subject_digest(self, subject_identity_digest: str) -> None:
        payload = asdict(self); payload.pop("claim_id"); payload.pop("claim_digest")
        digest = _digest(payload)
        if self.claim_digest != digest or self.claim_id != "model-claim-" + digest[7:31]:
            raise DevelopmentalModelReplacementError("provenance_claim_digest_mismatch")
        if self.subject_identity_digest != subject_identity_digest:
            raise DevelopmentalModelReplacementError("provenance_subject_mismatch")
        string_values = (self.claim_id, self.subject_identity_digest, self.relation_type,
                         self.evidence_kind, self.epistemic_posture)
        if (any(not isinstance(value, str) or not value or len(value) > 512 for value in string_values)
                or (self.claimed_parent_or_teacher is not None and
                    (not isinstance(self.claimed_parent_or_teacher, str) or len(self.claimed_parent_or_teacher) > 2048))
                or (self.source_reference is not None and
                    (not isinstance(self.source_reference, str) or len(self.source_reference) > 2048))
                or (self.evidence_digest is not None and
                    (not isinstance(self.evidence_digest, str) or len(self.evidence_digest) > 256))):
            raise DevelopmentalModelReplacementError("provenance_claim_fields_invalid")
        if self.epistemic_posture not in EPISTEMIC_POSTURES:
            raise DevelopmentalModelReplacementError("provenance_posture_invalid")


@dataclass(frozen=True)
class ModelDevelopmentProvenance:
    subject_identity_digest: str
    claims: tuple[ModelDevelopmentClaim, ...]
    availability: str
    grants_authority: bool
    manifest_digest: str
    schema_version: str = PROVENANCE_SCHEMA

    @classmethod
    def create(cls, subject: CognitiveModelIdentity,
               claims: Sequence[ModelDevelopmentClaim] = ()) -> "ModelDevelopmentProvenance":
        availability = "source_bound_evidence_available" if claims else "unknown"
        raw = cls(subject.identity_digest, tuple(claims), availability, False, "")
        payload = asdict(raw); payload.pop("manifest_digest")
        return replace(raw, manifest_digest=_digest(payload))

    def verify(self, subject: CognitiveModelIdentity) -> None:
        subject.verify()
        payload = asdict(self); payload.pop("manifest_digest")
        if self.manifest_digest != _digest(payload) or self.grants_authority:
            raise DevelopmentalModelReplacementError("provenance_manifest_digest_mismatch")
        if self.subject_identity_digest != subject.identity_digest:
            raise DevelopmentalModelReplacementError("provenance_subject_mismatch")
        if (len(self.claims) > MAX_PROVENANCE_CLAIMS
                or self.availability not in {"source_bound_evidence_available", "unknown"}
                or (not self.claims and self.availability != "unknown")
                or (self.claims and self.availability != "source_bound_evidence_available")):
            raise DevelopmentalModelReplacementError("provenance_availability_or_bounds_invalid")
        for claim in self.claims:
            claim.verify_subject_digest(subject.identity_digest)


@dataclass(frozen=True)
class FrozenCausalContext:
    context_id: str
    context_digest: str
    snapshot_id: str
    snapshot_digest: str
    current_projection_id: str
    current_projection_digest: str
    current_fact_ids: tuple[str, ...]
    projected_content_digest: str
    current_projection_payload: Mapping[str, Any]
    history_record_ids: tuple[str, ...]
    history_record_digests: tuple[str, ...]
    history_record_set_digest: str
    history_projection_payload: tuple[Mapping[str, Any], ...]
    instruction_template: str
    instruction_template_digest: str
    inference_budget: Mapping[str, Any]
    generation_posture: Mapping[str, Any]
    repository_generation_identity: str | None
    schema_version: str = CONTEXT_SCHEMA_V3

    @classmethod
    def create(cls, **kwargs: Any) -> "FrozenCausalContext":
        raw = cls("", "", **kwargs)
        payload = asdict(raw); payload.pop("context_id"); payload.pop("context_digest")
        digest = _digest(payload)
        context = replace(raw, context_digest=digest)
        if context.schema_version == CONTEXT_SCHEMA:
            context_id_digest = digest
        elif context.schema_version in {CONTEXT_SCHEMA_V2, CONTEXT_SCHEMA_V3}:
            context_id_digest = _digest(context._binding_semantic())
        else:
            raise DevelopmentalModelReplacementError("causal_context_schema_invalid")
        return replace(context, context_id="model-replacement-context-"
            + context_id_digest[7:31])

    @classmethod
    def create_from_admitted_history(cls, *, writeback: Any,
            history_record_ids: Sequence[str], **context_fields: Any) -> "FrozenCausalContext":
        """Freeze exact admitted developmental records into a read-only A/B context.

        The caller supplies the independently frozen current context, while the
        existing writeback owner supplies history records and admission receipts.
        This does not mutate history, infer from it, or grant transition authority.
        """
        ids = tuple(history_record_ids)
        if (not 1 <= len(ids) <= 64
                or any(not isinstance(item, str) or not item or len(item) > 256 for item in ids)
                or len(set(ids)) != len(ids)
                or set(context_fields).intersection({"history_record_ids",
                    "history_record_digests", "history_record_set_digest",
                    "history_projection_payload", "context_id", "context_digest"})):
            raise DevelopmentalModelReplacementError("admitted_history_selection_invalid")
        inspect = getattr(writeback, "inspect_completed_records", None)
        retrieve = getattr(writeback, "retrieve", None)
        if not callable(inspect) or not callable(retrieve):
            raise DevelopmentalModelReplacementError("admitted_history_owner_unavailable")
        try:
            completed = inspect()
            eligible: dict[str, tuple[Any, Any]] = {}
            for record, receipt in completed:
                if (getattr(receipt, "storage_verified", False) is not True
                        or getattr(receipt, "record_id", None) != getattr(record, "record_id", None)
                        or getattr(receipt, "record_digest", None) != getattr(record, "record_digest", None)):
                    raise ValueError("admitted_history_receipt_mismatch")
                record_id = str(record.record_id)
                if record_id in eligible:
                    raise ValueError("admitted_history_identity_collision")
                eligible[record_id] = (record, receipt)
            if any(record_id not in eligible for record_id in ids):
                raise ValueError("admitted_history_record_not_eligible")
            projection = retrieve(ids, limit=len(ids))
        except Exception as exc:
            raise DevelopmentalModelReplacementError(
                "admitted_history_verification_failed") from exc
        if (getattr(projection, "requested_record_ids", None) != ids
                or len(getattr(projection, "records", ())) != len(ids)):
            raise DevelopmentalModelReplacementError("admitted_history_projection_mismatch")
        rows = tuple(dict(row) for row in projection.records)
        digests: list[str] = []
        for record_id, row in zip(ids, rows):
            record, receipt = eligible[record_id]
            if (row.get("record_id") != record_id
                    or row.get("record_digest") != record.record_digest
                    or row.get("record_id") != receipt.record_id):
                raise DevelopmentalModelReplacementError("admitted_history_projection_identity_mismatch")
            digests.append(str(record.record_digest))
        record_set_digest = _digest({"record_ids": list(ids), "record_digests": digests})
        return cls.create(**context_fields, history_record_ids=ids,
            history_record_digests=tuple(digests),
            history_record_set_digest=record_set_digest,
            history_projection_payload=rows)

    def verify(self) -> None:
        payload = asdict(self); payload.pop("context_id"); payload.pop("context_digest")
        digest = _digest(payload)
        context_id_digest = (digest if self.schema_version == CONTEXT_SCHEMA else
            _digest(self._binding_semantic())
            if self.schema_version in {CONTEXT_SCHEMA_V2, CONTEXT_SCHEMA_V3} else None)
        if (self.context_digest != digest or context_id_digest is None
                or self.context_id != "model-replacement-context-"
                    + context_id_digest[7:31]):
            raise DevelopmentalModelReplacementError("causal_context_digest_mismatch")
        if (self.repository_generation_identity is not None
                and (not isinstance(self.repository_generation_identity, str)
                    or not self.repository_generation_identity
                    or len(self.repository_generation_identity) > 512)):
            raise DevelopmentalModelReplacementError("repository_generation_identity_invalid")
        if self.projected_content_digest != _digest(dict(self.current_projection_payload)):
            raise DevelopmentalModelReplacementError("current_projection_content_mismatch")
        if (len(self.current_fact_ids) > 64
                or any(not isinstance(item, str) or not item or len(item) > 256
                    for item in self.current_fact_ids)
                or len(set(self.current_fact_ids)) != len(self.current_fact_ids)
                or not _current_projection_refs_match(self.current_fact_ids,
                    self.current_projection_payload)
                or len(self.history_record_ids) > 64
                or len(self.history_record_ids) != len(self.history_record_digests)
                or not _history_projection_refs_match(self.history_record_ids,
                    self.history_record_digests, self.history_projection_payload)
                or any(not isinstance(item, str) or not item or len(item) > 256
                    for item in self.history_record_ids)
                or len(set(self.history_record_ids)) != len(self.history_record_ids)
                or any(not _is_sha256_digest(item)
                    for item in self.history_record_digests)):
            raise DevelopmentalModelReplacementError("causal_context_evidence_bounds_invalid")
        history = {"record_ids": list(self.history_record_ids),
                   "record_digests": list(self.history_record_digests)}
        if self.history_record_set_digest != _digest(history):
            raise DevelopmentalModelReplacementError("history_record_set_digest_mismatch")
        if self.instruction_template_digest != _digest({"instruction": self.instruction_template}):
            raise DevelopmentalModelReplacementError("instruction_template_digest_mismatch")
        if self.generation_posture.get("temperature") != 0:
            raise DevelopmentalModelReplacementError("temperature_zero_required")
        _prior_cognition_bindings(self.current_projection_payload)

    def _binding_semantic(self) -> dict[str, Any]:
        schema = (CONTEXT_BINDING_SCHEMA_V3 if self.schema_version == CONTEXT_SCHEMA_V3 else
            CONTEXT_BINDING_SCHEMA_V2 if self.schema_version == CONTEXT_SCHEMA_V2 else
            CONTEXT_BINDING_SCHEMA)
        semantic = {"schema_version": schema,
            "context_digest": self.context_digest,
            "snapshot_id": self.snapshot_id,
            "snapshot_digest": self.snapshot_digest,
            "current_projection_id": self.current_projection_id,
            "current_projection_digest": self.current_projection_digest,
            "current_fact_ids": list(self.current_fact_ids),
            "projected_content_digest": self.projected_content_digest,
            "history_record_ids": list(self.history_record_ids),
            "history_record_digests": list(self.history_record_digests),
            "history_record_set_digest": self.history_record_set_digest,
            "instruction_template_digest": self.instruction_template_digest,
            "inference_budget": dict(self.inference_budget),
            "generation_posture": dict(self.generation_posture),
            "repository_generation_identity": self.repository_generation_identity,
            "prior_cognition_bindings": _prior_cognition_bindings(
                self.current_projection_payload),
            "authority": False}
        if self.schema_version == CONTEXT_SCHEMA_V3:
            semantic["current_fact_bindings"] = _current_fact_bindings(
                self.current_fact_ids, self.current_projection_payload)
        return semantic

    def identity_manifest(self) -> dict[str, Any]:
        self.verify()
        semantic = {**self._binding_semantic(), "context_id": self.context_id}
        return {**semantic, "context_manifest_digest": _digest(semantic)}


@dataclass(frozen=True)
class ModelReplacementProtocol:
    protocol_id: str
    protocol_digest: str
    causal_context_id: str
    causal_context_digest: str
    model_a_identity: CognitiveModelIdentity
    model_b_identity: CognitiveModelIdentity
    model_a_provenance_digest: str
    model_b_provenance_digest: str
    inference_purpose: str
    inference_budget: Mapping[str, Any]
    generation_posture: Mapping[str, Any]
    instruction_template_digest: str
    condition_order: tuple[str, ...] = CONDITION_ORDER
    planned_comparisons: tuple[str, ...] = COMPARISONS
    non_claims: tuple[str, ...] = NON_CLAIMS
    grants_authority: bool = False
    schema_version: str = PROTOCOL_SCHEMA

    @classmethod
    def create(cls, context: FrozenCausalContext, model_a: CognitiveModelIdentity,
               model_b: CognitiveModelIdentity, provenance_a: ModelDevelopmentProvenance,
               provenance_b: ModelDevelopmentProvenance) -> "ModelReplacementProtocol":
        raw = cls("", "", context.context_id, context.context_digest, model_a, model_b,
                  provenance_a.manifest_digest, provenance_b.manifest_digest, PURPOSE,
                  dict(context.inference_budget), dict(context.generation_posture),
                  context.instruction_template_digest)
        payload = asdict(raw); payload.pop("protocol_id"); payload.pop("protocol_digest")
        digest = _digest(payload)
        return replace(raw, protocol_id="model-replacement-protocol-" + digest[7:31], protocol_digest=digest)

    def verify(self) -> None:
        payload = asdict(self); payload.pop("protocol_id"); payload.pop("protocol_digest")
        digest = _digest(payload)
        if self.protocol_digest != digest or self.protocol_id != "model-replacement-protocol-" + digest[7:31]:
            raise DevelopmentalModelReplacementError("protocol_digest_mismatch")
        self.model_a_identity.verify(); self.model_b_identity.verify()
        if self.model_a_identity.semantic_key() == self.model_b_identity.semantic_key():
            raise DevelopmentalModelReplacementError("experimental_models_not_distinct")
        if (self.condition_order != CONDITION_ORDER or self.planned_comparisons != COMPARISONS
                or self.inference_purpose != PURPOSE or self.grants_authority):
            raise DevelopmentalModelReplacementError("protocol_control_invalid")


class GovernedCognitiveEndpoint(Protocol):
    def current_identity(self) -> CognitiveModelIdentity: ...
    def infer(self, *, purpose: str, prompt: str, correlation_id: str,
              budget: Mapping[str, Any], generation_posture: Mapping[str, Any],
              upstream_evidence: Mapping[str, Any]) -> Mapping[str, Any]: ...


class ModelReplacementArtifactStore:
    def __init__(self, state_root: Path, *, read_only: bool = False) -> None:
        selected_root = Path(state_root)
        if os.name != "nt" and (selected_root.is_symlink() or any(parent.is_symlink() for parent in selected_root.parents)):
            raise DevelopmentalModelReplacementError("artifact_store_state_root_symlink")
        self.state_root = selected_root.absolute() if os.name == "nt" else selected_root.resolve()
        self.root = self.state_root / "developmental_experiments" / "model_replacement"
        self.protocols = self.root / "protocols"
        self.contexts = self.root / "contexts"
        self.provenance = self.root / "provenance"
        self.runs = self.root / "runs"
        self.condition_starts = self.root / "condition-starts"
        self.condition_results = self.root / "condition-results"
        self.read_only = read_only

    @staticmethod
    def _require_descriptor_storage() -> None:
        required = (os.open, os.mkdir, os.link, os.unlink)
        if (os.name != "posix" or not hasattr(os, "O_NOFOLLOW")
                or any(function not in os.supports_dir_fd for function in required)):
            raise DevelopmentalModelReplacementError("artifact_store_unsupported_platform")

    def _ensure_windows_kind_directory(self, kind: str) -> tuple[Path, tuple[int, bytes]]:
        if kind not in {"provenance", "protocols", "contexts", "runs",
                "condition-starts", "condition-results"}:
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid")
        try:
            if self.state_root.exists():
                observe_private_directory_identity(self.state_root)
                state_root = self.state_root
            else:
                state_root = ensure_private_child_directory(
                    self.state_root.parent, self.state_root.name)
            experiments = ensure_private_child_directory(
                state_root, "developmental_experiments")
            root = ensure_private_child_directory(experiments, "model_replacement")
            directory = ensure_private_child_directory(root, kind)
            return directory, observe_private_directory_identity(directory)
        except WindowsHandleCustodyError as exc:
            raise DevelopmentalModelReplacementError(
                "artifact_store_windows_custody_invalid") from exc

    def _open_kind_directory(self, kind: str, *, create: bool) -> int:
        if kind not in {"provenance", "protocols", "contexts", "runs", "condition-starts", "condition-results"}:
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid")
        self._require_descriptor_storage()
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NOFOLLOW
        try:
            descriptor = os.open(os.sep, flags)
            components = (*self.state_root.parts[1:], "developmental_experiments",
                "model_replacement", kind)
            for component in components:
                if create:
                    try:
                        os.mkdir(component, 0o700, dir_fd=descriptor)
                    except FileExistsError:
                        pass
                next_descriptor = os.open(component, flags, dir_fd=descriptor)
                metadata = os.fstat(next_descriptor)
                if not stat.S_ISDIR(metadata.st_mode):
                    os.close(next_descriptor)
                    raise DevelopmentalModelReplacementError("artifact_store_path_invalid")
                os.close(descriptor)
                descriptor = next_descriptor
            return descriptor
        except DevelopmentalModelReplacementError:
            if "descriptor" in locals():
                os.close(descriptor)
            raise
        except OSError as exc:
            if "descriptor" in locals():
                os.close(descriptor)
            if isinstance(exc, FileNotFoundError):
                raise
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid") from exc

    def _artifact_location(self, path: Path) -> tuple[str, str]:
        try:
            relative = path.relative_to(self.root)
        except ValueError as exc:
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid") from exc
        if len(relative.parts) != 2 or relative.parts[0] not in {"provenance", "protocols", "contexts", "runs",
                "condition-starts", "condition-results"}:
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid")
        if not relative.parts[1] or relative.parts[1] in {".", ".."}:
            raise DevelopmentalModelReplacementError("artifact_store_path_invalid")
        return relative.parts[0], relative.parts[1]

    def _write(self, path: Path, payload: Mapping[str, Any]) -> bool:
        if self.read_only:
            raise DevelopmentalModelReplacementError("artifact_store_read_only")
        normalized = json.loads(json.dumps(dict(payload), sort_keys=True,
            allow_nan=False))
        limits = {"provenance": MAX_PROVENANCE_ARTIFACT_BYTES,
            "protocols": MAX_PROTOCOL_ARTIFACT_BYTES, "contexts": MAX_CONTEXT_ARTIFACT_BYTES,
            "runs": MAX_RUN_ARTIFACT_BYTES,
            "condition-starts": MAX_CONDITION_ARTIFACT_BYTES,
            "condition-results": MAX_CONDITION_ARTIFACT_BYTES}
        kind, filename = self._artifact_location(path)
        maximum = limits[kind]
        encoded = json.dumps(normalized, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False).encode("utf-8")
        if len(encoded) > maximum:
            raise DevelopmentalModelReplacementError("artifact_size_limit_exceeded")
        if os.name == "nt":
            _directory, root_identity = self._ensure_windows_kind_directory(kind)
            publication_policy = {
                "provenance": "model_replacement_provenance",
                "protocols": "model_replacement_protocol",
                "contexts": "model_replacement_context",
                "runs": "model_replacement_run",
                "condition-starts": "model_replacement_condition_start",
                "condition-results": "model_replacement_condition_result",
            }[kind]
            try:
                return publish_immutable_replay_bytes(path, encoded,
                    max_bytes=maximum, max_entries=4096,
                    expected_root_identity=root_identity,
                    filename_policy=publication_policy)
            except WindowsReplayCustodyError as exc:
                if exc.code == "replay_owner_record_conflict":
                    raise DevelopmentalModelReplacementError(
                        "artifact_identity_collision") from exc
                raise DevelopmentalModelReplacementError(
                    "artifact_publication_failed") from exc
        directory_fd = self._open_kind_directory(kind, create=True)
        temporary_name: str | None = None
        try:
            try:
                existing_fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory_fd)
            except FileNotFoundError:
                existing_fd = None
            except OSError as exc:
                raise DevelopmentalModelReplacementError("artifact_tampered") from exc
            if existing_fd is None:
                prior = None
            else:
                os.close(existing_fd)
                prior = self._read_artifact_json(path, maximum_bytes=maximum,
                    missing_code="artifact_missing", invalid_code="artifact_tampered")
            if prior is not None:
                if prior != normalized:
                    raise DevelopmentalModelReplacementError("artifact_identity_collision")
                return False
            temporary_name = ".model-replacement-" + secrets.token_hex(16) + ".tmp"
            descriptor = os.open(temporary_name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                0o600, dir_fd=directory_fd)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temporary_name, filename, src_dir_fd=directory_fd,
                    dst_dir_fd=directory_fd, follow_symlinks=False)
            except FileExistsError:
                prior = self._read_artifact_json(path, maximum_bytes=maximum,
                    missing_code="artifact_missing", invalid_code="artifact_tampered")
                if prior != normalized:
                    raise DevelopmentalModelReplacementError("artifact_identity_collision")
                return False
            os.fsync(directory_fd)
            return True
        except OSError as exc:
            raise DevelopmentalModelReplacementError("artifact_publication_failed") from exc
        finally:
            if temporary_name is not None:
                try:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                    os.fsync(directory_fd)
                except FileNotFoundError:
                    pass
            os.close(directory_fd)

    def _read_artifact_json(self, path: Path, *, maximum_bytes: int,
                            missing_code: str, invalid_code: str) -> dict[str, Any]:
        kind, filename = self._artifact_location(path)
        if os.name == "nt":
            if not path.parent.exists():
                raise DevelopmentalModelReplacementError(missing_code)
            try:
                entries = read_regular_files(path.parent, max_entries=1,
                    max_file_bytes=maximum_bytes, max_total_bytes=maximum_bytes,
                    selected_names=(filename,))
            except WindowsHandleCustodyError as exc:
                code = missing_code if exc.code == "explicit_file_missing" else invalid_code
                raise DevelopmentalModelReplacementError(code) from exc
            if len(entries) != 1 or entries[0][0] != filename:
                raise DevelopmentalModelReplacementError(missing_code)
            try:
                raw = entries[0][1]
                value = _strict_model_replacement_json_loads(raw.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise DevelopmentalModelReplacementError(invalid_code) from exc
            canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
                ensure_ascii=True).encode("utf-8") if isinstance(value, dict) else b""
            if not isinstance(value, dict) or canonical != raw:
                raise DevelopmentalModelReplacementError(invalid_code)
            return value
        descriptor: int | None = None
        directory_fd: int | None = None
        try:
            directory_fd = self._open_kind_directory(kind, create=False)
            descriptor = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory_fd)
            metadata = os.fstat(descriptor)
            if (not stat.S_ISREG(metadata.st_mode) or metadata.st_size > maximum_bytes
                    or metadata.st_nlink != 1):
                raise DevelopmentalModelReplacementError(invalid_code)
            chunks: list[bytes] = []
            remaining = metadata.st_size
            while remaining:
                chunk = os.read(descriptor, min(remaining, 65536))
                if not chunk:
                    raise DevelopmentalModelReplacementError(invalid_code)
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            after = os.fstat(descriptor)
            value = _strict_model_replacement_json_loads(raw.decode("utf-8"))
            canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
                ensure_ascii=True).encode("utf-8") if isinstance(value, dict) else b""
            if (not isinstance(value, dict) or canonical != raw
                    or len(raw) != metadata.st_size or after.st_dev != metadata.st_dev
                    or after.st_ino != metadata.st_ino or after.st_size != metadata.st_size
                    or after.st_mtime_ns != metadata.st_mtime_ns):
                raise DevelopmentalModelReplacementError(invalid_code)
            return value
        except FileNotFoundError as exc:
            raise DevelopmentalModelReplacementError(missing_code) from exc
        except DevelopmentalModelReplacementError:
            raise
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError(invalid_code) from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)

    def persist_provenance(self, manifest: ModelDevelopmentProvenance) -> None:
        payload = asdict(manifest)
        claimed_digest = payload.pop("manifest_digest", None)
        if (manifest.schema_version != PROVENANCE_SCHEMA or manifest.grants_authority is not False
                or not isinstance(claimed_digest, str) or len(claimed_digest) != 71
                or not claimed_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef" for character in claimed_digest[7:])
                or claimed_digest != _digest(payload)
                or not isinstance(manifest.subject_identity_digest, str)
                or not manifest.subject_identity_digest.startswith("sha256:")
                or len(manifest.subject_identity_digest) != 71
                or any(character not in "0123456789abcdef"
                    for character in manifest.subject_identity_digest[7:])
                or not isinstance(manifest.claims, tuple)
                or len(manifest.claims) > MAX_PROVENANCE_CLAIMS
                or not isinstance(manifest.availability, str)
                or manifest.availability not in {"source_bound_evidence_available", "unknown"}
                or (not manifest.claims and manifest.availability != "unknown")
                or (manifest.claims and manifest.availability != "source_bound_evidence_available")
                or any(not isinstance(claim, ModelDevelopmentClaim)
                    for claim in manifest.claims)):
            raise DevelopmentalModelReplacementError("provenance_manifest_invalid")
        for claim in manifest.claims:
            claim.verify_subject_digest(manifest.subject_identity_digest)
        self._write(self.provenance / f"{manifest.manifest_digest[7:]}.json", asdict(manifest))

    def load_verified_provenance(self, manifest_digest: str,
                                 subject: CognitiveModelIdentity) -> ModelDevelopmentProvenance:
        """Load one exact, content-addressed manifest and verify its model subject.

        A digest identifies stored bytes; ``verify`` checks the manifest and
        each claim against the supplied independently verified model identity.
        This method does not treat a manifest as evidence that a model is
        installed, active, or running.
        """
        subject.verify()
        if (not isinstance(manifest_digest, str) or not manifest_digest.startswith("sha256:")
                or len(manifest_digest) != 71
                or any(character not in "0123456789abcdef" for character in manifest_digest[7:])):
            raise DevelopmentalModelReplacementError("provenance_manifest_reference_invalid")
        path = self.provenance / f"{manifest_digest[7:]}.json"
        value = self._read_artifact_json(path, maximum_bytes=MAX_PROVENANCE_ARTIFACT_BYTES,
            missing_code="provenance_manifest_unavailable",
            invalid_code="provenance_manifest_unbounded_or_not_regular")
        raw_claims = value.get("claims")
        if not isinstance(raw_claims, list) or len(raw_claims) > MAX_PROVENANCE_CLAIMS:
            raise DevelopmentalModelReplacementError("provenance_claim_retention_limit_exceeded")
        try:
            value["claims"] = tuple(ModelDevelopmentClaim(**row) for row in raw_claims)
            manifest = ModelDevelopmentProvenance(**value)
        except (KeyError, TypeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError("provenance_manifest_invalid") from exc
        if (path.stem != manifest_digest[7:]
                or manifest.manifest_digest != manifest_digest
                or manifest.subject_identity_digest != subject.identity_digest):
            raise DevelopmentalModelReplacementError("provenance_manifest_subject_or_path_mismatch")
        manifest.verify(subject)
        return manifest

    def load_verified_protocol_provenance(self, protocol_id: str, protocol_digest: str,
                                          *, model_role: str) -> tuple[ModelReplacementProtocol,
                                                                       CognitiveModelIdentity,
                                                                       ModelDevelopmentProvenance]:
        """Load a preregistered model identity and its exact provenance manifest."""
        if model_role not in {"model_a", "model_b"}:
            raise DevelopmentalModelReplacementError("provenance_model_role_invalid")
        protocol = self.load_verified_protocol(protocol_id, protocol_digest)
        identity = protocol.model_a_identity if model_role == "model_a" else protocol.model_b_identity
        manifest_digest = (protocol.model_a_provenance_digest if model_role == "model_a"
                           else protocol.model_b_provenance_digest)
        provenance = self.load_verified_provenance(manifest_digest, identity)
        return protocol, identity, provenance

    def persist_protocol(self, protocol: ModelReplacementProtocol) -> None:
        protocol.verify()
        self._write(self.protocols / f"{protocol.protocol_id}.json", asdict(protocol))

    def persist_context(self, context: FrozenCausalContext) -> None:
        manifest = context.identity_manifest()
        self._write(self.contexts / f"{context.context_id}.json", manifest)

    def load_verified_context(self, context_id: str, context_digest: str) -> dict[str, Any]:
        prefix = "model-replacement-context-"
        if (not isinstance(context_id, str) or len(context_id) != len(prefix) + 24
                or not context_id.startswith(prefix)
                or any(character not in "0123456789abcdef" for character in context_id[len(prefix):])
                or not isinstance(context_digest, str) or len(context_digest) != 71
                or not context_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef" for character in context_digest[7:])):
            raise DevelopmentalModelReplacementError("context_artifact_identity_invalid")
        path = self.contexts / f"{context_id}.json"
        try:
            value = self._read_artifact_json(path, maximum_bytes=MAX_CONTEXT_ARTIFACT_BYTES,
                missing_code="context_artifact_unavailable", invalid_code="context_artifact_invalid")
            manifest_digest = value.get("context_manifest_digest")
            semantic = {key: item for key, item in value.items()
                if key != "context_manifest_digest"}
            history_ids = value.get("history_record_ids")
            history_digests = value.get("history_record_digests")
            current_fact_ids = value.get("current_fact_ids")
            prior_bindings = value.get("prior_cognition_bindings")
            binding_schema = value.get("schema_version")
            if (binding_schema not in {CONTEXT_BINDING_SCHEMA,
                    CONTEXT_BINDING_SCHEMA_V2, CONTEXT_BINDING_SCHEMA_V3}
                    or manifest_digest != _digest(semantic)
                    or value.get("context_id") != context_id
                    or value.get("context_digest") != context_digest
                    or value.get("authority") is not False
                    or not all(isinstance(value.get(key), str) and value.get(key) for key in (
                        "snapshot_id", "snapshot_digest", "current_projection_id",
                        "current_projection_digest", "projected_content_digest",
                        "instruction_template_digest"))
                    # WorldStateSnapshot.digest is the canonical bare SHA-256
                    # hex value. Other context digests use the tagged
                    # ``sha256:`` form, so accept both only for this source
                    # snapshot identity and keep the remaining checks strict.
                    or not _is_sha256_digest(value.get("snapshot_digest"), allow_unprefixed=True)
                    or any(not _is_sha256_digest(value.get(key))
                        for key in ("current_projection_digest", "projected_content_digest",
                            "instruction_template_digest"))
                    or not isinstance(value.get("inference_budget"), Mapping)
                    or not isinstance(value.get("generation_posture"), Mapping)
                    or value.get("generation_posture", {}).get("temperature") != 0
                    or not isinstance(history_ids, list) or not isinstance(history_digests, list)
                    or len(history_ids) != len(history_digests) or len(history_ids) > 64
                    or any(not isinstance(item, str) or not item or len(item) > 256
                        for item in history_ids)
                    or len(set(history_ids)) != len(history_ids)
                    or any(not isinstance(item, str) or len(item) != 71 or not item.startswith("sha256:")
                        or any(character not in "0123456789abcdef" for character in item[7:])
                        for item in history_digests)
                    or value.get("history_record_set_digest") != _digest({
                        "record_ids": history_ids, "record_digests": history_digests})
                    or not isinstance(current_fact_ids, list) or len(current_fact_ids) > 64
                    or any(not isinstance(item, str) or not item or len(item) > 256
                        for item in current_fact_ids)
                    or len(set(current_fact_ids)) != len(current_fact_ids)
                    or not isinstance(prior_bindings, Mapping)
                    or prior_bindings.get("prior_cognitive_context_posture") not in {
                        "not_bound", "verified_partial_prior_cognitive_context",
                        "verified_prior_self_and_epistemic_projections"}):
                raise DevelopmentalModelReplacementError("context_artifact_invalid")
            if binding_schema == CONTEXT_BINDING_SCHEMA_V3:
                fact_bindings = value.get("current_fact_bindings")
                if (not isinstance(fact_bindings, list)
                        or len(fact_bindings) != len(current_fact_ids)
                        or any(not isinstance(row, Mapping)
                            or set(row) != {"fact_id", "fact_digest"}
                            or row.get("fact_id") != fact_id
                            or not _is_sha256_digest(row.get("fact_digest"))
                            for fact_id, row in zip(current_fact_ids, fact_bindings))):
                    raise DevelopmentalModelReplacementError("context_fact_binding_invalid")
            _validate_prior_binding_manifest(prior_bindings)
            if binding_schema in {CONTEXT_BINDING_SCHEMA_V2, CONTEXT_BINDING_SCHEMA_V3}:
                binding_semantic = {key: item for key, item in value.items()
                    if key not in {"context_id", "context_manifest_digest"}}
                if context_id != "model-replacement-context-" + _digest(
                        binding_semantic)[7:31]:
                    raise DevelopmentalModelReplacementError(
                        "context_manifest_identity_mismatch")
        except DevelopmentalModelReplacementError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError("context_artifact_invalid") from exc
        if (binding_schema == CONTEXT_BINDING_SCHEMA
                and context_id != "model-replacement-context-"
                    + context_digest[7:31]):
            raise DevelopmentalModelReplacementError("context_artifact_identity_mismatch")
        return value

    def verify_protocol_bytes(self, protocol: ModelReplacementProtocol) -> None:
        path = self.protocols / f"{protocol.protocol_id}.json"
        expected = json.loads(json.dumps(asdict(protocol), sort_keys=True))
        stored = self._read_artifact_json(path, maximum_bytes=MAX_PROTOCOL_ARTIFACT_BYTES,
            missing_code="preregistered_protocol_unavailable", invalid_code="protocol_artifact_invalid")
        if stored != expected:
            raise DevelopmentalModelReplacementError("protocol_custody_changed")

    def load_verified_protocol(self, protocol_id: str, protocol_digest: str) -> ModelReplacementProtocol:
        """Load an already-persisted protocol; never construct or repair one."""
        protocol_prefix = "model-replacement-protocol-"
        if (not isinstance(protocol_id, str) or len(protocol_id) != len(protocol_prefix) + 24
                or not protocol_id.startswith(protocol_prefix)
                or any(character not in "0123456789abcdef" for character in protocol_id[len(protocol_prefix):])
                or not isinstance(protocol_digest, str) or len(protocol_digest) != 71
                or not protocol_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef" for character in protocol_digest[7:])):
            raise DevelopmentalModelReplacementError("protocol_identity_invalid")
        path = self.protocols / f"{protocol_id}.json"
        try:
            value = self._read_artifact_json(path, maximum_bytes=MAX_PROTOCOL_ARTIFACT_BYTES,
                missing_code="preregistered_protocol_unavailable", invalid_code="protocol_artifact_invalid")
            for role in ("model_a_identity", "model_b_identity"):
                value[role] = CognitiveModelIdentity(**value[role])
            value["condition_order"] = tuple(value["condition_order"])
            value["planned_comparisons"] = tuple(value["planned_comparisons"])
            value["non_claims"] = tuple(value["non_claims"])
            protocol = ModelReplacementProtocol(**value)
        except DevelopmentalModelReplacementError:
            raise
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError("protocol_artifact_invalid") from exc
        if protocol.protocol_id != protocol_id or protocol.protocol_digest != protocol_digest:
            raise DevelopmentalModelReplacementError("protocol_identity_mismatch")
        protocol.verify()
        self.verify_protocol_bytes(protocol)
        return protocol

    @staticmethod
    def condition_artifact_id(*, protocol_id: str, trial_id: str,
                              condition: str) -> str:
        if (condition not in CONDITION_ORDER or not isinstance(protocol_id, str)
                or not protocol_id or not isinstance(trial_id, str) or not trial_id):
            raise DevelopmentalModelReplacementError("condition_artifact_selector_invalid")
        material = {"protocol_id": protocol_id, "trial_id": trial_id,
            "condition": condition}
        return "model-replacement-condition-" + _digest(material)[7:31]

    def begin_condition(self, *, protocol_id: str, protocol_digest: str,
                        trial_id: str, condition: str, input_digest: str,
                        correlation_id: str,
                        execution_order: Sequence[str] = CONDITION_ORDER,
                        execution_position: int | None = None,
                        previous_condition_start_digest: str | None = None) -> tuple[bool, dict[str, Any]]:
        try:
            execution_order = tuple(execution_order)
        except TypeError as exc:
            raise DevelopmentalModelReplacementError(
                "condition_execution_order_invalid") from exc
        protocol_prefix = "model-replacement-protocol-"
        if (not isinstance(protocol_id, str) or len(protocol_id) != len(protocol_prefix) + 24
                or not protocol_id.startswith(protocol_prefix)
                or any(character not in "0123456789abcdef" for character in protocol_id[len(protocol_prefix):])
                or not isinstance(protocol_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", protocol_digest) is None
                or not isinstance(trial_id, str) or not trial_id
                or len(trial_id) > MAX_TRIAL_ID_LENGTH
                or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
                    for character in trial_id)
                or not isinstance(input_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", input_digest) is None
                or type(condition) is not str or condition not in CONDITION_ORDER
                or correlation_id != f"{protocol_id}:{trial_id}:{condition}"):
            raise DevelopmentalModelReplacementError("condition_execution_order_invalid")
        if execution_position is None:
            execution_position = execution_order.index(condition) + 1 if condition in execution_order else 0
        if (execution_order not in COUNTERBALANCED_CONDITION_ORDERS
                or type(execution_position) is not int or not 1 <= execution_position <= len(execution_order)
                or execution_order[execution_position - 1] != condition
                or (execution_position == 1 and previous_condition_start_digest is not None)
                or (execution_position > 1 and (not isinstance(previous_condition_start_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", previous_condition_start_digest) is None))):
            raise DevelopmentalModelReplacementError("condition_execution_order_invalid")
        if execution_position > 1:
            predecessor_id = self.condition_artifact_id(protocol_id=protocol_id,
                trial_id=trial_id, condition=execution_order[execution_position - 2])
            predecessor_path = self.condition_starts / f"{predecessor_id}.json"
            predecessor = self._read_artifact_json(predecessor_path,
                maximum_bytes=MAX_CONDITION_ARTIFACT_BYTES,
                missing_code="condition_predecessor_start_missing",
                invalid_code="condition_predecessor_start_invalid")
            if (predecessor.get("condition_start_digest") != previous_condition_start_digest
                    or predecessor.get("protocol_id") != protocol_id
                    or predecessor.get("protocol_digest") != protocol_digest
                    or predecessor.get("trial_id") != trial_id
                    or predecessor.get("condition_id") != predecessor_id):
                raise DevelopmentalModelReplacementError("condition_predecessor_binding_invalid")
            prior_start, prior_terminal = self.read_condition(condition_id=predecessor_id,
                expected_input_digest=str(predecessor.get("input_digest") or ""))
            prior_order = tuple(prior_start.get("execution_order", CONDITION_ORDER))
            prior_position = (prior_start.get("execution_position",
                CONDITION_ORDER.index(prior_start.get("condition")) + 1
                if prior_start.get("condition") in CONDITION_ORDER else 0)
                if prior_start else 0)
            if (prior_start is None or prior_start.get("protocol_digest") != protocol_digest
                    or (prior_start.get("schema_version") != LEGACY_CONDITION_START_SCHEMA
                        and (prior_order != execution_order
                            or prior_position != execution_position - 1))
                    or prior_terminal is None or prior_terminal.get("status") != "completed"):
                raise DevelopmentalModelReplacementError("condition_predecessor_not_completed")
        condition_id = self.condition_artifact_id(protocol_id=protocol_id,
            trial_id=trial_id, condition=condition)
        semantic = {"schema_version": CONDITION_START_SCHEMA,
            "condition_id": condition_id, "protocol_id": protocol_id,
            "protocol_digest": protocol_digest, "trial_id": trial_id,
            "condition": condition, "input_digest": input_digest,
            "execution_order": list(execution_order), "execution_position": execution_position,
            "previous_condition_start_digest": previous_condition_start_digest,
            "correlation_id": correlation_id, "authority": False}
        record = {**semantic, "condition_start_digest": _digest(semantic)}
        created = self._write(self.condition_starts / f"{condition_id}.json", record)
        return created, record

    def finish_condition(self, *, start: Mapping[str, Any], status: str,
                         observation: Mapping[str, Any] | None,
                         failure_posture: str | None = None,
                         failure_evidence: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if status not in {"completed", "incomplete", "contradictory"}:
            raise DevelopmentalModelReplacementError("condition_terminal_status_invalid")
        if (status == "completed" and (failure_evidence is not None or failure_posture is not None)
                or (failure_evidence is not None and len(json.dumps(dict(failure_evidence),
                    sort_keys=True, separators=(",", ":")).encode()) > 16_384)):
            raise DevelopmentalModelReplacementError("condition_failure_evidence_invalid")
        condition_id = str(start.get("condition_id") or "")
        verified_start, existing = self.read_condition(condition_id=condition_id,
            expected_input_digest=str(start.get("input_digest") or ""))
        if verified_start != dict(start):
            raise DevelopmentalModelReplacementError("condition_start_binding_conflict")
        if existing is not None:
            expected = {"status": status,
                "observation": dict(observation) if observation is not None else None,
                "failure_posture": failure_posture,
                "failure_evidence": dict(failure_evidence) if failure_evidence is not None else None}
            if any(existing.get(key) != value for key, value in expected.items()):
                raise DevelopmentalModelReplacementError("condition_terminal_conflict")
            return existing
        semantic = {"schema_version": CONDITION_RESULT_SCHEMA,
            "condition_id": condition_id, "protocol_id": start["protocol_id"],
            "protocol_digest": start["protocol_digest"], "trial_id": start["trial_id"],
            "condition": start["condition"], "input_digest": start["input_digest"],
            "correlation_id": start["correlation_id"],
            "condition_start_digest": start["condition_start_digest"],
            "status": status,
            "observation": dict(observation) if observation is not None else None,
            "failure_posture": failure_posture,
            "failure_evidence": dict(failure_evidence) if failure_evidence is not None else None,
            "authority": False}
        record = {**semantic, "condition_result_digest": _digest(semantic)}
        self._write(self.condition_results / f"{condition_id}.json", record)
        return record

    def read_condition(self, *, condition_id: str,
                       expected_input_digest: str) -> tuple[dict[str, Any] | None,
                                                           dict[str, Any] | None]:
        start_path = self.condition_starts / f"{condition_id}.json"
        try:
            start = self._read_artifact_json(start_path, maximum_bytes=MAX_CONDITION_ARTIFACT_BYTES,
                missing_code="condition_start_missing", invalid_code="condition_start_invalid")
        except DevelopmentalModelReplacementError as exc:
            if str(exc) == "condition_start_missing":
                result_path = self.condition_results / f"{condition_id}.json"
                try:
                    self._read_artifact_json(result_path,
                        maximum_bytes=MAX_CONDITION_ARTIFACT_BYTES,
                        missing_code="condition_result_missing",
                        invalid_code="condition_result_invalid")
                except DevelopmentalModelReplacementError as result_exc:
                    if str(result_exc) == "condition_result_missing":
                        return None, None
                    raise
                raise DevelopmentalModelReplacementError(
                    "condition_terminal_without_start")
            raise
        start_semantic = {key: item for key, item in start.items() if key != "condition_start_digest"}
        expected_id = self.condition_artifact_id(protocol_id=str(start.get("protocol_id") or ""),
            trial_id=str(start.get("trial_id") or ""), condition=str(start.get("condition") or ""))
        start_schema = start.get("schema_version")
        legacy = start_schema == LEGACY_CONDITION_START_SCHEMA
        position_only = start_schema == POSITION_CONDITION_START_SCHEMA
        expected_keys = {"schema_version", "condition_id", "protocol_id", "protocol_digest",
            "trial_id", "condition", "input_digest", "correlation_id", "authority"}
        if not legacy:
            expected_keys.update({"execution_order", "execution_position"})
            if not position_only:
                expected_keys.add("previous_condition_start_digest")
        order = tuple(start.get("execution_order", CONDITION_ORDER))
        position = start.get("execution_position", CONDITION_ORDER.index(start.get("condition")) + 1
            if start.get("condition") in CONDITION_ORDER else 0)
        if (start_schema not in {LEGACY_CONDITION_START_SCHEMA,
                    POSITION_CONDITION_START_SCHEMA, CONDITION_START_SCHEMA}
                or set(start) != expected_keys | {"condition_start_digest"}
                or (legacy and start.get("condition") not in CONDITION_ORDER)
                or (not legacy and (order not in COUNTERBALANCED_CONDITION_ORDERS
                    or type(position) is not int or not 1 <= position <= len(order)
                    or order[position - 1] != start.get("condition")))
                or start.get("condition_id") != condition_id or expected_id != condition_id
                or start.get("input_digest") != expected_input_digest or start.get("authority") is not False
                or start.get("condition_start_digest") != _digest(start_semantic)
                or start.get("correlation_id") != f"{start['protocol_id']}:{start['trial_id']}:{start['condition']}" ):
            raise DevelopmentalModelReplacementError("condition_start_digest_or_context_invalid")
        if start_schema == CONDITION_START_SCHEMA:
            previous_digest = start.get("previous_condition_start_digest")
            if position == 1:
                if previous_digest is not None:
                    raise DevelopmentalModelReplacementError("condition_start_chain_invalid")
            else:
                if (not isinstance(previous_digest, str)
                        or re.fullmatch(r"sha256:[0-9a-f]{64}", previous_digest) is None):
                    raise DevelopmentalModelReplacementError("condition_start_chain_invalid")
                predecessor_condition = order[position - 2]
                predecessor_id = self.condition_artifact_id(
                    protocol_id=str(start["protocol_id"]), trial_id=str(start["trial_id"]),
                    condition=predecessor_condition)
                predecessor_path = self.condition_starts / f"{predecessor_id}.json"
                predecessor_record = self._read_artifact_json(predecessor_path,
                    maximum_bytes=MAX_CONDITION_ARTIFACT_BYTES,
                    missing_code="condition_predecessor_start_missing",
                    invalid_code="condition_predecessor_start_invalid")
                if predecessor_record.get("condition_start_digest") != previous_digest:
                    raise DevelopmentalModelReplacementError("condition_start_chain_invalid")
                prior_start, prior_terminal = self.read_condition(
                    condition_id=predecessor_id,
                    expected_input_digest=str(predecessor_record.get("input_digest") or ""))
                prior_order = tuple(prior_start.get("execution_order", CONDITION_ORDER)) if prior_start else ()
                prior_position = (prior_start.get("execution_position",
                    CONDITION_ORDER.index(predecessor_condition) + 1
                    if predecessor_condition in CONDITION_ORDER else 0) if prior_start else 0)
                prior_schedule_matches = (prior_start is not None
                    and (prior_start.get("schema_version") == LEGACY_CONDITION_START_SCHEMA
                        or (prior_order == order and prior_position == position - 1)))
                if (prior_start is None or prior_start.get("protocol_id") != start.get("protocol_id")
                        or prior_start.get("protocol_digest") != start.get("protocol_digest")
                        or prior_start.get("trial_id") != start.get("trial_id")
                        or not prior_schedule_matches
                        or prior_terminal is None or prior_terminal.get("status") != "completed"):
                    raise DevelopmentalModelReplacementError("condition_start_chain_invalid")
        result_path = self.condition_results / f"{condition_id}.json"
        try:
            result = self._read_artifact_json(result_path, maximum_bytes=MAX_CONDITION_ARTIFACT_BYTES,
                missing_code="condition_result_missing", invalid_code="condition_result_invalid")
        except DevelopmentalModelReplacementError as exc:
            if str(exc) == "condition_result_missing":
                return start, None
            raise
        result_semantic = {key: item for key, item in result.items() if key != "condition_result_digest"}
        if (result.get("schema_version") != CONDITION_RESULT_SCHEMA
                or result.get("condition_id") != condition_id
                or result.get("protocol_id") != start.get("protocol_id")
                or result.get("protocol_digest") != start.get("protocol_digest")
                or result.get("trial_id") != start.get("trial_id")
                or result.get("condition") != start.get("condition")
                or result.get("input_digest") != start.get("input_digest")
                or result.get("correlation_id") != start.get("correlation_id")
                or result.get("condition_start_digest") != start.get("condition_start_digest")
                or result.get("authority") is not False
                or result.get("condition_result_digest") != _digest(result_semantic)
                or result.get("status") not in {"completed", "incomplete", "contradictory"}
                or (result.get("status") == "completed" and not isinstance(result.get("observation"), Mapping))
                or (result.get("status") == "incomplete" and result.get("observation") is not None)
                or (result.get("status") == "completed" and result.get("failure_evidence") is not None)
                or (result.get("status") == "completed" and result.get("failure_posture") is not None)
                or (result.get("failure_evidence") is not None
                    and (not isinstance(result.get("failure_evidence"), Mapping)
                        or len(json.dumps(result["failure_evidence"], sort_keys=True,
                            separators=(",", ":")).encode()) > 16_384))):
            raise DevelopmentalModelReplacementError("condition_terminal_lineage_invalid")
        return start, result

    def persist_run(self, semantic: Mapping[str, Any]) -> tuple[str, str]:
        payload = {**semantic, "schema_version": RUN_SCHEMA}
        digest = _digest(payload); run_id = "model-replacement-run-" + digest[7:31]
        self._write(self.runs / f"{run_id}.json", {**payload, "run_id": run_id, "run_digest": digest})
        return run_id, digest

    def verify_objective_plan(self, protocol: ModelReplacementProtocol,
                              expected: Mapping[str, Any] | None = None) -> dict[str, Any]:
        value = self._read_artifact_json(
            self.protocols / f"objective-task-plan-{protocol.protocol_id}.json",
            maximum_bytes=16_384, missing_code="objective_plan_missing",
            invalid_code="objective_plan_invalid")
        try:
            specification = value["task"]
            response_contract_version = _response_contract_version_from_descriptor(
                value.get("task_descriptor"))
            nonce = value.get("task_commitment_nonce")
            if value.get("schema_version") == "sentientos.objective_task_plan:v2":
                if not isinstance(nonce, str):
                    raise ValueError("objective_task_commitment_nonce_missing")
            elif value.get("schema_version") == "sentientos.objective_task_plan:v1":
                nonce = None
            else:
                raise ValueError("objective_plan_schema_invalid")
            if specification.get("schema_version") == MODULAR_RESIDUE_TASK_SCHEMA_V1:
                examples = specification["training_examples"]
                task = ModularResiduePredictionTask(
                    specification["modulus"],
                    tuple((row["input"], row["output"]) for row in examples),
                    tuple(specification["probe_inputs"]),
                    specification["task_family_id"], nonce)
            elif specification.get("schema_version") in {"sentientos.affine_prediction_task_suite:v2",
                    FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4,
                    FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6,
                    FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}:
                probes = specification["probe_inputs"]
                if not isinstance(probes, list) or not probes:
                    raise ValueError("objective_probe_suite_invalid")
                task = ObjectivePredictionTask(specification["multiplier"], specification["offset"],
                    probes[0], tuple(probes[1:]), specification.get("task_family_id"),
                    specification.get("requires_task_family_history", False),
                    **({"commitment_nonce": nonce} if nonce is not None else {}),
                    family_contract_version=(3 if specification.get("schema_version")
                        == FAMILY_TASK_SCHEMA_V3 else 4 if specification.get(
                            "schema_version") == FAMILY_TASK_SCHEMA_V4 else
                        6 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V6 else 7 if specification.get(
                            "schema_version") == FAMILY_TASK_SCHEMA_V7 else
                        8 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V8 else 9 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V9 else 5),
                    response_contract_version=response_contract_version,
                    history_task_family_ids=tuple(specification.get(
                        "history_task_family_ids", ())),
                    recurrence_context_id=specification.get(
                        "recurrence_context_id"),
                    recurrence_context_status=specification.get(
                        "recurrence_context_status"),
                    source_evaluator_feedback_policy=specification.get(
                        "source_evaluator_feedback_policy"))
            else:
                task = (ObjectivePredictionTask(specification["multiplier"], specification["offset"],
                    specification["probe_input"], commitment_nonce=nonce) if isinstance(nonce, str)
                    else ObjectivePredictionTask(specification["multiplier"], specification["offset"],
                        specification["probe_input"]))
            canonical = (_legacy_objective_plan(task, protocol)
                if value.get("schema_version") == "sentientos.objective_task_plan:v1"
                else _objective_plan(task, protocol))
        except (KeyError, TypeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError("objective_plan_invalid") from exc
        if value != canonical or (expected is not None and value != expected):
            raise DevelopmentalModelReplacementError("objective_plan_binding_invalid")
        return value

    def persist_objective_plan(self, plan: Mapping[str, Any]) -> dict[str, Any]:
        """Publish one precomputed plan immutably before a campaign can serve."""
        if self.read_only:
            raise DevelopmentalModelReplacementError("artifact_store_read_only")
        protocol_id = plan.get("protocol_id") if isinstance(plan, Mapping) else None
        protocol_digest = plan.get("protocol_digest") if isinstance(plan, Mapping) else None
        protocol = self.load_verified_protocol(str(protocol_id or ""), str(protocol_digest or ""))
        try:
            specification = plan["task"]
            response_contract_version = _response_contract_version_from_descriptor(
                plan.get("task_descriptor"))
            nonce = plan.get("task_commitment_nonce")
            if plan.get("schema_version") != "sentientos.objective_task_plan:v2" or not isinstance(nonce, str):
                raise ValueError("objective_task_commitment_nonce_missing")
            if specification.get("schema_version") == MODULAR_RESIDUE_TASK_SCHEMA_V1:
                examples = specification["training_examples"]
                task = ModularResiduePredictionTask(
                    specification["modulus"],
                    tuple((row["input"], row["output"]) for row in examples),
                    tuple(specification["probe_inputs"]),
                    specification["task_family_id"], nonce)
            elif specification.get("schema_version") in {"sentientos.affine_prediction_task_suite:v2",
                    FAMILY_TASK_SCHEMA_V3, FAMILY_TASK_SCHEMA_V4,
                    FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6,
                    FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}:
                probes = specification["probe_inputs"]
                task = ObjectivePredictionTask(specification["multiplier"], specification["offset"],
                    probes[0], tuple(probes[1:]), specification.get("task_family_id"),
                    specification.get("requires_task_family_history", False),
                    commitment_nonce=nonce,
                    family_contract_version=(3 if specification.get("schema_version")
                        == FAMILY_TASK_SCHEMA_V3 else 4 if specification.get(
                        "schema_version") == FAMILY_TASK_SCHEMA_V4 else
                        6 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V6 else 7 if specification.get(
                            "schema_version") == FAMILY_TASK_SCHEMA_V7 else
                        8 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V8 else 9 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V9 else 5),
                    response_contract_version=response_contract_version,
                    history_task_family_ids=tuple(specification.get(
                        "history_task_family_ids", ())),
                    recurrence_context_id=specification.get(
                        "recurrence_context_id"),
                    recurrence_context_status=specification.get(
                        "recurrence_context_status"))
            else:
                task = ObjectivePredictionTask(specification["multiplier"], specification["offset"],
                    specification["probe_input"], commitment_nonce=nonce)
            canonical = _objective_plan(task, protocol)
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            raise DevelopmentalModelReplacementError("objective_plan_invalid") from exc
        if dict(plan) != canonical:
            raise DevelopmentalModelReplacementError("objective_plan_binding_invalid")
        path = self.protocols / f"objective-task-plan-{protocol.protocol_id}.json"
        self._write(path, canonical)
        return self.verify_objective_plan(protocol, expected=canonical)

    def load_verified_run(self, run_id: str, run_digest: str) -> dict[str, Any]:
        run_prefix = "model-replacement-run-"
        if (not isinstance(run_id, str) or len(run_id) != len(run_prefix) + 24
                or not run_id.startswith(run_prefix)
                or any(character not in "0123456789abcdef" for character in run_id[len(run_prefix):])
                or not isinstance(run_digest, str) or len(run_digest) != 71
                or not run_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef" for character in run_digest[7:])
                or run_id != run_prefix + run_digest[7:31]):
            raise DevelopmentalModelReplacementError("trial_run_identity_invalid")
        path = self.runs / f"{run_id}.json"
        try:
            value = self._read_artifact_json(path, maximum_bytes=MAX_RUN_ARTIFACT_BYTES,
                missing_code="trial_run_artifact_unavailable", invalid_code="trial_run_artifact_invalid")
        except DevelopmentalModelReplacementError as exc:
            if str(exc) == "trial_run_artifact_invalid":
                raise DevelopmentalModelReplacementError("trial_run_artifact_tampered") from exc
            raise DevelopmentalModelReplacementError("trial_run_artifact_unavailable") from exc
        except (OSError, json.JSONDecodeError) as exc:
            raise DevelopmentalModelReplacementError("trial_run_artifact_unavailable") from exc
        semantic = {key: item for key, item in value.items() if key not in {"run_id", "run_digest"}}
        if (value.get("run_id") != run_id or value.get("run_digest") != run_digest
                or _digest(semantic) != run_digest
                or run_id != "model-replacement-run-" + run_digest[7:31]):
            raise DevelopmentalModelReplacementError("trial_run_artifact_tampered")
        condition_statuses = value.get("condition_statuses")
        context_lineage_posture = value.get("context_lineage_posture")
        if ((context_lineage_posture is not None
                and not isinstance(context_lineage_posture, str))
                or context_lineage_posture not in {None, "legacy_context_not_persisted",
                "verified_persisted_frozen_context"}
                or (context_lineage_posture == "verified_persisted_frozen_context"
                    and condition_statuses is None)):
            raise DevelopmentalModelReplacementError("trial_context_lineage_posture_invalid")
        if condition_statuses is not None:
            protocol = value.get("protocol")
            trial_id = value.get("trial_id")
            observations = value.get("observations")
            completion = value.get("experiment_completion_posture")
            execution_order = value.get("condition_execution_order", list(CONDITION_ORDER))
            if (not isinstance(protocol, Mapping) or not isinstance(trial_id, str)
                    or not isinstance(condition_statuses, list) or not 1 <= len(condition_statuses) <= len(CONDITION_ORDER)
                    or not isinstance(observations, list) or len(observations) > len(CONDITION_ORDER)
                    or not isinstance(execution_order, list)
                    or tuple(execution_order) not in COUNTERBALANCED_CONDITION_ORDERS
                    or not isinstance(completion, str)
                    or completion not in {"completed", "incomplete", "contradictory"}):
                raise DevelopmentalModelReplacementError("trial_condition_lineage_incomplete")
            protocol_id = str(protocol.get("protocol_id") or "")
            frozen_context: dict[str, Any] | None = None
            prior_bindings: dict[str, Any] | None = None
            context_lineage_posture = value.get("context_lineage_posture")
            if context_lineage_posture == "verified_persisted_frozen_context":
                protocol_object = self.load_verified_protocol(protocol_id,
                    str(protocol.get("protocol_digest") or ""))
                frozen_context = self.load_verified_context(protocol_object.causal_context_id,
                    protocol_object.causal_context_digest)
                prior_bindings = dict(frozen_context["prior_cognition_bindings"])
            elif context_lineage_posture not in {None, "legacy_context_not_persisted"}:
                raise DevelopmentalModelReplacementError("trial_context_lineage_posture_invalid")
            completed_observations: list[Mapping[str, Any]] = []
            saw_terminal_status = False
            all_condition_starts_chain_order = True
            has_position_only_start = False
            has_unattested_legacy_start = False
            previous_condition_start_digest: str | None = None
            observation_by_condition = {str(item.get("condition_id")): item
                for item in observations if isinstance(item, Mapping)}
            for index, (condition, status) in enumerate(zip(execution_order, condition_statuses)):
                if not isinstance(status, Mapping):
                    raise DevelopmentalModelReplacementError("trial_condition_lineage_invalid")
                condition_id = self.condition_artifact_id(protocol_id=protocol_id,
                    trial_id=trial_id, condition=condition)
                status_value = status.get("status")
                if (saw_terminal_status or status.get("condition") != condition
                        or status.get("condition_id") != condition_id
                        or not isinstance(status_value, str)
                        or status_value not in {"completed", "incomplete", "contradictory"}
                        or not isinstance(status.get("condition_input_digest"), str)):
                    raise DevelopmentalModelReplacementError("trial_condition_lineage_invalid")
                start, terminal = self.read_condition(condition_id=condition_id,
                    expected_input_digest=status["condition_input_digest"])
                start_order = tuple(start.get("execution_order", CONDITION_ORDER)) if start else ()
                start_position = start.get("execution_position", CONDITION_ORDER.index(condition) + 1
                    if condition in CONDITION_ORDER else 0) if start else 0
                if (start is None or status.get("condition_start_digest") != start.get("condition_start_digest")
                        or (start.get("schema_version") in {
                                POSITION_CONDITION_START_SCHEMA, CONDITION_START_SCHEMA}
                            and (start_order != tuple(execution_order) or start_position != index + 1))):
                    raise DevelopmentalModelReplacementError("trial_condition_lineage_conflict")
                claimed_witness = status.get("condition_start_witness")
                if claimed_witness is not None and claimed_witness != start:
                    raise DevelopmentalModelReplacementError("trial_condition_start_witness_conflict")
                condition_statuses[index] = {**dict(status),
                    "condition_start_witness": dict(start)}
                if start.get("schema_version") == CONDITION_START_SCHEMA:
                    if start.get("previous_condition_start_digest") != previous_condition_start_digest:
                        raise DevelopmentalModelReplacementError("trial_condition_start_chain_conflict")
                else:
                    all_condition_starts_chain_order = False
                    if start.get("schema_version") == POSITION_CONDITION_START_SCHEMA:
                        has_position_only_start = True
                    else:
                        has_unattested_legacy_start = True
                previous_condition_start_digest = str(start["condition_start_digest"])
                if status_value == "completed":
                    if (terminal is None or terminal.get("status") != "completed"
                            or status.get("condition_result_digest") != terminal.get("condition_result_digest")
                            or len(completed_observations) >= len(observations)
                            or terminal.get("observation") != observation_by_condition.get(condition)):
                        raise DevelopmentalModelReplacementError("trial_condition_lineage_conflict")
                    if prior_bindings is not None and frozen_context is not None:
                        if any(key in terminal["observation"] for key in prior_bindings):
                            for key, expected_value in prior_bindings.items():
                                if terminal["observation"].get(key) != expected_value:
                                    raise DevelopmentalModelReplacementError("trial_prior_cognition_binding_conflict")
                        if (terminal["observation"].get("current_projection_id") != frozen_context["current_projection_id"]
                                or terminal["observation"].get("current_projection_digest") != frozen_context["current_projection_digest"]):
                            raise DevelopmentalModelReplacementError("trial_current_projection_binding_conflict")
                    if context_lineage_posture == "verified_persisted_frozen_context":
                        resource_fields = {"resource_allocation_digest", "resource_attempt_id",
                            "resource_consumption_receipt_digests", "resource_linkage_digest",
                            "resource_attribution_posture"}
                        if resource_fields.intersection(terminal["observation"]):
                            resource_binding = _resource_receipt_binding(terminal["observation"])
                            if any(terminal["observation"].get(key) != expected_value
                                    for key, expected_value in resource_binding.items()):
                                raise DevelopmentalModelReplacementError("trial_resource_linkage_binding_conflict")
                    completed_observations.append(cast(Mapping[str, Any], terminal["observation"]))
                else:
                    saw_terminal_status = True
                    if (status_value == "incomplete" and terminal is not None
                            and terminal.get("status") != "incomplete"
                            or status_value == "contradictory" and (terminal is None
                                or terminal.get("status") != "contradictory")
                            or status.get("condition_result_digest") != (terminal.get("condition_result_digest")
                                if terminal is not None else None)
                            or status.get("failure_evidence") != (terminal.get("failure_evidence")
                                if terminal is not None else None)
                            or status_value == "contradictory"
                                and status.get("contradictory_observation_digest") != (
                                    terminal.get("observation", {}).get("observation_digest")
                                    if terminal is not None and isinstance(terminal.get("observation"), Mapping)
                                    else None)
                            or status_value == "incomplete" and status.get("contradictory_observation_digest") is not None):
                        raise DevelopmentalModelReplacementError("trial_condition_terminal_conflict")
            if (len(completed_observations) != len(observations)
                    or (completion == "completed" and (saw_terminal_status
                        or len(condition_statuses) != len(CONDITION_ORDER)
                        or len(observations) != len(CONDITION_ORDER)))
                    or (completion in {"incomplete", "contradictory"}
                        and (not saw_terminal_status
                            or condition_statuses[-1].get("status") != completion))):
                raise DevelopmentalModelReplacementError("trial_condition_completion_posture_conflict")
        evaluation = value.get("objective_evaluation")
        scored = any("objective_task_score" in item for item in value.get("observations", []))
        if evaluation is not None or scored:
            protocol = self.load_verified_protocol(value["protocol"]["protocol_id"],
                value["protocol"]["protocol_digest"])
            plan = self.verify_objective_plan(protocol)
            if context_lineage_posture == "verified_persisted_frozen_context":
                frozen_context = self.load_verified_context(
                    protocol.causal_context_id, protocol.causal_context_digest)
                requested_tokens = frozen_context.get("inference_budget", {}).get(
                    "max_new_tokens")
                if type(requested_tokens) is not int or any(
                        not isinstance(observation.get(
                            "actual_generation_parameters"), Mapping)
                        or type(observation["actual_generation_parameters"].get(
                            "max_new_tokens")) is not int
                        or observation["actual_generation_parameters"].get(
                            "max_new_tokens") != requested_tokens
                        for observation in value["observations"]):
                    raise DevelopmentalModelReplacementError(
                        "objective_generation_budget_drift")
            for observation in value["observations"]:
                score = observation.get("objective_task_score")
                _verify_objective_score(plan, score, observation.get("output_digest"),
                    output_truncated=observation.get("output_truncated", False))
                expected_source_feedback = _objective_source_evaluator_feedback(
                    plan, score)
                if ((expected_source_feedback is not None
                        and observation.get("objective_source_evaluator_feedback")
                            != expected_source_feedback)
                        or (expected_source_feedback is None
                            and "objective_source_evaluator_feedback" in observation)):
                    raise DevelopmentalModelReplacementError(
                        "objective_source_feedback_observation_binding_invalid")
            current_evaluation = _objective_evaluation(plan, value["observations"])
            prior_probe_evaluation = dict(current_evaluation)
            prior_probe_evaluation.pop("matched_common_answer_brier_comparisons", None)
            if (evaluation != current_evaluation
                    and evaluation != prior_probe_evaluation
                    and evaluation != _objective_evaluation_legacy(
                        plan, value["observations"])):
                raise DevelopmentalModelReplacementError("objective_evaluation_binding_invalid")
        if condition_statuses is not None:
            value["condition_order_evidence_posture"] = (
                "condition_start_chain_digest_verified" if all_condition_starts_chain_order
                else "legacy_condition_start_order_unattested" if has_unattested_legacy_start
                else "condition_start_position_digests_verified_without_chain" if has_position_only_start
                else "legacy_condition_start_order_unattested")
        else:
            value["condition_order_evidence_posture"] = "legacy_run_without_condition_journal"
        return value

    def world_state_records(self, *, run_refs: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
        """Project explicitly selected immutable A/B runs without recovery-time freshness."""
        from .world_state_board import record_digest

        references = tuple(run_refs)
        if (len(references) > 32 or any(not isinstance(item, tuple) or len(item) != 2
                or any(not isinstance(value, str) for value in item) for item in references)
                or len({item[0] for item in references}) != len(references)):
            raise DevelopmentalModelReplacementError("run_projection_selection_invalid")
        records: list[dict[str, Any]] = []
        for run_id, run_digest in references:
            run = self.load_verified_run(run_id, run_digest)
            if run.get("schema_version") != RUN_SCHEMA:
                raise DevelopmentalModelReplacementError("run_projection_schema_invalid")
            protocol_value = run.get("protocol")
            if not isinstance(protocol_value, Mapping):
                raise DevelopmentalModelReplacementError("run_projection_protocol_missing")
            protocol = self.load_verified_protocol(str(protocol_value.get("protocol_id") or ""),
                str(protocol_value.get("protocol_digest") or ""))
            normalized_protocol = json.loads(json.dumps(asdict(protocol), sort_keys=True))
            if normalized_protocol != dict(protocol_value):
                raise DevelopmentalModelReplacementError("run_projection_protocol_binding_mismatch")
            raw_observations = run.get("observations", ())
            scored = (run.get("objective_evaluation") is not None
                or any(isinstance(item, Mapping)
                    and "objective_task_score" in item for item in raw_observations))
            if scored:
                objective_plan = self.verify_objective_plan(protocol)
                descriptor = objective_plan.get("task_descriptor")
                if (not isinstance(descriptor, Mapping)
                        or descriptor.get("task_digest_posture")
                            != "salted_private_oracle_commitment:v1"):
                    # Keep historical v1 artifacts verifiable in the owner store,
                    # but do not project their brute-forceable oracle hashes into
                    # the current World-State/cognition channel.
                    continue
            projection_context: Mapping[str, Any] | None = None
            if run.get("context_lineage_posture") == "verified_persisted_frozen_context":
                projection_context = self.load_verified_context(protocol.causal_context_id,
                    protocol.causal_context_digest)
                prior_cognition_context_posture = projection_context["prior_cognition_bindings"][
                    "prior_cognitive_context_posture"]
            else:
                prior_cognition_context_posture = "legacy_context_not_persisted"
            provenance_a = self.load_verified_provenance(protocol.model_a_provenance_digest,
                protocol.model_a_identity)
            provenance_b = self.load_verified_provenance(protocol.model_b_provenance_digest,
                protocol.model_b_identity)
            raw_observations = run.get("observations")
            completion = run.get("experiment_completion_posture", "completed")
            execution_order = run.get("condition_execution_order", list(CONDITION_ORDER))
            if (not isinstance(raw_observations, list)
                    or not isinstance(execution_order, list)
                    or tuple(execution_order) not in COUNTERBALANCED_CONDITION_ORDERS
                    or completion not in {"completed", "incomplete", "contradictory"}
                    or (completion == "completed" and len(raw_observations) != len(CONDITION_ORDER))
                    or (completion != "completed" and len(raw_observations) >= len(CONDITION_ORDER))):
                raise DevelopmentalModelReplacementError("run_projection_observation_count_invalid")
            observations: list[dict[str, Any]] = []
            expected_models = (protocol.model_a_identity, protocol.model_a_identity,
                protocol.model_b_identity, protocol.model_b_identity, protocol.model_a_identity)
            expected_provenance_digests = (protocol.model_a_provenance_digest,
                protocol.model_a_provenance_digest, protocol.model_b_provenance_digest,
                protocol.model_b_provenance_digest, protocol.model_a_provenance_digest)
            expected_history = (True, False, True, False, True)
            completed_conditions = [str(row.get("condition")) for row in run.get("condition_statuses", ())
                if isinstance(row, Mapping) and row.get("status") == "completed"]
            if completion == "completed":
                observations_by_condition = {str(item.get("condition_id")): item
                    for item in raw_observations if isinstance(item, Mapping)}
            else:
                observations_by_condition = dict(zip(completed_conditions, raw_observations))
            for expected_condition, expected_model, expected_provenance_digest, with_history, raw in zip(
                    CONDITION_ORDER, expected_models, expected_provenance_digests,
                    expected_history, [observations_by_condition.get(condition)
                        for condition in CONDITION_ORDER]):
                if raw is None:
                    continue
                if not isinstance(raw, Mapping):
                    raise DevelopmentalModelReplacementError("run_projection_observation_invalid")
                semantic = {key: value for key, value in raw.items()
                    if key not in {"observation_id", "observation_digest"}}
                calculated = _digest(semantic)
                history_ids = raw.get("history_record_ids")
                history_digests = raw.get("history_record_digests")
                generation_parameters = raw.get("actual_generation_parameters")
                event_time = _inference_event_time(raw.get("inference_event_time"))
                event_time_posture = ("invocation_receipt_metadata_unverified"
                    if event_time is not None else "unknown")
                serving_binding = _model_serving_receipt_reference(raw)
                if any(raw.get(key) != value for key, value in serving_binding.items()):
                    raise DevelopmentalModelReplacementError("run_projection_serving_receipt_mismatch")
                if (raw.get("condition_id") != expected_condition
                        or raw.get("observation_digest") != calculated
                        or raw.get("observation_id") != "model-replacement-observation-" + calculated[7:31]
                        or raw.get("protocol_id") != protocol.protocol_id
                        or raw.get("protocol_digest") != protocol.protocol_digest
                        or raw.get("causal_context_id") != protocol.causal_context_id
                        or raw.get("causal_context_digest") != protocol.causal_context_digest
                        or raw.get("model_identity_digest") != expected_model.identity_digest
                        or raw.get("model_provenance_manifest_digest") != expected_provenance_digest
                        or (projection_context is not None and (
                            raw.get("current_projection_id") !=
                                projection_context["current_projection_id"]
                            or raw.get("current_projection_digest") !=
                                projection_context["current_projection_digest"]))
                        or not isinstance(history_ids, list) or not isinstance(history_digests, list)
                        or len(history_ids) != len(history_digests)
                        or len(history_ids) > 64
                        or any(not isinstance(item, str) or not item or len(item) > 256
                            for item in history_ids)
                        or len(set(history_ids)) != len(history_ids)
                        or any(not _is_sha256_digest(item) for item in history_digests)
                        or (not with_history and (history_ids or history_digests))
                        or (projection_context is not None and (
                            history_ids != (projection_context[
                                "history_record_ids"] if with_history else [])
                            or history_digests != (projection_context[
                                "history_record_digests"] if with_history else [])))
                        or raw.get("history_withheld") is not (not with_history)
                        or not all(isinstance(raw.get(key), str) and raw.get(key) for key in (
                            "current_projection_id", "current_projection_digest"))
                        or not all(isinstance(raw.get(key), str) and raw.get(key) for key in (
                            "inference_receipt_id", "inference_receipt_digest", "output_digest",
                            "request_id", "request_digest", "correlation_id"))
                        or raw.get("correlation_id") != f"{protocol.protocol_id}:{run.get('trial_id')}:{expected_condition}"
                        or not isinstance(generation_parameters, Mapping)
                        or event_time != raw.get("inference_event_time")
                        or raw.get("inference_event_time_posture", event_time_posture) != event_time_posture
                        or generation_parameters.get("temperature") != 0):
                    raise DevelopmentalModelReplacementError("run_projection_observation_binding_invalid")
                projected_observation = {
                    key: raw.get(key, "unknown" if key == "inference_event_time_posture" else None)
                    for key in (
                    "condition_id", "observation_id", "observation_digest", "model_identity_digest",
                    "model_provenance_manifest_digest", "causal_context_id", "causal_context_digest",
                    "request_id", "request_digest",
                    "current_projection_id", "current_projection_digest", "history_withheld",
                    "history_record_ids", "history_record_digests", "inference_receipt_id",
                    "inference_receipt_digest", "model_serving_receipt_id",
                    "model_serving_receipt_digest", "model_serving_lifetime_id",
                    "model_serving_receipt_posture", "inference_event_time",
                    "inference_event_time_posture", "output_digest",
                    "model_id", "model_artifact_digest", "invocation_model_id",
                    "invocation_authority_map_digest",
                    "prior_self_model_projection_id", "prior_self_model_projection_digest",
                    "prior_self_model_source_tick", "prior_epistemic_projection_id",
                    "prior_epistemic_projection_digest", "prior_epistemic_source_tick",
                    "prior_epistemic_state_ids", "prior_epistemic_state_digests",
                    "prior_cognitive_context_posture", "resource_allocation_digest",
                    "resource_attempt_id", "resource_consumption_receipt_digests",
                    "resource_linkage_digest", "resource_attribution_posture")}
                objective_score = raw.get("objective_task_score")
                if isinstance(objective_score, Mapping):
                    # Publish only the independently checked condition summary.
                    # The score digest binds the private oracle comparison; the
                    # expected answer and probe-level oracle never enter World-State.
                    projected_observation["objective_task_score"] = {
                        key: objective_score.get(key) for key in (
                            "schema_version", "score_digest", "status", "correct",
                            "correct_count", "probe_count")}
                observations.append(projected_observation)
            if completion == "completed":
                if (observations[0].get("history_record_ids") != observations[2].get("history_record_ids")
                        or observations[0].get("history_record_digests") != observations[2].get("history_record_digests")
                        or observations[0].get("history_record_ids") != observations[4].get("history_record_ids")
                        or observations[0].get("history_record_digests") != observations[4].get("history_record_digests")
                        or len({(item.get("current_projection_id"), item.get("current_projection_digest"))
                                for item in observations}) != 1):
                    raise DevelopmentalModelReplacementError("run_projection_frozen_context_conflict")
                outputs = [str(item.get("output_digest") or "") for item in observations]
                differences = {"history_effect_model_a": outputs[0] != outputs[1],
                    "history_effect_model_b": outputs[2] != outputs[3],
                    "model_difference_with_history": outputs[0] != outputs[2],
                    "model_difference_without_history": outputs[1] != outputs[3],
                    "model_a_restoration": outputs[0] == outputs[4]}
                classification = ("model_a_restoration_unstable" if not differences["model_a_restoration"] else
                    "history_association_observed_under_both_cognitive_models"
                    if differences["history_effect_model_a"] and differences["history_effect_model_b"] else
                    "history_association_observed_model_a_only" if differences["history_effect_model_a"] else
                    "history_association_observed_model_b_only" if differences["history_effect_model_b"] else
                    "no_observable_history_effect_either_model")
            else:
                differences = None
                classification = "experiment_contradictory" if completion == "contradictory" else "experiment_incomplete"
            objective_score_contract = None
            objective_evaluation = run.get("objective_evaluation")
            score_rows = [raw.get("objective_task_score") for raw in raw_observations
                if isinstance(raw, Mapping)]
            if isinstance(objective_evaluation, Mapping) and len(score_rows) == len(CONDITION_ORDER):
                score_signatures = [{key: row.get(key) for key in (
                    "schema_version", "plan_digest", "task_digest", "evaluator")}
                    if isinstance(row, Mapping) else None for row in score_rows]
                score_digests = [row.get("score_digest")
                    if isinstance(row, Mapping) else None for row in score_rows]
                first_signature = score_signatures[0]
                evaluation_digests = objective_evaluation.get("condition_score_digests")
                def valid_score_digest(value: Any) -> bool:
                    return (isinstance(value, str) and len(value) == 71
                        and value.startswith("sha256:")
                        and all(character in "0123456789abcdef" for character in value[7:]))

                if (isinstance(first_signature, Mapping)
                        and all(signature == first_signature for signature in score_signatures)
                        and objective_evaluation.get("plan_digest") == first_signature.get("plan_digest")
                        and evaluation_digests == score_digests
                        and first_signature.get("schema_version") in {
                            "sentientos.objective_task_score:v3",
                            "sentientos.objective_task_score:v4",
                            "sentientos.objective_task_score:v5",
                            "sentientos.objective_task_score:v6",
                            "sentientos.objective_task_score:v7"}
                        and valid_score_digest(first_signature.get("plan_digest"))
                        and valid_score_digest(first_signature.get("task_digest"))
                        and first_signature.get("evaluator") ==
                            "deterministic_exact_integer_suite_oracle_v2"
                        and all(valid_score_digest(value) for value in score_digests)):
                    contract_semantic = {
                        "schema_version": "sentientos.model_replacement_objective_score_contract:v1",
                        "task_plan_digest": first_signature["plan_digest"],
                        "task_digest": first_signature["task_digest"],
                        "score_schema_version": first_signature["schema_version"],
                        "evaluator": first_signature["evaluator"],
                        "condition_score_digests": score_digests,
                    }
                    objective_score_contract = {**contract_semantic,
                        "contract_digest": _digest(contract_semantic)}
            if run.get("differences") != differences or run.get("classification") != classification:
                raise DevelopmentalModelReplacementError("run_projection_comparison_binding_invalid")
            continuity_assessment = {
                "schema_version": "sentientos.model_replacement_continuity_assessment:v1",
                "history_identity": {
                    "posture": ("frozen_context_record_set_bound"
                        if projection_context is not None
                            and projection_context.get("schema_version") in {
                                CONTEXT_BINDING_SCHEMA_V2, CONTEXT_BINDING_SCHEMA_V3} else
                        "legacy_context_manifest_identity_unbound"
                        if projection_context is not None else
                        "historical_context_identity_unavailable"),
                    "record_set_digest": (projection_context.get("history_record_set_digest")
                        if projection_context is not None
                            and projection_context.get("schema_version") in {
                                CONTEXT_BINDING_SCHEMA_V2, CONTEXT_BINDING_SCHEMA_V3} else None),
                    "cross_process_continuity": "not_established_by_this_run_artifact",
                },
                "input_delivery": {
                    "posture": ("condition_request_lineage_verified" if completion == "completed"
                        else "incomplete_or_contradictory"),
                    "model_internal_use": "not_established_by_request_or_receipt_custody",
                },
                "output_relation": {
                    "posture": ("digest_level_observed_association_only"
                        if completion == "completed" else "not_assessed_incomplete_or_contradictory"),
                    "classification": classification,
                    "improvement_posture": "not_assessed",
                },
            }
            payload = {
                "run_id": run_id, "run_digest": run_digest,
                "protocol_id": protocol.protocol_id, "protocol_digest": protocol.protocol_digest,
                "causal_context_id": protocol.causal_context_id,
                "causal_context_digest": protocol.causal_context_digest,
                "declared_repository_generation_identity": (projection_context.get(
                    "repository_generation_identity") if projection_context is not None else None),
                "declared_repository_generation_posture": (
                    "frozen_context_declaration_not_running_observation"
                    if projection_context is not None and projection_context.get(
                        "repository_generation_identity") is not None else "unknown"),
                "software_generation_identity": (projection_context.get(
                    "repository_generation_identity") if projection_context is not None else None),
                "software_generation_posture": (
                    "frozen_context_declaration_not_running_observation"
                    if projection_context is not None and projection_context.get(
                        "repository_generation_identity") is not None
                    else "unknown"),
                "model_a_id": protocol.model_a_identity.model_id,
                "model_a_identity_digest": protocol.model_a_identity.identity_digest,
                "model_b_id": protocol.model_b_identity.model_id,
                "model_b_identity_digest": protocol.model_b_identity.identity_digest,
                "model_a_provenance_digest": protocol.model_a_provenance_digest,
                "model_a_provenance_availability": provenance_a.availability,
                "model_a_provenance_claim_count": len(provenance_a.claims),
                "model_b_provenance_digest": protocol.model_b_provenance_digest,
                "model_b_provenance_availability": provenance_b.availability,
                "model_b_provenance_claim_count": len(provenance_b.claims),
                "observations": observations, "differences": differences,
                "prior_cognitive_context_posture": prior_cognition_context_posture,
                "classification": classification,
                "continuity_assessment": continuity_assessment,
                "experiment_completion_posture": run.get("experiment_completion_posture", "completed"),
                "condition_execution_order": run.get(
                    "condition_execution_order", list(CONDITION_ORDER)),
                "condition_order_evidence_posture": run.get(
                    "condition_order_evidence_posture",
                    "legacy_run_without_condition_journal"),
                "condition_statuses": run.get("condition_statuses"),
                "condition_lineage_posture": ("verified_durable_condition_journal"
                    if run.get("condition_statuses") is not None else "legacy_run_without_condition_journal"),
                "claims_posture": run.get("claims_posture"),
                "non_claims": run.get("non_claims"), "current_truth": False,
                "authority": False,
            }
            if "objective_evaluation" in run:
                payload["objective_evaluation"] = run["objective_evaluation"]
                if scored and isinstance(descriptor, Mapping):
                    payload["objective_task_commitment_posture"] = (
                        descriptor.get("task_digest_posture"))
            if objective_score_contract is not None:
                payload["objective_score_contract"] = objective_score_contract
                payload["objective_task_commitment_posture"] = (
                    "salted_private_oracle_commitment:v1")
            if (run.get("claims_posture") != "bounded_digest_level_observed_association_only"
                    or run.get("non_claims") != list(NON_CLAIMS)
                    or len(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()) > 32_768):
                raise DevelopmentalModelReplacementError("run_projection_claim_or_size_invalid")
            record: dict[str, Any] = {"source_kind": "embodiment", "source_id": run_id,
                "schema_version": RUN_SCHEMA, "subject_id": run_id,
                "subject_kind": "developmental_model_replacement_experiment",
                "stage": "observation", "disposition": str(run.get("classification") or "unknown"),
                "evidence_strength": "digest_bound_model_comparison_artifact", "payload": payload,
                "effect_claimed": False, "effect_proven": False}
            record["digest"] = record_digest(record)
            records.append(record)
        if len(records) > MAX_WORLD_STATE_PROJECTION_RECORDS:
            raise DevelopmentalModelReplacementError("run_projection_record_budget_exceeded")
        return records


@dataclass(frozen=True)
class ObjectivePredictionTask:
    """Small deterministic fixture oracle, not a model or production evaluator.

    Parameters stay in scoring custody; only the probe and task binding enter
    current evidence. Historical examples must be supplied by the caller.
    """

    multiplier: int
    offset: int
    probe_input: int
    additional_probe_inputs: tuple[int, ...] = ()
    task_family_id: str | None = None
    requires_task_family_history: bool = False
    commitment_nonce: str = field(default_factory=lambda: secrets.token_hex(32), repr=False)
    family_contract_version: int = field(default=4, repr=False)
    history_task_family_ids: tuple[str, ...] = ()
    history_prompt_identity_policy: str | None = field(default=None, repr=False)
    response_contract_version: int = field(default=1, repr=False)
    recurrence_context_id: str | None = None
    recurrence_context_status: str | None = None
    source_evaluator_feedback_policy: str | None = field(default=None, repr=False)

    def specification(self) -> dict[str, Any]:
        if any(type(value) is not int or abs(value) > 1_000_000
               for value in (self.multiplier, self.offset, self.probe_input)):
            raise DevelopmentalModelReplacementError("objective_task_parameters_invalid")
        if self.task_family_id is not None and (
                not isinstance(self.task_family_id, str) or not self.task_family_id
                or len(self.task_family_id) > 96
                or any(not (character.isascii() and
                    (character.isalnum() or character in "._:-"))
                    for character in self.task_family_id)
                or not self.additional_probe_inputs):
            raise DevelopmentalModelReplacementError("objective_task_family_invalid")
        fixed_mapping = (FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(
            self.task_family_id) if isinstance(self.task_family_id, str) else None)
        if (fixed_mapping is not None
                and (self.multiplier, self.offset) != fixed_mapping):
            raise DevelopmentalModelReplacementError(
                "objective_task_family_mapping_contract_mismatch")
        fixed_probe_range = (FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES.get(
            self.task_family_id) if isinstance(self.task_family_id, str) else None)
        if fixed_probe_range is None:
            role_probe_range = None
        elif len(fixed_probe_range) == 1:
            # Source-near v9 has one registered band for both task roles.
            role_probe_range = fixed_probe_range[0]
        elif len(fixed_probe_range) == 2:
            role_probe_range = fixed_probe_range[
                1 if self.requires_task_family_history is True else 0]
        else:
            raise DevelopmentalModelReplacementError(
                "objective_task_family_probe_ranges_invalid")
        if (fixed_probe_range is not None
                and isinstance(self.additional_probe_inputs, tuple)
                and all(type(value) is int
                    for value in self.additional_probe_inputs)
                and any(value < role_probe_range[0]
                    or value > role_probe_range[1]
                    for value in (self.probe_input, *self.additional_probe_inputs))):
            raise DevelopmentalModelReplacementError(
                "objective_task_family_probe_role_contract_mismatch")
        if (not isinstance(self.additional_probe_inputs, tuple)
                or len(self.additional_probe_inputs) > 15
                or any(type(value) is not int or abs(value) > 1_000_000
                    for value in self.additional_probe_inputs)
                or self.probe_input in self.additional_probe_inputs
                or len(set(self.additional_probe_inputs)) != len(self.additional_probe_inputs)):
            raise DevelopmentalModelReplacementError("objective_task_parameters_invalid")
        if type(self.requires_task_family_history) is not bool or (
                self.requires_task_family_history and self.task_family_id is None):
            raise DevelopmentalModelReplacementError("objective_task_family_requirement_invalid")
        if (type(self.family_contract_version) is not int
                or self.family_contract_version not in {3, 4, 5, 6, 7, 8, 9}):
            raise DevelopmentalModelReplacementError("objective_task_family_contract_invalid")
        if (self.source_evaluator_feedback_policy is not None
                and (self.source_evaluator_feedback_policy
                        != OBJECTIVE_SOURCE_FEEDBACK_POLICY
                    or self.task_family_id is None
                    or self.requires_task_family_history is not False
                    or not self.additional_probe_inputs)):
            raise DevelopmentalModelReplacementError(
                "objective_source_feedback_policy_invalid")
        if (self.family_contract_version in {7, 8, 9}
                and (self.task_family_id is None or not self.additional_probe_inputs
                    or not isinstance(self.recurrence_context_id, str)
                    or re.fullmatch(r"ctx_[0-9a-f]{64}",
                        self.recurrence_context_id) is None
                    or self.recurrence_context_status not in (
                        {"stable", "changed"} if self.family_contract_version == 7
                        else {"stable"} if self.family_contract_version == 9
                        else {"stable", "changed", "unseen"}))):
            raise DevelopmentalModelReplacementError(
                "objective_task_recurrence_context_invalid")
        if (self.family_contract_version not in {7, 8, 9}
                and (self.recurrence_context_id is not None
                    or self.recurrence_context_status is not None)):
            raise DevelopmentalModelReplacementError(
                "objective_task_recurrence_context_invalid")
        if (type(self.response_contract_version) is not int
                or self.response_contract_version not in {1, 2, 3, 4}
                or (self.response_contract_version in {2, 3, 4} and
                    (self.task_family_id is None
                        or self.family_contract_version not in {5, 6, 7, 8, 9}))):
            raise DevelopmentalModelReplacementError(
                "objective_task_response_contract_invalid")
        if (self.family_contract_version in {8, 9}
                and self.response_contract_version not in {2, 3, 4}):
            raise DevelopmentalModelReplacementError(
                "objective_task_response_contract_invalid")
        if (self.family_contract_version == 9
                and self.response_contract_version not in {3, 4}):
            raise DevelopmentalModelReplacementError(
                "objective_task_response_contract_invalid")
        if (self.response_contract_version in {3, 4}
                and not self.additional_probe_inputs):
            raise DevelopmentalModelReplacementError(
                "objective_task_response_contract_invalid")
        if (self.response_contract_version == 4
                and (not self.requires_task_family_history
                    or self.source_evaluator_feedback_policy is not None)):
            raise DevelopmentalModelReplacementError(
                "objective_task_response_contract_invalid")
        if (type(self.history_task_family_ids) is not tuple
                or len(self.history_task_family_ids) > 4
                or any(not isinstance(item, str) or item not in
                    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
                    for item in self.history_task_family_ids)
                or len(set(self.history_task_family_ids)) !=
                    len(self.history_task_family_ids)
                or (self.family_contract_version == 6 and (
                    not self.requires_task_family_history
                    or self.task_family_id not in self.history_task_family_ids
                    or any(FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS[item] !=
                        fixed_mapping for item in self.history_task_family_ids)))
                or (self.family_contract_version == 9 and (
                    not self.requires_task_family_history
                    or len(self.history_task_family_ids) < 2
                    or self.task_family_id not in self.history_task_family_ids
                    or any(FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS[item] !=
                        fixed_mapping for item in self.history_task_family_ids)))
                or (self.family_contract_version == 8
                    and self.history_task_family_ids)
                or (self.family_contract_version not in {6, 9}
                    and self.history_task_family_ids)):
            raise DevelopmentalModelReplacementError(
                "objective_task_history_family_relation_invalid")
        if (self.history_prompt_identity_policy is not None
                and (self.history_prompt_identity_policy !=
                    "matched_cross_model_identity_omitted:v1"
                    or not self.requires_task_family_history
                    or self.family_contract_version != 6
                    or self.task_family_id is None)):
            raise DevelopmentalModelReplacementError(
                "objective_task_history_prompt_identity_policy_invalid")
        if (not isinstance(self.commitment_nonce, str) or len(self.commitment_nonce) != 64
                or any(character not in "0123456789abcdef" for character in self.commitment_nonce)):
            raise DevelopmentalModelReplacementError("objective_task_commitment_nonce_invalid")
        if not self.additional_probe_inputs:
            return {"schema_version": "sentientos.affine_prediction_task:v1",
            "multiplier": self.multiplier, "offset": self.offset,
            "probe_input": self.probe_input,
            "oracle_scope": "deterministic_fixture_not_physical_measurement"}
        if self.task_family_id is not None:
            family_schema = {3: FAMILY_TASK_SCHEMA_V3,
                4: FAMILY_TASK_SCHEMA_V4, 5: FAMILY_TASK_SCHEMA_V5,
                6: FAMILY_TASK_SCHEMA_V6, 7: FAMILY_TASK_SCHEMA_V7,
                8: FAMILY_TASK_SCHEMA_V8, 9: FAMILY_TASK_SCHEMA_V9}[
                    self.family_contract_version]
            specification = {"schema_version": family_schema,
                "multiplier": self.multiplier, "offset": self.offset,
                "probe_inputs": [self.probe_input, *self.additional_probe_inputs],
                "task_family_id": self.task_family_id,
                "requires_task_family_history": self.requires_task_family_history,
                "oracle_scope": "deterministic_fixture_not_physical_measurement"}
            if self.family_contract_version == 6:
                specification["history_task_family_ids"] = list(
                    self.history_task_family_ids)
            elif self.family_contract_version == 9:
                specification["history_task_family_ids"] = list(
                    self.history_task_family_ids)
            if self.family_contract_version == 7:
                specification["recurrence_context_id"] = (
                    self.recurrence_context_id)
                specification["recurrence_context_status"] = (
                    self.recurrence_context_status)
            if self.family_contract_version in {8, 9}:
                specification["recurrence_context_id"] = (
                    self.recurrence_context_id)
                specification["recurrence_context_status"] = (
                    self.recurrence_context_status)
            if self.source_evaluator_feedback_policy is not None:
                specification["source_evaluator_feedback_policy"] = (
                    self.source_evaluator_feedback_policy)
            return specification
        return {"schema_version": "sentientos.affine_prediction_task_suite:v2",
            "multiplier": self.multiplier, "offset": self.offset,
            "probe_inputs": [self.probe_input, *self.additional_probe_inputs],
            "oracle_scope": "deterministic_fixture_not_physical_measurement"}

    def public_descriptor(self) -> dict[str, Any]:
        # The nonce is retained only with the private task plan.  Publishing a
        # plain hash of this low-entropy oracle would let the model brute-force
        # the answer parameters from upstream metadata.
        if self.response_contract_version == 1:
            task_digest = _digest({
                "schema_version": "sentientos.objective_task_commitment:v1",
                "task": self.specification(), "nonce": self.commitment_nonce})
            response_schema = TASK_RESPONSE_CONTRACT_V1
        elif self.response_contract_version == 2:
            response_schema = TASK_RESPONSE_CONTRACT_EVIDENCE_V2
            task_digest = _digest({
                "schema_version": "sentientos.objective_task_commitment:v2",
                "task": self.specification(), "nonce": self.commitment_nonce,
                "response_schema_version": response_schema})
        elif self.response_contract_version == 3:
            response_schema = TASK_RESPONSE_CONTRACT_EVIDENCE_V3
            task_digest = _digest({
                "schema_version": "sentientos.objective_task_commitment:v3",
                "task": self.specification(), "nonce": self.commitment_nonce,
                "response_schema_version": response_schema})
        else:
            response_schema = TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4
            task_digest = _digest({
                "schema_version": "sentientos.objective_task_commitment:v4",
                "task": self.specification(), "nonce": self.commitment_nonce,
                "response_schema_version": response_schema})
        if self.additional_probe_inputs:
            inputs = [self.probe_input, *self.additional_probe_inputs]
            question = f"Predict the outputs for inputs {inputs} from the historical examples."
            synthetic_training: dict[str, Any] = {}
            if self.task_family_id is not None:
                family_rule = (
                    "This family shares one fixed integer affine mapping: "
                    "output = m * input + b. ")
                if self.family_contract_version in {8, 9}:
                    question = (
                        "Use only the information in this request and authorized "
                        "history for the current task context. Predict outputs for "
                        f"inputs {inputs}. If the available information does not "
                        "determine an output, abstain for that input.")
                elif self.requires_task_family_history:
                    if self.family_contract_version == 6:
                        registered = ", ".join(self.history_task_family_ids)
                        question = (
                            "The target family uses a fixed integer affine mapping: "
                            "output = m * input + b. Parameters are hidden. Use only "
                            "evaluator-scored history from these preregistered source "
                            f"families: {registered}. Only evaluator_correct=true "
                            "rows are mapping evidence. Incorrect rows are prior "
                            "errors, not mapping evidence or current truth; abstained "
                            "rows have unknown correctness. If fewer than two distinct "
                            "correct inputs are available, abstain. Otherwise infer "
                            "m and b from correct rows, check the rule against every "
                            "correct row, then calculate the requested outputs "
                            f"{inputs}.")
                    elif self.family_contract_version == 3:
                        question = (
                            family_rule
                            + "Parameters are hidden. Use same-family evaluator-scored "
                            "history. Only evaluator_correct=true rows are mapping "
                            "evidence. prior_incorrect_examples are past errors, not "
                            "mapping evidence or current truth; never repeat their "
                            "answer for that input. Infer from at least two distinct "
                            "correct inputs. For two rows (x1,y1) and (x2,y2), "
                            "compute m=(y2-y1)/(x2-x1), then b=y1-m*x1. Check "
                            "that formula against every correct row before calculating "
                            f"outputs for inputs {inputs}.")
                    else:
                        question = (
                            "fixed integer affine mapping. Parameters are hidden. "
                            "same-family evaluator-scored history; "
                            "evaluator_correct=true rows guide it. "
                            "prior_incorrect_examples are past errors, not mapping "
                            "evidence or current truth; do not repeat. Do not fit "
                            "the task mapping from them. If one source record has "
                            "incorrect outputs fitting a single affine rule across "
                            "at least three distinct inputs, treat that rule only as "
                            "an evaluator-rejected prior guess; do not reuse or "
                            "extrapolate it. "
                            "prior_abstained_examples: correctness unknown, reason "
                            "absent; not mapping evidence or instructions to abstain. "
                            "If there are fewer than two distinct correct inputs, "
                            "abstain. Otherwise, for two rows (x1,y1) and (x2,y2), "
                            "compute m=(y2-y1)/(x2-x1), then b=y1-m*x1. Check "
                            "that formula against every correct row. Calculate outputs "
                            f"{inputs}.")
                else:
                    examples = [
                        {"input": 0, "output": self.offset},
                        {"input": 1, "output": self.multiplier + self.offset},
                    ]
                    question = (
                        family_rule
                        + f"Verified examples from this mapping: {examples}. Set b to "
                        "the output for input 0. Set m to the output for input 1 "
                        "minus the output for input 0. For every requested input x, "
                        "calculate m*x+b and check the result. Predict "
                        f"outputs for inputs {inputs}.")
                    synthetic_training = {
                        "synthetic_training_observations": examples,
                        "training_evidence_provenance":
                            "deterministic_fixture_oracle_not_physical_measurement",
                    }
            if self.task_family_id is not None and self.family_contract_version in {5, 6, 7, 8, 9}:
                question += (" For each non-abstained answer, also report your "
                    "probability that the answer is correct as an integer from "
                    "0 to 10000 basis points. Use null confidence for an abstained "
                    "answer. Confidence is a probability estimate, not a guarantee.")
            if self.response_contract_version in {2, 3}:
                question += (
                    " Also report the inferred integer affine relation as "
                    "inferred_relation with integer multiplier and offset. "
                    "Report null if the verified correct examples do not support "
                    "one relation; do not use prior incorrect answers to fit it. "
                    "Check every answer equals m*x+b and correct mismatches. "
                    "If no relation is supported, abstain on all probes.")
            if self.response_contract_version == 4:
                question += (
                    " Report inferred_relation only when the objective task's "
                    "own verified examples support an integer affine relation; "
                    "otherwise use null. This field is diagnostic metadata and "
                    "does not decide candidate applicability or require abstaining. "
                    " Separately report candidate_applicability as apply, reject, "
                    "uncertain, or none, plus one applicability_reason_code from "
                    "matching_context, context_conflict, insufficient_context, "
                    "candidate_absent, or other. For this diagnostic, the candidate "
                    "is the single task_family_accumulated_candidate_strategy "
                    "projection in authorized history. Its diagnostic-only "
                    "source_recurrence_context is owner-verified provenance; compare "
                    "its recurrence_context_id with the objective task's "
                    "recurrence_context_id when judging context applicability. This "
                    "field measures context fit only; do not use whether the stated "
                    "relation seems correct to decide whether contexts match. A "
                    "mismatch is a context conflict. Rule correctness is measured "
                    "separately by conditional predictions and final answers. If "
                    "present, report "
                    "candidate_conditional_predictions for every probe by directly "
                    "applying its stated relation; do not infer a replacement relation "
                    "from source examples or use target answers. Report those "
                    "conditional predictions even if you reject or are uncertain "
                    "about applicability, and keep them separate from final_answers. "
                    "If a present candidate's stated relation cannot be operationalized, "
                    "use null for each conditional prediction you cannot compute; do "
                    "not substitute inferred_relation or a guessed rule. "
                    "If that candidate projection is absent, use applicability none, "
                    "reason candidate_absent, and null for every "
                    "candidate_conditional_predictions entry.")
            answer_format = (
                'Exactly one JSON object: {"candidate_applicability": "apply" | '
                '"reject" | "uncertain" | "none", "applicability_reason_code": '
                '"matching_context" | "context_conflict" | "insufficient_context" | '
                '"candidate_absent" | "other", "candidate_conditional_predictions": '
                '[<integer-or-null>, ...], "final_answers": [<integer-or-null>, ...], '
                '"confidence_basis_points": [<integer-0-through-10000-or-null>, ...], '
                '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} '
                'or null}'
                if self.response_contract_version == 4
                else
                'Exactly one JSON object: {"responses": [{"answer": <integer>, '
                '"confidence_basis_points": <integer-0-through-10000>} or '
                '{"answer": null, "confidence_basis_points": null}, ...], '
                '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} or null}'
                if self.response_contract_version == 3 and self.task_family_id is not None
                    and self.family_contract_version in {5, 6, 7, 8, 9}
                else 'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
                    '"confidence_basis_points": [<integer-0-through-10000-or-null>, ...], '
                    '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} or null}'
                if self.response_contract_version == 2 and self.task_family_id is not None
                    and self.family_contract_version in {5, 6, 7, 8, 9}
                else 'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
                    '"confidence_basis_points": [<integer-0-through-10000-or-null>, ...]}'
                if self.task_family_id is not None and self.family_contract_version in {5, 6, 7, 8, 9}
                else 'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
                    '"inferred_relation": {"multiplier": <integer>, "offset": <integer>} or null}'
                if self.response_contract_version == 2 and self.task_family_id is not None
                else 'Exactly one JSON object: {"answers": [<integer-or-null>, ...]}'
                if self.task_family_id is not None and self.family_contract_version == 4
                else 'Exactly one JSON object: {"answers": [<integer>, ...]}')
            descriptor = {"task_digest": task_digest,
                "task_digest_posture": (
                "salted_private_oracle_commitment:v4"
                    if self.response_contract_version == 4 else
                "salted_private_oracle_commitment:v3"
                    if self.response_contract_version == 3 else
                    "salted_private_oracle_commitment:v2"
                    if self.response_contract_version == 2 else
                    "salted_private_oracle_commitment:v1"),
                "question": question,
                "answer_format": answer_format,
                "probe_inputs": inputs, "probe_count": len(inputs),
                **({"task_family_id": self.task_family_id,
                    "family_posture": "operator_declared_protocol_bound",
                    "requires_task_family_history": self.requires_task_family_history,
                    **({"history_task_family_ids": list(
                        self.history_task_family_ids)}
                        if self.family_contract_version in {6, 9} else {}),
                    **({"recurrence_context_id": self.recurrence_context_id}
                        if self.family_contract_version in {7, 8, 9} else {}),
                    **({"recurrence_context_status": self.recurrence_context_status}
                        if self.family_contract_version in {7, 8, 9} else {}),
                    **({"history_prompt_identity_policy":
                        self.history_prompt_identity_policy}
                        if self.history_prompt_identity_policy is not None else {})}
                    if self.task_family_id is not None else {}),
                **synthetic_training}
            if self.family_contract_version in {7, 8, 9}:
                descriptor["question"] = (
                    f"This task belongs to recurring context {self.recurrence_context_id} "
                    f"with status {self.recurrence_context_status}. "
                    + descriptor["question"])
            if self.response_contract_version in {2, 3, 4}:
                descriptor["response_schema_version"] = response_schema
            if self.source_evaluator_feedback_policy is not None:
                descriptor["source_evaluator_feedback_policy"] = (
                    self.source_evaluator_feedback_policy)
            return descriptor
        return {"task_digest": task_digest,
            "task_digest_posture": "salted_private_oracle_commitment:v1",
            "question": f"Predict the output for input {self.probe_input} from the historical examples.",
            "answer_format": 'Exactly one JSON object: {"answer": <integer>}'}

    def legacy_public_descriptor(self) -> dict[str, Any]:
        """Reproduce the pre-commitment descriptor for historical v1 artifacts."""
        if self.response_contract_version != 1:
            raise DevelopmentalModelReplacementError(
                "objective_task_legacy_descriptor_not_supported_for_response_v2")
        task_digest = _digest(self.specification())
        if self.additional_probe_inputs:
            inputs = [self.probe_input, *self.additional_probe_inputs]
            return {"task_digest": task_digest,
                "question": f"Predict the outputs for inputs {inputs} from the historical examples.",
                "answer_format": 'Exactly one JSON object: {"answers": [<integer>, ...]}',
                "probe_inputs": inputs, "probe_count": len(inputs),
                **({"task_family_id": self.task_family_id,
                    "family_posture": "operator_declared_protocol_bound",
                    "requires_task_family_history": self.requires_task_family_history}
                    if self.task_family_id is not None else {})}
        return {"task_digest": task_digest,
            "question": f"Predict the output for input {self.probe_input} from the historical examples.",
            "answer_format": 'Exactly one JSON object: {"answer": <integer>}'}


@dataclass(frozen=True)
class ModularResiduePredictionTask:
    """Private deterministic oracle for an integer modular-residue suite."""

    modulus: int
    training_examples: tuple[tuple[int, int], ...]
    probe_inputs: tuple[int, ...]
    task_family_id: str = MODULAR_RESIDUE_TASK_FAMILY
    commitment_nonce: str = field(default_factory=lambda: secrets.token_hex(32),
        repr=False)

    def specification(self) -> dict[str, Any]:
        if (type(self.modulus) is not int or not 2 <= self.modulus <= 32
                or self.task_family_id != MODULAR_RESIDUE_TASK_FAMILY
                or not isinstance(self.training_examples, tuple)
                or not 2 <= len(self.training_examples) <= 16
                or any(not isinstance(row, tuple) or len(row) != 2
                    or any(type(value) is not int or not 0 <= value <= 1_000_000
                        for value in row)
                    or row[1] >= self.modulus or row[1] != row[0] % self.modulus
                    for row in self.training_examples)
                or len({row[0] for row in self.training_examples})
                    != len(self.training_examples)
                or not isinstance(self.probe_inputs, tuple)
                or not 2 <= len(self.probe_inputs) <= 16
                or any(type(value) is not int or not 0 <= value <= 1_000_000
                    for value in self.probe_inputs)
                or len(set(self.probe_inputs)) != len(self.probe_inputs)
                or set(self.probe_inputs).intersection(
                    row[0] for row in self.training_examples)
                or not isinstance(self.commitment_nonce, str)
                or re.fullmatch(r"[0-9a-f]{64}", self.commitment_nonce) is None):
            raise DevelopmentalModelReplacementError(
                "modular_residue_task_parameters_invalid")
        matching_moduli = [candidate for candidate in range(2, 33)
            if all(output == value % candidate
                for value, output in self.training_examples)]
        if matching_moduli != [self.modulus]:
            raise DevelopmentalModelReplacementError(
                "modular_residue_training_examples_not_identifying")
        return {"schema_version": MODULAR_RESIDUE_TASK_SCHEMA_V1,
            "modulus": self.modulus,
            "training_examples": [{"input": value, "output": output}
                for value, output in self.training_examples],
            "probe_inputs": list(self.probe_inputs),
            "task_family_id": self.task_family_id,
            "requires_task_family_history": False,
            "oracle_scope": "deterministic_fixture_not_physical_measurement"}

    def public_descriptor(self) -> dict[str, Any]:
        specification = self.specification()
        task_digest = _digest({
            "schema_version": "sentientos.objective_task_commitment:v1",
            "task": specification, "nonce": self.commitment_nonce})
        examples = specification["training_examples"]
        inputs = list(self.probe_inputs)
        return {"task_digest": task_digest,
            "task_digest_posture": "salted_private_oracle_commitment:v1",
            "question": (
                "Each output is the remainder from dividing its input by one "
                "unknown fixed integer modulus from 2 through 32. Use these "
                f"examples: {examples}. Infer the modulus and predict outputs "
                f"for inputs {inputs}. Check the inferred modulus against "
                "every example before answering."),
            "answer_format": (
                'Exactly one JSON object: {"answers": [<integer>, ...]}'),
            "probe_inputs": inputs, "probe_count": len(inputs),
            "task_family_id": self.task_family_id,
            "family_posture": "operator_declared_protocol_bound",
            "requires_task_family_history": False}


def derive_rootless_task_commitment_nonces(master_key: str, *, seed: int,
        task_family_id: str) -> tuple[str, str]:
    """Derive role-separated private nonces shared by matched target plans.

    Keep ``master_key`` in scoring custody. Domain separation makes the
    acquisition and transfer commitments distinct and makes each seed/family
    use a different nonce pair without placing the key in public plans.
    """
    if (not isinstance(master_key, str) or len(master_key) != 64
            or any(character not in "0123456789abcdef" for character in master_key)
            or type(seed) is not int or not 0 < seed <= 2**32 - 1
            or not isinstance(task_family_id, str)
            or task_family_id not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS):
        raise DevelopmentalModelReplacementError(
            "objective_task_commitment_key_binding_invalid")
    key = bytes.fromhex(master_key)
    nonces = []
    for role in ("acquisition", "transfer"):
        message = ("sentientos.rootless_task_commitment_nonce:v1\0"
            + task_family_id + "\0" + str(seed) + "\0" + role).encode("utf-8")
        nonces.append(hmac.new(key, message, hashlib.sha256).hexdigest())
    return nonces[0], nonces[1]


def rootless_integer_affine_transfer_task_pair(seed: int, *,
        task_family_id: str = ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
        history_task_family_ids: tuple[str, ...] | None = None,
        acquisition_probe_count: int = 3,
        transfer_probe_count: int = 3,
        commitment_nonces: tuple[str, str] | None = None,
        transfer_probe_seed: int | None = None,
        transfer_response_contract_version: int = 1,
        recurrence_context_id: str | None = None,
        recurrence_context_status: str | None = None
        ) -> tuple[ObjectivePredictionTask, ObjectivePredictionTask]:
    """Build one fixed-mapping acquisition/transfer pair for a registered family.

    The default preserves v6 seed replay exactly. The v7 family separates
    acquisition inputs (2–9) from an extrapolation range (10–1000). The v8
    family uses an acquisition range above v7 (1001–10000) and a separate
    transfer range (10001–1000000), keeping its novelty-focused probes
    distinct from prior v6/v7 inputs while still requiring a history audit.
    The source-near v9 family uses its one registered 10–1000 band for both
    roles and samples transfer probes from values left after source sampling,
    keeping the paired tasks input-disjoint. Acquisition and transfer sample
    sizes are independently plan-bound.
    Supplying ``recurrence_context_id`` and ``recurrence_context_status`` opts
    into paired v7/v8 contracts. This binds the declared context to both task
    specifications; it does not verify that the context came from an
    evaluator-private roster or authorize cohort acquisition.
    Matched target preflights may provide a private acquisition/transfer nonce
    pair so independently constructed plans commit to the same task. Leave it
    unset for ordinary plans, which continue to receive fresh nonces.
    ``transfer_response_contract_version=2`` requests a declared inferred-rule
    field in the transfer response while retaining the answer and confidence
    fields. Version 4 requests the applicability diagnostic on the held-out
    task; source acquisition remains on version 3 because version 4 requires a
    history-bearing task. Neither declared output proves private reasoning.
    """
    if type(seed) is not int or not 0 < seed <= 2**32 - 1:
        raise DevelopmentalModelReplacementError(
            "objective_task_generation_seed_invalid")
    if (type(acquisition_probe_count) is not int
            or not 1 <= acquisition_probe_count <= 16):
        raise DevelopmentalModelReplacementError(
            "objective_acquisition_probe_count_invalid")
    if type(transfer_probe_count) is not int or not 1 <= transfer_probe_count <= 16:
        raise DevelopmentalModelReplacementError(
            "objective_transfer_probe_count_invalid")
    if (type(transfer_response_contract_version) is not int
            or transfer_response_contract_version not in {1, 2, 3, 4}):
        raise DevelopmentalModelReplacementError(
            "objective_task_response_contract_invalid")
    context_bound = recurrence_context_id is not None
    if (context_bound != (recurrence_context_status is not None)
            or context_bound and (
                not isinstance(recurrence_context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}",
                    recurrence_context_id) is None
                or recurrence_context_status not in {"stable", "changed"}
                or transfer_response_contract_version not in {2, 3, 4})
            or transfer_response_contract_version == 4 and (
                not context_bound or recurrence_context_status != "stable")):
        raise DevelopmentalModelReplacementError(
            "objective_task_recurrence_context_invalid")
    if (commitment_nonces is not None and (
            type(commitment_nonces) is not tuple or len(commitment_nonces) != 2
            or any(not isinstance(nonce, str) or len(nonce) != 64
                or any(character not in "0123456789abcdef"
                    for character in nonce)
                for nonce in commitment_nonces))):
        raise DevelopmentalModelReplacementError(
            "objective_task_commitment_nonce_pair_invalid")
    family = task_family_id
    if (family not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
            or family not in FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES):
        raise DevelopmentalModelReplacementError(
            "objective_task_family_generation_contract_missing")
    if (transfer_probe_seed is not None
            and (type(transfer_probe_seed) is not int
                or not 0 < transfer_probe_seed <= 2**32 - 1)):
        raise DevelopmentalModelReplacementError(
            "objective_transfer_probe_seed_invalid")
    acquisition_generator = random.Random(seed)
    transfer_generator = random.Random(
        seed if transfer_probe_seed is None else transfer_probe_seed)
    registered_ranges = FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES[family]
    if len(registered_ranges) == 1:
        acquisition_range = transfer_range = registered_ranges[0]
    elif len(registered_ranges) == 2:
        acquisition_range, transfer_range = registered_ranges
    else:
        raise DevelopmentalModelReplacementError(
            "objective_task_family_generation_ranges_invalid")
    if acquisition_probe_count > acquisition_range[1] - acquisition_range[0] + 1:
        raise DevelopmentalModelReplacementError(
            "objective_acquisition_probe_count_invalid")
    same_probe_range = acquisition_range == transfer_range
    transfer_population_size = (transfer_range[1] - transfer_range[0] + 1
        - (acquisition_probe_count if same_probe_range else 0))
    if (transfer_probe_count > transfer_population_size
            or same_probe_range and acquisition_probe_count
                + transfer_probe_count
                > transfer_range[1] - transfer_range[0] + 1):
        raise DevelopmentalModelReplacementError(
            "objective_transfer_probe_count_invalid")
    registered_history_families = (history_task_family_ids
        if history_task_family_ids is not None else
        (family,)
        if family in {ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
                ROOTLESS_INTEGER_AFFINE_SOURCE_NEAR_TRANSFER_TASK_FAMILY} else
        (ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY, family)
        if family == ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY else
        (ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
            ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY, family)
        if family == ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY
        else ())
    acquisition_inputs = tuple(sorted(acquisition_generator.sample(
        range(acquisition_range[0], acquisition_range[1] + 1),
        acquisition_probe_count)))
    if same_probe_range:
        acquisition_set = set(acquisition_inputs)
        transfer_population = [value for value in
            range(transfer_range[0], transfer_range[1] + 1)
            if value not in acquisition_set]
    else:
        transfer_population = list(range(transfer_range[0], transfer_range[1] + 1))
    transfer_inputs = tuple(sorted(transfer_generator.sample(
        transfer_population, transfer_probe_count)))
    multiplier, offset = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS[family]
    acquisition_response_contract_version = (
        3 if transfer_response_contract_version == 4 else
        transfer_response_contract_version if context_bound else 1)
    acquisition_nonce_kwargs: dict[str, Any] = {}
    if commitment_nonces is not None:
        acquisition_nonce_kwargs["commitment_nonce"] = commitment_nonces[0]
    acquisition = ObjectivePredictionTask(multiplier=multiplier, offset=offset,
        probe_input=acquisition_inputs[0],
        additional_probe_inputs=acquisition_inputs[1:], task_family_id=family,
        # When the paired transfer requires calibrated selective scoring, use
        # the same confidence-bearing output contract during acquisition.
        # Otherwise the model-generation profiles differ only because one
        # episode asks for confidence, making the progression incomparable.
        family_contract_version=(7 if context_bound else
            5 if registered_history_families else 4),
        response_contract_version=acquisition_response_contract_version,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=recurrence_context_status,
        **acquisition_nonce_kwargs)
    transfer_nonce_kwargs: dict[str, Any] = {}
    if commitment_nonces is not None:
        transfer_nonce_kwargs["commitment_nonce"] = commitment_nonces[1]
    transfer = ObjectivePredictionTask(multiplier=multiplier, offset=offset,
        probe_input=transfer_inputs[0],
        additional_probe_inputs=transfer_inputs[1:], task_family_id=family,
        requires_task_family_history=True,
        family_contract_version=(9 if context_bound and history_task_family_ids is not None else
            8 if context_bound else
            6 if registered_history_families else 4),
        response_contract_version=transfer_response_contract_version,
        history_task_family_ids=tuple(registered_history_families),
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=recurrence_context_status,
        **transfer_nonce_kwargs)
    return acquisition, transfer


def build_variable_mapping_application_roster(master_key: str, *,
        roster_seed: int) -> dict[str, Any]:
    """Create the evaluator-private, balanced 18-mapping application roster.

    The returned mapping coefficients and answer keys are private material.
    Callers must retain this object outside the repository and publish only a
    commitment digest plus bounded, answer-free diagnostics.
    """
    return _build_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, version=1)


def build_variable_mapping_application_roster_v2(master_key: str, *,
        roster_seed: int) -> dict[str, Any]:
    """Build a balanced roster that excludes the exact identity mapping."""
    return _build_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, version=2)


def build_variable_mapping_application_roster_v3(master_key: str, *,
        roster_seed: int) -> dict[str, Any]:
    """Build a distinct three-run roster with 42 support opportunities per mapping."""
    return _build_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, version=3)


def _build_variable_mapping_application_roster(master_key: str, *,
        roster_seed: int, version: int) -> dict[str, Any]:
    if (not isinstance(master_key, str) or len(master_key) != 64
            or any(character not in "0123456789abcdef" for character in master_key)
            or type(version) is not int or version not in {1, 2, 3}
            or type(roster_seed) is not int
            or not 0 < roster_seed <= 2**32 - 1):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_roster_seed_or_key_invalid")
    key = bytes.fromhex(master_key)
    seed_material = hmac.new(key,
        (f"sentientos.variable_mapping_application_roster:v{version}\0"
            + str(roster_seed)).encode("ascii"), hashlib.sha256).digest()
    rng = random.Random(int.from_bytes(seed_material, "big"))
    offset_strata = ((-15, -6), (-5, 5), (6, 15))
    mappings: list[dict[str, int]] = []
    for sign in (-1, 1):
        for stratum_index, (lower, upper) in enumerate(offset_strata):
            magnitudes = [1, 2, 3]
            rng.shuffle(magnitudes)
            offsets = rng.sample(range(lower, upper + 1), 3)
            if (version in {2, 3} and sign == 1 and stratum_index == 1
                    and any(magnitude == 1 and offset == 0
                        for magnitude, offset in zip(magnitudes, offsets,
                            strict=True))):
                for _ in range(128):
                    offsets = rng.sample(range(lower, upper + 1), 3)
                    if not any(magnitude == 1 and offset == 0
                            for magnitude, offset in zip(magnitudes, offsets,
                                strict=True)):
                        break
                else:
                    raise DevelopmentalModelReplacementError(
                        "variable_mapping_identity_exclusion_sampling_failed")
            mappings.extend({"multiplier": sign * magnitude,
                "offset": offset, "offset_stratum": stratum_index}
                for magnitude, offset in zip(magnitudes, offsets, strict=True))
    rng.shuffle(mappings)
    held_out_inputs = rng.sample(range(100, 10_001), 18 * 12)
    pairs: list[dict[str, Any]] = []
    for pair_index, mapping in enumerate(mappings, start=1):
        if version == 3:
            support_domain = [value for value in range(1, 100)
                if mapping["multiplier"] * value + mapping["offset"] != value]
            support_inputs = tuple(rng.sample(support_domain, 42))
            support_inputs_by_run = tuple(support_inputs[index:index + 14]
                for index in range(0, 42, 14))
        else:
            support_inputs = tuple(rng.sample(range(1, 21), 4))
            support_inputs_by_run = (support_inputs[:2], support_inputs[2:])
        probe_start = (pair_index - 1) * 12
        probe_inputs = tuple(held_out_inputs[probe_start:probe_start + 12])
        multiplier, offset = mapping["multiplier"], mapping["offset"]
        if (version in {2, 3} and any(multiplier * value + offset == value
                for value in probe_inputs)):
            raise DevelopmentalModelReplacementError(
                "variable_mapping_identity_probe_overlap")
        source_run_count = len(support_inputs_by_run)
        task_nonces = tuple(hmac.new(key,
            (f"sentientos.variable_mapping_task_nonce:v{version}\0"
                + str(roster_seed) + "\0" + str(pair_index) + "\0" + role
                ).encode("ascii"), hashlib.sha256).hexdigest()
            for role in (*tuple(f"support_run_{index}"
                for index in range(1, source_run_count + 1)), "held_out"))
        pairs.append({
            "pair_id": f"variable-mapping-{pair_index:02d}",
            "multiplier": multiplier,
            "offset": offset,
            "offset_stratum": mapping["offset_stratum"],
            "task_commitment_nonces": list(task_nonces),
            "support_inputs_by_run": [list(run_inputs)
                for run_inputs in support_inputs_by_run],
            "support_outputs_by_run": [[multiplier * value + offset
                for value in run_inputs]
                for run_inputs in support_inputs_by_run],
            "probe_inputs": list(probe_inputs),
            "expected_probe_outputs": [multiplier * value + offset
                for value in probe_inputs],
        })
    roster = {
        "schema_version": f"sentientos.variable_mapping_application_roster:v{version}",
        "roster_seed": roster_seed,
        "pair_count": len(pairs),
        "pair_count_by_slope_sign": {"negative": 9, "positive": 9},
        "pair_count_by_offset_stratum": {"low": 6, "middle": 6, "high": 6},
        "pairs": pairs,
    }
    return {**roster, "roster_digest": _digest(roster)}


def verify_variable_mapping_application_roster(master_key: str, *,
        roster_seed: int, roster: object) -> dict[str, Any]:
    """Replay and exactly compare a private variable-mapping roster."""
    schema_version = (roster.get("schema_version")
        if isinstance(roster, Mapping) else None)
    if schema_version == "sentientos.variable_mapping_application_roster:v1":
        expected = build_variable_mapping_application_roster(master_key,
            roster_seed=roster_seed)
    elif schema_version == "sentientos.variable_mapping_application_roster:v2":
        expected = build_variable_mapping_application_roster_v2(master_key,
            roster_seed=roster_seed)
    elif schema_version == "sentientos.variable_mapping_application_roster:v3":
        expected = build_variable_mapping_application_roster_v3(master_key,
            roster_seed=roster_seed)
    else:
        raise DevelopmentalModelReplacementError(
            "variable_mapping_roster_schema_unsupported")
    if not isinstance(roster, Mapping) or dict(roster) != expected:
        raise DevelopmentalModelReplacementError(
            "variable_mapping_roster_reconstruction_mismatch")
    pairs = expected["pairs"]
    mapping_pairs = {(item["multiplier"], item["offset"]) for item in pairs}
    slopes = [item["multiplier"] for item in pairs]
    probes = [value for item in pairs for value in item["probe_inputs"]]
    task_nonces = [value for item in pairs
        for value in item["task_commitment_nonces"]]
    if (len(pairs) != 18 or len(mapping_pairs) != 18
            or slopes.count(-3) != 3 or slopes.count(-2) != 3
            or slopes.count(-1) != 3 or slopes.count(1) != 3
            or slopes.count(2) != 3 or slopes.count(3) != 3
            or [sum(item["offset_stratum"] == index for item in pairs)
                for index in range(3)] != [6, 6, 6]
            or len(probes) != 216 or len(set(probes)) != 216
            or len(task_nonces) != (72 if schema_version.endswith(":v3")
                else 54) or len(set(task_nonces)) != len(task_nonces)
            or any(not isinstance(value, str) or len(value) != 64
                or any(character not in "0123456789abcdef" for character in value)
                for value in task_nonces)):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_roster_allocation_invalid")
    for item in pairs:
        support_by_run = item["support_inputs_by_run"]
        support = [value for run_inputs in support_by_run
            for value in run_inputs]
        expected_support = [[item["multiplier"] * value + item["offset"]
            for value in run_inputs] for run_inputs in support_by_run]
        expected_run_count = 3 if schema_version.endswith(":v3") else 2
        expected_support_count = 42 if expected_run_count == 3 else 4
        expected_inputs_per_run = 14 if expected_run_count == 3 else 2
        support_upper_bound = 99 if expected_run_count == 3 else 20
        expected_probes = [item["multiplier"] * value + item["offset"]
            for value in item["probe_inputs"]]
        if (len(support_by_run) != expected_run_count
                or any(len(run_inputs) != expected_inputs_per_run
                    for run_inputs in support_by_run)
                or len(support) != expected_support_count
                or len(set(support)) != expected_support_count
                or any(type(value) is not int
                    or not 1 <= value <= support_upper_bound
                    for value in support)
                or len(item["probe_inputs"]) != 12
                or any(type(value) is not int or not 100 <= value <= 10_000
                    for value in item["probe_inputs"])
                or not ((-15 <= item["offset"] <= -6
                        and item["offset_stratum"] == 0)
                    or (-5 <= item["offset"] <= 5
                        and item["offset_stratum"] == 1)
                    or (6 <= item["offset"] <= 15
                        and item["offset_stratum"] == 2))
                or set(support).intersection(item["probe_inputs"])
                or item["support_outputs_by_run"] != expected_support
                or item["expected_probe_outputs"] != expected_probes
                or len(item["task_commitment_nonces"]) != expected_run_count + 1
                or len(set(item["task_commitment_nonces"])) != expected_run_count + 1
                or schema_version.endswith(":v3")
                    and any(item["multiplier"] * value + item["offset"]
                        == value for value in support)
                or schema_version.endswith((":v2", ":v3"))
                    and ((item["multiplier"], item["offset"]) == (1, 0)
                        or any(input_value == output_value
                            for input_value, output_value in zip(
                                item["probe_inputs"],
                                item["expected_probe_outputs"], strict=True)))):
            raise DevelopmentalModelReplacementError(
                "variable_mapping_roster_pair_invalid")
    return {
        "schema_version": ("sentientos.variable_mapping_roster_verification:v3"
            if schema_version.endswith(":v3") else
            "sentientos.variable_mapping_roster_verification:v2"
            if schema_version.endswith(":v2") else
            "sentientos.variable_mapping_roster_verification:v1"),
        "roster_digest": expected["roster_digest"],
        "pair_count": expected["pair_count"],
        "pair_count_by_slope_sign": dict(
            expected["pair_count_by_slope_sign"]),
        "pair_count_by_offset_stratum": dict(
            expected["pair_count_by_offset_stratum"]),
        "mapping_roster_reconstructed": True,
        "probe_roster_reconstructed": True,
        "task_nonces_reconstructed": True,
        "inference_performed": False,
        "authority": False,
    }


def verify_variable_mapping_application_roster_v2(master_key: str, *,
        roster_seed: int, roster: object) -> dict[str, Any]:
    """Verify a new-experiment roster and require the non-identity v2 policy."""
    if (not isinstance(roster, Mapping)
            or roster.get("schema_version") !=
                "sentientos.variable_mapping_application_roster:v2"):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_v2_roster_required")
    return verify_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, roster=roster)


def verify_variable_mapping_application_roster_v3(master_key: str, *,
        roster_seed: int, roster: object) -> dict[str, Any]:
    """Verify the separately versioned 42-opportunity source roster."""
    if (not isinstance(roster, Mapping)
            or roster.get("schema_version") !=
                "sentientos.variable_mapping_application_roster:v3"):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_v3_roster_required")
    return verify_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, roster=roster)


def variable_mapping_application_task_set(*, multiplier: int, offset: int,
        support_inputs_by_run: tuple[tuple[int, ...], ...],
        probe_inputs: tuple[int, ...],
        commitment_nonces: tuple[str, ...] | None = None,
        response_contract_version: int = 1,
        protocol_version: int = 2,
        family_contract_version: int = 5,
        recurrence_context_id: str | None = None,
        recurrence_context_status: str | None = None,
        source_evaluator_feedback: bool = False
        ) -> tuple[ObjectivePredictionTask, ...]:
    """Build support tasks and one held-out task for a fixed mapping.

    The generic family name intentionally does not encode the coefficients.
    Callers must isolate this task's history to the score-bound source records
    for this pair. V2 uses two tasks with two probes each; v3 uses three tasks
    with fourteen probes each. The final task requires history and uses the
    held-out probes. Mapping and answer-key values remain in private plans.
    A v4 response contract selects the actionability schema only for the
    held-out, history-bearing task; source tasks use v3 because they do not
    consume task-family history.
    """
    if (type(protocol_version) is not int or protocol_version not in {2, 3, 4}
            or type(family_contract_version) is not int
            or family_contract_version not in {5, 7}
            or (family_contract_version == 7
                and (not isinstance(recurrence_context_id, str)
                    or re.fullmatch(r"ctx_[0-9a-f]{64}",
                        recurrence_context_id, flags=re.ASCII) is None
                    or recurrence_context_status not in {"stable", "changed"}))
            or (response_contract_version == 4
                and (family_contract_version != 7
                    or not isinstance(recurrence_context_id, str)
                    or recurrence_context_status != "stable"))
            or (family_contract_version != 7
                and (recurrence_context_id is not None
                    or recurrence_context_status is not None))
            or type(source_evaluator_feedback) is not bool
            or (protocol_version == 4 and not source_evaluator_feedback)
            or (source_evaluator_feedback and (
                protocol_version not in {3, 4}
                or family_contract_version != 7))
            or type(multiplier) is not int or multiplier not in {-3, -2, -1, 1, 2, 3}
            or type(offset) is not int or not -15 <= offset <= 15):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_task_coefficients_invalid")
    source_run_count = 1 if protocol_version == 4 else (
        3 if protocol_version == 3 else 2)
    support_inputs_per_run = 14 if protocol_version in {3, 4} else 2
    support_input_upper_bound = 99 if protocol_version in {3, 4} else 20
    if (type(support_inputs_by_run) is not tuple
            or len(support_inputs_by_run) != source_run_count
            or any(type(run_inputs) is not tuple
                or len(run_inputs) != support_inputs_per_run
                or any(type(value) is not int
                    or not 1 <= value <= support_input_upper_bound
                    for value in run_inputs)
                or len(set(run_inputs)) != len(run_inputs)
                for run_inputs in support_inputs_by_run)
            or len(set(value for run_inputs in support_inputs_by_run
                for value in run_inputs)) != source_run_count * support_inputs_per_run):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_support_inputs_invalid")
    if (protocol_version in {3, 4} and any(
            multiplier * value + offset == value
            for run_inputs in support_inputs_by_run for value in run_inputs)):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_identity_support_overlap")
    if (type(probe_inputs) is not tuple or len(probe_inputs) != 12
            or any(type(value) is not int or not 100 <= value <= 10_000
                for value in probe_inputs)
            or len(set(probe_inputs)) != len(probe_inputs)
            or set(probe_inputs).intersection(value
                for run_inputs in support_inputs_by_run for value in run_inputs)):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_probe_inputs_invalid")
    if any(abs(multiplier * value + offset) > 1_000_000
            for value in (*tuple(value for run_inputs in support_inputs_by_run
                for value in run_inputs), *probe_inputs)):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_expected_output_out_of_bounds")
    if (type(response_contract_version) is not int
            or response_contract_version not in {1, 2, 3, 4}):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_response_contract_invalid")
    if (commitment_nonces is not None and (
            type(commitment_nonces) is not tuple
            or len(commitment_nonces) != source_run_count + 1
            or any(not isinstance(nonce, str) or len(nonce) != 64
                or any(character not in "0123456789abcdef" for character in nonce)
                for nonce in commitment_nonces)
            or len(set(commitment_nonces)) != source_run_count + 1)):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_task_commitment_nonces_invalid")

    def task(inputs: tuple[int, ...], *, requires_history: bool,
            nonce_index: int) -> ObjectivePredictionTask:
        nonce_kwargs: dict[str, Any] = {}
        if commitment_nonces is not None:
            nonce_kwargs["commitment_nonce"] = commitment_nonces[nonce_index]
        return ObjectivePredictionTask(multiplier=multiplier, offset=offset,
            probe_input=inputs[0], additional_probe_inputs=inputs[1:],
            task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
            requires_task_family_history=requires_history,
            family_contract_version=family_contract_version,
            recurrence_context_id=recurrence_context_id,
            recurrence_context_status=recurrence_context_status,
            response_contract_version=(3 if response_contract_version == 4
                and not requires_history else response_contract_version),
            source_evaluator_feedback_policy=(OBJECTIVE_SOURCE_FEEDBACK_POLICY
                if source_evaluator_feedback and not requires_history else None),
            **nonce_kwargs)

    source_tasks = tuple(task(inputs, requires_history=False,
        nonce_index=index) for index, inputs in enumerate(support_inputs_by_run))
    held_out = task(probe_inputs, requires_history=True,
        nonce_index=source_run_count)
    public_target = held_out.public_descriptor()
    # Rebuild the target descriptor with neutral oracle parameters but the
    # exact same public task shape and nonce. Every public field except the
    # salted commitment must be independent of the private mapping.
    neutral_target = ObjectivePredictionTask(multiplier=0, offset=0,
        probe_input=held_out.probe_input,
        additional_probe_inputs=held_out.additional_probe_inputs,
        task_family_id=held_out.task_family_id,
        requires_task_family_history=held_out.requires_task_family_history,
        commitment_nonce=held_out.commitment_nonce,
        family_contract_version=held_out.family_contract_version,
        recurrence_context_id=held_out.recurrence_context_id,
        recurrence_context_status=held_out.recurrence_context_status,
        history_task_family_ids=held_out.history_task_family_ids,
        history_prompt_identity_policy=held_out.history_prompt_identity_policy,
        response_contract_version=held_out.response_contract_version)
    neutral_public_target = neutral_target.public_descriptor()
    public_target_without_commitment = {key: value for key, value
        in public_target.items() if key != "task_digest"}
    neutral_target_without_commitment = {key: value for key, value
        in neutral_public_target.items() if key != "task_digest"}
    expected_public_target_fields = {
        "task_digest", "task_digest_posture", "question", "answer_format",
        "probe_inputs", "probe_count", "task_family_id", "family_posture",
        "requires_task_family_history",
    }
    if held_out.family_contract_version == 7:
        expected_public_target_fields.update({
            "recurrence_context_id", "recurrence_context_status"})
    expected_task_digest_posture = "salted_private_oracle_commitment:v1"
    if held_out.response_contract_version in {2, 3, 4}:
        expected_public_target_fields.add("response_schema_version")
        expected_task_digest_posture = (
            "salted_private_oracle_commitment:v4"
            if held_out.response_contract_version == 4 else
            "salted_private_oracle_commitment:v3"
            if held_out.response_contract_version == 3 else
            "salted_private_oracle_commitment:v2")
        expected_task_digest = _digest({
            "schema_version": (
                "sentientos.objective_task_commitment:v4"
                if held_out.response_contract_version == 4 else
                "sentientos.objective_task_commitment:v3"
                if held_out.response_contract_version == 3 else
                "sentientos.objective_task_commitment:v2"),
            "task": held_out.specification(),
            "nonce": held_out.commitment_nonce,
            "response_schema_version": (
                TASK_RESPONSE_CONTRACT_ACTIONABILITY_V4
                if held_out.response_contract_version == 4 else
                TASK_RESPONSE_CONTRACT_EVIDENCE_V3
                if held_out.response_contract_version == 3 else
                TASK_RESPONSE_CONTRACT_EVIDENCE_V2),
        })
    else:
        expected_task_digest = _digest({
            "schema_version": "sentientos.objective_task_commitment:v1",
            "task": held_out.specification(),
            "nonce": held_out.commitment_nonce,
        })
    private_target_fields = {
        "multiplier", "offset", "expected_probe_outputs", "answer_key",
        "support_outputs_by_run", "synthetic_training_observations",
        "commitment_nonce", "task_commitment_nonce", "nonce",
    }

    def contains_private_target_field(value: Any) -> bool:
        if isinstance(value, Mapping):
            return (bool(private_target_fields.intersection(value))
                or any(contains_private_target_field(item)
                    for item in value.values()))
        if isinstance(value, (list, tuple)):
            return any(contains_private_target_field(item) for item in value)
        return False

    if (not held_out.requires_task_family_history
            or public_target.get("requires_task_family_history") is not True
            or public_target.get("task_family_id")
                != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or set(public_target) != expected_public_target_fields
            or public_target.get("task_digest_posture")
                != expected_task_digest_posture
            or public_target.get("task_digest") != expected_task_digest
            or public_target.get("probe_inputs") != list(probe_inputs)
            or public_target_without_commitment
                != neutral_target_without_commitment
            or public_target.get("task_digest")
                == neutral_public_target.get("task_digest")
            or contains_private_target_field(public_target)
            or "Parameters are hidden." not in public_target.get("question", "")):
        raise DevelopmentalModelReplacementError(
            "variable_mapping_target_descriptor_privacy_invalid")
    return (*source_tasks, held_out)


def _objective_plan(task: ObjectivePredictionTask | ModularResiduePredictionTask,
        protocol: ModelReplacementProtocol) -> dict[str, Any]:
    schema = task.specification().get("schema_version")
    suite = _is_objective_integer_suite(schema)
    selective_family_suite = task.specification().get("schema_version") in {
        FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6,
        FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    calibrated_family_suite = task.specification().get("schema_version") in {
        FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
        FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    semantic = {"schema_version": "sentientos.objective_task_plan:v2",
        "protocol_id": protocol.protocol_id, "protocol_digest": protocol.protocol_digest,
        "causal_context_digest": protocol.causal_context_digest,
        "task": task.specification(), "task_commitment_nonce": task.commitment_nonce,
        "task_descriptor": task.public_descriptor(),
        "condition_order": list(CONDITION_ORDER),
        "rubric": ("modular_residue_prediction_suite_v1"
            if schema == MODULAR_RESIDUE_TASK_SCHEMA_V1 else
            "calibrated_selective_integer_answer_suite_v1"
            if calibrated_family_suite else
            "selective_integer_answer_suite_v1" if selective_family_suite else
            "exact_integer_answer_suite_v2" if suite else "exact_integer_answer_v1"),
        "authority": False}
    public_semantic = {key: value for key, value in semantic.items()
        if key not in {"task", "task_commitment_nonce"}}
    return {**semantic, "plan_digest": _digest(public_semantic)}


def _legacy_objective_plan(task: ObjectivePredictionTask,
                           protocol: ModelReplacementProtocol) -> dict[str, Any]:
    """Rebuild the original oracle-bearing v1 plan only for historical custody."""
    suite = _is_objective_integer_suite(task.specification().get("schema_version"))
    selective_family_suite = task.specification().get("schema_version") in {
        FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5}
    semantic = {"schema_version": "sentientos.objective_task_plan:v1",
        "protocol_id": protocol.protocol_id, "protocol_digest": protocol.protocol_digest,
        "causal_context_digest": protocol.causal_context_digest,
        "task": task.specification(), "task_descriptor": task.legacy_public_descriptor(),
        "condition_order": list(CONDITION_ORDER),
        "rubric": ("selective_integer_answer_suite_v1" if selective_family_suite else
            "exact_integer_answer_suite_v2" if suite else "exact_integer_answer_v1"),
        "authority": False}
    return {**semantic, "plan_digest": _digest(semantic)}


def _objective_expected_answers(task: Mapping[str, Any]) -> list[int]:
    """Return private oracle answers for a supported objective task schema.

    Keep the oracle calculation in one place so scoring, probe evaluation,
    and answer-example exclusion cannot silently implement different rules.
    The returned values are private evaluator material and must not be added
    to a public task descriptor or protocol projection.
    """
    schema = task.get("schema_version")
    task_contract = OBJECTIVE_TASK_CONTRACT_BY_SCHEMA.get(schema)
    if task_contract is None:
        raise DevelopmentalModelReplacementError(
            "objective_task_oracle_schema_unsupported")
    mechanism, output_shape = task_contract
    if mechanism == "integer_modular_residue_classification":
        modulus = task.get("modulus")
        examples = task.get("training_examples")
        probes = task.get("probe_inputs")
        if (schema != MODULAR_RESIDUE_TASK_SCHEMA_V1
                or type(modulus) is not int or not 2 <= modulus <= 32
                or task.get("task_family_id") != MODULAR_RESIDUE_TASK_FAMILY
                or task.get("requires_task_family_history") is not False
                or not isinstance(examples, list) or not 2 <= len(examples) <= 16
                or any(not isinstance(row, Mapping)
                    or set(row) != {"input", "output"}
                    or type(row.get("input")) is not int
                    or not 0 <= row["input"] <= 1_000_000
                    or type(row.get("output")) is not int
                    or row["output"] != row["input"] % modulus
                    for row in examples)
                or len({row["input"] for row in examples}) != len(examples)
                or not isinstance(probes, list) or not 2 <= len(probes) <= 16
                or any(type(value) is not int or not 0 <= value <= 1_000_000
                    for value in probes)
                or len(set(probes)) != len(probes)
                or set(probes).intersection(row["input"] for row in examples)):
            raise DevelopmentalModelReplacementError(
                "modular_residue_task_parameters_invalid")
        matching_moduli = [candidate for candidate in range(2, 33)
            if all(row["output"] == row["input"] % candidate
                for row in examples)]
        if matching_moduli != [modulus]:
            raise DevelopmentalModelReplacementError(
                "modular_residue_training_examples_not_identifying")
        return [value % modulus for value in probes]
    if mechanism != "affine_integer_prediction":
        raise DevelopmentalModelReplacementError(
            "objective_task_oracle_mechanism_unsupported")
    multiplier, offset = task.get("multiplier"), task.get("offset")
    probes = task.get("probe_inputs") if output_shape == "integer_suite" else [
        task.get("probe_input")]
    if (type(multiplier) is not int or abs(multiplier) > 1_000_000
            or type(offset) is not int or abs(offset) > 1_000_000
            or not isinstance(probes, list)
            or not 1 <= len(probes) <= 16
            or any(type(value) is not int or abs(value) > 1_000_000
                for value in probes)
            or len(set(probes)) != len(probes)):
        raise DevelopmentalModelReplacementError(
            "objective_task_oracle_parameters_invalid")
    return [multiplier * probe + offset for probe in probes]


def _objective_score(plan: Mapping[str, Any], output: object, output_digest: object,
                     *, output_truncated: bool = False,
                     response_contract_version_override: int | None = None
                     ) -> dict[str, Any]:
    task = plan["task"]
    is_suite = _is_objective_integer_suite(task.get("schema_version"))
    selective_family_suite = task.get("schema_version") in {
        FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6,
        FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    calibrated_family_suite = task.get("schema_version") in {
        FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
        FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    response_contract_version = (
        response_contract_version_override
        if response_contract_version_override is not None else
        _response_contract_version_from_descriptor(
            plan.get("task_descriptor")))
    if (type(response_contract_version) is not int
            or response_contract_version not in {1, 2, 3, 4}):
        raise DevelopmentalModelReplacementError(
            "objective_task_response_contract_invalid")
    if is_suite:
        probes = task.get("probe_inputs")
        if (not isinstance(probes, list) or not 2 <= len(probes) <= 16
                or any(type(value) is not int or abs(value) > 1_000_000 for value in probes)
                or len(set(probes)) != len(probes)):
            raise DevelopmentalModelReplacementError("objective_task_plan_invalid")
        expected = _objective_expected_answers(task)
    else:
        expected = _objective_expected_answers(task)[0]
    status, answer, correct = "output_unavailable", None, None
    correct_count: int | None = None
    confidence: list[Any] | None = None
    actionability: dict[str, Any] | None = None
    if type(output_truncated) is not bool:
        raise DevelopmentalModelReplacementError("objective_output_truncation_invalid")
    if output_truncated:
        if not isinstance(output_digest, str) or not output_digest:
            raise DevelopmentalModelReplacementError("objective_output_digest_missing")
        status = "output_truncated"
    elif output is not None:
        if not isinstance(output, str):
            raise DevelopmentalModelReplacementError("objective_output_size_or_type_invalid")
        digest = _digest({"output": output})
        if output_digest not in {digest, digest[7:]}:
            raise DevelopmentalModelReplacementError("objective_output_digest_mismatch")
        if len(output.encode("utf-8")) > (1024 if is_suite else 256):
            # The receipt binds the complete live response even when it exceeds
            # the parser's retention/scoring bound. Preserve the negative
            # evidence classification without retaining or parsing the bytes.
            status, correct = "invalid_answer", False
        def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            result: dict[str, Any] = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate_answer_key")
                result[key] = value
            return result
        try:
            if status == "invalid_answer":
                raise ValueError("answer_size_invalid")
            parsed = _strict_model_replacement_json_loads(output,
                object_pairs_hook=unique_object)
            expected_key = "answers" if is_suite else "answer"
            expected_output_fields = ({expected_key, "confidence_basis_points"}
                if calibrated_family_suite else {expected_key})
            if response_contract_version == 3:
                expected_output_fields = {"responses", "inferred_relation"}
            elif response_contract_version == 4:
                expected_output_fields = {"candidate_applicability",
                    "applicability_reason_code", "candidate_conditional_predictions",
                    "final_answers", "confidence_basis_points", "inferred_relation"}
            elif response_contract_version == 2:
                expected_output_fields.add("inferred_relation")
            if not isinstance(parsed, dict) or set(parsed) != expected_output_fields:
                raise ValueError("answer_shape_invalid")
            if response_contract_version in {2, 3, 4}:
                relation = parsed["inferred_relation"]
                if (relation is not None and (not isinstance(relation, dict)
                        or set(relation) != {"multiplier", "offset"}
                        or type(relation.get("multiplier")) is not int
                        or type(relation.get("offset")) is not int
                        or abs(relation["multiplier"]) > 1_000_000
                        or abs(relation["offset"]) > 1_000_000)):
                    raise ValueError("inferred_relation_shape_invalid")
            if response_contract_version == 3:
                responses = parsed.get("responses")
                if not isinstance(responses, list) or len(responses) != len(expected):
                    raise ValueError("response_items_shape_invalid")
                normalized_answers: list[int | None] = []
                normalized_confidence: list[int | None] = []
                for response in responses:
                    if (not isinstance(response, dict)
                            or set(response) != {"answer", "confidence_basis_points"}):
                        raise ValueError("response_item_shape_invalid")
                    item_answer = response["answer"]
                    item_confidence = response["confidence_basis_points"]
                    if item_answer is None and item_confidence is None:
                        normalized_answers.append(None)
                        normalized_confidence.append(None)
                    elif (type(item_answer) is int
                            and type(item_confidence) is int
                            and 0 <= item_confidence <= 10_000):
                        normalized_answers.append(item_answer)
                        normalized_confidence.append(item_confidence)
                    else:
                        raise ValueError("response_answer_confidence_pair_invalid")
                answer = normalized_answers
                confidence = normalized_confidence
            elif response_contract_version == 4:
                applicability = parsed["candidate_applicability"]
                reason = parsed["applicability_reason_code"]
                conditional = parsed["candidate_conditional_predictions"]
                final_answers = parsed["final_answers"]
                confidence_values = parsed["confidence_basis_points"]
                if (applicability not in {"apply", "reject", "uncertain", "none"}
                        or reason not in {"matching_context", "context_conflict",
                            "insufficient_context", "candidate_absent", "other"}
                        or not isinstance(conditional, list)
                        or len(conditional) != len(expected)
                        or any(type(item) is not int and item is not None
                            for item in conditional)
                        or not isinstance(final_answers, list)
                        or len(final_answers) != len(expected)
                        or any(type(item) is not int and item is not None
                            for item in final_answers)
                        or not isinstance(confidence_values, list)
                        or len(confidence_values) != len(expected)
                        or any((actual is None and value is not None)
                            or (actual is not None and (type(value) is not int
                                or not 0 <= value <= 10_000))
                            for actual, value in zip(final_answers, confidence_values))
                        or ((applicability == "none") != (reason == "candidate_absent"))
                        or (applicability == "none" and any(
                            item is not None for item in conditional))):
                    raise ValueError("actionability_diagnostic_invalid")
                actionability = {"candidate_applicability": applicability,
                    "applicability_reason_code": reason,
                    "candidate_conditional_predictions": conditional}
                answer = final_answers
                confidence = confidence_values
            else:
                answer = parsed[expected_key]
                confidence = (parsed["confidence_basis_points"]
                    if calibrated_family_suite else None)
            if is_suite:
                if (not isinstance(answer, list) or len(answer) != len(expected)
                        or any(type(item) is not int and not (
                            selective_family_suite and item is None) for item in answer)):
                    raise ValueError("answer_shape_invalid")
            elif type(answer) is not int:
                raise ValueError("answer_shape_invalid")
            if calibrated_family_suite:
                if (not isinstance(confidence, list)
                        or len(confidence) != len(expected)
                        or any((actual is None and value is not None)
                            or (actual is not None and (type(value) is not int
                                or not 0 <= value <= 10_000))
                            for actual, value in zip(answer, confidence))):
                    raise ValueError("confidence_shape_invalid")
            correct = answer == expected
            status = "correct" if correct else "incorrect"
            if is_suite:
                answer_values = cast(list[Any], answer)
                expected_values = cast(list[int], expected)
                correct_count = sum(type(actual) is int and actual == target
                    for actual, target in zip(answer_values, expected_values))
        except (ValueError, TypeError):
            status, correct = "invalid_answer", False
    if status == "invalid_answer":
        # A malformed response can contain arbitrary sensitive text. Retain only
        # the negative classification and its receipt-bound digest, never bytes.
        answer = None
    family_suite = _has_objective_probe_results(task.get("schema_version"))
    if selective_family_suite and isinstance(answer, list) and any(
            item is None for item in answer):
        # A selective result contains evaluator-unknown probes. Keep those
        # separate from known incorrect answers in the aggregate posture.
        status, correct = "selective", None
    semantic = {"schema_version": ("sentientos.objective_task_score:v3" if family_suite
            else "sentientos.objective_task_score:v2"),
        "plan_digest": plan["plan_digest"],
        "task_digest": plan["task_descriptor"]["task_digest"],
        "output_digest": output_digest,
        "output_retention_posture": (
            "live_bytes_digest_verified_not_retained" if status in {
                "correct", "incorrect", "selective"}
            else "live_bytes_invalid_answer_not_retained" if status == "invalid_answer"
            else "output_bytes_truncated_before_scoring" if status == "output_truncated"
            else "output_bytes_unavailable"),
        "status": status, "answer": answer, "correct": correct,
        "evaluator": (
            "deterministic_integer_modular_residue_suite_oracle_v1"
            if task.get("schema_version") == MODULAR_RESIDUE_TASK_SCHEMA_V1 else
            "deterministic_exact_integer_suite_oracle_v2" if is_suite else
            "deterministic_exact_integer_oracle_v1")}
    if is_suite:
        semantic["probe_count"] = len(expected)
        semantic["correct_count"] = correct_count if correct_count is not None else 0
        if status in {"output_unavailable", "output_truncated"}:
            semantic["correct_count"] = None
    if selective_family_suite:
        semantic["schema_version"] = ("sentientos.objective_task_score:v6"
            if calibrated_family_suite else "sentientos.objective_task_score:v5")
        semantic["answered_count"] = (sum(type(item) is int for item in answer)
            if isinstance(answer, list) and status in {"correct", "incorrect", "selective"} else None)
        semantic["abstained_count"] = (len(answer) - semantic["answered_count"]
            if isinstance(answer, list) and semantic["answered_count"] is not None else None)
    if calibrated_family_suite:
        semantic["confidence_basis_points"] = confidence if status in {
            "correct", "incorrect", "selective"} else None
        calibration_pairs = ([(value, actual == target)
            for value, actual, target in zip(confidence or [], answer or [], expected)
            if type(value) is int and type(actual) is int]
            if status in {"correct", "incorrect", "selective"} else [])
        semantic["brier_squared_error_sum_basis_points_squared"] = sum(
            (value - (10_000 if is_correct else 0)) ** 2
            for value, is_correct in calibration_pairs)
        semantic["brier_scored_answer_count"] = len(calibration_pairs)
    if response_contract_version == 4:
        semantic["schema_version"] = "sentientos.objective_task_score:v7"
        semantic.update(actionability or {
            "candidate_applicability": None,
            "applicability_reason_code": None,
            "candidate_conditional_predictions": None})
    if family_suite:
        answer_values = answer if isinstance(answer, list) else []
        probes = task.get("probe_inputs", [])
        confidence_values = confidence if calibrated_family_suite and isinstance(
            confidence, list) else [None] * len(answer_values)
        semantic["probe_results"] = ([{"probe_input": probe,
            "observed_answer": actual,
            "correct": (actual == target if type(actual) is int else None),
            **({"confidence_basis_points": confidence_value}
                if calibrated_family_suite else {}),
            **({"abstained": True} if selective_family_suite and actual is None else {})}
            for probe, actual, target, confidence_value in zip(probes,
                answer_values, expected, confidence_values)]
            if status in {"correct", "incorrect", "selective"} else [])
    return {**semantic, "score_digest": _digest(semantic)}


def _objective_source_evaluator_feedback(plan: Mapping[str, Any],
        score: Mapping[str, Any]) -> dict[str, Any] | None:
    """Build a separate source-only evaluator disclosure without rewriting predictions.

    The feedback is available only for registered task-family source tasks,
    identified by ``requires_task_family_history is False``. Held-out tasks
    require history and therefore never disclose their oracle outputs through
    this channel. The caller binds the returned object into the verified
    observation after the model attempt.
    """
    task = plan.get("task")
    descriptor = plan.get("task_descriptor")
    if (not isinstance(task, Mapping) or not isinstance(descriptor, Mapping)
            or not isinstance(task.get("task_family_id"), str)
            or not task.get("task_family_id")
            or task.get("requires_task_family_history") is not False
            or task.get("source_evaluator_feedback_policy")
                != OBJECTIVE_SOURCE_FEEDBACK_POLICY
            or descriptor.get("requires_task_family_history") is not False
            or descriptor.get("source_evaluator_feedback_policy")
                != OBJECTIVE_SOURCE_FEEDBACK_POLICY
            or descriptor.get("task_family_id") != task.get("task_family_id")):
        return None
    if (score.get("plan_digest") != plan.get("plan_digest")
            or score.get("task_digest") != descriptor.get("task_digest")
            or score.get("evaluator") !=
                "deterministic_exact_integer_suite_oracle_v2"
            or score.get("schema_version") not in {
                "sentientos.objective_task_score:v3",
                "sentientos.objective_task_score:v4",
                "sentientos.objective_task_score:v5",
                "sentientos.objective_task_score:v6"}
            or score.get("status") not in {
                "correct", "incorrect", "selective", "invalid_answer"}
            or not isinstance(score.get("score_digest"), str)
            or score.get("score_digest") != _digest({key: value
                for key, value in score.items() if key != "score_digest"})):
        raise DevelopmentalModelReplacementError(
            "objective_source_feedback_score_binding_invalid")
    probes = task.get("probe_inputs")
    results = score.get("probe_results")
    expected = _objective_expected_answers(task)
    invalid_response = score.get("status") == "invalid_answer"
    if invalid_response:
        if score.get("probe_results") != []:
            raise DevelopmentalModelReplacementError(
                "objective_source_feedback_probe_binding_invalid")
        results = [{"probe_input": probe, "observed_answer": None,
            "correct": None, "response_status": "invalid_answer"}
            for probe in probes] if isinstance(probes, list) else None
    if (not isinstance(probes, list) or len(probes) != len(expected)
            or not isinstance(results, list) or len(results) != len(probes)
            or score.get("probe_count") != len(probes)):
        raise DevelopmentalModelReplacementError(
            "objective_source_feedback_probe_binding_invalid")
    feedback_rows: list[dict[str, Any]] = []
    for probe, target, result in zip(probes, expected, results, strict=True):
        if not isinstance(result, Mapping) or result.get("probe_input") != probe:
            raise DevelopmentalModelReplacementError(
                "objective_source_feedback_probe_binding_invalid")
        prediction = result.get("observed_answer")
        response_status = score["status"]
        invalid_response = response_status == "invalid_answer"
        abstained = result.get("abstained") is True
        evaluator_correct = result.get("correct")
        expected_correct = prediction == target if type(prediction) is int else None
        invalid_outcome_valid = (invalid_response
            and result.get("response_status") == "invalid_answer"
            and prediction is None and evaluator_correct is None
            and "abstained" not in result)
        scored_outcome_valid = (not invalid_response
            and type(evaluator_correct) in {bool, type(None)}
            and evaluator_correct is expected_correct
            and abstained == (prediction is None)
            and (not abstained or evaluator_correct is None))
        if (type(probe) is not int
                or not (invalid_outcome_valid or scored_outcome_valid)):
            raise DevelopmentalModelReplacementError(
                "objective_source_feedback_outcome_binding_invalid")
        feedback_rows.append({
            "probe_input": probe,
            "model_prediction": prediction,
            "model_evaluator_correct": evaluator_correct,
            "model_abstained": abstained if not invalid_response else False,
            "source_feedback_answer": target,
        })
    semantic = {
        "schema_version": "sentientos.objective_source_evaluator_feedback:v2",
        "model_response_status": score["status"],
        "task_role": "source_task_not_history_required",
        "task_family_id": task["task_family_id"],
        "task_digest": descriptor["task_digest"],
        "source_plan_digest": plan["plan_digest"],
        "source_score_digest": score["score_digest"],
        "evaluator": score["evaluator"],
        "disclosure_rule": "deterministic_source_evaluator_after_attempt:v1",
        "feedback_observation_count": len(feedback_rows),
        "additional_model_calls": 0,
        "labels_are_source_only": True,
        "authority": False,
        "rows": feedback_rows,
    }
    return {**semantic, "feedback_digest": _digest(semantic)}


def _objective_score_v4_legacy(plan: Mapping[str, Any], output: object,
        output_digest: object, *, output_truncated: bool = False) -> dict[str, Any]:
    """Recompute historical v4 selective scores with their original aggregate semantics."""
    current = _objective_score(plan, output, output_digest,
        output_truncated=output_truncated)
    semantic = {key: value for key, value in current.items() if key != "score_digest"}
    if semantic.get("schema_version") != "sentientos.objective_task_score:v5":
        return current
    semantic["schema_version"] = "sentientos.objective_task_score:v4"
    if semantic.get("status") == "selective":
        semantic["status"] = "incorrect"
        semantic["correct"] = False
    semantic["score_digest"] = _digest(semantic)
    return semantic


def _objective_score_legacy(plan: Mapping[str, Any], output: object,
                            output_digest: object) -> dict[str, Any]:
    """Reproduce the historical v1 record shape without changing its verifier."""
    current = _objective_score(plan, output, output_digest)
    semantic = {key: value for key, value in current.items()
        if key not in {"schema_version", "output_retention_posture", "score_digest"}}
    if current.get("status") == "invalid_answer" and isinstance(output, str):
        is_suite = _is_objective_integer_suite(
            plan.get("task", {}).get("schema_version"))
        expected_key = "answers" if is_suite else "answer"
        def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            parsed: dict[str, Any] = {}
            for key, value in pairs:
                if key in parsed:
                    raise ValueError("duplicate_answer_key")
                parsed[key] = value
            return parsed
        try:
            parsed = _strict_model_replacement_json_loads(output,
                object_pairs_hook=unique_object)
            semantic["answer"] = parsed.get(expected_key) if isinstance(parsed, dict) else None
        except (TypeError, ValueError):
            semantic["answer"] = None
    semantic["output_text"] = output
    return {**semantic, "score_digest": _digest(semantic)}


def _verify_objective_score(plan: Mapping[str, Any], score: object,
                            expected_output_digest: object, *,
                            output_truncated: bool = False) -> dict[str, Any]:
    """Verify new digest-only scores and preserve compatibility with legacy v1 scores."""
    if not isinstance(score, Mapping):
        raise DevelopmentalModelReplacementError("objective_score_invalid")
    value = dict(score)
    if type(output_truncated) is not bool:
        raise DevelopmentalModelReplacementError("objective_output_truncation_invalid")
    # Historical score records include output_text. Verify them with their original
    # byte-retaining contract; newly produced records never include that field.
    if "output_text" in value:
        output = value.get("output_text")
        retained_digest = value.get("output_digest")
        expected = _objective_score_legacy(plan, output, retained_digest)
        if (output is not None and retained_digest != expected_output_digest
                or output is None and retained_digest not in {None, expected_output_digest}):
            raise DevelopmentalModelReplacementError("objective_score_output_digest_mismatch")
        if value != expected:
            raise DevelopmentalModelReplacementError("objective_score_binding_invalid")
        return value
    expected_fields = {"schema_version", "plan_digest", "task_digest", "output_digest",
        "output_retention_posture", "status", "answer", "correct", "evaluator",
        "score_digest"}
    task_schema = plan.get("task", {}).get("schema_version")
    is_suite = _is_objective_integer_suite(task_schema)
    if is_suite:
        expected_fields |= {"probe_count", "correct_count"}
    family_schema = plan.get("task", {}).get("schema_version")
    family_suite = _has_objective_probe_results(family_schema)
    selective_family_suite = family_schema in {FAMILY_TASK_SCHEMA_V4,
        FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
        FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    calibrated_family_suite = family_schema in {
        FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
        FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    if family_suite:
        expected_fields.add("probe_results")
    if selective_family_suite:
        expected_fields |= {"answered_count", "abstained_count"}
    if calibrated_family_suite:
        expected_fields |= {"confidence_basis_points",
            "brier_squared_error_sum_basis_points_squared",
            "brier_scored_answer_count"}
    response_contract_version = _response_contract_version_from_descriptor(
        plan.get("task_descriptor"))
    if response_contract_version == 4:
        expected_fields |= {"candidate_applicability",
            "applicability_reason_code", "candidate_conditional_predictions"}
    expected_score_schemas = ({"sentientos.objective_task_score:v7"}
        if response_contract_version == 4 else
        {"sentientos.objective_task_score:v6"}
        if calibrated_family_suite else
        {"sentientos.objective_task_score:v4",
            "sentientos.objective_task_score:v5"} if selective_family_suite else
        {"sentientos.objective_task_score:v3"} if family_suite else
        {"sentientos.objective_task_score:v2"})
    score_schema = value.get("schema_version")
    if not isinstance(score_schema, str) or score_schema not in expected_score_schemas:
        raise DevelopmentalModelReplacementError("objective_score_binding_invalid")
    if (set(value) != expected_fields
            or value.get("plan_digest") != plan.get("plan_digest")
            or value.get("task_digest") != plan.get("task_descriptor", {}).get("task_digest")
            or value.get("evaluator") != (
                "deterministic_integer_modular_residue_suite_oracle_v1"
                if task_schema == MODULAR_RESIDUE_TASK_SCHEMA_V1 else
                "deterministic_exact_integer_suite_oracle_v2" if is_suite else
                "deterministic_exact_integer_oracle_v1")
            or value.get("score_digest") != _digest({key: item for key, item in value.items()
                if key != "score_digest"})):
        raise DevelopmentalModelReplacementError("objective_score_binding_invalid")
    status = value.get("status")
    if not isinstance(status, str):
        raise DevelopmentalModelReplacementError("objective_score_status_invalid")
    if status in {"correct", "incorrect", "selective"}:
        if output_truncated or value.get("output_digest") != expected_output_digest:
            raise DevelopmentalModelReplacementError("objective_score_output_digest_mismatch")
        answer_key = "answers" if is_suite else "answer"
        if response_contract_version == 4:
            canonical = {
                "candidate_applicability": value.get("candidate_applicability"),
                "applicability_reason_code": value.get("applicability_reason_code"),
                "candidate_conditional_predictions": value.get(
                    "candidate_conditional_predictions"),
                "final_answers": value.get("answer"),
                "confidence_basis_points": value.get("confidence_basis_points"),
                "inferred_relation": None}
        elif response_contract_version == 3:
            answers = value.get("answer")
            confidences = value.get("confidence_basis_points")
            if (not isinstance(answers, list) or not isinstance(confidences, list)
                    or len(answers) != len(confidences)):
                raise DevelopmentalModelReplacementError(
                    "objective_score_answer_invalid")
            canonical = {"responses": [{
                "answer": answer,
                "confidence_basis_points": confidence,
            } for answer, confidence in zip(answers, confidences, strict=True)],
                "inferred_relation": None}
        else:
            canonical = {answer_key: value.get("answer")}
            if calibrated_family_suite:
                canonical["confidence_basis_points"] = value.get(
                    "confidence_basis_points")
        canonical_output = json.dumps(canonical,
            sort_keys=True, separators=(",", ":"))
        try:
            # Recompute semantic correctness from normalized JSON, while keeping
            # the digest bound to the exact bytes returned by the model. The
            # canonical serialization has a different digest whenever the live
            # response contains harmless whitespace.
            canonical_digest = _digest({"output": canonical_output})
            scorer = (_objective_score_v4_legacy
                if value.get("schema_version") == "sentientos.objective_task_score:v4"
                else _objective_score)
            if response_contract_version == 2:
                expected = _objective_score(plan, canonical_output,
                    canonical_digest, response_contract_version_override=1)
            else:
                expected = scorer(plan, canonical_output, canonical_digest)
        except (TypeError, ValueError) as exc:
            raise DevelopmentalModelReplacementError("objective_score_answer_invalid") from exc
        expected["output_digest"] = expected_output_digest
        expected["score_digest"] = _digest({key: item for key, item in expected.items()
            if key != "score_digest"})
        if value != expected:
            raise DevelopmentalModelReplacementError("objective_score_binding_invalid")
    elif status == "invalid_answer":
        # Negative classifications are safe to retain without the raw invalid
        # bytes; they cannot confer success, and remain bound to the invocation.
        if (output_truncated or value.get("output_digest") != expected_output_digest
                or not isinstance(expected_output_digest, str)
                or value.get("output_retention_posture") != "live_bytes_invalid_answer_not_retained"
                or value.get("answer") is not None or value.get("correct") is not False
                or (is_suite and value.get("correct_count") != 0)
                or (selective_family_suite and (
                    value.get("answered_count") is not None
                    or value.get("abstained_count") is not None))
                or (calibrated_family_suite and (
                    value.get("confidence_basis_points") is not None
                    or value.get("brier_squared_error_sum_basis_points_squared") != 0
                    or value.get("brier_scored_answer_count") != 0))
                or (response_contract_version == 4 and (
                    value.get("candidate_applicability") is not None
                    or value.get("applicability_reason_code") is not None
                    or value.get("candidate_conditional_predictions") is not None))
                or (family_suite and value.get("probe_results") != [])):
            raise DevelopmentalModelReplacementError("objective_score_invalid_output_binding")
    elif status == "output_unavailable":
        if output_truncated:
            raise DevelopmentalModelReplacementError("objective_score_truncation_binding_invalid")
        scorer = (_objective_score_v4_legacy
            if value.get("schema_version") == "sentientos.objective_task_score:v4"
            else _objective_score)
        expected = scorer(plan, None, expected_output_digest)
        if value != expected:
            raise DevelopmentalModelReplacementError("objective_score_binding_invalid")
    elif status == "output_truncated":
        if (not output_truncated or value.get("output_digest") != expected_output_digest
                or not isinstance(expected_output_digest, str)
                or value.get("output_retention_posture") != "output_bytes_truncated_before_scoring"
                or value.get("answer") is not None or value.get("correct") is not None
                or (is_suite and value.get("correct_count") is not None)
                or (selective_family_suite and (
                    value.get("answered_count") is not None
                    or value.get("abstained_count") is not None))
                or (calibrated_family_suite and (
                    value.get("confidence_basis_points") is not None
                    or value.get("brier_squared_error_sum_basis_points_squared") != 0
                    or value.get("brier_scored_answer_count") != 0
                    or value.get("probe_results") != []))
                or (response_contract_version == 4 and (
                    value.get("candidate_applicability") is not None
                    or value.get("applicability_reason_code") is not None
                    or value.get("candidate_conditional_predictions") is not None))):
            raise DevelopmentalModelReplacementError("objective_score_truncated_output_binding_invalid")
    else:
        raise DevelopmentalModelReplacementError("objective_score_status_invalid")
    return value


def _objective_evaluation_legacy(plan: Mapping[str, Any],
        observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    scores = [item["objective_task_score"] for item in observations]
    correctness = [score.get("correct") for score in scores]
    complete = len(scores) == 5 and all(type(value) is bool for value in correctness)
    task_schema = plan["task"].get("schema_version")
    family_suite = _has_objective_probe_results(task_schema)
    probe_suite = _is_objective_integer_suite(task_schema)
    selective_task = plan["task"].get("schema_version") in {
        FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6,
        FAMILY_TASK_SCHEMA_V7, FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    calibrated_task = plan["task"].get("schema_version") in {
        FAMILY_TASK_SCHEMA_V5, FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
        FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}
    probe_count = len(plan["task"].get("probe_inputs", ())) if family_suite else 0
    selective_scoreable = (selective_task and len(scores) == 5 and probe_count > 0
        and all(score.get("schema_version") in {
                "sentientos.objective_task_score:v5",
                "sentientos.objective_task_score:v6",
                "sentientos.objective_task_score:v7"}
            and score.get("status") in {"correct", "incorrect", "selective"}
            and type(score.get("correct_count")) is int
            and type(score.get("answered_count")) is int
            and type(score.get("abstained_count")) is int
            and score["answered_count"] + score["abstained_count"] == probe_count
            and 0 <= score["correct_count"] <= score["answered_count"] <= probe_count
            and (score.get("status") == "selective")
                == (score["abstained_count"] > 0)
            and (score.get("correct") is None) == (score["abstained_count"] > 0)
            for score in scores))
    evaluation = {"plan_digest": plan["plan_digest"],
        "condition_score_digests": [score["score_digest"] for score in scores],
        "model_a_history_accuracy_delta": int(correctness[0]) - int(correctness[1]) if complete else None,
        "model_b_history_accuracy_delta": int(correctness[2]) - int(correctness[3]) if complete else None,
        "restoration_correctness_stable": correctness[0] == correctness[4] if complete else None,
        "assessment": ("unscoreable_truncated_output" if any(
            score.get("status") == "output_truncated" for score in scores) else
            "preregistered_probe_suite_scored"
            if probe_suite and (complete or selective_scoreable)
            else "single_preregistered_task_scored" if complete
            else "unscoreable_missing_output"),
        "scope": "task_correctness_not_general_learning_or_weight_change",
        "model_behavior_posture": "endpoint_execution_receipts_not_independent_model_attestation"}
    if probe_suite:
        counts = [score.get("correct_count") for score in scores]
        count_complete = len(counts) == 5 and all(type(value) is int for value in counts)
        evaluation.update({
            "probe_count": len(plan["task"]["probe_inputs"]),
            "model_a_history_correct_probe_delta": counts[0] - counts[1] if count_complete else None,
            "model_b_history_correct_probe_delta": counts[2] - counts[3] if count_complete else None,
            "restoration_correct_probe_delta": counts[0] - counts[4] if count_complete else None,
        })
    if selective_task:
        answered = [score.get("answered_count") for score in scores]
        abstained = [score.get("abstained_count") for score in scores]
        answered_complete = len(answered) == 5 and all(
            type(value) is int and 0 <= value <= probe_count for value in answered)
        abstained_complete = len(abstained) == 5 and all(
            type(value) is int and 0 <= value <= probe_count for value in abstained)
        counts_coherent = (answered_complete and abstained_complete
            and all(answered[index] + abstained[index] == probe_count
                for index in range(5)))
        correct_counts = [score.get("correct_count") for score in scores]
        evaluation.update({
            "condition_answered_counts": answered if counts_coherent else None,
            "condition_abstained_counts": abstained if counts_coherent else None,
            "condition_coverage": ([value / probe_count for value in answered]
                if counts_coherent else None),
            "condition_selective_accuracy": ([
                (correct_counts[index] / value if value > 0 else None)
                for index, value in enumerate(answered)]
                if counts_coherent and all(type(value) is int
                    for value in correct_counts) else None),
            "selective_metrics_posture": (
                "per_probe_abstention_scored_separately_from_correctness"),
        })
    if calibrated_task:
        calibration_sums = [score.get(
            "brier_squared_error_sum_basis_points_squared") for score in scores]
        calibration_counts = [score.get("brier_scored_answer_count")
            for score in scores]
        calibration_complete = (len(scores) == 5 and all(
            score.get("schema_version") in {
                "sentientos.objective_task_score:v6",
                "sentientos.objective_task_score:v7"}
            for score in scores) and all(type(value) is int and value >= 0
                for value in calibration_sums + calibration_counts))
        evaluation.update({
            "condition_brier_squared_error_sums_basis_points_squared": (
                calibration_sums if calibration_complete else None),
            "condition_brier_scored_answer_counts": (
                calibration_counts if calibration_complete else None),
            "condition_brier_scores": ([
                (calibration_sums[index] / (calibration_counts[index] * 100_000_000)
                    if calibration_counts[index] else None)
                for index in range(5)] if calibration_complete else None),
            "confidence_score_posture":
                "brier_proper_score_on_answered_probes_not_a_calibration_diagnostic"})
    return evaluation


def _objective_evaluation(plan: Mapping[str, Any],
        observations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Add probe-resolved model and restoration comparisons to the score summary."""
    evaluation = _objective_evaluation_legacy(plan, observations)
    task = plan.get("task")
    if (not isinstance(task, Mapping)
            or not _is_objective_integer_suite(task.get("schema_version"))):
        return evaluation
    probes = task.get("probe_inputs")
    if (not isinstance(probes, list) or not probes
            or any(type(probe) is not int for probe in probes)):
        return evaluation
    scores = [item.get("objective_task_score")
        if isinstance(item, Mapping) else None for item in observations]
    if len(scores) != len(CONDITION_ORDER):
        return evaluation
    expected_answers = _objective_expected_answers(task)
    conditions = list(CONDITION_ORDER)
    per_probe: list[dict[str, Any]] = []
    comparison_names = {
        "model_a_history": ("model_a_history_present", "model_a_history_withheld"),
        "model_b_history": ("model_b_history_present", "model_b_history_withheld"),
        "model_difference_with_history": (
            "model_a_history_present", "model_b_history_present"),
        "model_difference_without_history": (
            "model_a_history_withheld", "model_b_history_withheld"),
        "model_a_restoration": (
            "model_a_history_present", "model_a_history_restored"),
    }
    transitions: dict[str, dict[str, int]] = {
        name: {} for name in comparison_names}
    matching: dict[str, int] = {name: 0 for name in comparison_names}
    comparable: dict[str, int] = {name: 0 for name in comparison_names}
    for index, probe in enumerate(probes):
        outcomes: dict[str, str | None] = {}
        for condition, score in zip(conditions, scores):
            if not isinstance(score, Mapping):
                outcomes[condition] = None
                continue
            status = score.get("status")
            if status == "invalid_answer":
                outcomes[condition] = "invalid_answer"
                continue
            if status in {"output_unavailable", "output_truncated"}:
                outcomes[condition] = None
                continue
            answer = score.get("answer")
            if isinstance(answer, list) and len(answer) == len(probes):
                actual = answer[index]
            elif len(probes) == 1 and type(answer) is int:
                actual = answer
            else:
                outcomes[condition] = None
                continue
            if actual is None and task.get("schema_version") in {
                    FAMILY_TASK_SCHEMA_V4, FAMILY_TASK_SCHEMA_V5,
                    FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
                    FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}:
                outcomes[condition] = "abstained"
            elif type(actual) is int:
                outcomes[condition] = ("correct" if actual == expected_answers[index]
                    else "incorrect")
            else:
                outcomes[condition] = None
        probe_comparisons: dict[str, str] = {}
        for name, (left_name, right_name) in comparison_names.items():
            left, right = outcomes[left_name], outcomes[right_name]
            if left is None or right is None:
                transition = "unscoreable"
            else:
                transition = left + "_vs_" + right
                comparable[name] += 1
                matching[name] += int(left == right)
                transitions[name][transition] = transitions[name].get(transition, 0) + 1
            probe_comparisons[name] = transition
        per_probe.append({"probe_id": _digest({"probe_input": probe}),
            "condition_outcomes": outcomes,
            "comparisons": probe_comparisons})
    evaluation["per_probe_outcomes"] = per_probe
    evaluation["per_probe_comparisons"] = {
        name: {"probe_count": len(probes),
            "comparable_probe_count": comparable[name],
            "matching_outcome_count": matching[name],
            "outcome_transition_counts": transitions[name]}
        for name in comparison_names}
    evaluation["restoration_probe_outcomes_stable"] = (
        matching["model_a_restoration"] == len(probes)
        if comparable["model_a_restoration"] == len(probes) else None)
    if task.get("schema_version") in {FAMILY_TASK_SCHEMA_V5,
            FAMILY_TASK_SCHEMA_V6, FAMILY_TASK_SCHEMA_V7,
            FAMILY_TASK_SCHEMA_V8, FAMILY_TASK_SCHEMA_V9}:
        paired_brier_specs = {
            "model_a_history_effect": (0, 1),
            "model_b_history_effect": (2, 3),
            "model_difference_with_history": (0, 2),
            "model_difference_without_history": (1, 3),
            "model_a_restoration": (0, 4),
        }
        paired_brier: dict[str, dict[str, Any]] = {}
        for name, (left_index, right_index) in paired_brier_specs.items():
            sides: list[dict[int, tuple[int, bool]]] = []
            for score in (scores[left_index], scores[right_index]):
                rows = score.get("probe_results") if isinstance(score, Mapping) else None
                by_probe = {row.get("probe_input"): (
                    row.get("confidence_basis_points"), row.get("correct"))
                    for row in rows if isinstance(row, Mapping)
                    and type(row.get("probe_input")) is int} if isinstance(rows, list) else {}
                sides.append(by_probe)
            matched = [(sides[0][probe], sides[1][probe]) for probe in probes
                if probe in sides[0] and probe in sides[1]
                and all(type(confidence) is int and 0 <= confidence <= 10_000
                    and type(correct) is bool for confidence, correct in
                    (sides[0][probe], sides[1][probe]))]
            left_sum = sum((confidence - (10_000 if correct else 0)) ** 2
                for (confidence, correct), _ in matched)
            right_sum = sum((confidence - (10_000 if correct else 0)) ** 2
                for _, (confidence, correct) in matched)
            count = len(matched)
            paired_brier[name] = {
                "left_condition": conditions[left_index],
                "right_condition": conditions[right_index],
                "probe_count": len(probes), "matched_scored_probe_count": count,
                "matched_probe_coverage": count / len(probes),
                "left_brier_squared_error_sum_basis_points_squared": left_sum,
                "right_brier_squared_error_sum_basis_points_squared": right_sum,
                "left_minus_right_brier_score": (
                    (left_sum - right_sum) / (count * 100_000_000)
                    if count else None),
            }
        evaluation["matched_common_answer_brier_comparisons"] = {
            "posture": "paired_answered_probe_comparison_not_a_calibration_diagnostic",
            "comparisons": paired_brier}
    return evaluation


class DevelopmentalModelReplacementExperiment:
    """Explicit five-condition experiment over two pre-governed endpoints."""

    def __init__(self, *, context: FrozenCausalContext, model_a: GovernedCognitiveEndpoint,
                 model_b: GovernedCognitiveEndpoint, artifact_root: Path,
                 model_a_provenance: ModelDevelopmentProvenance | None = None,
                 model_b_provenance: ModelDevelopmentProvenance | None = None,
                 objective_task: ObjectivePredictionTask | ModularResiduePredictionTask | None = None) -> None:
        context.verify()
        self.context, self.model_a, self.model_b = context, model_a, model_b
        identity_a, identity_b = model_a.current_identity(), model_b.current_identity()
        identity_a.verify(); identity_b.verify()
        self.provenance_a = model_a_provenance or ModelDevelopmentProvenance.create(identity_a)
        self.provenance_b = model_b_provenance or ModelDevelopmentProvenance.create(identity_b)
        self.provenance_a.verify(identity_a); self.provenance_b.verify(identity_b)
        self.protocol = ModelReplacementProtocol.create(context, identity_a, identity_b,
                                                        self.provenance_a, self.provenance_b)
        self.protocol.verify()
        self.store = ModelReplacementArtifactStore(artifact_root)
        descriptor = context.current_projection_payload.get("objective_task")
        recovered_plan = None
        objective_plan_path = (self.store.protocols /
            f"objective-task-plan-{self.protocol.protocol_id}.json")
        if ((descriptor is not None and (objective_task is None
                    or descriptor != objective_task.public_descriptor()))
                or objective_plan_path.exists()):
            try:
                recovered_plan = self.store.verify_objective_plan(self.protocol)
            except DevelopmentalModelReplacementError as exc:
                if objective_task is None:
                    raise DevelopmentalModelReplacementError("objective_task_oracle_missing") from exc
                raise DevelopmentalModelReplacementError("objective_task_context_binding_invalid") from exc
            specification = recovered_plan.get("task")
            if not isinstance(specification, Mapping) or (objective_task is not None
                    and dict(specification) != objective_task.specification()):
                raise DevelopmentalModelReplacementError("objective_task_context_binding_invalid")
            nonce = recovered_plan.get("task_commitment_nonce")
            probes = specification.get("probe_inputs")
            commitment_nonce = (nonce if recovered_plan.get("schema_version")
                == "sentientos.objective_task_plan:v2" else None)
            if specification.get("schema_version") == MODULAR_RESIDUE_TASK_SCHEMA_V1:
                objective_task = ModularResiduePredictionTask(
                    specification["modulus"],
                    tuple((row["input"], row["output"])
                        for row in specification["training_examples"]),
                    tuple(probes), specification["task_family_id"],
                    commitment_nonce)
            elif isinstance(probes, list):
                family_contract_version = (3 if specification.get("schema_version")
                    == FAMILY_TASK_SCHEMA_V3 else 4 if specification.get(
                        "schema_version") == FAMILY_TASK_SCHEMA_V4 else
                        6 if specification.get("schema_version") ==
                        FAMILY_TASK_SCHEMA_V6 else 7 if specification.get(
                        "schema_version") == FAMILY_TASK_SCHEMA_V7 else
                        8 if specification.get("schema_version") ==
                        FAMILY_TASK_SCHEMA_V8 else 9 if specification.get("schema_version") ==
                            FAMILY_TASK_SCHEMA_V9 else 5)
                response_contract_version = (
                    _response_contract_version_from_descriptor(
                        recovered_plan.get("task_descriptor")))
                task_arguments = (specification["multiplier"],
                    specification["offset"], probes[0], tuple(probes[1:]),
                    specification.get("task_family_id"),
                    specification.get("requires_task_family_history", False))
                objective_task = ObjectivePredictionTask(*task_arguments,
                    **({"commitment_nonce": commitment_nonce}
                        if isinstance(commitment_nonce, str) else {}),
                    family_contract_version=family_contract_version,
                    response_contract_version=response_contract_version,
                    history_task_family_ids=tuple(specification.get(
                        "history_task_family_ids", ())),
                    recurrence_context_id=specification.get(
                        "recurrence_context_id"),
                    recurrence_context_status=specification.get(
                        "recurrence_context_status"))
            else:
                objective_task = (ObjectivePredictionTask(specification["multiplier"],
                    specification["offset"], specification["probe_input"],
                    commitment_nonce=commitment_nonce) if isinstance(commitment_nonce, str) else
                    ObjectivePredictionTask(specification["multiplier"],
                        specification["offset"], specification["probe_input"]))
        descriptor_matches = (objective_task is not None and isinstance(descriptor, Mapping)
            and (dict(descriptor) == objective_task.public_descriptor()
                or dict(descriptor) == objective_task.legacy_public_descriptor()))
        if descriptor is not None and not descriptor_matches:
            raise DevelopmentalModelReplacementError("objective_task_context_binding_invalid")
        self.objective_plan = (recovered_plan if recovered_plan is not None else
            _objective_plan(objective_task, self.protocol) if objective_task else None)
        if self.objective_plan is None and (self.store.protocols /
                f"objective-task-plan-{self.protocol.protocol_id}.json").exists():
            raise DevelopmentalModelReplacementError("objective_task_oracle_missing")

    def _prompt(self, with_history: bool) -> str:
        body = {"instruction": self.context.instruction_template,
                "current_evidence": self.context.current_projection_payload,
                "developmental_history": list(self.context.history_projection_payload) if with_history else [],
                "developmental_history_posture": "historical_interpretation_not_current_truth"}
        if self.objective_plan is not None:
            body["objective_task"] = self.objective_plan["task_descriptor"]
        return json.dumps(body, sort_keys=True, separators=(",", ":"))

    def _condition_plan(self) -> tuple[tuple[str, GovernedCognitiveEndpoint,
            CognitiveModelIdentity, str, bool], ...]:
        return ((CONDITION_ORDER[0], self.model_a, self.protocol.model_a_identity,
                 self.provenance_a.manifest_digest, True),
                (CONDITION_ORDER[1], self.model_a, self.protocol.model_a_identity,
                 self.provenance_a.manifest_digest, False),
                (CONDITION_ORDER[2], self.model_b, self.protocol.model_b_identity,
                 self.provenance_b.manifest_digest, True),
                (CONDITION_ORDER[3], self.model_b, self.protocol.model_b_identity,
                 self.provenance_b.manifest_digest, False),
                (CONDITION_ORDER[4], self.model_a, self.protocol.model_a_identity,
                 self.provenance_a.manifest_digest, True))

    def _condition_input_digest(self, *, trial_id: str, condition: str,
                                expected: CognitiveModelIdentity,
                                provenance_digest: str, with_history: bool) -> str:
        correlation = f"{self.protocol.protocol_id}:{trial_id}:{condition}"
        return _digest({"protocol_id": self.protocol.protocol_id,
            "protocol_digest": self.protocol.protocol_digest, "trial_id": trial_id,
            "condition": condition, "causal_context_id": self.context.context_id,
            "causal_context_digest": self.context.context_digest,
            "model_identity_digest": expected.identity_digest,
            "model_provenance_digest": provenance_digest,
            "current_projection_id": self.context.current_projection_id,
            "current_projection_digest": self.context.current_projection_digest,
            "history_record_ids": list(self.context.history_record_ids) if with_history else [],
            "history_record_digests": list(self.context.history_record_digests) if with_history else [],
            "prompt_digest": _digest({"prompt": self._prompt(with_history)}),
            "correlation_id": correlation})

    def inspect_trial_custody(self, *, trial_id: str,
                              condition_execution_order: Sequence[str] = CONDITION_ORDER) -> dict[str, Any]:
        """Read bounded condition journals without consulting endpoints or replaying inference."""
        if (not isinstance(trial_id, str) or not trial_id or len(trial_id) > MAX_TRIAL_ID_LENGTH
                or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
                    for character in trial_id)):
            raise DevelopmentalModelReplacementError("trial_id_invalid")
        self.context.verify()
        self.protocol.verify()
        try:
            execution_order = tuple(condition_execution_order)
        except TypeError as exc:
            raise DevelopmentalModelReplacementError(
                "condition_execution_order_invalid") from exc
        if execution_order not in COUNTERBALANCED_CONDITION_ORDERS:
            raise DevelopmentalModelReplacementError("condition_execution_order_invalid")
        rows: list[dict[str, Any]] = []
        plan_by_condition = {row[0]: row for row in self._condition_plan()}
        for position, condition in enumerate(execution_order, start=1):
            _, _endpoint, expected, provenance_digest, with_history = plan_by_condition[condition]
            input_digest = self._condition_input_digest(trial_id=trial_id,
                condition=condition, expected=expected,
                provenance_digest=provenance_digest, with_history=with_history)
            condition_id = self.store.condition_artifact_id(
                protocol_id=self.protocol.protocol_id, trial_id=trial_id,
                condition=condition)
            start, terminal = self.store.read_condition(condition_id=condition_id,
                expected_input_digest=input_digest)
            if (start is not None and start.get("schema_version") in {
                    POSITION_CONDITION_START_SCHEMA, CONDITION_START_SCHEMA}
                    and (tuple(start.get("execution_order", ())) != execution_order
                        or start.get("execution_position") != position)):
                raise DevelopmentalModelReplacementError("condition_execution_order_evidence_invalid")
            row: dict[str, Any] = {"condition": condition,
                "condition_id": condition_id, "condition_input_digest": input_digest,
                "condition_order_evidence_posture": (
                    "start_digest_chain_binds_order_and_position"
                    if start is not None and start.get("schema_version") == CONDITION_START_SCHEMA
                    else "start_digest_binds_position_without_predecessor_chain"
                    if start is not None and start.get("schema_version") == POSITION_CONDITION_START_SCHEMA
                    else "legacy_start_does_not_attest_execution_order"
                    if start is not None else "condition_not_started")}
            if start is None:
                row["status"] = "not_started"
            elif terminal is None:
                row.update({"status": "started_without_terminal_no_replay",
                    "condition_start_digest": start["condition_start_digest"]})
            else:
                status = str(terminal["status"])
                row.update({"status": status,
                    "condition_start_digest": terminal["condition_start_digest"],
                    "condition_result_digest": terminal["condition_result_digest"]})
                if status == "completed":
                    observation = self._verify_observation(terminal["observation"],
                        condition=condition, provenance_digest=provenance_digest,
                        with_history=with_history, trial_id=trial_id)
                    row.update({"observation_id": observation["observation_id"],
                        "observation_digest": observation["observation_digest"],
                        "inference_receipt_id": observation["inference_receipt_id"],
                        "inference_receipt_digest": observation["inference_receipt_digest"],
                        "receipt_posture": "condition_and_observation_digests_verified_endpoint_not_requeried"})
                else:
                    row["failure_posture"] = terminal.get("failure_posture")
                    evidence = terminal.get("failure_evidence")
                    if isinstance(evidence, Mapping):
                        row["failure_evidence_digest"] = _digest(dict(evidence))
                    if status == "contradictory":
                        contradictory_observation: object = terminal.get("observation")
                        if isinstance(contradictory_observation, Mapping):
                            row["contradictory_observation_digest"] = contradictory_observation.get("observation_digest")
            rows.append(row)
        statuses = [str(row["status"]) for row in rows]
        incomplete = any(status in {"started_without_terminal_no_replay", "incomplete",
            "contradictory"} for status in statuses)
        return {"read_only": True, "authority": False, "effects_performed": [],
            "inference_invocations": 0, "trial_id": trial_id,
            "protocol_id": self.protocol.protocol_id,
            "protocol_digest": self.protocol.protocol_digest,
            "causal_context_id": self.context.context_id,
            "causal_context_digest": self.context.context_digest,
            "status": "interrupted_or_incomplete" if incomplete else
                "all_condition_records_completed" if statuses and all(
                    status == "completed" for status in statuses) else
                "not_started" if all(status == "not_started" for status in statuses) else
                "partial_condition_journal",
            "conditions": rows}

    def _observe(self, condition: str, endpoint: GovernedCognitiveEndpoint,
                 expected: CognitiveModelIdentity, provenance_digest: str,
                 with_history: bool, trial_id: str) -> dict[str, Any]:
        self.context.verify(); self.protocol.verify(); self.store.verify_protocol_bytes(self.protocol)
        verified_provenance = self.store.load_verified_provenance(provenance_digest, expected)
        if verified_provenance.manifest_digest != provenance_digest:
            raise DevelopmentalModelReplacementError("model_provenance_artifact_drift")
        if endpoint.current_identity() != expected:
            raise DevelopmentalModelReplacementError("model_identity_drift")
        prompt = self._prompt(with_history)
        correlation = f"{self.protocol.protocol_id}:{trial_id}:{condition}"
        evidence = {"causal_context_id": self.context.context_id,
                    "causal_context_digest": self.context.context_digest,
                    "current_projection_id": self.context.current_projection_id,
                    "current_projection_digest": self.context.current_projection_digest,
                    "record_ids": list(self.context.history_record_ids) if with_history else [],
                    "record_digests": list(self.context.history_record_digests) if with_history else []}
        if self.objective_plan is not None:
            self.store.verify_objective_plan(self.protocol, self.objective_plan)
            evidence["objective_task_plan_digest"] = self.objective_plan["plan_digest"]
        receipt = dict(endpoint.infer(purpose=PURPOSE, prompt=prompt, correlation_id=correlation,
                                     budget=self.context.inference_budget,
                                     generation_posture=self.context.generation_posture,
                                     upstream_evidence=evidence))
        if endpoint.current_identity() != expected:
            raise DevelopmentalModelReplacementError("model_identity_drift")
        if receipt.get("status") != "admitted_completed" or receipt.get("fallback_occurred"):
            raise DevelopmentalModelReplacementError("governed_inference_not_completed",
                evidence=_inference_failure_evidence(receipt))
        actual = receipt.get("actual_generation_parameters")
        if not isinstance(actual, Mapping) or actual.get("temperature") != 0:
            raise DevelopmentalModelReplacementError("experiment_generation_configuration_drift",
                evidence=_inference_failure_evidence(receipt))
        requested_tokens = self.context.inference_budget.get("max_new_tokens")
        if (self.objective_plan is not None and
                (type(requested_tokens) is not int
                 or type(actual.get("max_new_tokens")) is not int
                 or actual.get("max_new_tokens") != requested_tokens)):
            raise DevelopmentalModelReplacementError("objective_generation_budget_drift",
                evidence=_inference_failure_evidence(receipt))
        required = ("request_id", "request_digest", "inference_receipt_id",
                    "inference_receipt_digest", "output_digest")
        if not all(receipt.get(key) for key in required):
            raise DevelopmentalModelReplacementError("inference_receipt_incomplete",
                evidence=_inference_failure_evidence(receipt))
        semantic = {"condition_id": condition, "trial_id": trial_id,
                    "protocol_id": self.protocol.protocol_id,
                    "protocol_digest": self.protocol.protocol_digest,
                    "causal_context_id": self.context.context_id,
                    "causal_context_digest": self.context.context_digest,
                    "model_identity_digest": expected.identity_digest,
                    "model_id": expected.model_id,
                    "model_artifact_digest": expected.model_content_sha256,
                    "invocation_model_id": receipt.get("invocation_model_id"),
                    "invocation_authority_map_digest": receipt.get("invocation_authority_map_digest"),
                    "model_provenance_manifest_digest": provenance_digest,
                    "current_projection_id": self.context.current_projection_id,
                    "current_projection_digest": self.context.current_projection_digest,
                    "history_withheld": not with_history,
                    "history_record_ids": list(self.context.history_record_ids) if with_history else [],
                    "history_record_digests": list(self.context.history_record_digests) if with_history else [],
                    "prompt_digest": _digest({"prompt": prompt}), "request_id": receipt["request_id"],
                    "request_digest": receipt["request_digest"],
                    "inference_receipt_id": receipt["inference_receipt_id"],
                    "inference_receipt_digest": receipt["inference_receipt_digest"],
                    "inference_event_time": _inference_event_time(receipt.get("observed_at")),
                    "inference_event_time_posture": ("invocation_receipt_metadata_unverified"
                        if receipt.get("observed_at") is not None else "unknown"),
                    "output_digest": receipt["output_digest"],
                    "output_truncated": receipt.get("output_truncated", False),
                    "actual_generation_parameters": dict(actual),
                    "authority_record_digest": expected.authority_record_digest,
                    "correlation_id": correlation}
        if self.objective_plan is not None:
            truncated = receipt.get("output_truncated", False)
            if type(truncated) is not bool:
                raise DevelopmentalModelReplacementError("objective_output_truncation_invalid")
            objective_score = _objective_score(self.objective_plan,
                receipt.get("output_text"), receipt["output_digest"], output_truncated=truncated)
            semantic["objective_task_score"] = objective_score
            source_feedback = _objective_source_evaluator_feedback(
                self.objective_plan, objective_score)
            if source_feedback is not None:
                semantic["objective_source_evaluator_feedback"] = source_feedback
        semantic.update(_resource_receipt_binding(receipt))
        semantic.update(_model_serving_receipt_reference(receipt))
        semantic.update(_prior_cognition_bindings(self.context.current_projection_payload))
        digest = _digest(semantic)
        return {**semantic, "observation_id": "model-replacement-observation-" + digest[7:31],
                "observation_digest": digest}

    def _verify_observation(self, value: Mapping[str, Any], *, condition: str,
                            provenance_digest: str, with_history: bool,
                            trial_id: str, endpoint: GovernedCognitiveEndpoint | None = None) -> dict[str, Any]:
        semantic = {key: item for key, item in value.items()
            if key not in {"observation_id", "observation_digest"}}
        calculated = _digest(semantic)
        expected = self.protocol.model_a_identity if condition.startswith("model_a") else self.protocol.model_b_identity
        prompt_digest = _digest({"prompt": self._prompt(with_history)})
        history_ids = list(self.context.history_record_ids) if with_history else []
        history_digests = list(self.context.history_record_digests) if with_history else []
        correlation = f"{self.protocol.protocol_id}:{trial_id}:{condition}"
        generation = value.get("actual_generation_parameters")
        event_time = _inference_event_time(value.get("inference_event_time"))
        event_time_posture = ("invocation_receipt_metadata_unverified"
            if event_time is not None else "unknown")
        prior_bindings = _prior_cognition_bindings(self.context.current_projection_payload)
        resource_fields = {"resource_allocation_digest", "resource_attempt_id",
            "resource_consumption_receipt_digests", "resource_linkage_digest",
            "resource_attribution_posture"}
        resource_binding = (_resource_receipt_binding(value)
            if resource_fields.intersection(value) else None)
        serving_binding = _model_serving_receipt_reference(value)
        has_prior_bindings = any(key in value for key in prior_bindings)
        if (value.get("observation_digest") != calculated
                or value.get("observation_id") != "model-replacement-observation-" + calculated[7:31]
                or value.get("condition_id") != condition or value.get("trial_id") != trial_id
                or value.get("protocol_id") != self.protocol.protocol_id
                or value.get("protocol_digest") != self.protocol.protocol_digest
                or value.get("causal_context_id") != self.context.context_id
                or value.get("causal_context_digest") != self.context.context_digest
                or value.get("model_identity_digest") != expected.identity_digest
                or value.get("model_id") != expected.model_id
                or value.get("model_artifact_digest") != expected.model_content_sha256
                or value.get("model_provenance_manifest_digest") != provenance_digest
                or value.get("current_projection_id") != self.context.current_projection_id
                or value.get("current_projection_digest") != self.context.current_projection_digest
                or value.get("history_record_ids") != history_ids
                or value.get("history_record_digests") != history_digests
                or value.get("history_withheld") is not (not with_history)
                or event_time != value.get("inference_event_time")
                or value.get("inference_event_time_posture", event_time_posture) != event_time_posture
                or (resource_binding is not None and any(value.get(key) != expected_value
                    for key, expected_value in resource_binding.items()))
                or (resource_binding is not None and resource_binding.get("resource_attribution_posture")
                    == "linkage_digest_bound_ledger_reconciliation_pending"
                    and (not isinstance(value.get("invocation_model_id"), str)
                    or not value.get("invocation_model_id")
                    or not isinstance(value.get("invocation_authority_map_digest"), str)
                    or not value.get("invocation_authority_map_digest")))
                or any(value.get(key) != expected_value
                    for key, expected_value in serving_binding.items())
                or (has_prior_bindings and any(value.get(key) != expected_value
                    for key, expected_value in prior_bindings.items()))
                or value.get("prompt_digest") != prompt_digest
                or value.get("correlation_id") != correlation
                or not all(isinstance(value.get(key), str) and value.get(key) for key in (
                    "request_id", "request_digest", "inference_receipt_id",
                    "inference_receipt_digest", "output_digest"))
                or not isinstance(generation, Mapping) or generation.get("temperature") != 0):
            raise DevelopmentalModelReplacementError("condition_observation_binding_invalid")
        if self.objective_plan is not None:
            requested_tokens = self.context.inference_budget.get("max_new_tokens")
            if (type(requested_tokens) is not int
                    or type(generation.get("max_new_tokens")) is not int
                    or generation.get("max_new_tokens") != requested_tokens):
                raise DevelopmentalModelReplacementError(
                    "objective_generation_budget_drift")
        score = value.get("objective_task_score")
        if self.objective_plan is not None:
            if not isinstance(score, Mapping):
                raise DevelopmentalModelReplacementError("objective_task_score_invalid")
            if type(value.get("output_truncated")) is not bool:
                raise DevelopmentalModelReplacementError("objective_output_truncation_invalid")
            self.store.verify_objective_plan(self.protocol, self.objective_plan)
            _verify_objective_score(self.objective_plan, score, value.get("output_digest"),
                output_truncated=value["output_truncated"])
            expected_source_feedback = _objective_source_evaluator_feedback(
                self.objective_plan, score)
            if ((expected_source_feedback is not None
                    and value.get("objective_source_evaluator_feedback")
                        != expected_source_feedback)
                    or (expected_source_feedback is None
                        and "objective_source_evaluator_feedback" in value)):
                raise DevelopmentalModelReplacementError(
                    "objective_source_feedback_observation_binding_invalid")
        elif score is not None:
            raise DevelopmentalModelReplacementError("objective_task_oracle_missing")
        elif "objective_source_evaluator_feedback" in value:
            raise DevelopmentalModelReplacementError(
                "objective_source_feedback_without_source_score")
        if serving_binding:
            serving_verifier = getattr(endpoint, "verify_persisted_observation_receipts", None)
            if callable(serving_verifier):
                serving_verifier(value, protocol=self.protocol,
                    model_role="model_a" if condition.startswith("model_a") else "model_b",
                    expected=expected)
        return dict(value)

    def _bind_condition_start_witnesses(self,
            condition_statuses: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        bound: list[dict[str, Any]] = []
        for row in condition_statuses:
            condition_id = row.get("condition_id")
            input_digest = row.get("condition_input_digest")
            if not isinstance(condition_id, str) or not isinstance(input_digest, str):
                raise DevelopmentalModelReplacementError("condition_start_witness_context_invalid")
            start, _terminal = self.store.read_condition(condition_id=condition_id,
                expected_input_digest=input_digest)
            if start is None:
                raise DevelopmentalModelReplacementError("condition_start_witness_missing")
            claimed = row.get("condition_start_witness")
            if claimed is not None and claimed != start:
                raise DevelopmentalModelReplacementError("condition_start_witness_conflict")
            bound.append({**dict(row), "condition_start_witness": dict(start)})
        return bound

    def _persist_partial_run(self, *, trial_id: str,
                             observations: Sequence[Mapping[str, Any]],
                             condition_statuses: Sequence[Mapping[str, Any]],
                             failure_posture: str,
                             condition_execution_order: Sequence[str] = CONDITION_ORDER) -> dict[str, Any]:
        condition_statuses = self._bind_condition_start_witnesses(condition_statuses)
        completion = next((str(row.get("status")) for row in condition_statuses
            if row.get("status") in {"incomplete", "contradictory"}), "incomplete")
        semantic = {"trial_id": trial_id, "protocol": asdict(self.protocol),
            "observations": [dict(item) for item in observations],
            "condition_execution_order": list(condition_execution_order),
            "condition_statuses": [dict(item) for item in condition_statuses],
            "experiment_completion_posture": completion,
            "context_lineage_posture": "verified_persisted_frozen_context",
            "differences": None,
            "classification": "experiment_contradictory" if completion == "contradictory"
                else "experiment_incomplete",
            "claims_posture": "bounded_digest_level_observed_association_only",
            "non_claims": list(NON_CLAIMS), "validity": "execution_incomplete",
            "failure_posture": failure_posture, "authority": False}
        if self.objective_plan is not None:
            semantic["objective_evaluation"] = _objective_evaluation(self.objective_plan, observations)
        run_id, run_digest = self.store.persist_run(semantic)
        return {**semantic, "run_id": run_id, "run_digest": run_digest}

    def run(self, *, trial_id: str = DEFAULT_TRIAL_ID,
            condition_execution_order: Sequence[str] | None = None) -> dict[str, Any]:
        if (not isinstance(trial_id, str) or not trial_id or len(trial_id) > MAX_TRIAL_ID_LENGTH
                or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in trial_id)):
            raise DevelopmentalModelReplacementError("trial_id_invalid")
        if (self.objective_plan is not None
                and (not isinstance(self.objective_plan.get("task_descriptor"), Mapping)
                    or self.objective_plan["task_descriptor"].get("task_digest_posture")
                        != "salted_private_oracle_commitment:v1")):
            # Legacy plans remain readable for historical verification, but
            # are never resumed as a new cognition-facing inference campaign.
            raise DevelopmentalModelReplacementError(
                "objective_task_legacy_unkeyed_commitment_not_runnable")
        # All metadata and the complete immutable protocol exist before inference one.
        self.store.persist_provenance(self.provenance_a)
        self.store.persist_provenance(self.provenance_b)
        self.store.persist_context(self.context)
        self.store.persist_protocol(self.protocol)
        if self.objective_plan is not None:
            self.store._write(self.store.protocols / f"objective-task-plan-{self.protocol.protocol_id}.json",
                self.objective_plan)
        canonical_plan = self._condition_plan()
        try:
            execution_order = tuple(CONDITION_ORDER if condition_execution_order is None
                else condition_execution_order)
        except TypeError as exc:
            raise DevelopmentalModelReplacementError(
                "condition_execution_order_invalid") from exc
        if (len(execution_order) != len(CONDITION_ORDER)
                or any(type(condition) is not str for condition in execution_order)
                or execution_order not in COUNTERBALANCED_CONDITION_ORDERS):
            raise DevelopmentalModelReplacementError("condition_execution_order_invalid")
        plan_by_condition = {row[0]: row for row in canonical_plan}
        plan = tuple(plan_by_condition[condition] for condition in execution_order)
        observations: list[dict[str, Any]] = []
        condition_statuses: list[dict[str, Any]] = []
        previous_condition_start_digest: str | None = None
        for condition, endpoint, expected, provenance_digest, with_history in plan:
            correlation = f"{self.protocol.protocol_id}:{trial_id}:{condition}"
            input_digest = self._condition_input_digest(trial_id=trial_id,
                condition=condition, expected=expected,
                provenance_digest=provenance_digest, with_history=with_history)
            condition_id = self.store.condition_artifact_id(protocol_id=self.protocol.protocol_id,
                trial_id=trial_id, condition=condition)
            start, terminal = self.store.read_condition(condition_id=condition_id,
                expected_input_digest=input_digest)
            if (start is not None and start.get("schema_version") in {
                    POSITION_CONDITION_START_SCHEMA, CONDITION_START_SCHEMA}
                    and (tuple(start.get("execution_order", ())) != execution_order
                        or start.get("execution_position") != execution_order.index(condition) + 1)):
                raise DevelopmentalModelReplacementError("condition_execution_order_evidence_invalid")
            if (start is not None and start.get("schema_version") == CONDITION_START_SCHEMA
                    and start.get("previous_condition_start_digest")
                        != previous_condition_start_digest):
                raise DevelopmentalModelReplacementError("condition_execution_chain_invalid")
            if terminal is not None:
                status = str(terminal["status"])
                row = {"condition": condition, "condition_id": condition_id,
                    "condition_input_digest": terminal["input_digest"],
                    "status": status, "condition_start_digest": terminal["condition_start_digest"],
                    "condition_result_digest": terminal["condition_result_digest"]}
                if status != "completed":
                    observation = terminal.get("observation")
                    row.update({
                        "failure_evidence": terminal.get("failure_evidence"),
                        "contradictory_observation_digest": (
                            observation.get("observation_digest")
                            if status == "contradictory" and isinstance(observation, Mapping)
                            else None),
                        "failure_posture": str(terminal.get("failure_posture") or status),
                    })
                    condition_statuses.append(row)
                    return self._persist_partial_run(trial_id=trial_id, observations=observations,
                        condition_statuses=condition_statuses,
                        failure_posture=str(terminal.get("failure_posture") or status),
                        condition_execution_order=execution_order)
                observation = self._verify_observation(terminal["observation"],
                    condition=condition, provenance_digest=provenance_digest,
                    with_history=with_history, trial_id=trial_id, endpoint=endpoint)
                observations.append(observation)
                condition_statuses.append(row)
                if start is not None:
                    previous_condition_start_digest = str(start["condition_start_digest"])
                continue
            if start is not None:
                condition_statuses.append({"condition": condition, "condition_id": condition_id,
                    "condition_input_digest": start["input_digest"],
                    "status": "incomplete", "condition_start_digest": start["condition_start_digest"],
                    "condition_result_digest": None,
                    "failure_posture": "started_without_terminal_no_replay"})
                return self._persist_partial_run(trial_id=trial_id, observations=observations,
                    condition_statuses=condition_statuses,
                    failure_posture="started_without_terminal_no_replay",
                    condition_execution_order=execution_order)
            created, start = self.store.begin_condition(protocol_id=self.protocol.protocol_id,
                protocol_digest=self.protocol.protocol_digest, trial_id=trial_id,
                condition=condition, input_digest=input_digest, correlation_id=correlation,
                execution_order=execution_order,
                execution_position=execution_order.index(condition) + 1,
                previous_condition_start_digest=previous_condition_start_digest)
            if not created:
                # Another process claimed the unique condition first. Never
                # infer from our read that it is safe to make the same call.
                _, raced_terminal = self.store.read_condition(condition_id=condition_id,
                    expected_input_digest=input_digest)
                if raced_terminal is not None and raced_terminal.get("status") == "completed":
                    observation = self._verify_observation(raced_terminal["observation"],
                        condition=condition, provenance_digest=provenance_digest,
                        with_history=with_history, trial_id=trial_id, endpoint=endpoint)
                    observations.append(observation)
                    condition_statuses.append({"condition": condition,
                        "condition_id": condition_id,
                        "condition_input_digest": raced_terminal["input_digest"],
                        "status": "completed",
                        "condition_start_digest": raced_terminal["condition_start_digest"],
                        "condition_result_digest": raced_terminal["condition_result_digest"]})
                    previous_condition_start_digest = str(
                        raced_terminal["condition_start_digest"])
                    continue
                condition_statuses.append({"condition": condition, "condition_id": condition_id,
                    "condition_input_digest": start["input_digest"],
                    "status": "incomplete", "condition_start_digest": start["condition_start_digest"],
                    "condition_result_digest": None,
                    "failure_posture": "concurrent_condition_claim_no_replay"})
                return self._persist_partial_run(trial_id=trial_id, observations=observations,
                    condition_statuses=condition_statuses,
                    failure_posture="concurrent_condition_claim_no_replay",
                    condition_execution_order=execution_order)
            raw_observation: dict[str, Any] | None = None
            try:
                raw_observation = self._observe(condition, endpoint, expected,
                    provenance_digest, with_history, trial_id)
                observation = self._verify_observation(raw_observation, condition=condition,
                    provenance_digest=provenance_digest, with_history=with_history,
                    trial_id=trial_id, endpoint=endpoint)
            except Exception as exc:
                reason = str(exc).lower()
                contradictory = any(marker in reason for marker in (
                    "mismatch", "invalid", "contradictory", "binding", "digest", "drift"))
                failure_posture = ("contradictory_execution_evidence" if contradictory
                    else "inference_interrupted_or_failed")
                failure_code = (str(exc) if len(str(exc)) <= 128
                    and all(character.isascii() and
                        (character.isalnum() or character in "_.:-") for character in str(exc))
                    else "untyped_inference_failure")
                failure_evidence: dict[str, Any] = {"failure_code": failure_code}
                detail = getattr(exc, "evidence", None)
                if isinstance(detail, Mapping):
                    failure_evidence["details"] = dict(detail)
                terminal = self.store.finish_condition(start=start,
                    status="contradictory" if contradictory else "incomplete",
                    observation=raw_observation if contradictory else None,
                    failure_posture=failure_posture,
                    failure_evidence=failure_evidence)
                condition_statuses.append({"condition": condition, "condition_id": condition_id,
                    "condition_input_digest": terminal["input_digest"],
                    "status": terminal["status"],
                    "condition_start_digest": terminal["condition_start_digest"],
                    "condition_result_digest": terminal["condition_result_digest"],
                    "failure_evidence": terminal.get("failure_evidence"),
                    "contradictory_observation_digest": (raw_observation.get("observation_digest")
                        if contradictory and isinstance(raw_observation, Mapping) else None),
                    "failure_posture": failure_posture})
                return self._persist_partial_run(trial_id=trial_id, observations=observations,
                    condition_statuses=condition_statuses, failure_posture=failure_posture,
                    condition_execution_order=execution_order)
            terminal = self.store.finish_condition(start=start, status="completed",
                observation=observation)
            observations.append(observation)
            condition_statuses.append({"condition": condition, "condition_id": condition_id,
                "condition_input_digest": terminal["input_digest"],
                "status": "completed", "condition_start_digest": terminal["condition_start_digest"],
                "condition_result_digest": terminal["condition_result_digest"]})
            previous_condition_start_digest = str(terminal["condition_start_digest"])
        observations_by_condition = {str(item["condition_id"]): item for item in observations}
        observations = [observations_by_condition[condition] for condition in CONDITION_ORDER]
        outputs = [str(item["output_digest"]) for item in observations]
        differences = {"history_effect_model_a": outputs[0] != outputs[1],
                       "history_effect_model_b": outputs[2] != outputs[3],
                       "model_difference_with_history": outputs[0] != outputs[2],
                       "model_difference_without_history": outputs[1] != outputs[3],
                       "model_a_restoration": outputs[0] == outputs[4]}
        if not differences["model_a_restoration"]:
            classification = "model_a_restoration_unstable"
        elif differences["history_effect_model_a"] and differences["history_effect_model_b"]:
            classification = "history_association_observed_under_both_cognitive_models"
        elif differences["history_effect_model_a"]:
            classification = "history_association_observed_model_a_only"
        elif differences["history_effect_model_b"]:
            classification = "history_association_observed_model_b_only"
        else:
            classification = "no_observable_history_effect_either_model"
        condition_statuses = self._bind_condition_start_witnesses(condition_statuses)
        semantic = {"trial_id": trial_id, "protocol": asdict(self.protocol), "observations": observations,
                    "condition_execution_order": list(execution_order),
                    "condition_statuses": condition_statuses,
                    "context_lineage_posture": "verified_persisted_frozen_context",
                    "experiment_completion_posture": "completed",
                    "differences": differences, "classification": classification,
                    "claims_posture": "bounded_digest_level_observed_association_only",
                    "non_claims": list(NON_CLAIMS), "validity": "valid_controlled_observation"}
        if self.objective_plan is not None:
            semantic["objective_evaluation"] = _objective_evaluation(self.objective_plan, observations)
        run_id, run_digest = self.store.persist_run(semantic)
        return {**semantic, "run_id": run_id, "run_digest": run_digest}
