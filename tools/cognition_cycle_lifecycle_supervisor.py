"""Build digest-bound policies for a staged Boolean cognition cycle.

This module contains protocol planning, history-policy construction,
checkpoint accounting, and a root-only process bridge for the fixed lifecycle.
Every child launch still uses one fixed OS-separated request at a time.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import os
import re
import secrets
import stat
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Callable

from tools.cognition_cycle_paths import BASE_ROOT, cycle_root, cycle_run_id

from tools.boolean_procedure_cycle_strategy_policy import (
    SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
    build_cycle_strategy_policy,
    build_cycle_strategy_seed_policy,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_ARM_CONDITION_V3,
    TREATMENT_ARM_CONDITION_V4,
    TREATMENT_ARM_CONDITION_V5,
    TREATMENT_ARM_CONDITION_V6,
    TREATMENT_BINDING_SCHEMA_V6,
    FAILURE_CONFLICT_TREATMENT_IDS,
    build_cycle_treatment_binding,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    TREATMENT_ARM_CONDITION,
    current_treatment_search_implementation_digest,
)
from tools.cognition_cycle_os_boundary_contract import (
    FAILURE_CONFLICT_V3_ARMS,
    FAILURE_CONFLICT_CACHE_V6_ARMS,
    FAIL_FAST_V4_ARMS,
    PROCEDURE_HISTORY_V2_ARMS,
    SHARED_PREFIX_V5_ARMS,
)
from tools.prepare_cognition_cycle_cohort import (
    COHORT_FAMILIES,
    CYCLE_CONDITIONS,
    MAX_TARGET_TASKS_PER_GENERATION,
    MIN_TARGET_TASKS_PER_GENERATION,
    SEQUENCE_COHORT_FAMILY,
    SEQUENCE_BALANCED_TASKS_PER_GENERATION,
    TEXT_COHORT_FAMILY,
    TEXT_PROFILE_DEPTHS,
    TARGET_TASKS_PER_GENERATION,
    boolean_procedure_task_digest,
    cycle_task_profile_digest,
    sequence_target_depth_schedule,
)
from tools.score_boolean_procedure_cycle_packets import (
    current_implementation_file_digests,
    current_scorer_software_digest,
    _select_cumulative_history,
    _select_seed_history,
)
from tools import score_boolean_procedure_cycle_independent as cycle_scorer
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_FAILURE_CODE = re.compile(
    r"(?:cycle_oracle|cycle_custodian|cycle_treatment|binary_runner|baseline|"
    r"binary_history_freeze|binary_history_overlap)_[a-z0-9_]+"
    r"(?::sha256:[0-9a-f]{64})?\Z")
_PUBLIC_ERROR_MESSAGE = re.compile(r"[a-z0-9_:-]{1,120}\Z")
_COMPOSITE_CHILD_FAILURE = re.compile(
    r"(?P<error>cycle_supervisor_child_process_"
        r"(?:failed|failure_receipt_present)):"
    r"(?P<failure_code>(?:cycle_oracle|cycle_custodian|cycle_treatment|"
        r"binary_runner|baseline|binary_history_freeze|"
        r"binary_history_overlap)_[a-z0-9_]+)"
    r"(?::sha256:[0-9a-f]{64})?:sha256:[0-9a-f]{64}\Z")
_COMPOSITE_UNCLASSIFIED_CHILD_FAILURE = re.compile(
    r"(?P<error>cycle_supervisor_child_process_"
        r"(?:failed|failure_receipt_present)):unclassified:"
    r"sha256:[0-9a-f]{64}\Z")
_RESULT_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.result\.json\Z")
_REQUEST_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_ORACLE_REQUEST_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.json\Z")
_MANIFEST_SCHEMA = "sentientos.boolean_cycle_lifecycle_protocol:v1"
# A full 16-task, 10-condition, three-generation cycle can bind tens of
# thousands of isolated process receipts. Keep the root-only checkpoint
# bounded, but large enough for that declared maximum-size protocol.
MAX_LIFECYCLE_CHECKPOINT_FILE_BYTES = 32 * 1024 * 1024
MAX_CANDIDATE_EVALUATIONS = 5_000_000
LIFECYCLE_STAGES = (
    "source_cohort_prepared",
    "source_cohort_closed",
    "source_archive_published",
    "confirmatory_cohorts_prepared",
    "strategy_seed_closed",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
EXTERNAL_SOURCE_LIFECYCLE_STAGES = (
    "external_source_verified",
    "external_source_archive_published",
    "confirmatory_cohorts_prepared",
    "strategy_seed_closed",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
TREATMENT_LIFECYCLE_STAGES = tuple(
    stage for base_stage in LIFECYCLE_STAGES
    for stage in ((base_stage, "stitch_treatment_" + base_stage)
        if base_stage.startswith("generation_") and base_stage.endswith("_closed")
        else (base_stage,)))
PROCEDURE_HISTORY_LIFECYCLE_STAGES = tuple(
    stage for base_stage in LIFECYCLE_STAGES
    for stage in ((base_stage, "procedure_history_" + base_stage)
        if base_stage.startswith("generation_") and base_stage.endswith("_closed")
        else (base_stage,)))
FAILURE_CONFLICT_LIFECYCLE_STAGES = (
    "failure_conflict_preflight_passed",
    "failure_conflict_cohort_frozen",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
FAILURE_CONFLICT_CACHE_ABLATION_LIFECYCLE_STAGES = (
    "failure_conflict_cache_ablation_preflight_passed",
    "failure_conflict_cache_ablation_cohort_frozen",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
FAIL_FAST_SUPPORT_LIFECYCLE_STAGES = (
    "fail_fast_support_preflight_passed",
    "fail_fast_support_cohort_frozen",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
SHARED_PREFIX_SUPPORT_LIFECYCLE_STAGES = (
    "shared_prefix_support_preflight_passed",
    "shared_prefix_support_cohort_frozen",
    "generation_0_closed",
    "generation_1_closed",
    "generation_2_closed",
    "lifecycle_reduced",
)
TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT = 1_000
TREATMENT_MAX_ATTEMPTS_PER_TASK = 100
TREATMENT_MAX_CANDIDATE_EVALUATIONS_PER_TASK = (
    TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT
    * TREATMENT_MAX_ATTEMPTS_PER_TASK)
PROCEDURE_HISTORY_CANDIDATE_EVALUATIONS_PER_ATTEMPT = 4_096
PROCEDURE_HISTORY_MAX_CANDIDATE_EVALUATIONS_PER_TASK = (
    PROCEDURE_HISTORY_CANDIDATE_EVALUATIONS_PER_ATTEMPT
    * TREATMENT_MAX_ATTEMPTS_PER_TASK)
DEFAULT_CUSTODIAN_ACTION_TIMEOUT_SECONDS = 900
CONFIRMATORY_PREPARE_TIMEOUT_SECONDS = 1800
ROOT = cycle_root()
PRIVATE = ROOT / "private"
PROCESS_COSTS = PRIVATE / "runtime-process-costs"
PROCESS_FAILURES = PRIVATE / "runtime-process-failures"
INBOX = ROOT / "inbox"
RESPONSES = ROOT / "responses"
SCORES = ROOT / "scores"
CUSTODIAN = "sentient-custodian"
ORACLE = "sentient-oracle"
SEALED_GROUP = "sentient-cycle-sealed"
LIBRARY_GROUP = "sentient-cycle-library"


def _library_inventory_output_type(target_family: str) -> str:
    """Bind the answer-free learned procedure inventory to target semantics."""
    if target_family == SEQUENCE_COHORT_FAMILY:
        return "text"
    if target_family == TEXT_COHORT_FAMILY:
        return "boolean"
    raise CognitionCycleLifecycleError(
        "cycle_supervisor_target_family_invalid")


def _public_lifecycle_error_message(message: str) -> str:
    """Expose only bounded error codes, never child output or private paths."""
    if _PUBLIC_ERROR_MESSAGE.fullmatch(message):
        return message
    match = _COMPOSITE_CHILD_FAILURE.fullmatch(message)
    if match is not None:
        return f"{match['error']}:{match['failure_code']}"
    match = _COMPOSITE_UNCLASSIFIED_CHILD_FAILURE.fullmatch(message)
    if match is not None:
        return f"{match['error']}:unclassified"
    return "cycle_supervisor_lifecycle_failed"


def _valid_runtime_request_name(*, role: str, request_name: Any) -> bool:
    if not isinstance(request_name, str):
        return False
    if role == "oracle":
        return (_ORACLE_REQUEST_NAME.fullmatch(request_name) is not None
            or request_name == "source-seed-close.json")
    return role in {"runner", "treatment-runner", "custodian"} \
        and _REQUEST_NAME.fullmatch(request_name) is not None


def _validate_runner_request_payload(*, arm_condition: str,
        payload: Mapping[str, Any]) -> None:
    """Enforce the runner's three fixed request shapes at the trust boundary."""
    action = payload.get("action") if isinstance(payload, Mapping) else None
    if (isinstance(payload, Mapping)
            and payload.get("schema_version") ==
                "sentientos.binary_policy_history_runner_request:v1"):
        common = {"schema_version", "action", "arm_condition",
            "protocol_digest", "scorer_software_digest", "signing_key_id",
            "task_digest", "task_family_id",
            "policy_selection_receipt_digest", "oracle_public_key_hex"}
        if action == "begin":
            expected = common | {"candidates", "acquisition_probe_pool",
                "selected_query_policy_id"}
            optional = {"max_feedback_labels"}
        elif action == "advance":
            expected = common | {"session", "feedback_packet"}
            optional = set()
        else:
            expected = set()
            optional = set()
        if (not expected or not expected <= set(payload)
                or not set(payload) <= expected | optional
                or arm_condition not in {"no-history", "static-relevant",
                    "cumulative-relevant", "irrelevant-history"}
                or payload.get("arm_condition") != arm_condition):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_request_fields_invalid")
        if (action == "begin" and "max_feedback_labels" in payload
                and (type(payload["max_feedback_labels"]) is not int
                    or payload["max_feedback_labels"] < 0
                    or not isinstance(payload.get("acquisition_probe_pool"), list)
                    or payload["max_feedback_labels"] > len(
                        payload["acquisition_probe_pool"]))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_request_fields_invalid")
        return
    common = {"schema_version", "action", "arm_condition", "protocol_digest",
        "scorer_software_digest", "signing_key_id", "acquisition_release_digest",
        "strategy_policy_digest"}
    if action == "propose":
        expected = common | {"acquisition_release", "oracle_public_key_hex",
            "strategy_policy", "strategy_policy_attestation",
            "max_candidate_evaluations"}
    elif action == "qualification_feedback":
        expected = common | {"task_digest", "oracle_public_key_hex", "score",
            "attestation"}
    elif action == "retained_candidate":
        expected = common | {"task_digest"}
    else:
        expected = set()
    if (not expected or set(payload) != expected
            or payload.get("arm_condition") != arm_condition):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_runner_request_fields_invalid")


def _validate_treatment_runner_request_payload(*, treatment_id: str,
        payload: Mapping[str, Any]) -> None:
    """Enforce exact treatment runner packets at the custodian boundary."""
    common = {"schema_version", "action", "treatment_id", "protocol_digest",
        "scorer_software_digest", "signing_key_id", "acquisition_release_digest",
        "treatment_binding", "treatment_attestation", "oracle_public_key_hex"}
    action = payload.get("action") if isinstance(payload, Mapping) else None
    if action == "propose":
        expected = common | {"acquisition_release", "max_candidate_evaluations"}
        if treatment_id in {"retained_procedure", "retained_static",
                "retained_cumulative"}:
            expected.add("library_inventory")
        elif treatment_id == "stitch_abstraction":
            expected.add("stitch_template")
    elif action == "qualification_feedback":
        expected = common | {"task_digest", "score", "attestation"}
    else:
        expected = set()
    if (not expected or set(payload) != expected
            or payload.get("schema_version") !=
                "sentientos.boolean_procedure_cycle_treatment_request:v1"
            or payload.get("treatment_id") != treatment_id
            or treatment_id not in _TREATMENT_SLUGS):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_runner_request_fields_invalid")


def _validate_binary_runner_output_packet(*, packet: Mapping[str, Any],
        arm_condition: str, request: Mapping[str, Any]) -> None:
    fields = {"schema_version", "action", "arm_condition", "task_digest",
        "protocol_digest", "scorer_software_digest", "signing_key_id",
        "policy_selection_receipt_digest", "status", "session",
        "feedback_request", "response", "acquisition_receipt",
        "target_output_value_accessed", "authority", "packet_digest"}
    semantic = {key: value for key, value in packet.items()
        if key != "packet_digest"} if isinstance(packet, Mapping) else {}

    def has_raw_answer(value: Any) -> bool:
        if isinstance(value, Mapping):
            return any(key in {"target_output", "raw_target_output",
                    "target_answer", "heldout_answer", "heldout_answers"}
                or has_raw_answer(item) for key, item in value.items())
        if isinstance(value, list):
            return any(has_raw_answer(item) for item in value)
        return False

    pending = isinstance(packet, Mapping) and packet.get("status") == (
        "feedback_pending")
    if (not isinstance(packet, Mapping) or set(packet) != fields
            or packet.get("schema_version") !=
                "sentientos.binary_policy_history_runner_output:v1"
            or packet.get("action") != request.get("action")
            or packet.get("arm_condition") != arm_condition
            or packet.get("task_digest") != request.get("task_digest")
            or packet.get("protocol_digest") != request.get("protocol_digest")
            or packet.get("scorer_software_digest")
                != request.get("scorer_software_digest")
            or packet.get("signing_key_id") != request.get("signing_key_id")
            or packet.get("policy_selection_receipt_digest")
                != request.get("policy_selection_receipt_digest")
            or not isinstance(packet.get("session"), Mapping)
            or packet.get("target_output_value_accessed") is not False
            or packet.get("authority") is not False
            or packet.get("packet_digest") != _digest(semantic)
            or has_raw_answer(packet)
            or (pending and (not isinstance(packet.get("feedback_request"),
                    Mapping) or packet.get("response") is not None
                    or packet.get("acquisition_receipt") is not None))
            or (not pending and (packet.get("feedback_request") is not None
                    or not isinstance(packet.get("response"), Mapping)
                    or not isinstance(packet.get("acquisition_receipt"),
                        Mapping)))):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_binary_runner_packet_invalid")


_RUNNER_SLUGS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
    "no-history": "baseline-none",
    "static-relevant": "baseline-static",
    "cumulative-relevant": "baseline-cumulative",
    "irrelevant-history": "baseline-irrelevant",
}
_TREATMENT_SLUGS = {
    "primitive": "treat-primitive",
    "retained_procedure": "lib-treat-retained",
    "stitch_abstraction": "treat-stitch",
    **PROCEDURE_HISTORY_V2_ARMS,
    **FAILURE_CONFLICT_V3_ARMS,
    **FAILURE_CONFLICT_CACHE_V6_ARMS,
    **FAIL_FAST_V4_ARMS,
    **SHARED_PREFIX_V5_ARMS,
}
_TREATMENT_ARM_CONDITION = {
    "primitive": "no-library-no-history",
    "retained_procedure": "library-no-history",
    "stitch_abstraction": "ordinary-exposure",
}
_TREATMENT_ARM_CONDITION_ALL = {
    **_TREATMENT_ARM_CONDITION, **TREATMENT_ARM_CONDITION_V2,
    **TREATMENT_ARM_CONDITION_V3, **TREATMENT_ARM_CONDITION_V4,
    **TREATMENT_ARM_CONDITION_V5, **TREATMENT_ARM_CONDITION_V6}


class CognitionCycleLifecycleError(ValueError):
    """A lifecycle plan is not bound to the frozen cycle protocol."""


def _seal_checkpoint(semantic: Mapping[str, Any]) -> dict[str, Any]:
    return {**dict(semantic), "state_digest": _digest(semantic)}


def _validate_checkpoint_value(*, checkpoint: Any) -> dict[str, Any]:
    legacy_fields = {"schema_version", "protocol_digest", "completed_stages",
        "stage_evidence_digests", "process_cost", "authority", "state_digest"}
    current_fields = legacy_fields | {"stage_process_cost_receipts",
        "legacy_unbound_process_count"}
    planned_fields = current_fields | {"stage_plan"}
    fields = set(checkpoint) if isinstance(checkpoint, Mapping) else set()
    if (not isinstance(checkpoint, Mapping)
            or fields not in (legacy_fields, current_fields, planned_fields)
            or checkpoint.get("schema_version")
                not in {"sentientos.boolean_cycle_lifecycle_checkpoint:v1",
                    "sentientos.boolean_cycle_lifecycle_checkpoint:v2",
                    "sentientos.boolean_cycle_lifecycle_checkpoint:v3"}
            or (checkpoint.get("schema_version")
                    == "sentientos.boolean_cycle_lifecycle_checkpoint:v1"
                and fields != legacy_fields)
            or (checkpoint.get("schema_version")
                    == "sentientos.boolean_cycle_lifecycle_checkpoint:v2"
                and fields != current_fields)
            or (checkpoint.get("schema_version")
                    == "sentientos.boolean_cycle_lifecycle_checkpoint:v3"
                and fields != planned_fields)
            or not isinstance(checkpoint.get("protocol_digest"), str)
            or _DIGEST.fullmatch(checkpoint["protocol_digest"]) is None
            or checkpoint.get("authority") is not False
            or checkpoint.get("state_digest") != _digest({
                key: value for key, value in checkpoint.items()
                if key != "state_digest"})):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_invalid")
    completed = checkpoint.get("completed_stages")
    evidence = checkpoint.get("stage_evidence_digests")
    cost = checkpoint.get("process_cost")
    stage_plan = checkpoint.get("stage_plan", list(LIFECYCLE_STAGES))
    receipt_stages = checkpoint.get("stage_process_cost_receipts", {})
    legacy_unbound = checkpoint.get("legacy_unbound_process_count", 0)
    if (not isinstance(receipt_stages, Mapping)
            or type(legacy_unbound) is not int or legacy_unbound < 0):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_invalid")
    if (not isinstance(completed, list)
            or not isinstance(stage_plan, list)
            or not stage_plan
            or len(stage_plan) > 20
            or any(not isinstance(stage, str)
                or re.fullmatch(r"[a-z][a-z0-9_]{0,79}", stage) is None
                for stage in stage_plan)
            or len(set(stage_plan)) != len(stage_plan)
            or tuple(stage_plan) not in {tuple(LIFECYCLE_STAGES),
                tuple(EXTERNAL_SOURCE_LIFECYCLE_STAGES),
                tuple(TREATMENT_LIFECYCLE_STAGES),
                tuple(PROCEDURE_HISTORY_LIFECYCLE_STAGES),
                tuple(FAILURE_CONFLICT_LIFECYCLE_STAGES),
                tuple(FAILURE_CONFLICT_CACHE_ABLATION_LIFECYCLE_STAGES),
                tuple(FAIL_FAST_SUPPORT_LIFECYCLE_STAGES),
                tuple(SHARED_PREFIX_SUPPORT_LIFECYCLE_STAGES)}
            or len(completed) > len(stage_plan)
            or completed != stage_plan[:len(completed)]
            or not isinstance(evidence, Mapping)
            or set(evidence) != set(completed)
            or (checkpoint.get("schema_version") in {
                    "sentientos.boolean_cycle_lifecycle_checkpoint:v2",
                    "sentientos.boolean_cycle_lifecycle_checkpoint:v3"}
                and (set(receipt_stages) != set(completed)
                    or sum(len(value) for value in receipt_stages.values()
                        if isinstance(value, list)) + legacy_unbound
                        != cost.get("process_count")))
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in evidence.values())
            or not isinstance(cost, Mapping)
            or set(cost) != {"process_count", "wall_clock_ns", "cpu_time_ns",
                "cpu_measurement_count", "peak_memory_bytes",
                "peak_memory_measurement_count"}
            or any(type(value) is not int or value < 0
                for value in cost.values())):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_invalid")
    seen_receipts: set[str] = set()
    for stage, refs in receipt_stages.items():
        if stage not in completed or not isinstance(refs, list):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_checkpoint_invalid")
        for ref in refs:
            if (not isinstance(ref, Mapping)
                    or set(ref) != {"request_digest", "record_digest"}
                    or any(not isinstance(ref.get(key), str)
                        or _DIGEST.fullmatch(ref[key]) is None
                        for key in ("request_digest", "record_digest"))
                    or ref["request_digest"] in seen_receipts):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_checkpoint_invalid")
            seen_receipts.add(ref["request_digest"])
    return dict(checkpoint)


def new_lifecycle_checkpoint(*, protocol_digest: str,
        stage_plan: Sequence[str] = LIFECYCLE_STAGES) -> dict[str, Any]:
    """Create an answer-free, serializable lifecycle progress checkpoint."""
    if not isinstance(protocol_digest, str) or _DIGEST.fullmatch(
            protocol_digest) is None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_protocol_digest_invalid")
    plan = list(stage_plan)
    if (not plan or len(plan) > 20
            or any(not isinstance(stage, str)
                or re.fullmatch(r"[a-z][a-z0-9_]{0,79}", stage) is None
                for stage in plan)
            or len(set(plan)) != len(plan)
            or tuple(plan) not in {tuple(LIFECYCLE_STAGES),
                tuple(EXTERNAL_SOURCE_LIFECYCLE_STAGES),
                tuple(TREATMENT_LIFECYCLE_STAGES),
                tuple(PROCEDURE_HISTORY_LIFECYCLE_STAGES),
                    tuple(FAILURE_CONFLICT_LIFECYCLE_STAGES),
                    tuple(FAILURE_CONFLICT_CACHE_ABLATION_LIFECYCLE_STAGES),
                    tuple(FAIL_FAST_SUPPORT_LIFECYCLE_STAGES),
                    tuple(SHARED_PREFIX_SUPPORT_LIFECYCLE_STAGES)}):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stage_plan_invalid")
    return _seal_checkpoint({
        "schema_version": "sentientos.boolean_cycle_lifecycle_checkpoint:v3",
        "protocol_digest": protocol_digest,
        "stage_plan": plan,
        "completed_stages": [],
        "stage_evidence_digests": {},
        "stage_process_cost_receipts": {},
        "legacy_unbound_process_count": 0,
        "process_cost": {"process_count": 0, "wall_clock_ns": 0,
            "cpu_time_ns": 0, "cpu_measurement_count": 0,
            "peak_memory_bytes": 0, "peak_memory_measurement_count": 0},
        "authority": False,
    })


def advance_lifecycle_checkpoint(*, checkpoint: Mapping[str, Any],
        stage: str, evidence_digest: str,
        process_measurements: Sequence[Mapping[str, Any]] = ()
        ) -> dict[str, Any]:
    """Advance exactly one stage after its evidence and process costs exist.

    The ordered stage list forces both strategy-seed close and each target
    generation close before any later stage can be recorded.
    """
    checkpoint = _validate_checkpoint_value(checkpoint=checkpoint)
    completed = checkpoint["completed_stages"]
    evidence = checkpoint["stage_evidence_digests"]
    cost = checkpoint["process_cost"]
    stage_plan = checkpoint.get("stage_plan", list(LIFECYCLE_STAGES))
    if len(completed) >= len(stage_plan):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_lifecycle_already_complete")
    expected_stage = stage_plan[len(completed)]
    if stage != expected_stage:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stage_order_invalid")
    if not isinstance(evidence_digest, str) or _DIGEST.fullmatch(
            evidence_digest) is None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stage_evidence_invalid")
    totals = dict(cost)
    for measurement in process_measurements:
        if not isinstance(measurement, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        wall = measurement.get("wall_clock_ns")
        cpu = measurement.get("cpu_time_ns")
        peak = measurement.get("peak_memory_bytes")
        if (type(wall) is not int or wall < 0
                or (cpu is not None and (type(cpu) is not int or cpu < 0))
                or (peak is not None and (type(peak) is not int or peak < 0))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        if set(measurement) != {"wall_clock_ns", "cpu_time_ns",
                "peak_memory_bytes", "receipt_ref"}:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_receipt_binding_invalid")
        totals["process_count"] += 1
        totals["wall_clock_ns"] += wall
        if cpu is not None:
            totals["cpu_time_ns"] += cpu
            totals["cpu_measurement_count"] += 1
        if peak is not None:
            totals["peak_memory_bytes"] = max(totals["peak_memory_bytes"], peak)
            totals["peak_memory_measurement_count"] += 1
    next_evidence = {**dict(evidence), stage: evidence_digest}
    prior_receipts = checkpoint.get("stage_process_cost_receipts", {})
    next_receipts = {key: list(prior_receipts.get(key, ()))
        for key in completed}
    legacy_unbound_count = checkpoint.get("legacy_unbound_process_count",
        cost["process_count"] if checkpoint.get("schema_version")
            == "sentientos.boolean_cycle_lifecycle_checkpoint:v1" else 0)
    current_receipts: list[dict[str, str]] = []
    seen_receipts = {ref["request_digest"] for values in next_receipts.values()
        for ref in values}
    for measurement in process_measurements:
        receipt_ref = measurement.get("receipt_ref")
        if (not isinstance(receipt_ref, Mapping)
                or set(receipt_ref) != {"request_digest", "record_digest"}
                or any(not isinstance(receipt_ref.get(key), str)
                    or _DIGEST.fullmatch(receipt_ref[key]) is None
                    for key in ("request_digest", "record_digest"))
                or receipt_ref["request_digest"] in seen_receipts):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_receipt_binding_invalid")
        seen_receipts.add(receipt_ref["request_digest"])
        current_receipts.append(dict(receipt_ref))
    next_receipts[stage] = current_receipts
    semantic = {key: value for key, value in checkpoint.items()
        if key != "state_digest"}
    return _seal_checkpoint({**semantic,
        "schema_version": ("sentientos.boolean_cycle_lifecycle_checkpoint:v3"
            if "stage_plan" in checkpoint else
            "sentientos.boolean_cycle_lifecycle_checkpoint:v2"),
        "completed_stages": [*completed, stage],
        "stage_evidence_digests": next_evidence,
        "stage_process_cost_receipts": next_receipts,
        "legacy_unbound_process_count": legacy_unbound_count,
        "process_cost": totals})


def _require_root_wsl() -> tuple[int, int]:
    if os.name != "posix" or not hasattr(os, "geteuid") \
            or os.geteuid() != 0:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_root_wsl_required")
    import grp
    import pwd
    try:
        custodian_uid = pwd.getpwnam(CUSTODIAN).pw_uid
        sealed_gid = grp.getgrnam(SEALED_GROUP).gr_gid
    except KeyError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_os_identity_unavailable") from exc
    return custodian_uid, sealed_gid


def _validate_checkpoint_file(*, path: Path, custodian_uid: int,
        sealed_gid: int) -> dict[str, Any]:
    descriptor = None

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("cycle_supervisor_checkpoint_duplicate_field")
            value[key] = item
        return value

    try:
        parent_info = PRIVATE.lstat()
        if (stat.S_ISLNK(parent_info.st_mode)
                or not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != custodian_uid
                or parent_info.st_gid != sealed_gid
                or stat.S_IMODE(parent_info.st_mode) != 0o750
                or PRIVATE.resolve(strict=True) != PRIVATE.absolute()):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_private_directory_invalid")
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
            os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_gid != 0 or stat.S_IMODE(info.st_mode) != 0o600
                or not _checkpoint_file_size_allowed(info.st_size)
                or path.resolve(strict=True) != path.absolute()):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_checkpoint_file_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            value = json.loads(handle.read().decode("utf-8"),
                object_pairs_hook=closed_object)
    except CognitionCycleLifecycleError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_file_invalid") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    try:
        return _validate_checkpoint_value(checkpoint=value)
    except CognitionCycleLifecycleError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_file_invalid") from exc


def load_lifecycle_checkpoint() -> dict[str, Any] | None:
    """Load the fixed root-only checkpoint without following symlinks."""
    custodian_uid, sealed_gid = _require_root_wsl()
    target = PRIVATE / "lifecycle-checkpoint.json"
    try:
        target.lstat()
    except FileNotFoundError:
        return None
    return _validate_checkpoint_file(path=target,
        custodian_uid=custodian_uid, sealed_gid=sealed_gid)


def _checkpoint_file_size_allowed(size: Any) -> bool:
    """Bound private checkpoint parsing while admitting the largest cycle."""
    return (type(size) is int and 0 <= size
        <= MAX_LIFECYCLE_CHECKPOINT_FILE_BYTES)


def save_lifecycle_checkpoint(*, checkpoint: Mapping[str, Any]) -> str:
    """Persist one monotone checkpoint update in the sealed root domain."""
    custodian_uid, sealed_gid = _require_root_wsl()
    target = PRIVATE / "lifecycle-checkpoint.json"
    checkpoint = _validate_checkpoint_value(checkpoint=checkpoint)
    try:
        existing = _validate_checkpoint_file(path=target,
            custodian_uid=custodian_uid, sealed_gid=sealed_gid)
    except CognitionCycleLifecycleError as exc:
        if exc.args != ("cycle_supervisor_checkpoint_file_invalid",):
            raise
        try:
            target.lstat()
        except FileNotFoundError:
            existing = None
        else:
            raise
    if existing is not None:
        if checkpoint["state_digest"] == existing["state_digest"]:
            return checkpoint["state_digest"]
        old_stages = existing["completed_stages"]
        new_stages = checkpoint.get("completed_stages")
        old_evidence = existing["stage_evidence_digests"]
        new_evidence = checkpoint.get("stage_evidence_digests")
        old_cost = existing["process_cost"]
        new_cost = checkpoint.get("process_cost")
        old_plan = existing.get("stage_plan", list(LIFECYCLE_STAGES))
        new_plan = checkpoint.get("stage_plan", list(LIFECYCLE_STAGES))
        if (len(old_stages) >= len(old_plan)
                or checkpoint.get("protocol_digest")
                    != existing["protocol_digest"]
                or new_plan != old_plan
                or not isinstance(new_stages, list)
                or new_stages != [*old_stages, old_plan[len(old_stages)]]
                or not isinstance(new_evidence, Mapping)
                or any(new_evidence.get(key) != value
                    for key, value in old_evidence.items())
                or not isinstance(new_cost, Mapping)
                or any(new_cost.get(key, -1) < value
                    for key, value in old_cost.items())):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_checkpoint_update_not_monotone")
    elif checkpoint.get("completed_stages"):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_initial_stage_required")
    encoded = _canonical(checkpoint)
    temporary = PRIVATE / (".lifecycle-checkpoint." + secrets.token_hex(12))
    descriptor = None
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_CLOEXEC", 0), 0o600)
        os.fchown(descriptor, 0, 0)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        directory_fd = os.open(PRIVATE, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except OSError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_write_failed") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    _validate_checkpoint_file(path=target,
        custodian_uid=custodian_uid, sealed_gid=sealed_gid)
    return checkpoint["state_digest"]


class CycleLifecycleRuntime:
    """Root-only bridge for fixed custodian, runner, and oracle requests.

    Runners receive only their arm-specific acquisition release and signed
    qualification feedback. Frozen rosters and oracle packets remain in the
    sealed domain; the parent returns only digest-verified JSON packets.
    """

    def __init__(self, *, repository_root: str | Path | None = None) -> None:
        _require_root_wsl()
        self._observed_process_cost_receipts: dict[str, str] = {}
        self.repository_root = (Path(repository_root) if repository_root is not None
            else Path(__file__).resolve().parents[1]).resolve(strict=True)
        if not self.repository_root.is_dir():
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_repository_root_invalid")
        import grp
        import pwd

        self._uid = {
            CUSTODIAN: pwd.getpwnam(CUSTODIAN).pw_uid,
            ORACLE: pwd.getpwnam(ORACLE).pw_uid,
        }
        self._gid = {SEALED_GROUP: grp.getgrnam(SEALED_GROUP).gr_gid}
        self._gid[LIBRARY_GROUP] = grp.getgrnam(LIBRARY_GROUP).gr_gid
        self._arm_slugs = dict(_RUNNER_SLUGS)
        self._uid.update({condition: pwd.getpwnam(
            "sc-runner-" + slug).pw_uid
            for condition, slug in self._arm_slugs.items()})
        self._gid.update({"sc-in-" + slug: grp.getgrnam(
            "sc-in-" + slug).gr_gid for slug in self._arm_slugs.values()})
        self._gid.update({"sc-out-" + slug: grp.getgrnam(
            "sc-out-" + slug).gr_gid for slug in self._arm_slugs.values()})
        self._treatment_slugs = dict(_TREATMENT_SLUGS)
        self._uid.update({treatment: pwd.getpwnam(
            "sc-runner-" + slug).pw_uid
            for treatment, slug in self._treatment_slugs.items()})
        self._gid.update({"sc-in-" + slug: grp.getgrnam(
            "sc-in-" + slug).gr_gid for slug in self._treatment_slugs.values()})
        self._gid.update({"sc-out-" + slug: grp.getgrnam(
            "sc-out-" + slug).gr_gid for slug in self._treatment_slugs.values()})

    def ensure_run_namespace(self) -> None:
        """Create the private root for a fresh, isolated cycle namespace.

        Namespace directories are provisioned only when the run root does not
        already exist. Existing or partially initialized roots are validated
        fail-closed so a restart cannot silently adopt or repair another run.
        """
        custodian = self._uid[CUSTODIAN]
        sealed_group = self._gid[SEALED_GROUP]
        if cycle_run_id() is None:
            self._directory(PRIVATE, owner=custodian, group=sealed_group,
                mode=0o750)
            return

        self._directory(BASE_ROOT, owner=0, group=0, mode=0o711)
        runs_root = BASE_ROOT / "runs"
        try:
            runs_root.mkdir(mode=0o711)
        except FileExistsError:
            pass
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_run_namespace_unavailable") from exc
        else:
            try:
                os.chmod(runs_root, 0o711)
            except OSError as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_run_namespace_unavailable") from exc
        self._directory(runs_root, owner=0, group=0, mode=0o711)

        try:
            ROOT.mkdir(mode=0o711)
            fresh_root = True
        except FileExistsError:
            fresh_root = False
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_run_namespace_unavailable") from exc
        else:
            try:
                os.chmod(ROOT, 0o711)
            except OSError as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_run_namespace_unavailable") from exc
        self._directory(ROOT, owner=0, group=0, mode=0o711)
        if not fresh_root and not PRIVATE.exists():
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_run_namespace_incomplete")
        if fresh_root:
            try:
                PRIVATE.mkdir(mode=0o750)
                os.chown(PRIVATE, custodian, sealed_group)
                os.chmod(PRIVATE, 0o750)
            except OSError as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_run_namespace_unavailable") from exc
        self._directory(PRIVATE, owner=custodian, group=sealed_group,
            mode=0o750)

    @staticmethod
    def _directory(path: Path, *, owner: int, group: int,
            mode: int) -> None:
        try:
            info = path.lstat()
            if (stat.S_ISLNK(info.st_mode)
                    or not stat.S_ISDIR(info.st_mode)
                    or info.st_uid != owner or info.st_gid != group
                    or stat.S_IMODE(info.st_mode) != mode
                    or path.resolve(strict=True) != path.absolute()):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_directory_binding_invalid")
        except CognitionCycleLifecycleError:
            raise
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_directory_unavailable") from exc

    def _read_json(self, *, path: Path, owner: int, group: int,
            mode: int, max_bytes: int = 32 * 1024 * 1024) -> dict[str, Any]:
        descriptor = None

        def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            value: dict[str, Any] = {}
            for key, item in pairs:
                if key in value:
                    raise ValueError("cycle_supervisor_json_duplicate_field")
                value[key] = item
            return value

        try:
            flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
                os, "O_NOFOLLOW", 0)
            descriptor = os.open(path, flags)
            info = os.fstat(descriptor)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner
                    or info.st_gid != group or stat.S_IMODE(info.st_mode) != mode
                    or info.st_size > max_bytes
                    or path.resolve(strict=True) != path.absolute()):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_file_binding_invalid")
            with os.fdopen(descriptor, "rb") as handle:
                descriptor = None
                value = json.loads(handle.read().decode("utf-8"),
                    object_pairs_hook=closed_object)
        except CognitionCycleLifecycleError:
            raise
        except (OSError, UnicodeError, ValueError, RecursionError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_json_unavailable") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
        if not isinstance(value, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_json_object_required")
        return dict(value)

    def _read_existing_json(self, *, path: Path, owner: int, group: int,
            mode: int) -> dict[str, Any] | None:
        try:
            path.lstat()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_file_binding_invalid") from exc
        return self._read_json(path=path, owner=owner, group=group, mode=mode)

    def load_private_roster(self, *, roster_kind: str) -> dict[str, Any]:
        """Load one answer-bearing roster only inside the trusted root process."""
        names = {"source": "source-seed-cohort.json",
            "seed": "seed-cohort.json", "target": "cohort.json"}
        request_name = names.get(roster_kind)
        if request_name is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_roster_kind_invalid")
        return self._read_json(path=PRIVATE / request_name,
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            mode=0o640)

    def load_private_freeze(self) -> dict[str, Any]:
        """Load the custodian freeze inside the trusted supervisor process."""
        return self._read_json(path=PRIVATE / "cycle-freeze.json",
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            mode=0o440)

    def load_private_stitch_template_inventory(self, *,
            expected_archive_digest: str) -> dict[str, Any]:
        """Load only the verified template projection for the bound archive."""
        from tools.prepare_stitch_program_template_inventory import (
            stitch_inventory_name,
        )
        from tools.stitch_program_candidate_search import (
            StitchCandidateSearchError,
            verify_stitch_program_template_inventory,
        )

        try:
            name = stitch_inventory_name(
                archive_digest=expected_archive_digest)
            inventory = self._read_json(path=PRIVATE / name,
                owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
                mode=0o440)
            return verify_stitch_program_template_inventory(
                inventory=inventory,
                expected_archive_digest=expected_archive_digest)
        except (StitchCandidateSearchError, TypeError, ValueError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_stitch_template_inventory_invalid") from exc

    def load_private_cycle_library_inventory(self, *,
            expected_archive_digest: str,
            output_type: str = "boolean",
            arm_condition: str | None = None) -> dict[str, Any]:
        """Load a sealed answer-free library projection for one arm.

        The default preserves the legacy shared inventory used by the
        existing treatment protocol. New matched library conditions can
        request their arm-scoped file, protected by that arm's existing
        ``sc-in-*`` group.
        """
        from tools.boolean_procedure_cycle_library import (
            CycleLibraryCandidateError,
            verify_cycle_library_candidate_inventory,
        )
        from tools.cognition_cycle_os_boundary_contract import LIBRARY_ARMS

        source_directory = ROOT / "source-archive"
        self._directory(source_directory, owner=self._uid[CUSTODIAN],
            group=self._gid[LIBRARY_GROUP], mode=0o2750)
        if arm_condition is None:
            directory = source_directory
            group_name = LIBRARY_GROUP
        else:
            arm_slug = LIBRARY_ARMS.get(arm_condition)
            if arm_slug is None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_library_inventory_arm_invalid")
            inventory_root = source_directory / "arm-inventories"
            self._directory(inventory_root, owner=self._uid[CUSTODIAN],
                group=self._gid[LIBRARY_GROUP], mode=0o2750)
            directory = inventory_root / arm_slug
            group_name = "sc-in-" + arm_slug
            self._directory(directory, owner=self._uid[CUSTODIAN],
                group=self._gid[group_name], mode=0o2750)
        try:
            inventory = self._read_json(
                path=directory / "cycle-library-candidates.json",
                owner=self._uid[CUSTODIAN], group=self._gid[group_name],
                mode=0o440, max_bytes=16 * 1024 * 1024)
            return verify_cycle_library_candidate_inventory(
                inventory=inventory,
                expected_archive_digest=expected_archive_digest,
                input_type="text", output_type=output_type)
        except (CycleLibraryCandidateError, TypeError, ValueError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_library_inventory_invalid") from exc

    def load_binary_history_bundle(self, *, bundle_name: str =
            "binary-history-baseline-bundle.json") -> dict[str, Any]:
        """Load the sealed binary baseline only inside the trusted supervisor."""
        if (not isinstance(bundle_name, str)
                or (bundle_name != "binary-history-baseline-bundle.json"
                    and re.fullmatch(
                        r"binary-history-baseline-bundle-[0-9a-f]{16}\.json",
                        bundle_name) is None)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_binary_bundle_name_invalid")
        return self._read_json(
            path=PRIVATE / bundle_name,
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            mode=0o440)

    def load_native_query_policy_pilot_bundle(self, *, bundle_name: str
            ) -> dict[str, Any]:
        """Load one digest-named private dynamic-query bundle for the supervisor."""
        if (not isinstance(bundle_name, str)
                or re.fullmatch(
                    r"native-query-policy-pilot-bundle-[0-9a-f]{16}\.json",
                    bundle_name) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_query_policy_bundle_name_invalid")
        return self._read_json(path=PRIVATE / bundle_name,
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            mode=0o440)

    def run_os_boundary_preflight(self, *,
            target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION,
            target_family: str = TEXT_COHORT_FAMILY,
            target_depths_by_generation: Sequence[Any] | None = None,
            target_profile_ids_by_generation: Sequence[Any] | None = None,
            external_source_evidence_digest: str | None = None,
            include_stitch_treatment_comparison: bool = False,
            include_procedure_history_treatment: bool = False,
            failure_conflict_pilot: bool = False,
            failure_conflict_cache_ablation_pilot: bool = False,
            fail_fast_support_pilot: bool = False,
            shared_prefix_support_pilot: bool = False
            ) -> dict[str, Any]:
        """Run the disposable sentinel preflight before any cohort stage."""
        import contextlib
        import io

        _require_root_wsl()
        from tools.preflight_cognition_cycle_os_boundary import (
            RUNNER_ARMS, preflight)

        if (type(failure_conflict_pilot) is not bool
                or type(failure_conflict_cache_ablation_pilot) is not bool
                or type(fail_fast_support_pilot) is not bool
                or type(shared_prefix_support_pilot) is not bool
                or sum((failure_conflict_pilot,
                    failure_conflict_cache_ablation_pilot,
                    fail_fast_support_pilot, shared_prefix_support_pilot)) > 1):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_failure_conflict_preflight_mode_invalid")
        if (failure_conflict_pilot or failure_conflict_cache_ablation_pilot
                or fail_fast_support_pilot or shared_prefix_support_pilot):
            if (external_source_evidence_digest is not None
                    or include_stitch_treatment_comparison
                    or include_procedure_history_treatment):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_failure_conflict_preflight_mode_invalid")
            from tools.prepare_cognition_cycle_frozen_cohorts import (
                fail_fast_support_pilot_protocol_plan,
                failure_conflict_pilot_protocol_plan,
                failure_conflict_cache_ablation_pilot_protocol_plan,
                shared_prefix_support_pilot_protocol_plan,
            )
            plan = (shared_prefix_support_pilot_protocol_plan(
                repository_root=self.repository_root)
                if shared_prefix_support_pilot else
                fail_fast_support_pilot_protocol_plan(
                    repository_root=self.repository_root)
                if fail_fast_support_pilot else
                failure_conflict_cache_ablation_pilot_protocol_plan(
                    repository_root=self.repository_root)
                if failure_conflict_cache_ablation_pilot else
                failure_conflict_pilot_protocol_plan(
                    repository_root=self.repository_root))
            protocol_digest = plan["protocol_digest"]
        else:
            protocol_digest = build_lifecycle_protocol_plan(
                repository_root=self.repository_root,
                target_tasks_per_generation=target_tasks_per_generation,
                target_family=target_family,
                target_depths_by_generation=target_depths_by_generation,
                target_profile_ids_by_generation=(
                    target_profile_ids_by_generation),
                external_source_evidence_digest=(
                    external_source_evidence_digest),
                include_stitch_treatment_comparison=(
                    include_stitch_treatment_comparison),
                include_procedure_history_treatment=(
                    include_procedure_history_treatment))["protocol_digest"]

        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            preflight(RUNNER_ARMS)
        lines = [line for line in captured.getvalue().splitlines() if line]
        if (not lines or lines[-1] != "PASS:preflight-sentinels-removed"
                or any(not line.startswith("PASS:") for line in lines)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_os_boundary_preflight_invalid")
        preflight_path = self.repository_root \
            / "tools/preflight_cognition_cycle_os_boundary.py"
        preflight_source_digest = "sha256:" + hashlib.sha256(
            preflight_path.read_bytes()).hexdigest()
        return {"status": "passed",
            "protocol_digest": protocol_digest,
            "preflight_source_digest": preflight_source_digest,
            "sentinel_check_count": len(lines),
            "output_digest": _digest(lines), "authority": False}

    def _process_cost_directory(self) -> None:
        self._directory(PRIVATE, owner=self._uid[CUSTODIAN],
            group=self._gid[SEALED_GROUP], mode=0o750)
        try:
            PROCESS_COSTS.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_ledger_unavailable") from exc
        self._directory(PROCESS_COSTS, owner=0, group=0, mode=0o700)

    def _process_failure_directory(self) -> None:
        self._directory(PRIVATE, owner=self._uid[CUSTODIAN],
            group=self._gid[SEALED_GROUP], mode=0o750)
        try:
            PROCESS_FAILURES.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_failure_ledger_unavailable") from exc
        self._directory(PROCESS_FAILURES, owner=0, group=0, mode=0o700)

    @staticmethod
    def _process_request_digest(*, role: str, arm_condition: str | None,
            request_name: str, payload: Mapping[str, Any]) -> str:
        return _digest({"role": role, "arm_condition": arm_condition,
            "request_name": request_name, "payload_digest": _digest(payload)})

    def _process_failure_record(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any]) -> dict[str, Any] | None:
        request_digest = self._process_request_digest(role=role,
            arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        try:
            PROCESS_FAILURES.lstat()
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_failure_path_invalid") from exc
        self._directory(PROCESS_FAILURES, owner=0, group=0, mode=0o700)
        record = self._read_existing_json(
            path=PROCESS_FAILURES / (request_digest[7:] + ".failure.json"),
            owner=0, group=0, mode=0o600)
        if record is not None:
            self._validate_process_failure_record(record=record, role=role,
                arm_condition=arm_condition, request_name=request_name,
                payload=payload)
        return record

    @staticmethod
    def _validate_process_failure_record(*, record: Mapping[str, Any],
            role: str, arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any]) -> None:
        fields = {"schema_version", "role", "arm_condition", "request_name",
            "payload_digest", "request_digest", "termination_status",
            "return_code", "wall_clock_ns", "cpu_time_ns",
            "peak_memory_bytes", "stdout_digest", "stderr_digest",
            "failure_code", "authority", "record_digest"}
        semantic = {key: value for key, value in record.items()
            if key != "record_digest"} if isinstance(record, Mapping) else {}
        request_digest = CycleLifecycleRuntime._process_request_digest(
            role=role, arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        if (not isinstance(record, Mapping) or set(record) != fields
                or record.get("schema_version") !=
                    "sentientos.boolean_cycle_process_failure_receipt:v1"
                or record.get("role") != role
                or record.get("arm_condition") != arm_condition
                or record.get("request_name") != request_name
                or record.get("payload_digest") != _digest(payload)
                or record.get("request_digest") != request_digest
                or record.get("termination_status") not in {"failed", "invalid",
                    "timed_out"}
                or type(record.get("return_code")) is not int
                or type(record.get("wall_clock_ns")) is not int
                or record["wall_clock_ns"] < 0
                or any(record.get(field) is not None and
                    (type(record[field]) is not int or record[field] < 0)
                    for field in ("cpu_time_ns", "peak_memory_bytes"))
                or any(not isinstance(record.get(field), str)
                    or _DIGEST.fullmatch(record[field]) is None
                    for field in ("stdout_digest", "stderr_digest"))
                or (record.get("failure_code") is not None
                    and (not isinstance(record.get("failure_code"), str)
                        or _FAILURE_CODE.fullmatch(
                            record["failure_code"]) is None))
                or record.get("authority") is not False
                or record.get("record_digest") != _digest(semantic)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_failure_receipt_invalid")

    def _save_process_failure_record(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any], measurement: Any) -> dict[str, str]:
        from tools.cognition_cycle_runner_process import CycleProcessMeasurement

        if (not isinstance(measurement, CycleProcessMeasurement)
                or measurement.termination_status not in {"failed", "invalid",
                    "timed_out"}
                or type(measurement.return_code) is not int
                or any(value is not None and (type(value) is not int or value < 0)
                    for value in (measurement.wall_clock_ns,
                        measurement.cpu_time_ns, measurement.peak_memory_bytes))
                or not isinstance(measurement.stdout_digest, str)
                or _DIGEST.fullmatch(measurement.stdout_digest) is None
                or not isinstance(measurement.stderr_digest, str)
                or _DIGEST.fullmatch(measurement.stderr_digest) is None
                or (measurement.failure_code is not None
                    and (not isinstance(measurement.failure_code, str)
                        or _FAILURE_CODE.fullmatch(
                            measurement.failure_code) is None))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_failure_measurement_invalid")
        self._process_failure_directory()
        request_digest = self._process_request_digest(role=role,
            arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        semantic = {"schema_version":
                "sentientos.boolean_cycle_process_failure_receipt:v1",
            "role": role, "arm_condition": arm_condition,
            "request_name": request_name, "payload_digest": _digest(payload),
            "request_digest": request_digest,
            "termination_status": measurement.termination_status,
            "return_code": measurement.return_code,
            "wall_clock_ns": measurement.wall_clock_ns,
            "cpu_time_ns": measurement.cpu_time_ns,
            "peak_memory_bytes": measurement.peak_memory_bytes,
            "stdout_digest": measurement.stdout_digest,
            "stderr_digest": measurement.stderr_digest,
            "failure_code": measurement.failure_code,
            "authority": False}
        record = {**semantic, "record_digest": _digest(semantic)}
        path = PROCESS_FAILURES / (request_digest[7:] + ".failure.json")
        existing = self._read_existing_json(path=path, owner=0, group=0,
            mode=0o600)
        if existing is not None:
            if existing != record:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_failure_collision")
            return {"request_digest": request_digest,
                "record_digest": record["record_digest"]}
        encoded = _canonical(record)
        temporary = PROCESS_FAILURES / ("." + path.name + "." +
            secrets.token_hex(8))
        descriptor = None
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT |
                os.O_EXCL | getattr(os, "O_CLOEXEC", 0), 0o600)
            os.fchown(descriptor, 0, 0)
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as handle:
                descriptor = None
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                existing = self._read_json(path=path, owner=0, group=0,
                    mode=0o600)
                if existing != record:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_process_failure_collision")
            directory_fd = os.open(PROCESS_FAILURES,
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except CognitionCycleLifecycleError:
            raise
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_failure_write_failed") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return {"request_digest": request_digest,
            "record_digest": record["record_digest"]}

    def _raise_for_prior_process_failure(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any]) -> None:
        record = self._process_failure_record(role=role,
            arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        if record is not None:
            code = record.get("failure_code") or "unclassified"
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_child_process_failure_receipt_present:" +
                code + ":" + str(record["record_digest"]))

    def _complete_child_process(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any], measurement: Any) -> Mapping[str, Any]:
        from tools.cognition_cycle_runner_process import CycleProcessMeasurement

        if (isinstance(measurement, CycleProcessMeasurement)
                and (measurement.termination_status != "completed"
                    or measurement.return_code != 0)):
            receipt_ref = self._save_process_failure_record(role=role,
                arm_condition=arm_condition, request_name=request_name,
                payload=payload, measurement=measurement)
            code = (measurement.failure_code or "unclassified")
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_child_process_failed:" + code + ":" +
                receipt_ref["record_digest"])
        return self._completed_measurement(measurement)

    def _process_cost_record(self, *, role: str, arm_condition: str | None,
            request_name: str, payload: Mapping[str, Any]
            ) -> dict[str, Any] | None:
        self._process_cost_directory()
        request_digest = _digest({"role": role,
            "arm_condition": arm_condition, "request_name": request_name,
            "payload_digest": _digest(payload)})
        path = PROCESS_COSTS / (request_digest[7:] + ".json")
        return self._read_existing_json(path=path, owner=0, group=0, mode=0o600)

    def _save_process_cost_record(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any], measurement: Any) -> dict[str, Any]:
        from tools.cognition_cycle_runner_process import (
            CycleProcessMeasurement,
        )

        if (not isinstance(measurement, CycleProcessMeasurement)
                or measurement.termination_status != "completed"
                or measurement.return_code != 0):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        self._process_cost_directory()
        semantic = {"schema_version":
                "sentientos.boolean_cycle_process_cost_receipt:v1",
            "role": role, "arm_condition": arm_condition,
            "request_name": request_name, "payload_digest": _digest(payload),
            "response": dict(measurement.response),
            "wall_clock_ns": measurement.wall_clock_ns,
            "cpu_time_ns": measurement.cpu_time_ns,
            "peak_memory_bytes": measurement.peak_memory_bytes}
        request_digest = _digest({"role": role,
            "arm_condition": arm_condition, "request_name": request_name,
            "payload_digest": semantic["payload_digest"]})
        semantic["request_digest"] = request_digest
        record = {**semantic, "record_digest": _digest(semantic)}
        path = PROCESS_COSTS / (request_digest[7:] + ".json")
        encoded = _canonical(record)
        temporary = PROCESS_COSTS / ("." + path.name + "." + secrets.token_hex(8))
        descriptor = None
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT
                | os.O_EXCL | getattr(os, "O_CLOEXEC", 0), 0o600)
            os.fchown(descriptor, 0, 0)
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as handle:
                descriptor = None
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                existing = self._read_json(path=path, owner=0, group=0,
                    mode=0o600)
                if _canonical(existing) != encoded:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_process_cost_collision")
            directory_fd = os.open(PROCESS_COSTS,
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
            return {"wall_clock_ns": measurement.wall_clock_ns,
                "cpu_time_ns": measurement.cpu_time_ns,
                "peak_memory_bytes": measurement.peak_memory_bytes,
                "receipt_ref": {"request_digest": request_digest,
                    "record_digest": record["record_digest"]}}
        except CognitionCycleLifecycleError:
            raise
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_write_failed") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass

    @staticmethod
    def _validated_process_cost_record(*, record: Mapping[str, Any],
            role: str, arm_condition: str | None, request_name: str,
            payload_digest: str) -> tuple[Mapping[str, Any], dict[str, Any]]:
        fields = {"schema_version", "role", "arm_condition", "request_name",
            "payload_digest", "response", "wall_clock_ns", "cpu_time_ns",
            "peak_memory_bytes", "request_digest", "record_digest"}
        semantic = {key: value for key, value in record.items()
            if key != "record_digest"} if isinstance(record, Mapping) else {}
        request_digest = _digest({"role": role,
            "arm_condition": arm_condition, "request_name": request_name,
            "payload_digest": payload_digest})
        cost = {key: record.get(key) for key in ("wall_clock_ns",
            "cpu_time_ns", "peak_memory_bytes")} if isinstance(record, Mapping) else {}
        if (not isinstance(record, Mapping) or set(record) != fields
                or record.get("schema_version")
                    != "sentientos.boolean_cycle_process_cost_receipt:v1"
                or record.get("role") != role
                or record.get("arm_condition") != arm_condition
                or record.get("request_name") != request_name
                or record.get("payload_digest") != payload_digest
                or record.get("request_digest") != request_digest
                or record.get("record_digest") != _digest(semantic)
                or not isinstance(record.get("response"), Mapping)
                or type(cost.get("wall_clock_ns")) is not int
                or cost["wall_clock_ns"] < 0
                or (cost.get("cpu_time_ns") is not None
                    and (type(cost["cpu_time_ns"]) is not int
                        or cost["cpu_time_ns"] < 0))
                or (cost.get("peak_memory_bytes") is not None
                    and (type(cost["peak_memory_bytes"]) is not int
                        or cost["peak_memory_bytes"] < 0))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_receipt_invalid")
        cost["receipt_ref"] = {"request_digest": record["request_digest"],
            "record_digest": record["record_digest"]}
        return dict(record["response"]), cost

    @staticmethod
    def _validated_saved_process_cost(*, record: Mapping[str, Any], role: str,
            arm_condition: str | None, request_name: str,
            payload: Mapping[str, Any]) -> tuple[Mapping[str, Any],
                dict[str, Any]]:
        return CycleLifecycleRuntime._validated_process_cost_record(
            record=record, role=role, arm_condition=arm_condition,
            request_name=request_name, payload_digest=_digest(payload))

    def audit_process_cost_receipt(self, *, role: str,
            arm_condition: str | None, request_name: str,
            payload_digest: str, receipt_ref: Mapping[str, Any]
            ) -> dict[str, Any]:
        """Reload and validate one root-owned cost receipt by its exact binding."""
        if (not isinstance(payload_digest, str)
                or _DIGEST.fullmatch(payload_digest) is None
                or not isinstance(receipt_ref, Mapping)
                or set(receipt_ref) != {"request_digest", "record_digest"}):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_audit_binding_invalid")
        request_digest = _digest({"role": role,
            "arm_condition": arm_condition, "request_name": request_name,
            "payload_digest": payload_digest})
        if receipt_ref.get("request_digest") != request_digest:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_audit_binding_invalid")
        self._process_cost_directory()
        path = PROCESS_COSTS / (request_digest[7:] + ".json")
        record = self._read_json(path=path, owner=0, group=0, mode=0o600)
        response, cost = self._validated_process_cost_record(record=record,
            role=role, arm_condition=arm_condition, request_name=request_name,
            payload_digest=payload_digest)
        if cost["receipt_ref"] != dict(receipt_ref):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_audit_binding_invalid")
        if role == "runner" and request_name.startswith("bhr-"):
            # The root-owned process receipt stores only the response pointer.
            # Reload the runner-owned packet and bind its bytes to that pointer
            # before inspecting the terminal acquisition receipt.
            slug = self._arm_slugs.get(arm_condition)
            response_name = response.get("response_name")
            response_digest = response.get("response_digest")
            if (slug is None
                    or response_name != request_name[:-5] + ".response.json"
                    or not isinstance(response_digest, str)
                    or _DIGEST.fullmatch(response_digest) is None
                    or response.get("status") not in {
                        "feedback_pending", "candidate", "abstained"}):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_response_binding_invalid")
            packet = self._read_json(path=RESPONSES / slug / response_name,
                owner=self._uid[arm_condition],
                group=self._gid["sc-out-" + slug], mode=0o640)
            if _digest(packet) != response_digest:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_response_digest_mismatch")
            acquisition = packet.get("acquisition_receipt")
            if isinstance(acquisition, Mapping):
                return {**cost,
                    "response_acquisition_receipt_digest": acquisition.get(
                        "acquisition_digest"),
                    "response_feedback_label_count": acquisition.get(
                        "feedback_label_count")}
            return {**cost, "response_acquisition_receipt_digest": None,
                "response_feedback_label_count": None}
        if (role == "oracle" and request_name.startswith("cycle-score-bhr-")
                and request_name.endswith("-close.json")):
            result_name = response.get("result_name")
            response_digest = response.get("packet_digest")
            expected_result_name = request_name[:-5] + ".result.json"
            if (result_name != expected_result_name
                    or not isinstance(response_digest, str)
                    or _DIGEST.fullmatch(response_digest) is None
                    or response.get("authority") is not False):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_result_binding_invalid")
            packet = self._read_json(path=SCORES / result_name,
                owner=self._uid[ORACLE], group=self._gid[SEALED_GROUP],
                mode=0o640)
            if _digest(packet) != response_digest:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_packet_digest_mismatch")
            packet_digest = packet.get("packet_digest")
            semantic = {key: value for key, value in packet.items()
                if key != "packet_digest"} if isinstance(packet, Mapping) else {}
            if (not isinstance(packet_digest, str)
                    or _DIGEST.fullmatch(packet_digest) is None
                    or _digest(semantic) != packet_digest):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_result_packet_invalid")
            return {**cost,
                "response_packet_digest": packet_digest}
        return cost

    def load_checkpoint_process_cost_receipts(self, *,
            checkpoint: Mapping[str, Any]) -> list[dict[str, Any]]:
        """Reload exact checkpoint-bound receipts for the final cost audit."""
        checked = _validate_checkpoint_value(checkpoint=checkpoint)
        refs = [ref for stage in checked["completed_stages"]
            for ref in checked["stage_process_cost_receipts"][stage]]
        self._process_cost_directory()
        records: list[dict[str, Any]] = []
        for receipt_ref in refs:
            request_digest = receipt_ref["request_digest"]
            path = PROCESS_COSTS / (request_digest[7:] + ".json")
            record = self._read_json(path=path, owner=0, group=0, mode=0o600)
            try:
                _, cost = self._validated_process_cost_record(record=record,
                    role=record["role"], arm_condition=record["arm_condition"],
                    request_name=record["request_name"],
                    payload_digest=record["payload_digest"])
            except (KeyError, TypeError) as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_cost_receipt_invalid") from exc
            if cost["receipt_ref"] != dict(receipt_ref):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_cost_audit_binding_invalid")
            records.append(record)
        return records

    def _publish_request(self, *, path: Path, payload: Mapping[str, Any],
            owner: int, group: int, directory_owner: int,
            directory_group: int, directory_mode: int) -> str:
        self._directory(path.parent, owner=directory_owner,
            group=directory_group, mode=directory_mode)
        encoded = _canonical(payload)
        if len(encoded) > 32 * 1024 * 1024:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_request_too_large")
        try:
            info = path.lstat()
        except FileNotFoundError:
            info = None
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_request_path_invalid") from exc
        if info is not None:
            existing = self._read_json(path=path, owner=owner, group=group,
                mode=0o440)
            if _canonical(existing) != encoded:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_request_collision")
            return _digest(payload)
        temporary = path.parent / ("." + path.name + "." + secrets.token_hex(12))
        descriptor = None
        try:
            descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT
                | os.O_EXCL | getattr(os, "O_CLOEXEC", 0), 0o600)
            os.fchown(descriptor, owner, group)
            os.fchmod(descriptor, 0o440)
            with os.fdopen(descriptor, "wb") as handle:
                descriptor = None
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                existing = self._read_json(path=path, owner=owner,
                    group=group, mode=0o440)
                if _canonical(existing) != encoded:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_request_collision")
            directory_fd = os.open(path.parent,
                os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except CognitionCycleLifecycleError:
            raise
        except OSError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_request_publish_failed") from exc
        finally:
            if descriptor is not None:
                os.close(descriptor)
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
        return _digest(payload)

    @staticmethod
    def _completed_measurement(measurement: Any) -> Mapping[str, Any]:
        from tools.cognition_cycle_runner_process import (
            CycleProcessMeasurement,
        )

        if (not isinstance(measurement, CycleProcessMeasurement)
                or measurement.termination_status != "completed"
                or measurement.return_code != 0
                or not isinstance(measurement.response, Mapping)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_child_process_failed")
        return measurement.response

    @staticmethod
    def process_cost_record(measurement: Any) -> dict[str, Any] | None:
        """Convert one isolated child measurement to checkpoint form."""
        if measurement is None:
            return None
        if isinstance(measurement, Mapping):
            values = {key: measurement.get(key) for key in (
                "wall_clock_ns", "cpu_time_ns", "peak_memory_bytes")}
            receipt_ref = measurement.get("receipt_ref")
            if (set(measurement) not in (set(values),
                    set(values) | {"receipt_ref"})
                    or type(values["wall_clock_ns"]) is not int
                    or values["wall_clock_ns"] < 0
                    or any(value is not None
                        and (type(value) is not int or value < 0)
                        for value in values.values())):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_measurement_invalid")
            if receipt_ref is not None:
                if (not isinstance(receipt_ref, Mapping)
                        or set(receipt_ref) != {"request_digest", "record_digest"}
                        or any(not isinstance(receipt_ref.get(key), str)
                            or _DIGEST.fullmatch(receipt_ref[key]) is None
                            for key in ("request_digest", "record_digest"))):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_process_cost_receipt_binding_invalid")
                values["receipt_ref"] = dict(receipt_ref)
            return values
        from tools.cognition_cycle_runner_process import (
            CycleProcessMeasurement,
        )

        if not isinstance(measurement, CycleProcessMeasurement):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        values = {"wall_clock_ns": measurement.wall_clock_ns,
            "cpu_time_ns": measurement.cpu_time_ns,
            "peak_memory_bytes": measurement.peak_memory_bytes}
        if any(value is not None and (type(value) is not int or value < 0)
                for value in values.values()):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        return values

    def _record_observed_process_cost_receipt(self, measurement: Any) -> None:
        """Remember each role-process receipt returned to this coordinator."""
        cost = self.process_cost_record(measurement)
        if cost is None or "receipt_ref" not in cost:
            return
        receipt_ref = cost["receipt_ref"]
        request_digest = receipt_ref["request_digest"]
        record_digest = receipt_ref["record_digest"]
        receipts = getattr(self, "_observed_process_cost_receipts", None)
        if receipts is None:
            receipts = {}
            self._observed_process_cost_receipts = receipts
        prior = receipts.get(request_digest)
        if prior is not None and prior != record_digest:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_receipt_binding_invalid")
        receipts[request_digest] = record_digest

    def observed_process_cost_receipt_refs(self) -> list[dict[str, str]]:
        """Return the unique child receipts observed through runtime methods."""
        receipts = getattr(self, "_observed_process_cost_receipts", {})
        return [{"request_digest": request_digest,
            "record_digest": record_digest}
            for request_digest, record_digest in sorted(receipts.items())]

    def custodian_action(self, *, request_name: str,
            payload: Mapping[str, Any]) -> tuple[Mapping[str, Any], Any]:
        from tools.cognition_cycle_runner_process import run_cycle_request

        if not _valid_runtime_request_name(role="custodian",
                request_name=request_name):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_custodian_request_name_invalid")
        request_path = PRIVATE / request_name
        self._publish_request(path=request_path, payload=payload,
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            directory_owner=self._uid[CUSTODIAN],
            directory_group=self._gid[SEALED_GROUP], directory_mode=0o750)
        saved = self._process_cost_record(role="custodian", arm_condition=None,
            request_name=request_name, payload=payload)
        if saved is not None:
            response, cost = self._validated_saved_process_cost(record=saved,
                role="custodian", arm_condition=None,
                request_name=request_name, payload=payload)
            self._record_observed_process_cost_receipt(cost)
            return response, cost
        self._raise_for_prior_process_failure(role="custodian",
            arm_condition=None, request_name=request_name, payload=payload)
        measurement = run_cycle_request(role="custodian",
            request_name=request_name, repository_root=self.repository_root,
            timeout_seconds=(CONFIRMATORY_PREPARE_TIMEOUT_SECONDS
                if request_name == "cycle-confirmatory-prepare.json" else
                DEFAULT_CUSTODIAN_ACTION_TIMEOUT_SECONDS))
        response = self._complete_child_process(role="custodian",
            arm_condition=None, request_name=request_name, payload=payload,
            measurement=measurement)
        cost = self._save_process_cost_record(role="custodian",
            arm_condition=None, request_name=request_name, payload=payload,
            measurement=measurement)
        self._record_observed_process_cost_receipt(cost)
        return response, cost

    def oracle_request(self, *, request_name: str,
            payload: Mapping[str, Any]) -> tuple[Mapping[str, Any], Any]:
        from tools.cognition_cycle_runner_process import run_cycle_request

        if not _valid_runtime_request_name(role="oracle",
                request_name=request_name):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_oracle_request_name_invalid")
        request_path = SCORES / request_name
        self._publish_request(path=request_path, payload=payload,
            owner=self._uid[CUSTODIAN], group=self._gid[SEALED_GROUP],
            directory_owner=self._uid[ORACLE],
            directory_group=self._gid[SEALED_GROUP], directory_mode=0o2770)
        saved = self._process_cost_record(role="oracle", arm_condition=None,
            request_name=request_name, payload=payload)
        if saved is not None:
            saved_response, cost = self._validated_saved_process_cost(
                record=saved, role="oracle", arm_condition=None,
                request_name=request_name, payload=payload)
            self._record_observed_process_cost_receipt(cost)
            result_name = saved_response.get("result_name")
            if not isinstance(result_name, str) or re.fullmatch(
                    r"[A-Za-z0-9_.-]{1,180}\.result\.json", result_name) is None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_result_name_invalid")
            packet = self._read_json(path=SCORES / result_name,
                owner=self._uid[ORACLE], group=self._gid[SEALED_GROUP],
                mode=0o640)
            if _digest(packet) != saved_response.get("packet_digest"):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_packet_digest_mismatch")
            return packet, cost
        result_name = (request_name[:-5] + ".result.json")
        result_path = SCORES / result_name
        cached = self._read_existing_json(path=result_path,
            owner=self._uid[ORACLE], group=self._gid[SEALED_GROUP], mode=0o640)
        if cached is not None:
            semantic = {key: value for key, value in cached.items()
                if key != "packet_digest"}
            if (cached.get("authority") is not False
                    or cached.get("packet_digest") != _digest(semantic)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_oracle_cached_packet_invalid")
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_oracle_cached_cost_receipt_missing")
        self._raise_for_prior_process_failure(role="oracle",
            arm_condition=None, request_name=request_name, payload=payload)
        measurement = run_cycle_request(role="oracle",
            request_name=request_name, repository_root=self.repository_root,
            timeout_seconds=900)
        response = self._complete_child_process(role="oracle",
            arm_condition=None, request_name=request_name, payload=payload,
            measurement=measurement)
        result_name = response.get("result_name")
        if not isinstance(result_name, str) or re.fullmatch(
                r"[A-Za-z0-9_.-]{1,180}\.result\.json", result_name) is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_oracle_result_name_invalid")
        packet = self._read_json(path=SCORES / result_name,
            owner=self._uid[ORACLE], group=self._gid[SEALED_GROUP], mode=0o640)
        if _digest(packet) != response.get("packet_digest"):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_oracle_packet_digest_mismatch")
        cost = self._save_process_cost_record(role="oracle", arm_condition=None,
            request_name=request_name, payload=payload, measurement=measurement)
        self._record_observed_process_cost_receipt(cost)
        return packet, cost

    def oracle_public_identity(self) -> tuple[Mapping[str, Any], Any]:
        """Read or provision the oracle key, returning only public identity."""
        from tools.cognition_cycle_runner_process import run_cycle_request

        name = "ensure-key"
        payload: Mapping[str, Any] = {}
        saved = self._process_cost_record(role="oracle-control",
            arm_condition=None, request_name=name, payload=payload)
        if saved is not None:
            response, cost = self._validated_saved_process_cost(record=saved,
                role="oracle-control", arm_condition=None,
                request_name=name, payload=payload)
            self._record_observed_process_cost_receipt(cost)
            return response, cost
        self._raise_for_prior_process_failure(role="oracle-control",
            arm_condition=None, request_name=name, payload=payload)
        measurement = run_cycle_request(role="oracle-control",
            request_name=name, repository_root=self.repository_root,
            timeout_seconds=120)
        response = self._complete_child_process(role="oracle-control",
            arm_condition=None, request_name=name, payload=payload,
            measurement=measurement)
        if (set(response) != {"signing_key_id", "oracle_public_key_hex",
                    "authority"}
                or not isinstance(response.get("signing_key_id"), str)
                or re.fullmatch(r"cycle-oracle-[0-9a-f]{16}",
                    response["signing_key_id"]) is None
                or not isinstance(response.get("oracle_public_key_hex"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    response["oracle_public_key_hex"]) is None
                or response.get("authority") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_oracle_identity_invalid")
        cost = self._save_process_cost_record(role="oracle-control",
            arm_condition=None, request_name=name, payload=payload,
            measurement=measurement)
        self._record_observed_process_cost_receipt(cost)
        return response, cost

    def attest_seed_policy(self, *, request_name: str,
            cohort_digest: str, seed_cohort_digest: str,
            protocol_digest: str, scorer_software_digest: str,
            signing_key_id: str, seed_task_index: int,
            strategy_policy: Mapping[str, Any], source: bool = False
            ) -> tuple[Mapping[str, Any], Any]:
        """Ask the oracle to attest one frozen seed strategy policy."""
        action = ("source_seed_policy_attestation" if source
            else "seed_policy_attestation")
        packet, measurement = self.oracle_request(request_name=request_name,
            payload={"schema_version":
                    "sentientos.boolean_procedure_cycle_oracle_request:v1",
                "action": action, "cohort_digest": cohort_digest,
                "seed_cohort_digest": seed_cohort_digest,
                "protocol_digest": protocol_digest,
                "scorer_software_digest": scorer_software_digest,
                "signing_key_id": signing_key_id,
                "seed_task_index": seed_task_index,
                "strategy_policy": dict(strategy_policy)})
        if (packet.get("action") != "seed_policy_attestation"
                or packet.get("seed_task_index") != seed_task_index
                or packet.get("strategy_policy") != dict(strategy_policy)
                or packet.get("authority") is not False
                or packet.get("answer_values_revealed") is not False
                or packet.get("heldout_answers_accessed") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_policy_attestation_invalid")
        return packet, measurement

    def score_treatment_proposal(self, *, request_name: str,
            cohort_digest: str, seed_cohort_digest: str,
            generation_index: int,
            arm_condition: str, treatment_binding: Mapping[str, Any],
            treatment_binding_attestation: Mapping[str, Any],
            response_name: str, protocol_digest: str,
            scorer_software_digest: str, signing_key_id: str,
            oracle_public_key: bytes) -> tuple[Mapping[str, Any], Any]:
        """Ask the oracle to score only the qualification rows for one proposal."""
        try:
            binding = verify_cycle_treatment_binding(
                binding=treatment_binding)
        except (TypeError, ValueError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_binding_invalid") from exc
        treatment_id = binding["treatment_id"]
        if (not _valid_runtime_request_name(role="oracle",
                request_name=request_name)
                or not isinstance(cohort_digest, str)
                or _DIGEST.fullmatch(cohort_digest) is None
                or not isinstance(seed_cohort_digest, str)
                or _DIGEST.fullmatch(seed_cohort_digest) is None
                or type(generation_index) is not int
                or not 0 <= generation_index < 3
                or arm_condition not in CYCLE_CONDITIONS
                or _TREATMENT_ARM_CONDITION_ALL.get(treatment_id)
                    != arm_condition
                or binding["protocol_digest"] != protocol_digest
                or not isinstance(response_name, str)
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                    response_name) is None
                or not isinstance(oracle_public_key, bytes)
                or len(oracle_public_key) != 32
                or not verify_cycle_treatment_attestation(
                    binding=binding,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    public_key=oracle_public_key,
                    attestation=treatment_binding_attestation)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_scoring_scope_invalid")
        request = {"schema_version":
                "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": "treatment_qualification",
            "cohort_digest": cohort_digest,
            "seed_cohort_digest": seed_cohort_digest,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "generation_index": generation_index,
            "arm_condition": arm_condition,
            "task_digest": binding["task_digest"],
            "response_name": response_name,
            "treatment_binding": binding,
            "treatment_binding_attestation": dict(
                treatment_binding_attestation)}
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        semantic = {key: value for key, value in packet.items()
            if key not in {"packet_digest", "oracle_public_key_hex"}}
        score = packet.get("score")
        attestation = packet.get("attestation")
        if (set(packet) != {"schema_version", "action", "cohort_digest",
                "generation_index", "arm_condition", "treatment_id",
                "task_digest", "treatment_binding_digest",
                "runner_state_digest", "proposal_digest", "score",
                "attestation", "answer_values_revealed",
                "heldout_answers_accessed", "authority", "packet_digest",
                "oracle_public_key_hex"}
                or packet.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_oracle_packet:v1"
                or packet.get("action") != "treatment_qualification_feedback"
                or packet.get("cohort_digest") != cohort_digest
                or packet.get("generation_index") != generation_index
                or packet.get("arm_condition") != arm_condition
                or packet.get("treatment_id") != treatment_id
                or packet.get("task_digest") != binding["task_digest"]
                or packet.get("treatment_binding_digest")
                    != binding["binding_digest"]
                or packet.get("answer_values_revealed") is not False
                or packet.get("heldout_answers_accessed") is not False
                or packet.get("authority") is not False
                or packet.get("oracle_public_key_hex")
                    != oracle_public_key.hex()
                or packet.get("packet_digest") != _digest(semantic)
                or not isinstance(score, Mapping)
                or score.get("task_digest") != binding["task_digest"]
                or score.get("heldout_evaluated") is not False
                or score.get("heldout_answers_accessed") is not False
                or not isinstance(attestation, Mapping)
                or not cycle_scorer.verify_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    public_key=oracle_public_key, score=score,
                    attestation=attestation)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_score_packet_invalid")
        return packet, measurement

    def acquire_treatment_task(self, *, request_prefix: str,
            cohort_digest: str, seed_cohort_digest: str,
            generation_index: int, arm_condition: str,
            treatment_binding: Mapping[str, Any],
            treatment_binding_attestation: Mapping[str, Any],
            acquisition_release: Mapping[str, Any],
            protocol_digest: str, scorer_software_digest: str,
            signing_key_id: str, oracle_public_key: bytes,
            max_attempts: int = 100,
            library_inventory: Mapping[str, Any] | None = None,
            stitch_template: Mapping[str, Any] | None = None
            ) -> tuple[Mapping[str, Any], list[Any]]:
        """Run proposal, independent qualification, and feedback for one task."""
        if not isinstance(acquisition_release, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_acquisition_binding_invalid")
        try:
            binding = verify_cycle_treatment_binding(
                binding=treatment_binding)
        except (TypeError, ValueError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_binding_invalid") from exc
        treatment_id = binding["treatment_id"]
        task_digest = acquisition_release.get("task_digest")
        material_ok = (
            (treatment_id in {"primitive", "failure_conflict", "fail_fast",
                    "shared_prefix", "failure_conflict_cached",
                    "failure_conflict_uncached"}
                and library_inventory is None and stitch_template is None)
            or (treatment_id in {"retained_procedure", "retained_static",
                    "retained_cumulative"}
                and isinstance(library_inventory, Mapping)
                and stitch_template is None)
            or (treatment_id == "stitch_abstraction"
                and isinstance(stitch_template, Mapping)
                and library_inventory is None))
        if (not isinstance(request_prefix, str)
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", request_prefix) is None
                or not isinstance(task_digest, str)
                or _DIGEST.fullmatch(task_digest) is None
                or task_digest != binding["task_digest"]
                or acquisition_release.get("release_digest")
                    != _digest({key: value for key, value in
                        acquisition_release.items() if key != "release_digest"})
                or treatment_id not in self._treatment_slugs
                or _TREATMENT_ARM_CONDITION_ALL.get(treatment_id)
                    != arm_condition
                or type(generation_index) is not int
                or not 0 <= generation_index < 3
                or not isinstance(cohort_digest, str)
                or _DIGEST.fullmatch(cohort_digest) is None
                or not isinstance(seed_cohort_digest, str)
                or _DIGEST.fullmatch(seed_cohort_digest) is None
                or binding["protocol_digest"] != protocol_digest
                or type(max_attempts) is not int or not 1 <= max_attempts <= 100
                or not material_ok
                or not verify_cycle_treatment_attestation(
                    binding=binding,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=oracle_public_key,
                    attestation=treatment_binding_attestation)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_acquisition_binding_invalid")
        costs: list[Any] = []
        last_proposal: Mapping[str, Any] | None = None
        last_response_name: str | None = None
        last_score_packet: Mapping[str, Any] | None = None
        last_feedback: Mapping[str, Any] | None = None
        cumulative_search_work = {
            "proposal_attempt_count": 0,
            "candidate_evaluations": 0,
            "candidate_example_evaluations": 0,
            "failure_conflict_work": {
                "explanations_derived": 0,
                "applicability_checks": 0,
                "candidate_programs_pruned": 0,
                "partial_operator_applications": 0,
                "partial_operator_application_budget": 0,
                "noop_cache_entries": 0, "noop_cache_hits": 0,
                "noop_cache_misses": 0, "noop_cache_capacity_bypasses": 0,
                "noop_cache_capacity": 0,
                "budget_exhausted": False}}
        if treatment_id in {"failure_conflict_cached",
                "failure_conflict_uncached"}:
            cumulative_search_work["failure_conflict_work"][
                "noop_cache_enabled"] = (
                    treatment_id == "failure_conflict_cached")
        cumulative_search_work["shared_prefix_work"] = {
            "cache_capacity": 0, "cache_entries": 0, "cache_hits": 0,
            "cache_misses": 0, "capacity_bypasses": 0,
            "operator_applications": 0,
            "operator_applications_avoided": 0,
            "operator_applications_without_cache": 0}
        for attempt in range(max_attempts):
            propose_name = f"{request_prefix}-p{attempt}.json"
            proposal_request = {"schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_request:v1",
                "action": "propose", "treatment_id": treatment_id,
                "protocol_digest": protocol_digest,
                "scorer_software_digest": scorer_software_digest,
                "signing_key_id": signing_key_id,
                "acquisition_release_digest": acquisition_release["release_digest"],
                "treatment_binding": binding,
                "treatment_attestation": dict(treatment_binding_attestation),
                "oracle_public_key_hex": oracle_public_key.hex(),
                "acquisition_release": dict(acquisition_release),
                "max_candidate_evaluations":
                    binding["max_candidate_evaluations"]}
            if treatment_id in {"retained_procedure", "retained_static",
                    "retained_cumulative"}:
                proposal_request["library_inventory"] = dict(library_inventory or {})
            elif treatment_id == "stitch_abstraction":
                proposal_request["stitch_template"] = dict(stitch_template or {})
            proposal, measurement = self.treatment_runner_request(
                treatment_id=treatment_id, request_name=propose_name,
                payload=proposal_request)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            if (proposal.get("action") != "propose"
                    or proposal.get("treatment_id") != treatment_id
                    or proposal.get("task_digest") != task_digest
                    or proposal.get("status") != "qualification_pending"
                    or proposal.get("search_status") not in {
                        "candidate_found", "search_exhausted",
                        "search_budget_exceeded"}
                    or not isinstance(proposal.get("program_response"), Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_proposal_invalid")
            cumulative_search_work["proposal_attempt_count"] += 1
            for field in ("candidate_evaluations",
                    "candidate_example_evaluations"):
                value = proposal.get(field)
                if type(value) is not int or value < 0:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_proposal_work_invalid")
                cumulative_search_work[field] += value
            if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
                cache_controlled = treatment_id in {
                    "failure_conflict_cached", "failure_conflict_uncached"}
                failure_work = proposal.get("failure_conflict_work")
                expected_failure_fields = {
                    "enabled", "explanations_derived", "applicability_checks",
                    "candidate_programs_pruned",
                    "partial_operator_applications",
                    "partial_operator_application_budget", "noop_cache_entries",
                    "noop_cache_hits", "noop_cache_misses",
                    "noop_cache_capacity_bypasses", "noop_cache_capacity",
                    "budget_exhausted"}
                if cache_controlled:
                    expected_failure_fields.add("noop_cache_enabled")
                if (not isinstance(failure_work, Mapping)
                        or set(failure_work) != expected_failure_fields
                        or failure_work.get("enabled") is not True
                        or any(type(failure_work.get(field)) is not int
                            or failure_work[field] < 0 for field in (
                                "explanations_derived", "applicability_checks",
                                "candidate_programs_pruned",
                                "partial_operator_applications",
                                "partial_operator_application_budget",
                                "noop_cache_entries", "noop_cache_hits",
                                "noop_cache_misses", "noop_cache_capacity_bypasses",
                                "noop_cache_capacity"))
                        or (cache_controlled and type(failure_work.get(
                            "noop_cache_enabled")) is not bool)
                        or (cache_controlled and failure_work[
                            "noop_cache_enabled"] != (treatment_id ==
                                "failure_conflict_cached"))
                        or (failure_work["noop_cache_capacity"] < 1
                            if not cache_controlled or failure_work.get(
                                "noop_cache_enabled") else
                            failure_work["noop_cache_capacity"] != 0)
                        or failure_work["noop_cache_entries"]
                            > failure_work["noop_cache_capacity"]
                        or ((not cache_controlled or failure_work.get(
                                "noop_cache_enabled"))
                            and failure_work["noop_cache_hits"]
                                + failure_work["noop_cache_misses"]
                                != failure_work["applicability_checks"])
                        or (cache_controlled and not failure_work[
                            "noop_cache_enabled"] and (
                                failure_work["noop_cache_hits"] != 0
                                or failure_work["noop_cache_misses"] != 0
                                or failure_work[
                                    "noop_cache_capacity_bypasses"] != 0))
                        or failure_work["noop_cache_capacity_bypasses"]
                            > failure_work["noop_cache_misses"]
                        or type(failure_work.get("budget_exhausted")) is not bool):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_failure_work_invalid")
                total_failure_work = cumulative_search_work[
                    "failure_conflict_work"]
                for field in ("explanations_derived", "applicability_checks",
                        "candidate_programs_pruned",
                        "partial_operator_applications",
                        "partial_operator_application_budget", "noop_cache_entries",
                        "noop_cache_hits", "noop_cache_misses",
                        "noop_cache_capacity_bypasses"):
                    total_failure_work[field] += failure_work[field]
                total_failure_work["noop_cache_capacity"] = max(
                    total_failure_work["noop_cache_capacity"],
                    failure_work["noop_cache_capacity"])
                total_failure_work["budget_exhausted"] = (
                    total_failure_work["budget_exhausted"]
                    or failure_work["budget_exhausted"])
            if treatment_id == "shared_prefix":
                prefix_work = proposal.get("shared_prefix_work")
                expected_prefix_fields = {
                    "enabled", "cache_capacity", "cache_entries", "cache_hits",
                    "cache_misses", "capacity_bypasses",
                    "operator_applications", "operator_applications_avoided",
                    "operator_applications_without_cache"}
                if (not isinstance(prefix_work, Mapping)
                        or set(prefix_work) != expected_prefix_fields
                        or prefix_work.get("enabled") is not True
                        or any(type(prefix_work.get(field)) is not int
                            or prefix_work[field] < 0 for field in
                                expected_prefix_fields - {"enabled"})
                        or prefix_work["cache_capacity"] < 1
                        or prefix_work["cache_entries"]
                            > prefix_work["cache_capacity"]
                        or prefix_work["cache_hits"]
                            + prefix_work["cache_misses"]
                            != proposal["candidate_example_evaluations"]
                        or prefix_work["capacity_bypasses"]
                            > prefix_work["operator_applications"]
                        or prefix_work["operator_applications"]
                            + prefix_work["operator_applications_avoided"]
                            != prefix_work[
                                "operator_applications_without_cache"]):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_shared_prefix_work_invalid")
                total_prefix_work = cumulative_search_work["shared_prefix_work"]
                total_prefix_work["cache_entries"] = max(
                    total_prefix_work["cache_entries"],
                    prefix_work["cache_entries"])
                for field in ("cache_hits", "cache_misses",
                        "capacity_bypasses", "operator_applications",
                        "operator_applications_avoided",
                        "operator_applications_without_cache"):
                    total_prefix_work[field] += prefix_work[field]
                total_prefix_work["cache_capacity"] = max(
                    total_prefix_work["cache_capacity"],
                    prefix_work["cache_capacity"])
            response_name = propose_name[:-5] + ".response.json"
            score_name = f"cycle-score-{request_prefix}-q{attempt}.json"
            score_packet, measurement = self.score_treatment_proposal(
                request_name=score_name, cohort_digest=cohort_digest,
                seed_cohort_digest=seed_cohort_digest,
                generation_index=generation_index, arm_condition=arm_condition,
                treatment_binding=binding,
                treatment_binding_attestation=treatment_binding_attestation,
                response_name=response_name, protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id,
                oracle_public_key=oracle_public_key)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            score = score_packet["score"]
            feedback_name = f"{request_prefix}-f{attempt}.json"
            feedback_request = {"schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_request:v1",
                "action": "qualification_feedback", "treatment_id": treatment_id,
                "protocol_digest": protocol_digest,
                "scorer_software_digest": scorer_software_digest,
                "signing_key_id": signing_key_id,
                "acquisition_release_digest": acquisition_release["release_digest"],
                "treatment_binding": binding,
                "treatment_attestation": dict(treatment_binding_attestation),
                "oracle_public_key_hex": oracle_public_key.hex(),
                "task_digest": task_digest, "score": score,
                "attestation": score_packet["attestation"]}
            feedback, measurement = self.treatment_runner_request(
                treatment_id=treatment_id, request_name=feedback_name,
                payload=feedback_request)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            expected_status = ("qualified" if score.get("candidate_qualified")
                else "rejected_and_excluded")
            if (feedback.get("action") != "qualification_feedback"
                    or feedback.get("treatment_id") != treatment_id
                    or feedback.get("task_digest") != task_digest
                    or feedback.get("status") != expected_status):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_feedback_invalid")
            if expected_status == "qualified":
                return {"status": "qualified", "task_digest": task_digest,
                    "treatment_id": treatment_id,
                    "runner_response_name": response_name,
                    "runner_packet": dict(proposal),
                    "cumulative_search_work": {
                        **cumulative_search_work,
                        "failure_conflict_work": dict(
                            cumulative_search_work["failure_conflict_work"]),
                        "shared_prefix_work": dict(
                            cumulative_search_work["shared_prefix_work"])},
                    "qualification_packet": dict(score_packet),
                    "feedback_packet": dict(feedback)}, costs
            last_proposal = proposal
            last_response_name = response_name
            last_score_packet = score_packet
            last_feedback = feedback
            if proposal["search_status"] in {
                    "search_exhausted", "search_budget_exceeded"}:
                return {"status": proposal["search_status"],
                    "task_digest": task_digest, "treatment_id": treatment_id,
                    "runner_response_name": response_name,
                    "runner_packet": dict(proposal),
                    "cumulative_search_work": {
                        **cumulative_search_work,
                        "failure_conflict_work": dict(
                            cumulative_search_work["failure_conflict_work"]),
                        "shared_prefix_work": dict(
                            cumulative_search_work["shared_prefix_work"])},
                    "qualification_packet": dict(score_packet),
                    "feedback_packet": dict(feedback)}, costs
        if (last_proposal is None or last_response_name is None
                or last_score_packet is None or last_feedback is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_attempt_limit_without_result")
        return {"status": "attempt_limit_reached", "task_digest": task_digest,
            "treatment_id": treatment_id,
            "runner_response_name": last_response_name,
            "runner_packet": dict(last_proposal),
            "cumulative_search_work": {
                **cumulative_search_work,
                "failure_conflict_work": dict(
                    cumulative_search_work["failure_conflict_work"]),
                "shared_prefix_work": dict(
                    cumulative_search_work["shared_prefix_work"])},
            "qualification_packet": dict(last_score_packet),
            "feedback_packet": dict(last_feedback)}, costs

    def attest_target_policy(self, *, request_name: str,
            policy: Mapping[str, Any], cohort_digest: str,
            seed_cohort_digest: str, protocol_digest: str,
            scorer_software_digest: str, signing_key_id: str,
            seed_close_result_name: str | None = None,
            generation_close_result_names: Sequence[str] = ()
            ) -> tuple[Mapping[str, Any], Any]:
        request = build_policy_attestation_request(policy=policy,
            cohort_digest=cohort_digest,
            seed_cohort_digest=seed_cohort_digest,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id,
            seed_close_result_name=seed_close_result_name,
            generation_close_result_names=generation_close_result_names)
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        if (packet.get("action") != request["action"]
                or packet.get("generation_index") != policy.get("generation_index")
                or packet.get("strategy_policy") != dict(policy)
                or packet.get("authority") is not False
                or packet.get("answer_values_revealed") is not False
                or packet.get("heldout_answers_accessed") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_target_policy_attestation_invalid")
        return packet, measurement

    def attest_treatment_binding(self, *, request_name: str,
            treatment_binding: Mapping[str, Any], cohort_digest: str,
            seed_cohort_digest: str, generation_index: int,
            arm_condition: str, protocol_digest: str,
            scorer_software_digest: str, signing_key_id: str,
            oracle_public_key: bytes
            ) -> tuple[Mapping[str, Any], Any]:
        """Ask the protected oracle to attest one frozen-task treatment bind."""
        try:
            binding = verify_cycle_treatment_binding(
                binding=treatment_binding)
        except ValueError as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_binding_invalid") from exc
        if (not isinstance(cohort_digest, str)
                or _DIGEST.fullmatch(cohort_digest) is None
                or not isinstance(seed_cohort_digest, str)
                or _DIGEST.fullmatch(seed_cohort_digest) is None
                or type(generation_index) is not int or not 0 <= generation_index < 3
                or arm_condition not in CYCLE_CONDITIONS
                or binding["protocol_digest"] != protocol_digest
                or not isinstance(oracle_public_key, bytes)
                or len(oracle_public_key) != 32):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_binding_scope_invalid")
        request = {"schema_version":
                "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": "treatment_binding_attestation",
            "cohort_digest": cohort_digest,
            "seed_cohort_digest": seed_cohort_digest,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "generation_index": generation_index,
            "arm_condition": arm_condition,
            "treatment_binding": binding}
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        semantic = {key: value for key, value in packet.items()
            if key not in {"packet_digest", "oracle_public_key_hex"}}
        expected_fields = {"schema_version", "action", "cohort_digest",
            "seed_cohort_digest",
            "generation_index", "arm_condition", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "task_digest",
            "treatment_binding", "attestation", "answer_values_revealed",
            "heldout_answers_accessed", "authority", "packet_digest",
            "oracle_public_key_hex"}
        attestation = packet.get("attestation")
        if (set(packet) != expected_fields
                or packet.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_oracle_packet:v1"
                or packet.get("action") != request["action"]
                or packet.get("cohort_digest") != cohort_digest
                or packet.get("seed_cohort_digest") != seed_cohort_digest
                or packet.get("generation_index") != generation_index
                or packet.get("arm_condition") != arm_condition
                or packet.get("protocol_digest") != protocol_digest
                or packet.get("scorer_software_digest") != scorer_software_digest
                or packet.get("signing_key_id") != signing_key_id
                or packet.get("task_digest") != binding["task_digest"]
                or packet.get("treatment_binding") != binding
                or packet.get("answer_values_revealed") is not False
                or packet.get("heldout_answers_accessed") is not False
                or packet.get("authority") is not False
                or packet.get("packet_digest") != _digest(semantic)
                or packet.get("oracle_public_key_hex") != oracle_public_key.hex()
                or not isinstance(attestation, Mapping)
                or not verify_cycle_treatment_attestation(
                    binding=binding,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    public_key=oracle_public_key,
                    attestation=attestation)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_attestation_invalid")
        return packet, measurement

    def attest_target_policy_batch(self, *, request_name: str,
            policies: Sequence[Mapping[str, Any]], cohort_digest: str,
            seed_cohort_digest: str, protocol_digest: str,
            scorer_software_digest: str, signing_key_id: str,
            seed_close_result_name: str,
            generation_close_result_names: Sequence[str] = ()
            ) -> tuple[list[Mapping[str, Any]], Any]:
        """Attest task-bound history policies after one selection replay/profile."""
        request = build_policy_attestation_batch_request(
            policies=policies, cohort_digest=cohort_digest,
            seed_cohort_digest=seed_cohort_digest,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id,
            seed_close_result_name=seed_close_result_name,
            generation_close_result_names=generation_close_result_names)
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        semantic = {key: value for key, value in packet.items()
            if key not in {"packet_digest", "oracle_public_key_hex"}}
        expected_fields = {"schema_version", "action", "cohort_digest",
            "seed_cohort_digest", "generation_index", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "policy_attestations",
            "history_profile_count", "history_selection_build_count",
            "answer_values_revealed", "heldout_answers_accessed", "authority",
            "packet_digest", "oracle_public_key_hex"}
        entries = packet.get("policy_attestations")
        unique_profiles = {policy.get("task_profile_digest")
            for policy in policies}
        if (set(packet) != expected_fields
                or packet.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_oracle_packet:v1"
                or packet.get("action") != "history_policy_attestation_batch"
                or packet.get("cohort_digest") != cohort_digest
                or packet.get("seed_cohort_digest") != seed_cohort_digest
                or packet.get("generation_index")
                    != policies[0].get("generation_index")
                or packet.get("protocol_digest") != protocol_digest
                or packet.get("scorer_software_digest")
                    != scorer_software_digest
                or packet.get("signing_key_id") != signing_key_id
                or packet.get("packet_digest") != _digest(semantic)
                or not isinstance(packet.get("oracle_public_key_hex"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    packet["oracle_public_key_hex"]) is None
                or packet.get("history_profile_count") != len(unique_profiles)
                or packet.get("history_selection_build_count")
                    != len(unique_profiles)
                or packet.get("answer_values_revealed") is not False
                or packet.get("heldout_answers_accessed") is not False
                or packet.get("authority") is not False
                or not isinstance(entries, list) or len(entries) != len(policies)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_history_policy_batch_invalid")
        for entry, policy in zip(entries, policies):
            attestation = (entry.get("attestation")
                if isinstance(entry, Mapping) else None)
            if (not isinstance(entry, Mapping)
                    or set(entry) != {"strategy_policy", "attestation"}
                    or entry.get("strategy_policy") != dict(policy)
                    or not isinstance(attestation, Mapping)
                    or attestation.get("policy_digest")
                        != policy.get("policy_digest")
                    or attestation.get("task_digest") != policy.get("task_digest")
                    or attestation.get("arm_condition")
                        != policy.get("arm_condition")):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_history_policy_batch_invalid")
        return [dict(entry) for entry in entries], measurement

    def close_cohort(self, *, request_name: str, action: str,
            cohort_digest: str, seed_cohort_digest: str,
            protocol_digest: str, scorer_software_digest: str,
            signing_key_id: str, oracle_public_key_hex: str,
            responses: Mapping[str, Any],
            policy_bindings: Mapping[str, Any],
            generation_index: int | None = None
            ) -> tuple[Mapping[str, Any], Any]:
        """Close a source, strategy-seed, or matched target generation."""
        expected_actions = {"source_seed_close", "seed_close", "generation_close"}
        if action not in expected_actions:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_close_action_invalid")
        if action == "generation_close":
            if type(generation_index) is not int or not 0 <= generation_index < 3:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_close_generation_invalid")
        elif generation_index is not None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_close_generation_invalid")
        request: dict[str, Any] = {"schema_version":
                "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": action, "cohort_digest": cohort_digest,
            "seed_cohort_digest": seed_cohort_digest,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "responses": dict(responses),
            "policy_bindings": dict(policy_bindings)}
        if generation_index is not None:
            request["generation_index"] = generation_index
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        if (not isinstance(oracle_public_key_hex, str)
                or re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_close_public_key_invalid")
        public_key = bytes.fromhex(oracle_public_key_hex)
        if action in {"source_seed_close", "seed_close"}:
            from tools.score_boolean_procedure_cycle_independent import (
                verify_boolean_procedure_cycle_seed_close_attestation,
            )

            valid_receipt = (
                packet.get("schema_version") ==
                    "sentientos.boolean_procedure_cycle_seed_close:v1"
                and packet.get("authority") is False
                and packet.get("answer_values_recorded") is False
                and packet.get("answer_values_revealed") is False
                and packet.get("heldout_scoring_complete") is True
                and _DIGEST.fullmatch(packet.get("close_digest", "")) is not None
                and verify_boolean_procedure_cycle_seed_close_attestation(
                    receipt=packet, protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=public_key))
        else:
            from tools.score_boolean_procedure_cycle_packets import (
                verify_generation_close_attestation,
            )

            close_receipt = packet.get("close_receipt")
            valid_receipt = (
                packet.get("action") == "generation_close"
                and packet.get("cohort_digest") == cohort_digest
                and packet.get("generation_index") == generation_index
                and packet.get("authority") is False
                and packet.get("answer_values_revealed") is False
                and isinstance(close_receipt, Mapping)
                and verify_generation_close_attestation(
                    attestation=packet.get("close_attestation"),
                    close_receipt=close_receipt,
                    cohort_digest=cohort_digest,
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=public_key))
        if not valid_receipt:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_close_receipt_invalid")
        return packet, measurement

    def close_treatment_generation(self, *, request_name: str,
            cohort_digest: str, seed_cohort_digest: str,
            protocol_digest: str, scorer_software_digest: str,
            signing_key_id: str, oracle_public_key: bytes,
            generation_index: int, source_archive_digest: str,
            treatment_results: Mapping[str, Mapping[str, Mapping[str, Any]]],
            treatment_version: str = "v1"
            ) -> tuple[Mapping[str, Any], Any]:
        """Close one complete matched treatment generation behind its barrier."""
        from tools.score_boolean_procedure_cycle_packets import (
            verify_treatment_generation_close_attestation,
        )

        if treatment_version == "v1":
            treatment_ids_ordered = ["primitive", "retained_procedure",
                "stitch_abstraction"]
            close_action = "treatment_generation_close"
        elif treatment_version == "v2":
            treatment_ids_ordered = ["primitive", "retained_static",
                "retained_cumulative"]
            close_action = "procedure_history_generation_close_v2"
        elif treatment_version == "v3":
            treatment_ids_ordered = ["primitive", "failure_conflict"]
            close_action = "failure_conflict_generation_close_v3"
        elif treatment_version == "v4":
            treatment_ids_ordered = ["primitive", "fail_fast"]
            close_action = "fail_fast_generation_close_v4"
        elif treatment_version == "v5":
            treatment_ids_ordered = ["primitive", "fail_fast",
                "shared_prefix"]
            close_action = "shared_prefix_generation_close_v5"
        elif treatment_version == "v6":
            treatment_ids_ordered = ["primitive", "failure_conflict_cached",
                "failure_conflict_uncached"]
            close_action = "failure_conflict_cache_ablation_generation_close_v6"
        else:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_close_version_invalid")
        treatment_ids = set(treatment_ids_ordered)
        if (not _valid_runtime_request_name(role="oracle",
                request_name=request_name)
                or not isinstance(cohort_digest, str)
                or _DIGEST.fullmatch(cohort_digest) is None
                or not isinstance(seed_cohort_digest, str)
                or _DIGEST.fullmatch(seed_cohort_digest) is None
                or not isinstance(protocol_digest, str)
                or _DIGEST.fullmatch(protocol_digest) is None
                or not isinstance(scorer_software_digest, str)
                or _DIGEST.fullmatch(scorer_software_digest) is None
                or not isinstance(signing_key_id, str)
                or type(generation_index) is not int
                or not 0 <= generation_index < 3
                or not isinstance(source_archive_digest, str)
                or _DIGEST.fullmatch(source_archive_digest) is None
                or not isinstance(oracle_public_key, bytes)
                or len(oracle_public_key) != 32
                or not isinstance(treatment_results, Mapping)
                or set(treatment_results) != treatment_ids):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_close_binding_invalid")
        for treatment_id in treatment_ids:
            rows = treatment_results[treatment_id]
            if not isinstance(rows, Mapping) or not rows:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_close_binding_invalid")
            for task_digest, row in rows.items():
                try:
                    binding = verify_cycle_treatment_binding(
                        binding=row["treatment_binding"])
                except (KeyError, TypeError, ValueError) as exc:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_close_binding_invalid") from exc
                if (not isinstance(task_digest, str)
                        or _DIGEST.fullmatch(task_digest) is None
                        or not isinstance(row, Mapping)
                        or set(row) != {"response_name", "treatment_binding",
                            "treatment_binding_attestation"}
                        or not isinstance(row.get("response_name"), str)
                        or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                            row["response_name"]) is None
                        or binding["treatment_id"] != treatment_id
                        or binding["task_digest"] != task_digest
                        or binding["protocol_digest"] != protocol_digest
                        or binding["source_archive_digest"]
                            != source_archive_digest):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_close_binding_invalid")
        request = {"schema_version":
                "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": close_action,
            "cohort_digest": cohort_digest,
            "seed_cohort_digest": seed_cohort_digest,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "generation_index": generation_index,
            "treatment_results": {key: dict(value)
                for key, value in treatment_results.items()}}
        packet, measurement = self.oracle_request(request_name=request_name,
            payload=request)
        semantic = {key: value for key, value in packet.items()
            if key not in {"packet_digest", "oracle_public_key_hex"}}
        close_receipt = packet.get("close_receipt")
        if (set(packet) != {"schema_version", "action", "cohort_digest",
                "generation_index", "protocol_digest", "scorer_software_digest",
                "signing_key_id", "close_receipt", "close_attestation",
                "final_score_packets", "answer_values_revealed", "authority",
                "packet_digest", "oracle_public_key_hex"}
                or packet.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_oracle_packet:v1"
                or packet.get("action") != "treatment_generation_close"
                or packet.get("cohort_digest") != cohort_digest
                or packet.get("generation_index") != generation_index
                or packet.get("protocol_digest") != protocol_digest
                or packet.get("scorer_software_digest") != scorer_software_digest
                or packet.get("signing_key_id") != signing_key_id
                or packet.get("answer_values_revealed") is not False
                or packet.get("authority") is not False
                or packet.get("oracle_public_key_hex") != oracle_public_key.hex()
                or packet.get("packet_digest") != _digest(semantic)
                or not isinstance(close_receipt, Mapping)
                or close_receipt.get("source_archive_digest")
                    != source_archive_digest
                or close_receipt.get("treatment_ids") != treatment_ids_ordered
                or not isinstance(packet.get("final_score_packets"), Mapping)
                or not verify_treatment_generation_close_attestation(
                    attestation=packet.get("close_attestation"),
                    close_receipt=close_receipt,
                    cohort_digest=cohort_digest,
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    public_key=oracle_public_key)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_close_receipt_invalid")
        return packet, measurement

    def treatment_runner_request(self, *, treatment_id: str,
            request_name: str, payload: Mapping[str, Any]
            ) -> tuple[Mapping[str, Any], Any]:
        """Launch one treatment packet under its provisioned OS identity."""
        from tools.cognition_cycle_runner_process import run_cycle_request

        if (not _valid_runtime_request_name(role="treatment-runner",
                request_name=request_name)
                or treatment_id not in self._treatment_slugs):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_runner_request_invalid")
        _validate_treatment_runner_request_payload(
            treatment_id=treatment_id, payload=payload)
        slug = self._treatment_slugs[treatment_id]
        inbox = INBOX / slug
        self._publish_request(path=inbox / request_name, payload=payload,
            owner=self._uid[CUSTODIAN], group=self._gid["sc-in-" + slug],
            directory_owner=self._uid[CUSTODIAN],
            directory_group=self._gid["sc-in-" + slug], directory_mode=0o2750)
        response_name = request_name[:-5] + ".response.json"
        saved = self._process_cost_record(role="treatment-runner",
            arm_condition=treatment_id, request_name=request_name,
            payload=payload)
        if saved is not None:
            saved_response, cost = self._validated_saved_process_cost(
                record=saved, role="treatment-runner",
                arm_condition=treatment_id, request_name=request_name,
                payload=payload)
            self._record_observed_process_cost_receipt(cost)
            packet = self._read_json(path=RESPONSES / slug / response_name,
                owner=self._uid[treatment_id],
                group=self._gid["sc-out-" + slug], mode=0o640)
            if _digest(packet) != saved_response.get("response_digest"):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_response_digest_mismatch")
            return packet, cost
        cached = self._read_existing_json(path=RESPONSES / slug / response_name,
            owner=self._uid[treatment_id], group=self._gid["sc-out-" + slug],
            mode=0o640)
        if cached is not None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_cached_cost_receipt_missing")
        self._raise_for_prior_process_failure(role="treatment-runner",
            arm_condition=treatment_id, request_name=request_name,
            payload=payload)
        measurement = run_cycle_request(role="treatment-runner",
            arm_condition=treatment_id, request_name=request_name,
            repository_root=self.repository_root, timeout_seconds=900)
        response = self._complete_child_process(role="treatment-runner",
            arm_condition=treatment_id, request_name=request_name,
            payload=payload, measurement=measurement)
        actual_name = response.get("response_name")
        if actual_name != response_name:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_response_name_invalid")
        packet = self._read_json(path=RESPONSES / slug / response_name,
            owner=self._uid[treatment_id], group=self._gid["sc-out-" + slug],
            mode=0o640)
        if (_digest(packet) != response.get("response_digest")
                or packet.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_treatment_output:v1"
                or packet.get("treatment_id") != treatment_id
                or packet.get("action") != payload.get("action")
                or packet.get("authority") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_response_invalid")
        cost = self._save_process_cost_record(role="treatment-runner",
            arm_condition=treatment_id, request_name=request_name,
            payload=payload, measurement=measurement)
        self._record_observed_process_cost_receipt(cost)
        return packet, cost

    def runner_request(self, *, arm_condition: str, request_name: str,
            payload: Mapping[str, Any]) -> tuple[Mapping[str, Any], Any]:
        from tools.cognition_cycle_runner_process import run_cycle_request

        if not _valid_runtime_request_name(role="runner",
                request_name=request_name):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_request_name_invalid")
        slug = self._arm_slugs.get(arm_condition)
        if slug is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_arm_invalid")
        _validate_runner_request_payload(arm_condition=arm_condition,
            payload=payload)
        binary_request = (payload.get("schema_version") ==
            "sentientos.binary_policy_history_runner_request:v1")
        inbox = INBOX / slug
        self._publish_request(path=inbox / request_name, payload=payload,
            owner=self._uid[CUSTODIAN], group=self._gid["sc-in-" + slug],
            directory_owner=self._uid[CUSTODIAN],
            directory_group=self._gid["sc-in-" + slug], directory_mode=0o2750)
        expected_response_name = request_name[:-5] + ".response.json"
        saved = self._process_cost_record(role="runner",
            arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        if saved is not None:
            saved_response, cost = self._validated_saved_process_cost(
                record=saved, role="runner", arm_condition=arm_condition,
                request_name=request_name, payload=payload)
            self._record_observed_process_cost_receipt(cost)
            response_path = RESPONSES / slug / expected_response_name
            packet = self._read_json(path=response_path,
                owner=self._uid[arm_condition], group=self._gid["sc-out-" + slug],
                mode=0o640)
            if _digest(packet) != saved_response.get("response_digest"):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_response_digest_mismatch")
            if binary_request:
                _validate_binary_runner_output_packet(packet=packet,
                    arm_condition=arm_condition, request=payload)
            return packet, cost
        cached = self._read_existing_json(
            path=RESPONSES / slug / expected_response_name,
            owner=self._uid[arm_condition], group=self._gid["sc-out-" + slug],
            mode=0o640)
        if cached is not None:
            if binary_request:
                _validate_binary_runner_output_packet(packet=cached,
                    arm_condition=arm_condition, request=payload)
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_cached_cost_receipt_missing")
            expected_task_digest = (payload.get("task_digest")
                if payload.get("action") != "propose"
                else payload.get("acquisition_release", {}).get("task_digest")
                    if isinstance(payload.get("acquisition_release"), Mapping)
                    else None)
            if (cached.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_runner_output:v4"
                    or cached.get("action") != payload.get("action")
                    or cached.get("arm_condition") != arm_condition
                    or cached.get("task_digest") != expected_task_digest
                    or cached.get("strategy_policy_digest")
                        != payload.get("strategy_policy_digest")):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_cached_packet_invalid")
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_cached_cost_receipt_missing")
        self._raise_for_prior_process_failure(role="runner",
            arm_condition=arm_condition, request_name=request_name,
            payload=payload)
        measurement = run_cycle_request(role="runner", arm_condition=arm_condition,
            request_name=request_name, repository_root=self.repository_root,
            timeout_seconds=900)
        response = self._complete_child_process(role="runner",
            arm_condition=arm_condition, request_name=request_name,
            payload=payload, measurement=measurement)
        response_name = response.get("response_name")
        if (not isinstance(response_name, str)
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                    response_name) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_response_name_invalid")
        packet = self._read_json(path=RESPONSES / slug / response_name,
            owner=self._uid[arm_condition], group=self._gid["sc-out-" + slug],
            mode=0o640)
        if _digest(packet) != response.get("response_digest"):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_runner_response_digest_mismatch")
        if binary_request:
            _validate_binary_runner_output_packet(packet=packet,
                arm_condition=arm_condition, request=payload)
        cost = self._save_process_cost_record(role="runner",
            arm_condition=arm_condition, request_name=request_name,
            payload=payload, measurement=measurement)
        self._record_observed_process_cost_receipt(cost)
        return packet, cost

    def acquire_one(self, *, arm_condition: str, request_prefix: str,
            acquisition_release: Mapping[str, Any],
            strategy_policy: Mapping[str, Any],
            strategy_policy_attestation: Mapping[str, Any],
            oracle_public_key_hex: str, protocol_digest: str,
            scorer_software_digest: str, signing_key_id: str,
            qualification_context: Mapping[str, Any],
            max_candidate_evaluations: int = MAX_CANDIDATE_EVALUATIONS
            ) -> tuple[Mapping[str, Any], list[Any]]:
        """Run one proposal/qualification loop and retain its candidate.

        The qualification context contains only roster identifiers and frozen
        pins. Oracle answers remain in the oracle domain; only its signed
        qualification receipt is sent back to the arm runner.
        """
        task_digest = acquisition_release.get("task_digest")
        if (not isinstance(request_prefix, str)
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", request_prefix) is None
                or not isinstance(task_digest, str)
                or _DIGEST.fullmatch(task_digest) is None
                or not isinstance(strategy_policy, Mapping)
                or not isinstance(strategy_policy_attestation, Mapping)
                or strategy_policy.get("task_digest") != task_digest
                or strategy_policy.get("arm_condition") != arm_condition
                or strategy_policy_attestation.get("policy_digest")
                    != strategy_policy.get("policy_digest")
                or not isinstance(oracle_public_key_hex, str)
                or re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex) is None
                or type(max_candidate_evaluations) is not int
                or not 1 <= max_candidate_evaluations
                    <= MAX_CANDIDATE_EVALUATIONS):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_acquisition_binding_invalid")
        context = dict(qualification_context)
        common = {"schema_version", "action", "cohort_digest", "seed_cohort_digest",
            "protocol_digest", "scorer_software_digest", "signing_key_id",
            "generation_index"}
        action = context.get("action")
        if action == "qualification":
            expected_context = common | {"arm_condition", "task_digest"}
        elif action in {"source_seed_qualification", "seed_qualification"}:
            expected_context = common | {"arm_condition", "task_digest",
                "seed_task_index"}
        else:
            expected_context = set()
        if (not expected_context or set(context) != expected_context
                or context.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_oracle_request:v1"
                or context.get("arm_condition") != arm_condition
                or context.get("task_digest") != task_digest
                or context.get("protocol_digest") != protocol_digest
                or context.get("scorer_software_digest")
                    != scorer_software_digest
                or context.get("signing_key_id") != signing_key_id):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_qualification_context_invalid")
        costs: list[Any] = []
        for attempt in range(max_candidate_evaluations):
            propose_name = f"{request_prefix}-p{attempt}.json"
            propose = {"schema_version":
                    "sentientos.boolean_procedure_cycle_runner_request:v2",
                "action": "propose", "arm_condition": arm_condition,
                "protocol_digest": protocol_digest,
                "scorer_software_digest": scorer_software_digest,
                "signing_key_id": signing_key_id,
                "acquisition_release_digest": acquisition_release.get(
                    "release_digest"),
                "strategy_policy_digest": strategy_policy.get("policy_digest"),
                "acquisition_release": dict(acquisition_release),
                "oracle_public_key_hex": oracle_public_key_hex,
                "strategy_policy": dict(strategy_policy),
                "strategy_policy_attestation": dict(
                    strategy_policy_attestation),
                "max_candidate_evaluations": max_candidate_evaluations}
            proposal, measurement = self.runner_request(
                arm_condition=arm_condition, request_name=propose_name,
                payload=propose)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            if (proposal.get("action") != "propose"
                    or proposal.get("arm_condition") != arm_condition
                    or proposal.get("task_digest") != task_digest
                    or proposal.get("strategy_policy_digest")
                        != strategy_policy.get("policy_digest")):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_proposal_binding_invalid")
            if proposal.get("status") in {
                    "search_exhausted", "search_budget_exceeded"}:
                return {"runner_response_name": propose_name[:-5]
                        + ".response.json",
                    "runner_packet": dict(proposal),
                    "search_work": dict(proposal.get("search_work", {})),
                    "status": proposal["status"]}, costs
            response_name = propose_name[:-5] + ".response.json"
            if (proposal.get("status") != "proposal_pending"
                    or not isinstance(proposal.get("program_response"), Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_proposal_invalid")
            qualification_name = (f"cycle-score-{request_prefix}-q{attempt}.json")
            qualification_request = {**context,
                "response_name": response_name,
                "strategy_policy": dict(strategy_policy),
                "strategy_policy_attestation": dict(
                    strategy_policy_attestation)}
            qualification, measurement = self.oracle_request(
                request_name=qualification_name, payload=qualification_request)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            expected_oracle_action = ("seed_qualification_feedback"
                if action in {"source_seed_qualification", "seed_qualification"}
                else "qualification_feedback")
            score = qualification.get("score")
            attestation = qualification.get("attestation")
            if (qualification.get("action") != expected_oracle_action
                    or qualification.get("task_digest") != task_digest
                    or qualification.get("strategy_policy_digest")
                        != strategy_policy.get("policy_digest")
                    or qualification.get("oracle_public_key_hex")
                        != oracle_public_key_hex
                    or not isinstance(score, Mapping)
                    or type(score.get("candidate_qualified")) is not bool
                    or not isinstance(attestation, Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_qualification_packet_invalid")
            feedback_name = f"{request_prefix}-f{attempt}.json"
            feedback_request = {"schema_version":
                    "sentientos.boolean_procedure_cycle_runner_request:v2",
                "action": "qualification_feedback",
                "arm_condition": arm_condition,
                "protocol_digest": protocol_digest,
                "scorer_software_digest": scorer_software_digest,
                "signing_key_id": signing_key_id,
                "acquisition_release_digest": acquisition_release.get(
                    "release_digest"),
                "strategy_policy_digest": strategy_policy.get("policy_digest"),
                "task_digest": task_digest,
                "oracle_public_key_hex": oracle_public_key_hex,
                "score": dict(score), "attestation": dict(attestation)}
            feedback, measurement = self.runner_request(
                arm_condition=arm_condition, request_name=feedback_name,
                payload=feedback_request)
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            if (feedback.get("action") != "qualification_feedback"
                    or feedback.get("arm_condition") != arm_condition
                    or feedback.get("task_digest") != task_digest
                    or feedback.get("strategy_policy_digest")
                        != strategy_policy.get("policy_digest")):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_feedback_binding_invalid")
            if feedback.get("status") == "rejected_and_excluded":
                continue
            if feedback.get("status") != "qualified":
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_runner_feedback_status_invalid")
            retained_name = f"{request_prefix}-retained.json"
            retained, measurement = self.runner_request(
                arm_condition=arm_condition, request_name=retained_name,
                payload={"schema_version":
                        "sentientos.boolean_procedure_cycle_runner_request:v2",
                    "action": "retained_candidate",
                    "arm_condition": arm_condition,
                    "protocol_digest": protocol_digest,
                    "scorer_software_digest": scorer_software_digest,
                    "signing_key_id": signing_key_id,
                    "acquisition_release_digest": acquisition_release.get(
                        "release_digest"),
                    "strategy_policy_digest": strategy_policy.get(
                        "policy_digest"), "task_digest": task_digest})
            if measurement is not None:
                costs.append(self.process_cost_record(measurement))
            if (retained.get("action") != "retained_candidate"
                    or retained.get("status") != "qualified"
                    or retained.get("task_digest") != task_digest
                    or not isinstance(retained.get("program_response"), Mapping)
                    or retained["program_response"].get("status") != "candidate"):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_retained_candidate_invalid")
            return {"runner_response_name": retained_name[:-5]
                    + ".response.json", "runner_packet": dict(retained),
                "search_work": dict(retained.get("search_work", {})),
                "status": "qualified"}, costs
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_candidate_round_limit_reached")


def summarize_process_costs(
        records: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Summarize child costs or combine previously summarized child costs."""
    records = list(records)
    summary_fields = {"process_count", "wall_clock_ns", "cpu_time_ns",
        "cpu_measurement_count", "peak_memory_bytes",
        "peak_memory_measurement_count"}
    if records and all(isinstance(record, Mapping)
            and set(record) == summary_fields for record in records):
        totals = {key: 0 for key in summary_fields}
        for record in records:
            if any(type(value) is not int or value < 0
                    for value in record.values()):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_measurement_invalid")
            if (record["cpu_measurement_count"] > record["process_count"]
                    or record["peak_memory_measurement_count"]
                        > record["process_count"]):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_measurement_invalid")
            totals["process_count"] += record["process_count"]
            totals["wall_clock_ns"] += record["wall_clock_ns"]
            totals["cpu_time_ns"] += record["cpu_time_ns"]
            totals["cpu_measurement_count"] += record[
                "cpu_measurement_count"]
            totals["peak_memory_bytes"] = max(
                totals["peak_memory_bytes"], record["peak_memory_bytes"])
            totals["peak_memory_measurement_count"] += record[
                "peak_memory_measurement_count"]
        return totals
    wall = cpu = cpu_count = peak = peak_count = 0
    for record in records:
        if (not isinstance(record, Mapping)
                or set(record) not in (
                    {"wall_clock_ns", "cpu_time_ns", "peak_memory_bytes"},
                    {"wall_clock_ns", "cpu_time_ns", "peak_memory_bytes",
                        "receipt_ref"})
                or type(record.get("wall_clock_ns")) is not int
                or record["wall_clock_ns"] < 0):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_measurement_invalid")
        wall += record["wall_clock_ns"]
        cpu_value = record.get("cpu_time_ns")
        peak_value = record.get("peak_memory_bytes")
        if cpu_value is not None:
            if type(cpu_value) is not int or cpu_value < 0:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_measurement_invalid")
            cpu += cpu_value
            cpu_count += 1
        if peak_value is not None:
            if type(peak_value) is not int or peak_value < 0:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_measurement_invalid")
            peak = max(peak, peak_value)
            peak_count += 1
        if "receipt_ref" in record:
            receipt_ref = record["receipt_ref"]
            if (not isinstance(receipt_ref, Mapping)
                    or set(receipt_ref) != {"request_digest", "record_digest"}
                    or any(not isinstance(receipt_ref.get(key), str)
                        or _DIGEST.fullmatch(receipt_ref[key]) is None
                        for key in ("request_digest", "record_digest"))):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_cost_receipt_binding_invalid")
    return {"process_count": len(records), "wall_clock_ns": wall,
        "cpu_time_ns": cpu, "cpu_measurement_count": cpu_count,
        "peak_memory_bytes": peak,
        "peak_memory_measurement_count": peak_count}


def audit_lifecycle_process_cost_receipts(*, checkpoint: Mapping[str, Any],
        receipt_records: Sequence[Mapping[str, Any]],
        observed_process_cost_receipt_refs: Sequence[Mapping[str, Any]]
            | None = None) -> dict[str, Any]:
    """Audit checkpoint costs and optionally reconcile runtime observations."""
    checkpoint = _validate_checkpoint_value(checkpoint=checkpoint)
    by_request: dict[str, Mapping[str, Any]] = {}
    extras = 0
    refs = [ref for stage in checkpoint.get("completed_stages", [])
        for ref in checkpoint.get("stage_process_cost_receipts", {}).get(
            stage, [])]
    expected = {ref["request_digest"]: ref["record_digest"] for ref in refs}
    for record in receipt_records:
        if not isinstance(record, Mapping):
            extras += 1
            continue
        request_digest = record.get("request_digest")
        if not isinstance(request_digest, str) or request_digest not in expected:
            extras += 1
            continue
        semantic = {key: value for key, value in record.items()
            if key != "record_digest"}
        if (request_digest in by_request
                or set(record) != {"schema_version", "role", "arm_condition",
                    "request_name", "payload_digest", "response",
                    "wall_clock_ns", "cpu_time_ns", "peak_memory_bytes",
                    "request_digest", "record_digest"}
                or not isinstance(request_digest, str)
                or _DIGEST.fullmatch(request_digest) is None
                or record.get("record_digest") != expected[request_digest]
                or record.get("record_digest") != _digest(semantic)
                or record.get("schema_version")
                    != "sentientos.boolean_cycle_process_cost_receipt:v1"
                or record.get("request_digest") != _digest({
                    "role": record.get("role"),
                    "arm_condition": record.get("arm_condition"),
                    "request_name": record.get("request_name"),
                    "payload_digest": record.get("payload_digest")})
                or not isinstance(record.get("response"), Mapping)
                or type(record.get("wall_clock_ns")) is not int
                or record["wall_clock_ns"] < 0
                or (record.get("cpu_time_ns") is not None
                    and (type(record["cpu_time_ns"]) is not int
                        or record["cpu_time_ns"] < 0))
                or (record.get("peak_memory_bytes") is not None
                    and (type(record["peak_memory_bytes"]) is not int
                        or record["peak_memory_bytes"] < 0))):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_process_cost_receipt_invalid")
        by_request[request_digest] = record
    missing = sorted(set(expected) - set(by_request))
    bound_costs = summarize_process_costs([{
        "wall_clock_ns": record["wall_clock_ns"],
        "cpu_time_ns": record["cpu_time_ns"],
        "peak_memory_bytes": record["peak_memory_bytes"]}
        for request_digest, record in by_request.items()
        if request_digest in expected])
    legacy_unbound = checkpoint.get("legacy_unbound_process_count",
        checkpoint["process_cost"]["process_count"])
    totals_match = (not missing and legacy_unbound == 0
        and bound_costs == checkpoint["process_cost"])
    observed: dict[str, str] | None = None
    if observed_process_cost_receipt_refs is not None:
        observed = {}
        for receipt_ref in observed_process_cost_receipt_refs:
            if (not isinstance(receipt_ref, Mapping)
                    or set(receipt_ref) != {"request_digest", "record_digest"}
                    or any(not isinstance(receipt_ref.get(key), str)
                        or _DIGEST.fullmatch(receipt_ref[key]) is None
                        for key in ("request_digest", "record_digest"))):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_cost_receipt_binding_invalid")
            request_digest = receipt_ref["request_digest"]
            record_digest = receipt_ref["record_digest"]
            if (request_digest in observed
                    and observed[request_digest] != record_digest):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_process_cost_receipt_binding_invalid")
            observed[request_digest] = record_digest
    observed_calls_match = observed is not None and observed == expected
    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt_audit:v2",
        "scope": "checkpoint-referenced-receipts-with-runtime-observation-check",
        "checkpoint_digest": checkpoint["state_digest"],
        "authority": False,
        "bound_receipt_count": len(by_request),
        "missing_receipt_count": len(missing),
        "unbound_extra_receipt_count": extras,
        "runtime_observed_process_call_count": len(observed or {}),
        "runtime_observed_calls_missing_checkpoint_binding_count": (
            len(set(observed or {}) - set(expected))),
        "checkpoint_refs_not_runtime_observed_count": (
            len(set(expected) - set(observed or {}))),
        "runtime_observed_record_digest_mismatch_count": (
            sum(observed[request_digest] != expected[request_digest]
                for request_digest in set(observed or {}) & set(expected))),
        "runtime_observed_calls_all_checkpoint_bound": observed_calls_match,
        "legacy_unbound_process_count": legacy_unbound,
        "bound_process_cost": bound_costs,
        "checkpoint_process_cost": dict(checkpoint["process_cost"]),
        "bound_totals_match_checkpoint": totals_match,
        "complete_process_costs_validated": False,
        "complete": totals_match and (
            observed is None or observed_calls_match)}
    return {**semantic, "audit_digest": _digest(semantic)}


def acquire_seed_roster(*, runtime: CycleLifecycleRuntime,
        roster: Mapping[str, Any], cohort_digest: str,
        seed_cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        oracle_public_key_hex: str, procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str], request_prefix: str,
        source: bool = False) -> tuple[Mapping[str, Any],
            list[dict[str, Any]], list[dict[str, Any]]]:
    """Acquire and independently close the source or strategy-seed roster."""
    from tools.prepare_cognition_cycle_cohort import audit_cycle_seed_cohort
    from tools.score_boolean_procedure_cycle_independent import (
        release_boolean_procedure_acquisition_examples,
    )

    try:
        audit_cycle_seed_cohort(cohort=roster)
    except ValueError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_seed_roster_invalid") from exc
    roster_digest = _digest(roster)
    if (roster_digest != (cohort_digest if source else seed_cohort_digest)
            or not isinstance(request_prefix, str)
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,48}", request_prefix) is None
            or (source and cohort_digest != seed_cohort_digest)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_seed_roster_binding_invalid")
    response_refs: dict[str, str] = {}
    policy_bindings: dict[str, Any] = {}
    task_results: list[dict[str, Any]] = []
    costs: list[dict[str, Any]] = []
    for index, entry in enumerate(roster["tasks"]):
        task = entry["task"]
        task_digest = boolean_procedure_task_digest(task=task)
        policy = build_seed_policy(cohort=roster, task_index=index,
            procedure_archive_digest=procedure_archive_digest,
            strategy_revisions=strategy_revisions)
        policy_name = f"cycle-score-{request_prefix}-policy-{index}.json"
        policy_packet, measurement = runtime.attest_seed_policy(
            request_name=policy_name, cohort_digest=cohort_digest,
            seed_cohort_digest=seed_cohort_digest,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, seed_task_index=index,
            strategy_policy=policy, source=source)
        policy_costs: list[dict[str, Any]] = []
        if measurement is not None:
            cost = runtime.process_cost_record(measurement)
            if cost is not None:
                costs.append(cost)
                policy_costs.append(cost)
        attestation = policy_packet.get("attestation")
        if not isinstance(attestation, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_policy_attestation_invalid")
        release = release_boolean_procedure_acquisition_examples(task=task)
        action = ("source_seed_qualification" if source
            else "seed_qualification")
        context = {"schema_version":
                "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": action, "cohort_digest": cohort_digest,
            "seed_cohort_digest": seed_cohort_digest,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "generation_index": entry["generation_index"],
            "seed_task_index": index, "arm_condition": "no-library-no-history",
            "task_digest": task_digest}
        acquired, acquisition_costs = runtime.acquire_one(
            arm_condition="no-library-no-history",
            request_prefix=f"{request_prefix}-t{index}",
            acquisition_release=release, strategy_policy=policy,
            strategy_policy_attestation=attestation,
            oracle_public_key_hex=oracle_public_key_hex,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id,
            qualification_context=context)
        task_costs = [*policy_costs, *acquisition_costs]
        costs.extend(acquisition_costs)
        if acquired.get("status") != "qualified":
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_candidate_not_qualified")
        response_name = acquired.get("runner_response_name")
        runner_packet = acquired.get("runner_packet")
        if (not isinstance(response_name, str)
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                    response_name) is None
                or not isinstance(runner_packet, Mapping)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_runner_response_invalid")
        response_refs[task_digest] = response_name
        policy_bindings[task_digest] = {
            "strategy_policy": dict(policy),
            "strategy_policy_attestation": dict(attestation)}
        task_results.append({"task_digest": task_digest,
            "strategy_policy_digest": policy["policy_digest"],
            "runner_response_name": response_name,
            "search_work": dict(acquired.get("search_work", {})),
            "process_cost": summarize_process_costs(task_costs)})
    close_action = "source_seed_close" if source else "seed_close"
    close_name = ("source-seed-close.json" if source
        else "cycle-score-seed-close.json")
    close_packet, measurement = runtime.close_cohort(
        request_name=close_name, action=close_action,
        cohort_digest=cohort_digest, seed_cohort_digest=seed_cohort_digest,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id,
        oracle_public_key_hex=oracle_public_key_hex,
        responses=response_refs,
        policy_bindings=policy_bindings)
    if measurement is not None:
        cost = runtime.process_cost_record(measurement)
        if cost is not None:
            costs.append(cost)
    return close_packet, task_results, costs


def acquire_target_generation(*, runtime: CycleLifecycleRuntime,
        cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        generation_index: int, seed_close_receipt: Mapping[str, Any],
        generation_close_results: Sequence[Mapping[str, Any]],
        procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        oracle_public_key: bytes, oracle_public_key_hex: str,
        request_prefix: str,
        sequence_minimum_depth_certificates: Mapping[str, Mapping[str, Any]]
            | None = None,
        progress_callback: Callable[[int, str, int, int, str], None]
            | None = None) -> tuple[Mapping[str, Any],
            dict[str, list[dict[str, Any]]], list[dict[str, Any]],
            Mapping[str, Any] | None]:
    """Acquire all matched arms/tasks and close one target generation."""
    from tools.prepare_cognition_cycle_cohort import (
        audit_boolean_procedure_cycle_roster,
        audit_cycle_seed_cohort,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        release_boolean_procedure_acquisition_examples,
    )

    try:
        audit_boolean_procedure_cycle_roster(cohort=cohort,
            sequence_minimum_depth_certificates=(
                sequence_minimum_depth_certificates))
        audit_cycle_seed_cohort(cohort=seed_cohort)
    except ValueError as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_target_roster_invalid") from exc
    if (type(generation_index) is not int or not 0 <= generation_index < 3
            or len(generation_close_results) != generation_index
            or not isinstance(request_prefix, str)
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,24}", request_prefix) is None
            or not isinstance(oracle_public_key, bytes)
            or len(oracle_public_key) != 32
            or oracle_public_key.hex() != oracle_public_key_hex):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_target_generation_binding_invalid")
    cohort_digest = _digest(cohort)
    seed_cohort_digest = _digest(seed_cohort)
    condition_responses: dict[str, dict[str, str]] = {}
    condition_bindings: dict[str, dict[str, Any]] = {}
    task_results: dict[str, list[dict[str, Any]]] = {}
    costs: list[dict[str, Any]] = []
    generation = cohort["generations"][generation_index]
    for arm_condition in CYCLE_CONDITIONS:
        tasks = generation["tasks_by_condition"][arm_condition]
        if progress_callback is not None:
            progress_callback(generation_index, arm_condition, 0, len(tasks),
                "generation_arm_started")
        condition_responses[arm_condition] = {}
        condition_bindings[arm_condition] = {}
        task_results[arm_condition] = []
        library_inventory_digest = None
        if arm_condition.startswith("library-"):
            arm_inventory = runtime.load_private_cycle_library_inventory(
                expected_archive_digest=procedure_archive_digest,
                output_type="boolean", arm_condition=arm_condition)
            library_inventory_digest = arm_inventory["inventory_digest"]
        policies = [build_target_policy(cohort=cohort,
            seed_cohort=seed_cohort, task=task,
            arm_condition=arm_condition,
            generation_index=generation_index,
            seed_close_receipt=seed_close_receipt,
            generation_close_results=generation_close_results,
            procedure_archive_digest=procedure_archive_digest,
            strategy_revisions=strategy_revisions,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id,
            oracle_public_key=oracle_public_key,
            library_inventory_digest=library_inventory_digest)
            for task in tasks]
        policy_costs_by_task: list[list[dict[str, Any]]] = [
            [] for _ in tasks]
        batch_policy_cost: Mapping[str, int | None] | None = None
        if policies[0]["history_policy"] in {
                "static_seed", "cumulative_closed_generations"}:
            policy_packets, measurement = runtime.attest_target_policy_batch(
                request_name=f"cycle-score-{request_prefix}-g{generation_index}-"
                    f"{_RUNNER_SLUGS[arm_condition]}-policy-batch.json",
                policies=policies, cohort_digest=cohort_digest,
                seed_cohort_digest=seed_cohort_digest,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id,
                seed_close_result_name="cycle-score-seed-close.result.json",
                generation_close_result_names=[
                    f"cycle-score-generation-{index}-close.result.json"
                    for index in range(generation_index)])
            if measurement is not None:
                batch_policy_cost = runtime.process_cost_record(measurement)
                costs.append(batch_policy_cost)
        else:
            policy_packets = []
            for task_index, policy in enumerate(policies):
                policy_packet, measurement = runtime.attest_target_policy(
                    request_name=f"cycle-score-{request_prefix}-g{generation_index}-"
                        f"{_RUNNER_SLUGS[arm_condition]}-t{task_index}-policy.json",
                    policy=policy, cohort_digest=cohort_digest,
                    seed_cohort_digest=seed_cohort_digest,
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    seed_close_result_name="cycle-score-seed-close.result.json",
                    generation_close_result_names=[
                        f"cycle-score-generation-{index}-close.result.json"
                        for index in range(generation_index)])
                policy_packets.append({"strategy_policy": dict(policy),
                    "attestation": policy_packet.get("attestation")})
                if measurement is not None:
                    policy_cost = runtime.process_cost_record(measurement)
                    costs.append(policy_cost)
                    policy_costs_by_task[task_index].append(policy_cost)

        for task_index, (task, policy, policy_packet) in enumerate(zip(
                tasks, policies, policy_packets)):
            task_digest = boolean_procedure_task_digest(task=task)
            if policy_packet.get("strategy_policy") != dict(policy):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_target_policy_attestation_invalid")
            attestation = policy_packet.get("attestation")
            if not isinstance(attestation, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_target_policy_attestation_invalid")
            slug = _RUNNER_SLUGS[arm_condition]
            task_prefix = f"{request_prefix}-g{generation_index}-{slug}-t{task_index}"
            per_task_policy_costs = list(policy_costs_by_task[task_index])
            shared_policy_costs: list[dict[str, Any]] = []
            if task_index == 0 and batch_policy_cost is not None:
                # Charge shared selection replay exactly once in the arm total.
                shared_policy_costs.append(dict(batch_policy_cost))
            policy_costs = [*per_task_policy_costs, *shared_policy_costs]
            release = release_boolean_procedure_acquisition_examples(task=task)
            acquired, acquisition_costs = runtime.acquire_one(
                arm_condition=arm_condition, request_prefix=task_prefix,
                acquisition_release=release, strategy_policy=policy,
                strategy_policy_attestation=attestation,
                oracle_public_key_hex=oracle_public_key_hex,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id,
                qualification_context={"schema_version":
                        "sentientos.boolean_procedure_cycle_oracle_request:v1",
                    "action": "qualification",
                    "cohort_digest": cohort_digest,
                    "seed_cohort_digest": seed_cohort_digest,
                    "protocol_digest": protocol_digest,
                    "scorer_software_digest": scorer_software_digest,
                    "signing_key_id": signing_key_id,
                    "generation_index": generation_index,
                    "arm_condition": arm_condition,
                    "task_digest": task_digest})
            costs.extend(acquisition_costs)
            task_costs = [*policy_costs, *acquisition_costs]
            response_name = acquired.get("runner_response_name")
            if (acquired.get("status") not in {"qualified",
                    "search_exhausted", "search_budget_exceeded"}
                    or not isinstance(response_name, str)
                    or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                        response_name) is None
                    or not isinstance(acquired.get("runner_packet"), Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_target_candidate_not_qualified")
            condition_responses[arm_condition][task_digest] = response_name
            condition_bindings[arm_condition][task_digest] = {
                "policy": dict(policy), "attestation": dict(attestation)}
            task_results[arm_condition].append({"task_digest": task_digest,
                "task_depth": cycle_scorer._recursive_program_cost(
                    task["program"]),
                "strategy_policy_digest": policy["policy_digest"],
                "acquisition_status": acquired["status"],
                "runner_response_name": response_name,
                "search_work": dict(acquired.get("search_work", {})),
                "per_task_policy_process_cost": summarize_process_costs(
                    per_task_policy_costs),
                "shared_policy_process_cost": summarize_process_costs(
                    shared_policy_costs),
                "acquisition_process_cost": summarize_process_costs(
                    acquisition_costs),
                "process_cost": summarize_process_costs(task_costs)})
            if progress_callback is not None:
                progress_callback(generation_index, arm_condition,
                    task_index + 1, len(tasks), "target_attempt_resolved")
    close_packet, measurement = runtime.close_cohort(
        request_name=f"cycle-score-generation-{generation_index}-close.json",
        action="generation_close", cohort_digest=cohort_digest,
        seed_cohort_digest=seed_cohort_digest,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id,
        oracle_public_key_hex=oracle_public_key_hex,
        responses=condition_responses, policy_bindings=condition_bindings,
        generation_index=generation_index)
    close_cost = None
    if measurement is not None:
        close_cost = runtime.process_cost_record(measurement)
        if close_cost is not None:
            costs.append(close_cost)
    return close_packet, task_results, costs, close_cost


def _select_stitch_treatment_template(*, inventory: Mapping[str, Any],
        expected_archive_digest: str) -> dict[str, Any]:
    """Select one source-only template under the frozen treatment rule."""
    from tools.stitch_program_candidate_search import (
        StitchCandidateSearchError,
        verify_stitch_program_template,
        verify_stitch_program_template_inventory,
    )

    try:
        checked = verify_stitch_program_template_inventory(
            inventory=inventory,
            expected_archive_digest=expected_archive_digest)
        templates = [verify_stitch_program_template(template=item)
            for item in checked["templates"]]
    except (StitchCandidateSearchError, TypeError, ValueError) as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stitch_treatment_inventory_invalid") from exc
    eligible = [template for template in templates
        if type(template.get("source_use_count")) is int
            and template["source_use_count"] >= 2]
    if not eligible:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stitch_treatment_template_unavailable")
    eligible.sort(key=lambda template: (-template["source_use_count"],
        template["template_digest"]))
    return eligible[0]


def acquire_treatment_generation(*, runtime: CycleLifecycleRuntime,
        cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        generation_index: int, procedure_archive_digest: str,
        library_inventory: Mapping[str, Any] | None,
        stitch_template: Mapping[str, Any] | None,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, oracle_public_key: bytes,
        request_prefix: str, treatment_version: str = "v1",
        treatment_inventories: Mapping[str, Mapping[str, Any]] | None = None,
        progress_callback: Callable[[int | None, str | None, int, int, str],
            None] | None = None
        ) -> tuple[Mapping[str, Any],
            dict[str, list[dict[str, Any]]], list[dict[str, Any]],
            Mapping[str, Any] | None]:
    """Acquire and independently close all three matched source treatments."""
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V2,
        TREATMENT_ARM_CONDITION_V4,
        TREATMENT_ARM_CONDITION_V5,
        TREATMENT_ARM_CONDITION_V6,
        TREATMENT_BINDING_SCHEMA_V3,
        TREATMENT_BINDING_SCHEMA_V4,
        TREATMENT_BINDING_SCHEMA_V5,
        TREATMENT_BINDING_SCHEMA_V6,
        TREATMENT_BINDING_SCHEMA,
        TREATMENT_BINDING_SCHEMA_V2,
    )
    from tools.boolean_procedure_cycle_treatment_runner import (
        TREATMENT_ARM_CONDITION,
    )
    from tools.prepare_cognition_cycle_cohort import (
        audit_boolean_procedure_cycle_roster,
        audit_cycle_seed_cohort,
    )
    from tools.boolean_procedure_cycle_library import (
        CycleLibraryCandidateError,
        verify_cycle_library_candidate_inventory,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        release_boolean_procedure_acquisition_examples,
    )
    from tools.stitch_program_candidate_search import (
        StitchCandidateSearchError,
        verify_stitch_program_template,
    )

    if (type(generation_index) is not int or not 0 <= generation_index < 3
            or not isinstance(request_prefix, str)
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", request_prefix) is None
            or not isinstance(procedure_archive_digest, str)
            or _DIGEST.fullmatch(procedure_archive_digest) is None
            or not isinstance(oracle_public_key, bytes)
            or len(oracle_public_key) != 32):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_binding_invalid")
    if treatment_version not in {"v1", "v2", "v3", "v4", "v5", "v6"}:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_version_invalid")
    if treatment_version == "v1" and treatment_inventories is not None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid")
    if treatment_version == "v2" and (library_inventory is not None
            or stitch_template is not None
            or not isinstance(treatment_inventories, Mapping)
            or set(treatment_inventories) != {"retained_static",
                "retained_cumulative"}):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid")
    if treatment_version in {"v3", "v4", "v5", "v6"} and (library_inventory is not None
            or stitch_template is not None or treatment_inventories is not None):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid")
    try:
        audit_boolean_procedure_cycle_roster(cohort=cohort)
        audit_cycle_seed_cohort(cohort=seed_cohort)
        if treatment_version == "v1":
            if library_inventory is None or stitch_template is None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_generation_material_invalid")
            library = verify_cycle_library_candidate_inventory(
                inventory=library_inventory,
                expected_archive_digest=procedure_archive_digest,
                input_type="text", output_type="boolean")
            template = verify_stitch_program_template(template=stitch_template)
            inventories = {}
        elif treatment_version == "v2":
            library = None
            template = None
            inventories = {
                treatment_id: verify_cycle_library_candidate_inventory(
                    inventory=inventory,
                    expected_archive_digest=procedure_archive_digest,
                    input_type="text", output_type="boolean")
                for treatment_id, inventory in treatment_inventories.items()}
        else:
            library = None
            template = None
            inventories = {}
    except (CycleLibraryCandidateError, StitchCandidateSearchError,
            TypeError, ValueError) as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid") from exc
    if (treatment_version == "v1" and (
            template["source_archive_digest"] != procedure_archive_digest
            or template["source_input_type"] != "text"
            or template["source_output_type"] != "boolean"
            or library["procedure_archive_digest"] != procedure_archive_digest)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid")
    if treatment_version == "v2" and any(
            inventory["procedure_archive_digest"] != procedure_archive_digest
            for inventory in inventories.values()):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_generation_material_invalid")

    cohort_digest = _digest(cohort)
    seed_cohort_digest = _digest(seed_cohort)
    generation = cohort["generations"][generation_index]
    treatment_results: dict[str, dict[str, dict[str, Any]]] = {}
    task_results: dict[str, list[dict[str, Any]]] = {}
    costs: list[dict[str, Any]] = []
    search_digest = current_treatment_search_implementation_digest()

    treatment_conditions = (
        TREATMENT_ARM_CONDITION_V6 if treatment_version == "v6" else
        TREATMENT_ARM_CONDITION if treatment_version == "v1" else
        TREATMENT_ARM_CONDITION_V2 if treatment_version == "v2" else
        TREATMENT_ARM_CONDITION_V5 if treatment_version == "v5" else
        TREATMENT_ARM_CONDITION_V4 if treatment_version == "v4" else
        TREATMENT_ARM_CONDITION_V3)
    candidate_evaluations_per_attempt = (
        PROCEDURE_HISTORY_CANDIDATE_EVALUATIONS_PER_ATTEMPT
        if treatment_version == "v2" else
        TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT)
    for treatment_id, arm_condition in treatment_conditions.items():
        tasks = generation["tasks_by_condition"][arm_condition]
        if progress_callback is not None:
            progress_callback(generation_index, arm_condition, 0, len(tasks),
                f"treatment_{treatment_id}_acquisition_started")
        treatment_results[treatment_id] = {}
        task_results[treatment_id] = []
        for task_index, task in enumerate(tasks):
            task_digest = boolean_procedure_task_digest(task=task)
            selected_inventory = (inventories.get(treatment_id)
                if treatment_version == "v2" else
                library if treatment_id == "retained_procedure" else None)
            material_digest = (None if treatment_id in {
                "primitive", "failure_conflict", "fail_fast",
                "shared_prefix", "failure_conflict_cached",
                "failure_conflict_uncached"} else
                selected_inventory["inventory_digest"]
                if treatment_id in {"retained_static", "retained_cumulative"}
                    or treatment_id == "retained_procedure" else
                template["template_digest"])
            try:
                binding = build_cycle_treatment_binding(
                    treatment_id=treatment_id, task_digest=task_digest,
                    protocol_digest=protocol_digest,
                    source_archive_digest=procedure_archive_digest,
                    search_implementation_digest=search_digest,
                    max_candidate_evaluations=(
                        candidate_evaluations_per_attempt),
                    authorized_material_digest=material_digest,
                    schema_version=(TREATMENT_BINDING_SCHEMA_V6
                        if treatment_version == "v6" else
                        TREATMENT_BINDING_SCHEMA_V3
                        if treatment_version == "v3" else
                        TREATMENT_BINDING_SCHEMA_V5
                        if treatment_version == "v5" else
                        TREATMENT_BINDING_SCHEMA_V4
                        if treatment_version == "v4" else
                        TREATMENT_BINDING_SCHEMA_V2
                        if treatment_version == "v2" else
                        TREATMENT_BINDING_SCHEMA))
            except ValueError as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_binding_invalid") from exc
            binding_packet, measurement = runtime.attest_treatment_binding(
                request_name=(f"cycle-score-treatment-binding-g{generation_index}-"
                    f"{treatment_id}-t{task_index}.json"),
                treatment_binding=binding, cohort_digest=cohort_digest,
                seed_cohort_digest=seed_cohort_digest,
                generation_index=generation_index,
                arm_condition=arm_condition, protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id,
                oracle_public_key=oracle_public_key)
            treatment_attestation = binding_packet.get("attestation")
            if not isinstance(treatment_attestation, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_attestation_invalid")
            task_costs: list[Mapping[str, Any]] = []
            if measurement is not None:
                cost = runtime.process_cost_record(measurement)
                costs.append(cost)
                task_costs.append(cost)
            acquisition_release = release_boolean_procedure_acquisition_examples(
                task=task)
            task_prefix = (f"{request_prefix}-g{generation_index}-"
                f"{treatment_id}-t{task_index}")
            acquired, acquisition_costs = runtime.acquire_treatment_task(
                request_prefix=task_prefix, cohort_digest=cohort_digest,
                seed_cohort_digest=seed_cohort_digest,
                generation_index=generation_index,
                arm_condition=arm_condition, treatment_binding=binding,
                treatment_binding_attestation=treatment_attestation,
                acquisition_release=acquisition_release,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id,
                oracle_public_key=oracle_public_key,
                max_attempts=TREATMENT_MAX_ATTEMPTS_PER_TASK,
                library_inventory=(selected_inventory if treatment_id in {
                    "retained_procedure", "retained_static",
                    "retained_cumulative"} else None),
                stitch_template=(template if treatment_id ==
                    "stitch_abstraction" else None))
            costs.extend(acquisition_costs)
            task_costs.extend(acquisition_costs)
            response_name = acquired.get("runner_response_name")
            if (acquired.get("status") not in {"qualified",
                    "search_exhausted", "search_budget_exceeded",
                    "attempt_limit_reached"}
                    or not isinstance(response_name, str)
                    or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.response\.json",
                        response_name) is None
                    or not isinstance(acquired.get("runner_packet"), Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_candidate_unresolved")
            treatment_results[treatment_id][task_digest] = {
                "response_name": response_name,
                "treatment_binding": dict(binding),
                "treatment_binding_attestation": dict(treatment_attestation)}
            runner_packet = acquired["runner_packet"]
            cumulative_search_work = acquired.get("cumulative_search_work")
            if cumulative_search_work is None:
                # Compatibility for narrow injected runtimes: production
                # CycleLifecycleRuntime always returns all proposal attempts.
                cumulative_search_work = {
                    "proposal_attempt_count": 1,
                    "candidate_evaluations": runner_packet.get(
                        "candidate_evaluations", 0),
                    "candidate_example_evaluations": runner_packet.get(
                        "candidate_example_evaluations", 0),
                    "failure_conflict_work": runner_packet.get(
                        "failure_conflict_work", {
                            "explanations_derived": 0,
                            "applicability_checks": 0,
                            "candidate_programs_pruned": 0,
                            "partial_operator_applications": 0,
                            "partial_operator_application_budget": 0,
                            "noop_cache_entries": 0, "noop_cache_hits": 0,
                            "noop_cache_misses": 0,
                            "noop_cache_capacity_bypasses": 0,
                            "noop_cache_capacity": 0,
                            "budget_exhausted": False}),
                    "shared_prefix_work": runner_packet.get(
                        "shared_prefix_work", {
                            "enabled": False, "cache_capacity": 0,
                            "cache_entries": 0, "cache_hits": 0,
                            "cache_misses": 0,
                            "capacity_bypasses": 0,
                            "operator_applications": 0,
                            "operator_applications_avoided": 0,
                            "operator_applications_without_cache": 0})}
            if (not isinstance(cumulative_search_work, Mapping)
                    or type(cumulative_search_work.get(
                        "proposal_attempt_count")) is not int
                    or cumulative_search_work["proposal_attempt_count"] < 1
                    or any(type(cumulative_search_work.get(field)) is not int
                        or cumulative_search_work[field] < 0 for field in (
                            "candidate_evaluations",
                            "candidate_example_evaluations"))
                    or not isinstance(cumulative_search_work.get(
                        "failure_conflict_work"), Mapping)
                    or not isinstance(cumulative_search_work.get(
                        "shared_prefix_work"), Mapping)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_search_work_invalid")
            task_results[treatment_id].append({
                "task_digest": task_digest,
                "task_depth": cycle_scorer._recursive_program_cost(
                    task["program"]),
                "acquisition_status": acquired["status"],
                "treatment_binding_digest": binding["binding_digest"],
                "runner_response_name": response_name,
                "_runner_packet": dict(runner_packet),
                "proposal_attempt_count": cumulative_search_work[
                    "proposal_attempt_count"],
                "candidate_evaluations": cumulative_search_work[
                    "candidate_evaluations"],
                "candidate_example_evaluations": cumulative_search_work[
                    "candidate_example_evaluations"],
                **({"failure_conflict_work": dict(cumulative_search_work[
                    "failure_conflict_work"])}
                    if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS else {}),
                **({"shared_prefix_work": {"enabled": True,
                    **dict(cumulative_search_work["shared_prefix_work"])}}
                    if treatment_id == "shared_prefix" else {}),
                "process_cost": summarize_process_costs(task_costs)})
            if progress_callback is not None:
                progress_callback(generation_index, arm_condition,
                    task_index + 1, len(tasks),
                    f"treatment_{treatment_id}_target_resolved")

    close_packet, measurement = runtime.close_treatment_generation(
        request_name=(f"cycle-score-failure-conflict-cache-ablation-v6-g{generation_index}-"
            "close.json" if treatment_version == "v6" else
            f"cycle-score-failure-conflict-v3-g{generation_index}-"
            "close.json" if treatment_version == "v3" else
            f"cycle-score-procedure-history-v2-g{generation_index}-"
            "close.json" if treatment_version == "v2" else
            f"cycle-score-treatment-generation-{generation_index}-close.json"),
        cohort_digest=cohort_digest,
        seed_cohort_digest=seed_cohort_digest,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, oracle_public_key=oracle_public_key,
        generation_index=generation_index,
        source_archive_digest=procedure_archive_digest,
        treatment_results=treatment_results,
        treatment_version=treatment_version)
    close_cost = None
    if measurement is not None:
        close_cost = runtime.process_cost_record(measurement)
        costs.append(close_cost)
    return close_packet, task_results, costs, close_cost


def _treatment_generation_public_summary(*, packet: Mapping[str, Any],
        task_results: Mapping[str, Sequence[Mapping[str, Any]]],
        shared_close_process_cost: Mapping[str, Any] | None,
        treatment_version: str = "v1"
        ) -> dict[str, Any]:
    """Reduce treatment close evidence to answers-free comparison metrics."""
    receipt = packet.get("close_receipt")
    final = packet.get("final_score_packets")
    if (not isinstance(receipt, Mapping) or not isinstance(final, Mapping)
            or receipt.get("qualification_complete_before_heldout_scoring")
                is not True):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_summary_invalid")
    summary: dict[str, Any] = {}
    if treatment_version == "v1":
        treatment_conditions = TREATMENT_ARM_CONDITION
    elif treatment_version == "v2":
        treatment_conditions = TREATMENT_ARM_CONDITION_V2
    elif treatment_version == "v3":
        treatment_conditions = TREATMENT_ARM_CONDITION_V3
    elif treatment_version == "v4":
        treatment_conditions = TREATMENT_ARM_CONDITION_V4
    elif treatment_version == "v5":
        treatment_conditions = TREATMENT_ARM_CONDITION_V5
    elif treatment_version == "v6":
        treatment_conditions = TREATMENT_ARM_CONDITION_V6
    else:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_summary_version_invalid")
    for treatment_id in treatment_conditions:
        rows = task_results.get(treatment_id)
        scores = final.get(treatment_id)
        if not isinstance(rows, Sequence) or not isinstance(scores, Mapping):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_treatment_summary_invalid")
        status_counts: dict[str, int] = {}
        qualified = heldout_numerator = heldout_denominator = 0
        candidate_evaluations = example_evaluations = proposal_attempts = 0
        failure_work_totals = {
            "explanations_derived": 0, "applicability_checks": 0,
            "candidate_programs_pruned": 0,
            "partial_operator_applications": 0,
            "partial_operator_application_budget": 0,
            "noop_cache_entries": 0, "noop_cache_hits": 0,
            "noop_cache_misses": 0, "noop_cache_capacity_bypasses": 0,
            "noop_cache_capacity": 0,
            "budget_exhausted_task_count": 0}
        shared_prefix_work_totals = {
            "cache_capacity": 0, "cache_entries": 0, "cache_hits": 0,
            "cache_misses": 0, "capacity_bypasses": 0,
            "operator_applications": 0,
            "operator_applications_avoided": 0,
            "operator_applications_without_cache": 0}
        task_costs = []
        depth_rows: dict[int, dict[str, Any]] = {}
        for row in rows:
            if not isinstance(row, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_summary_invalid")
            status = row.get("acquisition_status")
            task_digest = row.get("task_digest")
            task_depth = row.get("task_depth")
            if (not isinstance(status, str) or not isinstance(task_digest, str)
                    or type(task_depth) is not int or task_depth < 1
                    or task_digest not in scores):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_summary_invalid")
            status_counts[status] = status_counts.get(status, 0) + 1
            attempt_count = row.get("proposal_attempt_count", 1)
            if type(attempt_count) is not int or attempt_count < 1:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_search_work_invalid")
            proposal_attempts += attempt_count
            for field in ("candidate_evaluations",
                    "candidate_example_evaluations"):
                if type(row.get(field)) is not int or row[field] < 0:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_summary_invalid")
            candidate_evaluations += row["candidate_evaluations"]
            example_evaluations += row["candidate_example_evaluations"]
            if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
                work = row.get("failure_conflict_work")
                if not isinstance(work, Mapping):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_failure_work_invalid")
                for field in ("explanations_derived", "applicability_checks",
                        "candidate_programs_pruned",
                        "partial_operator_applications",
                        "partial_operator_application_budget", "noop_cache_entries",
                        "noop_cache_hits", "noop_cache_misses",
                        "noop_cache_capacity_bypasses"):
                    if type(work.get(field)) is not int or work[field] < 0:
                        raise CognitionCycleLifecycleError(
                            "cycle_supervisor_treatment_failure_work_invalid")
                    failure_work_totals[field] += work[field]
                cache_controlled = treatment_id in {
                    "failure_conflict_cached", "failure_conflict_uncached"}
                if (cache_controlled and (
                        type(work.get("noop_cache_enabled")) is not bool
                        or work["noop_cache_enabled"] != (treatment_id ==
                            "failure_conflict_cached")
                        or (not work["noop_cache_enabled"] and (
                            work["noop_cache_hits"] != 0
                            or work["noop_cache_misses"] != 0
                            or work["noop_cache_capacity_bypasses"] != 0)))):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_failure_work_invalid")
                if (type(work.get("noop_cache_capacity")) is not int
                        or (work["noop_cache_capacity"] < 1
                            if not cache_controlled or work.get(
                                "noop_cache_enabled") else
                            work["noop_cache_capacity"] != 0)
                        or ((not cache_controlled or work.get(
                                "noop_cache_enabled"))
                            and work["noop_cache_hits"]
                                + work["noop_cache_misses"]
                                != work["applicability_checks"])
                        or work["noop_cache_capacity_bypasses"]
                            > work["noop_cache_misses"]):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_failure_work_invalid")
                failure_work_totals["noop_cache_capacity"] = max(
                    failure_work_totals["noop_cache_capacity"],
                    work["noop_cache_capacity"])
                if type(work.get("budget_exhausted")) is not bool:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_failure_work_invalid")
                if work["budget_exhausted"]:
                    failure_work_totals["budget_exhausted_task_count"] += 1
            if treatment_id == "shared_prefix":
                work = row.get("shared_prefix_work")
                if (not isinstance(work, Mapping)
                        or work.get("enabled") is not True):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_shared_prefix_work_invalid")
                for field in ("cache_entries", "cache_hits", "cache_misses",
                        "capacity_bypasses", "operator_applications",
                        "operator_applications_avoided",
                        "operator_applications_without_cache"):
                    if type(work.get(field)) is not int or work[field] < 0:
                        raise CognitionCycleLifecycleError(
                            "cycle_supervisor_treatment_shared_prefix_work_invalid")
                    shared_prefix_work_totals[field] += work[field]
                if (type(work.get("cache_capacity")) is not int
                        or work["cache_capacity"] < 1
                        or work["cache_entries"] > work["cache_capacity"]
                        or work["cache_hits"] + work["cache_misses"]
                            != row["candidate_example_evaluations"]
                        or work["capacity_bypasses"]
                            > work["operator_applications"]
                        or work["operator_applications"]
                            + work["operator_applications_avoided"]
                            != work["operator_applications_without_cache"]):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_shared_prefix_work_invalid")
                shared_prefix_work_totals["cache_capacity"] = max(
                    shared_prefix_work_totals["cache_capacity"],
                    work["cache_capacity"])
            process_cost = row.get("process_cost")
            if not isinstance(process_cost, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_summary_invalid")
            task_costs.append(process_cost)
            depth_summary = depth_rows.setdefault(task_depth, {
                "task_count": 0, "qualified_task_count": 0,
                "acquisition_status_counts": {},
                "proposal_attempt_count": 0,
                "heldout_accuracy_numerator": 0,
                "heldout_accuracy_denominator": 0,
                "candidate_evaluations": 0,
                "candidate_example_evaluations": 0,
                "task_process_costs": []})
            depth_summary["task_count"] += 1
            depth_summary["proposal_attempt_count"] += attempt_count
            depth_summary["acquisition_status_counts"][status] = (
                depth_summary["acquisition_status_counts"].get(status, 0) + 1)
            depth_summary["candidate_evaluations"] += row[
                "candidate_evaluations"]
            depth_summary["candidate_example_evaluations"] += row[
                "candidate_example_evaluations"]
            depth_summary["task_process_costs"].append(process_cost)
            final_task = scores[task_digest]
            qualification = final_task.get("qualification_score")
            heldout = final_task.get("heldout_score")
            if (not isinstance(qualification, Mapping)
                    or type(qualification.get("candidate_qualified")) is not bool
                    or (heldout is not None and not isinstance(heldout, Mapping))):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_summary_invalid")
            if qualification["candidate_qualified"]:
                qualified += 1
                depth_summary["qualified_task_count"] += 1
                if heldout is None:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_summary_invalid")
                top = heldout.get("heldout_accuracy_numerator")
                bottom = heldout.get("heldout_accuracy_denominator")
                if (type(top) is not int or type(bottom) is not int
                        or bottom < 1 or not 0 <= top <= bottom):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_treatment_summary_invalid")
                heldout_numerator += top
                heldout_denominator += bottom
                depth_summary["heldout_accuracy_numerator"] += top
                depth_summary["heldout_accuracy_denominator"] += bottom
            elif heldout is not None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_summary_invalid")
        depth_summary_by_depth = {}
        for task_depth, values in sorted(depth_rows.items()):
            depth_summary_by_depth[str(task_depth)] = {
                key: value for key, value in values.items()
                if key != "task_process_costs"}
            depth_summary_by_depth[str(task_depth)]["process_cost"] = (
                summarize_process_costs(values["task_process_costs"]))
        summary[treatment_id] = {
            "task_count": len(rows), "qualified_task_count": qualified,
            "proposal_attempt_count": proposal_attempts,
            "acquisition_status_counts": status_counts,
            "heldout_scored_task_count": qualified,
            "heldout_accuracy_numerator": heldout_numerator,
            "heldout_accuracy_denominator": heldout_denominator,
            "candidate_evaluations": candidate_evaluations,
            "candidate_example_evaluations": example_evaluations,
            "depth_summary": depth_summary_by_depth,
            **({"failure_conflict_work": {
                    **failure_work_totals,
                    **({"noop_cache_enabled": treatment_id ==
                        "failure_conflict_cached"}
                        if treatment_id in {"failure_conflict_cached",
                            "failure_conflict_uncached"} else {})}}
                if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS else {}),
            **({"shared_prefix_work": shared_prefix_work_totals}
                if treatment_id == "shared_prefix" else {}),
            "process_cost": summarize_process_costs(task_costs)}
    return {"generation_index": receipt.get("generation_index"),
        "close_digest": receipt.get("close_digest"),
        "source_archive_digest": receipt.get("source_archive_digest"),
        "qualification_complete_before_heldout_scoring": True,
        "treatment_summary": summary,
        "shared_close_process_cost": (dict(shared_close_process_cost)
            if shared_close_process_cost is not None else None),
        "answer_values_revealed": False, "authority": False}


def _custodian_summary(*, response: Mapping[str, Any], action: str
        ) -> Mapping[str, Any]:
    """Validate the fixed custodian envelope and return its safe summary."""
    if not isinstance(response, Mapping):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_custodian_response_invalid")
    summary = response.get("result_summary")
    semantic = {"action": response.get("action"),
        "result_summary": summary, "authority": False}
    if (set(response) != {"action", "result_summary", "result_digest",
                "authority"}
            or response.get("action") != action
            or not isinstance(summary, Mapping)
            or response.get("authority") is not False
            or response.get("result_digest") != _digest(semantic)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_custodian_response_invalid")
    return dict(summary)


def _record_lifecycle_stage(*, checkpoint: Mapping[str, Any], stage: str,
        evidence: Any, process_measurements: Sequence[Mapping[str, Any]]
        ) -> dict[str, Any]:
    """Persist semantic evidence separately from variable process costs."""
    evidence_digest = _digest(_without_process_costs(evidence))
    current = _validate_checkpoint_value(checkpoint=checkpoint)
    completed = current["completed_stages"]
    if stage in completed:
        if current["stage_evidence_digests"].get(stage) != evidence_digest:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_stage_replay_mismatch")
        return current
    advanced = advance_lifecycle_checkpoint(checkpoint=current, stage=stage,
        evidence_digest=evidence_digest,
        process_measurements=process_measurements)
    save_lifecycle_checkpoint(checkpoint=advanced)
    return advanced


def _checkpoint_before_lifecycle_reduction(*,
        checkpoint: Mapping[str, Any]) -> dict[str, Any]:
    """Return the stable checkpoint state used by the final cost audit."""
    current = _validate_checkpoint_value(checkpoint=checkpoint)
    completed = current["completed_stages"]
    if not completed or completed[-1] != "lifecycle_reduced":
        return current
    semantic = {key: value for key, value in current.items()
        if key != "state_digest"}
    semantic["completed_stages"] = completed[:-1]
    semantic["stage_evidence_digests"] = {
        stage: digest for stage, digest in
            current["stage_evidence_digests"].items()
        if stage != "lifecycle_reduced"}
    semantic["stage_process_cost_receipts"] = {
        stage: refs for stage, refs in
            current["stage_process_cost_receipts"].items()
        if stage != "lifecycle_reduced"}
    return _validate_checkpoint_value(
        checkpoint=_seal_checkpoint(semantic))


def _without_process_costs(value: Any) -> Any:
    """Remove separately accumulated process measurements from stage evidence."""
    if isinstance(value, Mapping):
        return {key: _without_process_costs(item)
            for key, item in value.items() if key != "process_cost"}
    if isinstance(value, list):
        return [_without_process_costs(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_without_process_costs(item) for item in value)
    return value


def _generation_public_summary(*, packet: Mapping[str, Any],
        task_results: Mapping[str, Sequence[Mapping[str, Any]]],
        shared_close_process_cost: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Reduce a signed close to answer-free scores, work, and process cost."""
    receipt = packet.get("close_receipt") if isinstance(packet, Mapping) else None
    if not isinstance(receipt, Mapping):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_generation_summary_invalid")
    scores = receipt.get("condition_scores")
    if not isinstance(scores, Mapping) or set(scores) != set(CYCLE_CONDITIONS):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_generation_summary_invalid")
    condition_summary: dict[str, Any] = {}
    for condition in CYCLE_CONDITIONS:
        rows = scores[condition]
        if not isinstance(rows, list):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_generation_summary_invalid")
        numerator = denominator = 0
        for row in rows:
            if not isinstance(row, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            top = row.get("heldout_accuracy_numerator")
            bottom = row.get("heldout_accuracy_denominator")
            if (type(top) is not int or type(bottom) is not int or bottom < 1
                    or not 0 <= top <= bottom):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            numerator += top
            denominator += bottom
        score_by_task = {row.get("task_digest"): row for row in rows
            if isinstance(row, Mapping)}
        if len(score_by_task) != len(rows):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_generation_summary_invalid")
        work_totals: dict[str, int] = {}
        task_cost_rows = task_results.get(condition, ())
        acquisition_status_counts: dict[str, int] = {}
        depth_rows: dict[int, dict[str, Any]] = {}
        policy_process_costs = []
        shared_policy_process_costs = []
        task_digests: set[str] = set()
        for task_result in task_cost_rows:
            if not isinstance(task_result, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            task_digest = task_result.get("task_digest")
            task_depth = task_result.get("task_depth")
            acquisition_status = task_result.get("acquisition_status")
            if (not isinstance(acquisition_status, str)
                    or not isinstance(task_digest, str)
                    or task_digest not in score_by_task
                    or task_digest in task_digests
                    or type(task_depth) is not int or task_depth < 1):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            task_digests.add(task_digest)
            acquisition_status_counts[acquisition_status] = (
                acquisition_status_counts.get(acquisition_status, 0) + 1)
            work = task_result.get("search_work")
            if not isinstance(work, Mapping):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            for key, value in work.items():
                if type(value) is not int or value < 0:
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_generation_summary_invalid")
                work_totals[key] = work_totals.get(key, 0) + value
            acquisition_cost = task_result.get("acquisition_process_cost")
            per_task_policy_cost = task_result.get(
                "per_task_policy_process_cost")
            shared_policy_cost = task_result.get("shared_policy_process_cost")
            if not all(isinstance(cost, Mapping) for cost in (
                    acquisition_cost, per_task_policy_cost, shared_policy_cost)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            policy_process_costs.append(per_task_policy_cost)
            shared_policy_process_costs.append(shared_policy_cost)
            depth_summary = depth_rows.setdefault(task_depth, {
                "task_count": 0, "acquisition_status_counts": {},
                "heldout_accuracy_numerator": 0,
                "heldout_accuracy_denominator": 0,
                "search_work": {}, "acquisition_process_costs": [],
                "per_task_policy_process_costs": []})
            depth_summary["task_count"] += 1
            depth_summary["acquisition_status_counts"][acquisition_status] = (
                depth_summary["acquisition_status_counts"].get(
                    acquisition_status, 0) + 1)
            for key, value in work.items():
                depth_summary["search_work"][key] = (
                    depth_summary["search_work"].get(key, 0) + value)
            score = score_by_task[task_digest]
            top = score.get("heldout_accuracy_numerator")
            bottom = score.get("heldout_accuracy_denominator")
            if (type(top) is not int or type(bottom) is not int
                    or bottom < 1 or not 0 <= top <= bottom):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_summary_invalid")
            depth_summary["heldout_accuracy_numerator"] += top
            depth_summary["heldout_accuracy_denominator"] += bottom
            depth_summary["acquisition_process_costs"].append(
                acquisition_cost)
            depth_summary["per_task_policy_process_costs"].append(
                per_task_policy_cost)
        if len(task_digests) != len(rows):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_generation_summary_invalid")
        depth_summary_by_depth = {}
        for task_depth, values in sorted(depth_rows.items()):
            depth_summary_by_depth[str(task_depth)] = {
                key: value for key, value in values.items()
                if key not in {"acquisition_process_costs",
                    "per_task_policy_process_costs"}}
            depth_summary_by_depth[str(task_depth)][
                "acquisition_process_cost"] = summarize_process_costs(
                    values["acquisition_process_costs"])
            depth_summary_by_depth[str(task_depth)][
                "per_task_policy_process_cost"] = summarize_process_costs(
                    values["per_task_policy_process_costs"])
        condition_summary[condition] = {
            "task_count": len(rows), "heldout_accuracy_numerator": numerator,
            "heldout_accuracy_denominator": denominator,
            "acquisition_status_counts": acquisition_status_counts,
            "search_work": work_totals,
            "depth_summary": depth_summary_by_depth,
            "per_task_policy_process_cost": summarize_process_costs(
                policy_process_costs),
            "shared_policy_process_cost": summarize_process_costs(
                shared_policy_process_costs),
            "process_cost": summarize_process_costs([
                task_result["process_cost"] for task_result in task_cost_rows]),
        }
    return {"generation_index": receipt.get("generation_index"),
        "close_digest": receipt.get("close_digest"),
        "all_candidates_qualified_before_heldout_scoring": receipt.get(
            "all_candidates_qualified_before_heldout_scoring"),
        "all_acquisition_attempts_resolved_before_heldout_scoring": receipt.get(
            "all_acquisition_attempts_resolved_before_heldout_scoring"),
        "condition_summary": condition_summary,
        "shared_close_process_cost": (dict(shared_close_process_cost)
            if shared_close_process_cost is not None else None),
        "answer_values_revealed": False, "authority": False}


def _confirmatory_roster_counts_match(*, summary: Mapping[str, Any],
        cohort: Mapping[str, Any],
        target_family: str = TEXT_COHORT_FAMILY) -> bool:
    """Bind the summary and typed inputs to the matched exposure roster."""
    generations = cohort.get("generations")
    target_count = cohort.get("target_tasks_per_generation")
    if (not isinstance(generations, list) or len(generations) != 3
            or type(target_count) is not int
            or not MIN_TARGET_TASKS_PER_GENERATION <= target_count
                <= MAX_TARGET_TASKS_PER_GENERATION
            or summary.get("target_tasks_per_generation") != target_count):
        return False
    expected_input_type = ("sequence_text"
        if target_family == SEQUENCE_COHORT_FAMILY else "text")
    unique_task_digests: set[str] = set()
    exposure_count = 0
    for generation in generations:
        by_condition = (generation.get("tasks_by_condition")
            if isinstance(generation, Mapping) else None)
        if (not isinstance(by_condition, Mapping)
                or set(by_condition) != set(CYCLE_CONDITIONS)):
            return False
        for condition in CYCLE_CONDITIONS:
            tasks = by_condition[condition]
            if not isinstance(tasks, list) or len(tasks) != target_count:
                return False
            if any(not isinstance(task, Mapping)
                    or task.get("input_type") != expected_input_type
                    for task in tasks):
                return False
            exposure_count += len(tasks)
            try:
                unique_task_digests.update(
                    boolean_procedure_task_digest(task=task)
                    for task in tasks)
            except (KeyError, TypeError, ValueError):
                return False
    unique_count = len(unique_task_digests)
    return (summary.get("cycle_task_count") == unique_count
        and unique_count == target_count * len(generations)
        and exposure_count == unique_count * len(CYCLE_CONDITIONS))


def run_cumulative_acquisition_lifecycle(*, repository_root: str | Path | None = None,
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION,
        target_family: str = TEXT_COHORT_FAMILY,
        target_depths_by_generation: Sequence[Any] | None = None,
        target_profile_ids_by_generation: Sequence[Any] | None = None,
        external_source: bool = False,
        external_source_directory: str | Path | None = None,
        include_stitch_treatment_comparison: bool = False,
        include_procedure_history_treatment: bool = False,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or safely resume the fixed three-generation CPU lifecycle.

    This is the sole whole-cycle coordinator. Cohort preparation, candidate
    acquisition, qualification, independent scoring, and generation closure
    remain in their existing role-separated processes. Child receipts are
    replayed from the digest-bound private process ledger on restart.
    """
    if target_family == SEQUENCE_COHORT_FAMILY and not external_source:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_sequence_external_source_required")
    if runtime is None:
        runtime = CycleLifecycleRuntime(repository_root=repository_root)
    if isinstance(runtime, CycleLifecycleRuntime):
        runtime.ensure_run_namespace()
    progress_callback = None
    if isinstance(runtime, CycleLifecycleRuntime):
        from tools.cognition_cycle_public_progress import (
            publish_progress, read_public_progress)
        progress_started_at_unix_ns = time.time_ns()
        previous_progress = read_public_progress()
        if (previous_progress is not None
                and previous_progress.get("run_id") == cycle_run_id()
                and previous_progress.get("status") == "running"):
            progress_started_at_unix_ns = previous_progress[
                "started_at_unix_ns"]

        def _publish_progress(generation_index: int | None,
                arm_condition: str | None, completed: int, target_count: int,
                transition: str, status: str = "running") -> None:
            publish_progress(status=status,
                started_at_unix_ns=progress_started_at_unix_ns,
                generation_index=generation_index,
                arm_condition=arm_condition,
                completed_targets_in_arm=completed,
                target_count_in_arm=target_count,
                last_successful_stage_transition=transition)

        progress_callback = _publish_progress
        progress_callback(None, None, 0, 0, "lifecycle_started")
    if (type(include_stitch_treatment_comparison) is not bool
            or (include_stitch_treatment_comparison
                and (target_family != TEXT_COHORT_FAMILY or external_source))):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stitch_treatment_protocol_invalid")
    if (type(include_procedure_history_treatment) is not bool
            or (include_procedure_history_treatment
                and (target_family != TEXT_COHORT_FAMILY or external_source
                    or include_stitch_treatment_comparison))):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_protocol_invalid")
    root = runtime.repository_root
    external_evidence: dict[str, Any] | None = None
    external_verify_cost: Mapping[str, Any] | None = None
    external_staging: Mapping[str, Any] | None = None
    if external_source:
        if target_family != SEQUENCE_COHORT_FAMILY:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_external_source_requires_sequence_family")
        if external_source_directory is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_external_source_directory_required")
        from tools.cognition_cycle_custodian_action import (
            stage_external_source_evidence,
        )
        external_staging = stage_external_source_evidence(
            source_directory=external_source_directory)
        external_envelope, external_verify_cost = runtime.custodian_action(
            request_name="cycle-external-source-verify.json",
            payload={"action": "verify_external_source"})
        external_evidence = _custodian_summary(response=external_envelope,
            action="verify_external_source")
        if (external_evidence.get("schema_version")
                != "sentientos.typed_sequence_external_source_evidence:v1"
                or external_evidence.get("authority") is not False
                or not isinstance(external_evidence.get("evidence_digest"), str)
                or _DIGEST.fullmatch(external_evidence["evidence_digest"]) is None
                or not isinstance(external_evidence.get("archive_digest"), str)
                or _DIGEST.fullmatch(external_evidence["archive_digest"]) is None
                or type(external_evidence.get("candidate_count")) is not int
                or external_evidence["candidate_count"] < 1
                or type(external_evidence.get("source_task_count")) is not int
                or external_evidence["source_task_count"] < 1
                or external_evidence.get("production_eligible") is not False
                or not isinstance(external_staging, Mapping)
                or external_staging.get("authority") is not False
                or external_staging.get("file_count") != 4
                or not isinstance(external_staging.get("bundle_digest"), str)
                or _DIGEST.fullmatch(external_staging["bundle_digest"]) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_external_source_evidence_invalid")
    elif external_source_directory is not None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_external_source_directory_without_mode")
    plan = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=target_tasks_per_generation,
        target_family=target_family,
        target_depths_by_generation=target_depths_by_generation,
        target_profile_ids_by_generation=target_profile_ids_by_generation,
        external_source_evidence_digest=(external_evidence["evidence_digest"]
            if external_evidence is not None else None),
        include_stitch_treatment_comparison=(
            include_stitch_treatment_comparison),
        include_procedure_history_treatment=(
            include_procedure_history_treatment))
    checkpoint = load_lifecycle_checkpoint()
    if checkpoint is None:
        checkpoint = new_lifecycle_checkpoint(
            protocol_digest=plan["protocol_digest"],
            stage_plan=plan["lifecycle_stage_plan"])
        save_lifecycle_checkpoint(checkpoint=checkpoint)
    elif checkpoint["protocol_digest"] != plan["protocol_digest"]:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_checkpoint_protocol_mismatch")
    preflight = runtime.run_os_boundary_preflight(
        target_tasks_per_generation=target_tasks_per_generation,
        target_family=target_family,
        target_depths_by_generation=target_depths_by_generation,
        target_profile_ids_by_generation=target_profile_ids_by_generation,
        external_source_evidence_digest=(external_evidence["evidence_digest"]
            if external_evidence is not None else None),
        include_stitch_treatment_comparison=(
            include_stitch_treatment_comparison),
        include_procedure_history_treatment=(
            include_procedure_history_treatment))
    if (preflight.get("status") != "passed"
            or preflight.get("protocol_digest") != plan["protocol_digest"]
            or preflight.get("authority") is not False):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_os_boundary_protocol_mismatch")
    key_identity, key_cost = runtime.oracle_public_identity()
    if (key_identity.get("authority") is not False
            or not isinstance(key_identity.get("signing_key_id"), str)
            or not isinstance(key_identity.get("oracle_public_key_hex"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                key_identity["oracle_public_key_hex"]) is None):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_oracle_identity_invalid")
    signing_key_id = key_identity["signing_key_id"]
    public_hex = key_identity["oracle_public_key_hex"]
    public_key = bytes.fromhex(public_hex)
    protocol = plan["protocol_digest"]
    scorer = plan["scorer_software_digest"]
    revisions = plan["strategy_revision_digests"]
    request_prefix = "cycle25"

    if external_evidence is not None:
        checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
            stage="external_source_verified", evidence={
                "preflight": preflight, "key_id": signing_key_id,
                "external_evidence": external_evidence,
                "staged_bundle_digest": external_staging["bundle_digest"],
                "staged_file_count": external_staging["file_count"]},
            process_measurements=[m for m in (external_verify_cost, key_cost)
                if m is not None])

    source_close: Mapping[str, Any] | None = None
    source_task_results: list[Mapping[str, Any]] = []
    source_costs: list[Mapping[str, Any]] = []
    if external_evidence is None:
        source_prepare_payload = {"action": "prepare_source",
            "source_design_digest": plan["source_design_digest"],
            "protocol_digest": protocol, "signing_key_id": signing_key_id}
        source_envelope, source_prepare_cost = runtime.custodian_action(
            request_name="cycle-source-prepare.json", payload=source_prepare_payload)
        source_summary = _custodian_summary(response=source_envelope,
            action="prepare_source")
        source_roster = runtime.load_private_roster(roster_kind="source")
        source_digest = _digest(source_roster)
        if (source_summary.get("source_seed_cohort_digest") != source_digest
                or source_summary.get("protocol_digest") != protocol
                or source_summary.get("source_task_count") != 18
                or source_summary.get("answer_values_recorded") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_source_roster_binding_invalid")
        checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
            stage="source_cohort_prepared", evidence={"preflight": preflight,
                "key_id": signing_key_id, "source_summary": source_summary},
            process_measurements=[m for m in (key_cost, source_prepare_cost)
                if m is not None])
        source_close, source_task_results, source_costs = acquire_seed_roster(
            runtime=runtime, roster=source_roster, cohort_digest=source_digest,
            seed_cohort_digest=source_digest, protocol_digest=protocol,
            scorer_software_digest=scorer, signing_key_id=signing_key_id,
            oracle_public_key_hex=public_hex,
            procedure_archive_digest=SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
            strategy_revisions=revisions, request_prefix="src", source=True)
        checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
            stage="source_cohort_closed", evidence={"close_digest":
                source_close["close_digest"], "task_results": source_task_results},
            process_measurements=source_costs)

        archive_envelope, archive_cost = runtime.custodian_action(
            request_name="cycle-source-archive.json", payload={
                "action": "build_archive", "oracle_public_key_hex": public_hex})
        archive_summary = _custodian_summary(response=archive_envelope,
            action="build_archive")
        if (archive_summary.get("status") != "scored_cycle_seed_archive_published"
                or archive_summary.get("source_close_digest")
                    != source_close.get("close_digest")
                or archive_summary.get("answer_values_recorded") is not False
                or archive_summary.get("heldout_answers_accessed") is not False
                or not isinstance(archive_summary.get("archive_digest"), str)
                or _DIGEST.fullmatch(archive_summary["archive_digest"]) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_source_archive_invalid")
        inventory_request = {"action": "publish_library_inventory",
            "output_type": _library_inventory_output_type(target_family)}
        inventory_action_name = "publish_library_inventory"
    else:
        import_envelope, import_cost = runtime.custodian_action(
            request_name="cycle-external-source-import.json", payload={
                "action": "import_external_source",
                "expected_evidence_digest": external_evidence["evidence_digest"],
                "target_family": target_family})
        archive_summary = _custodian_summary(response=import_envelope,
            action="import_external_source")
        if (archive_summary.get("status")
                != "verified_external_source_archive_published"
                or archive_summary.get("evidence_digest")
                    != external_evidence["evidence_digest"]
                or archive_summary.get("archive_digest")
                    != external_evidence["archive_digest"]
                or archive_summary.get("candidate_count")
                    != external_evidence["candidate_count"]
                or archive_summary.get("fresh_target_qualification_required")
                    is not True
                or archive_summary.get("historical_process_cost_complete")
                    is not False
                or not isinstance(archive_summary.get("archive_digest"), str)
                or _DIGEST.fullmatch(archive_summary["archive_digest"]) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_external_source_import_invalid")
        inventory_request = {"action": "publish_library_inventory",
            "output_type": "text"}
        inventory_action_name = "publish_library_inventory"
        archive_cost = import_cost

    inventory_envelope, inventory_cost = runtime.custodian_action(
        request_name="cycle-library-inventory.json",
        payload=inventory_request)
    inventory_summary = _custodian_summary(response=inventory_envelope,
        action=inventory_action_name)
    if (inventory_summary.get("status")
            != "answer_free_library_inventory_published"
            or inventory_summary.get("procedure_archive_digest")
                != archive_summary["archive_digest"]
            or inventory_summary.get("answer_values_recorded") is not False
            or (target_family == SEQUENCE_COHORT_FAMILY
                and inventory_summary.get("output_type") != "text")):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_library_inventory_invalid")
    stitch_inventory_summary: Mapping[str, Any] | None = None
    procedure_history_inventories: dict[str, Mapping[str, Any]] | None = None
    stitch_template: Mapping[str, Any] | None = None
    stitch_template_cost: Mapping[str, Any] | None = None
    procedure_history_seed_skill_ids: tuple[str, ...] | None = None
    if include_stitch_treatment_comparison:
        stitch_envelope, stitch_template_cost = runtime.custodian_action(
            request_name="cycle-stitch-template-inventory.json",
            payload={"action": "publish_stitch_templates"})
        stitch_inventory_summary = _custodian_summary(
            response=stitch_envelope, action="publish_stitch_templates")
        if (stitch_inventory_summary.get("status") not in {
                "stitch_template_inventory_published",
                "stitch_template_inventory_reused"}
                or stitch_inventory_summary.get("source_archive_digest")
                    != archive_summary["archive_digest"]
                or type(stitch_inventory_summary.get("template_count")) is not int
                or stitch_inventory_summary["template_count"] < 1
                or stitch_inventory_summary.get(
                    "all_source_round_trips_verified") is not True
                or stitch_inventory_summary.get("qualification_inherited") is not False
                or stitch_inventory_summary.get("qualification_answers_accessed") is not False
                or stitch_inventory_summary.get("heldout_answers_accessed") is not False):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_stitch_treatment_inventory_invalid")
        stitch_inventory = runtime.load_private_stitch_template_inventory(
            expected_archive_digest=archive_summary["archive_digest"])
        stitch_template = _select_stitch_treatment_template(
            inventory=stitch_inventory,
            expected_archive_digest=archive_summary["archive_digest"])
        library_inventory = runtime.load_private_cycle_library_inventory(
            expected_archive_digest=archive_summary["archive_digest"],
            output_type="boolean")
        treatment_material_summary = {
            "stitch_inventory_digest": stitch_inventory["inventory_digest"],
            "selected_template_digest": stitch_template["template_digest"],
            "selected_template_source_use_count":
                stitch_template["source_use_count"],
            "library_inventory_digest": library_inventory["inventory_digest"],
            "treatment_search_implementation_digest":
                current_treatment_search_implementation_digest(),
            "candidate_evaluations_per_attempt":
                TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
            "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
            "authority": False}
    elif include_procedure_history_treatment:
        if external_evidence is not None or target_family != TEXT_COHORT_FAMILY:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_procedure_history_source_invalid")
        library_inventory = runtime.load_private_cycle_library_inventory(
            expected_archive_digest=archive_summary["archive_digest"],
            output_type="boolean")
        procedure_history_inventories = {
            "retained_static": library_inventory,
            "retained_cumulative": library_inventory}
        procedure_history_seed_skill_ids = tuple(
            row["source_skill_id"] for row in library_inventory["candidates"])
        treatment_material_summary = {
            "source_archive_digest": archive_summary["archive_digest"],
            "static_inventory_digest": library_inventory["inventory_digest"],
            "cumulative_inventory_digest": library_inventory[
                "inventory_digest"],
            "treatment_search_implementation_digest":
                current_treatment_search_implementation_digest(),
            "candidate_evaluations_per_attempt":
                PROCEDURE_HISTORY_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
            "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
            "authority": False}
    else:
        library_inventory = None
        procedure_history_inventories = None
        treatment_material_summary = None
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage=("external_source_archive_published"
            if external_evidence is not None else "source_archive_published"),
        evidence={
            "source_mode": ("external_retained_archive"
                if external_evidence is not None else "fresh_acquisition"),
            "external_evidence_digest": (external_evidence["evidence_digest"]
                if external_evidence is not None else None),
            "historical_process_cost_complete": (False
                if external_evidence is not None else True),
            "archive_summary": archive_summary,
            "inventory_summary": inventory_summary,
            "stitch_inventory_summary": stitch_inventory_summary,
            "treatment_material_summary": treatment_material_summary},
        process_measurements=[m for m in (archive_cost, inventory_cost,
            stitch_template_cost)
            if m is not None])

    confirmatory_payload = {"action": "prepare_confirmatory",
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": protocol, "signing_key_id": signing_key_id,
        "oracle_public_key_hex": public_hex,
        "target_tasks_per_generation": target_tasks_per_generation,
        "target_family": target_family}
    if target_depths_by_generation is not None:
        confirmatory_payload["target_depths_by_generation"] = list(
            target_depths_by_generation)
    if target_profile_ids_by_generation is not None:
        confirmatory_payload["target_profile_ids_by_generation"] = list(
            target_profile_ids_by_generation)
    if external_evidence is not None:
        confirmatory_payload["external_source_evidence_digest"] = (
            external_evidence["evidence_digest"])
    confirmatory_envelope, confirmatory_cost = runtime.custodian_action(
        request_name="cycle-confirmatory-prepare.json",
        payload=confirmatory_payload)
    confirmatory_summary = _custodian_summary(
        response=confirmatory_envelope, action="prepare_confirmatory")
    cohort = runtime.load_private_roster(roster_kind="target")
    seed_cohort = runtime.load_private_roster(roster_kind="seed")
    cohort_digest = _digest(cohort)
    seed_digest = _digest(seed_cohort)
    if (confirmatory_summary.get("cohort_digest") != cohort_digest
            or confirmatory_summary.get("seed_cohort_digest") != seed_digest
            or confirmatory_summary.get("protocol_digest") != protocol
            or not _confirmatory_roster_counts_match(
                summary=confirmatory_summary, cohort=cohort,
                target_family=target_family)
            or confirmatory_summary.get("target_family") != target_family
            or confirmatory_summary.get("seed_task_count") != (
                12 if target_family == SEQUENCE_COHORT_FAMILY else 18)
            or (external_evidence is not None
                and (confirmatory_summary.get(
                        "external_source_evidence_digest")
                        != external_evidence["evidence_digest"]
                    or confirmatory_summary.get("source_close_digest")
                        is not None))
            or confirmatory_summary.get("answer_values_recorded") is not False):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_confirmatory_roster_binding_invalid")
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage="confirmatory_cohorts_prepared", evidence=confirmatory_summary,
        process_measurements=[confirmatory_cost] if confirmatory_cost is not None
            else [])

    sequence_depth_certificates = None
    if target_family == SEQUENCE_COHORT_FAMILY:
        try:
            freeze = runtime.load_private_freeze()
            depth_audit = freeze["sequence_depth_audit"]
            if (freeze.get("cohort_digest") != cohort_digest
                    or freeze.get("seed_cohort_digest") != seed_digest
                    or freeze.get("protocol_digest") != protocol
                    or depth_audit.get("audit_digest")
                        != confirmatory_summary.get(
                            "sequence_depth_audit_digest")
                    or depth_audit.get("cohort_digest") != cohort_digest
                    or depth_audit.get("generation_depth_verified") is not True
                    or depth_audit.get("answer_values_recorded") is not False):
                raise ValueError("cycle_supervisor_sequence_freeze_invalid")
            sequence_depth_certificates = {
                row["task_digest"]: row["certificate"]
                for row in depth_audit["task_certificates"]}
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_sequence_freeze_invalid") from exc

    seed_close, seed_task_results, seed_costs = acquire_seed_roster(
        runtime=runtime, roster=seed_cohort, cohort_digest=cohort_digest,
        seed_cohort_digest=seed_digest, protocol_digest=protocol,
        scorer_software_digest=scorer, signing_key_id=signing_key_id,
        oracle_public_key_hex=public_hex,
        procedure_archive_digest=archive_summary["archive_digest"],
        strategy_revisions=revisions, request_prefix="seed")
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage="strategy_seed_closed", evidence={"close_digest":
            seed_close["close_digest"], "task_results": seed_task_results},
        process_measurements=seed_costs)

    treatment_shared_setup_cost = None
    if include_stitch_treatment_comparison:
        setup_measurements = [
            key_cost,
            *(source_costs if external_evidence is None else []),
            *(seed_costs if external_evidence is None else []),
            source_prepare_cost if external_evidence is None else None,
            archive_cost, inventory_cost, stitch_template_cost,
            confirmatory_cost,
        ]
        treatment_shared_setup_cost = summarize_process_costs([
            runtime.process_cost_record(measurement)
            for measurement in setup_measurements if measurement is not None
        ])
    elif include_procedure_history_treatment:
        setup_measurements = [
            key_cost,
            *(source_costs if external_evidence is None else []),
            *(seed_costs if external_evidence is None else []),
            source_prepare_cost if external_evidence is None else None,
            archive_cost, inventory_cost, confirmatory_cost,
        ]
        treatment_shared_setup_cost = summarize_process_costs([
            runtime.process_cost_record(measurement)
            for measurement in setup_measurements if measurement is not None
        ])

    close_results: list[Mapping[str, Any]] = []
    generation_summaries: list[dict[str, Any]] = []
    treatment_generation_summaries: list[dict[str, Any]] = []
    procedure_history_generation_summaries: list[dict[str, Any]] = []
    for generation_index in range(3):
        close_packet, task_results, generation_costs, close_cost = (
            acquire_target_generation(
                runtime=runtime, cohort=cohort, seed_cohort=seed_cohort,
                sequence_minimum_depth_certificates=(
                    sequence_depth_certificates),
                generation_index=generation_index,
                seed_close_receipt=seed_close,
                generation_close_results=close_results,
                procedure_archive_digest=archive_summary["archive_digest"],
                strategy_revisions=revisions, protocol_digest=protocol,
                scorer_software_digest=scorer, signing_key_id=signing_key_id,
                oracle_public_key=public_key,
                oracle_public_key_hex=public_hex,
                request_prefix="target",
                progress_callback=progress_callback))
        close_results.append(close_packet)
        public_summary = _generation_public_summary(packet=close_packet,
            task_results=task_results,
            shared_close_process_cost=close_cost)
        generation_summaries.append(public_summary)
        checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
            stage=f"generation_{generation_index}_closed",
            evidence=public_summary, process_measurements=generation_costs)
        if progress_callback is not None:
            progress_callback(generation_index, None, 0, 0,
                f"generation_{generation_index}_closed")
        if include_stitch_treatment_comparison:
            if library_inventory is None or stitch_template is None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_material_unavailable")
            treatment_close, treatment_task_results, treatment_costs, close_cost = (
                acquire_treatment_generation(runtime=runtime, cohort=cohort,
                    seed_cohort=seed_cohort,
                    generation_index=generation_index,
                    procedure_archive_digest=archive_summary["archive_digest"],
                    library_inventory=library_inventory,
                    stitch_template=stitch_template,
                    protocol_digest=protocol,
                    scorer_software_digest=scorer,
                    signing_key_id=signing_key_id,
                    oracle_public_key=public_key,
                    request_prefix="stitch-treatment"))
            treatment_public_summary = _treatment_generation_public_summary(
                packet=treatment_close, task_results=treatment_task_results,
                shared_close_process_cost=close_cost)
            treatment_generation_summaries.append(treatment_public_summary)
            checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
                stage=f"stitch_treatment_generation_{generation_index}_closed",
                evidence=treatment_public_summary,
                process_measurements=treatment_costs)
        elif include_procedure_history_treatment:
            if procedure_history_inventories is None:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_material_unavailable")
            def source_skill_ids(inventory: Any) -> tuple[Any, ...]:
                candidates = (inventory.get("candidates")
                    if isinstance(inventory, Mapping) else None)
                if not isinstance(candidates, list):
                    return ()
                return tuple(row.get("source_skill_id")
                    if isinstance(row, Mapping) else None
                    for row in candidates)

            prior_cumulative_skill_ids = source_skill_ids(
                procedure_history_inventories["retained_cumulative"])
            prior_candidate_growth = len(set(prior_cumulative_skill_ids)
                - set(procedure_history_seed_skill_ids or ()))
            current_archive_digest = procedure_history_inventories[
                "retained_cumulative"]["procedure_archive_digest"]
            treatment_close, treatment_task_results, treatment_costs, close_cost = (
                acquire_treatment_generation(runtime=runtime, cohort=cohort,
                    seed_cohort=seed_cohort,
                    generation_index=generation_index,
                    procedure_archive_digest=current_archive_digest,
                    library_inventory=None, stitch_template=None,
                    treatment_version="v2",
                    treatment_inventories=procedure_history_inventories,
                    protocol_digest=protocol,
                    scorer_software_digest=scorer,
                    signing_key_id=signing_key_id,
                    oracle_public_key=public_key,
                    request_prefix="procedure-history-v2"))
            treatment_public_summary = _treatment_generation_public_summary(
                packet=treatment_close, task_results=treatment_task_results,
                shared_close_process_cost=close_cost,
                treatment_version="v2")
            cumulative_rows = treatment_task_results.get(
                "retained_cumulative")
            if not isinstance(cumulative_rows, Sequence):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_runner_packets_invalid")
            runner_packets = {row["task_digest"]: row["_runner_packet"]
                for row in cumulative_rows if isinstance(row, Mapping)
                and isinstance(row.get("task_digest"), str)
                and isinstance(row.get("_runner_packet"), Mapping)}
            if len(runner_packets) != len(cumulative_rows):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_runner_packets_invalid")
            prior_archive_name = ("qualified-source-archive.json"
                if generation_index == 0 else procedure_history_archive_name)
            close_result_name = (f"cycle-score-procedure-history-v2-g"
                f"{generation_index}-close.result.json")
            material_request = {
                "action": "build_procedure_history_generation_material",
                "generation_index": generation_index,
                "cohort_digest": cohort_digest,
                "source_archive_digest": archive_summary["archive_digest"],
                "prior_cumulative_archive_digest": current_archive_digest,
                "prior_archive_name": prior_archive_name,
                "close_result_name": close_result_name,
                "protocol_digest": protocol,
                "scorer_software_digest": scorer,
                "signing_key_id": signing_key_id,
                "oracle_public_key_hex": public_hex,
                "runner_packets": runner_packets}
            material_envelope, material_measurement = runtime.custodian_action(
                request_name=(f"cycle-procedure-history-v2-g{generation_index}-"
                    "material.json"), payload=material_request)
            material = _custodian_summary(response=material_envelope,
                action="build_procedure_history_generation_material")
            from tools.boolean_procedure_cycle_library import (
                verify_cycle_library_candidate_inventory,
            )
            from tools.prepare_boolean_procedure_cycle_treatment_archive import (
                CycleTreatmentArchiveError,
            )
            receipt = material.get("material_receipt")
            archive_digest = material.get("cumulative_archive_digest")
            archive_name = material.get("archive_name")
            static_inventory = material.get("static_inventory")
            cumulative_inventory = material.get("cumulative_inventory")
            static_skill_ids = source_skill_ids(static_inventory)
            cumulative_skill_ids = source_skill_ids(cumulative_inventory)
            candidate_growth = receipt.get("candidate_growth") \
                if isinstance(receipt, Mapping) else None
            archive_advanced = receipt.get("archive_advanced") \
                if isinstance(receipt, Mapping) else None
            if (material.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_generation_material:v1"
                    or material.get("generation_index") != generation_index
                    or material.get("prior_archive_digest")
                        != current_archive_digest
                    or not isinstance(receipt, Mapping)
                    or receipt.get("generation_index") != generation_index
                    or receipt.get("prior_cumulative_archive_digest")
                        != current_archive_digest
                    or receipt.get("seed_archive_digest")
                        != archive_summary["archive_digest"]
                    or receipt.get("cumulative_archive_digest")
                        != archive_digest
                    or receipt.get("treatment_version") != "v2"
                    or receipt.get("generation_treatment_id")
                        != "retained_cumulative"
                    or receipt.get("answer_values_recorded") is not False
                    or receipt.get("authority") is not False
                    or receipt.get("material_digest") != _digest({
                        key: value for key, value in receipt.items()
                        if key != "material_digest"})
                    or not isinstance(archive_digest, str)
                    or _DIGEST.fullmatch(archive_digest) is None
                    or not isinstance(archive_name, str)
                    or re.fullmatch(
                        rf"cycle-procedure-history-v2-g{generation_index}-"
                        r"[0-9a-f]{64}\.json", archive_name) is None
                    or archive_name != (f"cycle-procedure-history-v2-g"
                        f"{generation_index}-{archive_digest[7:]}.json")
                    or receipt.get("inventory_pair_digest") is None
                    or not isinstance(static_inventory, Mapping)
                    or not isinstance(cumulative_inventory, Mapping)
                    or procedure_history_seed_skill_ids is None
                    or static_skill_ids != procedure_history_seed_skill_ids
                    or not set(static_skill_ids).issubset(
                        set(cumulative_skill_ids))
                    or type(candidate_growth) is not int
                    or candidate_growth != len(set(cumulative_skill_ids)
                        - set(static_skill_ids))
                    or type(archive_advanced) is not bool
                    or archive_advanced != (archive_digest
                        != archive_summary["archive_digest"])
                    or type(receipt.get("qualified_procedure_count")) is not int
                    or receipt["qualified_procedure_count"] < 0
                    or candidate_growth - prior_candidate_growth != receipt[
                        "qualified_procedure_count"]):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_material_invalid")
            try:
                checked_static = verify_cycle_library_candidate_inventory(
                    inventory=static_inventory,
                    expected_archive_digest=archive_digest,
                    input_type="text", output_type="boolean")
                checked_cumulative = verify_cycle_library_candidate_inventory(
                    inventory=cumulative_inventory,
                    expected_archive_digest=archive_digest,
                    input_type="text", output_type="boolean")
            except (CycleTreatmentArchiveError, TypeError, ValueError) as exc:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_treatment_material_invalid") from exc
            procedure_history_archive_name = archive_name
            procedure_history_inventories = {
                "retained_static": checked_static,
                "retained_cumulative": checked_cumulative}
            material_cost = runtime.process_cost_record(material_measurement)
            if material_cost is not None:
                treatment_costs.append(material_cost)
            history_summary = {**treatment_public_summary,
                "generation_material": {
                    "material_digest": receipt["material_digest"],
                    "prior_cumulative_archive_digest": current_archive_digest,
                    "cumulative_archive_digest": archive_digest,
                    "archive_name": archive_name,
                    "static_inventory_digest": checked_static[
                        "inventory_digest"],
                    "cumulative_inventory_digest": checked_cumulative[
                        "inventory_digest"],
                    "archive_advanced": receipt["archive_advanced"],
                    "candidate_growth": receipt["candidate_growth"],
                    "qualified_procedure_count": receipt[
                        "qualified_procedure_count"],
                    "process_cost": summarize_process_costs(
                        [material_cost] if material_cost is not None else []),
                    "answer_values_recorded": False,
                    "authority": False}}
            procedure_history_generation_summaries.append(history_summary)
            checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
                stage=f"procedure_history_generation_{generation_index}_closed",
                evidence=history_summary,
                process_measurements=treatment_costs)

    observed_receipt_refs = getattr(
        runtime, "observed_process_cost_receipt_refs", None)
    cost_receipt_audit = audit_lifecycle_process_cost_receipts(
        checkpoint=_checkpoint_before_lifecycle_reduction(
            checkpoint=checkpoint),
        receipt_records=runtime.load_checkpoint_process_cost_receipts(
            checkpoint=checkpoint),
        observed_process_cost_receipt_refs=(observed_receipt_refs()
            if callable(observed_receipt_refs) else None))
    if not cost_receipt_audit["complete"]:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_process_cost_receipt_audit_incomplete")
    reduced = {"schema_version": "sentientos.boolean_cycle_lifecycle_result:v2",
        "protocol_digest": protocol, "source_close_digest":
            (source_close.get("close_digest") if source_close is not None
                else None), "seed_close_digest":
            seed_close.get("close_digest"),
        "target_tasks_per_generation": target_tasks_per_generation,
        "target_family": target_family,
        "target_task_depth_counts_by_generation": plan["manifest"][
            "target_task_depth_counts_by_generation"],
        "generations": generation_summaries,
        "source_mode": ("external_retained_archive"
            if external_evidence is not None else "fresh_acquisition"),
        "external_source_evidence_digest": (external_evidence["evidence_digest"]
            if external_evidence is not None else None),
        "historical_source_process_cost_complete": (
            external_evidence is None),
        "process_cost_receipt_audit": cost_receipt_audit,
        "process_cost": checkpoint["process_cost"],
        "model_inference": False, "gpu": False,
        "answer_values_revealed": False, "authority": False}
    if include_stitch_treatment_comparison:
        reduced["stitch_treatment_comparison"] = {
            "protocol": plan["manifest"]["stitch_treatment_comparison"],
            "source_archive_digest": archive_summary["archive_digest"],
            "template_digest": stitch_template["template_digest"]
                if stitch_template is not None else None,
            "generations": treatment_generation_summaries,
            "shared_lifecycle_setup_process_cost":
                treatment_shared_setup_cost,
            "treatment_history_feed": False,
            "authority": False}
    elif include_procedure_history_treatment:
        reduced["procedure_history_treatment"] = {
            "protocol": plan["manifest"]["procedure_history_treatment"],
            "source_archive_digest": archive_summary["archive_digest"],
            "generations": procedure_history_generation_summaries,
            "shared_lifecycle_setup_process_cost":
                treatment_shared_setup_cost,
            "next_generation_inventory_handoffs": max(0,
                len(procedure_history_generation_summaries) - 1),
            "answer_values_revealed": False,
            "authority": False}
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage="lifecycle_reduced", evidence=reduced, process_measurements=[])
    if progress_callback is not None:
        progress_callback(None, None, 0, 0, "lifecycle_completed",
            status="completed")
    return {**reduced, "checkpoint_digest": checkpoint["state_digest"],
        "completed_stages": list(checkpoint["completed_stages"])}


def _run_no_library_search_control_pilot(*, pilot_mode: str,
        repository_root: str | Path | None = None,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or resume a frozen matched primitive-search control pilot.

    This path uses the existing custodian freeze, isolated treatment runners,
    signed qualification feedback, independent generation close, and process
    ledger. It has no source-learning stage, library, strategy history, model,
    or GPU. A dedicated run namespace is required so the checkpoint and private
    cohort cannot collide with the older general lifecycle.
    """
    from tools.prepare_cognition_cycle_frozen_cohorts import (
        FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION,
        FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION,
        FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION,
        FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION,
        fail_fast_support_pilot_protocol_plan,
        failure_conflict_pilot_protocol_plan,
        failure_conflict_cache_ablation_pilot_protocol_plan,
        shared_prefix_support_pilot_protocol_plan,
    )
    from tools.prepare_cognition_cycle_cohort import (
        audit_boolean_procedure_cycle_roster, audit_cycle_seed_cohort)

    if pilot_mode not in {"failure_conflict", "failure_conflict_cache_ablation",
            "fail_fast_support", "shared_prefix_support"}:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_mode_invalid")
    cache_ablation = pilot_mode == "failure_conflict_cache_ablation"
    fail_fast = pilot_mode == "fail_fast_support"
    shared_prefix = pilot_mode == "shared_prefix_support"
    support_pilot = fail_fast or shared_prefix
    task_count = (FAIL_FAST_SUPPORT_PILOT_TASKS_PER_GENERATION if support_pilot
        else FAILURE_CONFLICT_PILOT_TASKS_PER_GENERATION)
    depth_schedule = (FAIL_FAST_SUPPORT_PILOT_DEPTHS_BY_GENERATION if support_pilot
        else FAILURE_CONFLICT_PILOT_DEPTHS_BY_GENERATION)
    plan_function = (shared_prefix_support_pilot_protocol_plan
        if shared_prefix else fail_fast_support_pilot_protocol_plan
        if fail_fast else failure_conflict_cache_ablation_pilot_protocol_plan
        if cache_ablation else failure_conflict_pilot_protocol_plan)
    close_version = ("v6" if cache_ablation else "v5" if shared_prefix
        else "v4" if fail_fast else "v3")
    pilot_stem = ("failure_conflict_cache_ablation" if cache_ablation else
        "shared_prefix_support" if shared_prefix else
        "fail_fast_support" if fail_fast else "failure_conflict")
    pilot_slug = ("fc-cache-v6" if cache_ablation else
        "shared-prefix-support" if shared_prefix else
        "fail-fast-support" if fail_fast else "failure-conflict")
    freeze_action = ("prepare_failure_conflict_cache_ablation_pilot"
        if cache_ablation else "prepare_shared_prefix_support_pilot" if shared_prefix else
        "prepare_fail_fast_support_pilot" if fail_fast else
        "prepare_failure_conflict_pilot")
    freeze_schema = (
        "sentientos.boolean_procedure_cycle_shared_prefix_support_freeze:v1"
        if shared_prefix else
        "sentientos.boolean_procedure_cycle_failure_conflict_cache_ablation_freeze:v1"
        if cache_ablation else
        "sentientos.boolean_procedure_cycle_fail_fast_support_freeze:v1"
        if fail_fast else
        "sentientos.boolean_procedure_cycle_failure_conflict_freeze:v1")
    freeze_summary_schema = (
        "sentientos.native_shared_prefix_support_pilot_freeze_summary:v1"
        if shared_prefix else
        "sentientos.native_failure_conflict_cache_ablation_freeze_summary:v1"
        if cache_ablation else
        "sentientos.native_fail_fast_support_pilot_freeze_summary:v1"
        if fail_fast else
        "sentientos.native_failure_conflict_pilot_freeze_summary:v1")
    if runtime is None:
        runtime = CycleLifecycleRuntime(repository_root=repository_root)
    if cycle_run_id() is None:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_run_id_required")
    runtime.ensure_run_namespace()
    root = runtime.repository_root
    plan = plan_function(repository_root=root)
    progress_callback = None
    if isinstance(runtime, CycleLifecycleRuntime):
        from tools.cognition_cycle_public_progress import (
            publish_progress, read_public_progress)
        progress_started_at_unix_ns = time.time_ns()
        previous_progress = read_public_progress()
        if (previous_progress is not None
                and previous_progress.get("run_id") == cycle_run_id()
                and previous_progress.get("status") == "running"):
            progress_started_at_unix_ns = previous_progress[
                "started_at_unix_ns"]

        def _publish_native_progress(generation_index: int | None,
                arm_condition: str | None, completed: int, target_count: int,
                transition: str, status: str = "running") -> None:
            publish_progress(status=status,
                started_at_unix_ns=progress_started_at_unix_ns,
                generation_index=generation_index,
                arm_condition=arm_condition,
                completed_targets_in_arm=completed,
                target_count_in_arm=target_count,
                last_successful_stage_transition=transition)

        progress_callback = _publish_native_progress
        progress_callback(None, None, 0, 0, "lifecycle_started")
    lifecycle_stages = (
        f"{pilot_stem}_preflight_passed",
        f"{pilot_stem}_cohort_frozen",
        "generation_0_closed", "generation_1_closed", "generation_2_closed",
        "lifecycle_reduced")
    checkpoint = load_lifecycle_checkpoint()
    if checkpoint is None:
        checkpoint = new_lifecycle_checkpoint(
            protocol_digest=plan["protocol_digest"],
            stage_plan=lifecycle_stages)
        save_lifecycle_checkpoint(checkpoint=checkpoint)
    elif (checkpoint.get("protocol_digest") != plan["protocol_digest"]
            or checkpoint.get("stage_plan")
                != list(lifecycle_stages)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_checkpoint_protocol_mismatch")

    preflight = runtime.run_os_boundary_preflight(**(
        {"shared_prefix_support_pilot": True} if shared_prefix else
        {"fail_fast_support_pilot": True} if fail_fast else
        {"failure_conflict_cache_ablation_pilot": True} if cache_ablation else
        {"failure_conflict_pilot": True}))
    if preflight.get("protocol_digest") != plan["protocol_digest"]:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_preflight_binding_invalid")
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage=f"{pilot_stem}_preflight_passed", evidence=preflight,
        process_measurements=[])
    if progress_callback is not None:
        progress_callback(None, None, 0, 0,
            f"{pilot_stem}_preflight_passed")

    key_identity, key_measurement = runtime.oracle_public_identity()
    if (not isinstance(key_identity, Mapping)
            or key_identity.get("authority") is not False
            or not isinstance(key_identity.get("signing_key_id"), str)
            or not isinstance(key_identity.get("oracle_public_key_hex"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                key_identity["oracle_public_key_hex"]) is None):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_oracle_identity_invalid")
    signing_key_id = key_identity["signing_key_id"]
    public_key = bytes.fromhex(key_identity["oracle_public_key_hex"])
    freeze_envelope, freeze_measurement = runtime.custodian_action(
        request_name=f"{pilot_slug}-pilot-freeze.json",
        payload={"action": freeze_action,
            "cycle_design_digest": plan["cycle_design_digest"],
            "seed_design_digest": plan["seed_design_digest"],
            "protocol_digest": plan["protocol_digest"],
            "signing_key_id": signing_key_id})
    freeze_summary = _custodian_summary(response=freeze_envelope,
        action=freeze_action)
    cohort = runtime.load_private_roster(roster_kind="target")
    seed_cohort = runtime.load_private_roster(roster_kind="seed")
    freeze = runtime.load_private_freeze()
    cohort_digest = _digest(cohort)
    seed_digest = _digest(seed_cohort)
    try:
        roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
        seed_audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    except (TypeError, ValueError) as exc:
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_roster_invalid") from exc
    expected_archive_digest = plan["source_archive_digest"]
    if (freeze.get("schema_version") != freeze_schema
            or freeze_summary.get("schema_version") != freeze_summary_schema
            or freeze_summary.get("protocol_digest") != plan["protocol_digest"]
            or freeze_summary.get("cohort_digest") != cohort_digest
            or freeze_summary.get("seed_cohort_digest") != seed_digest
            or freeze_summary.get("source_archive_digest")
                != expected_archive_digest
            or freeze_summary.get("generation_count") != 3
            or freeze_summary.get("task_count")
                != 3 * task_count
            or freeze_summary.get("tasks_per_generation")
                != task_count
            or freeze_summary.get("target_depths_by_generation")
                != depth_schedule
            or freeze_summary.get("cross_stage_task_overlap_count") != 0
            or freeze_summary.get("cross_stage_context_overlap_count") != 0
            or freeze_summary.get("cross_stage_input_overlap_count") != 0
            or freeze_summary.get("answer_values_recorded") is not False
            or freeze_summary.get("heldout_answers_accessed") is not False
            or freeze_summary.get("model_inference") is not False
            or freeze_summary.get("gpu") is not False
            or freeze_summary.get("authority") is not False
            or freeze.get("cohort_digest") != cohort_digest
            or freeze.get("seed_cohort_digest") != seed_digest
            or freeze.get("protocol_digest") != plan["protocol_digest"]
            or freeze.get("source_archive_digest") != expected_archive_digest
            or freeze.get("source_close_digest") is not None
            or freeze.get("source_mode") != "empty_procedure_archive"
            or freeze.get("signing_key_id") != signing_key_id
            or freeze.get("authority") is not False
            or freeze.get("implementation_file_digests")
                != plan["implementation_file_digests"]
            or (cache_ablation and freeze.get("orchestration_file_digests")
                != plan.get("orchestration_file_digests"))
            or freeze.get("scorer_software_digest")
                != plan["scorer_software_digest"]
            or cohort.get("cycle_design_digest")
                != plan["cycle_design_digest"]
            or cohort.get("target_tasks_per_generation")
                != task_count
            or cohort.get("target_depths_by_generation")
                != depth_schedule
            or seed_cohort.get("seed_design_digest")
                != plan["seed_design_digest"]
            or roster_audit.get("generation_count") != 3
            or roster_audit.get("unique_task_count")
                != 3 * task_count
            or roster_audit.get("matched_task_rosters_verified") is not True
            or roster_audit.get("cross_task_input_overlap_count") != 0
            or roster_audit.get("cross_generation_program_reuse_count") != 0
            or roster_audit.get("authority") is not False
            or seed_audit.get("task_count") != freeze_summary.get(
                "seed_task_count")
            or seed_audit.get("cross_task_input_overlap_count") != 0
            or seed_audit.get("authority") is not False):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_native_search_pilot_freeze_binding_invalid")
    setup_costs = []
    for measurement in (key_measurement, freeze_measurement):
        if measurement is not None:
            cost = runtime.process_cost_record(measurement)
            if cost is not None:
                setup_costs.append(cost)
    freeze_evidence = {key: freeze_summary[key] for key in (
        "cohort_digest", "seed_cohort_digest", "protocol_digest",
        "source_archive_digest", "generation_count", "task_count",
        "tasks_per_generation", "target_depths_by_generation",
        "seed_task_count", "cross_stage_task_overlap_count",
        "cross_stage_context_overlap_count", "cross_stage_input_overlap_count")}
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage=f"{pilot_stem}_cohort_frozen", evidence=freeze_evidence,
        process_measurements=setup_costs)
    if progress_callback is not None:
        progress_callback(None, None, 0, 0,
            f"{pilot_stem}_cohort_frozen")

    generation_summaries: list[dict[str, Any]] = []
    for generation_index in range(3):
        close_packet, task_results, generation_costs, close_cost = (
            acquire_treatment_generation(runtime=runtime, cohort=cohort,
                seed_cohort=seed_cohort, generation_index=generation_index,
                procedure_archive_digest=expected_archive_digest,
                library_inventory=None, stitch_template=None,
                protocol_digest=plan["protocol_digest"],
                scorer_software_digest=plan["scorer_software_digest"],
                signing_key_id=signing_key_id, oracle_public_key=public_key,
                request_prefix=f"{pilot_slug}-{close_version}",
                treatment_version=close_version,
                progress_callback=progress_callback))
        public_summary = _treatment_generation_public_summary(
            packet=close_packet, task_results=task_results,
            shared_close_process_cost=close_cost,
            treatment_version=close_version)
        generation_summaries.append(public_summary)
        checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
            stage=f"generation_{generation_index}_closed",
            evidence=public_summary, process_measurements=generation_costs)
        if progress_callback is not None:
            progress_callback(generation_index, None, 0, 0,
                f"generation_{generation_index}_closed")

    reduced = {"schema_version":
            f"sentientos.native_{pilot_stem}_pilot_lifecycle_result:v1",
        "protocol_digest": plan["protocol_digest"],
        "cohort_digest": freeze_summary["cohort_digest"],
        "source_archive_digest": expected_archive_digest,
        "task_count": freeze_summary["task_count"],
        "tasks_per_generation": freeze_summary["tasks_per_generation"],
        "generations": generation_summaries,
        "shared_lifecycle_setup_process_cost": summarize_process_costs(
            setup_costs),
        "process_cost": checkpoint["process_cost"],
        "model_inference": False, "gpu": False,
        "answer_values_revealed": False, "authority": False}
    checkpoint = _record_lifecycle_stage(checkpoint=checkpoint,
        stage="lifecycle_reduced", evidence=reduced,
        process_measurements=[])
    if progress_callback is not None:
        progress_callback(None, None, 0, 0, "lifecycle_completed",
            status="completed")
    return {**reduced, "checkpoint_digest": checkpoint["state_digest"],
        "completed_stages": list(checkpoint["completed_stages"])}


def run_failure_conflict_pilot_lifecycle(*,
        repository_root: str | Path | None = None,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or resume the frozen three-generation failure-conflict pilot."""
    return _run_no_library_search_control_pilot(pilot_mode="failure_conflict",
        repository_root=repository_root, runtime=runtime)


def run_failure_conflict_cache_ablation_pilot_lifecycle(*,
        repository_root: str | Path | None = None,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or resume the frozen V6 cached versus uncached CPU pilot."""
    return _run_no_library_search_control_pilot(
        pilot_mode="failure_conflict_cache_ablation",
        repository_root=repository_root, runtime=runtime)


def run_fail_fast_support_pilot_lifecycle(*,
        repository_root: str | Path | None = None,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or resume the frozen matched fail-fast support-search pilot."""
    return _run_no_library_search_control_pilot(pilot_mode="fail_fast_support",
        repository_root=repository_root, runtime=runtime)


def run_shared_prefix_support_pilot_lifecycle(*,
        repository_root: str | Path | None = None,
        runtime: CycleLifecycleRuntime | None = None) -> dict[str, Any]:
    """Run or resume the frozen three-arm native prefix-sharing pilot."""
    return _run_no_library_search_control_pilot(
        pilot_mode="shared_prefix_support", repository_root=repository_root,
        runtime=runtime)


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the fixed, no-model lifecycle from the trusted WSL root."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", required=True,
        help="run or resume the digest-pinned three-generation CPU lifecycle")
    parser.add_argument("--repository-root", type=Path)
    parser.add_argument("--target-tasks-per-generation", type=int,
        help="freeze this many fresh target tasks at each generation")
    parser.add_argument("--target-family", choices=sorted(COHORT_FAMILIES),
        help="select the frozen target task family")
    parser.add_argument("--target-depths-by-generation",
        help=("optional frozen text depth schedule: three scalar depths "
            "(2,2,2), or three semicolon-separated per-task rows "
            "(1,1,2,2,3,3;1,1,2,2,3,3;1,1,2,2,3,3)"))
    parser.add_argument("--target-profile-ids-by-generation",
        help=("optional text operator-profile schedule, with comma-separated "
            "profile IDs within each generation and semicolons between "
            "generations"))
    parser.add_argument("--external-source", action="store_true",
        help="use a custodian-verified prior typed-sequence archive")
    parser.add_argument("--external-source-directory", type=Path,
        help="directory containing the four fixed prior-run evidence files")
    parser.add_argument("--include-stitch-treatment-comparison",
        action="store_true",
        help="add the matched primitive, retained-procedure, and Stitch arms")
    parser.add_argument("--include-procedure-history-treatment",
        action="store_true",
        help="add primitive, static-seed, and cumulative-procedure arms")
    parser.add_argument("--failure-conflict-pilot", action="store_true",
        help="run the fixed, fresh 3-generation native failure-conflict pilot")
    parser.add_argument("--failure-conflict-cache-ablation-pilot",
        action="store_true",
        help="run the fixed three-arm failure-conflict cache ablation")
    parser.add_argument("--fail-fast-support-pilot", action="store_true",
        help="run the fixed, fresh 3-generation native fail-fast support pilot")
    parser.add_argument("--shared-prefix-support-pilot", action="store_true",
        help=("run the fixed, fresh 3-generation primitive/fail-fast/shared-"
            "prefix CPU pilot"))
    args = parser.parse_args(argv)
    try:
        if (args.failure_conflict_pilot
                or args.failure_conflict_cache_ablation_pilot
                or args.fail_fast_support_pilot or args.shared_prefix_support_pilot):
            if sum((args.failure_conflict_pilot,
                    args.failure_conflict_cache_ablation_pilot,
                    args.fail_fast_support_pilot,
                    args.shared_prefix_support_pilot)) > 1:
                parser.error("choose only one native search pilot")
            if (args.target_tasks_per_generation is not None
                    or args.target_family is not None
                    or args.target_depths_by_generation is not None
                    or args.target_profile_ids_by_generation is not None
                    or args.external_source
                    or args.external_source_directory is not None
                    or args.include_stitch_treatment_comparison
                    or args.include_procedure_history_treatment):
                parser.error("native search pilots use their frozen protocol options")
            run_pilot = (run_shared_prefix_support_pilot_lifecycle
                if args.shared_prefix_support_pilot else
                run_failure_conflict_cache_ablation_pilot_lifecycle
                if args.failure_conflict_cache_ablation_pilot else
                run_fail_fast_support_pilot_lifecycle
                if args.fail_fast_support_pilot else
                run_failure_conflict_pilot_lifecycle)
            result = run_pilot(repository_root=args.repository_root)
            print(json.dumps(result, sort_keys=True, separators=(",", ":")))
            return 0
        if args.target_depths_by_generation is None:
            depth_schedule = None
        elif ";" in args.target_depths_by_generation:
            depth_schedule = [[int(value) for value in row.split(",")]
                for row in args.target_depths_by_generation.split(";")]
        else:
            depth_schedule = [int(value) for value in
                args.target_depths_by_generation.split(",")]
        if args.target_profile_ids_by_generation is None:
            profile_schedule = None
        else:
            profile_schedule = [row.split(",")
                for row in args.target_profile_ids_by_generation.split(";")]
        result = run_cumulative_acquisition_lifecycle(
            repository_root=args.repository_root,
            target_tasks_per_generation=(args.target_tasks_per_generation
                if args.target_tasks_per_generation is not None else
                TARGET_TASKS_PER_GENERATION),
            target_family=(args.target_family or TEXT_COHORT_FAMILY),
            target_depths_by_generation=depth_schedule,
            target_profile_ids_by_generation=profile_schedule,
            external_source=args.external_source,
            external_source_directory=args.external_source_directory,
            include_stitch_treatment_comparison=(
                args.include_stitch_treatment_comparison),
            include_procedure_history_treatment=(
                args.include_procedure_history_treatment))
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except (CognitionCycleLifecycleError, OSError, ValueError) as exc:
        try:
            from tools.cognition_cycle_public_progress import (
                publish_failed_progress,
            )

            publish_failed_progress()
        except (OSError, ValueError):
            # Progress is operational-only and must not mask the lifecycle error.
            pass
        print(_public_lifecycle_error_message(str(exc)), file=sys.stderr)
        return 2


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_lifecycle_protocol_plan(*, repository_root: str | Path,
        target_tasks_per_generation: int = TARGET_TASKS_PER_GENERATION,
        target_family: str = TEXT_COHORT_FAMILY,
        target_depths_by_generation: Sequence[Any] | None = None,
        target_profile_ids_by_generation: Sequence[Any] | None = None,
        external_source_evidence_digest: str | None = None,
        include_stitch_treatment_comparison: bool = False,
        include_procedure_history_treatment: bool = False
        ) -> dict[str, Any]:
    """Return the staged design plus digests used by both freeze stages."""
    root = Path(repository_root).resolve(strict=True)
    if not root.is_dir():
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_repository_root_invalid")
    if (type(target_tasks_per_generation) is not int
            or not MIN_TARGET_TASKS_PER_GENERATION
                <= target_tasks_per_generation
                <= MAX_TARGET_TASKS_PER_GENERATION):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_target_task_count_invalid")
    if (not isinstance(target_family, str)
            or target_family not in COHORT_FAMILIES
            or (target_family == SEQUENCE_COHORT_FAMILY
                and target_tasks_per_generation not in {
                    TARGET_TASKS_PER_GENERATION,
                    SEQUENCE_BALANCED_TASKS_PER_GENERATION})):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_target_family_invalid")
    if target_depths_by_generation is not None:
        schedule = target_depths_by_generation
        flat_schedule = (isinstance(schedule, (tuple, list))
            and len(schedule) == 3
            and all(type(depth) is int and depth in {1, 2, 3}
                for depth in schedule))
        task_schedule = (isinstance(schedule, (tuple, list))
            and len(schedule) == 3
            and all(isinstance(depths, (tuple, list))
                and len(depths) == target_tasks_per_generation
                and all(type(depth) is int and depth in {1, 2, 3}
                    for depth in depths) for depths in schedule))
        if target_family != TEXT_COHORT_FAMILY or not (
                flat_schedule or task_schedule):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_target_depth_schedule_invalid")
    profile_schedule = None
    if target_profile_ids_by_generation is not None:
        if (target_depths_by_generation is not None
                or target_family != TEXT_COHORT_FAMILY
                or not isinstance(target_profile_ids_by_generation,
                    (tuple, list))
                or len(target_profile_ids_by_generation) != 3
                or any(not isinstance(row, (tuple, list))
                    or len(row) != target_tasks_per_generation
                    or any(not isinstance(profile_id, str)
                        or profile_id not in TEXT_PROFILE_DEPTHS
                        for profile_id in row)
                    for row in target_profile_ids_by_generation)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_target_profile_schedule_invalid")
        profile_schedule = [list(row)
            for row in target_profile_ids_by_generation]
    if (external_source_evidence_digest is not None
            and (target_family != SEQUENCE_COHORT_FAMILY
                or not isinstance(external_source_evidence_digest, str)
                or _DIGEST.fullmatch(external_source_evidence_digest) is None)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_external_source_evidence_invalid")
    if (target_family == SEQUENCE_COHORT_FAMILY
            and external_source_evidence_digest is None):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_sequence_external_source_required")
    if (type(include_stitch_treatment_comparison) is not bool
            or (include_stitch_treatment_comparison
                and (target_family != TEXT_COHORT_FAMILY
                    or external_source_evidence_digest is not None))):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_stitch_treatment_protocol_invalid")
    if (type(include_procedure_history_treatment) is not bool
            or (include_procedure_history_treatment
                and (target_family != TEXT_COHORT_FAMILY
                    or external_source_evidence_digest is not None
                    or include_stitch_treatment_comparison))):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_treatment_protocol_invalid")
    if target_family == SEQUENCE_COHORT_FAMILY:
        sequence_depths = sequence_target_depth_schedule(
            target_tasks_per_generation=target_tasks_per_generation)
        target_task_depth_counts = [
            [{"depth": depth, "count": row.count(depth)}
                for depth in sorted(set(row))]
            for row in sequence_depths]
        default_generation_depths = [2, 3, 4]
    else:
        text_depths = ([[TEXT_PROFILE_DEPTHS[profile_id]
                for profile_id in row] for row in profile_schedule]
            if profile_schedule is not None else
            list(target_depths_by_generation)
            if target_depths_by_generation is not None else [1, 2, 3])
        target_task_depth_counts = []
        for depths in text_depths:
            per_task_depths = (list(depths)
                if isinstance(depths, (tuple, list))
                else [depths] * target_tasks_per_generation)
            target_task_depth_counts.append([
                {"depth": depth, "count": per_task_depths.count(depth)}
                for depth in sorted(set(per_task_depths))])
        default_generation_depths = text_depths

    design = {
        "schema_version": _MANIFEST_SCHEMA,
        "run_namespace_id": cycle_run_id(),
        "source_acquisition_task_count": (0
            if external_source_evidence_digest is not None else 18),
        "strategy_history_seed_task_count": (12
            if target_family == SEQUENCE_COHORT_FAMILY else 18),
        "target_generation_count": 3,
        "target_tasks_per_condition_generation": target_tasks_per_generation,
        "target_family": target_family,
        "target_depths_by_generation": (
            [[TEXT_PROFILE_DEPTHS[profile_id] for profile_id in row]
                for row in profile_schedule]
            if profile_schedule is not None else
            list(target_depths_by_generation)
            if target_depths_by_generation is not None
            else default_generation_depths),
        "target_task_depth_counts_by_generation": target_task_depth_counts,
        "source_mode": ("external_retained_archive"
            if external_source_evidence_digest is not None else "fresh_acquisition"),
        "external_source_evidence_digest": external_source_evidence_digest,
        "lifecycle_stage_plan": list(TREATMENT_LIFECYCLE_STAGES
            if include_stitch_treatment_comparison else
            PROCEDURE_HISTORY_LIFECYCLE_STAGES
            if include_procedure_history_treatment else
            EXTERNAL_SOURCE_LIFECYCLE_STAGES
            if external_source_evidence_digest is not None
            else LIFECYCLE_STAGES),
        "historical_source_process_cost_complete": (
            external_source_evidence_digest is None),
        "conditions": list(CYCLE_CONDITIONS),
        "history_policy": {
            "static": ["seed"],
            "cumulative": ["seed", "contiguous_closed_generations"],
            "minimum_observations_per_strategy": 2,
        },
        "qualification_feedback": "signed_per_candidate; acquisition_and_qualification_only",
        "heldout_scoring": "single_batch_close_after_all_matched_candidates_qualify",
        "candidate_evaluation_budget_per_task": MAX_CANDIDATE_EVALUATIONS,
        "model_inference": False,
        "gpu": False,
        "authority": False,
    }
    if profile_schedule is not None:
        design["target_profile_ids_by_generation"] = profile_schedule
    if include_stitch_treatment_comparison:
        design["stitch_treatment_comparison"] = {
            "schema_version":
                "sentientos.stitch_treatment_comparison_protocol:v1",
            "treatment_ids": ["primitive", "retained_procedure",
                "stitch_abstraction"],
            "source_archive_must_be_fresh_text_to_boolean": True,
            "template_selection":
                "highest_verified_source_use_count_then_template_digest",
            "candidate_evaluations_per_attempt":
                TREATMENT_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
            "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
            "maximum_candidate_evaluations_per_task":
                TREATMENT_MAX_CANDIDATE_EVALUATIONS_PER_TASK,
            "treatment_history_feed": False,
            "heldout_scoring":
                "treatment_generation_close_after_all_acquisitions_resolve",
            "model_inference": False,
            "gpu": False,
            "authority": False,
        }
    if include_procedure_history_treatment:
        design["procedure_history_treatment"] = {
            "schema_version":
                "sentientos.procedure_history_treatment_protocol:v2",
            "treatment_ids": ["primitive", "retained_static",
                "retained_cumulative"],
            "initial_archive_digest": "bound_to_frozen_source_archive",
            "static_inventory_rule": "frozen_source_skill_ids_only",
            "cumulative_inventory_rule":
                "append_only_signed_qualified_prior_generation_procedures",
            "candidate_requalification": "required_on_each_fresh_target",
            "generation_close":
                "v2_all_arm_qualification_barrier_before_heldout_scoring",
            "archive_persistence": "immutable_digest_named_custodian_archive",
            "restart_binding": "generation_close_and_archive_digests",
            "candidate_evaluations_per_attempt":
                PROCEDURE_HISTORY_CANDIDATE_EVALUATIONS_PER_ATTEMPT,
            "maximum_attempts_per_task": TREATMENT_MAX_ATTEMPTS_PER_TASK,
            "maximum_candidate_evaluations_per_task":
                PROCEDURE_HISTORY_MAX_CANDIDATE_EVALUATIONS_PER_TASK,
            "model_inference": False,
            "gpu": False,
            "authority": False,
        }
    manifest_digest = _digest(design)
    protocol_digest = _digest({
        "schema_version": "sentientos.boolean_cycle_protocol_binding:v1",
        "manifest_digest": manifest_digest,
        "implementation_file_digests": current_implementation_file_digests(),
        "scorer_software_digest": current_scorer_software_digest(),
    })
    return {
        "manifest": design,
        "manifest_digest": manifest_digest,
        "protocol_digest": protocol_digest,
        "source_design_digest": _digest({"protocol": protocol_digest,
            "stage": "source-acquisition"}),
        "seed_design_digest": _digest({"protocol": protocol_digest,
            "stage": "strategy-history-seed"}),
        "cycle_design_digest": _digest({"protocol": protocol_digest,
            "stage": "matched-target-cycle"}),
        "lifecycle_stage_plan": design["lifecycle_stage_plan"],
        "scorer_software_digest": current_scorer_software_digest(),
        "strategy_revision_digests": strategy_revision_digests(
            repository_root=root),
        "authority": False,
    }


def strategy_revision_digests(*, repository_root: str | Path
        ) -> dict[str, str]:
    """Bind each fixed strategy name to the current proposal implementation."""
    root = Path(repository_root).resolve(strict=True)
    search_path = root / "tools/search_boolean_procedure_cycle_candidates.py"
    implementation_digest = "sha256:" + hashlib.sha256(
        search_path.read_bytes()).hexdigest()
    return {strategy: _digest({"strategy_id": strategy,
        "implementation_digest": implementation_digest})
        for strategy in DEFAULT_STRATEGY_ORDER}


def build_seed_policy(*, cohort: Mapping[str, Any], task_index: int,
        procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str]) -> dict[str, Any]:
    """Build one source or history-seed policy from its frozen roster row."""
    tasks = cohort.get("tasks")
    if (not isinstance(tasks, list) or type(task_index) is not int
            or not 0 <= task_index < len(tasks)):
        raise CognitionCycleLifecycleError("cycle_supervisor_seed_task_scope_invalid")
    entry = tasks[task_index]
    task = entry.get("task") if isinstance(entry, Mapping) else None
    if not isinstance(task, Mapping):
        raise CognitionCycleLifecycleError("cycle_supervisor_seed_task_invalid")
    return build_cycle_strategy_seed_policy(
        task_digest=boolean_procedure_task_digest(task=task),
        task_profile_digest=cycle_task_profile_digest(task=task),
        generation_index=entry["generation_index"],
        seed_design_digest=cohort["seed_design_digest"],
        seed_task_index=task_index,
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=strategy_revisions,
        procedure_archive_digest=procedure_archive_digest)


def build_target_policy(*, cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        task: Mapping[str, Any], arm_condition: str, generation_index: int,
        seed_close_receipt: Mapping[str, Any],
        generation_close_results: Sequence[Mapping[str, Any]],
        procedure_archive_digest: str,
        strategy_revisions: Mapping[str, str], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        oracle_public_key: bytes,
        library_inventory_digest: str | None = None) -> dict[str, Any]:
    """Construct a target policy from exact seed and closed-prefix evidence."""
    history_policy = {
        "no-library-no-history": "none", "library-no-history": "none",
        "ordinary-exposure": "ordinary_exposure",
        "no-library-static-history": "static_seed",
        "library-static-history": "static_seed",
        "no-library-cumulative-history": "cumulative_closed_generations",
        "library-cumulative-history": "cumulative_closed_generations",
    }.get(arm_condition)
    if (history_policy is None or type(generation_index) is not int
            or not 0 <= generation_index < 3):
        raise CognitionCycleLifecycleError("cycle_supervisor_policy_scope_invalid")
    if (history_policy == "cumulative_closed_generations"
            and len(generation_close_results) != generation_index):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_generation_prefix_incomplete")
    task_digest = boolean_procedure_task_digest(task=task)
    profile = cycle_task_profile_digest(task=task)
    sources: list[str] = []
    closures: list[str] = []
    selection: Mapping[str, Any] | None = None
    if history_policy in {"static_seed", "cumulative_closed_generations"}:
        seed_digest = seed_close_receipt.get("close_digest")
        if not isinstance(seed_digest, str) or _DIGEST.fullmatch(seed_digest) is None:
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_close_receipt_invalid")
        sources = ["seed"]
        closures = [seed_digest]
        if history_policy == "cumulative_closed_generations":
            if len(generation_close_results) != generation_index:
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_prefix_incomplete")
            for expected_index, result in enumerate(generation_close_results):
                close = result.get("close_receipt")
                if (not isinstance(close, Mapping)
                        or close.get("generation_index") != expected_index
                        or not isinstance(close.get("close_digest"), str)
                        or _DIGEST.fullmatch(close["close_digest"]) is None):
                    raise CognitionCycleLifecycleError(
                        "cycle_supervisor_generation_prefix_invalid")
                sources.append(f"generation-{expected_index}")
                closures.append(close["close_digest"])
        selector_inputs = {
            "task_profile_digest": profile,
            "target_program_depth": cycle_scorer._recursive_program_cost(
                task["program"]),
            "procedure_archive_digest": procedure_archive_digest,
            "strategy_revision_digests": strategy_revisions,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "public_key": oracle_public_key,
        }
        if history_policy == "static_seed" or generation_index == 0:
            selection = _select_seed_history(receipt=seed_close_receipt,
                seed_cohort=seed_cohort,
                target_generation_index=generation_index, **selector_inputs)
        else:
            selection = _select_cumulative_history(
                seed_receipt=seed_close_receipt, seed_cohort=seed_cohort,
                cohort=cohort, arm_condition=arm_condition,
                target_generation_index=generation_index,
                generation_close_results=generation_close_results,
                **selector_inputs)
    return build_cycle_strategy_policy(
        arm_condition=arm_condition, task_digest=task_digest,
        task_profile_digest=profile, generation_index=generation_index,
        history_source_ids=sources, history_closure_digests=closures,
        strategy_revision_digests=strategy_revisions,
        selection_record=selection,
        procedure_archive_digest=procedure_archive_digest,
        library_inventory_digest=library_inventory_digest)


def build_policy_attestation_request(*, policy: Mapping[str, Any],
        cohort_digest: str, seed_cohort_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, seed_close_result_name: str | None = None,
        generation_close_result_names: Sequence[str] = ()) -> dict[str, Any]:
    """Build the oracle request that independently replays history selection."""
    common = {"schema_version": "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "cohort_digest": cohort_digest,
        "seed_cohort_digest": seed_cohort_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "generation_index": policy.get("generation_index"),
        "strategy_policy": dict(policy)}
    history = policy.get("history_policy")
    if history in {"static_seed", "cumulative_closed_generations"}:
        if (not isinstance(seed_close_result_name, str)
                or _RESULT_NAME.fullmatch(seed_close_result_name) is None):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_seed_close_reference_invalid")
        common.update({"action": "history_policy_attestation",
            "seed_close_result_name": seed_close_result_name})
        if history == "cumulative_closed_generations":
            if (len(generation_close_result_names) != policy["generation_index"]
                    or any(not isinstance(name, str)
                        or _RESULT_NAME.fullmatch(name) is None
                        for name in generation_close_result_names)):
                raise CognitionCycleLifecycleError(
                    "cycle_supervisor_generation_close_references_invalid")
            common["generation_close_result_names"] = list(
                generation_close_result_names)
    elif history in {"none", "ordinary_exposure"}:
        common["action"] = "policy_attestation"
    else:
        raise CognitionCycleLifecycleError("cycle_supervisor_history_policy_invalid")
    return common


def build_policy_attestation_batch_request(*,
        policies: Sequence[Mapping[str, Any]], cohort_digest: str,
        seed_cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        seed_close_result_name: str,
        generation_close_result_names: Sequence[str] = ()
        ) -> dict[str, Any]:
    """Build a bounded history-only batch of task-bound policy requests."""
    from tools.score_boolean_procedure_cycle_independent import (
        MAX_TARGET_TASKS_PER_GENERATION,
    )

    if (not isinstance(policies, Sequence)
            or isinstance(policies, (str, bytes, bytearray))
            or not policies
            or len(policies) > MAX_TARGET_TASKS_PER_GENERATION
            or any(not isinstance(policy, Mapping) for policy in policies)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_history_policy_batch_invalid")
    first = policies[0]
    arm_condition = first.get("arm_condition")
    generation_index = first.get("generation_index")
    history_policy = first.get("history_policy")
    if (history_policy not in {
            "static_seed", "cumulative_closed_generations"}
            or not isinstance(seed_close_result_name, str)
            or _RESULT_NAME.fullmatch(seed_close_result_name) is None
            or any(policy.get("arm_condition") != arm_condition
                or policy.get("generation_index") != generation_index
                or policy.get("history_policy") != history_policy
                for policy in policies)):
        raise CognitionCycleLifecycleError(
            "cycle_supervisor_history_policy_batch_invalid")
    if history_policy == "cumulative_closed_generations":
        if (type(generation_index) is not int
                or len(generation_close_result_names) != generation_index
                or any(not isinstance(name, str)
                    or _RESULT_NAME.fullmatch(name) is None
                    for name in generation_close_result_names)):
            raise CognitionCycleLifecycleError(
                "cycle_supervisor_generation_close_references_invalid")
    common = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "cohort_digest": cohort_digest,
        "seed_cohort_digest": seed_cohort_digest,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "generation_index": generation_index,
        "action": "history_policy_attestation_batch",
        "strategy_policies": [dict(policy) for policy in policies],
        "seed_close_result_name": seed_close_result_name,
    }
    if history_policy == "cumulative_closed_generations":
        common["generation_close_result_names"] = list(
            generation_close_result_names)
    return common


if __name__ == "__main__":
    raise SystemExit(main())
