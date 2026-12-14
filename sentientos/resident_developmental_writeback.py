"""Bounded, separately admitted resident developmental-history writeback.

Records produced here are historical interpretations.  They are never current
World-State truth, policy, authority, goals, or canonical explicit user memory.
"""
from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Sequence

from .codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from .governed_local_model_invocation import (
    LocalModelInvoker,
    LocalModelInvocationBudget,
    LocalModelInvocationReceipt,
    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1,
    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1,
)
from .local_model_authority import digest_payload
from .canonical_memory import sentientos_memory_dir
from .developmental_model_replacement_conditions import (
    CONDITION_ORDER as MODEL_REPLACEMENT_CONDITION_ORDER,
    COUNTERBALANCED_CONDITION_ORDERS as MODEL_REPLACEMENT_EXECUTION_ORDERS)
from .developmental_model_replacement_experiment import (
    SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES,
)
from .developmental_model_replacement_evidence import (
    compact_verified_campaign_condition_order_summary,
    verified_campaign_condition_order_summary)
from .private_file_custody import (
    PrivateFileCustodyError, list_bounded_json_names_at, open_private_directory,
    read_private_file_at, publish_immutable_bytes,
)
from .strict_json import strict_json_loads
from .platform_fcntl import fcntl, require_flock
from .runtime_admission import AdmissionError, AdmissionEvidence, RuntimeAdmissionVerifier
from .world_state_board import WorldStateSnapshot, digest, to_dict, validate_snapshot
from .windows_handle_custody import (
    WindowsHandleCustodyError, ensure_private_child_directory,
    observe_private_directory_identity,
    read_regular_files, verify_explicit_directory,
)
from .windows_peer_replay_custody import (
    WindowsReplayCustodyError, publish_immutable_replay_bytes,
)

SCHEMA_VERSION = "sentientos.resident_developmental_writeback:v1"
PRINCIPAL = "deterministic_resident_developmental_writeback_controller"
EFFECTS = tuple(sorted(RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION.required_effects))
PURPOSE = "resident_developmental_interpretation"
COGNITION_LESSON_PROVENANCE_KIND = "history_conditioned_cognition_conclusion:v1"
_LEGACY_COGNITION_LESSON_FIELDS = frozenset({
    "statement", "scope", "applicability", "uncertainty",
    "uncertainty_rationale", "evidence_dependencies",
    "possible_contradiction_ids"})
_SPLIT_COGNITION_LESSON_FIELDS = frozenset({
    "descriptive_observation", "prescriptive_candidate", "scope",
    "applicability", "uncertainty", "uncertainty_rationale",
    "descriptive_evidence_dependencies",
    "prescriptive_evidence_dependencies", "possible_contradiction_ids"})
OWNER_COGNITION_FEEDBACK_PROVENANCE_KIND = (
    "owner_verified_companion_qualification_feedback:v1")
OWNER_COGNITION_FEEDBACK_FAILURE_CODE = (
    "companion_interaction_history_id_not_allowed")
OWNER_COGNITION_FEEDBACK_INTERPRETATION = (
    "A withheld-history output was rejected because its citation was "
    "unavailable; it was not a qualified decision. Do not use its answer "
    "as evidence.")
MAX_SELECTED_FACTS = 16
MAX_SELECTED_EVIDENCE_BYTES = 6000
MAX_COMPLETE_CONSEQUENCE_CYCLE_SELECTED_EVIDENCE_BYTES = 65_536
MAX_RESOURCE_LINEAGE_SELECTED_EVIDENCE_BYTES = 10_240
# A verified five-condition replacement run has a larger but still tightly
# bounded lineage and answer-free outcome vectors. This allowance is limited
# to one verified model-replacement embodiment fact;
# all general and mixed-source selections retain the 6 KB cap.
MAX_MODEL_REPLACEMENT_SELECTED_EVIDENCE_BYTES = 8192
MAX_MODEL_REPLACEMENT_SCORED_SELECTED_EVIDENCE_BYTES = 10_240
MAX_MODEL_REPLACEMENT_SCORED_INPUT_CHARS = 16_384
MAX_MODEL_REPLACEMENT_CAMPAIGN_SELECTED_EVIDENCE_BYTES = 1_114_112
MAX_MODEL_REPLACEMENT_CAMPAIGN_INPUT_CHARS = 16_384
# A completed three-condition history-intervention run carries a bounded set
# of invocation and score identities. Keep its writeback allowance narrow to
# one explicitly projected experiment fact.
MAX_DEVELOPMENTAL_EXPERIMENT_SELECTED_EVIDENCE_BYTES = 10_240
# One companion comparison includes three decision rows, their response
# assessment and invocation receipts, plus the World-State selection envelope.
MAX_COMPANION_COMPARISON_SELECTED_EVIDENCE_BYTES = 14_336
MAX_COMPANION_COMPARISON_INPUT_CHARS = 18_432
# A bounded task-family trial gains provenance and receipt chronology when it
# is projected through the authenticated owner. Fourteen-probe source runs
# need more room for their receipt-bound examples, while remaining limited to
# one validated historical-only trial shape.
MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES = 32_768
# A scored objective-family trial carries three matched outputs, evaluator
# scores, per-probe outcomes, and exact model identity. Its selected fact is
# bounded separately from the smaller generic developmental-experiment shape.
# The bounded prompt allowance stays below both the runner's 24 KB input cap
# and the model context limit.
MAX_OBJECTIVE_TASK_FAMILY_INPUT_CHARS = 24_576
# A complete, independently reconciled consequence chain plus proprioception
# can exceed the ordinary writeback prompt limit. Keep the larger allowance
# tied to the exact bounded chain shape and below the resident model context.
MAX_COMPLETE_CONSEQUENCE_CYCLE_INPUT_CHARS = 24_576
# A single preregistered strategy-quality vector is larger than a general
# evidence fact but remains bounded to 12 KB and carries no execution claim.
MAX_STRATEGY_QUALITY_SELECTED_EVIDENCE_BYTES = 12_288
MODEL_REPLACEMENT_CONDITION_ORDER = (
    "model_a_history_present", "model_a_history_withheld",
    "model_b_history_present", "model_b_history_withheld",
    "model_a_history_restored",
)
MAX_RETRIEVAL_RECORDS = 16
MAX_INTERPRETATION_CHARS = 4000
MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS = 180
MAX_DURABLE_RECORDS = 4096
MAX_DURABLE_RECORD_BYTES = 1_048_576
MAX_DURABLE_RECORD_ROOT_BYTES = 134_217_728


class DevelopmentalWritebackError(ValueError):
    """Fail-closed runtime boundary violation."""

    def __init__(self, message: str, *, diagnostic: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        # Structural metadata only; callers must not persist evidence text.
        self.diagnostic = dict(diagnostic) if diagnostic is not None else None


def _strict_json_loads(value: str) -> Any:
    try:
        return strict_json_loads(value)
    except ValueError as exc:
        message = str(exc)
        if message == "duplicate_json_object_key":
            raise DevelopmentalWritebackError(
                "stored_payload_duplicate_json_key") from exc
        if message.startswith("nonstandard_json_constant:"):
            raise DevelopmentalWritebackError(
                "stored_payload_nonfinite_json_constant") from exc
        if message == "nonfinite_json_number":
            raise DevelopmentalWritebackError(
                "stored_payload_nonfinite_json_number") from exc
        raise


class DevelopmentalInferenceDeferred(DevelopmentalWritebackError):
    """A governed resource decision deferred background inference."""

    def __init__(self, reason_code: str) -> None:
        if reason_code != (
                "runtime_governor:deferred_background_inference_under_host_pressure"):
            raise ValueError("developmental_inference_deferral_reason_invalid")
        super().__init__("developmental_inference_deferred")
        self.reason_code = reason_code


def _valid_optional_lower_sha256(value: Any) -> bool:
    return (value is None or (type(value) is str and len(value) == 64
        and all(character in "0123456789abcdef" for character in value)))


def _has_bounded_integrity_controller_observation(selection: SelectedEvidence) -> bool:
    for fact in selection.facts:
        source = fact.get("source")
        subject = fact.get("subject")
        payload = fact.get("payload")
        if (not isinstance(source, Mapping)
                or source.get("kind") != "audit_trust"
                or source.get("source_id") != "integrity-controller:resident-daemon"
                or not isinstance(subject, Mapping)
                or subject.get("subject_kind") != "integrity_controller_observation"
                or fact.get("stage") != "observation"
                or fact.get("evidence_strength") not in {
                    "source_integrity_status", "integrity_controller_observation_unavailable"}
                or not isinstance(payload, Mapping)
                or payload.get("observation_schema") not in {
                    "sentientos.integrity_controller_observation:v1",
                    "sentientos.integrity_controller_observation:v2",
                }
                or payload.get("source_owner")
                    != "sentientos.integrity_controller.evaluate_integrity"
                or payload.get("controller_posture") not in {"ok", "warn", "fail", "unknown"}
                or payload.get("cause_unknown") is not True
                or payload.get("attack_established") is not False
                or payload.get("hostile_activity_established") is not False
                or payload.get("compromise_established") is not False
                or payload.get("effect_proven") is not False
                or payload.get("effect_authority") is not False
                or payload.get("authority") is not False
                or payload.get("current_truth") is not False
                or payload.get("read_only") is not True):
            continue
        gates = payload.get("gate_results")
        if (isinstance(gates, list) and len(gates) <= 32
                and type(payload.get("gate_count")) is int
                and payload["gate_count"] == len(gates)
                and all(isinstance(gate, Mapping)
                    and isinstance(gate.get("name"), str)
                    and 0 < len(gate["name"]) <= 64
                    and gate.get("status") in {"ok", "warn", "fail", "skipped"}
                    and isinstance(gate.get("reason"), str) and len(gate["reason"]) <= 160
                    and isinstance(gate.get("checked_at"), str)
                    and len(gate["checked_at"]) <= 64
                    and _valid_optional_lower_sha256(gate.get("failed_record_sha256"))
                    for gate in gates)):
            return True
    return False


def _valid_store_identity(value: Any, prefix: str) -> bool:
    marker = prefix + "-"
    return (isinstance(value, str) and len(value) == len(marker) + 24
            and value.startswith(marker)
            and all(character in "0123456789abcdef" for character in value[len(marker):]))


def _digest(value: Any) -> str:
    return "sha256:" + digest_payload(value)


def _identity(prefix: str, payload: Any) -> tuple[str, str]:
    digest = _digest(payload)
    return f"{prefix}-{digest.removeprefix('sha256:')[:24]}", digest


def _validate_candidate_source_bindings(candidate: "DevelopmentalCandidate") -> None:
    """Require one exact source row per source referenced by retained facts.

    Older records can omit selected fact payloads, so this check is limited to
    the versioned payload-bearing form. Mapping construction must not silently
    collapse duplicate source IDs: conflicting duplicates would make recovery
    depend on row order.
    """
    if not candidate.selected_facts:
        return
    if (len(candidate.selected_fact_ids) != len(set(candidate.selected_fact_ids))
            or len(candidate.selected_facts) != len(candidate.selected_fact_ids)):
        raise DevelopmentalWritebackError("candidate_source_binding_invalid")
    sources_by_id: dict[str, Mapping[str, Any]] = {}
    for source in candidate.selected_sources:
        source_id = source.get("source_id") if isinstance(source, Mapping) else None
        source_digest = source.get("digest") if isinstance(source, Mapping) else None
        if (not isinstance(source_id, str) or not source_id
                or not isinstance(source_digest, str) or len(source_digest) != 64
                or any(character not in "0123456789abcdef" for character in source_digest)
                or source_id in sources_by_id):
            raise DevelopmentalWritebackError("candidate_source_binding_invalid")
        sources_by_id[source_id] = source
    referenced_sources: dict[str, Mapping[str, Any]] = {}
    for fact in candidate.selected_facts:
        if not isinstance(fact, Mapping) or not isinstance(fact.get("source"), Mapping):
            raise DevelopmentalWritebackError("candidate_source_binding_invalid")
        source = fact["source"]
        source_id = source.get("source_id")
        if (not isinstance(source_id, str) or not source_id
                or source_id in referenced_sources
                and dict(referenced_sources[source_id]) != dict(source)):
            raise DevelopmentalWritebackError("candidate_source_binding_invalid")
        referenced_sources[source_id] = source
        if sources_by_id.get(source_id) != source:
            raise DevelopmentalWritebackError("candidate_source_binding_invalid")
    if set(sources_by_id) != set(referenced_sources):
        raise DevelopmentalWritebackError("candidate_source_binding_invalid")


def _runtime_history_projection(fact: Mapping[str, Any]) -> dict[str, Any] | None:
    """Retain compact process/serving lineage while binding it to the full source row."""
    source = fact.get("source")
    subject = fact.get("subject")
    original = fact.get("payload")
    if (not isinstance(source, Mapping)
            or source.get("kind") not in {"runtime_supervisor", "resource_governor"}
            or not isinstance(subject, Mapping) or not isinstance(original, Mapping)):
        return None
    kind = subject.get("subject_kind")
    summary: dict[str, Any]
    if kind == "chat_process_software_generation_invocation":
        if source.get("kind") != "resource_governor":
            return None
        lineage = original.get("chat_model_serving_lineage")
        if not isinstance(lineage, Mapping):
            return None
        serving_identity = lineage.get("serving_identity")
        serving_identity = serving_identity if isinstance(serving_identity, Mapping) else {}
        consumption = lineage.get("resource_consumption_receipt_digests", ())
        if not isinstance(consumption, (list, tuple)):
            return None
        summary = {
            "event_time": original.get("event_time"),
            "event_time_posture": original.get("event_time_posture"),
            "chat_model_serving_lineage": {
                key: lineage.get(key) for key in (
                    "invocation_receipt_id", "invocation_receipt_digest",
                    "invocation_request_id", "invocation_request_digest",
                    "installation_identity", "provisioning_id", "resource_allocation_digest",
                    "resource_attempt_id", "resource_linkage_digest",
                    "software_handoff_id", "software_handoff_digest",
                    "software_process_instance_id", "software_generation_digest",
                    "software_generation_startup_timestamp", "model_id",
                    "model_artifact_digest", "relation_posture", "currentness",
                    "serving_receipt_lineage_posture",
                    "software_serving_operation_binding_posture",
                    "effect_authority", "event_time", "event_time_posture")},
            "serving_identity": {key: serving_identity.get(key) for key in (
                "serving_session_id", "serving_operation_id", "serving_receipt_id",
                "serving_receipt_semantic_digest", "serving_operation_attempt_id",
                "serving_operation_attempt_semantic_digest", "activation_state_semantic_digest",
                "activation_generation", "activation_receipt_id",
                "activation_receipt_semantic_digest", "model_serving_admission_ref",
                "model_id", "artifact_id", "artifact_sha256", "runtime_id")},
            "resource_consumption_receipt_digests": list(consumption[:8]),
            "resource_consumption_receipt_digests_digest": digest(list(consumption)),
            "resource_consumption_receipt_digests_omitted": max(0, len(consumption) - 8),
            "projection_posture": "complete" if len(consumption) <= 8
                else "bounded_tail_incomplete",
            "active_model_identity_digest": (
                digest(dict(lineage["active_model_identity"]))
                if isinstance(lineage.get("active_model_identity"), Mapping) else None),
            "historical_only": True, "current_truth": False, "authority": False,
            "effect_proven": False,
        }
    elif kind == "chat_process_runtime_generation_observation":
        observation = original.get("chat_process_runtime_observation")
        links = original.get("linked_invocation_receipts", ())
        if not isinstance(observation, Mapping) or not isinstance(links, (list, tuple)):
            return None
        serving_receipt = observation.get("serving_receipt")
        serving = None
        if isinstance(serving_receipt, Mapping):
            serving_binding = serving_receipt.get("binding")
            serving = {key: serving_receipt.get(key) for key in (
                "receipt_id", "receipt_semantic_digest", "session_id")}
            if isinstance(serving_binding, Mapping):
                serving.update({key: serving_binding.get(key) for key in (
                    "serving_operation_id", "activation_state_semantic_digest",
                    "activation_generation", "model_id")})
        process_executable = observation.get("process_executable_observation")
        executable_summary = None
        if isinstance(process_executable, Mapping):
            executable_summary = {key: process_executable.get(key) for key in (
                "schema_version", "observation_status", "process_id",
                "observed_parent_process_id", "parent_process_matches",
                "process_start_time_ticks", "expected_executable_path_sha256",
                "observed_executable_path_sha256", "executable_path_matches_expected",
                "executable_image_sha256", "executable_image_size_bytes", "observed_at",
                "reason_code", "loaded_python_module_identity_posture", "effect_authority",
                "observation_digest")}
        selected_links: list[dict[str, Any]] = []
        for item in links[:4]:
            if not isinstance(item, Mapping):
                return None
            model_identity = item.get("active_model_identity_at_invocation")
            selected_link = {key: item.get(key) for key in (
                "invocation_receipt_id", "invocation_receipt_digest",
                "invocation_request_id", "invocation_request_digest",
                "serving_receipt_id", "serving_receipt_semantic_digest",
                "serving_operation_attempt_id", "serving_operation_attempt_semantic_digest",
                "serving_operation_id", "serving_session_id",
                "software_serving_operation_binding_posture",
                "resource_allocation_digest", "resource_attempt_id",
                "resource_effect_receipt_digest", "model_id", "model_artifact_digest",
                "linkage_posture", "current_model_claimed")}
            consumption_digests = item.get("resource_consumption_receipt_digests", ())
            if isinstance(consumption_digests, (list, tuple)):
                selected_link["resource_consumption_receipt_digests"] = list(consumption_digests[:8])
                selected_link["resource_consumption_receipt_digests_digest"] = digest(
                    list(consumption_digests))
                selected_link["resource_consumption_receipt_digests_omitted"] = max(
                    0, len(consumption_digests) - 8)
            else:
                return None
            selected_links.append(selected_link)
            if isinstance(model_identity, Mapping):
                selected_links[-1]["active_model_identity_digest"] = digest(dict(model_identity))
        summary = {
            "event_time": original.get("event_time"),
            "event_time_posture": original.get("event_time_posture"),
            "runtime_observation": {key: observation.get(key) for key in (
                "observation_semantic_digest", "runtime_supervisor_generation", "observed_at",
                "runtime_status", "handoff_id", "handoff_digest", "process_instance_id",
                "process_id", "parent_process_id", "software_generation_digest",
                "source_generation_scope", "configured_serving_operation_id",
                "configured_serving_receipt_posture", "independent_signature",
                "effect_authority")},
            "process_executable_observation": executable_summary,
            "serving_receipt_at_observation": serving,
            "invocation_linkage_posture": original.get("invocation_linkage_posture"),
            "linked_invocation_receipts": selected_links,
            "linked_invocation_receipts_digest": digest(list(links)),
            "linked_invocation_receipts_total": len(links),
            "linked_invocation_receipts_omitted": max(0, len(links) - len(selected_links)),
            "projection_posture": "complete" if len(links) <= len(selected_links)
                else "bounded_tail_incomplete",
            "historical_only": True, "current_truth": False, "authority": False,
            "effect_proven": False,
        }
    elif kind == "chat_process_recovery_transition":
        transition = original.get("chat_process_recovery_transition")
        times = original.get("phase_event_times")
        if not isinstance(transition, Mapping):
            return None
        def handoff_summary(value: Any) -> dict[str, Any] | None:
            if not isinstance(value, Mapping):
                return None
            return {key: value.get(key) for key in (
                "handoff_id", "handoff_digest", "process_instance_id",
                "software_generation_digest", "configured_serving_operation_id",
                "source_generation_scope")}
        summary = {
            "transition": {key: transition.get(key) for key in (
                "request_id", "request_semantic_digest", "intent_id", "intent_semantic_digest",
                "approval_id", "approval_semantic_digest", "runtime_supervisor_generation",
                "prior_serving_operation_id", "replacement_serving_operation_id",
                "prior_serving_receipt_id", "prior_serving_receipt_semantic_digest",
                "attempt_phase_digest", "readiness_phase_digest", "completion_phase_digest",
                "advanced_snapshot_digest", "decision_posture", "phase_posture",
                "phase_evidence_posture", "runtime_currentness", "terminal_receipt_digest",
                "terminal_status", "successor_serving_receipt_id",
                "successor_serving_receipt_semantic_digest", "successor_serving_session_id",
                "successor_serving_receipt_posture", "predecessor_serving_operation_binding_posture",
                "successor_serving_operation_binding_posture", "successor_configured_serving_operation_id",
                "effect_authority", "inference_performed")},
            "predecessor_handoff": handoff_summary(transition.get("predecessor_chat_process_handoff")),
            "successor_handoff": handoff_summary(transition.get("successor_chat_process_handoff")),
            "phase_event_times": dict(times) if isinstance(times, Mapping) else {},
            "historical_only": True, "current_truth": False, "authority": False,
            "effect_proven": False,
        }
    elif kind == "resident_parent_lifecycle_history":
        if source.get("kind") != "runtime_supervisor":
            return None
        receipts = original.get("lifecycle_receipts", ())
        if (not isinstance(receipts, (list, tuple)) or len(receipts) > 8
                or any(not isinstance(item, Mapping) for item in receipts)):
            return None
        selected_receipts = []
        for item in receipts:
            selected = {key: item.get(key) for key in (
                "sequence", "timestamp", "event", "receipt_digest", "child_pid",
                "generation_digest", "launch_provenance_digest", "readiness_basis",
                "reason", "presence")}
            if (type(selected["sequence"]) is not int
                    or not isinstance(selected["timestamp"], str)
                    or not isinstance(selected["event"], str)
                    or not isinstance(selected["receipt_digest"], str)):
                return None
            selected_receipts.append(selected)
        summary = {
            "schema_version": original.get("schema_version"),
            "commissioning_status": original.get("commissioning_status"),
            "resident_config_digest": original.get("resident_config_digest"),
            "child_spec_digest": original.get("child_spec_digest"),
            "parent_process_instance_id": original.get("parent_process_instance_id"),
            "parent_process_observation_digest": original.get("parent_process_observation_digest"),
            "parent_pid": original.get("parent_pid"), "child_pid": original.get("child_pid"),
            "parent_process_started_at": original.get("parent_process_started_at"),
            "process_relation_posture": original.get("process_relation_posture"),
            "source_observation_time_posture": original.get("source_observation_time_posture"),
            "parent_lifecycle_lineage": (
                dict(original["parent_lifecycle_lineage"])
                if isinstance(original.get("parent_lifecycle_lineage"), Mapping) else None),
            "launch_receipt_digest": original.get("launch_receipt_digest"),
            "journal_sequence": original.get("journal_sequence"),
            "journal_head_digest": original.get("journal_head_digest"),
            "lifecycle_receipts": selected_receipts,
            "lifecycle_receipts_digest": original.get("lifecycle_receipts_digest"),
            "lifecycle_receipts_omitted": original.get("lifecycle_receipts_omitted"),
            "projection_posture": original.get("projection_posture"),
            "latest_event": original.get("latest_event"),
            "event_time": original.get("event_time"),
            "event_time_posture": original.get("event_time_posture"),
            "generation_digest": original.get("generation_digest"),
            "generation_posture": original.get("generation_posture"),
            "launch_provenance_digest": original.get("launch_provenance_digest"),
            "maintenance_status_claim": original.get("maintenance_status_claim"),
            "freshness": "unknown", "current_running_generation_proven": False,
            "historical_only": True, "current_truth": False, "authority": False,
            "effect_authority": False, "effect_proven": False,
        }
    elif kind == "serving_operation_history":
        summary = {
            "serving_history_status": original.get("serving_history_status"),
            "serving_operation_id": original.get("serving_operation_id"),
            "attempt_id": original.get("attempt_id"),
            "attempt_semantic_digest": original.get("attempt_semantic_digest"),
            "receipt_id": original.get("receipt_id"),
            "receipt_semantic_digest": original.get("receipt_semantic_digest"),
            "serving_session_id": original.get("serving_session_id"),
            "activation_state_semantic_digest": original.get("activation_state_semantic_digest"),
            "activation_generation": original.get("activation_generation"),
            "model_id": original.get("model_id"), "artifact_id": original.get("artifact_id"),
            "runtime_id": original.get("runtime_id"),
            "event_time": original.get("event_time"),
            "event_time_posture": original.get("event_time_posture"),
            "observed_loaded_model_identity_digest": (
                digest(dict(original["observed_loaded_model_identity"]))
                if isinstance(original.get("observed_loaded_model_identity"), Mapping) else None),
            "historical_only": True, "current_truth": False, "authority": False,
            "effect_proven": False,
        }
    else:
        return None
    projection_binding = {
        "schema_version": "sentientos.runtime_history_projection:v1",
        "source_fact_id": str(fact.get("fact_id", "")),
        "source_payload_digest": digest(dict(original)),
        "source_record_digest": str(source.get("digest", "")),
        "projected_payload_digest": digest(summary),
    }
    projection_binding["projection_digest"] = digest(projection_binding)
    summary["interpretation_projection"] = projection_binding
    projected = dict(fact)
    projected["payload"] = summary
    return projected


def _valid_model_replacement_continuity_assessment(
    value: Any, *, disposition: Any,
) -> bool:
    if not isinstance(value, Mapping) or set(value) != {
            "schema", "history", "history_set_digest", "restart", "input", "model_use",
            "output", "classification", "improvement"}:
        return False
    if (value.get("schema") != "sentientos.model_replacement_continuity_assessment:v1"
            or value.get("history") not in {"bound", "unavailable"}
            or value.get("restart") != "not_established"
            or value.get("input") not in {"request_lineage_verified", "incomplete"}
            or value.get("model_use") != "not_established"
            or value.get("output") not in {"digest_association_only", "not_assessed"}
            or value.get("classification") != disposition
            or value.get("improvement") != "not_assessed"):
        return False
    record_set_digest = value.get("history_set_digest")
    if value.get("history") == "unavailable":
        return record_set_digest is None
    return (isinstance(record_set_digest, str) and len(record_set_digest) == 71
        and record_set_digest.startswith("sha256:")
        and all(character in "0123456789abcdef" for character in record_set_digest[7:]))


def _is_bounded_objective_task_family_trial(fact: Mapping[str, Any]) -> bool:
    source, subject, payload = fact.get("source"), fact.get("subject"), fact.get("payload")
    descriptor = payload.get("objective_task_descriptor") if isinstance(payload, Mapping) else None
    scores = payload.get("objective_scores") if isinstance(payload, Mapping) else None
    conditions = payload.get("conditions") if isinstance(payload, Mapping) else None
    examples = payload.get("acquisition_examples") if isinstance(payload, Mapping) else None
    projection = payload.get("interpretation_projection") if isinstance(payload, Mapping) else None
    score_rows = scores if isinstance(scores, list) else []
    history_score = next((row for row in score_rows if isinstance(row, Mapping)
        and row.get("condition_id") == "history_present"), None)
    descriptor_inputs = (descriptor.get("probe_inputs")
        if isinstance(descriptor, Mapping) else None)
    examples_projectable = (isinstance(examples, list)
        and 1 <= len(examples) <= 16)
    history_feedback = (history_score.get("objective_source_evaluator_feedback")
        if isinstance(history_score, Mapping) else None)
    history_feedback_rows = (history_feedback.get("rows")
        if isinstance(history_feedback, Mapping) else None)
    if (not examples_projectable and isinstance(history_score, Mapping)
            and history_score.get("status") == "invalid_answer"
            and isinstance(history_feedback, Mapping)
            and history_feedback.get("schema_version") ==
                "sentientos.objective_source_evaluator_feedback:v2"
            and history_feedback.get("model_response_status") == "invalid_answer"
            and history_feedback.get("source_score_digest") ==
                history_score.get("score_digest")
            and isinstance(history_feedback_rows, list)
            and 1 <= len(history_feedback_rows) <= 16
            and [row.get("probe_input") for row in history_feedback_rows
                if isinstance(row, Mapping)] == descriptor_inputs
            and all(isinstance(row, Mapping)
                and row.get("model_prediction") is None
                and row.get("model_evaluator_correct") is None
                and row.get("model_abstained") is False
                and type(row.get("source_feedback_answer")) is int
                for row in history_feedback_rows)):
        examples = [{
            "probe_input": row["probe_input"],
            "observed_answer": None,
            "evaluator_correct": None,
            "source_score_digest": history_score.get("score_digest"),
            "source_condition": "history_present",
        } for row in history_feedback_rows]
        examples_projectable = True
    if (not examples_projectable and isinstance(projection, Mapping)
            and projection.get("schema_version") ==
                "sentientos.developmental_history_interpretation_projection:v4"
            and isinstance(history_score, Mapping)
            and isinstance(descriptor_inputs, list)
            and isinstance(history_score.get("probe_results"), list)
            and 1 <= len(descriptor_inputs) <= 16
            and len(history_score["probe_results"]) == len(descriptor_inputs)):
        examples = [{
            "probe_input": result.get("probe_input"),
            "observed_answer": result.get("observed_answer"),
            "evaluator_correct": result.get("correct"),
            "source_score_digest": history_score.get("score_digest"),
            "source_condition": "history_present",
        } if isinstance(result, Mapping) else None
            for result in history_score["probe_results"]]
        examples_projectable = True
    if not (isinstance(source, Mapping) and source.get("kind") == "embodiment"
            and isinstance(subject, Mapping)
            and subject.get("subject_kind") == "developmental_history_intervention_experiment"
            and isinstance(payload, Mapping)
            and payload.get("current_truth") is False
            and payload.get("authority") is False
            and payload.get("learning_established") is False
            and payload.get("task_family_posture") == "operator_declared_protocol_bound"
            and payload.get("objective_task_commitment_posture")
                in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES
            and isinstance(projection, Mapping)
            and projection.get("schema_version")
                in {"sentientos.developmental_history_interpretation_projection:v1",
                    "sentientos.developmental_history_interpretation_projection:v2",
                    "sentientos.developmental_history_interpretation_projection:v3",
                    "sentientos.developmental_history_interpretation_projection:v4"}
            and isinstance(descriptor, Mapping)
            and isinstance(descriptor.get("task_family_id"), str)
            and descriptor.get("task_family_id") == payload.get("objective_task_family")
            and descriptor.get("task_digest_posture")
                in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES
            and isinstance(descriptor.get("task_digest"), str)
            and len(descriptor["task_digest"]) == 71
            and descriptor["task_digest"].startswith("sha256:")
            and isinstance(scores, list) and len(scores) == 3
            and isinstance(conditions, list) and len(conditions) == 3
            and examples_projectable
            and {row.get("condition_id") for row in scores if isinstance(row, Mapping)}
                == {"history_present", "history_withheld", "history_restored"}
            and {row.get("condition_id") for row in conditions if isinstance(row, Mapping)}
                == {"history_present", "history_withheld", "history_restored"}
            and all(isinstance(row, Mapping)
                and isinstance(row.get("score_digest"), str)
                and len(row["score_digest"]) == 71
                and row["score_digest"].startswith("sha256:")
                and row.get("status") in {"correct", "incorrect", "selective", "invalid_answer"}
                for row in scores)):
        return False
    history_score = next((row for row in scores if isinstance(row, Mapping)
        and row.get("condition_id") == "history_present"), None)
    if not (isinstance(history_score, Mapping)
            and history_score.get("schema_version") in {
                "sentientos.objective_task_score:v3",
                "sentientos.objective_task_score:v4",
                "sentientos.objective_task_score:v5",
                "sentientos.objective_task_score:v6"}
            and history_score.get("evaluator") == "deterministic_exact_integer_suite_oracle_v2"
            and history_score.get("task_digest") == descriptor.get("task_digest")
            and isinstance(history_score.get("plan_digest"), str)
            and len(history_score["plan_digest"]) == 71
            and history_score["plan_digest"].startswith("sha256:")):
        return False

    expected_conditions = ("history_present", "history_withheld", "history_restored")

    def valid_digest(value: Any) -> bool:
        if not isinstance(value, str):
            return False
        raw = value.removeprefix("sha256:")
        return (len(raw) == 64 and all(character in "0123456789abcdef" for character in raw)
            and len(value) in {64, 71})

    if (isinstance(projection, Mapping)
            and projection.get("schema_version") ==
                "sentientos.developmental_history_interpretation_projection:v4"):
        evaluation = payload.get("objective_evaluation")
        outcomes = (evaluation.get("probe_level_outcomes")
            if isinstance(evaluation, Mapping) else None)
        expected_score_digests = {row["condition_id"]: row["score_digest"]
            for row in scores if isinstance(row, Mapping)}
        vector_fields = (
            "correctness_by_condition", "answerability_by_condition",
            "abstention_by_condition",
        )
        unscoreable = (outcomes.get("unscoreable_condition_ids")
            if isinstance(outcomes, Mapping) else None)
        if (not isinstance(evaluation, Mapping)
                or not isinstance(descriptor_inputs, list)
                or not 1 <= len(descriptor_inputs) <= 16
                or any(type(value) is not int for value in descriptor_inputs)
                or type(evaluation.get("probe_count")) is not int
                or evaluation.get("probe_count") != len(descriptor_inputs)
                or payload.get("objective_evaluation_projection_posture")
                    != "digest_bound_compact_condition_vectors"
                or not valid_digest(payload.get("objective_evaluation_source_digest"))
                or not isinstance(outcomes, Mapping)
                or outcomes.get("schema_version")
                    != "sentientos.objective_probe_level_outcomes_projection:v2"
                or outcomes.get("condition_order") != list(expected_conditions)
                or outcomes.get("task_digest") != descriptor.get("task_digest")
                or type(outcomes.get("probe_count")) is not int
                or outcomes.get("probe_count") != len(descriptor_inputs)
                or outcomes.get("condition_score_digests") != expected_score_digests
                or outcomes.get("posture") not in {
                    "partial_per_probe_outcomes_unscoreable_conditions",
                    "independent_oracle_correctness_only_answer_values_omitted"}
                or not valid_digest(outcomes.get("source_digest"))
                or not isinstance(unscoreable, list)
                or any(item not in expected_conditions for item in unscoreable)
                or len(set(unscoreable)) != len(unscoreable)):
            return False
        for field in vector_fields:
            vector_map = outcomes.get(field)
            if (not isinstance(vector_map, Mapping)
                    or set(vector_map) != set(expected_conditions)
                    or any(not isinstance(vector_map[condition], list)
                        or len(vector_map[condition]) != len(descriptor_inputs)
                        or any(value is not None and type(value) is not bool
                            for value in vector_map[condition])
                        for condition in expected_conditions)):
                return False

    def valid_timestamp(value: Any) -> bool:
        if not isinstance(value, str) or len(value) > 64 or value.endswith("-00:00"):
            return False
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return False
        return parsed.tzinfo is not None

    # The expanded selection budget is reserved for actual owner-projected
    # trial records: all condition observations and invocation receipts must
    # be internally bound, with event times supplied by those receipts.
    condition_rows = conditions
    if (not isinstance(condition_rows, list)
            or tuple(row.get("condition_id") for row in condition_rows
                if isinstance(row, Mapping)) != expected_conditions
            or any(not isinstance(row, Mapping) for row in condition_rows)):
        return False
    for row in condition_rows:
        for key in ("observation_id", "request_id", "inference_receipt_id"):
            if not isinstance(row.get(key), str) or not row[key] or len(row[key]) > 160:
                return False
        # Rootless development has no serving-session identity; receipt/request
        # binding remains authoritative and the experiment owner documents that
        # absence. A present serving session must still be a bounded identity.
        serving_session_id = row.get("serving_session_id")
        if (serving_session_id is not None
                and (not isinstance(serving_session_id, str)
                    or not serving_session_id or len(serving_session_id) > 160)):
            return False
        for key in ("observation_digest", "output_digest", "request_digest",
                "inference_receipt_digest"):
            if not valid_digest(row.get(key)):
                return False
        if not valid_timestamp(row.get("observed_at")):
            return False

    event_times = payload.get("condition_event_times")
    if (payload.get("event_time_posture")
            != "all_condition_invocation_receipt_times_verified"
            or not isinstance(event_times, list) or len(event_times) != 3
            or not all(valid_timestamp(value) for value in event_times)):
        return False

    execution_rows = payload.get("execution_evidence_conditions")
    if (payload.get("execution_evidence_scope")
            != "authenticated_owner_receipt_not_independent_backend_observation"
            or payload.get("independent_backend_observation") is not False
            or not isinstance(execution_rows, list) or len(execution_rows) != 3
            or tuple(row.get("condition_id") for row in execution_rows
                if isinstance(row, Mapping)) != expected_conditions
            or any(not isinstance(row, Mapping) for row in execution_rows)):
        return False
    allowed_execution_postures = {
        "receipt_reports_simulation_or_no_backend_entry",
        "verified_owner_receipt_reports_backend_entry",
        "receipt_does_not_establish_backend_entry",
    }
    for condition_row, execution_row in zip(condition_rows, execution_rows):
        if (execution_row.get("receipt_identity_verified") is not True
                or execution_row.get("invocation_receipt_id")
                    != condition_row.get("inference_receipt_id")
                or execution_row.get("invocation_receipt_digest")
                    != condition_row.get("inference_receipt_digest")
                or not isinstance(execution_row.get("receipt_status"), str)
                or execution_row.get("posture") not in allowed_execution_postures
                or execution_row.get("independent_backend_observation") is not False
                or (execution_row.get("local_model_inference_effect") is not None
                    and type(execution_row["local_model_inference_effect"]) is not bool)
                or (execution_row.get("fallback_occurred") is not None
                    and type(execution_row["fallback_occurred"]) is not bool)):
            return False
        if (execution_row["posture"] == "verified_owner_receipt_reports_backend_entry"
                and (execution_row.get("receipt_status") != "admitted_completed"
                    or execution_row.get("local_model_inference_effect") is not True
                    or execution_row.get("fallback_occurred") is not False)):
            return False
        if (execution_row["posture"] == "receipt_reports_simulation_or_no_backend_entry"
                and execution_row.get("local_model_inference_effect") is not False):
            return False

    expected_execution_posture = (
        "all_owner_receipts_report_backend_entry"
        if all(row["posture"] == "verified_owner_receipt_reports_backend_entry"
            for row in execution_rows)
        else "one_or_more_conditions_simulated_or_no_backend_entry"
        if any(row["posture"] == "receipt_reports_simulation_or_no_backend_entry"
            for row in execution_rows)
        else "one_or_more_receipts_do_not_establish_backend_entry")
    if payload.get("execution_evidence_posture") != expected_execution_posture:
        return False

    # Historical examples must be tied to the exact evaluator-scored present
    # condition, rather than being arbitrary content under the expanded cap.
    if history_score.get("schema_version") in {
            "sentientos.objective_task_score:v4", "sentientos.objective_task_score:v5",
            "sentientos.objective_task_score:v6"}:
        invalid_feedback = history_score.get(
            "objective_source_evaluator_feedback")
        invalid_feedback_rows = (invalid_feedback.get("rows")
            if isinstance(invalid_feedback, Mapping) else None)
        invalid_score_has_bound_feedback = (
            history_score.get("status") == "invalid_answer"
            and history_score.get("answered_count") is None
            and history_score.get("abstained_count") is None
            and isinstance(invalid_feedback, Mapping)
            and invalid_feedback.get("schema_version") ==
                "sentientos.objective_source_evaluator_feedback:v2"
            and invalid_feedback.get("model_response_status") == "invalid_answer"
            and invalid_feedback.get("source_score_digest") ==
                history_score.get("score_digest")
            and isinstance(invalid_feedback_rows, list)
            and len(invalid_feedback_rows) == history_score.get("probe_count")
            and [row.get("probe_input") for row in invalid_feedback_rows
                if isinstance(row, Mapping)] == descriptor_inputs
            and all(isinstance(row, Mapping)
                and row.get("model_prediction") is None
                and row.get("model_evaluator_correct") is None
                and row.get("model_abstained") is False
                and type(row.get("source_feedback_answer")) is int
                for row in invalid_feedback_rows))
        if not invalid_score_has_bound_feedback and (
                type(history_score.get("answered_count")) is not int
                or type(history_score.get("abstained_count")) is not int
                or history_score["answered_count"] + history_score["abstained_count"]
                    != history_score.get("probe_count")):
            return False
    if any(not isinstance(example, Mapping)
            or type(example.get("probe_input")) is not int
            or not (type(example.get("observed_answer")) is int
                and type(example.get("evaluator_correct")) is bool
                or history_score.get("schema_version") in {
                    "sentientos.objective_task_score:v4",
                    "sentientos.objective_task_score:v5",
                    "sentientos.objective_task_score:v6"}
                    and example.get("observed_answer") is None
                    and example.get("evaluator_correct") is None)
            or example.get("source_score_digest") != history_score.get("score_digest")
            or example.get("source_condition") != "history_present"
            for example in examples):
        return False
    return True


def _is_companion_comparison_projection(payload: Mapping[str, Any]) -> bool:
    contrast = payload.get("history_decision_contrast")
    if (not isinstance(contrast, Mapping)
            or contrast.get("schema_version") != "sentientos.history_decision_contrast:v1"
            or contrast.get("measurement_scope") != "history_conditioned_decision_proposal"
            or any(contrast.get(field) is not False for field in (
                "authority", "current_truth", "action_executed", "performance_improvement_established"))):
        return False
    rows = contrast.get("conditions")
    return (isinstance(rows, (list, tuple)) and len(rows) == 3
        and all(isinstance(row, Mapping) and row.get("condition_id") == condition
            for row, condition in zip(rows, ("history_present", "history_withheld", "history_restored"))))


def _writeback_input_limit(facts: Sequence[Mapping[str, Any]]) -> int:
    if (_selected_fact_byte_limit(facts)
            == MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES
            and facts and all(_is_bounded_objective_task_family_trial(fact)
                and isinstance(fact.get("payload"), Mapping)
                and isinstance(fact["payload"].get("objective_task_descriptor"), Mapping)
                and fact["payload"]["objective_task_descriptor"].get(
                    "source_evaluator_feedback_policy") ==
                    "deterministic_source_evaluator_feedback_after_attempt:v1"
                for fact in facts)):
        return MAX_OBJECTIVE_TASK_FAMILY_INPUT_CHARS
    if (len(facts) == 1
            and _selected_fact_byte_limit(facts)
                == MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES
            and _is_bounded_objective_task_family_trial(facts[0])):
        return MAX_OBJECTIVE_TASK_FAMILY_INPUT_CHARS
    if _selected_fact_byte_limit(facts) == MAX_COMPANION_COMPARISON_SELECTED_EVIDENCE_BYTES:
        return MAX_COMPANION_COMPARISON_INPUT_CHARS
    if (_selected_fact_byte_limit(facts)
            == MAX_COMPLETE_CONSEQUENCE_CYCLE_SELECTED_EVIDENCE_BYTES):
        return MAX_COMPLETE_CONSEQUENCE_CYCLE_INPUT_CHARS
    if (_selected_fact_byte_limit(facts)
            == MAX_MODEL_REPLACEMENT_CAMPAIGN_SELECTED_EVIDENCE_BYTES):
        return MAX_MODEL_REPLACEMENT_CAMPAIGN_INPUT_CHARS
    if (len(facts) == 1
            and _selected_fact_byte_limit(facts)
                == MAX_MODEL_REPLACEMENT_SCORED_SELECTED_EVIDENCE_BYTES
            and isinstance(facts[0].get("source"), Mapping)
            and facts[0]["source"].get("kind") == "embodiment"
            and isinstance(facts[0].get("subject"), Mapping)
            and facts[0]["subject"].get("subject_kind")
                == "developmental_model_replacement_experiment"
            and isinstance(facts[0].get("payload"), Mapping)
            and isinstance(facts[0]["payload"].get("interpretation_projection"), Mapping)
            and facts[0]["payload"]["interpretation_projection"].get(
                "schema_version")
                == "sentientos.model_replacement_interpretation_projection:v6"):
        return MAX_MODEL_REPLACEMENT_SCORED_INPUT_CHARS
    return (52_000 if _selected_fact_byte_limit(facts) == 48_000 else 8000)


def _campaign_fact_for_writeback_prompt(
        fact: Mapping[str, Any]) -> dict[str, Any] | None:
    compact = compact_verified_campaign_condition_order_summary(fact)
    if compact is None:
        return None
    compact_fact = {key: dict(fact[key]) if isinstance(fact.get(key), Mapping)
        else fact.get(key) for key in (
            "fact_id", "source", "subject", "stage", "disposition",
            "evidence_strength", "effect_claimed", "effect_proven")}
    return {**compact_fact, "payload": compact}


def _selected_fact_byte_limit(facts: Sequence[Mapping[str, Any]]) -> int:
    # A scored family trial and its three independently reconciled condition
    # receipts must be admitted together for the later exact-run join. Keep
    # this larger allowance confined to that complete, historical-only shape.
    if 2 <= len(facts) <= 4 and all(
            _is_bounded_objective_task_family_trial(fact)
            and isinstance(fact.get("payload"), Mapping)
            and isinstance(fact["payload"].get("objective_task_descriptor"), Mapping)
            and fact["payload"]["objective_task_descriptor"].get(
                "source_evaluator_feedback_policy") ==
                "deterministic_source_evaluator_feedback_after_attempt:v1"
            for fact in facts):
        family_ids = {fact["payload"].get("objective_task_family")
            for fact in facts}
        source_ids = {fact.get("source", {}).get("source_id")
            for fact in facts if isinstance(fact.get("source"), Mapping)}
        if (len(family_ids) == 1 and None not in family_ids
                and len(source_ids) == len(facts)):
            return MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES
    if len(facts) == 4:
        trial = [fact for fact in facts if isinstance(fact.get("source"), Mapping)
            and fact["source"].get("kind") == "embodiment"
            and isinstance(fact.get("subject"), Mapping)
            and fact["subject"].get("subject_kind")
                == "developmental_history_intervention_experiment"]
        lineage = [fact for fact in facts if isinstance(fact.get("source"), Mapping)
            and fact["source"].get("kind") == "resource_governor"
            and isinstance(fact.get("subject"), Mapping)
            and fact["subject"].get("subject_kind")
                == "developmental_history_invocation_resource_lineage"]
        if (len(trial) == 1 and len(lineage) == 3
                and all(isinstance(fact.get("payload"), Mapping)
                    and fact["payload"].get("current_truth") is False
                    and fact["payload"].get("authority") is False for fact in facts)
                and {fact.get("payload", {}).get("developmental_history_condition")
                    for fact in lineage} == {"history_present", "history_withheld",
                        "history_restored"}
                and all(fact["payload"].get("developmental_history_run_id")
                    == trial[0]["payload"].get("run_id")
                    and fact["payload"].get("developmental_history_run_digest")
                        == trial[0]["payload"].get("run_digest")
                    and fact["payload"].get("developmental_history_source_record_id")
                        == trial[0]["source"].get("source_id")
                    and fact["payload"].get("developmental_history_source_record_digest")
                        == trial[0]["source"].get("digest") for fact in lineage)
                and all(fact.get("disposition") == "verified" for fact in lineage)):
            return 48_000
    if len(facts) == 1:
        fact = facts[0]
        source, subject, payload = fact.get("source"), fact.get("subject"), fact.get("payload")
        projection = (payload.get("interpretation_projection")
            if isinstance(payload, Mapping) else None)
        score_contract = (payload.get("objective_score_contract")
            if isinstance(payload, Mapping) else None)
        objective_evaluation = (payload.get("objective_evaluation")
            if isinstance(payload, Mapping) else None)
        if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") == "developmental_model_replacement_experiment"
                and isinstance(payload, Mapping)
                and payload.get("current_truth") is False
                and payload.get("authority") is False
                and isinstance(projection, Mapping)
                and projection.get("schema_version") ==
                    "sentientos.model_replacement_interpretation_projection:v6"
                and isinstance(score_contract, Mapping)
                and score_contract.get("schema_version") ==
                    "sentientos.model_replacement_objective_score_contract:v1"
                and isinstance(objective_evaluation, Mapping)
                and objective_evaluation.get("assessment") ==
                    "preregistered_probe_suite_scored"
                and _valid_model_replacement_continuity_assessment(
                    payload.get("continuity_assessment"), disposition=fact.get("disposition"))):
            return MAX_MODEL_REPLACEMENT_SCORED_SELECTED_EVIDENCE_BYTES
        if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") == "developmental_model_replacement_experiment"
                and isinstance(payload, Mapping)
                and payload.get("current_truth") is False and payload.get("authority") is False
                and isinstance(projection, Mapping)
                and projection.get("schema_version")
                    in {"sentientos.model_replacement_interpretation_projection:v2",
                        "sentientos.model_replacement_interpretation_projection:v3",
                        "sentientos.model_replacement_interpretation_projection:v4",
                        "sentientos.model_replacement_interpretation_projection:v5",
                        "sentientos.model_replacement_interpretation_projection:v6"}
                and _valid_model_replacement_continuity_assessment(
                    payload.get("continuity_assessment"), disposition=fact.get("disposition"))):
            return MAX_MODEL_REPLACEMENT_SELECTED_EVIDENCE_BYTES
        if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
                and source.get("schema_version") in {
                    "sentientos.developmental_model_replacement_campaign_world_state_record:v2",
                    "sentientos.developmental_model_replacement_campaign_world_state_record:v3"}
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") == "developmental_model_replacement_campaign"
                and isinstance(payload, Mapping)
                and payload.get("report_schema_version") in {
                    "sentientos.developmental_model_replacement_campaign_report:v6",
                    "sentientos.developmental_model_replacement_campaign_report:v7"}
                and payload.get("current_truth") is False
                and payload.get("learning_established") is False
                and payload.get("authority") is False
                and verified_campaign_condition_order_summary(fact) is not None):
            return MAX_MODEL_REPLACEMENT_CAMPAIGN_SELECTED_EVIDENCE_BYTES
        if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") == "developmental_history_intervention_experiment"
                and isinstance(payload, Mapping)
                and payload.get("current_truth") is False and payload.get("authority") is False
                and payload.get("learning_established") is False
                and isinstance(projection, Mapping)
                and projection.get("schema_version")
                    in {"sentientos.developmental_history_interpretation_projection:v1",
                        "sentientos.developmental_history_interpretation_projection:v2",
                        "sentientos.developmental_history_interpretation_projection:v3",
                        "sentientos.developmental_history_interpretation_projection:v4"}):
            if _is_bounded_objective_task_family_trial(fact):
                return MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES
            if (projection.get("schema_version")
                    == "sentientos.developmental_history_interpretation_projection:v2"
                    and _is_companion_comparison_projection(payload)):
                return MAX_COMPANION_COMPARISON_SELECTED_EVIDENCE_BYTES
            return MAX_DEVELOPMENTAL_EXPERIMENT_SELECTED_EVIDENCE_BYTES
        quality_result = (payload.get("decision_quality_result")
            if isinstance(payload, Mapping) else None)
        if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") == "embodied_strategy_decision_quality_evaluation"
                and isinstance(payload, Mapping)
                and payload.get("schema_version")
                    == "sentientos.embodied_strategy_decision_quality_feedback:v1"
                and payload.get("current_truth") is False
                and payload.get("execution_occurred") is False
                and payload.get("physical_effect_established") is False
                and payload.get("improvement_claimed") is False
                and payload.get("authority") == {
                    "effect_authority": False, "adoption_authority": False,
                    "observation_authority": False, "goal_authority": False,
                    "authoring_authority": False, "execution_authority": False}
                and isinstance(payload.get("event_dependencies"), list)
                and len(payload["event_dependencies"]) <= 8
                and isinstance(quality_result, Mapping)
                and quality_result.get("schema_version")
                    == "sentientos.embodied_strategy_decision_quality_result:v2"
                and quality_result.get("aggregate_score") is None
                and quality_result.get("condition_labels_used") is False
                and quality_result.get("overall_superiority_claimed") is False
                and quality_result.get("authority") == payload.get("authority")
                and fact.get("effect_proven") is False):
            return MAX_STRATEGY_QUALITY_SELECTED_EVIDENCE_BYTES
        projection = (payload.get("interpretation_projection")
            if isinstance(payload, Mapping) else None)
        if (isinstance(source, Mapping) and source.get("kind") == "resource_governor"
                and isinstance(subject, Mapping)
                and subject.get("subject_kind") in {
                    "causal_resource_consumption", "strategy_invocation_resource_lineage",
                    "model_replacement_invocation_resource_lineage",
                    "developmental_history_invocation_resource_lineage"}
                and isinstance(payload, Mapping)
                and payload.get("current_truth") is False and payload.get("authority") is False
                and fact.get("effect_proven") is False
                and isinstance(projection, Mapping)
                and projection.get("schema_version")
                    == "sentientos.resource_interpretation_projection:v1"):
            return MAX_RESOURCE_LINEAGE_SELECTED_EVIDENCE_BYTES
    if (_is_complete_companion_consequence_cycle_selection(facts)
            or _is_complete_companion_receipt_consequence_cycle_selection(facts)):
        return MAX_COMPLETE_CONSEQUENCE_CYCLE_SELECTED_EVIDENCE_BYTES
    return MAX_SELECTED_EVIDENCE_BYTES


def _is_complete_companion_consequence_cycle_selection(
        facts: Sequence[Mapping[str, Any]]) -> bool:
    """Recognize a closed consequence chain with proprioception, optionally screen."""
    if len(facts) not in {8, 9}:
        return False
    required_chain_kinds = {
        "embodied_action_expectation", "avatar_renderer_handoff",
        "avatar_renderer_report", "avatar_independently_observed_state",
        "embodied_consequence_attribution", "embodied_prediction_comparison",
        "embodied_consequence_chain",
    }
    by_kind: dict[str, list[Mapping[str, Any]]] = {}
    for fact in facts:
        source = fact.get("source")
        subject = fact.get("subject")
        if (not isinstance(source, Mapping) or source.get("kind") != "embodiment"
                or not isinstance(subject, Mapping)
                or type(fact.get("effect_proven")) is not bool
                or fact.get("effect_proven") is not False
                or type(fact.get("effect_claimed")) is not bool
                or fact.get("effect_claimed") is not False):
            return False
        by_kind.setdefault(str(subject.get("subject_kind")), []).append(fact)
    if any(len(by_kind.get(kind, ())) != 1 for kind in required_chain_kinds):
        return False
    summary = by_kind["embodied_consequence_chain"][0]
    summary_source = summary.get("source")
    summary_payload = summary.get("payload")
    if not isinstance(summary_source, Mapping) or not isinstance(summary_payload, Mapping):
        return False
    components = [by_kind[kind][0]
        for kind in required_chain_kinds - {"embodied_consequence_chain"}]
    component_sources_raw = [fact.get("source") for fact in components]
    if any(not isinstance(source, Mapping) for source in component_sources_raw):
        return False
    component_sources = [source for source in component_sources_raw
        if isinstance(source, Mapping)]
    if len(component_sources) != 6:
        return False
    component_ids = [source.get("source_id") for source in component_sources]
    projected_ids = summary_payload.get("component_source_ids")
    projected_digests = summary_payload.get("component_record_digests")
    if (any(not isinstance(identity, str) for identity in component_ids)
            or any(not isinstance(source.get("digest"), str)
                for source in component_sources)
            or not isinstance(summary_source.get("source_id"), str)
            or len(set(component_ids)) != 6
            or summary_payload.get("chain_id") != summary_source.get("source_id")
            or summary_payload.get("effect_proven") is not False
            or summary_payload.get("current_truth") is not False
            or not isinstance(projected_ids, list) or not isinstance(projected_digests, list)
            or len(projected_ids) != 6 or len(projected_digests) != 6
            or any(not isinstance(identity, str) for identity in projected_ids)
            or any(not isinstance(value, str) for value in projected_digests)
            or set(projected_ids) != set(component_ids)):
        return False
    digest_by_id = {source.get("source_id"): source.get("digest")
        for source in component_sources}
    if any(digest_by_id.get(identity) != record_digest
            for identity, record_digest in zip(projected_ids, projected_digests)):
        return False
    extra_facts = [fact for kind, values in by_kind.items()
        if kind not in required_chain_kinds for fact in values]
    if len(extra_facts) != len(facts) - 7:
        return False
    screen_facts = [fact for fact in extra_facts
        if fact.get("subject", {}).get("subject_kind") == "allowlisted_foreground_game_screen"
        and isinstance(fact.get("payload"), Mapping)
        and fact["payload"].get("capture_scope")
            == "allowlisted_foreground_game_client_area"
        and fact["payload"].get("raw_frame_retained") is False]
    proprioception_facts = [fact for fact in extra_facts
        if isinstance(fact.get("payload"), Mapping)
        and fact["payload"].get("embodiment_evidence_class") in {
            "sensor_observation", "actuator_observation", "avatar_commanded_state",
            "avatar_renderer_reported_state", "avatar_independently_observed_state"}
        and fact["payload"].get("observer_issuer_posture")
            == "unverified_caller_assertion"]
    expected_screen_count = 1 if len(facts) == 9 else 0
    return len(screen_facts) == expected_screen_count and len(proprioception_facts) == 1


def _is_complete_companion_receipt_consequence_cycle_selection(
        facts: Sequence[Mapping[str, Any]]) -> bool:
    """Recognize the runner's closed chain when the renderer proof is a receipt identity.

    The authenticated renderer receipt is not treated as a full renderer report or
    as evidence that movement occurred. This exact eight-fact shape exists because
    the runner stores expectation, handoff, observation, attribution, comparison,
    chain summary, screen, and proprioception, while keeping the report as a
    digest-bound receipt reference inside authenticated observation provenance.
    """
    if len(facts) != 8:
        return False
    required_kinds = {
        "embodied_action_expectation", "avatar_renderer_handoff",
        "avatar_independently_observed_state", "embodied_consequence_attribution",
        "embodied_prediction_comparison", "embodied_consequence_chain",
    }
    by_kind: dict[str, list[Mapping[str, Any]]] = {}
    for fact in facts:
        source, subject, payload = fact.get("source"), fact.get("subject"), fact.get("payload")
        if (not isinstance(source, Mapping) or source.get("kind") != "embodiment"
                or not isinstance(subject, Mapping)
                or not isinstance(payload, Mapping)
                or type(fact.get("effect_proven")) is not bool
                or fact.get("effect_proven") is not False
                or type(fact.get("effect_claimed")) is not bool
                or fact.get("effect_claimed") is not False):
            return False
        by_kind.setdefault(str(subject.get("subject_kind")), []).append(fact)
    if any(len(by_kind.get(kind, ())) != 1 for kind in required_kinds):
        return False
    if not required_kinds.issubset(by_kind):
        return False
    chain = by_kind["embodied_consequence_chain"][0]
    chain_source, chain_payload = chain.get("source"), chain.get("payload")
    components = [by_kind[kind][0] for kind in required_kinds
        if kind != "embodied_consequence_chain"]
    component_sources = [fact.get("source") for fact in components]
    if (not isinstance(chain_source, Mapping) or not isinstance(chain_payload, Mapping)
            or any(not isinstance(source, Mapping) for source in component_sources)
            or len(component_sources) != 5
            or chain_payload.get("chain_id") != chain_source.get("source_id")
            or chain_payload.get("effect_proven") is not False
            or chain_payload.get("current_truth") is not False):
        return False
    typed_component_sources = [source for source in component_sources
        if isinstance(source, Mapping)]
    if len(typed_component_sources) != len(component_sources):
        return False
    source_ids = [source.get("source_id") for source in typed_component_sources]
    source_digests = [source.get("digest") for source in typed_component_sources]
    projected_ids, projected_digests = (chain_payload.get("component_source_ids"),
        chain_payload.get("component_record_digests"))
    if (any(not isinstance(value, str) for value in source_ids + source_digests)
            or not isinstance(projected_ids, list) or not isinstance(projected_digests, list)
            or len(projected_ids) != 5 or len(projected_digests) != 5
            or set(projected_ids) != set(source_ids)
            or {identity: source_digests[source_ids.index(identity)]
                for identity in projected_ids} != dict(zip(projected_ids, projected_digests))):
        return False

    observation = by_kind["avatar_independently_observed_state"][0].get("payload")
    attribution = by_kind["embodied_consequence_attribution"][0].get("payload")
    if not isinstance(observation, Mapping) or not isinstance(attribution, Mapping):
        return False
    authentication = attribution.get("observation_authentication_receipt")
    renderer_identity = (authentication.get("renderer_report_receipt_identity")
        if isinstance(authentication, Mapping) else None)
    if (not isinstance(renderer_identity, Mapping)
            or not isinstance(authentication, Mapping)
            or authentication.get("transport_authenticated_at_ingress") is not True
            or authentication.get("observation_time_posture")
                != "authenticated_request_correlated_receiver_time"
            or not isinstance(authentication.get("capture_request_id"), str)
            or not isinstance(authentication.get("capture_provenance"), Mapping)):
        return False
    try:
        from .avatar_renderer_report_ingress import (
            RendererReportReceiptIdentity, verify_renderer_report_receipt_identity,
        )
        identity = RendererReportReceiptIdentity(**dict(renderer_identity))
        verify_renderer_report_receipt_identity(identity)
    except (TypeError, ValueError):
        return False
    expectation = by_kind["embodied_action_expectation"][0]
    handoff = by_kind["avatar_renderer_handoff"][0]
    expectation_source, handoff_source = expectation.get("source"), handoff.get("source")
    expectation_payload, handoff_payload = expectation.get("payload"), handoff.get("payload")
    if (not isinstance(expectation_source, Mapping) or not isinstance(handoff_source, Mapping)
            or not isinstance(expectation_payload, Mapping) or not isinstance(handoff_payload, Mapping)
            or observation.get("renderer_report_id") != identity.report_id
            or observation.get("renderer_report_digest") != identity.report_digest
            or identity.expectation_id != expectation_source.get("source_id")
            or identity.expectation_id != expectation_payload.get("expectation_id")
            or identity.expectation_digest != expectation_payload.get("expectation_digest")
            or identity.handoff_id != handoff_source.get("source_id")
            or identity.handoff_id != handoff_payload.get("handoff_id")
            or identity.handoff_digest != handoff_payload.get("handoff_digest")
            or identity.correlation_id != expectation_payload.get("correlation_id")
            or identity.body_generation != expectation_payload.get("body_generation")):
        return False
    extras = [fact for fact in facts
        if fact.get("subject", {}).get("subject_kind") not in required_kinds]
    screen = [fact for fact in extras
        if fact.get("subject", {}).get("subject_kind") == "allowlisted_foreground_game_screen"
        and fact.get("payload", {}).get("capture_scope")
            == "allowlisted_foreground_game_client_area"
        and fact.get("payload", {}).get("raw_frame_retained") is False]
    proprioception = [fact for fact in extras
        if fact.get("payload", {}).get("embodiment_evidence_class") in {
            "sensor_observation", "actuator_observation", "avatar_commanded_state",
            "avatar_renderer_reported_state", "avatar_independently_observed_state"}
        and fact.get("payload", {}).get("observer_issuer_posture")
            == "unverified_caller_assertion"]
    return len(extras) == 2 and len(screen) == 1 and len(proprioception) == 1


def _model_replacement_interpretation_projection(
    fact: Mapping[str, Any], original: Mapping[str, Any], source: Mapping[str, Any],
) -> dict[str, Any]:
    """Bound a verified five-condition run for separately admitted history.

    The experiment artifact can be larger than the writeback input budget.
    Keep the complete condition identities and the causal fields needed to
    interpret them; bind every omitted payload byte through the original
    source-payload digest. Long identity arrays retain a digest and omission
    count, so a bounded projection never claims complete lineage after truncation.
    """
    raw_observations = original.get("observations")
    if not isinstance(raw_observations, (list, tuple)) or len(raw_observations) > 5:
        return dict(fact)
    source_schema = source.get("schema_version")
    if source_schema not in {
            "sentientos.developmental_model_replacement_run:v1",
            "sentientos.developmental_model_replacement_run:v2"}:
        return dict(fact)
    raw_execution_order = original.get("condition_execution_order")
    execution_order = (list(MODEL_REPLACEMENT_CONDITION_ORDER)
        if raw_execution_order is None and source_schema ==
            "sentientos.developmental_model_replacement_run:v1"
        else raw_execution_order)
    if (not _valid_model_replacement_execution_order(execution_order)
            or (source_schema == "sentientos.developmental_model_replacement_run:v1"
                and tuple(execution_order) != MODEL_REPLACEMENT_CONDITION_ORDER)
            or (source_schema == "sentientos.developmental_model_replacement_run:v2"
                and not isinstance(raw_execution_order, list))):
        return dict(fact)
    execution_order = list(execution_order)
    omitted = False

    def bounded_values(value: Any, *, limit: int = 8) -> Any:
        nonlocal omitted
        if value is None:
            return None
        if not isinstance(value, (list, tuple)):
            omitted = True
            return {"lineage_posture": "invalid_source_shape", "value_digest": digest(value)}
        values = list(value)
        if len(values) <= limit:
            return values
        omitted = True
        return {"values": values[:limit], "count": len(values),
            "lineage_posture": "bounded_incomplete", "full_values_digest": digest(values),
            "omitted_count": len(values) - limit}

    def compact_sha256(value: Any) -> Any:
        # The enclosing versioned vectors declare raw lowercase SHA-256 hex;
        # removing the repeated algorithm prefix keeps the five-condition
        # evidence within the existing selected-evidence byte budget.
        return value[7:] if isinstance(value, str) and value.startswith("sha256:") else value

    observation_columns = ("cond", "obs", "obs_hash", "req", "req_hash", "withheld",
        "receipt", "receipt_hash", "output_hash", "event_time")
    observation_keys = ("condition_id", "observation_id", "observation_digest",
        "request_id", "request_digest", "history_withheld", "inference_receipt_id",
        "inference_receipt_digest", "output_digest", "inference_event_time")
    condition_rows: list[list[Any]] = []
    resource_attributions: list[dict[str, Any]] = []
    resource_postures: set[str] = set()
    event_time_postures: set[str] = set()
    serving_receipts: list[dict[str, Any]] = []
    model_artifacts: dict[str, set[str]] = {"model_a": set(), "model_b": set()}
    for raw in raw_observations:
        if not isinstance(raw, Mapping):
            return dict(fact)
        condition = raw.get("condition_id")
        role = ("model_a" if isinstance(condition, str)
            and condition.startswith("model_a") else "model_b")
        artifact_digest = raw.get("model_artifact_digest")
        if isinstance(artifact_digest, str) and artifact_digest:
            model_artifacts[role].add(artifact_digest)
        resource_linkage = {key: raw.get(key) for key in (
            "resource_allocation_digest", "resource_attempt_id", "resource_linkage_digest",
            "resource_attribution_posture") if raw.get(key) is not None}
        posture = raw.get("resource_attribution_posture")
        if isinstance(posture, str):
            resource_postures.add(posture)
        event_posture = raw.get("inference_event_time_posture")
        if isinstance(event_posture, str):
            event_time_postures.add(event_posture)
        if raw.get("resource_consumption_receipt_digests"):
            resource_linkage["consumption_receipt_digests"] = bounded_values(
                raw.get("resource_consumption_receipt_digests"))
        if any(resource_linkage.get(key) for key in (
                "resource_allocation_digest", "resource_attempt_id", "resource_linkage_digest",
                "consumption_receipt_digests")):
            resource_attributions.append({"condition_id": condition, **resource_linkage})
        serving = {key: raw.get(key) for key in (
            "model_serving_receipt_id", "model_serving_receipt_digest",
            "model_serving_lifetime_id", "model_serving_receipt_posture")
            if raw.get(key) is not None}
        if serving:
            serving_receipts.append({"condition_id": condition, **serving})
        row = [raw.get(key) for key in observation_keys]
        for index in (2, 4, 7, 8):
            row[index] = compact_sha256(row[index])
        condition_rows.append(row)
    if any(len(values) != 1 for values in model_artifacts.values()):
        omitted = True

    shared: dict[str, Any] = {}
    if condition_rows:
        first_raw = raw_observations[0]
        assert isinstance(first_raw, Mapping)
        shared["causal"] = [first_raw.get("causal_context_id"),
            first_raw.get("causal_context_digest")]
        shared["current"] = [first_raw.get("current_projection_id"),
            first_raw.get("current_projection_digest")]
        if any(first_raw.get(key) for key in (
                "prior_self_model_projection_id", "prior_self_model_projection_digest",
                "prior_self_model_source_tick")):
            shared["prior_self"] = [first_raw.get("prior_self_model_projection_id"),
                first_raw.get("prior_self_model_projection_digest"),
                first_raw.get("prior_self_model_source_tick")]
        if any(first_raw.get(key) for key in (
                "prior_epistemic_projection_id", "prior_epistemic_projection_digest",
                "prior_epistemic_source_tick", "prior_epistemic_state_ids", "prior_epistemic_state_digests")):
            shared["prior_epistemic"] = [first_raw.get("prior_epistemic_projection_id"),
                first_raw.get("prior_epistemic_projection_digest"),
                first_raw.get("prior_epistemic_source_tick"),
                bounded_values(first_raw.get("prior_epistemic_state_ids")),
                bounded_values(first_raw.get("prior_epistemic_state_digests"))]
        shared["prior_context_posture"] = first_raw.get("prior_cognitive_context_posture")
        # The run verifier already enforces one frozen current projection and
        # equal present/restored history. Retain that history once instead of
        # repeating it in three condition rows.
        present = next((item for item in raw_observations
            if isinstance(item, Mapping) and item.get("history_withheld") is False), None)
        if isinstance(present, Mapping):
            shared["history"] = [bounded_values(present.get("history_record_ids")),
                bounded_values(present.get("history_record_digests"))]

    raw_statuses = original.get("condition_statuses")
    statuses: list[dict[str, Any]] | None = None
    if isinstance(raw_statuses, (list, tuple)):
        if len(raw_statuses) > 5 or any(not isinstance(item, Mapping) for item in raw_statuses):
            omitted = True
        elif original.get("experiment_completion_posture") != "completed":
            statuses = [{key: item.get(key) for key in (
                "condition", "condition_id", "status", "condition_input_digest",
                "condition_start_digest", "condition_result_digest", "failure_posture")}
                for item in raw_statuses]
    elif raw_statuses is not None:
        omitted = True

    model_lineage = [
        [original.get("model_a_id"), original.get("model_a_identity_digest"),
            next(iter(model_artifacts["model_a"])) if len(model_artifacts["model_a"]) == 1 else None,
            original.get("model_a_provenance_digest"), original.get("model_a_provenance_availability")],
        [original.get("model_b_id"), original.get("model_b_identity_digest"),
            next(iter(model_artifacts["model_b"])) if len(model_artifacts["model_b"]) == 1 else None,
            original.get("model_b_provenance_digest"), original.get("model_b_provenance_availability")],
    ]
    model_lineage = [[row[0], *(compact_sha256(value) for value in row[1:4]), row[4]]
        for row in model_lineage]
    source_assessment = original.get("continuity_assessment")
    continuity_assessment = None
    if isinstance(source_assessment, Mapping):
        history_identity = source_assessment.get("history_identity")
        input_delivery = source_assessment.get("input_delivery")
        output_relation = source_assessment.get("output_relation")
        if (isinstance(history_identity, Mapping) and isinstance(input_delivery, Mapping)
                and isinstance(output_relation, Mapping)):
            history_bound = (history_identity.get("posture") ==
                "frozen_context_record_set_bound")
            continuity_assessment = {
                "schema": source_assessment.get("schema_version"),
                "history": "bound" if history_bound else "unavailable",
                "history_set_digest": (history_identity.get("record_set_digest")
                    if history_bound else None),
                "restart": "not_established",
                "input": ("request_lineage_verified" if input_delivery.get("posture")
                    == "condition_request_lineage_verified" else "incomplete"),
                "model_use": "not_established",
                "output": ("digest_association_only" if output_relation.get("posture")
                    == "digest_level_observed_association_only" else "not_assessed"),
                "classification": output_relation.get("classification"),
                "improvement": "not_assessed",
            }
    summary = {
        "run_id": original.get("run_id"), "run_digest": original.get("run_digest"),
        "protocol_id": original.get("protocol_id"), "protocol_digest": original.get("protocol_digest"),
        "repo_generation_posture": original.get("declared_repository_generation_posture"),
        "software_posture": original.get("software_generation_posture"),
        "model_lineage": model_lineage,
        "context": shared,
        "vector_hash_encoding": "sha256_hex",
        "condition_columns": list(observation_columns),
        "condition_execution_order": execution_order,
        "conditions": condition_rows,
        "resource_postures": sorted(resource_postures),
        "event_time_postures": sorted(event_time_postures),
        "completion": original.get("experiment_completion_posture"),
        "condition_journal": original.get("condition_lineage_posture"),
        "claims": original.get("claims_posture"), "non_claims": original.get("non_claims"),
        "current_truth": False, "authority": False,
        "projection_posture": "bounded_context_incomplete" if omitted else "complete",
    }
    if continuity_assessment is not None:
        summary["continuity_assessment"] = continuity_assessment
    if resource_attributions:
        summary["resource_attributions"] = resource_attributions
    if serving_receipts:
        summary["serving_receipts"] = serving_receipts
    if statuses:
        summary["condition_statuses"] = statuses
    objective = original.get("objective_evaluation")
    if objective is not None:
        objective_commitment_safe = (original.get(
            "objective_task_commitment_posture")
            in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES)
        valid_deltas = {-1, 0, 1}
        suite_assessment = (isinstance(objective, Mapping)
            and objective.get("assessment") == "preregistered_probe_suite_scored")
        probe_count = objective.get("probe_count") if isinstance(objective, Mapping) else None
        score_digests = objective.get("condition_score_digests") if isinstance(objective, Mapping) else None
        digests_valid = (isinstance(score_digests, (list, tuple)) and len(score_digests) <= 5
            and all(isinstance(item, str) and len(item) == 71 and item.startswith("sha256:")
                and all(character in "0123456789abcdef" for character in item[7:])
                for item in score_digests))
        def delta_valid(item: Any) -> bool:
            return item is None or (type(item) is int and item in valid_deltas)

        def probe_delta_valid(item: Any) -> bool:
            return item is None or (type(item) is int and type(probe_count) is int
                and 2 <= probe_count <= 16 and -probe_count <= item <= probe_count)

        suite_fields = {"probe_count", "model_a_history_correct_probe_delta",
            "model_b_history_correct_probe_delta", "restoration_correct_probe_delta"}
        selective_field_order = ("condition_answered_counts",
            "condition_abstained_counts", "condition_coverage",
            "condition_selective_accuracy", "selective_metrics_posture")
        selective_fields = set(selective_field_order)
        selective_present = (isinstance(objective, Mapping)
            and bool(selective_fields.intersection(objective)))
        selective_posture = (isinstance(objective, Mapping)
            and objective.get("selective_metrics_posture")
                == "per_probe_abstention_scored_separately_from_correctness")
        selective_counts = (objective.get("condition_answered_counts")
            if isinstance(objective, Mapping) else None)
        selective_abstentions = (objective.get("condition_abstained_counts")
            if isinstance(objective, Mapping) else None)
        selective_coverage = (objective.get("condition_coverage")
            if isinstance(objective, Mapping) else None)
        selective_accuracy = (objective.get("condition_selective_accuracy")
            if isinstance(objective, Mapping) else None)
        selective_unknown = (isinstance(objective, Mapping)
            and all(objective.get(key) is None for key in (
                "condition_answered_counts", "condition_abstained_counts",
                "condition_coverage", "condition_selective_accuracy")))
        selective_valid = (not selective_present or (selective_posture
            and (selective_unknown or (
            isinstance(selective_counts, list) and len(selective_counts) == 5
            and isinstance(selective_abstentions, list) and len(selective_abstentions) == 5
            and isinstance(selective_coverage, list) and len(selective_coverage) == 5
            and isinstance(selective_accuracy, list) and len(selective_accuracy) == 5
            and all(type(answered) is int and type(abstained) is int
                and type(probe_count) is int and answered + abstained == probe_count
                and isinstance(selective_coverage[index], (int, float))
                and not isinstance(selective_coverage[index], bool)
                and 0 <= selective_coverage[index] <= 1
                and (selective_accuracy[index] is None
                    or isinstance(selective_accuracy[index], (int, float))
                        and not isinstance(selective_accuracy[index], bool)
                        and 0 <= selective_accuracy[index] <= 1)
                for index, (answered, abstained) in enumerate(zip(
                    selective_counts, selective_abstentions)))))))
        probe_outcome_comparison: dict[str, Any] | None = None
        probe_outcome_comparison_posture = "not_available_for_this_score_shape"
        if selective_present and not selective_unknown and selective_valid:
            score_rows = [row.get("objective_task_score")
                if isinstance(row, Mapping) else None for row in raw_observations]
            score_rows_match = (len(score_rows) == len(MODEL_REPLACEMENT_CONDITION_ORDER)
                and isinstance(score_digests, (list, tuple))
                and len(score_digests) == len(MODEL_REPLACEMENT_CONDITION_ORDER)
                and type(probe_count) is int and 2 <= probe_count <= 16
                and all(isinstance(raw_observations[index], Mapping)
                    and raw_observations[index].get("condition_id") == condition
                    and isinstance(score_rows[index], Mapping)
                    and score_rows[index].get("score_digest") == score_digests[index]
                    and score_rows[index].get("schema_version")
                        in {"sentientos.objective_task_score:v5",
                            "sentientos.objective_task_score:v6"}
                    and score_rows[index].get("status")
                        in {"correct", "incorrect", "selective"}
                    and type(score_rows[index].get("correct_count")) is int
                    and score_rows[index].get("probe_count") == probe_count
                    for index, condition in enumerate(MODEL_REPLACEMENT_CONDITION_ORDER)))
            if not score_rows_match:
                selective_valid = False
            else:
                correct_counts = [score.get("correct_count") for score in score_rows]
                expected_coverage = [answered / probe_count
                    for answered in selective_counts]
                expected_accuracy = [
                    (correct_counts[index] / answered if answered > 0 else None)
                    for index, answered in enumerate(selective_counts)]
                selective_valid = (
                    all(type(correct_counts[index]) is int
                        and 0 <= correct_counts[index] <= selective_counts[index]
                        for index in range(len(MODEL_REPLACEMENT_CONDITION_ORDER)))
                    and selective_coverage == expected_coverage
                    and selective_accuracy == expected_accuracy)
                probe_rows_by_condition: list[list[Mapping[str, Any]]] = []
                probe_inputs: list[int] | None = None
                probe_rows_valid = selective_valid
                for score in score_rows:
                    rows = score.get("probe_results") if isinstance(score, Mapping) else None
                    if (not isinstance(rows, list) or len(rows) != probe_count
                            or any(not isinstance(row, Mapping)
                                or type(row.get("probe_input")) is not int
                                or type(row.get("abstained", False)) is not bool
                                or (row.get("abstained", False)
                                    and (row.get("correct") is not None
                                        or row.get("observed_answer") is not None))
                                or (not row.get("abstained", False)
                                    and (type(row.get("correct")) is not bool
                                        or type(row.get("observed_answer")) is not int))
                                for row in rows)):
                        probe_rows_valid = False
                        break
                    current_inputs = [row["probe_input"] for row in rows]
                    if (len(set(current_inputs)) != probe_count
                            or (probe_inputs is not None and current_inputs != probe_inputs)):
                        probe_rows_valid = False
                        break
                    if probe_inputs is None:
                        probe_inputs = current_inputs
                    probe_rows_by_condition.append(rows)
                if probe_rows_valid:
                    probe_rows_valid = all(
                        sum(row.get("correct") is True for row in rows)
                            == score_rows[index].get("correct_count")
                        and sum(row.get("abstained", False) is False for row in rows)
                            == score_rows[index].get("answered_count")
                        and sum(row.get("abstained", False) is True for row in rows)
                            == score_rows[index].get("abstained_count")
                        for index, rows in enumerate(probe_rows_by_condition))
                if probe_rows_valid and probe_inputs is not None:
                    per_probe_outcomes = []
                    restoration_matches: list[bool] = []
                    for probe_index, _probe_input in enumerate(probe_inputs):
                        outcomes: list[str] = []
                        for condition_index, _condition in enumerate(
                                MODEL_REPLACEMENT_CONDITION_ORDER):
                            row = probe_rows_by_condition[condition_index][probe_index]
                            outcomes.append("abstained"
                                if row.get("abstained", False) else
                                "correct" if row["correct"] else "incorrect")
                        restoration_matches.append(
                            outcomes[0] == outcomes[4])
                        per_probe_outcomes.append({
                            "probe_index": probe_index,
                            "outcomes_by_condition": outcomes,
                        })
                    probe_outcome_comparison = {
                        "schema_version": "sentientos.model_replacement_probe_outcome_comparison:v1",
                        "condition_order": list(MODEL_REPLACEMENT_CONDITION_ORDER),
                        "probe_count": probe_count,
                        "probe_outcomes": per_probe_outcomes,
                        "restoration_matches_by_probe": restoration_matches,
                        "restoration_outcomes_stable": all(restoration_matches),
                        "scope": "answer_free_per_probe_outcomes_for_this_exact_score_suite",
                        "historical_only": True, "current_truth": False,
                        "authority": False,
                    }
                    probe_outcome_comparison_posture = "score_bound_aligned_probe_rows"
                else:
                    probe_outcome_comparison_posture = (
                        "probe_rows_missing_invalid_or_not_aligned")
        suite_projection_valid = (
            (suite_assessment and type(probe_count) is int and 2 <= probe_count <= 16
                and suite_fields.issubset(objective)
                and all(probe_delta_valid(objective.get(key)) for key in (
                    "model_a_history_correct_probe_delta", "model_b_history_correct_probe_delta",
                    "restoration_correct_probe_delta")))
            or (not suite_assessment and isinstance(objective, Mapping)
                and not suite_fields.intersection(objective))
            ) and selective_valid

        if (objective_commitment_safe and isinstance(objective, Mapping)
                and isinstance(objective.get("plan_digest"), str)
                and len(objective["plan_digest"]) == 71
                and objective["plan_digest"].startswith("sha256:")
                and all(character in "0123456789abcdef" for character in objective["plan_digest"][7:])
                and digests_valid and isinstance(score_digests, (list, tuple))
                and delta_valid(objective.get("model_a_history_accuracy_delta"))
                and delta_valid(objective.get("model_b_history_accuracy_delta"))
                and type(objective.get("restoration_correctness_stable")) in {bool, type(None)}
                and suite_projection_valid
                and objective.get("assessment") in {"single_preregistered_task_scored",
                    "preregistered_probe_suite_scored",
                    "unscoreable_missing_output"}
                and objective.get("scope") == "task_correctness_not_general_learning_or_weight_change"
                and objective.get("model_behavior_posture") ==
                    "endpoint_execution_receipts_not_independent_model_attestation"):
            objective_evaluation: dict[str, Any] = {
                "plan_digest": objective["plan_digest"],
                "condition_score_digests": [compact_sha256(item) for item in score_digests],
                "model_a_history_accuracy_delta": objective.get("model_a_history_accuracy_delta"),
                "model_b_history_accuracy_delta": objective.get("model_b_history_accuracy_delta"),
                "restoration_correctness_stable": objective.get("restoration_correctness_stable"),
                "assessment": objective["assessment"], "scope": objective["scope"],
                "model_behavior_posture": objective["model_behavior_posture"],
            }
            summary["objective_task_commitment_posture"] = (
                original["objective_task_commitment_posture"])
            if suite_assessment:
                objective_evaluation.update({key: objective[key] for key in suite_fields})
            if selective_present:
                # Keep independently checked coverage and selective accuracy
                # available to later cognition without merging them into
                # correctness or assigning utility to abstention.
                objective_evaluation["selective_metrics"] = {
                    "condition_order": [
                        *MODEL_REPLACEMENT_CONDITION_ORDER],
                    "condition_execution_order": list(execution_order),
                    **{key: objective.get(key)
                        for key in selective_field_order},
                    "condition_correct_counts": (
                        list(correct_counts) if selective_present
                            and not selective_unknown and selective_valid
                        else None),
                    "probe_outcome_comparison": probe_outcome_comparison,
                    "probe_outcome_comparison_posture":
                        probe_outcome_comparison_posture,
                }
            summary["objective_evaluation"] = objective_evaluation
        else:
            omitted = True
            summary["objective_evaluation_posture"] = (
                "legacy_oracle_commitment_redacted" if not objective_commitment_safe
                else "invalid_bounded_score_source")
    score_contract = original.get("objective_score_contract")
    if score_contract is not None:
        valid_contract = False
        if isinstance(score_contract, Mapping):
            def valid_contract_digest(value: Any) -> bool:
                return (isinstance(value, str) and len(value) == 71
                    and value.startswith("sha256:")
                    and all(character in "0123456789abcdef" for character in value[7:]))

            semantic = {key: score_contract.get(key) for key in (
                "schema_version", "task_plan_digest", "task_digest",
                "score_schema_version", "evaluator", "condition_score_digests")}
            contract_digests = semantic.get("condition_score_digests")
            score_summary = summary.get("objective_evaluation")
            valid_contract = (
                set(score_contract) == (set(semantic) | {"contract_digest"})
                and semantic.get("schema_version") ==
                    "sentientos.model_replacement_objective_score_contract:v1"
                and valid_contract_digest(semantic.get("task_plan_digest"))
                and valid_contract_digest(semantic.get("task_digest"))
                and semantic.get("score_schema_version") in {
                    "sentientos.objective_task_score:v3",
                    "sentientos.objective_task_score:v4",
                    "sentientos.objective_task_score:v5",
                    "sentientos.objective_task_score:v6"}
                and semantic.get("evaluator") in {
                    "deterministic_exact_integer_oracle_v1",
                    "deterministic_exact_integer_suite_oracle_v2"}
                and isinstance(contract_digests, list)
                and len(contract_digests) == 5
                and all(valid_contract_digest(value) for value in contract_digests)
                and isinstance(score_summary, Mapping)
                and original.get("objective_task_commitment_posture")
                    in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES
                and semantic.get("task_plan_digest") == score_summary.get("plan_digest")
                and [compact_sha256(value) for value in contract_digests]
                    == score_summary.get("condition_score_digests")
                and score_contract.get("contract_digest") == "sha256:" + digest(semantic))
        if valid_contract:
            summary["objective_score_contract"] = dict(score_contract)
            summary["objective_task_commitment_posture"] = (
                original["objective_task_commitment_posture"])
        else:
            omitted = True
            summary["objective_score_contract_posture"] = "invalid_or_inconsistent"
    projection_binding = {
        "schema_version": "sentientos.model_replacement_interpretation_projection:v6",
        "source_fact_id": str(fact.get("fact_id", "")),
        "source_payload_digest": digest(dict(original)),
        "source_record_digest": str(source.get("digest", "")),
        "projected_payload_digest": digest(summary),
    }
    projection_binding["projection_digest"] = digest(projection_binding)
    projected = dict(fact)
    projected["payload"] = {**summary, "interpretation_projection": projection_binding}
    return projected


def _valid_model_replacement_execution_order(value: Any) -> bool:
    return (isinstance(value, (list, tuple))
        and all(type(condition) is str for condition in value)
        and tuple(value) in MODEL_REPLACEMENT_EXECUTION_ORDERS)


def _compact_history_objective_evaluation(original: Mapping[str, Any]
        ) -> tuple[dict[str, Any], str, str]:
    """Retain score aggregates and compact answer-free per-probe outcomes.

    The full source remains bound by its digest. Per-probe input values are
    already bound by the task descriptor, while correctness, answerability,
    and abstention vectors are the interpretation-relevant projection.
    """
    evaluation = original.get("objective_evaluation")
    if not isinstance(evaluation, Mapping):
        raise DevelopmentalWritebackError(
            "developmental_history_objective_evaluation_invalid")
    retained_fields = (
        "assessment", "calibration_metric_posture",
        "condition_abstained_counts", "condition_answered_counts",
        "condition_brier_scored_answer_counts",
        "condition_brier_squared_error_sums_basis_points_squared",
        "condition_correct_counts", "condition_coverage",
        "condition_mean_brier_scores", "condition_score_digests",
        "condition_selective_accuracy", "history_accuracy_delta",
        "history_correct_probe_delta", "model_behavior_posture",
        "paired_common_answer_brier_comparisons", "plan_digest",
        "probe_count", "restoration_correct_probe_delta",
        "restoration_correctness_stable", "scope",
        "selective_metrics_posture",
    )
    projected = {key: evaluation[key] for key in retained_fields
        if key in evaluation}
    full_digest = "sha256:" + digest(dict(evaluation))
    outcome_value = evaluation.get("probe_level_outcomes")
    if outcome_value is None:
        projected["probe_level_outcomes"] = None
        return projected, full_digest, "bounded_aggregate_only"
    descriptor = original.get("objective_task_descriptor")
    if not isinstance(descriptor, Mapping):
        protocol = original.get("protocol")
        descriptor = (protocol.get("objective_task_descriptor")
            if isinstance(protocol, Mapping) else None)
    condition_order = ["history_present", "history_withheld", "history_restored"]
    descriptor_inputs = (descriptor.get("probe_inputs")
        if isinstance(descriptor, Mapping) else None)
    if (not isinstance(outcome_value, Mapping)
            or not isinstance(descriptor_inputs, (list, tuple))
            or any(type(value) is not int for value in descriptor_inputs)
            or type(evaluation.get("probe_count")) is not int
            or len(descriptor_inputs) != evaluation.get("probe_count")
            or (outcome_value.get("probe_count") is not None
                and (type(outcome_value.get("probe_count")) is not int
                    or outcome_value.get("probe_count") != len(descriptor_inputs)))
            or len(descriptor_inputs) > 16
            or outcome_value.get("condition_order") != condition_order
            or outcome_value.get("task_digest") != descriptor.get("task_digest")
            or not isinstance(outcome_value.get("condition_score_digests"), Mapping)
            or set(outcome_value["condition_score_digests"]) != set(condition_order)
            or not isinstance(outcome_value.get("probe_outcomes"), list)
            or len(outcome_value["probe_outcomes"]) != len(descriptor_inputs)):
        raise DevelopmentalWritebackError(
            "developmental_history_probe_outcome_projection_invalid")
    outcome_fields = (
        "correctness_by_condition", "answerability_by_condition",
        "abstention_by_condition",
    )
    compact_vectors = {
        field: {condition: [] for condition in condition_order}
        for field in outcome_fields}
    for index, row in enumerate(outcome_value["probe_outcomes"]):
        if (not isinstance(row, Mapping)
                or type(row.get("probe_index")) is not int
                or row.get("probe_index") != index
                or type(row.get("probe_input")) is not int
                or row.get("probe_input") != descriptor_inputs[index]):
            raise DevelopmentalWritebackError(
                "developmental_history_probe_outcome_projection_invalid")
        for field in outcome_fields:
            values = row.get(field)
            if (not isinstance(values, Mapping)
                    or set(values) != set(condition_order)
                    or any(value is not None and type(value) is not bool
                        for value in values.values())):
                raise DevelopmentalWritebackError(
                    "developmental_history_probe_outcome_projection_invalid")
            for condition in condition_order:
                compact_vectors[field][condition].append(values[condition])
    unscoreable = outcome_value.get("unscoreable_condition_ids")
    if (not isinstance(unscoreable, list)
            or any(item not in condition_order for item in unscoreable)
            or len(set(unscoreable)) != len(unscoreable)):
        raise DevelopmentalWritebackError(
            "developmental_history_probe_outcome_projection_invalid")
    projected["probe_level_outcomes"] = {
        "schema_version": "sentientos.objective_probe_level_outcomes_projection:v2",
        "condition_order": condition_order,
        "condition_score_digests": dict(outcome_value["condition_score_digests"]),
        "posture": outcome_value.get("posture"),
        "probe_count": len(descriptor_inputs),
        "correctness_by_condition": compact_vectors["correctness_by_condition"],
        "answerability_by_condition": compact_vectors["answerability_by_condition"],
        "abstention_by_condition": compact_vectors["abstention_by_condition"],
        "task_digest": outcome_value["task_digest"],
        "unscoreable_condition_ids": list(unscoreable),
        "source_digest": "sha256:" + digest(dict(outcome_value)),
    }
    return projected, full_digest, "digest_bound_compact_condition_vectors"


def _resource_interpretation_projection(fact: Mapping[str, Any]) -> dict[str, Any]:
    """Keep resource interpretation bounded while binding it to the full source fact."""
    source = fact.get("source")
    subject = fact.get("subject")
    original = fact.get("payload")
    runtime_projection = _runtime_history_projection(fact)
    if runtime_projection is not None:
        return runtime_projection
    if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
            and isinstance(subject, Mapping)
            and subject.get("subject_kind") == "developmental_model_replacement_experiment"
            and isinstance(original, Mapping)):
        return _model_replacement_interpretation_projection(fact, original, source)
    if (isinstance(source, Mapping) and source.get("kind") == "embodiment"
            and isinstance(subject, Mapping)
            and subject.get("subject_kind") == "developmental_history_intervention_experiment"
            and isinstance(original, Mapping)):
        return _developmental_history_interpretation_projection(fact, original, source)
    if (not isinstance(source, Mapping) or source.get("kind") != "resource_governor"
            or not isinstance(subject, Mapping) or not isinstance(original, Mapping)):
        return dict(fact)
    if subject.get("subject_kind") in {
            "strategy_invocation_resource_lineage",
            "model_replacement_invocation_resource_lineage",
            "developmental_history_invocation_resource_lineage"}:
        # Joined attribution records can carry a sizeable frozen-history
        # context. The writeback request has a smaller independent byte bound,
        # so retain exact causal identities and a digest of the unabridged
        # source payload while bounding optional context lists here.
        linkage = original.get("resource_linkage")
        if not isinstance(linkage, Mapping):
            return dict(fact)
        request_context = original.get("task_context")
        context = dict(request_context) if isinstance(request_context, Mapping) else {}
        history_ids = context.get("history_record_ids")
        omitted_history_count = 0
        if isinstance(history_ids, (list, tuple)):
            full_history_digest = digest(list(history_ids))
            omitted_history_count = max(0, len(history_ids) - 32)
            context["history_record_ids"] = list(history_ids[:32])
            if omitted_history_count:
                context["history_record_ids_digest"] = full_history_digest
                context["history_record_ids_omitted"] = omitted_history_count
        history_digests = context.get("history_record_digests")
        omitted_history_digest_count = 0
        if isinstance(history_digests, (list, tuple)):
            if isinstance(history_ids, (list, tuple)) and len(history_digests) != len(history_ids):
                context["history_lineage_posture"] = "source_record_identity_pairs_incomplete"
            context["history_record_digests"] = list(history_digests[:32])
            if len(history_digests) > 32:
                omitted_history_digest_count = len(history_digests) - 32
                context["history_record_digests_digest"] = digest(list(history_digests))
                context["history_record_digests_omitted"] = omitted_history_digest_count
        compact_linkage = {key: linkage.get(key) for key in (
            "request_id", "request_digest", "purpose", "model_id", "model_artifact_digest",
            "invocation_authority_map_digest",
            "allocation_digest", "attempt_id", "consumption_receipt_digests",
            "linkage_digest", "effect_receipt_id", "effect_receipt_digest") if key in linkage}
        receipt_digests = compact_linkage.get("consumption_receipt_digests")
        omitted_receipt_count = 0
        if isinstance(receipt_digests, (list, tuple)):
            full_receipt_digest = digest(list(receipt_digests))
            omitted_receipt_count = max(0, len(receipt_digests) - 16)
            compact_linkage["consumption_receipt_digests"] = list(receipt_digests[:16])
            if omitted_receipt_count:
                compact_linkage["consumption_receipt_digests_digest"] = full_receipt_digest
                compact_linkage["consumption_receipt_digests_omitted"] = omitted_receipt_count
        raw_event_times = original.get("event_times", ())
        event_times = raw_event_times if isinstance(raw_event_times, (list, tuple)) else ()
        selected_times = list(event_times[-16:])
        projection_posture = "complete" if not omitted_history_count and not omitted_history_digest_count \
            and not omitted_receipt_count \
            and context.get("history_lineage_posture") != "source_record_identity_pairs_incomplete" \
            and len(event_times) <= 16 else "bounded_context_incomplete"
        summary = {
            "resource_linkage": compact_linkage,
            "resource_record": original.get("resource_record"),
            "allocation_identity": original.get("allocation_identity"),
            "invocation_receipt_id": original.get("invocation_receipt_id"),
            "invocation_receipt_digest": original.get("invocation_receipt_digest"),
            "principal_id": original.get("principal_id"),
            "principal_binding_digest": original.get("principal_binding_digest"),
            "model_attribution": original.get("model_attribution"),
            "software_attribution": original.get("software_attribution"),
            "model_replacement_run_id": original.get("model_replacement_run_id"),
            "model_replacement_run_digest": original.get("model_replacement_run_digest"),
            "model_replacement_source_record_id": original.get("model_replacement_source_record_id"),
            "model_replacement_source_record_digest": original.get(
                "model_replacement_source_record_digest"),
            "model_replacement_condition": original.get("model_replacement_condition"),
            "model_identity_digest": original.get("model_identity_digest"),
            "model_provenance_manifest_digest": original.get("model_provenance_manifest_digest"),
            "causal_context_id": original.get("causal_context_id"),
            "causal_context_digest": original.get("causal_context_digest"),
            "task_context": context,
            "event_times": selected_times,
            "lineage_findings": list(original.get("lineage_findings", ()))[:16],
            "shared_host_cpu_gpu_attribution": original.get("shared_host_cpu_gpu_attribution"),
            "interpretation": original.get("interpretation"),
            "current_truth": False, "authority": False,
            "lineage_projection_posture": projection_posture,
        }
        for key in ("developmental_history_run_id", "developmental_history_run_digest",
                "developmental_history_source_record_id",
                "developmental_history_source_record_digest",
                "developmental_history_condition", "developmental_history_observation_id",
                "developmental_history_observation_digest", "developmental_history_protocol_id",
                "developmental_history_protocol_digest", "task_family_id", "active_model_identity",
                "active_model_identity_digest",
                "resource_measurement_posture"):
            if key in original:
                summary[key] = original[key]
        # Retain a bounded, receipt-identified view of measured consumption so
        # later cognition can compare task outcomes with the evidence that
        # accompanied them.  The enclosing source-payload digest continues to
        # bind the complete owner-produced lineage record.
        if "resource_consumption_evidence" in original:
            measurements = original.get("resource_consumption_evidence")
            if not isinstance(measurements, (list, tuple)):
                raise DevelopmentalWritebackError("resource_measurement_projection_invalid")
            source_linkage = original.get("resource_linkage")
            source_receipt_digests = (source_linkage.get("consumption_receipt_digests", ())
                if isinstance(source_linkage, Mapping) else ())
            if not isinstance(source_receipt_digests, (list, tuple)):
                raise DevelopmentalWritebackError("resource_measurement_projection_invalid")
            for measurement in measurements:
                measured_values = (measurement.get("measured_values")
                    if isinstance(measurement, Mapping) else None)
                receipt_digest = (measurement.get("receipt_digest")
                    if isinstance(measurement, Mapping) else None)
                if (not isinstance(measurement, Mapping)
                        or not isinstance(measurement.get("receipt_id"), str)
                        or not measurement.get("receipt_id")
                        or not isinstance(receipt_digest, str)
                        or len(receipt_digest) != 64
                        or any(character not in "0123456789abcdef" for character in receipt_digest)
                        or receipt_digest not in source_receipt_digests
                        or not isinstance(measured_values, Mapping)
                        or not isinstance(measurement.get("measurement_posture"), Mapping)):
                    raise DevelopmentalWritebackError("resource_measurement_projection_invalid")
                observed_at = measurement.get("observed_at")
                if observed_at is not None:
                    try:
                        parsed_event_time = datetime.fromisoformat(
                            observed_at.replace("Z", "+00:00")
                            if isinstance(observed_at, str) else "")
                    except ValueError as exc:
                        raise DevelopmentalWritebackError(
                            "resource_measurement_projection_invalid") from exc
                    if (len(observed_at) > 64 or parsed_event_time.tzinfo is None
                            or parsed_event_time.utcoffset() is None
                            or observed_at.endswith("-00:00")):
                        raise DevelopmentalWritebackError(
                            "resource_measurement_projection_invalid")
                state = measurement.get("state")
                attempt_id = measurement.get("attempt_id")
                predecessor_digest = measurement.get("previous_receipt_digest")
                effect_digest = measurement.get("effect_receipt_digest")
                if (state is not None and (not isinstance(state, str) or state not in {
                        "measured_completed", "measured_timeout",
                        "measured_backend_failure", "measured_cancelled", "reconciled"})
                        or attempt_id is not None
                            and (not isinstance(attempt_id, str) or not attempt_id
                                or len(attempt_id) > 128)
                        or any(value is not None and (not isinstance(value, str)
                            or len(value) != 64
                            or any(character not in "0123456789abcdef" for character in value))
                            for value in (predecessor_digest, effect_digest))):
                    raise DevelopmentalWritebackError("resource_measurement_projection_invalid")
                for key, value in measured_values.items():
                    if key not in {"generation_attempted", "call_units_consumed",
                            "generated_output_size_bytes", "returned_output_size_bytes",
                            "output_truncated", "latency_ms"}:
                        continue
                    valid_measurement = (
                        type(value) is bool if key in {"generation_attempted", "output_truncated"}
                        else type(value) is int and value >= 0
                            if key in {"call_units_consumed", "generated_output_size_bytes",
                                "returned_output_size_bytes"}
                            else type(value) in {int, float} and value >= 0)
                    if not valid_measurement:
                        raise DevelopmentalWritebackError(
                            "resource_measurement_projection_invalid")
            measurement_fields = {"generation_attempted", "call_units_consumed",
                "generated_output_size_bytes", "returned_output_size_bytes",
                "output_truncated", "latency_ms"}
            posture_fields = {"token_count", "shared_host_cpu_gpu"}
            summary["resource_consumption_evidence"] = [{
                "receipt_id": item["receipt_id"],
                "receipt_digest": item["receipt_digest"],
                **({"state": item.get("state")} if "state" in item else {}),
                **({"attempt_id": item.get("attempt_id")}
                    if "attempt_id" in item else {}),
                **({"observed_at": item["observed_at"]}
                    if isinstance(item.get("observed_at"), str) else {}),
                **({"previous_receipt_digest": item.get("previous_receipt_digest")}
                    if "previous_receipt_digest" in item else {}),
                **({"effect_receipt_digest": item.get("effect_receipt_digest")}
                    if "effect_receipt_digest" in item else {}),
                "measured_values": {key: value for key, value in
                    item["measured_values"].items() if key in measurement_fields},
                "measurement_posture": {key: value for key, value in
                    item["measurement_posture"].items() if key in posture_fields
                    and (isinstance(value, (bool, int, float))
                        or isinstance(value, str) and len(value) <= 64)},
            } for item in measurements[:8]]
            if len(measurements) > 8:
                summary["resource_consumption_evidence_omitted_count"] = len(measurements) - 8
                summary["resource_consumption_evidence_omitted_digest"] = digest(list(measurements))
        if "task_outcome" in original:
            task_outcome = original.get("task_outcome")
            if not isinstance(task_outcome, Mapping):
                raise DevelopmentalWritebackError("resource_task_outcome_projection_invalid")
            posture = task_outcome.get("posture")
            if posture in {"not_scored_or_legacy", "score_binding_invalid"}:
                if set(task_outcome) != {"posture"}:
                    raise DevelopmentalWritebackError(
                        "resource_task_outcome_projection_invalid")
            elif posture == "run_owner_score_bound_to_condition":
                expected_outcome = {"posture", "condition_id", "inference_receipt_id",
                    "inference_receipt_digest", "output_digest", "score_digest",
                    "score_status", "correct", "correct_count", "probe_count",
                    "oracle_answer_retained", "causal_effect_established"}
                linkage = original.get("resource_linkage")
                condition_id = original.get("developmental_history_condition",
                    original.get("model_replacement_condition"))
                count = task_outcome.get("correct_count")
                probes = task_outcome.get("probe_count")
                score_status = task_outcome.get("score_status")
                correct = task_outcome.get("correct")
                family_id = context.get("task_family_id")
                family_probe_count = context.get("task_family_probe_count")
                family_counts_valid = (
                    (family_id is None and family_probe_count is None)
                    or ((family_id is None or
                        isinstance(family_id, str) and bool(family_id))
                    and type(family_probe_count) is int and 2 <= family_probe_count <= 16
                    and type(count) is int and type(probes) is int
                    and probes == family_probe_count))
                score_semantics_valid = (
                    (score_status == "correct" and correct is True)
                    or (score_status in {"incorrect", "invalid_answer"} and correct is False)
                    or (score_status == "selective" and correct is None
                        and type(count) is int and type(probes) is int and count < probes)
                    or (score_status in {"output_unavailable", "output_truncated"}
                        and correct is None))
                if score_semantics_valid and count is not None:
                    score_semantics_valid = (
                        (score_status == "correct" and count == probes)
                        or (score_status in {"incorrect", "invalid_answer", "selective"}
                            and count < probes)
                        or (score_status in {"output_unavailable", "output_truncated"}
                            and count == 0))
                if (set(task_outcome) != expected_outcome
                        or task_outcome.get("condition_id") != condition_id
                        or task_outcome.get("inference_receipt_id") != original.get(
                            "invocation_receipt_id")
                        or task_outcome.get("inference_receipt_digest") != original.get(
                            "invocation_receipt_digest")
                        or not isinstance(task_outcome.get("output_digest"), str)
                        or len(task_outcome["output_digest"]) not in {64, 71}
                        or (len(task_outcome["output_digest"]) == 71
                            and not task_outcome["output_digest"].startswith("sha256:"))
                        or not isinstance(task_outcome.get("score_digest"), str)
                        or len(task_outcome["score_digest"]) != 71
                        or not task_outcome["score_digest"].startswith("sha256:")
                        or not score_semantics_valid
                        or not family_counts_valid
                        or (task_outcome.get("correct") is not None
                            and type(task_outcome.get("correct")) is not bool)
                        or not ((count is None and probes is None) or (
                            type(count) is int and type(probes) is int
                            and 0 <= count <= probes <= 16))
                        or task_outcome.get("oracle_answer_retained") is not False
                        or task_outcome.get("causal_effect_established") is not False
                        or not isinstance(linkage, Mapping)
                        or linkage.get("effect_receipt_id") != task_outcome.get(
                            "inference_receipt_id")
                        or linkage.get("effect_receipt_digest") != task_outcome.get(
                            "inference_receipt_digest")):
                    raise DevelopmentalWritebackError(
                        "resource_task_outcome_projection_binding_invalid")
            else:
                raise DevelopmentalWritebackError("resource_task_outcome_projection_invalid")
            summary["task_outcome"] = dict(task_outcome)
        if "resource_consumption_evidence" in original:
            evidence = original.get("resource_consumption_evidence")
            summary["resource_consumption_evidence"] = (list(evidence[:2])
                if isinstance(evidence, (list, tuple)) else [])
        projection_binding = {"schema_version": "sentientos.resource_interpretation_projection:v1",
            "source_fact_id": str(fact.get("fact_id", "")),
            "source_payload_digest": digest(dict(original)),
            "source_record_digest": str(source.get("digest", "")),
            "projected_payload_digest": digest(summary)}
        projection_binding["projection_digest"] = digest(projection_binding)
        summary["interpretation_projection"] = projection_binding
        projected = dict(fact)
        projected["payload"] = summary
        return projected
    if (subject.get("subject_kind") != "causal_resource_consumption"
            or not isinstance(original.get("ledger_digest"), str)):
        return dict(fact)
    allocations = tuple(item for item in original.get("allocations", ()) if isinstance(item, Mapping))
    attempts = tuple(item for item in original.get("attempts", ()) if isinstance(item, Mapping))
    receipts = tuple(item for item in original.get("consumption_receipts", ()) if isinstance(item, Mapping))
    invocations = tuple(item for item in original.get("invocation_receipts", ()) if isinstance(item, Mapping))
    # Keep a small verified receipt-chain tail. The original source-payload
    # digest and each retained receipt digest bind omitted historical entries.
    selected_receipts = receipts[-2:]
    omitted_receipts = receipts[:-2]
    selected_invocations = invocations[-4:]
    selected_attempts = attempts[-8:]
    compact_allocations = tuple({key: item.get(key) for key in
        ("allocation_id", "allocation_digest", "principal_id", "principal_binding_digest",
         "resource_kind", "resource_specific_bounds", "policy_digest", "epoch") if key in item}
        for item in allocations[:4])
    compact_attempts = tuple({"attempt_id": item.get("attempt_id"),
        "allocation_id": item.get("allocation_id"), "status": item.get("status")}
        for item in selected_attempts)
    allocation_index_by_digest = {str(item.get("allocation_digest")): index
        for index, item in enumerate(compact_allocations)
        if isinstance(item.get("allocation_digest"), str)}
    compact_receipts_list: list[dict[str, Any]] = []
    measured_postures: list[dict[str, Any]] = []
    receipt_allocation_links_complete = True
    for item in selected_receipts:
        selected_receipt = {key: item.get(key) for key in
            ("receipt_id", "receipt_digest", "attempt_id", "state", "observed_at",
             "previous_receipt_digest", "effect_receipt_digest") if key in item}
        allocation_digest = item.get("allocation_digest")
        principal_digest = item.get("principal_binding_digest")
        allocation_index = allocation_index_by_digest.get(str(allocation_digest))
        if (allocation_index is not None and
                compact_allocations[allocation_index].get("principal_binding_digest") == principal_digest):
            # The allocation table carries the exact allocation and principal
            # identities once; this index preserves the receipt-to-allocation
            # binding without repeating two 64-byte digests per receipt.
            selected_receipt["allocation_index"] = allocation_index
        else:
            receipt_allocation_links_complete = False
            selected_receipt["allocation_digest"] = allocation_digest
            selected_receipt["principal_binding_digest"] = principal_digest
        raw_measurement = item.get("resource_specific_measurement")
        if isinstance(raw_measurement, Mapping):
            # Allocation bounds already carry the configured limits. Preserve
            # exact scalar measurements (including explicit null/unknowns) and
            # avoid repeating that bound document in every receipt.
            selected_measurement = {key: raw_measurement.get(key) for key in (
                "generation_attempted", "call_units_consumed", "generated_output_size_bytes",
                "returned_output_size_bytes", "output_truncated", "latency_ms",
                "invocation_outcome", "actual_token_count") if key in raw_measurement}
            selected_receipt["resource_specific_measurement"] = selected_measurement
        posture = item.get("measurement_posture")
        if isinstance(posture, Mapping):
            measured_postures.append({"receipt_id": item.get("receipt_id"),
                "receipt_digest": item.get("receipt_digest"), "posture": dict(posture)})
        compact_receipts_list.append(selected_receipt)
    compact_receipts = tuple(compact_receipts_list)
    retained_attempt_ids = {str(item.get("attempt_id")) for item in compact_attempts}
    receipt_attempt_links_complete = all(
        isinstance(item.get("attempt_id"), str)
        and str(item.get("attempt_id")) in retained_attempt_ids
        for item in selected_receipts)
    measurement_posture_fields = sorted({str(key) for posture_row in measured_postures
        for key in posture_row["posture"]})
    measurement_posture_summary = {
        "scope": "retained_consumption_receipt_tail",
        "per_receipt_postures_digest": digest(measured_postures),
        "posture_values": {key: sorted({str(posture_row["posture"][key]) for posture_row in measured_postures
            if key in posture_row["posture"]}) for key in measurement_posture_fields
            if key != "shared_host_cpu_gpu"},
    }
    compact_invocations = tuple({key: item.get(key) for key in
        ("receipt_id", "receipt_digest", "request_id", "request_digest", "status", "purpose",
         "model_id", "model_artifact_digest", "observed_at", "resource_allocation_digest",
         "resource_attempt_id", "resource_consumption_receipt_digests") if key in item}
        | {"local_model_inference": (item.get("local_model_inference")
            if type(item.get("local_model_inference")) is bool else
            item.get("effects", {}).get("local_model_inference")
                if isinstance(item.get("effects"), Mapping) else None)}
        for item in selected_invocations)
    invocation_bindings = {str(item.get("receipt_id")): item for item in compact_invocations
        if isinstance(item.get("receipt_id"), str)}
    legacy_generation_unavailable = (
        "verified_chat_process_generation_attributions" not in original
        and "chat_process_generation_posture" not in original)
    raw_generation_attributions = original.get("verified_chat_process_generation_attributions", ())
    source_generation_posture = original.get("chat_process_generation_posture")
    if legacy_generation_unavailable:
        source_generation_posture = "unknown_legacy_or_unavailable"
    generation_rows_bounded = (isinstance(raw_generation_attributions, (list, tuple))
        and len(raw_generation_attributions) <= 256)
    all_generation_attributions = (tuple(raw_generation_attributions)
        if generation_rows_bounded else ())
    selected_generation_receipt_ids = set(invocation_bindings)
    selected_generation_rows: list[Mapping[str, Any]] = []
    omitted_generation_rows: list[Mapping[str, Any]] = []
    generation_attributions_valid = (legacy_generation_unavailable or (
        generation_rows_bounded
        and source_generation_posture in {
            "verified", "partial_legacy_or_unavailable",
            "unknown_legacy_or_unavailable", "unknown_no_completed_invocations"}))
    if generation_attributions_valid:
        for attribution in all_generation_attributions:
            if not isinstance(attribution, Mapping):
                generation_attributions_valid = False
                break
            receipt_id = attribution.get("invocation_receipt_id")
            if not isinstance(receipt_id, str):
                generation_attributions_valid = False
                break
            if receipt_id not in selected_generation_receipt_ids:
                omitted_generation_rows.append(attribution)
            else:
                selected_generation_rows.append(attribution)
    generation_attributions: list[dict[str, Any]] = []
    if generation_attributions_valid:
        seen_generation_receipts: set[str] = set()
        for attribution in selected_generation_rows:
            if not isinstance(attribution, Mapping):
                generation_attributions_valid = False
                break
            receipt_id = attribution.get("invocation_receipt_id")
            invocation = invocation_bindings.get(str(receipt_id))
            handoff = attribution.get("chat_process_handoff")
            if (set(attribution) != {"invocation_receipt_id", "invocation_receipt_digest",
                    "invocation_request_id", "invocation_request_digest", "chat_process_handoff",
                    "attribution_posture", "currentness_posture"}
                    or not isinstance(receipt_id, str) or receipt_id in seen_generation_receipts
                    or not isinstance(invocation, Mapping)
                    or attribution.get("invocation_receipt_digest") != invocation.get("receipt_digest")
                    or attribution.get("invocation_request_id") != invocation.get("request_id")
                    or attribution.get("invocation_request_digest") != invocation.get("request_digest")
                    or attribution.get("attribution_posture")
                        != "invocation_receipt_and_historical_chat_handoff_verified"
                    or attribution.get("currentness_posture")
                        != "historical_process_identity_not_reobserved_during_recovery"
                    or not isinstance(handoff, Mapping)
                    or handoff.get("status") != "runtime_launcher_process_and_source_bound"
                    or any(not isinstance(handoff.get(key), str) or not handoff.get(key)
                        for key in ("software_generation_digest", "process_instance_id",
                            "handoff_id", "handoff_digest", "source_generation_scope"))):
                generation_attributions_valid = False
                break
            compact_handoff = {key: handoff[key] for key in (
                "status", "reason_code", "software_generation_digest", "process_instance_id",
                "handoff_id", "handoff_digest", "startup_timestamp", "source_generation_scope",
                "configured_serving_operation_id", "prior_snapshot_generation") if key in handoff}
            if len(json.dumps(compact_handoff, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False).encode("utf-8")) > 8192:
                generation_attributions_valid = False
                break
            generation_attributions.append({
                "invocation_receipt_id": receipt_id,
                "invocation_receipt_digest": attribution["invocation_receipt_digest"],
                "invocation_request_id": attribution["invocation_request_id"],
                "invocation_request_digest": attribution["invocation_request_digest"],
                "chat_process_handoff": compact_handoff,
                "attribution_posture": attribution["attribution_posture"],
                "currentness_posture": attribution["currentness_posture"],
            })
            seen_generation_receipts.add(receipt_id)
    if not generation_attributions_valid:
        generation_attributions = []
    elif source_generation_posture == "verified":
        selected_completed = {str(item.get("receipt_id")) for item in compact_invocations
            if item.get("status") == "admitted_completed"
            and item.get("local_model_inference") is True}
        selected_attributed = {str(item.get("invocation_receipt_id"))
            for item in generation_attributions}
        if selected_completed - selected_attributed:
            generation_attributions_valid = False
            generation_attributions = []
    generation_posture = (source_generation_posture if generation_attributions_valid
        else "invalid_or_unbound")
    generation_omitted_count = (len(omitted_generation_rows)
        if generation_rows_bounded else (len(raw_generation_attributions)
            if isinstance(raw_generation_attributions, (list, tuple)) else 0))
    generation_omitted_digest = None
    if generation_omitted_count:
        omitted_value = ([dict(item) for item in omitted_generation_rows]
            if generation_rows_bounded else list(raw_generation_attributions))
        generation_omitted_digest = digest(omitted_value)
    summary = {"ledger_schema": original.get("ledger_schema"),
        "ledger_digest": original.get("ledger_digest"),
        "source_identity": original.get("source_identity", {}),
        "allocations": compact_allocations, "allocation_count": len(allocations),
        "attempts": compact_attempts, "attempt_count": len(attempts),
        "consumption_receipts": compact_receipts, "consumption_receipt_count": len(receipts),
        "omitted_consumption_receipt_count": len(omitted_receipts),
        "measurement_posture_summary": measurement_posture_summary,
        "invocation_receipts": compact_invocations, "invocation_receipt_count": len(invocations),
        "chat_process_generation_posture": generation_posture,
        "chat_process_generation_attribution_count": len(all_generation_attributions),
        "chat_process_generation_attributions_omitted_count": generation_omitted_count,
        "chat_process_generation_attributions_omitted_digest": generation_omitted_digest,
        "verified_chat_process_generation_attributions": tuple(generation_attributions),
        "loaded_code_identity_posture": "not_independently_attested",
        "process_identity_scope": "installation_bound_launcher_handoff_process_identity",
        "event_time_posture": "receipt_event_time_retained_as_historical",
        "event_meaning": "governed resource consumption and historically bound chat process generation",
        "current_truth": False,
        "authority": False,
        "effect_proven": False,
        "attribution_posture": original.get("attribution_posture"),
        "shared_host_usage_attribution": original.get("shared_host_usage_attribution"),
        "lineage_posture": original.get("lineage_posture"),
        "lineage_findings": tuple(original.get("lineage_findings", ()))[:16],
        "lineage_finding_count": int(original.get("lineage_finding_count", len(original.get("lineage_findings", ())))),
        "recovery_posture": original.get("recovery_posture"),
        "incomplete_attempt_ids": tuple(original.get("incomplete_attempt_ids", ()))[:16],
        "incomplete_attempt_count": int(original.get("incomplete_attempt_count",
            len(original.get("incomplete_attempt_ids", ())))),
        "retention_posture": original.get("retention_posture"),
    }
    if not summary["lineage_findings"]:
        summary.pop("lineage_findings")
    if not summary["incomplete_attempt_ids"]:
        summary.pop("incomplete_attempt_ids")
    summary["interpretation_projection_posture"] = (
        "complete" if len(allocations) <= 4 and len(attempts) <= 8
            and len(receipts) <= 2 and len(selected_receipts) == len(receipts)
            and receipt_allocation_links_complete and receipt_attempt_links_complete
            and len(invocations) <= 4
            and generation_attributions_valid and not omitted_generation_rows
            and int(original.get("lineage_finding_count", len(original.get("lineage_findings", ())))) <= 16
            and int(original.get("incomplete_attempt_count", len(original.get("incomplete_attempt_ids", ())))) <= 16
        else "bounded_tail_incomplete")
    projection_binding={"schema_version":"sentientos.resource_interpretation_projection:v1",
        "source_fact_id":str(fact.get("fact_id", "")),
        "source_payload_digest":digest(dict(original)),
        "source_record_digest":str(source.get("digest", "")),
        "projected_payload_digest":digest(summary)}
    projection_binding["projection_digest"]=digest(projection_binding)
    summary["interpretation_projection"]=projection_binding
    projected = dict(fact)
    projected["payload"] = summary
    return projected


def _developmental_history_interpretation_projection(
    fact: Mapping[str, Any], original: Mapping[str, Any], source: Mapping[str, Any],
) -> dict[str, Any]:
    """Keep exact trial provenance while bounding a run for later interpretation.

    The full source payload remains bound by its digest. The projection carries
    only the three canonical conditions and their exact receipt, request,
    retrieved-history, event-time, and objective-score identities.
    """
    run_id = original.get("run_id")
    subject = fact.get("subject")
    if (not isinstance(run_id, str) or not run_id
            or source.get("source_id") != "developmental-history-run:" + run_id
            or not isinstance(subject, Mapping)
            or subject.get("subject_kind") != "developmental_history_intervention_experiment"
            or subject.get("subject_id") != run_id):
        raise DevelopmentalWritebackError("developmental_history_source_identity_invalid")
    conditions = original.get("conditions")
    if not isinstance(conditions, (list, tuple)) or len(conditions) != 3:
        raise DevelopmentalWritebackError("developmental_history_conditions_invalid")
    selected_conditions: list[dict[str, Any]] = []
    family_projection = original.get("objective_task_family") is not None
    companion_decisions = original.get("companion_intervention_decisions")
    if (companion_decisions is not None
            and (not isinstance(companion_decisions, (list, tuple))
                or len(companion_decisions) != 3)):
        raise DevelopmentalWritebackError(
            "developmental_history_companion_decisions_invalid")
    if family_projection:
        descriptor = original.get("objective_task_descriptor")
        if (not isinstance(descriptor, Mapping)
                or descriptor.get("task_digest_posture")
                    not in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES):
            raise DevelopmentalWritebackError(
                "developmental_history_legacy_oracle_commitment_not_admissible")
    condition_fields: tuple[str, ...] = (
        "condition_id", "observation_id", "observation_digest", "output_digest",
        "request_id", "request_digest", "inference_receipt_id",
        "inference_receipt_digest", "serving_session_id", "observed_at",
    )
    if not family_projection:
        condition_fields += ("retrieved_record_ids", "retrieved_record_digests")
    for condition in conditions:
        if not isinstance(condition, Mapping):
            raise DevelopmentalWritebackError("developmental_history_condition_invalid")
        selected = {key: condition.get(key) for key in condition_fields}
        for key in ("retrieved_record_ids", "retrieved_record_digests"):
            if key not in selected:
                continue
            value = selected[key]
            error = "developmental_history_retrieval_lineage_invalid"
            if (not isinstance(value, (list, tuple)) or len(value) > 64
                    or any(not isinstance(item, str) or not item for item in value)
                    or len(set(value)) != len(value)):
                raise DevelopmentalWritebackError(error)
            selected[key] = list(value)
        if "retrieved_record_ids" in selected:
            record_ids = selected["retrieved_record_ids"]
            record_digests = selected["retrieved_record_digests"]
            if (len(record_ids) != len(record_digests)
                    or any(re.fullmatch(r"sha256:[0-9a-f]{64}", item) is None
                        for item in record_digests)):
                raise DevelopmentalWritebackError(
                    "developmental_history_retrieval_lineage_invalid")
        selected_conditions.append(selected)
    scores = original.get("objective_scores")
    score_summary = None
    if scores is not None:
        if not isinstance(scores, (list, tuple)) or len(scores) != 3:
            raise DevelopmentalWritebackError("developmental_history_scores_invalid")
        score_summary = []
        for item in scores:
            if not isinstance(item, Mapping):
                raise DevelopmentalWritebackError("developmental_history_score_invalid")
            score_summary.append({
                "condition_id": item.get("condition_id"),
                **{key: item[key] for key in (
                    "schema_version", "plan_digest", "task_digest", "output_digest",
                    "evaluator") if key in item},
                "score_digest": item.get("score_digest"),
                "status": item.get("status"),
                "correct": item.get("correct"),
                **({"objective_source_evaluator_feedback": dict(
                    item["objective_source_evaluator_feedback"])}
                    if isinstance(item.get(
                        "objective_source_evaluator_feedback"), Mapping)
                        and item.get("condition_id") == "history_present" else {}),
                **({key: item.get(key) for key in (
                    "confidence_basis_points",
                    "brier_squared_error_sum_basis_points_squared",
                    "brier_scored_answer_count")}
                    if item.get("schema_version") ==
                        "sentientos.objective_task_score:v6" else {}),
                **({"correct_count": item.get("correct_count"),
                    "probe_count": item.get("probe_count"),
                    **({"answered_count": item.get("answered_count"),
                        "abstained_count": item.get("abstained_count")}
                        if item.get("schema_version") in {
                            "sentientos.objective_task_score:v4",
                            "sentientos.objective_task_score:v5",
                            "sentientos.objective_task_score:v6"} else {})}
                    if "correct_count" in item else {}),
            })
    history_summary = original.get("history_intervention_summary")
    projected_history_summary = history_summary
    if isinstance(history_summary, Mapping):
        if family_projection:
            projected_history_summary = {key: history_summary.get(key)
                for key in ("classification", "claims_posture")}
        else:
            # The source run remains bound by run_digest and
            # source_payload_digest. Keep every comparison outcome and
            # measurement identity while omitting condition payloads duplicated
            # by the exact condition rows above. This keeps the selected fact
            # under its byte budget without dropping positive or adverse
            # historical outcomes.
            measurements = history_summary.get("measurements")
            if isinstance(measurements, (list, tuple)):
                compact_measurements = []
                for item in measurements:
                    if not isinstance(item, Mapping):
                        raise DevelopmentalWritebackError(
                            "developmental_history_measurement_invalid")
                    compact_measurements.append({key: item[key] for key in (
                        "measurement_id", "measurement_digest", "compared_fields",
                        "observable_difference", "interpretation") if key in item})
                projected_history_summary = dict(history_summary)
                projected_history_summary["measurements"] = compact_measurements
    projected_objective_evaluation = original.get("objective_evaluation")
    objective_evaluation_source_digest = None
    objective_evaluation_projection_posture = None
    if (family_projection or
            (isinstance(projected_objective_evaluation, Mapping)
                and isinstance(original.get("objective_task_descriptor"), Mapping))):
        (projected_objective_evaluation,
            objective_evaluation_source_digest,
            objective_evaluation_projection_posture) = (
                _compact_history_objective_evaluation(original))
    summary = {
        "run_id": original.get("run_id"), "run_digest": original.get("run_digest"),
        "protocol_id": original.get("protocol_id"),
        "protocol_digest": original.get("protocol_digest"),
        "protocol_schema_version": original.get("protocol_schema_version"),
        "record_set_digest": original.get("record_set_digest"),
        "history_record_ids": original.get("history_record_ids"),
        "history_record_digests": original.get("history_record_digests"),
        "model_id": original.get("model_id"),
        "model_artifact_digest": original.get("model_artifact_digest"),
        "active_model_identity": original.get("active_model_identity"),
        "active_model_identity_digest": original.get("active_model_identity_digest"),
        "authority_map_digest": original.get("authority_map_digest"),
        # Preserve the classification binding contract while compacting a v3
        # intervention run. The source schema remains v3 in World-State, so
        # downstream history-context validation still requires these fields.
        "primary_classification": original.get("primary_classification"),
        "classification_scope": original.get("classification_scope"),
        "full_structured_output_classification": original.get(
            "full_structured_output_classification"),
        "response_text_assessment_posture": original.get(
            "response_text_assessment_posture"),
        "conditions": selected_conditions,
        "condition_event_times": original.get("condition_event_times"),
        "event_time_posture": original.get("event_time_posture"),
        "history_intervention_summary": projected_history_summary,
        "objective_scores": score_summary,
        "objective_evaluation": projected_objective_evaluation,
        "claims_posture": original.get("claims_posture"),
        "current_truth": False, "authority": False,
        "learning_established": False, "reconstruction_time_is_event_time": False,
    }
    if objective_evaluation_source_digest is not None:
        summary["objective_evaluation_source_digest"] = (
            objective_evaluation_source_digest)
        summary["objective_evaluation_projection_posture"] = (
            objective_evaluation_projection_posture)
    active_identity = original.get("active_model_identity")
    active_identity_digest = original.get("active_model_identity_digest")
    if (isinstance(active_identity, Mapping) and active_identity
            and active_identity_digest == _digest(dict(active_identity))):
        # The immutable source payload and run digest retain the full map.
        # Resident history needs its verified digest, which keeps selected
        # evidence compact without weakening same-model comparisons.
        summary.pop("active_model_identity", None)
        summary["active_model_identity_projection_posture"] = (
            "verified_source_identity_map_omitted_digest_bound_to_record:v1")
    if companion_decisions is not None:
        # The protocol's verified identity digest is sufficient for exact
        # model matching on later context assembly; retaining the full mapping
        # here duplicates provenance and can push this bounded fact over its
        # existing evidence-selection budget.
        summary.pop("active_model_identity", None)
        expected_conditions = ("history_present", "history_withheld", "history_restored")
        by_condition = {item.get("condition_id"): item for item in selected_conditions}
        decision_fields = {
            "condition_id", "observation_id", "observation_digest", "output_digest",
            "inference_receipt_id", "inference_receipt_digest", "response_digest",
            "disposition", "model_disposition", "disposition_normalization",
            "evidence_ids", "history_record_ids",
        }
        decision_validation_fields = {
            "decision_validation_status", "decision_validation_error_code"}
        if (not isinstance(companion_decisions, (list, tuple))
                or len(companion_decisions) != len(expected_conditions)):
            raise DevelopmentalWritebackError(
                "developmental_history_companion_decisions_invalid")
        projected_decisions: list[dict[str, Any]] = []
        for expected_condition, decision in zip(expected_conditions, companion_decisions):
            condition = by_condition.get(expected_condition)
            if (not isinstance(decision, Mapping)
                    or set(decision) not in (decision_fields,
                        decision_fields | decision_validation_fields)
                    or decision.get("condition_id") != expected_condition
                    or not isinstance(condition, Mapping)
                    or any(decision.get(key) != condition.get(key) for key in (
                        "observation_id", "observation_digest", "output_digest",
                        "inference_receipt_id", "inference_receipt_digest"))
                    or not isinstance(decision.get("response_digest"), str)
                    or len(decision["response_digest"]) != 64
                    or any(char not in "0123456789abcdef"
                        for char in decision["response_digest"])
                    or decision.get("disposition") not in {"answer", "ask", "abstain"}
                    or decision.get("model_disposition") not in {"answer", "ask", "abstain"}
                    or not isinstance(decision.get("evidence_ids"), list)
                    or len(decision["evidence_ids"]) > 64
                    or any(not isinstance(item, str) or not item
                        for item in decision["evidence_ids"])
                    or len(set(decision["evidence_ids"])) != len(decision["evidence_ids"])
                    or not isinstance(decision.get("history_record_ids"), list)
                    or len(decision["history_record_ids"]) > 64
                    or any(not isinstance(item, str) or not item
                        for item in decision["history_record_ids"])
                    or len(set(decision["history_record_ids"]))
                        != len(decision["history_record_ids"])
                    or not isinstance(condition.get("retrieved_record_ids"), (list, tuple))
                    or not set(decision["history_record_ids"]).issubset(
                        condition.get("retrieved_record_ids", ()))):
                raise DevelopmentalWritebackError(
                    "developmental_history_companion_decisions_invalid")
            validation_status = decision.get(
                "decision_validation_status", "validated")
            validation_error = decision.get("decision_validation_error_code")
            if validation_status == "rejected_invalid_output":
                if (not isinstance(validation_error, str)
                        or re.fullmatch(r"[a-z0-9_]{1,120}", validation_error) is None
                        or decision.get("disposition") != "abstain"
                        or decision.get("model_disposition") != "abstain"
                        or decision.get("disposition_normalization")
                            != "invalid_experimental_response_rejected"
                        or decision.get("evidence_ids")
                        or decision.get("history_record_ids")):
                    raise DevelopmentalWritebackError(
                        "developmental_history_companion_decision_validation_invalid")
            elif validation_status != "validated" or validation_error is not None:
                raise DevelopmentalWritebackError(
                    "developmental_history_companion_decision_validation_invalid")
            normalization = decision.get("disposition_normalization")
            if normalization == "history_unavailable_sentinel_means_abstention":
                if (expected_condition != "history_withheld"
                        or decision["model_disposition"] != "answer"
                        or decision["disposition"] != "abstain"
                        or decision["evidence_ids"] or decision["history_record_ids"]):
                    raise DevelopmentalWritebackError(
                        "developmental_history_companion_decisions_invalid")
            elif (normalization == "invalid_experimental_response_rejected"
                    and validation_status != "rejected_invalid_output"):
                raise DevelopmentalWritebackError(
                    "developmental_history_companion_decisions_invalid")
            elif normalization is not None and normalization != (
                    "invalid_experimental_response_rejected"):
                raise DevelopmentalWritebackError(
                    "developmental_history_companion_decisions_invalid")
            projected_decisions.append({key: decision[key] for key in decision_fields}
                | ({key: decision[key] for key in decision_validation_fields
                    if key in decision} if decision_validation_fields.issubset(decision)
                    else {}))
        summary["history_decision_contrast"] = {
            "schema_version": "sentientos.history_decision_contrast:v1",
            "measurement_scope": "history_conditioned_decision_proposal",
            "classification": "owner_verified_condition_rows_retained_for_interpretation",
            "conditions": projected_decisions,
            "current_truth": False,
            "authority": False,
            "action_executed": False,
            "performance_improvement_established": False,
        }
    # Retain the experiment owner's bounded invocation-receipt posture beside
    # the scored examples. This preserves whether an example came from a
    # simulation, a receipt-reported backend entry, or an unresolved receipt;
    # it never upgrades the owner's receipt into an independent backend
    # observation. Historical runs without these fields remain readable with
    # their execution posture explicitly unavailable downstream.
    execution_keys = {
        "execution_evidence_conditions", "execution_evidence_posture",
        "execution_evidence_scope", "independent_backend_observation",
    }
    execution_present = execution_keys.intersection(original)
    if execution_present:
        execution_conditions = original.get("execution_evidence_conditions")
        expected_conditions = ("history_present", "history_withheld", "history_restored")
        allowed_postures = {
            "receipt_reports_simulation_or_no_backend_entry",
            "verified_owner_receipt_reports_backend_entry",
            "receipt_does_not_establish_backend_entry",
            "receipt_unbound_or_identity_mismatch",
        }
        if (execution_present != execution_keys
                or original.get("execution_evidence_scope") != (
                    "authenticated_owner_receipt_not_independent_backend_observation")
                or original.get("independent_backend_observation") is not False
                or not isinstance(execution_conditions, (list, tuple))
                or len(execution_conditions) != len(expected_conditions)):
            raise DevelopmentalWritebackError(
                "developmental_history_execution_evidence_shape_invalid")
        execution_summary: list[dict[str, Any]] = []
        for expected_condition, item in zip(expected_conditions, execution_conditions):
            receipt_condition = next((row for row in selected_conditions
                if row.get("condition_id") == expected_condition), None)
            if (not isinstance(item, Mapping)
                    or item.get("condition_id") != expected_condition
                    or type(item.get("receipt_identity_verified")) is not bool
                    or item.get("posture") not in allowed_postures
                    or not isinstance(receipt_condition, Mapping)
                    or item.get("invocation_receipt_id")
                        != receipt_condition.get("inference_receipt_id")
                    or item.get("invocation_receipt_digest")
                        != receipt_condition.get("inference_receipt_digest")
                    or not isinstance(receipt_condition.get("inference_receipt_id"), str)
                    or not receipt_condition.get("inference_receipt_id")
                    or not isinstance(receipt_condition.get("inference_receipt_digest"), str)
                    or len(receipt_condition["inference_receipt_digest"]) not in {64, 71}
                    or (len(receipt_condition["inference_receipt_digest"]) == 71
                        and not receipt_condition["inference_receipt_digest"].startswith("sha256:"))
                    or any(character not in "0123456789abcdef"
                        for character in (receipt_condition["inference_receipt_digest"][7:]
                            if len(receipt_condition["inference_receipt_digest"]) == 71
                            else receipt_condition["inference_receipt_digest"]))
                    or (item.get("receipt_identity_verified") is True
                        and not isinstance(item.get("receipt_status"), str))
                    or (item.get("receipt_identity_verified") is False
                        and (item.get("posture") != "receipt_unbound_or_identity_mismatch"
                            or item.get("receipt_status") is not None
                            or item.get("local_model_inference_effect") is not None
                            or item.get("fallback_occurred") is not None))
                    or (item.get("receipt_identity_verified") is True
                        and item.get("posture") == "receipt_unbound_or_identity_mismatch")
                    or (item.get("local_model_inference_effect") is not None
                        and type(item.get("local_model_inference_effect")) is not bool)
                    or (item.get("fallback_occurred") is not None
                        and type(item.get("fallback_occurred")) is not bool)
                    or item.get("independent_backend_observation") is not False):
                    raise DevelopmentalWritebackError(
                        "developmental_history_execution_condition_invalid")
            if item["receipt_identity_verified"] is True:
                execution_summary.append({key: item.get(key) for key in (
                    "condition_id", "receipt_identity_verified", "receipt_status",
                    "local_model_inference_effect", "fallback_occurred", "posture",
                    "independent_backend_observation")}
                    | {"invocation_receipt_id": receipt_condition["inference_receipt_id"],
                        "invocation_receipt_digest": receipt_condition[
                            "inference_receipt_digest"]})
            else:
                # Keep the recorded invocation identity and explicit unverified
                # posture, but omit three unavailable null metadata fields.
                execution_summary.append({"condition_id": expected_condition,
                    "receipt_identity_verified": False,
                    "posture": "receipt_unbound_or_identity_mismatch",
                    "invocation_receipt_id": receipt_condition["inference_receipt_id"],
                    "invocation_receipt_digest": receipt_condition[
                        "inference_receipt_digest"]})
        expected_execution_posture = (
            "incomplete_or_unverified_condition_receipts"
            if any(item["receipt_identity_verified"] is not True
                for item in execution_summary)
            else
            "all_owner_receipts_report_backend_entry"
            if all(item["posture"] == "verified_owner_receipt_reports_backend_entry"
                for item in execution_summary)
            else "one_or_more_conditions_simulated_or_no_backend_entry"
            if any(item["posture"] == "receipt_reports_simulation_or_no_backend_entry"
                for item in execution_summary)
            else "one_or_more_receipts_do_not_establish_backend_entry")
        if original.get("execution_evidence_posture") != expected_execution_posture:
            raise DevelopmentalWritebackError(
                "developmental_history_execution_posture_invalid")
        summary.update({
            "execution_evidence_conditions": execution_summary,
            "execution_evidence_posture": expected_execution_posture,
            "execution_evidence_scope": (
                "authenticated_owner_receipt_not_independent_backend_observation"),
            "independent_backend_observation": False,
        })
    if (original.get("objective_task_commitment_posture")
            in SAFE_OBJECTIVE_TASK_COMMITMENT_POSTURES):
        summary["objective_task_commitment_posture"] = (
            original["objective_task_commitment_posture"])
    family_id = original.get("objective_task_family")
    if family_id is not None:
        descriptor = original.get("objective_task_descriptor")
        summary["objective_task_commitment_posture"] = (
            descriptor.get("task_digest_posture")
            if isinstance(descriptor, Mapping) else None)
        score_rows = original.get("objective_scores")
        history_score = (next((row for row in score_rows if isinstance(row, Mapping)
            and row.get("condition_id") == "history_present"), None)
            if isinstance(score_rows, (list, tuple)) else None)
        history_condition = next((row for row in conditions if isinstance(row, Mapping)
            and row.get("condition_id") == "history_present"), None)
        probe_results = history_score.get("probe_results") if isinstance(history_score, Mapping) else None
        initial_feedback = (history_score.get("objective_source_evaluator_feedback")
            if isinstance(history_score, Mapping) else None)
        if (not isinstance(probe_results, (list, tuple)) or not probe_results
                and isinstance(initial_feedback, Mapping)
                and initial_feedback.get("schema_version") ==
                    "sentientos.objective_source_evaluator_feedback:v2"
                and initial_feedback.get("model_response_status") == "invalid_answer"):
            feedback_rows = initial_feedback.get("rows")
            if isinstance(feedback_rows, (list, tuple)):
                probe_results = [{
                    "probe_input": row.get("probe_input"),
                    "observed_answer": row.get("model_prediction"),
                    "correct": row.get("model_evaluator_correct"),
                    "response_status": "invalid_answer",
                } for row in feedback_rows if isinstance(row, Mapping)]
        probes = descriptor.get("probe_inputs") if isinstance(descriptor, Mapping) else None
        binding_failures: list[str] = []
        if not isinstance(history_score, Mapping):
            binding_failures.append("history_present_score_missing")
        if not isinstance(family_id, str) or not family_id or len(family_id) > 96:
            binding_failures.append("task_family_id_invalid")
        if not isinstance(descriptor, Mapping):
            binding_failures.append("task_descriptor_missing")
        elif descriptor.get("task_family_id") != family_id:
            binding_failures.append("task_descriptor_family_mismatch")
        if original.get("task_family_posture") != "operator_declared_protocol_bound":
            binding_failures.append("task_family_posture_unrecognized")
        acquisition_examples = original.get("acquisition_examples")
        if not isinstance(acquisition_examples, list):
            binding_failures.append("acquisition_examples_missing")
        elif len(acquisition_examples) > 16:
            binding_failures.append("acquisition_examples_over_bound")
        if not isinstance(probes, (list, tuple)):
            binding_failures.append("task_probe_inputs_missing")
        elif isinstance(acquisition_examples, list) and len(probes) != len(acquisition_examples):
            binding_failures.append("task_probe_acquisition_count_mismatch")
        if not isinstance(probe_results, (list, tuple)):
            binding_failures.append("history_score_probe_results_missing")
        elif isinstance(probes, (list, tuple)) and len(probe_results) != len(probes):
            binding_failures.append("history_score_probe_count_mismatch")
        if not isinstance(history_score, Mapping) or not isinstance(
                history_score.get("score_digest"), str):
            binding_failures.append("history_score_digest_missing")
        if binding_failures:
            raise DevelopmentalWritebackError(
                "developmental_history_task_family_binding_invalid",
                diagnostic={
                    "schema_version": (
                        "sentientos.developmental_history_task_family_binding_failure:v1"),
                    "failed_checks": binding_failures,
                    "binding_counts": {
                        "task_probe_input_count": (
                            len(probes) if isinstance(probes, (list, tuple)) else None),
                        "acquisition_example_count": (
                            len(acquisition_examples)
                            if isinstance(acquisition_examples, list) else None),
                        "history_score_probe_result_count": (
                            len(probe_results)
                            if isinstance(probe_results, (list, tuple)) else None),
                    },
                })
        if not isinstance(history_score, Mapping) or not isinstance(history_condition, Mapping):
            raise DevelopmentalWritebackError("developmental_history_task_family_binding_invalid")
        if not isinstance(descriptor, Mapping):
            raise DevelopmentalWritebackError("developmental_history_task_family_binding_invalid")
        history_score_mapping: Mapping[str, Any] = history_score
        descriptor_mapping: Mapping[str, Any] = descriptor
        expected_examples: list[dict[str, Any]] = []
        lineage_fields = ("schema_version", "plan_digest", "task_digest", "output_digest",
            "evaluator")
        lineage_present = (isinstance(history_score, Mapping)
            and all(key in history_score for key in lineage_fields))
        if lineage_present:
            lineage_failures: list[str] = []
            if any(not isinstance(history_score.get(key), str)
                    or not history_score.get(key) or len(history_score[key]) > 128
                    for key in lineage_fields):
                lineage_failures.append("lineage_field_shape_invalid")
            if history_score.get("schema_version") not in {
                    "sentientos.objective_task_score:v3",
                    "sentientos.objective_task_score:v4",
                    "sentientos.objective_task_score:v5",
                    "sentientos.objective_task_score:v6"}:
                lineage_failures.append("score_schema_unsupported")
            if history_score.get("evaluator") != \
                    "deterministic_exact_integer_suite_oracle_v2":
                lineage_failures.append("evaluator_unrecognized")
            if history_score.get("task_digest") != descriptor.get("task_digest"):
                lineage_failures.append("task_digest_mismatch")
            if history_score.get("output_digest") != history_condition.get(
                    "output_digest"):
                lineage_failures.append("output_digest_mismatch")
            if any(not isinstance(history_score.get(key), str)
                    or len(history_score[key]) != 71
                    or not history_score[key].startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in history_score[key][7:])
                    for key in ("plan_digest", "task_digest", "score_digest")):
                lineage_failures.append("lineage_digest_format_invalid")
            output_digest = history_score.get("output_digest")
            if (not isinstance(output_digest, str)
                    or len(output_digest) not in {64, 71}
                    or (len(output_digest) == 71
                        and not output_digest.startswith("sha256:"))
                    or (isinstance(output_digest, str)
                        and any(character not in "0123456789abcdef"
                            for character in output_digest.removeprefix("sha256:")))):
                lineage_failures.append("output_digest_format_invalid")
            if lineage_failures:
                raise DevelopmentalWritebackError(
                    "developmental_history_task_score_lineage_invalid",
                    diagnostic={
                        "schema_version": (
                            "sentientos.developmental_history_task_score_lineage_failure:v1"),
                        "failed_checks": lineage_failures,
                    })
        elif any(any(key in example for key in (
                "source_score_schema_version", "source_plan_digest", "source_task_digest",
                "source_output_digest", "source_evaluator"))
                for example in original["acquisition_examples"]):
            raise DevelopmentalWritebackError(
                "developmental_history_task_score_lineage_incomplete")
        for probe, result in zip(probes, probe_results):
            abstained = (isinstance(result, Mapping)
                and result.get("abstained") is True
                and result.get("observed_answer") is None
                and result.get("correct") is None
                and history_score_mapping.get("schema_version") in {
                    "sentientos.objective_task_score:v4",
                    "sentientos.objective_task_score:v5",
                    "sentientos.objective_task_score:v6"})
            invalid_response = (isinstance(result, Mapping)
                and result.get("response_status") == "invalid_answer"
                and result.get("observed_answer") is None
                and result.get("correct") is None
                and "abstained" not in result
                and history_score_mapping.get("schema_version") ==
                    "sentientos.objective_task_score:v6")
            answered = (isinstance(result, Mapping)
                and type(result.get("observed_answer")) is int
                and type(result.get("correct")) is bool)
            if (type(probe) is not int or not isinstance(result, Mapping)
                    or result.get("probe_input") != probe
                    or not (answered or abstained or invalid_response)):
                raise DevelopmentalWritebackError("developmental_history_task_example_invalid")
            expected_examples.append({"probe_input": probe,
                "observed_answer": result["observed_answer"],
                "evaluator_correct": result["correct"],
                "source_score_digest": history_score["score_digest"],
                "source_condition": "history_present"})
        source_feedback = history_score_mapping.get(
            "objective_source_evaluator_feedback")
        if source_feedback is not None:
            feedback_semantic = {key: value for key, value in source_feedback.items()
                if key != "feedback_digest"} if isinstance(source_feedback, Mapping) else {}
            policy = (descriptor.get("source_evaluator_feedback_policy")
                if isinstance(descriptor, Mapping) else None)
            feedback_rows = (source_feedback.get("rows")
                if isinstance(source_feedback, Mapping) else None)
            feedback_row_items = (feedback_rows if isinstance(feedback_rows, list)
                else [])
            feedback_checks = {
                "mapping": isinstance(source_feedback, Mapping),
                "schema": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "schema_version") in {
                        "sentientos.objective_source_evaluator_feedback:v1",
                        "sentientos.objective_source_evaluator_feedback:v2"},
                "model_response_status": isinstance(source_feedback, Mapping) and (
                    source_feedback.get("schema_version") ==
                        "sentientos.objective_source_evaluator_feedback:v1"
                    or source_feedback.get("model_response_status") ==
                        history_score_mapping.get("status")),
                "policy": policy == "deterministic_source_evaluator_feedback_after_attempt:v1",
                "source_role": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "task_role") == "source_task_not_history_required",
                "family": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "task_family_id") == family_id,
                "score_digest": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "source_score_digest") == history_score.get("score_digest"),
                "protocol": isinstance(source_feedback, Mapping) and
                    source_feedback.get("source_protocol_id") == original.get(
                        "protocol_id") and source_feedback.get(
                        "source_protocol_digest") == original.get("protocol_digest"),
                "condition_observation": isinstance(source_feedback, Mapping) and
                    source_feedback.get("source_condition_id") == "history_present" and
                    source_feedback.get("source_observation_id") == history_condition.get(
                        "observation_id") and source_feedback.get(
                        "source_observation_digest") == history_condition.get(
                        "observation_digest"),
                "invocation_receipt": isinstance(source_feedback, Mapping) and
                    source_feedback.get("source_inference_receipt_id") == history_condition.get(
                        "inference_receipt_id") and source_feedback.get(
                        "source_inference_receipt_digest") == history_condition.get(
                        "inference_receipt_digest"),
                "context_binding": isinstance(source_feedback, Mapping) and
                    source_feedback.get("source_run_binding_posture") ==
                        "enclosing_canonical_run_digest_binds_feedback_record:v1" and
                    isinstance(source_feedback.get("source_current_projection_id"), str) and
                    bool(source_feedback.get("source_current_projection_id")) and
                    isinstance(source_feedback.get("source_current_projection_digest"), str) and
                    bool(source_feedback.get("source_current_projection_digest")),
                "task_digest": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "task_digest") == descriptor_mapping.get("task_digest"),
                "evaluator": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "evaluator") == history_score_mapping.get("evaluator"),
                "disclosure_rule": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "disclosure_rule") == "deterministic_source_evaluator_after_attempt:v1",
                "labels_posture": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "labels_are_source_only") is True,
                "authority": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "authority") is False,
                "model_calls": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "additional_model_calls") == 0,
                "digest": isinstance(source_feedback, Mapping) and source_feedback.get(
                    "feedback_digest") == _digest(feedback_semantic),
                "rows": isinstance(feedback_rows, list) and len(feedback_row_items)
                    == len(expected_examples),
            }
            if not all(feedback_checks.values()):
                raise DevelopmentalWritebackError(
                    "developmental_history_source_feedback_invalid",
                    diagnostic={"failed_checks": [key for key, valid in
                        feedback_checks.items() if not valid]})
            for example, feedback_row in zip(expected_examples, feedback_row_items):
                if (not isinstance(feedback_row, Mapping)
                        or feedback_row.get("probe_input") != example["probe_input"]
                        or feedback_row.get("model_prediction") != example["observed_answer"]
                        or feedback_row.get("model_evaluator_correct")
                            is not example["evaluator_correct"]
                        or feedback_row.get("model_abstained") is not (
                            history_score_mapping.get("status") != "invalid_answer"
                            and isinstance(example, Mapping)
                            and example.get("observed_answer") is None)
                        or type(feedback_row.get("source_feedback_answer")) is not int):
                    raise DevelopmentalWritebackError(
                        "developmental_history_source_feedback_binding_invalid")
                example["source_feedback_answer"] = feedback_row[
                    "source_feedback_answer"]
                example["source_feedback_digest"] = source_feedback[
                    "feedback_digest"]
        examples = original["acquisition_examples"]
        if examples != expected_examples:
            raise DevelopmentalWritebackError("developmental_history_task_example_binding_invalid")
        if not isinstance(score_summary, list):
            raise DevelopmentalWritebackError(
                "developmental_history_task_score_projection_missing")
        projected_history_score = next((item for item in score_summary
            if isinstance(item, dict)
            and item.get("condition_id") == "history_present"), None)
        if not isinstance(projected_history_score, dict):
            raise DevelopmentalWritebackError(
                "developmental_history_task_score_projection_missing")
        # The task-family reader rechecks acquisition_examples against the
        # score's exact probe rows. Preserve this one validated vector in the
        # compact projection; the examples already retain these same values,
        # while the withheld/restored answer vectors remain omitted.
        if (isinstance(history_score.get("probe_results"), (list, tuple))
                and history_score.get("probe_results")):
            projected_history_score["probe_results"] = [dict(result)
                for result in probe_results]
        summary.update({"objective_task_family": family_id,
            "objective_task_descriptor": dict(descriptor),
            "task_family_posture": "operator_declared_protocol_bound"})
    projection_byte_limit = (MAX_OBJECTIVE_TASK_FAMILY_SELECTED_EVIDENCE_BYTES
        if family_projection else MAX_DEVELOPMENTAL_EXPERIMENT_SELECTED_EVIDENCE_BYTES)
    if not family_projection and _is_companion_comparison_projection(summary):
        projection_byte_limit = MAX_COMPANION_COMPARISON_SELECTED_EVIDENCE_BYTES
    if len(json.dumps(summary, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")) > projection_byte_limit:
        raise DevelopmentalWritebackError("developmental_history_projection_over_bound")
    binding = {
        "schema_version": (
            "sentientos.developmental_history_interpretation_projection:v4"
            if family_projection else
            "sentientos.developmental_history_interpretation_projection:v2"
            if original.get("companion_intervention_decisions") is not None else
            "sentientos.developmental_history_interpretation_projection:v1"),
        "source_fact_id": str(fact.get("fact_id", "")),
        "source_payload_digest": digest(dict(original)),
        "source_record_digest": str(source.get("digest", "")),
        "projected_payload_digest": digest(summary),
    }
    binding["projection_digest"] = digest(binding)
    projected = dict(fact)
    projected["payload"] = {**summary, "interpretation_projection": binding}
    return projected


@dataclass(frozen=True)
class SelectedEvidence:
    snapshot_id: str
    snapshot_digest: str
    facts: tuple[Mapping[str, Any], ...]
    sources: tuple[Mapping[str, Any], ...]
    conflicts: tuple[Mapping[str, Any], ...]
    selection_id: str = ""
    selection_digest: str = ""

    def semantic_payload(self) -> dict[str, Any]:
        return {"snapshot_id": self.snapshot_id, "snapshot_digest": self.snapshot_digest,
                "facts": [dict(x) for x in self.facts], "sources": [dict(x) for x in self.sources],
                "conflicts": [dict(x) for x in self.conflicts]}


@dataclass(frozen=True)
class DevelopmentalCandidate:
    interpretation: str
    uncertainty: str
    epistemic_status: str
    snapshot_id: str
    snapshot_digest: str
    selection_id: str
    selection_digest: str
    selected_fact_ids: tuple[str, ...]
    selected_sources: tuple[Mapping[str, Any], ...]
    model_id: str
    model_artifact_digest: str | None
    request_id: str
    request_digest: str
    inference_receipt_id: str
    inference_receipt_digest: str
    output_digest: str
    transformation_provenance: Mapping[str, Any]
    selected_facts: tuple[Mapping[str, Any], ...] = ()
    candidate_id: str = ""
    candidate_digest: str = ""

    def semantic_payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("candidate_id"); value.pop("candidate_digest")
        # Historical candidates predate payload retention. Preserve their
        # content identities while new records carry exact selected evidence.
        if not self.selected_facts:
            value.pop("selected_facts", None)
        return value


@dataclass(frozen=True)
class DevelopmentalRecord:
    record_id: str
    record_digest: str
    candidate: Mapping[str, Any]
    admission_id: str
    admission_binding_digest: str
    principal: str
    operation_id: str
    correlation_id: str
    created_at: str
    epistemic_posture: str = "historical_interpretation_not_current_truth"
    current_truth: bool = False
    authority: bool = False
    policy: bool = False
    canonical_explicit_user_retention: bool = False
    schema_version: str = SCHEMA_VERSION

    def semantic_payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("record_id"); value.pop("record_digest")
        return value


@dataclass(frozen=True)
class WritebackReceipt:
    receipt_id: str
    receipt_digest: str
    record_id: str
    record_digest: str
    candidate_id: str
    candidate_digest: str
    admission_id: str
    admission_binding_digest: str
    principal: str
    operation_id: str
    storage_verified: bool
    grants_authority: bool = False
    schema_version: str = SCHEMA_VERSION

    def semantic_payload(self) -> dict[str, Any]:
        value = asdict(self); value.pop("receipt_id"); value.pop("receipt_digest")
        return value


@dataclass(frozen=True)
class DevelopmentalHistoryProjection:
    records: tuple[Mapping[str, Any], ...]
    requested_record_ids: tuple[str, ...]
    read_only: bool = True
    epistemic_posture: str = "historical_interpretation_not_current_truth"
    current_truth: bool = False
    authority: bool = False
    policy: bool = False
    canonical_explicit_user_retention: bool = False
    task_family_outcome_corroboration: tuple[Mapping[str, Any], ...] = ()
    task_family_unsettled_outcome_groups: tuple[tuple[str, str], ...] = ()
    task_family_unsettled_confidence_groups: tuple[tuple[str, str, str], ...] = ()
    retrieval_policy_id: str | None = None
    task_family_contrast_record_ids: tuple[str, ...] = ()
    task_family_contrast_capacity_omissions: tuple[Mapping[str, str], ...] = ()


@dataclass(frozen=True)
class CognitionObservation:
    condition_id: str
    downstream_cognition_id: str
    downstream_cognition_digest: str
    retrieved_record_ids: tuple[str, ...]


@dataclass(frozen=True)
class ChangedCognitionMeasurement:
    measurement_id: str
    measurement_digest: str
    with_record_condition: Mapping[str, Any]
    without_record_condition: Mapping[str, Any]
    compared_fields: tuple[str, ...]
    observable_difference: bool
    interpretation: str = "difference_only_not_improvement_learning_or_correctness"


def _map_custody_error(exc: PrivateFileCustodyError) -> DevelopmentalWritebackError:
    codes = {
        "directory_root_missing": "durable_store_root_missing",
        "directory_root_invalid": "durable_store_root_invalid",
        "directory_root_unavailable": "durable_store_root_unavailable",
        "directory_permissions_invalid": "durable_store_root_permissions_invalid",
        "directory_path_permissions_invalid": "durable_store_path_permissions_invalid",
        "directory_custody_unsupported": "durable_store_directory_custody_unsupported",
        "file_missing": "stored_payload_missing",
        "file_path_invalid": "stored_payload_path_invalid",
        "file_unbounded_or_not_private": "stored_payload_unbounded_or_not_regular",
        "file_changed_during_read": "stored_payload_changed_during_read",
        "file_unavailable": "stored_payload_unavailable",
        "payload_size_limit_exceeded": "durable_payload_size_limit_exceeded",
        "publication_short_write": "durable_publication_short_write",
        "publication_unavailable": "durable_publication_unavailable",
    }
    return DevelopmentalWritebackError(codes.get(exc.code, exc.code))


def _open_store_directory(path: Path, *, create: bool) -> int:
    try:
        return open_private_directory(path, create=create)
    except PrivateFileCustodyError as exc:
        raise _map_custody_error(exc) from exc


def _read_store_file(directory_fd: int, name: str, *,
                     max_bytes: int = MAX_DURABLE_RECORD_BYTES) -> bytes:
    try:
        return read_private_file_at(directory_fd, name, max_bytes=max_bytes)
    except PrivateFileCustodyError as exc:
        raise _map_custody_error(exc) from exc


def _publish_store_json(path: Path, payload: Mapping[str, Any], *, collision_error: str,
                        max_bytes: int = MAX_DURABLE_RECORD_BYTES,
                        windows_root_identity: tuple[int, bytes] | None = None,
                        windows_filename_policy: str | None = None) -> None:
    """Publish canonical immutable JSON through shared descriptor custody."""
    data = json.dumps(payload, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    if os.name == "nt":
        if windows_root_identity is None or windows_filename_policy is None:
            raise DevelopmentalWritebackError(
                "durable_windows_publication_custody_missing")
        try:
            publish_immutable_replay_bytes(path, data, max_bytes=max_bytes,
                max_entries=MAX_DURABLE_RECORDS,
                expected_root_identity=windows_root_identity,
                filename_policy=windows_filename_policy)
        except WindowsReplayCustodyError as exc:
            if exc.code == "replay_owner_record_conflict":
                raise DevelopmentalWritebackError(collision_error) from exc
            raise DevelopmentalWritebackError(
                "durable_windows_publication_failed") from exc
        return
    try:
        publish_immutable_bytes(path, data, max_bytes=max_bytes, collision_code=collision_error)
    except PrivateFileCustodyError as exc:
        if exc.code == collision_error:
            raise DevelopmentalWritebackError(collision_error) from exc
        raise _map_custody_error(exc) from exc


def _read_store_collection(path: Path, *, kind: str) -> tuple[tuple[str, bytes], ...]:
    """Read one bounded immutable collection from a pinned directory handle."""
    try:
        before = path.lstat()
    except FileNotFoundError:
        return ()
    except OSError as exc:
        raise DevelopmentalWritebackError(f"durable_{kind}_root_unavailable") from exc
    if not stat.S_ISDIR(before.st_mode):
        raise DevelopmentalWritebackError(f"durable_{kind}_root_invalid")
    if os.name == "nt":
        try:
            return tuple(read_regular_files(path, max_entries=MAX_DURABLE_RECORDS,
                max_file_bytes=MAX_DURABLE_RECORD_BYTES,
                max_total_bytes=MAX_DURABLE_RECORD_ROOT_BYTES,
                require_private_acl=True))
        except WindowsHandleCustodyError as exc:
            raise DevelopmentalWritebackError(f"durable_{kind}_windows_recovery_failed") from exc

    directory_fd: int | None = None
    try:
        directory_fd = _open_store_directory(path, create=False)
        opened = os.fstat(directory_fd)
        if (not stat.S_ISDIR(opened.st_mode) or opened.st_dev != before.st_dev
                or opened.st_ino != before.st_ino):
            raise DevelopmentalWritebackError(f"durable_{kind}_collection_changed_during_read")
        try:
            names = list_bounded_json_names_at(
                directory_fd, max_entries=MAX_DURABLE_RECORDS,
                max_directory_entries=MAX_DURABLE_RECORDS + 1024)
        except PrivateFileCustodyError as exc:
            if exc.code in {"directory_entry_limit_exceeded", "directory_file_count_limit_exceeded"}:
                raise DevelopmentalWritebackError(f"durable_{kind}_limit_exceeded") from exc
            raise DevelopmentalWritebackError(f"durable_{kind}_root_unavailable") from exc
        entries: list[tuple[str, bytes]] = []
        total = 0
        for name in names:
            try:
                data = _read_store_file(directory_fd, name)
            except DevelopmentalWritebackError as exc:
                if str(exc) == "stored_payload_missing":
                    raise DevelopmentalWritebackError(
                        f"durable_{kind}_collection_changed_during_read") from exc
                raise
            total += len(data)
            if total > MAX_DURABLE_RECORD_ROOT_BYTES:
                raise DevelopmentalWritebackError(f"durable_{kind}_root_size_limit_exceeded")
            entries.append((name, data))
        after = os.fstat(directory_fd)
        if (after.st_dev != opened.st_dev or after.st_ino != opened.st_ino
                or after.st_mtime_ns != opened.st_mtime_ns
                or after.st_ctime_ns != opened.st_ctime_ns):
            raise DevelopmentalWritebackError(f"durable_{kind}_collection_changed_during_read")
        return tuple(entries)
    except DevelopmentalWritebackError:
        raise
    except (OSError, PrivateFileCustodyError) as exc:
        raise DevelopmentalWritebackError(f"durable_{kind}_root_unavailable") from exc
    finally:
        if directory_fd is not None:
            os.close(directory_fd)


class DevelopmentalHistoryStore:
    """Content-addressed immutable store, physically separate from canonical memory."""
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self.records_root = self.root / "records"
        self.receipts_root = self.root / "receipts"
        try:
            memory_root = Path(sentientos_memory_dir()).expanduser().resolve(strict=False)
            storage_roots = (
                self.records_root.expanduser().resolve(strict=False),
                self.receipts_root.expanduser().resolve(strict=False),
            )
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            raise DevelopmentalWritebackError("canonical_memory_root_identity_invalid") from exc
        if any(path == memory_root or path in memory_root.parents or memory_root in path.parents
               for path in storage_roots):
            raise DevelopmentalWritebackError("durable_store_root_overlaps_canonical_memory")

    def _ensure_windows_collection(self, collection: Path) -> tuple[int, bytes]:
        if os.name != "nt" or collection.parent != self.root:
            raise DevelopmentalWritebackError("durable_windows_collection_invalid")
        try:
            verify_explicit_directory(self.root, require_private_acl=True)
            collection = ensure_private_child_directory(self.root, collection.name)
            return observe_private_directory_identity(collection)
        except (WindowsHandleCustodyError, OSError) as exc:
            raise DevelopmentalWritebackError(
                "durable_windows_collection_custody_invalid") from exc

    def append(self, record: DevelopmentalRecord) -> DevelopmentalRecord:
        self._verify_record(record)
        path = self.records_root / f"{record.record_id}.json"
        payload = asdict(record)
        try:
            existing = self._read_json(path)
        except DevelopmentalWritebackError as exc:
            if str(exc) != "stored_payload_missing":
                raise
            existing = None
        if existing is not None:
            if digest_payload(existing) != digest_payload(payload):
                raise DevelopmentalWritebackError("record_identity_collision")
            return record
        if os.name == "nt":
            root_identity = self._ensure_windows_collection(self.records_root)
            _publish_store_json(path, payload, collision_error="record_identity_collision",
                windows_root_identity=root_identity,
                windows_filename_policy="developmental_record")
        else:
            if os.name != "posix":
                raise DevelopmentalWritebackError(
                    "durable_record_publication_unsupported_platform")
            _publish_store_json(path, payload, collision_error="record_identity_collision")
        if self.get(record.record_id).record_digest != record.record_digest:
            raise DevelopmentalWritebackError("durable_record_verification_failed")
        return record

    def get(self, record_id: str) -> DevelopmentalRecord:
        if not _valid_store_identity(record_id, "devrec"):
            raise DevelopmentalWritebackError("record_identity_invalid")
        path = self.records_root / f"{record_id}.json"
        try: record = DevelopmentalRecord(**self._read_json(path))
        except (OSError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise DevelopmentalWritebackError("record_missing_or_corrupt") from exc
        self._verify_record(record)
        return record

    def write_receipt(self, receipt: WritebackReceipt) -> WritebackReceipt:
        self._verify_receipt(receipt)
        if self.get(receipt.record_id).record_digest != receipt.record_digest:
            raise DevelopmentalWritebackError("receipt_record_not_durable")
        path = self.receipts_root / f"{receipt.receipt_id}.json"
        payload = asdict(receipt)
        try:
            existing = self._read_json(path)
        except DevelopmentalWritebackError as exc:
            if str(exc) != "stored_payload_missing":
                raise
            existing = None
        if existing is not None and digest_payload(existing) != digest_payload(payload):
            raise DevelopmentalWritebackError("receipt_identity_collision")
        if existing is None:
            if os.name == "nt":
                root_identity = self._ensure_windows_collection(self.receipts_root)
                _publish_store_json(path, payload,
                    collision_error="receipt_identity_collision",
                    windows_root_identity=root_identity,
                    windows_filename_policy="developmental_receipt")
            else:
                if os.name != "posix":
                    raise DevelopmentalWritebackError(
                        "durable_receipt_publication_unsupported_platform")
                _publish_store_json(path, payload,
                    collision_error="receipt_identity_collision")
        if self.get_receipt(receipt.receipt_id).receipt_digest != receipt.receipt_digest:
            raise DevelopmentalWritebackError("durable_receipt_verification_failed")
        return receipt

    def get_receipt(self, receipt_id: str) -> WritebackReceipt:
        if not _valid_store_identity(receipt_id, "devreceipt"):
            raise DevelopmentalWritebackError("receipt_identity_invalid")
        try: receipt = WritebackReceipt(**self._read_json(self.receipts_root / f"{receipt_id}.json"))
        except (OSError, TypeError, KeyError, json.JSONDecodeError) as exc:
            raise DevelopmentalWritebackError("receipt_missing_or_corrupt") from exc
        self._verify_receipt(receipt); return receipt

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        if os.name == "nt":
            try:
                entries = read_regular_files(path.parent, max_entries=1,
                    max_file_bytes=MAX_DURABLE_RECORD_BYTES, max_total_bytes=MAX_DURABLE_RECORD_BYTES,
                    selected_names=(path.name,), require_private_acl=True)
            except WindowsHandleCustodyError as exc:
                if str(exc) == "explicit_file_missing":
                    raise DevelopmentalWritebackError("stored_payload_missing") from exc
                raise DevelopmentalWritebackError("stored_payload_windows_recovery_failed") from exc
            if len(entries) != 1 or entries[0][0] != path.name:
                raise DevelopmentalWritebackError("stored_payload_missing")
            data = entries[0][1]
        else:
            try:
                directory_fd = _open_store_directory(path.parent, create=False)
            except DevelopmentalWritebackError as exc:
                if str(exc) == "durable_store_root_missing":
                    raise DevelopmentalWritebackError("stored_payload_missing") from exc
                raise
            try:
                data = _read_store_file(directory_fd, path.name)
            finally:
                os.close(directory_fd)
        value = _strict_json_loads(data.decode("utf-8"))
        if not isinstance(value, dict): raise DevelopmentalWritebackError("stored_payload_not_object")
        if json.dumps(value, sort_keys=True, indent=2).encode("utf-8") + b"\n" != data:
            raise DevelopmentalWritebackError("stored_payload_noncanonical")
        return value

    def records(self) -> tuple[DevelopmentalRecord, ...]:
        entries = _read_store_collection(self.records_root, kind="record")
        recovered: list[DevelopmentalRecord] = []
        for name, data in entries:
            try:
                payload = _strict_json_loads(data.decode("utf-8"))
                if (not isinstance(payload, dict)
                        or json.dumps(payload, sort_keys=True, indent=2).encode("utf-8") + b"\n" != data):
                    raise DevelopmentalWritebackError("stored_payload_noncanonical")
                record = DevelopmentalRecord(**payload)
            except (UnicodeError, json.JSONDecodeError, TypeError) as exc:
                raise DevelopmentalWritebackError("record_missing_or_corrupt") from exc
            self._verify_record(record)
            if name != record.record_id + ".json":
                raise DevelopmentalWritebackError("durable_record_path_identity_mismatch")
            recovered.append(record)
        return tuple(recovered)

    def receipts(self) -> tuple[WritebackReceipt, ...]:
        """Recover the bounded receipt collection without creating or repairing custody."""
        entries = _read_store_collection(self.receipts_root, kind="receipt")
        recovered: list[WritebackReceipt] = []
        for name, data in entries:
            try:
                payload = _strict_json_loads(data.decode("utf-8"))
                if (not isinstance(payload, dict)
                        or json.dumps(payload, sort_keys=True, indent=2).encode("utf-8") + b"\n" != data):
                    raise DevelopmentalWritebackError("stored_payload_noncanonical")
                receipt = WritebackReceipt(**payload)
            except (UnicodeError, json.JSONDecodeError, TypeError) as exc:
                raise DevelopmentalWritebackError("receipt_missing_or_corrupt") from exc
            self._verify_receipt(receipt)
            if name != receipt.receipt_id + ".json":
                raise DevelopmentalWritebackError("durable_receipt_path_identity_mismatch")
            recovered.append(receipt)
        return tuple(recovered)

    def load_verified_admitted_records(self, *,
            record_digests: Mapping[str, str]
            ) -> tuple[tuple[DevelopmentalRecord, WritebackReceipt], ...]:
        """Reload bounded records with their exact durable writeback receipts.

        This read-only owner operation binds each content-addressed record to
        its candidate and admission metadata. It does not repair missing
        receipts or grant retention, execution, or cognition authority.
        """
        if (not isinstance(record_digests, Mapping)
                or not 1 <= len(record_digests) <= MAX_RETRIEVAL_RECORDS
                or any(not _valid_store_identity(record_id, "devrec")
                    or not isinstance(record_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        record_digest) is None
                    for record_id, record_digest in record_digests.items())):
            raise DevelopmentalWritebackError(
                "verified_admitted_record_roster_invalid")
        receipts_by_record: dict[str, list[WritebackReceipt]] = {}
        for receipt in self.receipts():
            if receipt.record_id in record_digests:
                receipts_by_record.setdefault(receipt.record_id, []).append(receipt)
        verified: list[tuple[DevelopmentalRecord, WritebackReceipt]] = []
        for record_id, expected_digest in record_digests.items():
            record = self.get(record_id)
            candidate = record.candidate
            receipts = receipts_by_record.get(record_id, [])
            if (record.record_digest != expected_digest
                    or not isinstance(candidate, Mapping)
                    or len(receipts) != 1):
                raise DevelopmentalWritebackError(
                    "verified_admitted_record_binding_invalid")
            receipt = receipts[0]
            expected_bindings = {
                "record_digest": record.record_digest,
                "candidate_id": candidate.get("candidate_id"),
                "candidate_digest": candidate.get("candidate_digest"),
                "admission_id": record.admission_id,
                "admission_binding_digest": record.admission_binding_digest,
                "principal": record.principal,
                "operation_id": record.operation_id,
            }
            if any(getattr(receipt, field) != value
                    for field, value in expected_bindings.items()):
                raise DevelopmentalWritebackError(
                    "verified_admitted_record_receipt_mismatch")
            verified.append((record, receipt))
        return tuple(verified)

    @staticmethod
    def _verify_record(record: DevelopmentalRecord) -> None:
        rid, digest = _identity("devrec", record.semantic_payload())
        if (record.record_id, record.record_digest) != (rid, digest):
            raise DevelopmentalWritebackError("record_digest_mismatch")
        if record.current_truth or record.authority or record.policy or record.canonical_explicit_user_retention:
            raise DevelopmentalWritebackError("historical_posture_violation")

    @staticmethod
    def _verify_receipt(receipt: WritebackReceipt) -> None:
        rid, digest = _identity("devreceipt", receipt.semantic_payload())
        if (receipt.receipt_id, receipt.receipt_digest) != (rid, digest) or not receipt.storage_verified or receipt.grants_authority:
            raise DevelopmentalWritebackError("receipt_digest_or_posture_mismatch")


class ResidentDevelopmentalWritebackController:
    def __init__(self, *, history_root: Path, admission_verifier: RuntimeAdmissionVerifier,
                 current_sequence: Callable[[], int]) -> None:
        self.store = DevelopmentalHistoryStore(history_root)
        self.admission_verifier = admission_verifier
        self.current_sequence = current_sequence

    def select_evidence(self, snapshot: WorldStateSnapshot, *, fact_ids: Sequence[str]) -> SelectedEvidence:
        validation = validate_snapshot(snapshot)
        if not validation.valid: raise DevelopmentalWritebackError("invalid_world_state_snapshot:" + ",".join(validation.findings))
        requested = tuple(fact_ids)
        if not requested or len(requested) > MAX_SELECTED_FACTS or len(set(requested)) != len(requested):
            raise DevelopmentalWritebackError("selected_fact_bounds_invalid")
        facts_by_id = {fact.fact_id: fact for fact in snapshot.facts}
        if any(fid not in facts_by_id for fid in requested): raise DevelopmentalWritebackError("selected_fact_not_in_snapshot")
        facts = tuple(_resource_interpretation_projection(to_dict(facts_by_id[fid]))
                      for fid in sorted(requested))
        source_ids = {str(fact["source"]["source_id"]) for fact in facts}
        sources_by_id = {source.source_id: source for source in snapshot.sources}
        if any(sid not in sources_by_id for sid in source_ids): raise DevelopmentalWritebackError("selected_source_not_in_snapshot")
        sources = tuple(to_dict(sources_by_id[sid]) for sid in sorted(source_ids))
        for fact in facts:
            source = sources_by_id[str(fact["source"]["source_id"])]
            if fact["source"] != to_dict(source): raise DevelopmentalWritebackError("selected_source_provenance_mismatch")
        conflicts = tuple(to_dict(c) for c in snapshot.conflicts if set(c.fact_ids) & set(requested))
        raw = SelectedEvidence(snapshot.snapshot_id, snapshot.digest, facts, sources, conflicts)
        encoded_size = len(json.dumps(raw.semantic_payload(), sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        byte_limit = _selected_fact_byte_limit(facts)
        if encoded_size > byte_limit:
            raise DevelopmentalWritebackError("selected_evidence_unbounded",
                diagnostic={
                    "schema_version": "sentientos.developmental_evidence_selection_failure:v1",
                    "encoded_size_bytes": encoded_size,
                    "byte_limit": byte_limit,
                    "fact_count": len(facts),
                    "source_count": len(sources),
                    "conflict_count": len(conflicts),
                    "fact_subject_kinds": sorted({
                        str(fact.get("subject", {}).get("subject_kind", "unknown"))
                        for fact in facts if isinstance(fact.get("subject"), Mapping)}),
                    "source_kinds": sorted({source.kind for source in sources_by_id.values()
                        if source.source_id in source_ids}),
                    "bounded_objective_trial": (
                        len(facts) == 1 and _is_bounded_objective_task_family_trial(facts[0])),
                })
        sid, digest = _identity("devsel", raw.semantic_payload())
        return replace(raw, selection_id=sid, selection_digest=digest)

    @staticmethod
    def empty_selection(*, snapshot_id: str, snapshot_digest: str) -> SelectedEvidence:
        """Bind an empty current-evidence set for a history-only cognition candidate."""
        raw = SelectedEvidence(snapshot_id, snapshot_digest, (), (), ())
        sid, digest = _identity("devsel", raw.semantic_payload())
        return replace(raw, selection_id=sid, selection_digest=digest)

    @staticmethod
    def candidate_from_history_conditioned_cognition(
        selection: SelectedEvidence, receipt: LocalModelInvocationReceipt, *,
        observation: Mapping[str, Any], source_output_text: str,
        lesson_payload: Mapping[str, Any],
    ) -> DevelopmentalCandidate:
        """Bind one exact lesson emitted by the ordinary completed cognition call."""
        sid, sdigest = _identity("devsel", selection.semantic_payload())
        if (selection.selection_id, selection.selection_digest) != (sid, sdigest):
            raise DevelopmentalWritebackError("cognition_selection_identity_invalid")
        if (receipt.status != "admitted_completed" or receipt.output_truncated
                or receipt.fallback_occurred or receipt.output_text != source_output_text
                or not isinstance(receipt.output_digest, str)
                or digest_payload({"output": source_output_text}) != receipt.output_digest
                or receipt.output_size_bytes != len(source_output_text.encode("utf-8"))
                or receipt.effects.get("local_model_inference") is not True):
            raise DevelopmentalWritebackError("cognition_source_output_unverified")
        history_condition = (isinstance(observation, Mapping)
            and observation.get("condition_id") == "with-history"
            and observation.get("developmental_projection_present") is True
            and bool(observation.get("retrieved_record_ids")))
        no_history_consolidation_condition = (
            isinstance(observation, Mapping)
            and observation.get("condition_id") ==
                "durable-learning-history-withheld"
            and observation.get("developmental_projection_present") is False
            and not observation.get("retrieved_record_ids")
            and not observation.get("retrieved_record_digests"))
        if (not isinstance(observation, Mapping)
                or not (history_condition or no_history_consolidation_condition)
                or observation.get("output_digest") != receipt.output_digest
                or observation.get("inference_receipt_id") != receipt.receipt_id
                or observation.get("inference_receipt_digest") != receipt.receipt_digest
                or observation.get("request_id") != receipt.request.get("request_id")
                or observation.get("request_digest") != receipt.request.get("request_digest")
                or observation.get("current_snapshot_id") != selection.snapshot_id
                or observation.get("current_snapshot_digest") != selection.snapshot_digest
                or tuple(observation.get("current_fact_ids", ()))
                    != tuple(str(fact.get("fact_id", "")) for fact in selection.facts)):
            raise DevelopmentalWritebackError("cognition_observation_binding_invalid")
        try:
            output = _strict_json_loads(source_output_text)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise DevelopmentalWritebackError("cognition_source_output_invalid") from exc
        if (not isinstance(output, dict)
                or output != dict(lesson_payload)
                or set(output) != {"conclusion", "lesson_candidate"}
                or not isinstance(output.get("conclusion"), str)
                or not isinstance(output.get("lesson_candidate"), Mapping)):
            raise DevelopmentalWritebackError("cognition_lesson_output_invalid")
        lesson = dict(output["lesson_candidate"])
        output_schema = (receipt.request.get("structured_output_schema")
            if isinstance(receipt.request, Mapping) else None)
        expected_lesson_fields = (
            _SPLIT_COGNITION_LESSON_FIELDS
            if output_schema in (RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1) else
            _LEGACY_COGNITION_LESSON_FIELDS
            if output_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1
            else frozenset())
        if (not expected_lesson_fields
                or frozenset(lesson) != expected_lesson_fields):
            raise DevelopmentalWritebackError("cognition_lesson_output_invalid")
        dependency_fields = (("evidence_dependencies",)
            if output_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1 else (
                "descriptive_evidence_dependencies",
                "prescriptive_evidence_dependencies"))
        dependencies = [lesson.get(field) for field in dependency_fields]
        contradictions = lesson.get("possible_contradiction_ids")
        consumed_ids = (set(str(value) for value in observation.get("retrieved_record_ids", ()))
            | set(str(value) for value in observation.get("current_fact_ids", ()))
            | set(str(value) for value in observation.get("self_model_claim_ids", ()))
            | set(str(value) for value in observation.get("epistemic_consumed_packet_ids", ())))
        prescription_absent = (output_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA
            and lesson.get("prescriptive_candidate") is None)
        if (any(not isinstance(rows, list)
                    or not (len(rows) == 0 if prescription_absent
                        and field == "prescriptive_evidence_dependencies"
                        else 1 <= len(rows) <= 8)
                    or any(not isinstance(value, str) or not value for value in rows)
                    or len(set(rows)) != len(rows)
                    or not set(rows).issubset(consumed_ids)
                    for field, rows in zip(dependency_fields, dependencies))
                or not isinstance(contradictions, list) or len(contradictions) > 8
                or any(not isinstance(value, str) or not value for value in contradictions)
                or len(set(contradictions)) != len(contradictions)
                or not set(contradictions).issubset(consumed_ids)):
            raise DevelopmentalWritebackError("cognition_lesson_evidence_binding_invalid")
        request = receipt.request
        upstream = request.get("upstream_evidence") if isinstance(request, Mapping) else None
        if (not isinstance(request, Mapping)
                or request.get("expected_output_format") != "json"
                or request.get("structured_output_schema") not in (
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1,
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1)):
            raise DevelopmentalWritebackError("cognition_request_output_contract_mismatch")
        exact_bindings = {
            "snapshot_id": observation.get("current_snapshot_id"),
            "snapshot_digest": observation.get("current_snapshot_digest"),
            "current_projection_id": observation.get("current_projection_id"),
            "current_projection_digest": observation.get("current_projection_digest"),
            "current_fact_ids": list(observation.get("current_fact_ids", ())),
            "record_ids": list(observation.get("retrieved_record_ids", ())),
            "record_digests": list(observation.get("retrieved_record_digests", ())),
            "self_model_projection_present": observation.get("self_model_projection_present"),
            "self_model_projection_id": observation.get("self_model_projection_id"),
            "self_model_projection_digest": observation.get("self_model_projection_digest"),
            "self_model_reconciliation_id": observation.get("self_model_reconciliation_id"),
            "self_model_reconciliation_digest": observation.get("self_model_reconciliation_digest"),
            "self_model_reconciliation_generation": observation.get("self_model_reconciliation_generation"),
            "self_model_source_tick": observation.get("self_model_source_tick"),
            "self_model_claim_ids": list(observation.get("self_model_claim_ids", ())),
            "self_model_claim_digests": list(observation.get("self_model_claim_digests", ())),
            "epistemic_projection_id": observation.get("epistemic_projection_id"),
            "epistemic_projection_digest": observation.get("epistemic_projection_digest"),
            "epistemic_proposition_ids": list(observation.get("epistemic_proposition_ids", ())),
            "epistemic_state_ids": list(observation.get("epistemic_state_ids", ())),
            "epistemic_state_digests": list(observation.get("epistemic_state_digests", ())),
            "epistemic_generations": list(observation.get("epistemic_generations", ())),
            "epistemic_evidence_set_digests": list(observation.get("epistemic_evidence_set_digests", ())),
            "epistemic_projection_schema": observation.get("epistemic_projection_schema"),
            "epistemic_semantic_status": observation.get("epistemic_semantic_status"),
            "epistemic_owner_packet_count": observation.get("epistemic_owner_packet_count"),
            "epistemic_consumed_packet_ids": list(observation.get("epistemic_consumed_packet_ids", ())),
            "epistemic_consumed_packet_digests": list(observation.get("epistemic_consumed_packet_digests", ())),
            "epistemic_omitted_packets": list(observation.get("epistemic_omitted_packets", ())),
            "epistemic_omitted_packets_digest": observation.get("epistemic_omitted_packets_digest"),
            "epistemic_consumed_packets_digest": observation.get("epistemic_consumed_packets_digest"),
            "epistemic_projection_context_digest": observation.get("epistemic_projection_context_digest"),
            "epistemic_prompt_digest": observation.get("epistemic_prompt_digest"),
            "epistemic_consumed_content_digest": observation.get("epistemic_consumed_content_digest"),
            "developmental_history_selection": observation.get("developmental_history_selection"),
        }
        if (not isinstance(upstream, Mapping)
                or any(upstream.get(key) != value for key, value in exact_bindings.items())
                or request.get("purpose") != "resident_developmental_retrieval_cognition"):
            raise DevelopmentalWritebackError("cognition_request_lineage_mismatch")
        context_fields = (
            "tick_id", "condition_id", "developmental_projection_present",
            "correlation_id", "current_snapshot_id",
            "current_snapshot_digest", "current_projection_id", "current_projection_digest",
            "current_fact_ids", "retrieved_record_ids", "retrieved_record_digests",
            "self_model_projection_present", "self_model_projection_id",
            "self_model_projection_digest", "self_model_reconciliation_id",
            "self_model_reconciliation_digest", "self_model_reconciliation_generation",
            "self_model_source_tick", "self_model_claim_ids", "self_model_claim_digests",
            "epistemic_projection_present", "epistemic_projection_id",
            "epistemic_projection_digest", "epistemic_proposition_ids",
            "epistemic_state_ids", "epistemic_state_digests", "epistemic_generations",
            "epistemic_evidence_set_digests", "epistemic_projection_schema",
            "epistemic_semantic_status", "epistemic_owner_packet_count",
            "epistemic_consumed_packet_ids", "epistemic_consumed_packet_digests",
            "epistemic_omitted_packets", "epistemic_omitted_packets_digest",
            "epistemic_consumed_packets_digest", "epistemic_projection_context_digest",
            "epistemic_prompt_digest", "epistemic_consumed_content_digest",
            "developmental_history_selection")
        context = {key: (list(observation.get(key, ()))
                         if isinstance(observation.get(key), (list, tuple))
                         else observation.get(key)) for key in context_fields}
        provenance = {
            "kind": COGNITION_LESSON_PROVENANCE_KIND,
            "observation_id": observation.get("observation_id"),
            "observation_digest": observation.get("observation_digest"),
            "source_output_text": source_output_text,
            "source_output_digest": receipt.output_digest,
            "source_request": dict(request),
            "conclusion": output["conclusion"],
            "lesson_candidate": lesson,
            "consumed_context": context,
            "model_id": request.get("model_id"),
            "model_artifact_digest": request.get("model_artifact_digest"),
            "active_model_identity": dict(observation.get("active_model_identity", {})),
            "authority_map_digest": observation.get("authority_map_digest"),
            "candidate_posture": "untrusted_candidate_not_truth_policy_authority_or_adopted_procedure",
            "current_truth": False, "authority": False, "policy": False,
            "canonical_explicit_user_retention": False,
        }
        interpretation = lesson.get("descriptive_observation",
            lesson.get("statement"))
        raw = DevelopmentalCandidate(
            str(interpretation), str(lesson["uncertainty"]),
            "untrusted_history_conditioned_cognition_candidate",
            selection.snapshot_id, selection.snapshot_digest, selection.selection_id,
            selection.selection_digest, tuple(str(fact["fact_id"]) for fact in selection.facts),
            selection.sources, str(request.get("model_id")),
            request.get("model_artifact_digest"), str(request.get("request_id")),
            str(request.get("request_digest")), receipt.receipt_id, receipt.receipt_digest,
            receipt.output_digest, provenance, tuple(selection.facts))
        cid, digest = _identity("devcand", raw.semantic_payload())
        return replace(raw, candidate_id=cid, candidate_digest=digest)

    @staticmethod
    def candidate_from_owner_companion_qualification_feedback(
            selection: SelectedEvidence, *, observation: Mapping[str, Any],
            receipt: Mapping[str, Any], diagnostic: Mapping[str, Any]
            ) -> DevelopmentalCandidate:
        """Create answer-free historical feedback from an owner-rejected citation."""
        sid, sdigest = _identity("devsel", selection.semantic_payload())
        if ((selection.selection_id, selection.selection_digest) != (sid, sdigest)
                or selection.facts or selection.sources):
            raise DevelopmentalWritebackError(
                "owner_cognition_feedback_selection_invalid")
        request = receipt.get("request")
        effects = receipt.get("effects")
        if (not isinstance(request, Mapping)
                or not isinstance(effects, Mapping)
                or receipt.get("status") != "admitted_completed"
                or receipt.get("output_truncated") is not False
                or receipt.get("fallback_occurred") is not False
                or effects.get("local_model_inference") is not True
                or request.get("allowed_effects")
                    != {"local_model_inference": True}
                or not isinstance(observation, Mapping)
                or observation.get("condition_id") != "history_withheld"
                or observation.get("inference_receipt_id")
                    != receipt.get("receipt_id")
                or observation.get("inference_receipt_digest")
                    != receipt.get("receipt_digest")
                or observation.get("output_digest") != receipt.get("output_digest")
                or observation.get("request_id") != request.get("request_id")
                or observation.get("request_digest") != request.get("request_digest")
                or observation.get("current_snapshot_id") != selection.snapshot_id
                or observation.get("current_snapshot_digest") != selection.snapshot_digest
                or not isinstance(diagnostic, Mapping)
                or diagnostic.get("schema_version")
                    != "sentientos.rejected_cognition_output_diagnostic:v1"
                or diagnostic.get("status")
                    != "complete_receipt_text_verified_json_object"
                or diagnostic.get("validation_error_code")
                    != OWNER_COGNITION_FEEDBACK_FAILURE_CODE
                or diagnostic.get("output_digest") != receipt.get("output_digest")
                or diagnostic.get("raw_history_citations_condition_compatible") is not False
                or diagnostic.get("decision_qualified") is not False
                or diagnostic.get("current_truth") is not False
                or diagnostic.get("authority") is not False):
            raise DevelopmentalWritebackError(
                "owner_cognition_feedback_source_invalid")
        retrieved_ids = observation.get("retrieved_record_ids")
        retrieved_digests = observation.get("retrieved_record_digests")
        if (not isinstance(retrieved_ids, (list, tuple))
                or not isinstance(retrieved_digests, (list, tuple))
                or len(retrieved_ids) != len(retrieved_digests)
                or any(not isinstance(value, str) or not value
                    for value in retrieved_ids)
                or any(not isinstance(value, str) or not value
                    for value in retrieved_digests)
                or len(set(retrieved_ids)) != len(retrieved_ids)
                or retrieved_ids or retrieved_digests):
            raise DevelopmentalWritebackError(
                "owner_cognition_feedback_allowlist_invalid")
        source_observation = {key: observation.get(key) for key in (
            "observation_id", "observation_digest", "condition_id",
            "request_id", "request_digest", "inference_receipt_id",
            "inference_receipt_digest", "output_digest",
            "current_snapshot_id", "current_snapshot_digest")}
        source_observation["retrieved_record_ids"] = list(retrieved_ids)
        source_observation["retrieved_record_digests"] = list(retrieved_digests)
        feedback = {
            "schema_version": "sentientos.owner_cognition_feedback:v1",
            "failure_code": OWNER_COGNITION_FEEDBACK_FAILURE_CODE,
            "source_observation": source_observation,
            "source_observation_digest": digest_payload(source_observation),
            "source_receipt_id": receipt.get("receipt_id"),
            "source_receipt_digest": receipt.get("receipt_digest"),
            "source_output_digest": receipt.get("output_digest"),
            "decision_validation_status": "rejected_invalid_output",
            "decision_validation_error_code": diagnostic.get(
                "validation_error_code"),
            "history_allowlist_digest": digest_payload({
                "record_ids": list(retrieved_ids),
                "record_digests": list(retrieved_digests)}),
            "history_allowlist_count": len(retrieved_ids),
            "raw_response_digest": diagnostic.get("raw_response_digest"),
            "decision_qualified": False,
            "current_truth": False,
            "authority": False,
            "policy": False,
            "canonical_explicit_user_retention": False,
        }
        request_semantic = {key: value for key, value in request.items()
            if key not in {"request_id", "request_digest", "raw_prompt_stored",
                "ephemeral_prompt_handling"}}
        if (not isinstance(request.get("request_id"), str)
                or not isinstance(request.get("request_digest"), str)
                or digest_payload(request_semantic) != request.get("request_digest")
                or request.get("raw_prompt_stored") is not False
                or request.get("ephemeral_prompt_handling")
                    != "raw prompt used only for immediate local backend call"
                or not isinstance(receipt.get("receipt_id"), str)
                or not isinstance(receipt.get("receipt_digest"), str)
                or not isinstance(receipt.get("output_digest"), str)
                or not isinstance(request.get("prompt_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    request["prompt_digest"]) is None
                or type(request.get("prompt_size")) is not int
                or request["prompt_size"] < 0
                or not isinstance(diagnostic.get("raw_response_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    diagnostic["raw_response_digest"]) is None):
            raise DevelopmentalWritebackError(
                "owner_cognition_feedback_request_binding_invalid")
        source_request_binding = {
            "schema_version": "sentientos.owner_cognition_request_binding:v1",
            "request_id": request["request_id"],
            "request_digest": request["request_digest"],
            "purpose": request.get("purpose"),
            "prompt_digest": request["prompt_digest"],
            "prompt_size": request["prompt_size"],
            "model_id": request.get("model_id"),
            "model_artifact_digest": request.get("model_artifact_digest"),
            "active_model_identity_digest": digest_payload(
                request.get("active_model_identity")),
            "authority_map_digest": request.get("authority_map_digest"),
            "authority_map_policy_digest": request.get(
                "authority_map_policy_digest"),
            "caller": request.get("caller"),
            "lifecycle_phase": request.get("lifecycle_phase"),
            "correlation_id": request.get("correlation_id"),
            "expected_output_format": request.get("expected_output_format"),
            "structured_output_schema_digest": digest_payload(
                request.get("structured_output_schema")),
            "budget_digest": digest_payload(request.get("budget")),
            "upstream_evidence_digest": digest_payload(
                request.get("upstream_evidence")),
            "linkage_digest": digest_payload(request.get("linkage")),
            "allowed_effects": dict(request["allowed_effects"]),
            "forbidden_effects_digest": digest_payload(
                request.get("forbidden_effects")),
        }
        provenance = {
            "kind": OWNER_COGNITION_FEEDBACK_PROVENANCE_KIND,
            "feedback": feedback,
            "source_request_binding": source_request_binding,
            "model_id": request.get("model_id"),
            "model_artifact_digest": request.get("model_artifact_digest"),
            "candidate_posture": "owner_verified_historical_performance_not_world_truth",
            "current_truth": False,
            "authority": False,
            "policy": False,
            "canonical_explicit_user_retention": False,
        }
        raw = DevelopmentalCandidate(
            OWNER_COGNITION_FEEDBACK_INTERPRETATION, "low",
            "owner_verified_cognition_performance_feedback",
            selection.snapshot_id, selection.snapshot_digest,
            selection.selection_id, selection.selection_digest, (), (),
            str(request.get("model_id")), request.get("model_artifact_digest"),
            str(request.get("request_id")), str(request.get("request_digest")),
            str(receipt.get("receipt_id")), str(receipt.get("receipt_digest")),
            str(receipt.get("output_digest")), provenance)
        cid, candidate_digest = _identity("devcand", raw.semantic_payload())
        return replace(raw, candidate_id=cid, candidate_digest=candidate_digest)

    @staticmethod
    def infer_candidate(selection: SelectedEvidence, *, invoker: LocalModelInvoker,
                        correlation_id: str, budget: LocalModelInvocationBudget | None = None,
                        timeout_seconds: int = 30,
                        max_timeout_seconds: int = 30) -> DevelopmentalCandidate:
        input_limit = _writeback_input_limit(selection.facts)
        if (type(timeout_seconds) is not int or type(max_timeout_seconds) is not int
                or not 1 <= timeout_seconds <= max_timeout_seconds
                <= MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS):
            raise DevelopmentalWritebackError(
                "developmental_inference_budget_unbounded")
        expanded_evidence = input_limit > 8000
        interpretation_limit = 900 if expanded_evidence else MAX_INTERPRETATION_CHARS
        output_limit = 1200 if expanded_evidence else 4000
        bounded = budget or LocalModelInvocationBudget(max_input_chars=input_limit,
            max_output_chars=output_limit, max_new_tokens=512,
            timeout_seconds=timeout_seconds, max_calls_per_correlation=1)
        if (bounded.max_calls_per_correlation != 1
                or bounded.max_input_chars > input_limit
                or bounded.max_output_chars > output_limit
                or bounded.max_new_tokens > 512
                or bounded.timeout_seconds > max_timeout_seconds):
            raise DevelopmentalWritebackError("developmental_inference_budget_unbounded")
        schema = {"type":"object", "required":["interpretation","uncertainty"], "additionalProperties":False,
                  "properties":{"interpretation":{"type":"string","maxLength":interpretation_limit},
                                "uncertainty":{"type":"string","enum":["low","medium","high","unknown"]}}}
        instruction = ("Interpret selected World-State evidence only as bounded context, without asserting truth, authority, policy, goals, or storage. "
            "A fact whose source kind is operator_input and evidence strength is operator_assertion_unverified is a reported assertion, not an independent observation or current truth. Preserve its attribution and uncertainty; do not upgrade it or merge it with sensor or owner evidence. If it conflicts with scoped sensor or owner evidence, preserve the disagreement. "
            "Preserve whether each source time is current, historical, or unknown; the World-State observation clock is not an event time unless the owner says so. "
            "Do not infer hostile activity, attack, intent, or cause from a protective-state custody failure; unreadable custody leaves the stored protective state unknown. "
            "A configured attestation snapshot signature-verification failure establishes only that verifier's bounded result, not attack, hostile activity, intent, compromise, or cause. "
            + ("An integrity-controller gate is only its bounded verifier result; a warning or failure does not establish attack, cause, hostile intent, compromise, or a successful defense. Skipped gates are gaps in coverage. Do not derive authority, policy, or a defensive procedure. "
               if _has_bounded_integrity_controller_observation(selection) else "")
            + ("For this expanded but bounded evidence shape, write one or two concise sentences, at most 900 characters; "
               "summarize only the evidence-supported interpretation and uncertainty. Do not enumerate or restate the "
               "evidence; exact provenance is retained separately. " if expanded_evidence else "")
            + "Keep provenance and uncertainty attached to each interpretation. For resource evidence, distinguish measured, "
            + "estimated, predicted, and unknown values by their source posture; shared host usage is not invocation attribution. "
            + "A counterbalanced model-replacement campaign summary is an aggregate of exact trial artifacts. Its condition-by-position "
            + "counts and output diversity are descriptive; do not claim an order effect, learning, or improvement. "
            + "Resource expenditure is not inherently good or bad and must not become a reward, penalty, or objective.")
        prompt_selection = selection.semantic_payload()
        if (_selected_fact_byte_limit(selection.facts)
                == MAX_MODEL_REPLACEMENT_CAMPAIGN_SELECTED_EVIDENCE_BYTES):
            if len(selection.facts) != 1:
                raise DevelopmentalModelReplacementError(
                    "campaign_prompt_projection_selection_invalid")
            compact_fact = _campaign_fact_for_writeback_prompt(selection.facts[0])
            if compact_fact is None:
                raise DevelopmentalModelReplacementError(
                    "campaign_prompt_projection_invalid")
            prompt_selection["facts"] = [compact_fact]
            prompt_selection["prompt_projection_posture"] = (
                "validated_campaign_position_aggregate_full_source_retained_in_candidate")
            raw_conflicts = prompt_selection.get("conflicts", [])
            if isinstance(raw_conflicts, list):
                prompt_selection["conflicts"] = [{key: item.get(key)
                    for key in ("conflict_id", "kind", "subject_id", "severity")}
                    for item in raw_conflicts[:8] if isinstance(item, Mapping)]
                prompt_selection["conflict_count"] = len(raw_conflicts)
                prompt_selection["conflict_inventory_digest"] = digest(raw_conflicts)
                prompt_selection["conflicts_omitted_count"] = max(
                    0, len(raw_conflicts) - len(prompt_selection["conflicts"]))
        # Compact JSON preserves every selected fact and provenance field while
        # reducing token overhead for the larger, authenticated consequence chain.
        prompt = json.dumps({"instruction":instruction,
            "selection":prompt_selection}, sort_keys=True,
            separators=(",", ":"))
        request = invoker.build_request(purpose=PURPOSE, prompt=prompt,
            caller=PRINCIPAL, correlation_id=correlation_id,
            expected_output_format="json", budget=bounded,
            upstream_evidence={"selection_id":selection.selection_id,
                "selection_digest":selection.selection_digest,
                "snapshot_id":selection.snapshot_id,
                "snapshot_digest":selection.snapshot_digest},
            linkage={"transformation":"selected_world_state_to_historical_interpretation"},
            structured_output_schema=schema)
        # The candidate parser consumes this governed response immediately, and the
        # durable candidate already retains its exact source text and digest.
        # Redacting it here makes every real first-tick writeback unparsable.
        receipt = invoker.invoke(request, persist=True, include_output_in_receipt=True)
        return ResidentDevelopmentalWritebackController.candidate_from_receipt(selection, receipt)

    @staticmethod
    def candidate_from_receipt(selection: SelectedEvidence, receipt: LocalModelInvocationReceipt) -> DevelopmentalCandidate:
        if (receipt.purpose == PURPOSE and receipt.status == "deferred"
                and "runtime_governor:deferred_background_inference_under_host_pressure"
                    in receipt.reason_codes):
            raise DevelopmentalInferenceDeferred(
                "runtime_governor:deferred_background_inference_under_host_pressure")
        if receipt.status not in {"admitted_completed", "admitted_simulation"} or receipt.purpose != PURPOSE or receipt.output_text is None or receipt.output_digest is None:
            raise DevelopmentalWritebackError("developmental_inference_not_completed")
        completion = receipt.backend_completion
        if (receipt.output_truncated
                or isinstance(completion, Mapping)
                    and completion.get("token_limit_reached") is True):
            raise DevelopmentalWritebackError(
                "developmental_output_token_limit_reached")
        try: output = _strict_json_loads(receipt.output_text)
        except json.JSONDecodeError as exc: raise DevelopmentalWritebackError("malformed_developmental_output") from exc
        if not isinstance(output, dict) or set(output) != {"interpretation", "uncertainty"} or not isinstance(output["interpretation"], str) or not output["interpretation"].strip() or len(output["interpretation"]) > MAX_INTERPRETATION_CHARS or output["uncertainty"] not in {"low","medium","high","unknown"}:
            raise DevelopmentalWritebackError("malformed_developmental_output")
        req = dict(receipt.request)
        if req.get("purpose") != PURPOSE or req.get("upstream_evidence") != {"selection_id":selection.selection_id,"selection_digest":selection.selection_digest,"snapshot_id":selection.snapshot_id,"snapshot_digest":selection.snapshot_digest}:
            raise DevelopmentalWritebackError("inference_evidence_binding_mismatch")
        raw = DevelopmentalCandidate(output["interpretation"], output["uncertainty"], "untrusted_historical_interpretation_candidate", selection.snapshot_id, selection.snapshot_digest, selection.selection_id, selection.selection_digest, tuple(str(f["fact_id"]) for f in selection.facts), selection.sources, str(req["model_id"]), req.get("model_artifact_digest"), str(req["request_id"]), str(req["request_digest"]), receipt.receipt_id, receipt.receipt_digest, receipt.output_digest, {"kind":"governed_local_model_transformation", "purpose":PURPOSE, "selected_evidence_digest":selection.selection_digest}, tuple(selection.facts))
        cid, digest = _identity("devcand", raw.semantic_payload())
        return replace(raw, candidate_id=cid, candidate_digest=digest)

    @staticmethod
    def admission_configuration_digest(candidate: DevelopmentalCandidate, *, operation_id: str) -> str:
        return _digest({"candidate_id":candidate.candidate_id,"candidate_digest":candidate.candidate_digest,"operation_id":operation_id,"principal":PRINCIPAL,"effects":list(EFFECTS)})

    @contextmanager
    def _operation_lock(self) -> Iterator[None]:
        """Serialize operation identity lookup and durable publication."""
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            try:
                root_identity = observe_private_directory_identity(self.store.root)
            except WindowsHandleCustodyError as exc:
                raise DevelopmentalWritebackError(
                    "developmental_writeback_lock_root_unavailable") from exc
            root_key = _digest({"volume": root_identity[0],
                "file_id": root_identity[1].hex()})[7:]
            kernel = getattr(ctypes, "WinDLL")("kernel32", use_last_error=True)
            create_mutex = kernel.CreateMutexW
            create_mutex.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            create_mutex.restype = wintypes.HANDLE
            wait = kernel.WaitForSingleObject
            wait.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            wait.restype = wintypes.DWORD
            release = kernel.ReleaseMutex
            release.argtypes = [wintypes.HANDLE]
            release.restype = wintypes.BOOL
            close = kernel.CloseHandle
            close.argtypes = [wintypes.HANDLE]
            close.restype = wintypes.BOOL
            mutex = create_mutex(None, False,
                "Local\\SentientOS-DevWriteback-" + root_key)
            if not mutex:
                raise DevelopmentalWritebackError(
                    "developmental_writeback_lock_unavailable")
            acquired = False
            try:
                result = int(wait(mutex, 30_000))
                if result not in {0, 0x80}:
                    raise DevelopmentalWritebackError(
                        "developmental_writeback_lock_unavailable")
                acquired = True
                try:
                    if observe_private_directory_identity(self.store.root) != root_identity:
                        raise DevelopmentalWritebackError(
                            "developmental_writeback_lock_root_identity_changed")
                except WindowsHandleCustodyError as exc:
                    raise DevelopmentalWritebackError(
                        "developmental_writeback_lock_root_unavailable") from exc
                yield
            finally:
                if acquired and not release(mutex):
                    close(mutex)
                    raise DevelopmentalWritebackError(
                        "developmental_writeback_lock_release_failed")
                if not close(mutex):
                    raise DevelopmentalWritebackError(
                        "developmental_writeback_lock_close_failed")
            return
        if os.name != "posix":
            raise DevelopmentalWritebackError("developmental_writeback_lock_unsupported")
        directory_fd: int | None = None
        descriptor: int | None = None
        try:
            require_flock()
            directory_fd = open_private_directory(self.store.root, create=True)
            descriptor = os.open(
                ".developmental-writeback.lock",
                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                0o600,
                dir_fd=directory_fd,
            )
            opened = os.fstat(descriptor)
            if (
                not stat.S_ISREG(opened.st_mode)
                or opened.st_uid != os.geteuid()
                or opened.st_nlink != 1
                or opened.st_mode & 0o077
            ):
                raise DevelopmentalWritebackError("developmental_writeback_lock_invalid")
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        except DevelopmentalWritebackError:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise
        except (OSError, PrivateFileCustodyError) as exc:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise DevelopmentalWritebackError("developmental_writeback_lock_unavailable") from exc
        assert directory_fd is not None and descriptor is not None
        try:
            yield
        finally:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            finally:
                os.close(descriptor)
                os.close(directory_fd)

    def append(self, candidate: DevelopmentalCandidate, *, admission: AdmissionEvidence,
               operation_id: str, correlation_id: str, created_at: str | None = None) -> tuple[DevelopmentalRecord, WritebackReceipt]:
        with self._operation_lock():
            with self.admission_verifier.authorized_local_commit():
                return self._append_locked(candidate, admission=admission, operation_id=operation_id,
                    correlation_id=correlation_id, created_at=created_at)

    def _append_locked(self, candidate: DevelopmentalCandidate, *, admission: AdmissionEvidence,
                       operation_id: str, correlation_id: str,
                       created_at: str | None) -> tuple[DevelopmentalRecord, WritebackReceipt]:
        cid, cdigest = _identity("devcand", candidate.semantic_payload())
        if (candidate.candidate_id, candidate.candidate_digest) != (cid, cdigest):
            raise DevelopmentalWritebackError("candidate_digest_mismatch")
        _validate_candidate_source_bindings(candidate)
        _verify_history_conditioned_candidate(candidate)
        config = self.admission_configuration_digest(candidate, operation_id=operation_id)
        if tuple(admission.effects) != EFFECTS:
            raise DevelopmentalWritebackError("admission_effect_surface_not_exact")
        try:
            for effect in EFFECTS:
                self.admission_verifier.verify(
                    admission, current_sequence=self.current_sequence(),
                    capability_id=RESIDENT_DEVELOPMENTAL_WRITEBACK, principal_id=PRINCIPAL,
                    effect=effect, subject_id=candidate.candidate_id,
                    request_configuration_digest=config)
        except AdmissionError as exc:
            raise DevelopmentalWritebackError(f"runtime_admission_rejected:{exc}") from exc

        matches = [record for record in self.store.records() if record.operation_id == operation_id]
        if len(matches) > 1:
            raise DevelopmentalWritebackError("developmental_operation_identity_ambiguous")
        if matches:
            record = matches[0]
            if (
                digest_payload(record.candidate) != digest_payload(asdict(candidate))
                or record.admission_id != admission.admission_id
                or record.admission_binding_digest != admission.binding_digest
                or record.principal != PRINCIPAL
                or record.correlation_id != correlation_id
                or (created_at is not None and record.created_at != created_at)
            ):
                raise DevelopmentalWritebackError("developmental_operation_identity_collision")
        else:
            raw = DevelopmentalRecord(
                "", "", asdict(candidate), admission.admission_id, admission.binding_digest,
                PRINCIPAL, operation_id, correlation_id,
                created_at or datetime.now(timezone.utc).isoformat())
            rid, rdigest = _identity("devrec", raw.semantic_payload())
            record = self.store.append(replace(raw, record_id=rid, record_digest=rdigest))

        receipt_raw = WritebackReceipt(
            "", "", record.record_id, record.record_digest, candidate.candidate_id,
            candidate.candidate_digest, admission.admission_id, admission.binding_digest,
            PRINCIPAL, operation_id, True)
        receipt_id, receipt_digest = _identity("devreceipt", receipt_raw.semantic_payload())
        receipt = self.store.write_receipt(
            replace(receipt_raw, receipt_id=receipt_id, receipt_digest=receipt_digest))
        return record, receipt

    def retrieve(self, record_ids: Sequence[str], *, limit: int = MAX_RETRIEVAL_RECORDS) -> DevelopmentalHistoryProjection:
        ids = tuple(record_ids)
        if limit < 1 or limit > MAX_RETRIEVAL_RECORDS or len(ids) > limit or len(set(ids)) != len(ids): raise DevelopmentalWritebackError("retrieval_bounds_invalid")
        records = tuple(asdict(self.store.get(rid)) for rid in ids)
        return DevelopmentalHistoryProjection(records, ids)

    def recover_completed_records(self) -> tuple[tuple[DevelopmentalRecord, WritebackReceipt], ...]:
        """Verify and repair record/receipt custody under the append serialization lock."""
        if os.name == "posix":
            # Recovery may publish a missing deterministic receipt. Serialize its
            # inventory snapshot and repair with append's operation-id lookup so
            # restart reconciliation cannot race an authorized append.
            with self._operation_lock():
                return self._recover_completed_records_locked(repair_missing_receipts=True)
        # Windows recovery remains read-only; the POSIX writer lock is unavailable.
        return self._recover_completed_records_locked(repair_missing_receipts=False)

    def inspect_completed_records(self) -> tuple[tuple[DevelopmentalRecord, WritebackReceipt], ...]:
        """Revalidate durable history/admission lineage without repair or locking writes.

        This read-only inventory may observe a concurrent publication halfway
        through its record/receipt pair and fail closed. It never creates a
        lockfile, reconstructs a receipt, or changes authority state.
        """
        return self._recover_completed_records_locked(repair_missing_receipts=False)

    def _recover_completed_records_locked(
        self, *, repair_missing_receipts: bool,
    ) -> tuple[tuple[DevelopmentalRecord, WritebackReceipt], ...]:
        """Verify durable records and restore only their deterministic receipt metadata."""
        durable_records = self.store.records()
        records_by_id = {record.record_id: record for record in durable_records}
        if len(records_by_id) != len(durable_records):
            raise DevelopmentalWritebackError("durable_record_identity_collision")

        # Reconcile the whole receipt inventory before repairing any interrupted
        # record-to-receipt publication. A receipt whose record disappeared is
        # contradictory custody, not an empty or safely ignorable history.
        for stored_receipt in self.store.receipts():
            linked_record = records_by_id.get(stored_receipt.record_id)
            if linked_record is None:
                raise DevelopmentalWritebackError("durable_receipt_orphaned")
            candidate_id = linked_record.candidate.get("candidate_id")
            candidate_digest = linked_record.candidate.get("candidate_digest")
            if not isinstance(candidate_id, str) or not isinstance(candidate_digest, str):
                raise DevelopmentalWritebackError("durable_receipt_candidate_identity_invalid")
            receipt_raw = WritebackReceipt("", "", linked_record.record_id,
                linked_record.record_digest, candidate_id, candidate_digest,
                linked_record.admission_id, linked_record.admission_binding_digest,
                linked_record.principal, linked_record.operation_id, True)
            expected_id, expected_digest = _identity("devreceipt", receipt_raw.semantic_payload())
            expected_receipt = replace(receipt_raw, receipt_id=expected_id, receipt_digest=expected_digest)
            if stored_receipt != expected_receipt:
                raise DevelopmentalWritebackError("durable_receipt_record_lineage_mismatch")

        recovered: list[tuple[DevelopmentalRecord, WritebackReceipt]] = []
        for record in durable_records:
            try:
                candidate_payload = dict(record.candidate)
                candidate_payload["selected_fact_ids"] = tuple(candidate_payload["selected_fact_ids"])
                candidate_payload["selected_sources"] = tuple(candidate_payload["selected_sources"])
                candidate_payload["selected_facts"] = tuple(candidate_payload.get("selected_facts", ()))
                candidate = DevelopmentalCandidate(**candidate_payload)
            except (KeyError, TypeError, ValueError) as exc:
                raise DevelopmentalWritebackError("durable_candidate_reconstruction_failed") from exc
            candidate_id, candidate_digest = _identity("devcand", candidate.semantic_payload())
            if (candidate.candidate_id, candidate.candidate_digest) != (candidate_id, candidate_digest):
                raise DevelopmentalWritebackError("durable_candidate_digest_mismatch")
            _validate_candidate_source_bindings(candidate)
            _verify_history_conditioned_candidate(candidate)
            is_cognition_candidate = candidate.transformation_provenance.get(
                "kind") in {COGNITION_LESSON_PROVENANCE_KIND,
                    OWNER_COGNITION_FEEDBACK_PROVENANCE_KIND}
            if ((not candidate.selected_fact_ids and not is_cognition_candidate)
                    or len(candidate.selected_fact_ids) > MAX_SELECTED_FACTS
                    or len(set(candidate.selected_fact_ids)) != len(candidate.selected_fact_ids)
                    or any(not isinstance(item, str) or not item for item in candidate.selected_fact_ids)):
                raise DevelopmentalWritebackError("durable_candidate_fact_bounds_invalid")
            if candidate.selected_facts:
                if (len(candidate.selected_facts) != len(candidate.selected_fact_ids)
                        or any(not isinstance(fact, Mapping) for fact in candidate.selected_facts)
                        or any(not isinstance(source, Mapping) for source in candidate.selected_sources)
                        or tuple(str(fact.get("fact_id", "")) for fact in candidate.selected_facts)
                            != candidate.selected_fact_ids
                        or len(json.dumps([dict(fact) for fact in candidate.selected_facts], sort_keys=True,
                            separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
                            > _selected_fact_byte_limit(candidate.selected_facts)):
                    raise DevelopmentalWritebackError("durable_candidate_fact_payload_invalid")
                selected_sources = {str(source.get("source_id", "")): dict(source)
                                    for source in candidate.selected_sources}
                for fact in candidate.selected_facts:
                    source = fact.get("source")
                    subject = fact.get("subject")
                    if (set(fact) != {"fact_id", "subject", "stage", "disposition", "evidence_strength",
                                      "source", "payload", "effect_claimed", "effect_proven", "observed_at"}
                            or not isinstance(source, Mapping) or not isinstance(subject, Mapping)
                            or set(subject) != {"subject_id", "subject_kind", "labels"}
                            or not isinstance(subject.get("subject_id"), str)
                            or not isinstance(subject.get("subject_kind"), str)
                            or not isinstance(subject.get("labels"), list)
                            or not isinstance(fact.get("stage"), str)
                            or not isinstance(fact.get("disposition"), str)
                            or not isinstance(fact.get("evidence_strength"), str)
                            or type(fact.get("effect_claimed")) is not bool
                            or type(fact.get("effect_proven")) is not bool
                            or selected_sources.get(str(source.get("source_id", ""))) != dict(source)
                            or not isinstance(fact.get("payload"), Mapping)
                            or not isinstance(source.get("source_id"), str)
                            or not isinstance(source.get("digest"), str)
                            or len(source["digest"]) != 64
                            or any(character not in "0123456789abcdef" for character in source["digest"])):
                        raise DevelopmentalWritebackError("durable_candidate_fact_source_mismatch")
                    payload_value = dict(fact["payload"])
                    projection = payload_value.pop("interpretation_projection", None)
                    if projection is None:
                        expected_id = "fact-" + digest((subject.get("subject_id"), subject.get("subject_kind"),
                            fact.get("stage"), fact.get("disposition"), source.get("digest"),
                            dict(fact["payload"]), fact.get("effect_claimed"),
                            fact.get("effect_proven")))[:16]
                        if fact.get("fact_id") != expected_id:
                            raise DevelopmentalWritebackError("durable_candidate_fact_identity_mismatch")
                    else:
                        if (not isinstance(projection, Mapping)
                                or set(projection) != {"schema_version", "source_fact_id", "source_payload_digest",
                                    "source_record_digest", "projected_payload_digest", "projection_digest"}
                                or projection.get("schema_version") not in {
                                    "sentientos.resource_interpretation_projection:v1",
                                    "sentientos.runtime_history_projection:v1",
                                    "sentientos.model_replacement_interpretation_projection:v1",
                                    "sentientos.model_replacement_interpretation_projection:v2",
                                    "sentientos.model_replacement_interpretation_projection:v3",
                                    "sentientos.model_replacement_interpretation_projection:v4",
                                    "sentientos.model_replacement_interpretation_projection:v5",
                                    "sentientos.model_replacement_interpretation_projection:v6",
                                    "sentientos.developmental_history_interpretation_projection:v1",
                                    "sentientos.developmental_history_interpretation_projection:v2",
                                    "sentientos.developmental_history_interpretation_projection:v3",
                                    "sentientos.developmental_history_interpretation_projection:v4"}
                                or (projection.get("schema_version")
                                    == "sentientos.runtime_history_projection:v1"
                                    and not (
                                        (source.get("kind") == "runtime_supervisor"
                                            and subject.get("subject_kind") in {
                                                "chat_process_runtime_generation_observation",
                                                "chat_process_recovery_transition",
                                                "resident_parent_lifecycle_history",
                                                "serving_operation_history"})
                                        or (source.get("kind") == "resource_governor"
                                            and subject.get("subject_kind")
                                                == "chat_process_software_generation_invocation")))
                                or (projection.get("schema_version")
                                    in {"sentientos.model_replacement_interpretation_projection:v1",
                                        "sentientos.model_replacement_interpretation_projection:v2",
                                        "sentientos.model_replacement_interpretation_projection:v3",
                                        "sentientos.model_replacement_interpretation_projection:v4",
                                        "sentientos.model_replacement_interpretation_projection:v5",
                                        "sentientos.model_replacement_interpretation_projection:v6"}
                                    and not (source.get("kind") == "embodiment"
                                        and subject.get("subject_kind")
                                            == "developmental_model_replacement_experiment"
                                        and payload_value.get("run_id") == subject.get("subject_id")
                                        and payload_value.get("current_truth") is False
                                        and payload_value.get("authority") is False))
                                or (projection.get("schema_version") in {
                                        "sentientos.model_replacement_interpretation_projection:v2",
                                        "sentientos.model_replacement_interpretation_projection:v3",
                                        "sentientos.model_replacement_interpretation_projection:v4",
                                        "sentientos.model_replacement_interpretation_projection:v5",
                                        "sentientos.model_replacement_interpretation_projection:v6"}
                                    and not _valid_model_replacement_continuity_assessment(
                                        payload_value.get("continuity_assessment"),
                                        disposition=fact.get("disposition")))
                                or (projection.get("schema_version")
                                    in {"sentientos.developmental_history_interpretation_projection:v1",
                                        "sentientos.developmental_history_interpretation_projection:v2",
                                        "sentientos.developmental_history_interpretation_projection:v3",
                                        "sentientos.developmental_history_interpretation_projection:v4"}
                                    and not (source.get("kind") == "embodiment"
                                        and subject.get("subject_kind")
                                            == "developmental_history_intervention_experiment"
                                        and payload_value.get("run_id") == subject.get("subject_id")
                                        and payload_value.get("current_truth") is False
                                        and payload_value.get("authority") is False
                                        and payload_value.get("learning_established") is False
                                        and payload_value.get("reconstruction_time_is_event_time") is False
                                        and isinstance(payload_value.get("conditions"), list)
                                        and len(payload_value["conditions"]) == 3))
                                or projection.get("source_fact_id") != fact.get("fact_id")
                                or projection.get("source_record_digest") != source.get("digest")
                                or projection.get("projected_payload_digest") != digest(payload_value)
                                or (source.get("schema_version") ==
                                    "sentientos.developmental_model_replacement_run:v2"
                                    and projection.get("schema_version") !=
                                        "sentientos.model_replacement_interpretation_projection:v6")
                                or (projection.get("schema_version") ==
                                    "sentientos.model_replacement_interpretation_projection:v6"
                                    and (source.get("schema_version") not in {
                                            "sentientos.developmental_model_replacement_run:v1",
                                            "sentientos.developmental_model_replacement_run:v2"}
                                        or not _valid_model_replacement_execution_order(
                                            payload_value.get("condition_execution_order"))
                                        or source.get("schema_version") ==
                                            "sentientos.developmental_model_replacement_run:v1"
                                            and tuple(payload_value.get(
                                                "condition_execution_order", ()))
                                                != MODEL_REPLACEMENT_CONDITION_ORDER))):
                            raise DevelopmentalWritebackError("durable_resource_projection_binding_invalid")
                        projection_semantic = dict(projection); claimed_projection = projection_semantic.pop("projection_digest")
                        if claimed_projection != digest(projection_semantic):
                            raise DevelopmentalWritebackError("durable_resource_projection_digest_mismatch")
                        source_payload_digest = str(projection.get("source_payload_digest", ""))
                        if (len(source_payload_digest) != 64
                                or any(character not in "0123456789abcdef" for character in source_payload_digest)):
                            raise DevelopmentalWritebackError("durable_resource_source_payload_digest_invalid")
            admission = self.admission_verifier.recorded_admission(record.admission_id)
            # The recorded admission's configuration digest below binds the
            # exact operation_id. Recovery must not infer that identity again
            # from correlation_id: the public append owner accepts explicit,
            # independently admitted operation identities.
            if (admission.binding_digest != record.admission_binding_digest
                    or admission.effects != EFFECTS or record.principal != PRINCIPAL
                    or admission.principal_id != PRINCIPAL
                    or admission.subject_id != candidate.candidate_id):
                raise DevelopmentalWritebackError("durable_admission_binding_mismatch")
            request_digest = self.admission_configuration_digest(candidate, operation_id=record.operation_id)
            try:
                for effect in EFFECTS:
                    self.admission_verifier.verify(admission, current_sequence=admission.issued_sequence,
                        capability_id=RESIDENT_DEVELOPMENTAL_WRITEBACK, principal_id=PRINCIPAL,
                        effect=effect, subject_id=candidate.candidate_id,
                        request_configuration_digest=request_digest)
            except AdmissionError as exc:
                raise DevelopmentalWritebackError("durable_admission_recovery_rejected") from exc
            raw = WritebackReceipt("", "", record.record_id, record.record_digest,
                candidate.candidate_id, candidate.candidate_digest, record.admission_id,
                record.admission_binding_digest, record.principal, record.operation_id, True)
            receipt_id, receipt_digest = _identity("devreceipt", raw.semantic_payload())
            expected_receipt = replace(raw, receipt_id=receipt_id, receipt_digest=receipt_digest)
            if repair_missing_receipts:
                receipt = self.store.write_receipt(expected_receipt)
            else:
                try:
                    receipt = self.store.get_receipt(receipt_id)
                except DevelopmentalWritebackError as exc:
                    if str(exc) == "stored_payload_missing":
                        raise DevelopmentalWritebackError(
                            "durable_writeback_receipt_missing") from exc
                    raise
                if receipt != expected_receipt:
                    raise DevelopmentalWritebackError("durable_receipt_record_lineage_mismatch")
            recovered.append((record, receipt))
        return tuple(recovered)


def _verify_history_conditioned_candidate(candidate: DevelopmentalCandidate) -> None:
    """Revalidate the exact source-output packet carried by a cognition candidate."""
    provenance = candidate.transformation_provenance
    if not isinstance(provenance, Mapping):
        raise DevelopmentalWritebackError("candidate_transformation_provenance_invalid")
    if provenance.get("kind") == OWNER_COGNITION_FEEDBACK_PROVENANCE_KIND:
        _verify_owner_companion_feedback_candidate(candidate)
        return
    if provenance.get("kind") != COGNITION_LESSON_PROVENANCE_KIND:
        return
    source_text = provenance.get("source_output_text")
    source_request = provenance.get("source_request")
    source_request_keys = (set(source_request)
        if isinstance(source_request, Mapping) else set())
    expected_source_request_keys = {
        "purpose", "prompt_digest", "prompt_size", "model_id",
        "authority_map_digest", "model_artifact_digest", "active_model_identity",
        "caller", "lifecycle_phase", "correlation_id", "expected_output_format",
        "structured_output_schema", "budget", "upstream_evidence", "linkage",
        "allowed_effects", "forbidden_effects", "request_id", "request_digest",
        "raw_prompt_stored", "ephemeral_prompt_handling"}
    if (not isinstance(source_request, Mapping)
            or frozenset(source_request_keys) not in {
                frozenset(expected_source_request_keys),
                frozenset(expected_source_request_keys | {"authority_map_policy_digest"})}
            or source_request.get("purpose") != "resident_developmental_retrieval_cognition"
            or source_request.get("expected_output_format") != "json"
            or source_request.get("structured_output_schema") not in (
                RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1,
                RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1)
            or source_request.get("request_id") != candidate.request_id
            or source_request.get("request_digest") != candidate.request_digest
            or source_request.get("model_id") != candidate.model_id
            or source_request.get("model_artifact_digest") != candidate.model_artifact_digest
            or source_request.get("allowed_effects") != {"local_model_inference": True}
            or source_request.get("forbidden_effects") != {
                "provider_network": False, "tool": False, "memory": False,
                "action": False, "adoption": False, "repository_mutation": False}
            or ("authority_map_policy_digest" in source_request
                and (not isinstance(source_request.get("authority_map_policy_digest"), str)
                    or re.fullmatch(r"[0-9a-f]{64}",
                        source_request["authority_map_policy_digest"]) is None))
            or source_request.get("raw_prompt_stored") is not False):
        raise DevelopmentalWritebackError("cognition_candidate_request_invalid")
    request_semantic = {key: value for key, value in source_request.items()
        if key not in {"request_id", "request_digest", "raw_prompt_stored", "ephemeral_prompt_handling"}}
    request_budget = source_request.get("budget")
    source_schema = source_request.get("structured_output_schema")
    max_output_bytes = (131072
        if source_schema in (RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1) else 4000)
    if (not isinstance(request_budget, Mapping)
            or set(request_budget) != {"max_input_chars", "max_output_chars", "max_new_tokens",
                                      "timeout_seconds", "max_calls_per_correlation"}
            or not isinstance(request_budget.get("max_input_chars"), int)
            or request_budget["max_input_chars"] > 48_000
            or not isinstance(request_budget.get("max_output_chars"), int)
            or request_budget["max_output_chars"] > max_output_bytes
            or not isinstance(request_budget.get("max_new_tokens"), int)
            or request_budget["max_new_tokens"] > 512
            or not isinstance(request_budget.get("timeout_seconds"), (int, float))
            or request_budget["timeout_seconds"] > MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS
            or request_budget.get("max_calls_per_correlation") != 1):
        raise DevelopmentalWritebackError("cognition_candidate_budget_invalid")
    if (digest_payload(request_semantic) != candidate.request_digest
            or candidate.request_id != "lmreq-" + candidate.request_digest[:24]):
        raise DevelopmentalWritebackError("cognition_candidate_request_digest_invalid")
    context = provenance.get("consumed_context")
    upstream = source_request.get("upstream_evidence")
    upstream_context_keys = {
        "snapshot_id": "current_snapshot_id", "snapshot_digest": "current_snapshot_digest",
        "current_projection_id": "current_projection_id",
        "current_projection_digest": "current_projection_digest",
        "current_fact_ids": "current_fact_ids", "record_ids": "retrieved_record_ids",
        "record_digests": "retrieved_record_digests",
        "self_model_projection_present": "self_model_projection_present",
        "self_model_projection_id": "self_model_projection_id",
        "self_model_projection_digest": "self_model_projection_digest",
        "self_model_reconciliation_id": "self_model_reconciliation_id",
        "self_model_reconciliation_digest": "self_model_reconciliation_digest",
        "self_model_reconciliation_generation": "self_model_reconciliation_generation",
        "self_model_source_tick": "self_model_source_tick",
        "self_model_claim_ids": "self_model_claim_ids",
        "self_model_claim_digests": "self_model_claim_digests",
        "epistemic_projection_id": "epistemic_projection_id",
        "epistemic_projection_digest": "epistemic_projection_digest",
        "epistemic_proposition_ids": "epistemic_proposition_ids",
        "epistemic_state_ids": "epistemic_state_ids",
        "epistemic_state_digests": "epistemic_state_digests",
        "epistemic_generations": "epistemic_generations",
        "epistemic_evidence_set_digests": "epistemic_evidence_set_digests",
        "epistemic_projection_schema": "epistemic_projection_schema",
        "epistemic_semantic_status": "epistemic_semantic_status",
        "epistemic_owner_packet_count": "epistemic_owner_packet_count",
        "epistemic_consumed_packet_ids": "epistemic_consumed_packet_ids",
        "epistemic_consumed_packet_digests": "epistemic_consumed_packet_digests",
        "epistemic_omitted_packets": "epistemic_omitted_packets",
        "epistemic_omitted_packets_digest": "epistemic_omitted_packets_digest",
        "epistemic_consumed_packets_digest": "epistemic_consumed_packets_digest",
        "epistemic_projection_context_digest": "epistemic_projection_context_digest",
        "epistemic_prompt_digest": "epistemic_prompt_digest",
        "epistemic_consumed_content_digest": "epistemic_consumed_content_digest",
        "developmental_history_selection": "developmental_history_selection",
    }
    expected_upstream = ({key: context.get(value) for key, value in upstream_context_keys.items()}
        if isinstance(context, Mapping) else {})
    if (not isinstance(upstream, Mapping)
            or any(upstream.get(key) != value for key, value in expected_upstream.items())
            or source_request.get("model_id") != provenance.get("model_id")
            or source_request.get("model_artifact_digest") != provenance.get("model_artifact_digest")):
        raise DevelopmentalWritebackError("cognition_candidate_request_lineage_invalid")
    if (candidate.epistemic_status != "untrusted_history_conditioned_cognition_candidate"
            or provenance.get("candidate_posture")
                != "untrusted_candidate_not_truth_policy_authority_or_adopted_procedure"
            or provenance.get("current_truth") is not False
            or provenance.get("authority") is not False
            or provenance.get("policy") is not False
            or provenance.get("canonical_explicit_user_retention") is not False):
        raise DevelopmentalWritebackError("cognition_candidate_posture_invalid")
    if (not isinstance(source_text, str)
            or len(source_text.encode("utf-8")) > max_output_bytes
            or digest_payload({"output": source_text}) != candidate.output_digest
            or provenance.get("source_output_digest") != candidate.output_digest
            or not isinstance(provenance.get("observation_id"), str)
            or not isinstance(provenance.get("observation_digest"), str)):
        raise DevelopmentalWritebackError("cognition_candidate_source_output_invalid")
    try:
        output = _strict_json_loads(source_text)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise DevelopmentalWritebackError("cognition_candidate_source_output_invalid") from exc
    lesson = provenance.get("lesson_candidate")
    context = provenance.get("consumed_context")
    source_schema = (source_request.get("structured_output_schema")
        if isinstance(source_request, Mapping) else None)
    expected_lesson_fields = (
        _SPLIT_COGNITION_LESSON_FIELDS
            if source_schema in (RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1) else
        _LEGACY_COGNITION_LESSON_FIELDS
        if source_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1
        else frozenset())
    dependency_fields = ( ("evidence_dependencies",)
        if source_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_V1 else (
            "descriptive_evidence_dependencies",
            "prescriptive_evidence_dependencies"))
    dependencies = ([lesson.get(field) for field in dependency_fields]
        if isinstance(lesson, Mapping) else None)
    contradictions = lesson.get("possible_contradiction_ids") if isinstance(lesson, Mapping) else None
    consumed_ids: set[str] = set()
    if isinstance(context, Mapping):
        for key in ("retrieved_record_ids", "current_fact_ids", "self_model_claim_ids",
                    "epistemic_consumed_packet_ids"):
            values = context.get(key, ())
            if isinstance(values, (list, tuple)) and all(isinstance(value, str) for value in values):
                consumed_ids.update(values)
    if (not isinstance(output, dict) or set(output) != {"conclusion", "lesson_candidate"}
            or output.get("conclusion") != provenance.get("conclusion")
            or output.get("lesson_candidate") != lesson
            or not isinstance(lesson, Mapping)
            or not expected_lesson_fields
            or frozenset(lesson) != expected_lesson_fields
            or candidate.interpretation != lesson.get(
                "descriptive_observation", lesson.get("statement"))
            or (source_schema in (RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA,
                    RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA_SPLIT_V1)
                and not (isinstance(lesson.get("prescriptive_candidate"), str)
                    and bool(lesson.get("prescriptive_candidate"))
                    or source_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA
                        and lesson.get("prescriptive_candidate") is None))
            or candidate.uncertainty != lesson.get("uncertainty")
            or not isinstance(dependencies, list)
            or any(not isinstance(rows, list)
                or not (len(rows) == 0
                    if source_schema == RESIDENT_COGNITION_LESSON_OUTPUT_SCHEMA
                        and lesson.get("prescriptive_candidate") is None
                        and field == "prescriptive_evidence_dependencies"
                    else 1 <= len(rows) <= 8)
                or any(not isinstance(value, str) for value in rows)
                or len(set(rows)) != len(rows)
                or not set(rows).issubset(consumed_ids)
                for field, rows in zip(dependency_fields, dependencies))
            or not isinstance(contradictions, list) or len(contradictions) > 8
            or any(not isinstance(value, str) for value in contradictions)
            or len(set(contradictions)) != len(contradictions)
            or not set(contradictions).issubset(consumed_ids)
            or not isinstance(context, Mapping)
            or not ((context.get("condition_id") == "with-history"
                    and context.get("developmental_projection_present") is True
                    and bool(context.get("retrieved_record_ids")))
                or (context.get("condition_id") ==
                    "durable-learning-history-withheld"
                    and context.get("developmental_projection_present") is False
                    and not context.get("retrieved_record_ids")
                    and not context.get("retrieved_record_digests")))):
        raise DevelopmentalWritebackError("cognition_candidate_lineage_invalid")


def _verify_owner_companion_feedback_candidate(
        candidate: DevelopmentalCandidate) -> None:
    provenance = candidate.transformation_provenance
    feedback = provenance.get("feedback")
    source_request = provenance.get("source_request_binding")
    if (set(provenance) != {"kind", "feedback", "source_request_binding", "model_id",
            "model_artifact_digest", "candidate_posture", "current_truth",
            "authority", "policy", "canonical_explicit_user_retention"}
            or not isinstance(feedback, Mapping)
            or set(feedback) != {"schema_version", "failure_code",
                "source_observation", "source_observation_digest",
                "source_receipt_id", "source_receipt_digest",
                "source_output_digest", "history_allowlist_digest",
                "history_allowlist_count", "decision_validation_status",
                "decision_validation_error_code", "raw_response_digest",
                "decision_qualified", "current_truth", "authority", "policy",
                "canonical_explicit_user_retention"}
            or not isinstance(source_request, Mapping)
            or provenance.get("candidate_posture")
                != "owner_verified_historical_performance_not_world_truth"
            or any(provenance.get(key) is not False for key in (
                "current_truth", "authority", "policy",
                "canonical_explicit_user_retention"))
            or feedback.get("schema_version")
                != "sentientos.owner_cognition_feedback:v1"
            or feedback.get("failure_code")
                != OWNER_COGNITION_FEEDBACK_FAILURE_CODE
            or feedback.get("decision_validation_status")
                != "rejected_invalid_output"
            or feedback.get("decision_validation_error_code")
                != OWNER_COGNITION_FEEDBACK_FAILURE_CODE
            or any(feedback.get(key) is not False for key in (
                "decision_qualified", "current_truth", "authority", "policy",
                "canonical_explicit_user_retention"))
            or type(feedback.get("history_allowlist_count")) is not int
            or feedback.get("history_allowlist_count") != 0
            or not isinstance(feedback.get("source_observation"), Mapping)
            or not isinstance(feedback.get("source_observation_digest"), str)
            or digest_payload(dict(feedback["source_observation"]))
                != feedback.get("source_observation_digest")
            or not isinstance(feedback.get("raw_response_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                feedback["raw_response_digest"]) is None):
        raise DevelopmentalWritebackError(
            "owner_cognition_feedback_candidate_invalid")
    observation = feedback["source_observation"]
    retrieved_ids = observation.get("retrieved_record_ids")
    retrieved_digests = observation.get("retrieved_record_digests")
    expected_observation_fields = {
        "observation_id", "observation_digest", "condition_id", "request_id",
        "request_digest", "inference_receipt_id", "inference_receipt_digest",
        "output_digest", "current_snapshot_id", "current_snapshot_digest",
        "retrieved_record_ids", "retrieved_record_digests"}
    expected_request_binding_fields = {
        "schema_version", "request_id", "request_digest", "purpose",
        "prompt_digest", "prompt_size", "model_id", "model_artifact_digest",
        "active_model_identity_digest", "authority_map_digest",
        "authority_map_policy_digest", "caller", "lifecycle_phase",
        "correlation_id", "expected_output_format",
        "structured_output_schema_digest", "budget_digest",
        "upstream_evidence_digest", "linkage_digest", "allowed_effects",
        "forbidden_effects_digest"}
    request_digest_fields = (
        "prompt_digest", "active_model_identity_digest",
        "structured_output_schema_digest", "budget_digest",
        "upstream_evidence_digest", "linkage_digest",
        "forbidden_effects_digest")
    if (set(observation) != expected_observation_fields
            or set(source_request) != expected_request_binding_fields
            or source_request.get("schema_version")
                != "sentientos.owner_cognition_request_binding:v1"
            or source_request.get("request_id") != candidate.request_id
            or source_request.get("request_digest") != candidate.request_digest
            or not isinstance(source_request.get("purpose"), str)
                or not source_request["purpose"]
            or any(not isinstance(source_request.get(key), str)
                or re.fullmatch(r"[0-9a-f]{64}", source_request[key]) is None
                for key in request_digest_fields)
            or type(source_request.get("prompt_size")) is not int
            or source_request["prompt_size"] < 0
            or source_request.get("model_id") != candidate.model_id
            or source_request.get("model_artifact_digest")
                != candidate.model_artifact_digest
            or not isinstance(source_request.get("authority_map_digest"), str)
            or source_request.get("authority_map_policy_digest") is not None
                and (not isinstance(source_request.get(
                        "authority_map_policy_digest"), str)
                    or re.fullmatch(r"[0-9a-f]{64}", source_request[
                        "authority_map_policy_digest"]) is None)
            or any(not isinstance(source_request.get(key), str)
                or not source_request[key] for key in (
                    "caller", "lifecycle_phase", "correlation_id"))
            or source_request.get("expected_output_format") != "json"
            or source_request.get("allowed_effects")
                != {"local_model_inference": True}
            or not isinstance(source_request.get("forbidden_effects_digest"), str)
            or not isinstance(observation.get("observation_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                observation["observation_digest"]) is None
            or observation.get("observation_id") != "devcog-"
                + observation["observation_digest"][7:31]
            or observation.get("condition_id") != "history_withheld"
            or observation.get("current_snapshot_id") != candidate.snapshot_id
            or observation.get("current_snapshot_digest") != candidate.snapshot_digest
            or observation.get("request_id") != candidate.request_id
            or observation.get("request_digest") != candidate.request_digest
            or observation.get("inference_receipt_id")
                != candidate.inference_receipt_id
            or observation.get("inference_receipt_digest")
                != candidate.inference_receipt_digest
            or observation.get("output_digest") != candidate.output_digest
            or not isinstance(retrieved_ids, list) or retrieved_ids
            or not isinstance(retrieved_digests, list) or retrieved_digests
            or feedback.get("history_allowlist_digest")
                != digest_payload({"record_ids": retrieved_ids,
                    "record_digests": retrieved_digests})
            or provenance.get("model_id") != candidate.model_id
            or provenance.get("model_artifact_digest")
                != candidate.model_artifact_digest
            or feedback.get("source_receipt_id") != candidate.inference_receipt_id
            or feedback.get("source_receipt_digest")
                != candidate.inference_receipt_digest
            or feedback.get("source_output_digest") != candidate.output_digest
            or candidate.interpretation != OWNER_COGNITION_FEEDBACK_INTERPRETATION
            or candidate.uncertainty != "low"
            or candidate.epistemic_status
                != "owner_verified_cognition_performance_feedback"
            or candidate.selected_fact_ids or candidate.selected_facts
            or candidate.selected_sources):
        raise DevelopmentalWritebackError(
            "owner_cognition_feedback_lineage_invalid")
    empty_selection = {"snapshot_id": candidate.snapshot_id,
        "snapshot_digest": candidate.snapshot_digest,
        "facts": [], "sources": [], "conflicts": []}
    if _identity("devsel", empty_selection) != (
            candidate.selection_id, candidate.selection_digest):
        raise DevelopmentalWritebackError(
            "owner_cognition_feedback_selection_identity_invalid")


def measure_changed_cognition(*, with_record: CognitionObservation, without_record: CognitionObservation,
                              expected_record_ids: Sequence[str]) -> ChangedCognitionMeasurement:
    expected = tuple(expected_record_ids)
    if not expected or with_record.retrieved_record_ids != expected or without_record.retrieved_record_ids or with_record.condition_id == without_record.condition_id:
        raise DevelopmentalWritebackError("controlled_measurement_conditions_invalid")
    payload = {"with_record":asdict(with_record),"without_record":asdict(without_record),"compared_fields":["downstream_cognition_id","downstream_cognition_digest"],"observable_difference":with_record.downstream_cognition_digest != without_record.downstream_cognition_digest}
    mid, digest = _identity("devmeasure", payload)
    return ChangedCognitionMeasurement(mid, digest, asdict(with_record), asdict(without_record), ("downstream_cognition_id","downstream_cognition_digest"), bool(payload["observable_difference"]))
