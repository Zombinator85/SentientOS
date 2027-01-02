"""Oracle-side scoring packets for the isolated Boolean cycle runner.

This process runs only as ``sentient-oracle`` in the provisioned WSL layout.
Runner identities can submit candidate responses but cannot read this process,
its private roster, score packets, or signing key. Qualification requests never
evaluate held-out rows. Generation-close requests use the scorer's complete
matched qualification barrier before any held-out result is emitted.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import stat
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.cognition_cycle_os_boundary_contract import (
    FAILURE_CONFLICT_V3_ARMS,
    FAILURE_CONFLICT_CACHE_V6_ARMS,
    FAIL_FAST_V4_ARMS,
    PROCEDURE_HISTORY_V2_ARMS,
    SHARED_PREFIX_V5_ARMS,
)
from tools.cognition_cycle_paths import cycle_root
from tools.prepare_cognition_cycle_frozen_cohorts import (
    FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA,
    FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA,
    FAILURE_CONFLICT_CACHE_ABLATION_ORCHESTRATION_FILES,
    FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA,
    SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA,
    NO_LIBRARY_SOURCE_ARCHIVE,
)
from tools import score_boolean_procedure_cycle_independent as cycle_scorer

from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    MAX_TARGET_TASKS_PER_GENERATION,
    PROGRAM_RESPONSE_SCHEMA,
    BooleanProcedureScoreError,
    boolean_procedure_task_digest,
    close_boolean_procedure_cycle_generation,
    close_boolean_procedure_cycle_seed_cohort,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_program,
    score_boolean_procedure_cycle_qualification,
    verify_boolean_procedure_cycle_seed_close_attestation,
    verify_boolean_procedure_score_attestation,
)
from tools.boolean_procedure_cycle_strategy_policy import (
    SEED_POLICY_SCHEMA,
    SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
    build_cycle_strategy_policy,
    create_cycle_strategy_policy_attestation,
    verify_cycle_strategy_policy,
    verify_cycle_strategy_policy_attestation,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_ARM_CONDITION_V3,
    TREATMENT_ARM_CONDITION_V4,
    TREATMENT_ARM_CONDITION_V5,
    TREATMENT_ARM_CONDITION_V6,
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    TREATMENT_BINDING_SCHEMA_V5,
    TREATMENT_BINDING_SCHEMA_V6,
    TREATMENT_BINDING_SCHEMA_V2,
    FAILURE_CONFLICT_TREATMENT_IDS,
    create_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
    verify_cycle_treatment_attestation,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    TREATMENT_ARM_CONDITION,
    current_treatment_search_implementation_digest,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
    verify_cycle_search_event_payload,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_cycle_seed_cohort,
    audit_sequence_cycle_minimum_depth,
    cycle_task_profile_digest,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
    select_experiment_acquisition_strategy,
)


ROOT = cycle_root()
PRIVATE = ROOT / "private"
RESPONSES = ROOT / "responses"
SCORES = ROOT / "scores"
COHORT_PATH = PRIVATE / "cohort.json"
SEED_COHORT_PATH = PRIVATE / "seed-cohort.json"
FREEZE_PATH = PRIVATE / "cycle-freeze.json"
SOURCE_ARCHIVE_PATH = PRIVATE / "qualified-source-archive.json"
BASELINE_BUNDLE_PATH = PRIVATE / "binary-history-baseline-bundle.json"
SOURCE_SEED_COHORT_PATH = PRIVATE / "source-seed-cohort.json"
SOURCE_FREEZE_PATH = PRIVATE / "source-cycle-freeze.json"
SIGNING_KEY_PATH = SCORES / "oracle-ed25519.pem"
CUSTODIAN = "sentient-custodian"
ORACLE = "sentient-oracle"
SEALED_GROUP = "sentient-cycle-sealed"

REQUEST_SCHEMA = "sentientos.boolean_procedure_cycle_oracle_request:v1"
PACKET_SCHEMA = "sentientos.boolean_procedure_cycle_oracle_packet:v1"
CLOSE_ATTESTATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_close_attestation:v1")
GENERATION_CLOSE_SCHEMA_V1 = (
    "sentientos.boolean_procedure_cycle_generation_close:v1")
GENERATION_CLOSE_SCHEMA_V2 = (
    "sentientos.boolean_procedure_cycle_generation_close:v2")
GENERATION_CLOSE_SCHEMA_V3 = (
    "sentientos.boolean_procedure_cycle_generation_close:v3")
TREATMENT_GENERATION_CLOSE_SCHEMA_V1 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v1")
TREATMENT_GENERATION_CLOSE_SCHEMA_V2 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v2")
TREATMENT_GENERATION_CLOSE_SCHEMA_V3 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v3")
TREATMENT_GENERATION_CLOSE_SCHEMA_V4 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v4")
TREATMENT_GENERATION_CLOSE_SCHEMA_V5 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v5")
TREATMENT_GENERATION_CLOSE_SCHEMA_V6 = (
    "sentientos.boolean_procedure_cycle_treatment_generation_close:v6")
FREEZE_SCHEMA = "sentientos.boolean_procedure_cycle_freeze:v4"
SEQUENCE_FREEZE_SCHEMA = "sentientos.boolean_procedure_cycle_freeze:v5"
EXTERNAL_SEQUENCE_FREEZE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_external_sequence_freeze:v1")
SOURCE_FREEZE_SCHEMA = "sentientos.boolean_procedure_cycle_source_freeze:v1"
RUNNER_OUTPUT_SCHEMA = "sentientos.boolean_procedure_cycle_runner_output:v4"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.json\Z")
_SOURCE_SEED_CLOSE_REQUEST_NAME = "source-seed-close.json"
_RESPONSE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.response\.json\Z")
_ARM_SLUGS = {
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
_SCORER_FILES = (
    "tools/boolean_procedure_cycle_strategy_policy.py",
    "tools/boolean_procedure_cycle_treatment_binding.py",
    "tools/boolean_procedure_cycle_treatment_runner.py",
    "tools/cognition_cycle_os_boundary_contract.py",
    "tools/score_boolean_procedure_cycle_packets.py",
    "tools/score_boolean_procedure_cycle_independent.py",
    "work/binary_policy_history_baseline_scorer.py",
)
_IMPLEMENTATION_FILES = tuple(dict.fromkeys((*_SCORER_FILES,
    "tools/prepare_cognition_cycle_cohort.py",
    "tools/prepare_cognition_cycle_frozen_cohorts.py",
    "tools/prepare_boolean_procedure_cycle_seed_archive.py",
    "tools/prepare_boolean_procedure_cycle_treatment_archive.py",
    "tools/run_boolean_procedure_cycle_acquisition.py",
    "tools/run_boolean_procedure_cycle_treatment_runner.py",
    "tools/boolean_procedure_cycle_treatment_lifecycle.py",
    "tools/run_binary_policy_history_acquisition.py",
    "tools/binary_policy_history_lifecycle.py",
    "tools/audit_binary_policy_history_roster_overlap.py",
    "tools/prepare_binary_policy_history_baseline.py",
    "tools/search_boolean_procedure_cycle_candidates.py",
    "tools/boolean_procedure_cycle_library.py",
    "tools/cognition_cycle_runner_process.py",
    "tools/cognition_cycle_custodian_action.py",
    "tools/cognition_cycle_lifecycle_supervisor.py",
    "sentientos/experimental_procedural_skill_archive.py",
    "sentientos/experimental_procedural_skill.py",
    "work/acquisition_strategy_history_ablation.py",
    "work/strategy_feedback_trace_contract.py",
    "work/cumulative_strategy_history_cycle.py",
    "work/binary_policy_history_acquisition.py",
    "work/binary_policy_history_selection.py",
    "work/binary_policy_history_candidate_library.py",
    "work/prepare_binary_policy_history_baseline_cohort.py",
    "sentientos/durable_learning_cost_ledger.py",
    "tools/provision_cognition_cycle_os_boundary.py",
    "tools/cognition_cycle_os_boundary_contract.py",
    "tools/preflight_cognition_cycle_os_boundary.py",
    "tools/cognition_cycle_paths.py")))


class CycleOraclePacketError(ValueError):
    """A scorer packet, freeze, or OS custody binding is invalid."""


def _valid_oracle_request_name(value: Any) -> bool:
    return (isinstance(value, str)
        and (_NAME.fullmatch(value) is not None
            or value == _SOURCE_SEED_CLOSE_REQUEST_NAME))


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _bytes_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def current_implementation_file_digests() -> dict[str, str]:
    """Pin every current cycle runner, selector, archive, scorer, and reducer."""
    repo_root = Path(__file__).resolve(strict=True).parent.parent
    observed = {}
    for relative in _IMPLEMENTATION_FILES:
        try:
            observed[relative] = _bytes_digest(
                (repo_root / relative).read_bytes())
        except OSError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_implementation_unavailable") from exc
    return observed


def current_scorer_software_digest() -> str:
    """Return the separate digest used to bind oracle score attestations."""
    files = current_implementation_file_digests()
    return _digest({relative: files[relative] for relative in _SCORER_FILES})


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _valid_binary_history_overlap_audit(value: Any) -> bool:
    required_strata = {"target_vs_preserved", "source_vs_preserved",
        "target_vs_source", "target_program_pairs",
        "related_source_families"}
    if (not isinstance(value, Mapping)
            or value.get("schema_version") !=
                "sentientos.binary_policy_history_roster_overlap_audit:v1"
            or value.get("answer_values_accessed") is not False
            or value.get("probe_rows_accessed") is not False
            or value.get("authority") is not False
            or value.get("fresh_target_program_count") != 18
            or value.get("fresh_source_program_count") != 14
            or type(value.get("preserved_bundle_count")) is not int
            or value["preserved_bundle_count"] < 4
            or not isinstance(value.get("preserved_bundle_digests"), list)
            or len(value["preserved_bundle_digests"])
                != value["preserved_bundle_count"]
            or len(set(value["preserved_bundle_digests"]))
                != value["preserved_bundle_count"]
            or any(not _valid_digest(digest)
                for digest in value["preserved_bundle_digests"])
            or type(value.get("same_input_type_pair_count")) is not int
            or value["same_input_type_pair_count"] <= 0
            or value.get("exact_program_match_count") != 0
            or value.get("not_semantically_distinguished_count") != 0
            or not isinstance(value.get("comparisons_by_stratum"), Mapping)
            or set(value["comparisons_by_stratum"]) != required_strata
            or value.get("audit_digest") != _digest({key: item
                for key, item in value.items() if key != "audit_digest"})):
        return False
    strata = value["comparisons_by_stratum"]
    if (any(not isinstance(row, Mapping)
            or type(row.get("same_input_type_pair_count")) is not int
            or row["same_input_type_pair_count"] < 0
            or row.get("exact_program_match_count") != 0
            or row.get("not_semantically_distinguished_count") != 0
            or not _valid_digest(row.get("comparison_digest"))
            for row in strata.values())
            or sum(row["same_input_type_pair_count"]
                for row in strata.values())
                != value["same_input_type_pair_count"]):
        return False
    return True


def _find_task(*, cohort: Mapping[str, Any], generation_index: int,
        arm_condition: str, task_digest: str) -> dict[str, Any]:
    if (type(generation_index) is not int or generation_index < 0
            or not isinstance(arm_condition, str)
            or arm_condition not in CYCLE_CONDITIONS
            or not _valid_digest(task_digest)):
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    generations = cohort.get("generations")
    if (not isinstance(generations, list)
            or generation_index >= len(generations)):
        raise CycleOraclePacketError("cycle_oracle_generation_scope_invalid")
    generation = generations[generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    if (not isinstance(tasks_by_condition, Mapping)
            or arm_condition not in tasks_by_condition
            or not isinstance(tasks_by_condition[arm_condition], list)):
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    matches = [dict(task) for task in tasks_by_condition[arm_condition]
        if isinstance(task, Mapping)
        and boolean_procedure_task_digest(task=task) == task_digest]
    if len(matches) != 1:
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    return matches[0]


def _runner_program_response(*, packet: Mapping[str, Any], action: str,
        arm_condition: str, task_digest: str,
        task: Mapping[str, Any]) -> dict[str, Any]:
    common = {"schema_version", "action", "arm_condition", "task_digest",
        "strategy_policy_digest", "source_skill_id", "source_skill_digest",
        "library_inventory_digest", "state_digest", "status",
        "program_response", "search_event_payload"}
    if action == "propose":
        expected = common | {"history_policy", "history_source_ids",
            "selection_digest", "strategy_order", "search_work",
            "search_call_work"}
        expected_statuses = {"proposal_pending", "search_exhausted",
            "search_budget_exceeded"}
    else:
        expected = common | {"search_work"}
        expected_statuses = {"qualified"}
    if (not isinstance(packet, Mapping) or set(packet) != expected
            or packet.get("schema_version") != RUNNER_OUTPUT_SCHEMA
            or packet.get("action") != action
            or packet.get("arm_condition") != arm_condition
            or packet.get("task_digest") != task_digest
            or packet.get("status") not in expected_statuses
            or not _valid_digest(packet.get("strategy_policy_digest"))
            or not _valid_digest(packet.get("state_digest"))
            or (packet.get("source_skill_digest") is not None
                and not _valid_digest(packet.get("source_skill_digest")))
            or (packet.get("library_inventory_digest") is not None
                and not _valid_digest(packet.get("library_inventory_digest")))):
        raise CycleOraclePacketError("cycle_oracle_runner_packet_invalid")
    if action != "propose":
        work = packet["search_work"]
        if (not isinstance(work, Mapping)
                or set(work) != {"search_calls",
                    "candidate_programs_enumerated", "candidate_evaluations",
                    "candidate_example_evaluations", "library_candidates_scanned",
                    "library_candidates_proposed"}
                or any(type(value) is not int or value < 0
                    for value in work.values())):
            raise CycleOraclePacketError("cycle_oracle_runner_packet_invalid")
    response = packet.get("program_response")
    if action == "propose":
        acquisition_release = release_boolean_procedure_acquisition_examples(
            task=task)
        try:
            event_payload = verify_cycle_search_event_payload(
                payload=packet["search_event_payload"],
                task_digest=task_digest,
                acquisition_release_digest=acquisition_release[
                    "release_digest"],
                strategy_policy_digest=packet["strategy_policy_digest"],
                support_example_count=len(acquisition_release["examples"]))
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_invalid") from exc
        work = packet.get("search_call_work")
        if (not isinstance(work, Mapping)
                or set(work) != {"candidate_programs_enumerated",
                    "candidate_evaluations", "candidate_example_evaluations"}
                or any(type(value) is not int or value < 0
                    for value in work.values())
                or work["candidate_evaluations"]
                    > work["candidate_programs_enumerated"]
                or event_payload["candidate_evaluations"]
                    != work["candidate_evaluations"]
                or event_payload["candidate_example_evaluations"]
                    != work["candidate_example_evaluations"]):
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_mismatch")
        if packet["status"] in {"search_exhausted", "search_budget_exceeded"}:
            failure_fields = {"status", "task_digest", "proposal_digest",
                "search_work"}
            failure_work = (response.get("search_work")
                if isinstance(response, Mapping) else None)
            if (not isinstance(response, Mapping)
                    or set(response) != failure_fields
                    or response.get("status") != packet["status"]
                    or response.get("task_digest") != task_digest
                    or not _valid_digest(response.get("proposal_digest"))
                    or not isinstance(failure_work, Mapping)
                    or failure_work.get("candidate_evaluations")
                        != work["candidate_evaluations"]
                    or failure_work.get("candidate_example_evaluations")
                        != work["candidate_example_evaluations"]):
                raise CycleOraclePacketError(
                    "cycle_oracle_runner_terminal_search_invalid")
            return {"schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "abstained",
                "candidate_program": None}
        if (not isinstance(response, Mapping)
                or set(response) != {"schema_version", "task_digest", "status",
                    "candidate_program"}
                or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
                or response.get("task_digest") != task_digest
                or response.get("status") != "candidate"
                or not isinstance(response.get("candidate_program"), list)):
            raise CycleOraclePacketError(
                "cycle_oracle_program_response_invalid")
        if (work["candidate_evaluations"] > 0
                and event_payload["last_candidate_digest"] != _digest(
                    response["candidate_program"])):
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_mismatch")
    else:
        if packet["search_event_payload"] is not None:
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_mismatch")
        if (not isinstance(response, Mapping)
                or set(response) != {"schema_version", "task_digest", "status",
                    "candidate_program"}
                or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
                or response.get("task_digest") != task_digest
                or response.get("status") != "candidate"
                or not isinstance(response.get("candidate_program"), list)):
            raise CycleOraclePacketError(
                "cycle_oracle_program_response_invalid")
    return dict(response)


def _verify_policy_binding(*, policy: Mapping[str, Any],
        policy_attestation: Mapping[str, Any], runner_packet: Mapping[str, Any],
        arm_condition: str, task_digest: str, task: Mapping[str, Any],
        generation_index: int,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> dict[str, Any]:
    try:
        checked = verify_cycle_strategy_policy(policy=policy)
    except ValueError as exc:
        raise CycleOraclePacketError("cycle_oracle_policy_invalid") from exc
    if (checked["arm_condition"] != arm_condition
            or checked["task_digest"] != task_digest
            or checked["task_profile_digest"]
                != cycle_task_profile_digest(task=task)
            or checked["generation_index"] != generation_index
            or checked["policy_digest"]
                != runner_packet.get("strategy_policy_digest")
            or (runner_packet.get("action") == "propose"
                and (runner_packet.get("history_policy")
                        != checked["history_policy"]
                    or runner_packet.get("history_source_ids")
                        != checked["history_source_ids"]
                    or runner_packet.get("selection_digest")
                        != checked["selection_digest"]
                    or runner_packet.get("strategy_order")
                        != checked["strategy_order"]))
            or not verify_cycle_strategy_policy_attestation(
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                policy=checked, attestation=policy_attestation)):
        raise CycleOraclePacketError("cycle_oracle_policy_binding_invalid")
    return checked


def score_qualification_packet(*, cohort: Mapping[str, Any],
        generation_index: int, arm_condition: str, task_digest: str,
        runner_packet: Mapping[str, Any], strategy_policy: Mapping[str, Any],
        strategy_policy_attestation: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes, signer: Any,
        seed_task_index: int | None = None) -> dict[str, Any]:
    """Produce signed qualification-only feedback for one runner response."""
    cohort_digest = _digest(cohort)
    if seed_task_index is None:
        task = _find_task(cohort=cohort, generation_index=generation_index,
            arm_condition=arm_condition, task_digest=task_digest)
    else:
        entries = cohort.get("tasks")
        if (type(seed_task_index) is not int
                or not isinstance(entries, list)
                or not 0 <= seed_task_index < len(entries)):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        entry = entries[seed_task_index]
        if (not isinstance(entry, Mapping)
                or entry.get("seed_task_index") != seed_task_index
                or entry.get("generation_index") != generation_index
                or not isinstance(entry.get("task"), Mapping)
                or boolean_procedure_task_digest(task=entry["task"])
                    != task_digest):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        task = dict(entry["task"])
    response = _runner_program_response(packet=runner_packet, action="propose",
        arm_condition=arm_condition, task_digest=task_digest, task=task)
    checked_policy = _verify_policy_binding(policy=strategy_policy,
        policy_attestation=strategy_policy_attestation,
        runner_packet=runner_packet, arm_condition=arm_condition,
        task_digest=task_digest, task=task,
        generation_index=generation_index,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, public_key=public_key)
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, score=score, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "qualification_feedback",
        "cohort_digest": cohort_digest,
        "generation_index": generation_index,
        "arm_condition": arm_condition,
        "task_digest": task_digest,
        "strategy_policy_digest": checked_policy["policy_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "score": score,
        "attestation": attestation,
        "answer_values_revealed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic)}


def score_treatment_qualification_packet(*, cohort: Mapping[str, Any],
        generation_index: int, arm_condition: str, task_digest: str,
        treatment_binding: Mapping[str, Any],
        treatment_binding_attestation: Mapping[str, Any],
        runner_packet: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes, signer: Any) -> dict[str, Any]:
    """Independently qualify one treatment response against its frozen task."""
    if arm_condition not in CYCLE_CONDITIONS:
        raise CycleOraclePacketError("cycle_oracle_treatment_scope_invalid")
    try:
        binding = verify_cycle_treatment_binding(binding=treatment_binding)
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_binding_invalid") from exc
    treatment_id = binding["treatment_id"]
    arm_condition_map = (
        TREATMENT_ARM_CONDITION_V6
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V6 else
        TREATMENT_ARM_CONDITION_V5
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V5 else
        TREATMENT_ARM_CONDITION_V4
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V4 else
        TREATMENT_ARM_CONDITION_V3
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V3 else
        TREATMENT_ARM_CONDITION_V2
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V2 else
        TREATMENT_ARM_CONDITION)
    if (arm_condition_map.get(treatment_id) != arm_condition
            or binding["task_digest"] != task_digest
            or binding["protocol_digest"] != protocol_digest
            or binding["search_implementation_digest"]
                != current_treatment_search_implementation_digest()
            or not verify_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                attestation=treatment_binding_attestation)):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_binding_scope_invalid")
    task = _find_task(cohort=cohort, generation_index=generation_index,
        arm_condition=arm_condition, task_digest=task_digest)
    runner_fields = {"schema_version", "action", "treatment_id",
        "task_digest", "state_digest", "status", "search_status",
        "program_response", "proposal_digest", "candidate_program_digest",
        "candidate_evaluations", "candidate_example_evaluations", "authority"}
    if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
        runner_fields.add("failure_conflict_work")
    if treatment_id == "shared_prefix":
        runner_fields.add("shared_prefix_work")
    if (not isinstance(runner_packet, Mapping)
            or set(runner_packet) != runner_fields
            or runner_packet.get("schema_version")
                != "sentientos.boolean_procedure_cycle_treatment_output:v1"
            or runner_packet.get("action") != "propose"
            or runner_packet.get("treatment_id") != treatment_id
            or runner_packet.get("task_digest") != task_digest
            or runner_packet.get("status") != "qualification_pending"
            or runner_packet.get("search_status") not in {
                "candidate_found", "search_exhausted",
                "search_budget_exceeded"}
            or not _valid_digest(runner_packet.get("state_digest"))
            or not _valid_digest(runner_packet.get("proposal_digest"))
            or type(runner_packet.get("candidate_evaluations")) is not int
            or runner_packet["candidate_evaluations"] < 0
            or runner_packet["candidate_evaluations"]
                > binding["max_candidate_evaluations"]
            or type(runner_packet.get("candidate_example_evaluations")) is not int
            or runner_packet["candidate_example_evaluations"] < 0
            or runner_packet.get("authority") is not False):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_runner_packet_invalid")
    if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
        cache_controlled = treatment_id in {"failure_conflict_cached",
            "failure_conflict_uncached"}
        failure_work = runner_packet.get("failure_conflict_work")
        failure_fields = {"enabled", "explanations_derived",
            "applicability_checks", "candidate_programs_pruned",
            "partial_operator_applications",
            "partial_operator_application_budget", "noop_cache_entries",
            "noop_cache_hits", "noop_cache_misses",
            "noop_cache_capacity_bypasses", "noop_cache_capacity",
            "budget_exhausted"}
        if cache_controlled:
            failure_fields.add("noop_cache_enabled")
        if (not isinstance(failure_work, Mapping)
                or set(failure_work) != failure_fields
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
                or failure_work["partial_operator_applications"]
                    > failure_work["partial_operator_application_budget"]
                or (cache_controlled and type(failure_work.get(
                    "noop_cache_enabled")) is not bool)
                or (cache_controlled and failure_work["noop_cache_enabled"]
                    != (treatment_id == "failure_conflict_cached"))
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
                or (cache_controlled and not failure_work["noop_cache_enabled"]
                    and (failure_work["noop_cache_hits"] != 0
                        or failure_work["noop_cache_misses"] != 0
                        or failure_work["noop_cache_capacity_bypasses"] != 0))
                or failure_work["noop_cache_capacity_bypasses"]
                    > failure_work["noop_cache_misses"]
                or type(failure_work.get("budget_exhausted")) is not bool):
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_failure_work_invalid")
    if treatment_id == "shared_prefix":
        prefix_work = runner_packet.get("shared_prefix_work")
        prefix_fields = {"enabled", "cache_capacity", "cache_entries",
            "cache_hits", "cache_misses", "capacity_bypasses",
            "operator_applications", "operator_applications_avoided",
            "operator_applications_without_cache"}
        if (not isinstance(prefix_work, Mapping)
                or set(prefix_work) != prefix_fields
                or prefix_work.get("enabled") is not True
                or any(type(prefix_work.get(field)) is not int
                    or prefix_work[field] < 0
                    for field in prefix_fields - {"enabled"})
                or prefix_work["cache_capacity"] < 1
                or prefix_work["cache_entries"] > prefix_work["cache_capacity"]
                or prefix_work["cache_hits"] + prefix_work["cache_misses"]
                    != runner_packet["candidate_example_evaluations"]
                or prefix_work["capacity_bypasses"]
                    > prefix_work["operator_applications"]
                or prefix_work["operator_applications"]
                    + prefix_work["operator_applications_avoided"]
                    != prefix_work["operator_applications_without_cache"]):
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_shared_prefix_work_invalid")
    response = runner_packet.get("program_response")
    if (not isinstance(response, Mapping)
            or set(response) != {"schema_version", "task_digest", "status",
                "candidate_program"}
            or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
            or response.get("task_digest") != task_digest
            or response.get("status") not in {"candidate", "abstained"}
            or (response.get("status") == "candidate"
                and not isinstance(response.get("candidate_program"), list))
            or (response.get("status") == "abstained"
                and response.get("candidate_program") is not None)):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_program_response_invalid")
    candidate_digest = (_digest(response["candidate_program"])
        if response["status"] == "candidate" else None)
    if runner_packet.get("candidate_program_digest") != candidate_digest:
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_candidate_digest_invalid")
    if ((runner_packet["search_status"] == "candidate_found"
            and response["status"] != "candidate")
            or (runner_packet["search_status"] in {
                    "search_exhausted", "search_budget_exceeded"}
                and response["status"] != "abstained")):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_search_status_invalid")
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, score=score, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "treatment_qualification_feedback",
        "cohort_digest": _digest(cohort),
        "generation_index": generation_index,
        "arm_condition": arm_condition,
        "treatment_id": treatment_id,
        "task_digest": task_digest,
        "treatment_binding_digest": binding["binding_digest"],
        "runner_state_digest": runner_packet["state_digest"],
        "proposal_digest": runner_packet["proposal_digest"],
        "score": score, "attestation": attestation,
        "answer_values_revealed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic)}


def close_treatment_generation_packet(*, cohort: Mapping[str, Any],
        generation_index: int,
        runner_packets: Mapping[str, Mapping[str, Mapping[str, Any]]],
        treatment_bindings: Mapping[str, Mapping[str, Mapping[str, Any]]],
        treatment_binding_attestations: Mapping[
            str, Mapping[str, Mapping[str, Any]]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes, signer: Any,
        treatment_version: str = "v1") -> dict[str, Any]:
    """Close one matched treatment protocol behind a qualification barrier.

    The function validates and independently scores every acquisition and
    qualification response before evaluating any held-out input. Failed or
    abstaining candidates retain their qualification result and receive no
    held-out score; qualified candidates receive ordinary held-out
    scores. The legacy generation-close API and its frozen protocols are not
    changed.
    """
    if treatment_version == "v1":
        treatment_ids = ("primitive", "retained_procedure",
            "stitch_abstraction")
        arm_condition_map = TREATMENT_ARM_CONDITION
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V1
    elif treatment_version == "v2":
        treatment_ids = ("primitive", "retained_static",
            "retained_cumulative")
        arm_condition_map = TREATMENT_ARM_CONDITION_V2
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V2
    elif treatment_version == "v3":
        treatment_ids = ("primitive", "failure_conflict")
        arm_condition_map = TREATMENT_ARM_CONDITION_V3
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V3
    elif treatment_version == "v4":
        treatment_ids = ("primitive", "fail_fast")
        arm_condition_map = TREATMENT_ARM_CONDITION_V4
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V4
    elif treatment_version == "v5":
        treatment_ids = ("primitive", "fail_fast", "shared_prefix")
        arm_condition_map = TREATMENT_ARM_CONDITION_V5
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V5
    elif treatment_version == "v6":
        treatment_ids = ("primitive", "failure_conflict_cached",
            "failure_conflict_uncached")
        arm_condition_map = TREATMENT_ARM_CONDITION_V6
        close_schema = TREATMENT_GENERATION_CLOSE_SCHEMA_V6
    else:
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_generation_version_invalid")
    if (not isinstance(cohort, Mapping)
            or not _valid_digest(protocol_digest)
            or not _valid_digest(scorer_software_digest)
            or not isinstance(public_key, bytes) or len(public_key) != 32):
        raise CycleOraclePacketError("cycle_oracle_protocol_pin_invalid")
    generations = cohort.get("generations")
    if (not isinstance(generations, list)
            or type(generation_index) is not int
            or not 0 <= generation_index < len(generations)
            or not isinstance(runner_packets, Mapping)
            or not isinstance(treatment_bindings, Mapping)
            or not isinstance(treatment_binding_attestations, Mapping)
            or set(runner_packets) != set(treatment_ids)
            or set(treatment_bindings) != set(treatment_ids)
            or set(treatment_binding_attestations) != set(treatment_ids)):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_generation_incomplete")
    generation = generations[generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    if not isinstance(tasks_by_condition, Mapping):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_generation_incomplete")

    accepted: dict[str, dict[str, dict[str, Any]]] = {}
    qualifications: dict[str, dict[str, dict[str, Any]]] = {}
    task_digests_by_treatment: dict[str, set[str]] = {}
    source_archive_digests: set[str] = set()
    for treatment_id in treatment_ids:
        arm_condition = arm_condition_map[treatment_id]
        tasks = tasks_by_condition.get(arm_condition)
        packets = runner_packets[treatment_id]
        bindings = treatment_bindings[treatment_id]
        attestations = treatment_binding_attestations[treatment_id]
        if (not isinstance(tasks, list) or not tasks
                or not isinstance(packets, Mapping)
                or not isinstance(bindings, Mapping)
                or not isinstance(attestations, Mapping)):
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_generation_incomplete")
        expected = {boolean_procedure_task_digest(task=task)
            for task in tasks}
        if (len(expected) != len(tasks) or set(packets) != expected
                or set(bindings) != expected or set(attestations) != expected):
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_generation_incomplete")
        accepted[treatment_id] = {}
        qualifications[treatment_id] = {}
        task_digests_by_treatment[treatment_id] = expected
        for task_digest in sorted(expected):
            binding = bindings[task_digest]
            attestation = attestations[task_digest]
            task = _find_task(cohort=cohort,
                generation_index=generation_index,
                arm_condition=arm_condition, task_digest=task_digest)
            try:
                checked_binding = verify_cycle_treatment_binding(
                    binding=binding)
            except (TypeError, ValueError) as exc:
                raise CycleOraclePacketError(
                    "cycle_oracle_treatment_binding_invalid") from exc
            if (checked_binding["treatment_id"] != treatment_id
                    or checked_binding["task_digest"] != task_digest
                    or checked_binding["protocol_digest"] != protocol_digest
                    or checked_binding["search_implementation_digest"]
                        != current_treatment_search_implementation_digest()
                    or not verify_cycle_treatment_attestation(
                        binding=checked_binding,
                        scorer_software_digest=scorer_software_digest,
                        signing_key_id=signing_key_id, public_key=public_key,
                        attestation=attestation)):
                raise CycleOraclePacketError(
                    "cycle_oracle_treatment_binding_scope_invalid")
            source_archive_digests.add(
                checked_binding["source_archive_digest"])
            packet = packets[task_digest]
            response = (packet.get("program_response")
                if isinstance(packet, Mapping) else None)
            qualification = score_treatment_qualification_packet(
                cohort=cohort, generation_index=generation_index,
                arm_condition=arm_condition, task_digest=task_digest,
                treatment_binding=checked_binding,
                treatment_binding_attestation=attestation,
                runner_packet=packet, protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                signer=signer)
            if not isinstance(response, Mapping):
                raise CycleOraclePacketError(
                    "cycle_oracle_treatment_runner_packet_invalid")
            accepted[treatment_id][task_digest] = dict(response)
            qualifications[treatment_id][task_digest] = qualification

    task_roster = sorted(next(iter(task_digests_by_treatment.values())))
    if any(digests != set(task_roster)
            for digests in task_digests_by_treatment.values()):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_roster_not_matched")
    if len(source_archive_digests) != 1:
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_source_archive_mismatch")

    # No held-out scoring occurs until all arms and every task have
    # passed the complete schema, binding, and qualification validation above.
    final_score_packets: dict[str, dict[str, dict[str, Any]]] = {}
    for treatment_id in treatment_ids:
        arm_condition = arm_condition_map[treatment_id]
        final_score_packets[treatment_id] = {}
        for task_digest in sorted(task_digests_by_treatment[treatment_id]):
            task = _find_task(cohort=cohort,
                generation_index=generation_index,
                arm_condition=arm_condition, task_digest=task_digest)
            qualification = qualifications[treatment_id][task_digest]
            if qualification["score"]["candidate_qualified"]:
                score = score_boolean_procedure_cycle_program(
                    task=task, response=accepted[treatment_id][task_digest])
                attestation = create_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, score=score, signer=signer)
            else:
                score = None
                attestation = None
            final_score_packets[treatment_id][task_digest] = {
                "treatment_binding": dict(treatment_bindings[
                    treatment_id][task_digest]),
                "treatment_binding_attestation": dict(
                    treatment_binding_attestations[treatment_id][task_digest]),
                "qualification_feedback_packet": qualification,
                "qualification_score": qualification["score"],
                "qualification_attestation": qualification["attestation"],
                "heldout_score": score,
                "heldout_attestation": attestation,
            }

    close_semantic = {
        "schema_version": close_schema,
        "cohort_digest": _digest(cohort),
        "cohort_id": cohort.get("cohort_id"),
        "generation_index": generation_index,
        "source_archive_digest": next(iter(source_archive_digests)),
        "treatment_task_digests": task_roster,
        "treatment_ids": list(treatment_ids),
        "qualification_complete_before_heldout_scoring": True,
        "heldout_scoring_complete": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    close_receipt = {**close_semantic,
        "close_digest": _digest(close_semantic)}
    close_attestation = _close_attestation(
        close_receipt={**close_receipt,
            "all_candidates_qualified_before_heldout_scoring": True},
        cohort_digest=_digest(cohort), protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "treatment_generation_close",
        "cohort_digest": _digest(cohort),
        "generation_index": generation_index,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "close_receipt": close_receipt,
        "close_attestation": close_attestation,
        "final_score_packets": final_score_packets,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic),
        "oracle_public_key_hex": public_key.hex()}


def _close_attestation(*, close_receipt: Mapping[str, Any],
        cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        signer: Any) -> dict[str, Any]:
    payload = {
        "schema_version": CLOSE_ATTESTATION_SCHEMA,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "cohort_digest": cohort_digest,
        "generation_index": close_receipt["generation_index"],
        "close_digest": close_receipt["close_digest"],
        "all_candidates_qualified_before_heldout_scoring": close_receipt[
            "all_candidates_qualified_before_heldout_scoring"],
        "authority": False,
    }
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise CycleOraclePacketError("cycle_oracle_close_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise CycleOraclePacketError("cycle_oracle_close_signing_failed")
    return {**payload, "signature": base64.urlsafe_b64encode(signature)
        .decode("ascii").rstrip("=")}


def close_generation_packet(*, cohort: Mapping[str, Any],
        generation_index: int,
        runner_packets: Mapping[str, Mapping[str, Mapping[str, Any]]],
        policy_bindings: Mapping[str, Mapping[str, Mapping[str, Any]]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes, signer: Any,
        sequence_minimum_depth_certificates: Mapping[str,
            Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Close a complete matched generation and emit signed final scores.

    No final score packet is constructed until the scorer's batch close
    function has resolved every arm/task response. Explicit search terminal
    states count as abstentions and score zero; malformed responses and
    unqualified candidate programs abort the operation.
    """
    if not _valid_digest(protocol_digest) or not _valid_digest(
            scorer_software_digest):
        raise CycleOraclePacketError("cycle_oracle_protocol_pin_invalid")
    generations = cohort.get("generations")
    if (not isinstance(generations, list)
            or type(generation_index) is not int
            or not 0 <= generation_index < len(generations)):
        raise CycleOraclePacketError("cycle_oracle_generation_scope_invalid")
    expected_conditions = set(CYCLE_CONDITIONS)
    generation = generations[generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    if (set(runner_packets) != expected_conditions
            or set(policy_bindings) != expected_conditions
            or not isinstance(tasks_by_condition, Mapping)
            or set(tasks_by_condition) != expected_conditions):
        raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
    accepted: dict[str, dict[str, dict[str, Any]]] = {}
    for condition in CYCLE_CONDITIONS:
        tasks = tasks_by_condition[condition]
        packets = runner_packets[condition]
        condition_policies = policy_bindings[condition]
        if (not isinstance(tasks, list) or not isinstance(packets, Mapping)):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        expected_digests = {boolean_procedure_task_digest(task=task)
            for task in tasks}
        if (set(packets) != expected_digests
                or not isinstance(condition_policies, Mapping)
                or set(condition_policies) != expected_digests):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        accepted[condition] = {}
        for task_digest in expected_digests:
            runner_packet = packets[task_digest]
            binding = condition_policies[task_digest]
            if (not isinstance(binding, Mapping)
                    or set(binding) != {"policy", "attestation"}):
                raise CycleOraclePacketError(
                    "cycle_oracle_policy_binding_invalid")
            _verify_policy_binding(
                policy=binding["policy"],
                policy_attestation=binding["attestation"],
                runner_packet=runner_packet,
                arm_condition=condition, task_digest=task_digest,
                task=_find_task(cohort=cohort,
                    generation_index=generation_index,
                    arm_condition=condition, task_digest=task_digest),
                generation_index=generation_index,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            packet_action = ("propose" if runner_packet.get("action")
                == "propose" else "retained_candidate")
            accepted[condition][task_digest] = _runner_program_response(
                packet=runner_packet, action=packet_action,
                arm_condition=condition, task_digest=task_digest,
                task=_find_task(cohort=cohort,
                    generation_index=generation_index,
                    arm_condition=condition, task_digest=task_digest))

    close = close_boolean_procedure_cycle_generation(cohort=cohort,
        generation_index=generation_index, accepted_responses=accepted,
        sequence_minimum_depth_certificates=(
            sequence_minimum_depth_certificates))
    cohort_digest = _digest(cohort)
    final_packets: dict[str, dict[str, dict[str, Any]]] = {}
    for condition in CYCLE_CONDITIONS:
        final_packets[condition] = {}
        for task_digest, response in accepted[condition].items():
            task = _find_task(cohort=cohort,
                generation_index=generation_index,
                arm_condition=condition, task_digest=task_digest)
            score = score_boolean_procedure_cycle_program(
                task=task, response=response)
            attestation = create_boolean_procedure_score_attestation(
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, score=score, signer=signer)
            final_packets[condition][task_digest] = {
                "score": score, "attestation": attestation,
            }
    condition_strategy_outcomes: dict[str, list[dict[str, Any]]] = {}
    for condition in CYCLE_CONDITIONS:
        condition_strategy_outcomes[condition] = []
        for task in tasks_by_condition[condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = policy_bindings[condition][task_digest]
            final = final_packets[condition][task_digest]
            condition_strategy_outcomes[condition].append({
                "task_digest": task_digest,
                "task_profile_digest": cycle_task_profile_digest(task=task),
                "strategy_policy": dict(binding["policy"]),
                "strategy_policy_attestation": dict(binding["attestation"]),
                "search_work": dict(runner_packets[condition][task_digest][
                    "search_work"]),
                "score": dict(final["score"]),
                "score_attestation": dict(final["attestation"]),
            })
    close_semantic = {key: value for key, value in close.items()
        if key != "close_digest"}
    close_semantic["schema_version"] = GENERATION_CLOSE_SCHEMA_V3
    close_semantic["all_acquisition_attempts_resolved_before_heldout_scoring"] = True
    close_semantic["condition_strategy_outcomes"] = (
        condition_strategy_outcomes)
    close = {**close_semantic, "close_digest": _digest(close_semantic)}
    close_attestation = _close_attestation(close_receipt=close,
        cohort_digest=cohort_digest, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "generation_close",
        "cohort_digest": cohort_digest,
        "generation_index": generation_index,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "close_receipt": close,
        "close_attestation": close_attestation,
        "final_score_packets": final_packets,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic),
        "oracle_public_key_hex": public_key.hex()}


def verify_treatment_generation_close_attestation(*,
        attestation: Mapping[str, Any], close_receipt: Mapping[str, Any],
        cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes) -> bool:
    """Verify a signed treatment close and its frozen roster binding."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        receipt_fields = {"schema_version", "cohort_digest", "cohort_id",
            "generation_index", "source_archive_digest",
            "treatment_task_digests", "treatment_ids",
            "qualification_complete_before_heldout_scoring",
            "heldout_scoring_complete", "answer_values_recorded",
            "answer_values_revealed", "authority", "close_digest"}
        attestation_fields = {"schema_version", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "cohort_digest",
            "generation_index", "close_digest",
            "all_candidates_qualified_before_heldout_scoring", "authority",
            "signature"}
        close_schema = (close_receipt.get("schema_version")
            if isinstance(close_receipt, Mapping) else None)
        expected_treatments = (
            ["primitive", "retained_procedure", "stitch_abstraction"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V1 else
            ["primitive", "retained_static", "retained_cumulative"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V2 else
            ["primitive", "failure_conflict"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V3 else
            ["primitive", "fail_fast"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V4 else
            ["primitive", "fail_fast", "shared_prefix"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V5 else
            ["primitive", "failure_conflict_cached",
                "failure_conflict_uncached"]
            if close_schema == TREATMENT_GENERATION_CLOSE_SCHEMA_V6 else None)
        if (not isinstance(close_receipt, Mapping)
                or set(close_receipt) != receipt_fields
                or expected_treatments is None
                or close_receipt.get("treatment_ids") != expected_treatments
                or close_receipt.get("schema_version") not in {
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V1,
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V2,
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V3,
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V4,
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V5,
                    TREATMENT_GENERATION_CLOSE_SCHEMA_V6}
                or close_receipt.get("cohort_digest") != cohort_digest
                or not _valid_digest(cohort_digest)
                or not _valid_digest(protocol_digest)
                or not _valid_digest(scorer_software_digest)
                or type(close_receipt.get("generation_index")) is not int
                or close_receipt["generation_index"] < 0
                or not _valid_digest(close_receipt.get("source_archive_digest"))
                or close_receipt.get("qualification_complete_before_heldout_scoring")
                    is not True
                or close_receipt.get("heldout_scoring_complete") is not True
                or close_receipt.get("answer_values_recorded") is not False
                or close_receipt.get("answer_values_revealed") is not False
                or close_receipt.get("authority") is not False
                or not _valid_digest(close_receipt.get("close_digest"))
                or close_receipt["close_digest"] != _digest({
                    key: value for key, value in close_receipt.items()
                    if key != "close_digest"})
                or not isinstance(attestation, Mapping)
                or set(attestation) != attestation_fields
                or attestation.get("schema_version") != CLOSE_ATTESTATION_SCHEMA
                or attestation.get("protocol_digest") != protocol_digest
                or attestation.get("scorer_software_digest")
                    != scorer_software_digest
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("cohort_digest") != cohort_digest
                or attestation.get("generation_index")
                    != close_receipt["generation_index"]
                or attestation.get("close_digest")
                    != close_receipt["close_digest"]
                or attestation.get(
                    "all_candidates_qualified_before_heldout_scoring") is not True
                or attestation.get("authority") is not False
                or not isinstance(public_key, bytes) or len(public_key) != 32):
            return False
        signature = base64.urlsafe_b64decode(
            attestation["signature"] + "=" * (-len(attestation["signature"]) % 4))
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
    except Exception:
        return False
    return True


def verify_generation_close_attestation(*, attestation: Mapping[str, Any],
        close_receipt: Mapping[str, Any], cohort_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> bool:
    """Verify the signed matched-generation closure and held-out barrier."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        close_fields = {"schema_version", "cohort_id", "cycle_design_digest",
            "roster_digest", "generation_index", "generation_id",
            "condition_task_counts", "condition_scores",
            "all_candidates_qualified_before_heldout_scoring",
            "heldout_scoring_complete", "answer_values_recorded",
            "answer_values_revealed", "authority", "close_digest"}
        close_schema = (close_receipt.get("schema_version")
            if isinstance(close_receipt, Mapping) else None)
        if close_schema in {GENERATION_CLOSE_SCHEMA_V2,
                GENERATION_CLOSE_SCHEMA_V3}:
            close_fields.add("condition_strategy_outcomes")
        if close_schema == GENERATION_CLOSE_SCHEMA_V3:
            close_fields.add(
                "all_acquisition_attempts_resolved_before_heldout_scoring")
        if (not isinstance(close_receipt, Mapping)
                or set(close_receipt) != close_fields
                or close_schema not in {GENERATION_CLOSE_SCHEMA_V1,
                    GENERATION_CLOSE_SCHEMA_V2, GENERATION_CLOSE_SCHEMA_V3}
                or not isinstance(close_receipt.get("cohort_id"), str)
                or not _valid_digest(close_receipt.get("cycle_design_digest"))
                or not _valid_digest(close_receipt.get("roster_digest"))
                or type(close_receipt.get("generation_index")) is not int
                or not 0 <= close_receipt["generation_index"] < 3
                or not isinstance(close_receipt.get("generation_id"), str)
                or type(close_receipt.get(
                    "all_candidates_qualified_before_heldout_scoring")) is not bool
                or (close_schema != GENERATION_CLOSE_SCHEMA_V3
                    and close_receipt.get(
                        "all_candidates_qualified_before_heldout_scoring") is not True)
                or (close_schema == GENERATION_CLOSE_SCHEMA_V3
                    and close_receipt.get(
                        "all_acquisition_attempts_resolved_before_heldout_scoring")
                            is not True)
                or close_receipt.get("heldout_scoring_complete") is not True
                or close_receipt.get("answer_values_recorded") is not False
                or close_receipt.get("answer_values_revealed") is not False
                or close_receipt.get("authority") is not False
                or not _valid_digest(close_receipt.get("close_digest"))):
            return False
        semantic_close = {key: value for key, value in close_receipt.items()
            if key != "close_digest"}
        if close_receipt["close_digest"] != _digest(semantic_close):
            return False
        counts = close_receipt.get("condition_task_counts")
        condition_scores = close_receipt.get("condition_scores")
        condition_outcomes = (close_receipt.get(
            "condition_strategy_outcomes")
            if close_schema in {GENERATION_CLOSE_SCHEMA_V2,
                GENERATION_CLOSE_SCHEMA_V3} else None)
        if (not isinstance(counts, Mapping)
                or set(counts) != set(CYCLE_CONDITIONS)
                or any(type(counts[item]) is not int or counts[item] < 1
                    for item in CYCLE_CONDITIONS)
                or not isinstance(condition_scores, Mapping)
                or set(condition_scores) != set(CYCLE_CONDITIONS)
                or (close_schema in {GENERATION_CLOSE_SCHEMA_V2,
                        GENERATION_CLOSE_SCHEMA_V3}
                    and (not isinstance(condition_outcomes, Mapping)
                        or set(condition_outcomes) != set(CYCLE_CONDITIONS)))):
            return False
        score_fields = {"task_digest", "response_digest",
            "qualification_score_digest", "final_score_digest",
            "heldout_accuracy_numerator", "heldout_accuracy_denominator",
            "outcomes_by_role"}
        for condition in CYCLE_CONDITIONS:
            rows = condition_scores[condition]
            outcome_rows = (condition_outcomes[condition]
                if close_schema in {GENERATION_CLOSE_SCHEMA_V2,
                    GENERATION_CLOSE_SCHEMA_V3} else None)
            if (not isinstance(rows, list)
                    or len(rows) != counts[condition]
                    or (close_schema in {GENERATION_CLOSE_SCHEMA_V2,
                            GENERATION_CLOSE_SCHEMA_V3}
                        and (not isinstance(outcome_rows, list)
                            or len(outcome_rows) != counts[condition]))):
                return False
            scores_by_task: dict[str, Mapping[str, Any]] = {}
            for row in rows:
                if (not isinstance(row, Mapping) or set(row) != score_fields
                        or row.get("task_digest") in scores_by_task
                        or any(not _valid_digest(row.get(name)) for name in (
                            "task_digest", "response_digest",
                            "qualification_score_digest", "final_score_digest"))
                        or type(row.get("heldout_accuracy_numerator")) is not int
                        or type(row.get("heldout_accuracy_denominator")) is not int
                        or row["heldout_accuracy_denominator"] < 1
                        or not 0 <= row["heldout_accuracy_numerator"]
                            <= row["heldout_accuracy_denominator"]
                        or not isinstance(row.get("outcomes_by_role"), Mapping)):
                    return False
                scores_by_task[row["task_digest"]] = row
            if close_schema == GENERATION_CLOSE_SCHEMA_V1:
                continue
            observed_tasks: set[str] = set()
            for outcome in outcome_rows:
                outcome_fields = {"task_digest", "task_profile_digest",
                    "strategy_policy", "strategy_policy_attestation",
                    "search_work", "score", "score_attestation"}
                if (not isinstance(outcome, Mapping)
                        or set(outcome) != outcome_fields
                        or not _valid_digest(outcome.get("task_digest"))
                        or outcome["task_digest"] in observed_tasks
                        or not _valid_digest(outcome.get(
                            "task_profile_digest"))):
                    return False
                task_digest = outcome["task_digest"]
                score_row = scores_by_task.get(task_digest)
                if score_row is None:
                    return False
                policy = verify_cycle_strategy_policy(
                    policy=outcome["strategy_policy"])
                work = outcome["search_work"]
                work_fields = {"search_calls", "candidate_programs_enumerated",
                    "candidate_evaluations", "candidate_example_evaluations",
                    "library_candidates_scanned", "library_candidates_proposed"}
                score = outcome["score"]
                acquisition = (score.get("outcomes_by_role", {}).get(
                    "acquisition") if isinstance(score, Mapping) else None)
                acquisition_count = (sum(acquisition.values())
                    if isinstance(acquisition, Mapping) else 0)
                if (policy.get("task_digest") != task_digest
                        or policy.get("task_profile_digest")
                            != outcome["task_profile_digest"]
                        or policy.get("arm_condition") != condition
                        or policy.get("generation_index")
                            != close_receipt["generation_index"]
                        or not verify_cycle_strategy_policy_attestation(
                            protocol_digest=protocol_digest,
                            scorer_software_digest=scorer_software_digest,
                            signing_key_id=signing_key_id,
                            public_key=public_key, policy=policy,
                            attestation=outcome[
                                "strategy_policy_attestation"])
                        or not isinstance(work, Mapping)
                        or set(work) != work_fields
                        or any(type(value) is not int or value < 0
                            for value in work.values())
                        or work["candidate_programs_enumerated"]
                            < work["candidate_evaluations"]
                        or acquisition_count < 1
                        or work["candidate_example_evaluations"]
                            != work["candidate_evaluations"] * acquisition_count
                        or not isinstance(score, Mapping)
                        or type(score.get("candidate_qualified")) is not bool
                        or (score.get("candidate_qualified") is not True
                            and (close_schema != GENERATION_CLOSE_SCHEMA_V3
                                or score.get("candidate_qualified") is not False
                                or score.get("candidate_program_digest") is not None
                                or score.get("heldout_accuracy_numerator") != 0))
                        or score.get("task_digest") != task_digest
                        or score.get("response_digest")
                            != score_row["response_digest"]
                        or score.get("score_digest")
                            != score_row["final_score_digest"]
                        or score.get("heldout_accuracy_numerator")
                            != score_row["heldout_accuracy_numerator"]
                        or score.get("heldout_accuracy_denominator")
                            != score_row["heldout_accuracy_denominator"]
                        or score.get("outcomes_by_role")
                            != score_row["outcomes_by_role"]
                        or score.get("answer_values_recorded") is not False
                        or score.get("answer_values_revealed") is not False
                        or not verify_boolean_procedure_score_attestation(
                            protocol_digest=protocol_digest,
                            scorer_software_digest=scorer_software_digest,
                            signing_key_id=signing_key_id,
                            public_key=public_key, score=score,
                            attestation=outcome["score_attestation"])):
                    return False
                observed_tasks.add(task_digest)
            if observed_tasks != set(scores_by_task):
                return False
        expected = {
            "schema_version": CLOSE_ATTESTATION_SCHEMA,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "cohort_digest": cohort_digest,
            "generation_index": close_receipt["generation_index"],
            "close_digest": close_receipt["close_digest"],
            "all_candidates_qualified_before_heldout_scoring": (
                close_receipt[
                    "all_candidates_qualified_before_heldout_scoring"]),
            "authority": False,
        }
        if (not isinstance(attestation, Mapping)
                or set(attestation) != set(expected) | {"signature"}
                or any(attestation.get(key) != value
                    for key, value in expected.items())
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation.get("signature"), str)
                or re.fullmatch(r"[A-Za-z0-9_-]{86}",
                    attestation["signature"]) is None):
            return False
        signature = base64.b64decode(attestation["signature"] + "==",
            altchars=b"-_", validate=True)
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(expected))
        return True
    except Exception:
        return False


def _check_regular_file(*, path: Path, owner: str, group: str,
        mode: int) -> None:
    import grp
    import pwd

    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise CycleOraclePacketError("cycle_oracle_file_permissions_invalid")
    except CycleOraclePacketError:
        raise
    except (OSError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_file_unavailable") from exc


def _check_directory(*, path: Path, owner: str, group: str,
        mode: int) -> None:
    import grp
    import pwd

    try:
        info = path.lstat()
        if (not stat.S_ISDIR(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise CycleOraclePacketError(
                "cycle_oracle_directory_permissions_invalid")
    except CycleOraclePacketError:
        raise
    except (OSError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_directory_unavailable") from exc


def _read_json(*, path: Path, owner: str, group: str,
        mode: int) -> dict[str, Any]:
    import grp
    import pwd

    descriptor = None

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_field")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError("nonfinite_json_number")

    try:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
            os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or info.st_size > 32 * 1024 * 1024):
            raise CycleOraclePacketError(
                "cycle_oracle_file_permissions_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            value = json.loads(handle.read().decode("utf-8"),
                object_pairs_hook=unique_object, parse_constant=reject_constant)
    except CycleOraclePacketError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_json_invalid") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not isinstance(value, Mapping):
        raise CycleOraclePacketError("cycle_oracle_json_invalid")
    return dict(value)


def _read_seed_close_result(*, result_name: str) -> dict[str, Any]:
    """Load one oracle-owned seed close receipt by basename only."""
    if (not isinstance(result_name, str) or _NAME.fullmatch(result_name) is None
            or not result_name.endswith(".result.json")):
        raise CycleOraclePacketError("cycle_oracle_seed_close_name_invalid")
    return _read_json(path=SCORES / result_name, owner=ORACLE,
        group=SEALED_GROUP, mode=0o640)


def _read_generation_close_result(*, result_name: str) -> dict[str, Any]:
    """Load one oracle-owned generation close result by basename only."""
    if (not isinstance(result_name, str) or _NAME.fullmatch(result_name) is None
            or not result_name.endswith(".result.json")):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_close_name_invalid")
    return _read_json(path=SCORES / result_name, owner=ORACLE,
        group=SEALED_GROUP, mode=0o640)


def _read_binary_source_close_result(*, result_name: str) -> dict[str, Any]:
    """Load one oracle-owned binary source close result by basename only."""
    if (not isinstance(result_name, str)
            or _NAME.fullmatch(result_name) is None
            or not result_name.endswith(".result.json")):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_source_close_name_invalid")
    return _read_json(path=SCORES / result_name, owner=ORACLE,
        group=SEALED_GROUP, mode=0o640)


def _read_binary_generation_result(*, result_name: str) -> dict[str, Any]:
    """Load one oracle-owned binary generation result by basename only."""
    if (not isinstance(result_name, str)
            or _NAME.fullmatch(result_name) is None
            or not result_name.endswith(".result.json")):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_result_name_invalid")
    return _read_json(path=SCORES / result_name, owner=ORACLE,
        group=SEALED_GROUP, mode=0o640)


def _build_seed_history_records(*, receipt: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes, procedure_archive_digest: str,
        strategy_revision_digests: Mapping[str, str]
        ) -> tuple[list[dict[str, Any]], Any]:
    """Derive selector outcomes only from a signed, frozen seed close."""
    from tools.prepare_cognition_cycle_cohort import audit_cycle_seed_cohort

    audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    if (not verify_boolean_procedure_cycle_seed_close_attestation(
                receipt=receipt, protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            or receipt.get("seed_cohort_id") != seed_cohort.get("seed_cohort_id")
            or receipt.get("seed_design_digest")
                != seed_cohort.get("seed_design_digest")
            or receipt.get("seed_roster_audit_digest")
                != audit.get("audit_digest")
            or receipt.get("strategy_priority_counts")
                != audit.get("strategy_priority_counts")
            or not _valid_digest(procedure_archive_digest)
            or not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != set(DEFAULT_STRATEGY_ORDER)
            or any(not _valid_digest(value)
                for value in strategy_revision_digests.values())):
        raise CycleOraclePacketError("cycle_oracle_seed_history_receipt_invalid")

    expected_score_fields = {
        "seed_task_index", "generation_index", "strategy_priority_id",
        "task_digest", "response_digest", "policy_digest",
        "task_profile_digest", "procedure_archive_digest",
        "strategy_revision_digests", "strategy_order", "strategy_policy",
        "strategy_policy_attestation", "search_work",
        "qualification_score_digest", "score", "attestation",
    }
    entries = seed_cohort["tasks"]
    if not isinstance(receipt.get("scores"), list) or len(
            receipt["scores"]) != len(entries):
        raise CycleOraclePacketError("cycle_oracle_seed_history_roster_invalid")
    rows_by_index: dict[int, Mapping[str, Any]] = {}
    proof_bindings: dict[tuple[str, str], dict[str, Any]] = {}
    records: list[dict[str, Any]] = []

    for raw_row in receipt["scores"]:
        if (not isinstance(raw_row, Mapping)
                or set(raw_row) != expected_score_fields
                or type(raw_row.get("seed_task_index")) is not int
                or raw_row["seed_task_index"] in rows_by_index
                or not 0 <= raw_row["seed_task_index"] < len(entries)):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_history_row_invalid")
        index = raw_row["seed_task_index"]
        entry = entries[index]
        task = entry["task"]
        task_digest = boolean_procedure_task_digest(task=task)
        profile_digest = cycle_task_profile_digest(task=task)
        policy = raw_row.get("strategy_policy")
        policy_attestation = raw_row.get("strategy_policy_attestation")
        try:
            checked_policy = verify_cycle_strategy_policy(policy=policy)
        except (TypeError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_seed_history_policy_invalid") from exc
        if (raw_row.get("generation_index") != entry["generation_index"]
                or raw_row.get("strategy_priority_id")
                    != entry["strategy_priority_id"]
                or raw_row.get("task_digest") != task_digest
                or raw_row.get("task_profile_digest") != profile_digest
                or raw_row.get("procedure_archive_digest")
                    != procedure_archive_digest
                or raw_row.get("strategy_revision_digests")
                    != dict(strategy_revision_digests)
                or checked_policy.get("seed_task_index") != index
                or checked_policy.get("task_digest") != task_digest
                or checked_policy.get("task_profile_digest") != profile_digest
                or checked_policy.get("procedure_archive_digest")
                    != procedure_archive_digest
                or checked_policy.get("seed_priority_strategy_id")
                    != entry["strategy_priority_id"]
                or checked_policy.get("strategy_revision_digests")
                    != dict(strategy_revision_digests)
                or checked_policy.get("policy_digest")
                    != raw_row.get("policy_digest")
                or checked_policy.get("strategy_order")
                    != raw_row.get("strategy_order")
                or not verify_cycle_strategy_policy_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=public_key,
                    policy=checked_policy, attestation=policy_attestation)):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_history_policy_binding_invalid")
        score = raw_row.get("score")
        score_attestation = raw_row.get("attestation")
        if (not isinstance(score, Mapping)
                or score.get("candidate_qualified") is not True
                or score.get("task_digest") != task_digest
                or score.get("response_digest") != raw_row.get("response_digest")
                or not _valid_digest(score.get("candidate_program_digest"))
                or score.get("answer_values_recorded") is not False
                or score.get("answer_values_revealed") is not False
                or not _valid_digest(raw_row.get("qualification_score_digest"))
                or not verify_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=public_key,
                    score=score, attestation=score_attestation)):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_history_score_invalid")
        work = raw_row.get("search_work")
        expected_work_fields = {"search_calls", "candidate_programs_enumerated",
            "candidate_evaluations", "candidate_example_evaluations",
            "library_candidates_scanned", "library_candidates_proposed"}
        support_count = sum(row.get("role") == "acquisition"
            for row in task["probe_rows"])
        if (not isinstance(work, Mapping)
                or set(work) != expected_work_fields
                or any(type(value) is not int or value < 0
                    for value in work.values())
                or work["search_calls"] < 1
                or work["candidate_evaluations"] < 1
                or work["candidate_programs_enumerated"]
                    < work["candidate_evaluations"]
                or work["candidate_example_evaluations"]
                    != work["candidate_evaluations"] * support_count
                or work["library_candidates_scanned"] != 0
                or work["library_candidates_proposed"] != 0):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_history_cost_invalid")

        record_id = f"seed-{seed_cohort['seed_cohort_id']}-{index:02d}"
        evidence_ref = {
            "evidence_id": record_id,
            "evidence_digest": receipt["close_digest"],
            "evidence_type": "independently_scored_strategy_outcome",
        }
        bindings = {
            "record_id": record_id,
            "strategy_id": entry["strategy_priority_id"],
            "strategy_revision_digest": strategy_revision_digests[
                entry["strategy_priority_id"]],
            "source_task_digest": task_digest,
            "task_profile_digest": profile_digest,
            "procedure_archive_digest": procedure_archive_digest,
            "termination_status": "qualified",
            "pair_evaluations": 0,
            "candidate_example_evaluations": work[
                "candidate_example_evaluations"],
            "feedback_label_count": support_count,
            "selection_work_units": 0,
            "elapsed_ns": None,
            "peak_memory_bytes": None,
            "candidate_selection_digest": checked_policy["policy_digest"],
            "qualified_procedure_digest": score[
                "candidate_program_digest"],
        }
        proof_bindings[(record_id, receipt["close_digest"])] = bindings

        def verify_outcome(*, evidence_ref: Mapping[str, Any],
                expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
            key = (evidence_ref.get("evidence_id"),
                evidence_ref.get("evidence_digest"))
            matched = proof_bindings.get(key)
            if (evidence_ref.get("evidence_type")
                    != "independently_scored_strategy_outcome"
                    or matched is None or dict(expected_bindings) != matched):
                return {}
            return {"evidence_id": key[0], "evidence_digest": key[1],
                "verified": True, "bindings": dict(matched)}

        record = build_acquisition_strategy_outcome_record(
            **bindings, evidence_ref=evidence_ref,
            evidence_verifier=verify_outcome)
        records.append(record)
        rows_by_index[index] = raw_row

    if set(rows_by_index) != set(range(len(entries))):
        raise CycleOraclePacketError("cycle_oracle_seed_history_roster_invalid")

    def verify_outcome(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        key = (evidence_ref.get("evidence_id"),
            evidence_ref.get("evidence_digest"))
        matched = proof_bindings.get(key)
        if (evidence_ref.get("evidence_type")
                != "independently_scored_strategy_outcome"
                or matched is None or dict(expected_bindings) != matched):
            return {}
        return {"evidence_id": key[0], "evidence_digest": key[1],
            "verified": True, "bindings": dict(matched)}

    return records, verify_outcome


def _build_generation_history_records(*, close_result: Mapping[str, Any],
        cohort: Mapping[str, Any], arm_condition: str,
        generation_index: int, expected_history_closure_digests: Sequence[str],
        selection_records_by_profile: Mapping[str, Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes,
        procedure_archive_digest: str,
        strategy_revision_digests: Mapping[str, str]
        ) -> tuple[list[dict[str, Any]], Any]:
    """Derive outcomes from one verified cumulative arm generation close."""
    if arm_condition not in {
            "no-library-cumulative-history", "library-cumulative-history"}:
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_arm_invalid")
    result_fields = {"schema_version", "action", "cohort_digest",
        "generation_index", "protocol_digest", "scorer_software_digest",
        "signing_key_id", "close_receipt", "close_attestation",
        "final_score_packets", "answer_values_revealed", "authority",
        "packet_digest", "oracle_public_key_hex"}
    if (not isinstance(close_result, Mapping)
            or set(close_result) != result_fields
            or close_result.get("schema_version") != PACKET_SCHEMA
            or close_result.get("action") != "generation_close"
            or close_result.get("cohort_digest") != _digest(cohort)
            or close_result.get("generation_index") != generation_index
            or close_result.get("protocol_digest") != protocol_digest
            or close_result.get("scorer_software_digest")
                != scorer_software_digest
            or close_result.get("signing_key_id") != signing_key_id
            or close_result.get("answer_values_revealed") is not False
            or close_result.get("authority") is not False
            or close_result.get("oracle_public_key_hex") != public_key.hex()
            or not _valid_digest(close_result.get("packet_digest"))):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_result_invalid")
    result_semantic = {key: value for key, value in close_result.items()
        if key not in {"packet_digest", "oracle_public_key_hex"}}
    if close_result["packet_digest"] != _digest(result_semantic):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_result_invalid")
    receipt = close_result.get("close_receipt")
    attestation = close_result.get("close_attestation")
    if (not isinstance(receipt, Mapping)
            or receipt.get("schema_version") not in {
                GENERATION_CLOSE_SCHEMA_V2, GENERATION_CLOSE_SCHEMA_V3}
            or receipt.get("cohort_id") != cohort.get("cohort_id")
            or receipt.get("cycle_design_digest")
                != cohort.get("cycle_design_digest")
            or receipt.get("generation_index") != generation_index
            or not verify_generation_close_attestation(
                attestation=attestation, close_receipt=receipt,
                cohort_digest=_digest(cohort),
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key)):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_close_invalid")
    expected_sources = ["seed", *(
        f"generation-{index}" for index in range(generation_index))]
    if len(expected_history_closure_digests) != len(expected_sources):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_prefix_invalid")
    generation = cohort["generations"][generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    outcomes = receipt.get("condition_strategy_outcomes")
    rows = outcomes.get(arm_condition) if isinstance(outcomes, Mapping) else None
    if (not isinstance(tasks_by_condition, Mapping)
            or arm_condition not in tasks_by_condition
            or not isinstance(tasks_by_condition[arm_condition], list)
            or not isinstance(rows, list)
            or len(rows) != len(tasks_by_condition[arm_condition])):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_roster_invalid")
    tasks_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks_by_condition[arm_condition]}
    if len(tasks_by_digest) != len(tasks_by_condition[arm_condition]):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_roster_invalid")
    proof_bindings: dict[tuple[str, str], dict[str, Any]] = {}
    records: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_row_invalid")
        task_digest = row.get("task_digest")
        task = tasks_by_digest.get(task_digest)
        policy = row.get("strategy_policy")
        score = row.get("score")
        work = row.get("search_work")
        if (task is None or not isinstance(policy, Mapping)
                or not isinstance(score, Mapping)
                or not isinstance(work, Mapping)):
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_row_invalid")
        profile_digest = cycle_task_profile_digest(task=task)
        strategy_id = policy.get("selected_strategy_id")
        if (row.get("task_profile_digest") != profile_digest
                or policy.get("arm_condition") != arm_condition
                or policy.get("task_digest") != task_digest
                or policy.get("task_profile_digest") != profile_digest
                or policy.get("generation_index") != generation_index
                or policy.get("history_policy")
                    != "cumulative_closed_generations"
                or policy.get("history_source_ids") != expected_sources
                or policy.get("history_closure_digests")
                    != list(expected_history_closure_digests)
                or policy.get("procedure_archive_digest")
                    != procedure_archive_digest
                or policy.get("strategy_revision_digests")
                    != dict(strategy_revision_digests)
                or profile_digest not in selection_records_by_profile
                or policy.get("selection_digest")
                    != selection_records_by_profile[profile_digest].get(
                        "selection_digest")
                or strategy_id != selection_records_by_profile[
                    profile_digest].get("selected_strategy_id")
                or type(selection_records_by_profile[profile_digest].get(
                    "selection_work_units")) is not int
                or selection_records_by_profile[profile_digest][
                    "selection_work_units"] < 0
                or strategy_id not in strategy_revision_digests
                or type(score.get("candidate_qualified")) is not bool
                or (score.get("candidate_qualified") is True
                    and not _valid_digest(
                        score.get("candidate_program_digest")))
                or (score.get("candidate_qualified") is False
                    and (receipt.get("schema_version")
                            != GENERATION_CLOSE_SCHEMA_V3
                        or score.get("candidate_program_digest") is not None
                        or score.get("heldout_accuracy_numerator") != 0))):
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_policy_binding_invalid")
        support_count = sum(item.get("role") == "acquisition"
            for item in task.get("probe_rows", []))
        if support_count < 1:
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_task_invalid")
        record_id = (f"cycle-{cohort['cohort_id']}-g{generation_index}-"
            f"{task_digest[7:]}")
        evidence_ref = {"evidence_id": record_id,
            "evidence_digest": receipt["close_digest"],
            "evidence_type": "independently_scored_strategy_outcome"}
        bindings = {"record_id": record_id,
            "strategy_id": strategy_id,
            "strategy_revision_digest": strategy_revision_digests[strategy_id],
            "source_task_digest": task_digest,
            "task_profile_digest": profile_digest,
            "procedure_archive_digest": procedure_archive_digest,
            "termination_status": ("qualified"
                if score["candidate_qualified"] else "abstained"),
            "pair_evaluations": 0,
            "candidate_example_evaluations": work[
                "candidate_example_evaluations"],
            "feedback_label_count": support_count,
            "selection_work_units": selection_records_by_profile[
                profile_digest]["selection_work_units"],
            "elapsed_ns": None,
            "peak_memory_bytes": None,
            "candidate_selection_digest": policy["selection_digest"],
            "qualified_procedure_digest": (score[
                "candidate_program_digest"]
                if score["candidate_qualified"] else None)}
        proof_bindings[(record_id, receipt["close_digest"])] = bindings

        def verify_row(*, evidence_ref: Mapping[str, Any],
                expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
            matched = proof_bindings.get((evidence_ref.get("evidence_id"),
                evidence_ref.get("evidence_digest")))
            if (evidence_ref.get("evidence_type")
                    != "independently_scored_strategy_outcome"
                    or matched is None or dict(expected_bindings) != matched):
                return {}
            return {"evidence_id": evidence_ref["evidence_id"],
                "evidence_digest": evidence_ref["evidence_digest"],
                "verified": True, "bindings": dict(matched)}

        record = build_acquisition_strategy_outcome_record(
            **bindings, evidence_ref=evidence_ref,
            evidence_verifier=verify_row)
        records.append(record)

    def verify_outcome(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        matched = proof_bindings.get((evidence_ref.get("evidence_id"),
            evidence_ref.get("evidence_digest")))
        if (evidence_ref.get("evidence_type")
                != "independently_scored_strategy_outcome"
                or matched is None or dict(expected_bindings) != matched):
            return {}
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": dict(matched)}
    return records, verify_outcome


def _cycle_history_profile_scope(*, seed_cohort: Mapping[str, Any],
        target_generation_index: int, task_profile_digest: str,
        target_program_depth: int | None = None,
        cohort: Mapping[str, Any] | None = None,
        arm_condition: str | None = None
        ) -> list[str] | None:
    """Select frozen profiles from the authorized earlier history prefix.

    Generation zero uses its exact-profile seed when present. A novel,
    deeper generation-zero profile may use the frozen seed profiles as
    lower-depth evidence. Later generations may use any seed profile and,
    for cumulative history, any profile from its own completed target-arm
    prefix. The selector narrows this candidate scope to the exact profile
    when it has enough observations for every strategy; otherwise it retains
    the broader authorized scope as a declared fallback.
    Roster validation independently prevents reuse of concrete tasks,
    recurrence contexts, programs, and inputs across generations. Static
    history calls this without a target cohort and remains seed-only. The
    signed selection binds this exact list.
    """
    if (type(target_generation_index) is not int
            or not 0 <= target_generation_index <= 2):
        raise CycleOraclePacketError(
            "cycle_oracle_history_generation_index_invalid")
    entries = seed_cohort.get("tasks") if isinstance(seed_cohort, Mapping) else None
    if (not isinstance(entries, list)
            or any(not isinstance(entry, Mapping)
                or type(entry.get("generation_index")) is not int
                or not isinstance(entry.get("task"), Mapping)
                for entry in entries)):
        raise CycleOraclePacketError("cycle_oracle_seed_history_roster_invalid")
    if target_generation_index == 0:
        seed_profiles = {cycle_task_profile_digest(task=entry["task"])
            for entry in entries}
        if task_profile_digest in seed_profiles:
            return None
        if (type(target_program_depth) is not int
                or target_program_depth < 1):
            raise CycleOraclePacketError(
                "cycle_oracle_history_profile_scope_invalid")
        lower_depth_profiles = {cycle_task_profile_digest(task=entry["task"])
            for entry in entries
            if cycle_scorer._recursive_program_cost(
                entry["task"]["program"]) < target_program_depth}
        if not lower_depth_profiles:
            raise CycleOraclePacketError(
                "cycle_oracle_history_profile_scope_invalid")
        return sorted(lower_depth_profiles)
    profiles: set[str] = set()
    for entry in entries:
        if entry["generation_index"] < target_generation_index:
            profiles.add(cycle_task_profile_digest(task=entry["task"]))
    if cohort is not None:
        if (arm_condition not in CYCLE_CONDITIONS
                or not isinstance(cohort.get("generations"), list)
                or len(cohort["generations"]) != 3):
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_profile_scope_invalid")
        for generation_index in range(target_generation_index):
            generation = cohort["generations"][generation_index]
            if (not isinstance(generation, Mapping)
                    or generation.get("generation_index") != generation_index
                    or not isinstance(generation.get("tasks_by_condition"), Mapping)
                    or not isinstance(generation["tasks_by_condition"].get(
                        arm_condition), list)):
                raise CycleOraclePacketError(
                    "cycle_oracle_generation_history_profile_scope_invalid")
            profiles.update(cycle_task_profile_digest(task=task)
                for task in generation["tasks_by_condition"][arm_condition])
    if not profiles:
        raise CycleOraclePacketError(
            "cycle_oracle_history_profile_scope_invalid")
    return sorted(profiles)


def _filter_cycle_history_records(*, records: Sequence[Mapping[str, Any]],
        task_profile_digest: str,
        history_profile_scope: Sequence[str] | None
        ) -> list[Mapping[str, Any]]:
    """Keep only records authorized by this target's frozen profile scope."""
    allowed = ({task_profile_digest} if history_profile_scope is None
        else set(history_profile_scope))
    if not allowed:
        raise CycleOraclePacketError(
            "cycle_oracle_history_profile_scope_invalid")
    return [record for record in records
        if record.get("task_profile_digest") in allowed]


def _prefer_exact_history_profile_scope(*, records: Sequence[Mapping[str, Any]],
        task_profile_digest: str,
        history_profile_scope: Sequence[str] | None,
        strategy_revision_digests: Mapping[str, str],
        minimum_observations_per_strategy: int = 2
        ) -> list[str] | None:
    """Use exact-profile records when they independently cover every strategy.

    A thin exact-profile sample must not silently drop strategies from the
    comparison. In that case preserve the already-authorized broader scope.
    """
    if (history_profile_scope is None
            or task_profile_digest not in history_profile_scope):
        return (None if history_profile_scope is None
            else list(history_profile_scope))
    counts = {strategy: 0 for strategy in strategy_revision_digests}
    for record in records:
        strategy = record.get("strategy_id")
        if (record.get("task_profile_digest") == task_profile_digest
                and strategy in counts
                and record.get("strategy_revision_digest")
                    == strategy_revision_digests[strategy]):
            counts[strategy] += 1
    if all(count >= minimum_observations_per_strategy
            for count in counts.values()):
        return [task_profile_digest]
    return list(history_profile_scope)


def _select_seed_history(*, receipt: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], task_profile_digest: str,
        procedure_archive_digest: str,
        strategy_revision_digests: Mapping[str, str], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes, target_generation_index: int = 0,
        target_program_depth: int | None = None
        ) -> dict[str, Any]:
    if (not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != set(DEFAULT_STRATEGY_ORDER)):
        raise CycleOraclePacketError(
            "cycle_oracle_strategy_revisions_invalid")
    strategy_revision_digests = {strategy: strategy_revision_digests[strategy]
        for strategy in DEFAULT_STRATEGY_ORDER}
    records, outcome_verifier = _build_seed_history_records(
        receipt=receipt, seed_cohort=seed_cohort,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, public_key=public_key,
        procedure_archive_digest=procedure_archive_digest,
        strategy_revision_digests=strategy_revision_digests)
    history_profile_scope = _cycle_history_profile_scope(
        seed_cohort=seed_cohort,
        target_generation_index=target_generation_index,
        task_profile_digest=task_profile_digest,
        target_program_depth=target_program_depth)
    history_profile_scope = _prefer_exact_history_profile_scope(
        records=records, task_profile_digest=task_profile_digest,
        history_profile_scope=history_profile_scope,
        strategy_revision_digests=strategy_revision_digests)
    records = _filter_cycle_history_records(records=records,
        task_profile_digest=task_profile_digest,
        history_profile_scope=history_profile_scope)
    inventory_ref = {
        "evidence_id": seed_cohort["seed_cohort_id"],
        "evidence_digest": receipt["close_digest"],
        "evidence_type": "frozen_strategy_outcome_inventory",
    }
    inventory_rows = sorted(({"record_id": row["record_id"],
        "record_digest": row["record_digest"]} for row in records),
        key=lambda row: row["record_id"])
    history_profiles = ([task_profile_digest]
        if history_profile_scope is None else history_profile_scope)
    inventory_bindings = {
        "history_inventory_digest": _digest(inventory_rows),
        "history_record_count": len(records),
        "task_profile_digest": task_profile_digest,
        "history_task_profile_digests": history_profiles,
        "procedure_archive_digest": procedure_archive_digest,
        "history_procedure_archive_digests": [procedure_archive_digest],
        "strategy_revision_digests": dict(strategy_revision_digests),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }

    def verify_inventory(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        if (dict(evidence_ref) != inventory_ref
                or dict(expected_bindings) != inventory_bindings):
            return {}
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": dict(inventory_bindings)}

    selection = select_experiment_acquisition_strategy(
        strategy_revision_digests=strategy_revision_digests,
        default_strategy_id=DEFAULT_STRATEGY_ORDER[0],
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=records,
        history_inventory_evidence_ref=inventory_ref,
        history_inventory_verifier=verify_inventory,
        outcome_evidence_verifier=outcome_verifier,
        history_task_profile_digests=history_profile_scope,
        history_procedure_archive_digests=[procedure_archive_digest],
        allow_same_profile_history=(history_profile_scope is not None
            and task_profile_digest in history_profile_scope),
        minimum_observations_per_strategy=2)
    counts = selection.get("strategy_observation_counts")
    if (selection.get("fallback_reason") is not None
            or not isinstance(counts, Mapping)
            or set(counts) != set(DEFAULT_STRATEGY_ORDER)
            or any(counts.get(strategy) < 2
                for strategy in DEFAULT_STRATEGY_ORDER)):
        raise CycleOraclePacketError(
            "cycle_oracle_seed_history_insufficient_matching_outcomes")
    return selection


def _select_cumulative_history(*, seed_receipt: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], cohort: Mapping[str, Any],
        arm_condition: str, target_generation_index: int,
        generation_close_results: Sequence[Mapping[str, Any]],
        task_profile_digest: str, procedure_archive_digest: str,
        strategy_revision_digests: Mapping[str, str], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes,
        target_program_depth: int | None = None) -> dict[str, Any]:
    """Replay the seed plus exact, contiguous prior outcomes for one arm."""
    if (not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != set(DEFAULT_STRATEGY_ORDER)):
        raise CycleOraclePacketError(
            "cycle_oracle_strategy_revisions_invalid")
    strategy_revision_digests = {strategy: strategy_revision_digests[strategy]
        for strategy in DEFAULT_STRATEGY_ORDER}
    if (type(target_generation_index) is not int
            or not 0 <= target_generation_index <= 2
            or len(generation_close_results) != target_generation_index):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_prefix_invalid")
    if target_generation_index == 0:
        return _select_seed_history(receipt=seed_receipt,
            seed_cohort=seed_cohort,
            task_profile_digest=task_profile_digest,
            procedure_archive_digest=procedure_archive_digest,
            strategy_revision_digests=strategy_revision_digests,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, public_key=public_key,
            target_generation_index=target_generation_index,
            target_program_depth=target_program_depth)
    records, seed_verifier = _build_seed_history_records(
        receipt=seed_receipt, seed_cohort=seed_cohort,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, public_key=public_key,
        procedure_archive_digest=procedure_archive_digest,
        strategy_revision_digests=strategy_revision_digests)
    history_profile_scope = _cycle_history_profile_scope(
        seed_cohort=seed_cohort,
        target_generation_index=target_generation_index,
        task_profile_digest=task_profile_digest,
        cohort=cohort, arm_condition=arm_condition)
    records = _filter_cycle_history_records(records=records,
        task_profile_digest=task_profile_digest,
        history_profile_scope=history_profile_scope)
    outcome_verifiers = [seed_verifier]
    closure_digests = [seed_receipt["close_digest"]]
    for generation_index, close_result in enumerate(generation_close_results):
        source_tasks = cohort["generations"][generation_index][
            "tasks_by_condition"][arm_condition]
        source_profile_depths = {
            cycle_task_profile_digest(task=task):
                cycle_scorer._recursive_program_cost(task["program"])
            for task in source_tasks}
        source_profiles = set(source_profile_depths)
        selection_records_by_profile: dict[str, Mapping[str, Any]] = {}
        for profile_digest in source_profiles:
            replay = _select_cumulative_history(
                seed_receipt=seed_receipt, seed_cohort=seed_cohort,
                cohort=cohort, arm_condition=arm_condition,
                target_generation_index=generation_index,
                generation_close_results=generation_close_results[:
                    generation_index],
                task_profile_digest=profile_digest,
                procedure_archive_digest=procedure_archive_digest,
                strategy_revision_digests=strategy_revision_digests,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                target_program_depth=source_profile_depths[profile_digest])
            selection_records_by_profile[profile_digest] = replay
        generation_records, verifier = _build_generation_history_records(
            close_result=close_result, cohort=cohort,
            arm_condition=arm_condition, generation_index=generation_index,
            expected_history_closure_digests=closure_digests,
            selection_records_by_profile=selection_records_by_profile,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, public_key=public_key,
            procedure_archive_digest=procedure_archive_digest,
            strategy_revision_digests=strategy_revision_digests)
        eligible_generation_records = _filter_cycle_history_records(
            records=generation_records,
            task_profile_digest=task_profile_digest,
            history_profile_scope=history_profile_scope)
        if len(eligible_generation_records) != len(generation_records):
            raise CycleOraclePacketError(
                "cycle_oracle_generation_history_profile_scope_incomplete")
        records.extend(eligible_generation_records)
        outcome_verifiers.append(verifier)
        closure_digests.append(close_result["close_receipt"]["close_digest"])

    record_ids = [record.get("record_id") for record in records]
    record_digests = [record.get("record_digest") for record in records]
    if (any(not isinstance(item, str) for item in record_ids + record_digests)
            or len(set(record_ids)) != len(record_ids)
            or len(set(record_digests)) != len(record_digests)):
        raise CycleOraclePacketError(
            "cycle_oracle_generation_history_duplicate_record")
    history_profile_scope = _prefer_exact_history_profile_scope(
        records=records, task_profile_digest=task_profile_digest,
        history_profile_scope=history_profile_scope,
        strategy_revision_digests=strategy_revision_digests)
    records = _filter_cycle_history_records(records=records,
        task_profile_digest=task_profile_digest,
        history_profile_scope=history_profile_scope)
    inventory_ref = {"evidence_id": cohort["cohort_id"],
        "evidence_digest": _digest({"seed_close_digest": closure_digests[0],
            "generation_close_digests": closure_digests[1:]}),
        "evidence_type": "frozen_strategy_outcome_inventory"}
    inventory_rows = sorted(({"record_id": row["record_id"],
        "record_digest": row["record_digest"]} for row in records),
        key=lambda row: row["record_id"])
    history_profiles = ([task_profile_digest]
        if history_profile_scope is None else history_profile_scope)
    inventory_bindings = {
        "history_inventory_digest": _digest(inventory_rows),
        "history_record_count": len(records),
        "task_profile_digest": task_profile_digest,
        "history_task_profile_digests": history_profiles,
        "procedure_archive_digest": procedure_archive_digest,
        "history_procedure_archive_digests": [procedure_archive_digest],
        "strategy_revision_digests": dict(strategy_revision_digests),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }

    def verify_inventory(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        if (dict(evidence_ref) != inventory_ref
                or dict(expected_bindings) != inventory_bindings):
            return {}
        return {"evidence_id": inventory_ref["evidence_id"],
            "evidence_digest": inventory_ref["evidence_digest"],
            "verified": True, "bindings": dict(inventory_bindings)}

    def verify_outcome(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        for verifier in outcome_verifiers:
            proof = verifier(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings)
            if isinstance(proof, Mapping) and proof.get("verified") is True:
                return dict(proof)
        return {}

    selection = select_experiment_acquisition_strategy(
        strategy_revision_digests=strategy_revision_digests,
        default_strategy_id=DEFAULT_STRATEGY_ORDER[0],
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=records,
        history_inventory_evidence_ref=inventory_ref,
        history_inventory_verifier=verify_inventory,
        outcome_evidence_verifier=verify_outcome,
        history_task_profile_digests=history_profile_scope,
        history_procedure_archive_digests=[procedure_archive_digest],
        allow_same_profile_history=(history_profile_scope is not None
            and task_profile_digest in history_profile_scope),
        minimum_observations_per_strategy=2)
    counts = selection.get("strategy_observation_counts")
    if (selection.get("fallback_reason") is not None
            or not isinstance(counts, Mapping)
            or set(counts) != set(DEFAULT_STRATEGY_ORDER)
            or any(counts.get(strategy) < 2
                for strategy in DEFAULT_STRATEGY_ORDER)):
        raise CycleOraclePacketError(
            "cycle_oracle_cumulative_history_insufficient_matching_outcomes")
    return selection


def _key_identity(*, key_path: Path) -> tuple[Any, bytes, str]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )

    _check_regular_file(path=key_path, owner=ORACLE, group=SEALED_GROUP,
        mode=0o600)
    try:
        key = serialization.load_pem_private_key(key_path.read_bytes(),
            password=None)
    except (OSError, ValueError, TypeError) as exc:
        raise CycleOraclePacketError("cycle_oracle_signing_key_invalid") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise CycleOraclePacketError("cycle_oracle_signing_key_invalid")
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    return key, public, key_id


def _verify_binary_cumulative_generation_result(*,
        generation_result: Mapping[str, Any], expected_generation_index: int,
        expected_source_close_digest: str, bundle: Mapping[str, Any],
        signing_key_id: str, public_key: bytes,
        expected_prior_close_digests: Sequence[str] = ()
        ) -> tuple[list[dict[str, Any]], Any, str]:
    """Reverify one prior cumulative generation and its signed outcomes."""
    from work.binary_policy_history_baseline_scorer import ARMS

    result_fields = {"schema_version", "action", "freeze_digest",
        "generation_index", "runner_packet_digests_by_arm",
        "acquisition_receipt_digests_by_arm", "close_packet",
        "selector_replay_by_arm", "target_outcome_records_by_arm",
        "selector_replay_attestation", "selector_history_validated",
        "complete_process_costs_validated", "answer_values_revealed",
        "authority", "packet_digest"}
    freeze = bundle.get("freeze") if isinstance(bundle, Mapping) else None
    if (not isinstance(generation_result, Mapping)
            or set(generation_result) != result_fields
            or generation_result.get("schema_version") not in {
                "sentientos.binary_policy_history_baseline_generation_result:v2",
                "sentientos.binary_policy_history_baseline_generation_result:v3"}
            or generation_result.get("action") != "binary_generation_close"
            or generation_result.get("freeze_digest")
                != (freeze.get("freeze_digest")
                    if isinstance(freeze, Mapping) else None)
            or generation_result.get("generation_index")
                != expected_generation_index
            or generation_result.get("selector_history_validated") is not True
            or generation_result.get("complete_process_costs_validated") is not False
            or generation_result.get("answer_values_revealed") is not False
            or generation_result.get("authority") is not False
            or generation_result.get("packet_digest") != _digest({
                key: value for key, value in generation_result.items()
                if key != "packet_digest"})):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_result_invalid")
    close_packet = generation_result["close_packet"]
    close_receipt = (close_packet.get("close_receipt")
        if isinstance(close_packet, Mapping) else None)
    if not isinstance(freeze, Mapping):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_close_invalid")
    if (not isinstance(close_receipt, Mapping)
            or close_receipt.get("generation_index") != expected_generation_index
            or close_receipt.get("cohort_digest")
                != freeze.get("target_cohort_digest")
            or close_receipt.get("protocol_digest")
                != freeze.get("protocol_digest")
            or close_receipt.get("scorer_software_digest")
                != freeze.get("scorer_software_digest")
            or close_receipt.get("signing_key_id") != signing_key_id):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_close_invalid")
    replay_by_arm = generation_result["selector_replay_by_arm"]
    outcomes_by_arm = generation_result["target_outcome_records_by_arm"]
    if (not isinstance(replay_by_arm, Mapping)
            or set(replay_by_arm) != set(ARMS)
            or not isinstance(outcomes_by_arm, Mapping)
            or set(outcomes_by_arm) != set(ARMS)):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_roster_invalid")
    replayed_cumulative = replay_by_arm.get("cumulative-relevant")
    cumulative_records = outcomes_by_arm.get("cumulative-relevant")
    task_digests_by_arm = (close_receipt.get("task_digests_by_arm")
        if isinstance(close_receipt, Mapping) else None)
    task_digests = (task_digests_by_arm.get("cumulative-relevant")
        if isinstance(task_digests_by_arm, Mapping) else None)
    if (not isinstance(replayed_cumulative, Mapping)
            or not isinstance(cumulative_records, Mapping)
            or not isinstance(task_digests, list)
            or set(replayed_cumulative) != set(task_digests)
            or set(cumulative_records) != set(task_digests)
            or any(not isinstance(row, Mapping)
                or row.get("history_condition") != "cumulative-relevant"
                or row.get("source_close_digest")
                    != expected_source_close_digest
                or (row.get("prior_generation_close_digests", [])
                    != list(expected_prior_close_digests))
                for row in replayed_cumulative.values())):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_scope_invalid")
    try:
        verify_binary_generation_selector_replay_attestation(
            attestation=generation_result["selector_replay_attestation"],
            selector_replay_by_arm=replay_by_arm,
            target_outcome_records_by_arm=outcomes_by_arm,
            close_packet=close_packet,
            freeze_digest=freeze["freeze_digest"],
            generation_index=expected_generation_index,
            signing_key_id=signing_key_id, public_key=public_key)
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_attestation_invalid"
            ) from exc
    records = [dict(cumulative_records[task_digest])
        for task_digest in task_digests]
    records_by_id = {record.get("record_id"): record for record in records}
    if len(records_by_id) != len(records):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_duplicate_record")

    def verify_prior_outcome(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        record = records_by_id.get(evidence_ref.get("evidence_id"))
        if (record is None or dict(evidence_ref) != record.get("evidence_ref")):
            return {}
        binding_fields = ("record_id", "strategy_id",
            "strategy_revision_digest", "source_task_digest",
            "task_profile_digest", "procedure_archive_digest",
            "termination_status", "pair_evaluations",
            "candidate_example_evaluations", "feedback_label_count",
            "selection_work_units", "elapsed_ns", "peak_memory_bytes",
            "candidate_selection_digest", "qualified_procedure_digest")
        bindings = {field: record[field] for field in binding_fields
            if field in record}
        if dict(expected_bindings) != bindings:
            return {}
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": bindings}

    return records, verify_prior_outcome, close_receipt["close_digest"]


def _build_binary_history_selection(*, history_condition: str,
        task: Mapping[str, Any], candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        source_close_result: Mapping[str, Any], bundle: Mapping[str, Any],
        signing_key_id: str, public_key: bytes,
        prior_generation_results: Sequence[Mapping[str, Any]] = (),
        generation_index: int = 0
        ) -> tuple[dict[str, Any], dict[str, Any], Any, Any, str, list[str]]:
    """Rebuild target history from signed source and prior generation closes.

    Source and target families have the same query profile but distinct
    candidate archives. Static history explicitly admits the source archive
    digests. The irrelevant arm scans only source records while admitting the
    current target archive. Cumulative history adds only contiguous,
    attested outcomes from earlier cumulative-arm generations.
    """
    from work.binary_policy_history_baseline_scorer import (
        BaselineScoreError,
        baseline_query_task_profile_digest,
        build_binary_policy_history_empty_history_selection,
        build_binary_policy_history_source_outcome_records,
        verify_binary_policy_history_source_close,
    )
    from work.binary_policy_history_selection import (
        binary_policy_procedure_archive_digest,
        select_binary_query_policy_from_verified_history,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    if history_condition not in {"static-relevant", "irrelevant-history",
            "cumulative-relevant"}:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_condition_not_ready")
    if (type(generation_index) is not int or generation_index < 0
            or not isinstance(prior_generation_results, Sequence)
            or isinstance(prior_generation_results,
                (str, bytes, bytearray))
            or (history_condition == "cumulative-relevant"
                and len(prior_generation_results) != generation_index)
            or (history_condition != "cumulative-relevant"
                and prior_generation_results)):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_history_prefix_invalid")
    freeze = bundle.get("freeze") if isinstance(bundle, Mapping) else None
    source_roster = bundle.get("source_roster") if isinstance(bundle,
        Mapping) else None
    archive = bundle.get("candidate_archive") if isinstance(bundle, Mapping) else None
    result_fields = {"schema_version", "action", "freeze_digest",
        "runner_packet_digests_by_policy",
        "acquisition_receipt_digests_by_policy", "close_packet",
        "selector_history_validated", "complete_process_costs_validated",
        "answer_values_revealed", "authority", "packet_digest"}
    if (not isinstance(freeze, Mapping)
            or not isinstance(source_close_result, Mapping)
            or set(source_close_result) != result_fields
            or source_close_result.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_source_result:v1"
            or source_close_result.get("action") != "binary_source_close"
            or source_close_result.get("freeze_digest") != freeze.get(
                "freeze_digest")
            or source_close_result.get("selector_history_validated") is not True
            or source_close_result.get("complete_process_costs_validated") is not False
            or source_close_result.get("answer_values_revealed") is not False
            or source_close_result.get("authority") is not False
            or source_close_result.get("packet_digest") != _digest({
                key: value for key, value in source_close_result.items()
                if key != "packet_digest"})
            or not isinstance(source_roster, Mapping)
            or not isinstance(archive, Mapping)
            or not isinstance(archive.get("candidates"), list)):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_source_result_invalid")
    try:
        verify_binary_policy_history_source_close(
            close_packet=source_close_result["close_packet"],
            source_roster=source_roster,
            freeze_digest=freeze["freeze_digest"],
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=signing_key_id, public_key=public_key)
        records, outcome_verifier = (
            build_binary_policy_history_source_outcome_records(
                close_packet=source_close_result["close_packet"],
                source_roster=source_roster, candidate_archive=archive,
                freeze_digest=freeze["freeze_digest"],
                protocol_digest=freeze["protocol_digest"],
                scorer_software_digest=freeze["scorer_software_digest"],
                signing_key_id=signing_key_id, public_key=public_key))
        empty_selection, _, _, _ = (
            build_binary_policy_history_empty_history_selection(
                candidates=candidates,
                acquisition_probe_pool=acquisition_probe_pool, task=task,
                freeze_digest=freeze["freeze_digest"],
                default_strategy_id="maximum_entropy:v1"))
    except (BaselineScoreError, KeyError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_source_close_invalid") from exc

    target_profile = baseline_query_task_profile_digest(task=task)
    target_archive = binary_policy_procedure_archive_digest(candidates)
    source_profiles = {record["task_profile_digest"] for record in records}
    source_archives = sorted({record["procedure_archive_digest"]
        for record in records})
    source_tasks = {record["source_task_digest"] for record in records}
    expected_source_tasks = {boolean_procedure_task_digest(task=source_task)
        for source_task in source_roster.get("tasks", [])}
    expected_record_pairs = {(source_task_digest, strategy_id)
        for source_task_digest in expected_source_tasks
        for strategy_id in empty_selection["strategy_revision_digests"]}
    actual_record_pairs = {(record.get("source_task_digest"),
        record.get("strategy_id")) for record in records}
    if (source_profiles != {target_profile}
            or source_tasks != expected_source_tasks
            or len(records) != len(expected_record_pairs)
            or len({record.get("record_id") for record in records}) != len(records)
            or actual_record_pairs != expected_record_pairs
            or not source_archives
            or target_archive in source_archives):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_source_scope_invalid")
    prior_records: list[dict[str, Any]] = []
    prior_outcome_verifiers: list[Any] = []
    prior_close_digests: list[str] = []
    if history_condition == "cumulative-relevant":
        for prior_index, prior_result in enumerate(prior_generation_results):
            verified_records, verify_prior_outcome, prior_close_digest = (
                _verify_binary_cumulative_generation_result(
                    generation_result=prior_result,
                    expected_generation_index=prior_index,
                    expected_source_close_digest=source_close_result[
                        "close_packet"]["close_receipt"][
                            "source_close_digest"],
                    bundle=bundle, signing_key_id=signing_key_id,
                    public_key=public_key,
                    expected_prior_close_digests=prior_close_digests))
            prior_records.extend(verified_records)
            prior_outcome_verifiers.append(verify_prior_outcome)
            prior_close_digests.append(prior_close_digest)
        prior_task_digests = {record["source_task_digest"]
            for record in prior_records}
        if ((generation_index > 0 and not prior_records)
                or len(prior_task_digests) != len(prior_records)
                or bool(prior_task_digests & source_tasks)
                or len({record.get("record_id") for record in prior_records})
                    != len(prior_records)
                or boolean_procedure_task_digest(task=task)
                    in prior_task_digests
                or any(record["task_profile_digest"] != target_profile
                    for record in prior_records)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_history_scope_invalid")
        prior_archives = {record["procedure_archive_digest"]
            for record in prior_records}
        if target_archive in prior_archives:
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_history_archive_invalid")
        records.extend(prior_records)
        archive_scope = sorted(set(source_archives) | prior_archives)
    elif history_condition == "static-relevant":
        archive_scope = source_archives
    else:
        archive_scope = [target_archive]

    strategy_revisions = empty_selection["strategy_revision_digests"]
    source_close_digest = source_close_result["close_packet"][
        "close_receipt"]["source_close_digest"]
    history_inventory_evidence_digest = (source_close_digest
        if not prior_close_digests else _digest({
            "source_close_digest": source_close_digest,
            "prior_generation_close_digests": prior_close_digests}))
    history_inventory_ref = {
        "evidence_id": "binary-source-close-" +
            source_close_digest[7:31],
        "evidence_digest": history_inventory_evidence_digest,
        "evidence_type": "frozen_strategy_outcome_inventory",
    }
    inventory_rows = sorted(({"record_id": record["record_id"],
        "record_digest": record["record_digest"]} for record in records),
        key=lambda row: row["record_id"])
    inventory_bindings = {
        "history_inventory_digest": _digest(inventory_rows),
        "history_record_count": len(records),
        "task_profile_digest": target_profile,
        "history_task_profile_digests": [target_profile],
        "procedure_archive_digest": target_archive,
        "history_procedure_archive_digests": archive_scope,
        "strategy_revision_digests": strategy_revisions,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }

    def verify_inventory(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        if (dict(evidence_ref) != history_inventory_ref
                or dict(expected_bindings) != inventory_bindings):
            return {}
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True, "bindings": dict(inventory_bindings)}

    def verify_all_outcomes(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        proof = outcome_verifier(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        if isinstance(proof, Mapping) and proof.get("verified") is True:
            return dict(proof)
        for verify_prior in prior_outcome_verifiers:
            proof = verify_prior(evidence_ref=evidence_ref,
                expected_bindings=expected_bindings)
            if isinstance(proof, Mapping) and proof.get("verified") is True:
                return dict(proof)
        return {}

    selection_inputs = {
        "candidates": list(candidates),
        "probe_pool": list(acquisition_probe_pool),
        "task_profile_digest": target_profile,
        "strategy_revision_digests": strategy_revisions,
        "history_records": records,
        "history_task_profile_digests": None,
        "history_procedure_archive_digests": archive_scope,
        "history_inventory_evidence_ref": history_inventory_ref,
        "default_strategy_id": "maximum_entropy:v1",
        "minimum_observations_per_strategy": 2,
    }
    try:
        selection = select_binary_query_policy_from_verified_history(
            **selection_inputs,
            history_inventory_verifier=verify_inventory,
            outcome_evidence_verifier=verify_all_outcomes)
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_selection_invalid") from exc
    if (selection.get("history_records_scanned") != len(records)
            or selection.get("history_selection_record", {}).get(
                "matching_history_record_count") != (
                    len(records) if history_condition in {
                        "static-relevant", "cumulative-relevant"} else 0)
            or boolean_procedure_task_digest(task=task)
                in source_tasks):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_selection_scope_invalid")
    return (selection, selection_inputs, verify_inventory, verify_all_outcomes,
        source_close_digest, prior_close_digests)


def _process_binary_history_policy_selection(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str,
        read_source_close_result: Any = None,
        read_generation_result: Any = None) -> dict[str, Any]:
    """Select a fixed baseline query policy from oracle-owned source history."""
    from work.binary_policy_history_baseline_scorer import (
        GENERATIONS, baseline_query_task_profile_digest,
    )
    from work.binary_policy_history_candidate_library import (
        verify_binary_policy_history_candidate_library,
    )
    from work.binary_policy_history_selection import (
        binary_policy_procedure_archive_digest,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )
    from cryptography.hazmat.primitives import serialization

    if read_source_close_result is None:
        read_source_close_result = _read_binary_source_close_result
    if read_generation_result is None:
        read_generation_result = _read_binary_generation_result
    base_fields = {"schema_version", "action", "freeze_digest", "task_digest",
        "history_condition", "source_close_result_name"}
    cumulative_fields = {"generation_index", "prior_generation_result_names"}
    if (not isinstance(request, Mapping)
            or request.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_oracle_request:v1"
            or request.get("action") != "binary_history_policy_selection"
            or not _valid_digest(request.get("freeze_digest"))
            or not _valid_digest(request.get("task_digest"))
            or request.get("history_condition") not in {
                "static-relevant", "irrelevant-history", "cumulative-relevant"}
            or set(request) != (base_fields | (cumulative_fields
                if request.get("history_condition") == "cumulative-relevant"
                else set()))
            or not isinstance(request.get("source_close_result_name"), str)
            or _NAME.fullmatch(request["source_close_result_name"]) is None
            or not request["source_close_result_name"].endswith(
                ".result.json")):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_selection_request_invalid")
    prior_generation_results: list[Mapping[str, Any]] = []
    if request["history_condition"] == "cumulative-relevant":
        prior_names = request.get("prior_generation_result_names")
        generation_index = request.get("generation_index")
        if (type(generation_index) is not int
                or not 0 <= generation_index < GENERATIONS
                or not isinstance(prior_names, list)
                or len(prior_names) != generation_index
                or any(not isinstance(name, str)
                    or _NAME.fullmatch(name) is None
                    or not name.endswith(".result.json")
                    for name in prior_names)
                or len(set(prior_names)) != len(prior_names)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_history_prefix_invalid")
        try:
            prior_generation_results = [read_generation_result(result_name=name)
                for name in prior_names]
        except (OSError, TypeError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_history_result_unavailable") from exc
    if (not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "target_cohort",
                "source_roster", "candidate_archive"}
            or bundle.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_bundle:v1"):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_bundle_invalid")
    freeze, target, source, archive = (bundle["freeze"],
        bundle["target_cohort"], bundle["source_roster"],
        bundle["candidate_archive"])
    freeze_fields = {"schema_version", "protocol_digest", "signing_key_id",
        "target_cohort_digest", "target_audit_digest", "source_roster_digest",
        "source_audit_digest", "preserved_bundle_overlap_audit_digest",
        "preserved_bundle_overlap_audit", "candidate_archive_digest",
        "candidate_archive_file_digest", "implementation_file_digests",
        "scorer_software_digest", "target_task_count", "source_task_count",
        "answer_values_recorded", "authority", "freeze_digest"}
    if (not isinstance(freeze, Mapping)
            or set(freeze) != freeze_fields
            or freeze.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_freeze:v2"
            or freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("answer_values_recorded") is not False
            or freeze.get("authority") is not False
            or not _valid_binary_history_overlap_audit(
                freeze.get("preserved_bundle_overlap_audit"))
            or freeze.get("preserved_bundle_overlap_audit_digest")
                != freeze["preserved_bundle_overlap_audit"]["audit_digest"]
            or freeze.get("signing_key_id") != signing_key_id
            or freeze.get("implementation_file_digests")
                != current_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_scorer_software_digest()
            or request["freeze_digest"] != _digest({key: value
                for key, value in freeze.items() if key != "freeze_digest"})
            or not isinstance(target, Mapping)
            or not isinstance(source, Mapping)
            or not isinstance(archive, Mapping)
            or not isinstance(target.get("tasks"), list)
            or not isinstance(source.get("tasks"), list)
            or not isinstance(archive.get("candidates"), list)
            or freeze.get("target_cohort_digest") != _digest(target)
            or freeze.get("source_roster_digest") != _digest(source)
            or freeze.get("candidate_archive_file_digest")
                != _bytes_digest(_canonical(archive))
            or freeze.get("candidate_archive_digest")
                != archive.get("archive_digest")
            or freeze.get("target_task_count") != len(target.get("tasks", []))
            or freeze.get("source_task_count") != len(source.get("tasks", []))):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_freeze_invalid")
    try:
        verify_binary_policy_history_candidate_library(cohort=target,
            archive=archive, source_tasks=source.get("tasks"))
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_archive_invalid") from exc
    tasks = [task for task in target.get("tasks", [])
        if boolean_procedure_task_digest(task=task) == request["task_digest"]]
    if len(tasks) != 1:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_task_invalid")
    task = tasks[0]
    candidates = [candidate for candidate in archive["candidates"]
        if candidate.get("task_family_id") == task.get("task_family_id")]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row.get("role") == "acquisition"]
    try:
        source_result = read_source_close_result(
            result_name=request["source_close_result_name"])
        selection, _, _, _, source_close_digest, prior_close_digests = (
            _build_binary_history_selection(
                history_condition=request["history_condition"], task=task,
                candidates=candidates, acquisition_probe_pool=probes,
                source_close_result=source_result, bundle=bundle,
                signing_key_id=signing_key_id,
                prior_generation_results=prior_generation_results,
                generation_index=request.get("generation_index", 0),
                public_key=key.public_key().public_bytes(
                    serialization.Encoding.Raw,
                    serialization.PublicFormat.Raw)))
    except (OSError, TypeError, ValueError) as exc:
        if isinstance(exc, CycleOraclePacketError):
            raise
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_selection_invalid") from exc
    semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_selection_result:v1",
        "action": "binary_history_policy_selection",
        "freeze_digest": request["freeze_digest"],
        "task_digest": request["task_digest"],
        "task_family_id": task["task_family_id"],
        "history_condition": request["history_condition"],
        "task_profile_digest": baseline_query_task_profile_digest(task=task),
        "procedure_archive_digest": binary_policy_procedure_archive_digest(
            candidates),
        "source_close_digest": source_close_digest,
        "prior_generation_close_digests": prior_close_digests,
        "selection_receipt": selection,
        "answer_values_revealed": False,
        "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def _process_binary_history_feedback(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str,
        read_source_close_result: Any = None,
        read_generation_result: Any = None
        ) -> dict[str, Any]:
    """Replay baseline history selection and sign one query feedback bit."""
    from work.binary_policy_history_baseline_scorer import (
        GENERATIONS,
        BaselineScoreError,
        build_binary_policy_history_empty_history_selection,
        create_binary_policy_history_feedback_response,
    )
    from work.binary_policy_history_candidate_library import (
        verify_binary_policy_history_candidate_library,
    )
    from cryptography.hazmat.primitives import serialization

    request_fields = {"schema_version", "action", "freeze_digest",
        "task_digest", "task_family_id", "selected_query_policy_id",
        "policy_selection_receipt_digest", "sequence_index", "query"}
    prior_fields = {"prior_feedback_packets"}
    history_fields = {"history_condition", "source_close_result_name"}
    cumulative_fields = {"generation_index", "prior_generation_result_names"}
    if (not isinstance(request, Mapping)
            or request.get("schema_version")
                != "sentientos.binary_policy_history_baseline_oracle_request:v1"
            or request.get("action") != "binary_history_feedback"
            or not _valid_digest(request.get("freeze_digest"))
            or not _valid_digest(request.get("task_digest"))
            or not isinstance(request.get("task_family_id"), str)
            or type(request.get("sequence_index")) is not int
            or request["sequence_index"] < 0
            or not isinstance(request.get("query"), Mapping)):
        raise CycleOraclePacketError("cycle_oracle_binary_history_request_invalid")
    request_keys = set(request)
    has_history = history_fields <= request_keys
    is_cumulative = (has_history
        and request.get("history_condition") == "cumulative-relevant")
    expected_fields = (request_fields
        | (prior_fields if request.get("sequence_index", 0) > 0 else set())
        | (history_fields if has_history else set()))
    if is_cumulative:
        expected_fields |= cumulative_fields
    invalid_history_fields = request_keys != expected_fields
    invalid_history_values = (has_history and (
        request.get("history_condition") not in {
            "static-relevant", "irrelevant-history", "cumulative-relevant"}
        or not isinstance(request.get("source_close_result_name"), str)
        or _NAME.fullmatch(request["source_close_result_name"]) is None
        or not request["source_close_result_name"].endswith(".result.json")))
    if is_cumulative:
        names = request.get("prior_generation_result_names")
        index = request.get("generation_index")
        invalid_history_values = (invalid_history_values
            or type(index) is not int or not 0 <= index < GENERATIONS
            or not isinstance(names, list) or len(names) != index
            or any(not isinstance(name, str) or _NAME.fullmatch(name) is None
                or not name.endswith(".result.json") for name in names)
            or (isinstance(names, list) and all(isinstance(name, str)
                for name in names) and len(set(names)) != len(names)))
    if invalid_history_fields or invalid_history_values:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_request_invalid")
    prior_packets = request.get("prior_feedback_packets", [])
    if (not isinstance(prior_packets, list)
            or len(prior_packets) != request["sequence_index"]):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_request_invalid")
    if read_source_close_result is None:
        read_source_close_result = _read_binary_source_close_result
    if read_generation_result is None:
        read_generation_result = _read_binary_generation_result
    if (not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "target_cohort",
                "source_roster", "candidate_archive"}
            or bundle.get("schema_version")
                != "sentientos.binary_policy_history_baseline_bundle:v1"):
        raise CycleOraclePacketError("cycle_oracle_binary_history_bundle_invalid")
    freeze = bundle["freeze"]
    freeze_fields = {"schema_version", "protocol_digest", "signing_key_id",
        "target_cohort_digest", "target_audit_digest", "source_roster_digest",
        "source_audit_digest", "preserved_bundle_overlap_audit_digest",
        "preserved_bundle_overlap_audit", "candidate_archive_digest",
        "candidate_archive_file_digest", "implementation_file_digests",
        "scorer_software_digest", "target_task_count", "source_task_count",
        "answer_values_recorded", "authority", "freeze_digest"}
    target = bundle["target_cohort"]
    source = bundle["source_roster"]
    archive = bundle["candidate_archive"]
    if (not isinstance(freeze, Mapping) or set(freeze) != freeze_fields
            or freeze.get("schema_version")
                != "sentientos.binary_policy_history_baseline_freeze:v2"
            or freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("answer_values_recorded") is not False
            or freeze.get("authority") is not False
            or not _valid_binary_history_overlap_audit(
                freeze.get("preserved_bundle_overlap_audit"))
            or freeze.get("preserved_bundle_overlap_audit_digest")
                != freeze["preserved_bundle_overlap_audit"]["audit_digest"]
            or freeze.get("signing_key_id") != signing_key_id
            or not isinstance(target, Mapping) or not isinstance(source, Mapping)
            or not isinstance(archive, Mapping)
            or not isinstance(target.get("tasks"), list)
            or not isinstance(source.get("tasks"), list)
            or not isinstance(archive.get("candidates"), list)
            or freeze.get("target_cohort_digest") != _digest(target)
            or freeze.get("source_roster_digest") != _digest(source)
            or freeze.get("candidate_archive_file_digest")
                != _bytes_digest(_canonical(archive))
            or freeze.get("candidate_archive_digest")
                != archive.get("archive_digest")
            or freeze.get("target_task_count") != len(target.get("tasks", []))
            or freeze.get("source_task_count") != len(source.get("tasks", []))
            or freeze.get("implementation_file_digests")
                != current_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_scorer_software_digest()
            or request["freeze_digest"] != _digest({key: value
                for key, value in freeze.items() if key != "freeze_digest"})):
        raise CycleOraclePacketError("cycle_oracle_binary_history_freeze_invalid")
    try:
        verify_binary_policy_history_candidate_library(cohort=target,
            archive=archive, source_tasks=source["tasks"])
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_archive_invalid") from exc
    task_rows = [*target["tasks"], *source["tasks"]]
    task_digest = request["task_digest"]
    matching_tasks = [task for task in task_rows
        if boolean_procedure_task_digest(task=task) == task_digest]
    if len(matching_tasks) != 1:
        raise CycleOraclePacketError("cycle_oracle_binary_history_task_invalid")
    task = matching_tasks[0]
    if (task.get("task_family_id") != request["task_family_id"]
            or request.get("selected_query_policy_id") not in {
                "maximum_entropy:v1", "first_discriminating_split:v1"}):
        raise CycleOraclePacketError("cycle_oracle_binary_history_task_invalid")
    candidates = [candidate for candidate in archive["candidates"]
        if candidate.get("task_family_id") == task["task_family_id"]]
    acquisition_probe_pool = [{"probe_id": row["probe_id"],
        "input": row["input"]} for row in task["probe_rows"]
        if row.get("role") == "acquisition"]
    if not candidates or not acquisition_probe_pool:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_task_scope_invalid")
    try:
        source_close_digest = None
        prior_close_digests: list[str] = []
        if has_history:
            source_result = read_source_close_result(
                result_name=request["source_close_result_name"])
            (selection, selection_inputs, inventory_verifier,
                outcome_verifier, source_close_digest,
                prior_close_digests) = (
                    _build_binary_history_selection(
                        history_condition=request["history_condition"],
                        task=task, candidates=candidates,
                        acquisition_probe_pool=acquisition_probe_pool,
                        source_close_result=source_result, bundle=bundle,
                        signing_key_id=signing_key_id,
                        prior_generation_results=([
                            read_generation_result(result_name=name)
                            for name in request["prior_generation_result_names"]]
                            if is_cumulative else []),
                        generation_index=(request["generation_index"]
                            if is_cumulative else 0),
                        public_key=key.public_key().public_bytes(
                            serialization.Encoding.Raw,
                            serialization.PublicFormat.Raw)))
        else:
            selection, selection_inputs, inventory_verifier, outcome_verifier = (
                build_binary_policy_history_empty_history_selection(
                    candidates=candidates,
                    acquisition_probe_pool=acquisition_probe_pool, task=task,
                    freeze_digest=request["freeze_digest"],
                    default_strategy_id=request[
                        "selected_query_policy_id"]))
        if selection.get("selection_receipt_digest") != request[
                "policy_selection_receipt_digest"] or selection.get(
                "selected_strategy_id") != request["selected_query_policy_id"]:
            raise BaselineScoreError("baseline_feedback_selection_replay_mismatch")
        expected_history_condition = (request["history_condition"]
            if has_history else "no-history")
        verified_prior_feedback = []
        outer_fields = {"schema_version", "action", "freeze_digest",
            "task_digest", "task_family_id", "selected_query_policy_id",
            "policy_selection_receipt_digest", "sequence_index",
            "history_condition", "source_close_digest",
            "prior_generation_close_digests", "feedback_packet",
            "target_output_value_accessed", "authority", "packet_digest"}
        for prior_index, prior_result in enumerate(prior_packets):
            if (not isinstance(prior_result, Mapping)
                    or set(prior_result) != outer_fields
                    or prior_result.get("schema_version") !=
                        "sentientos.binary_policy_history_baseline_feedback_result:v1"
                    or prior_result.get("action") != "binary_history_feedback"
                    or prior_result.get("freeze_digest") != request["freeze_digest"]
                    or prior_result.get("task_digest") != task_digest
                    or prior_result.get("task_family_id") != task["task_family_id"]
                    or prior_result.get("selected_query_policy_id") !=
                        request["selected_query_policy_id"]
                    or prior_result.get("policy_selection_receipt_digest") !=
                        request["policy_selection_receipt_digest"]
                    or prior_result.get("sequence_index") != prior_index
                    or prior_result.get("history_condition") !=
                        expected_history_condition
                    or prior_result.get("source_close_digest") != source_close_digest
                    or prior_result.get("prior_generation_close_digests") !=
                        prior_close_digests
                    or prior_result.get("target_output_value_accessed") is not False
                    or prior_result.get("authority") is not False
                    or not isinstance(prior_result.get("feedback_packet"), Mapping)
                    or prior_result.get("packet_digest") != _digest({
                        key: value for key, value in prior_result.items()
                        if key != "packet_digest"})):
                raise BaselineScoreError(
                    "baseline_feedback_prior_packet_invalid")
            verified_prior_feedback.append(prior_result["feedback_packet"])
        feedback = create_binary_policy_history_feedback_response(
            task=task, task_digest=task_digest,
            task_family_id=task["task_family_id"], candidates=candidates,
            acquisition_probe_pool=acquisition_probe_pool,
            query=request["query"],
            selected_query_policy_id=request["selected_query_policy_id"],
            policy_selection_receipt_digest=request[
                "policy_selection_receipt_digest"],
            sequence_index=request["sequence_index"],
            selection_receipt=selection, selection_inputs=selection_inputs,
            history_inventory_verifier=inventory_verifier,
            outcome_evidence_verifier=outcome_verifier,
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=signing_key_id, signer=key.sign,
            prior_feedback_packets=verified_prior_feedback,
            public_key=key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw))
    except (BaselineScoreError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_feedback_invalid") from exc
    semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_feedback_result:v1",
        "action": "binary_history_feedback",
        "freeze_digest": request["freeze_digest"],
        "task_digest": task_digest,
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": request["selected_query_policy_id"],
        "policy_selection_receipt_digest": request[
            "policy_selection_receipt_digest"],
        "sequence_index": request["sequence_index"],
        "history_condition": (request["history_condition"]
            if has_history else "no-history"),
        "source_close_digest": source_close_digest,
        "prior_generation_close_digests": (prior_close_digests
            if has_history else []),
        "feedback_packet": feedback,
        "target_output_value_accessed": False,
        "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def _contains_raw_answer(value: Any) -> bool:
    """Reject answer-bearing values from every runner packet subtree."""
    if isinstance(value, Mapping):
        return any(field in {"target_output", "raw_target_output",
                "target_answer", "heldout_answer", "heldout_answers"}
            or _contains_raw_answer(item) for field, item in value.items())
    if isinstance(value, list):
        return any(_contains_raw_answer(item) for item in value)
    return False


def _process_binary_source_close(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str,
        read_response: Any = None) -> dict[str, Any]:
    """Close paired, fixed-policy source acquisitions into a signed score."""
    from sentientos.experimental_binary_feedback_acquisition import (
        QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY)
    from work.binary_policy_history_baseline_scorer import (
        BaselineScoreError, close_binary_policy_history_source_roster)
    from work.binary_policy_history_candidate_library import (
        verify_binary_policy_history_candidate_library)
    from work.binary_policy_history_selection import (
        binary_policy_procedure_archive_digest)
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest)

    if read_response is None:
        read_response = _read_runner_response
    policies = (QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)
    request_fields = {"schema_version", "action", "freeze_digest",
        "response_names_by_policy"}
    if (not isinstance(request, Mapping) or set(request) != request_fields
            or request.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_oracle_request:v1"
            or request.get("action") != "binary_source_close"
            or not _valid_digest(request.get("freeze_digest"))
            or not isinstance(request.get("response_names_by_policy"), Mapping)
            or set(request["response_names_by_policy"]) != set(policies)):
        raise CycleOraclePacketError("cycle_oracle_binary_source_request_invalid")
    if (not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "target_cohort",
                "source_roster", "candidate_archive"}
            or bundle.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_bundle:v1"):
        raise CycleOraclePacketError("cycle_oracle_binary_source_bundle_invalid")
    freeze, target, source, archive = (bundle["freeze"],
        bundle["target_cohort"], bundle["source_roster"],
        bundle["candidate_archive"])
    freeze_fields = {"schema_version", "protocol_digest", "signing_key_id",
        "target_cohort_digest", "target_audit_digest", "source_roster_digest",
        "source_audit_digest", "preserved_bundle_overlap_audit_digest",
        "preserved_bundle_overlap_audit", "candidate_archive_digest",
        "candidate_archive_file_digest", "implementation_file_digests",
        "scorer_software_digest", "target_task_count", "source_task_count",
        "answer_values_recorded", "authority", "freeze_digest"}
    if (not isinstance(freeze, Mapping) or set(freeze) != freeze_fields
            or freeze.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_freeze:v2"
            or freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("signing_key_id") != signing_key_id
            or freeze.get("answer_values_recorded") is not False
            or freeze.get("authority") is not False
            or not _valid_binary_history_overlap_audit(
                freeze.get("preserved_bundle_overlap_audit"))
            or freeze.get("preserved_bundle_overlap_audit_digest")
                != freeze["preserved_bundle_overlap_audit"]["audit_digest"]
            or not isinstance(target, Mapping)
            or not isinstance(source, Mapping)
            or not isinstance(archive, Mapping)
            or not isinstance(target.get("tasks"), list)
            or not isinstance(source.get("tasks"), list)
            or not isinstance(archive.get("candidates"), list)
            or freeze.get("target_cohort_digest") != _digest(target)
            or freeze.get("source_roster_digest") != _digest(source)
            or freeze.get("candidate_archive_file_digest")
                != _bytes_digest(_canonical(archive))
            or freeze.get("candidate_archive_digest")
                != archive.get("archive_digest")
            or freeze.get("target_task_count") != len(target["tasks"])
            or freeze.get("source_task_count") != len(source["tasks"])
            or freeze.get("implementation_file_digests")
                != current_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_scorer_software_digest()
            or request["freeze_digest"] != _digest({key: value
                for key, value in freeze.items() if key != "freeze_digest"})):
        raise CycleOraclePacketError("cycle_oracle_binary_source_freeze_invalid")
    try:
        verify_binary_policy_history_candidate_library(cohort=target,
            archive=archive, source_tasks=source["tasks"])
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_source_archive_invalid") from exc

    tasks = source["tasks"]
    task_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks}
    if len(tasks) != 14 or len(task_by_digest) != 14:
        raise CycleOraclePacketError("cycle_oracle_binary_source_roster_invalid")
    names_by_policy = request["response_names_by_policy"]
    if any(not isinstance(names_by_policy[policy], Mapping)
            or set(names_by_policy[policy]) != set(task_by_digest)
            or any(not isinstance(name, str)
                or _RESPONSE_NAME.fullmatch(name) is None
                for name in names_by_policy[policy].values())
            for policy in policies):
        raise CycleOraclePacketError("cycle_oracle_binary_source_roster_invalid")

    responses = {policy: {} for policy in policies}
    selections = {policy: {} for policy in policies}
    acquisition_receipts = {policy: {} for policy in policies}
    packet_digests = {policy: {} for policy in policies}
    acquisition_digests = {policy: {} for policy in policies}
    for policy in policies:
        for task_digest, task in task_by_digest.items():
            try:
                packet = read_response(arm_condition="no-history",
                    response_name=names_by_policy[policy][task_digest])
            except (OSError, TypeError, ValueError) as exc:
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_source_response_unavailable") from exc
            receipt = packet.get("acquisition_receipt") if isinstance(
                packet, Mapping) else None
            response = packet.get("response") if isinstance(
                packet, Mapping) else None
            session = packet.get("session") if isinstance(
                packet, Mapping) else None
            task_candidates = [candidate for candidate in archive["candidates"]
                if candidate.get("task_family_id") == task["task_family_id"]]
            expected_archive = binary_policy_procedure_archive_digest(
                task_candidates)
            receipt_fields = {"schema_version", "task_digest", "task_family_id",
                "procedure_archive_digest", "policy_selection_receipt_digest",
                "selected_query_policy_id", "initial_candidate_count",
                "final_candidate_count", "feedback_label_count",
                "query_selection_program_probe_evaluations",
                "feedback_filter_program_evaluations", "remaining_probe_count",
                "feedback_records", "response_digest", "candidate_program_digest",
                "qualification_performed", "heldout_answers_accessed",
                "target_output_values_accessed", "persistent_write_performed",
                "authority", "acquisition_digest"}
            session_fields = {"schema_version", "task_digest", "task_family_id",
                "procedure_archive_digest", "policy_selection_receipt_digest",
                "selected_query_policy_id", "initial_candidate_count",
                "current_candidates", "remaining_probe_pool", "feedback_records",
                "seen_evidence_ids", "query_selection_program_probe_evaluations",
                "feedback_filter_program_evaluations", "feedback_label_limit",
                "status", "pending_query", "response", "session_digest"}
            response_valid = (isinstance(response, Mapping)
                and set(response) == {"schema_version", "task_digest", "status",
                    "candidate_program"}
                and response.get("schema_version") == PROGRAM_RESPONSE_SCHEMA
                and response.get("task_digest") == task_digest
                and response.get("status") in {"candidate", "abstained"})
            packet_semantic = ({field: value for field, value in packet.items()
                if field != "packet_digest"} if isinstance(packet, Mapping) else {})
            if (not isinstance(packet, Mapping)
                    or set(packet) != {"schema_version", "action", "arm_condition",
                        "task_digest", "protocol_digest", "scorer_software_digest",
                        "signing_key_id", "policy_selection_receipt_digest", "status",
                        "session", "feedback_request", "response",
                        "acquisition_receipt", "target_output_value_accessed",
                        "authority", "packet_digest"}
                    or packet.get("schema_version") !=
                        "sentientos.binary_policy_history_runner_output:v1"
                    or packet.get("action") not in {"begin", "advance"}
                    or packet.get("arm_condition") != "no-history"
                    or packet.get("task_digest") != task_digest
                    or packet.get("protocol_digest") != freeze["protocol_digest"]
                    or packet.get("scorer_software_digest")
                        != freeze["scorer_software_digest"]
                    or packet.get("signing_key_id") != signing_key_id
                    or not response_valid
                    or packet.get("status") != response.get("status")
                    or packet.get("feedback_request") is not None
                    or packet.get("target_output_value_accessed") is not False
                    or packet.get("authority") is not False
                    or _contains_raw_answer(packet)
                    or packet.get("packet_digest") != _digest(packet_semantic)
                    or not isinstance(session, Mapping)
                    or set(session) != session_fields
                    or session.get("schema_version") !=
                        "sentientos.binary_policy_history_task_acquisition_session:v1"
                    or session.get("task_digest") != task_digest
                    or session.get("task_family_id") != task["task_family_id"]
                    or session.get("procedure_archive_digest") != expected_archive
                    or session.get("selected_query_policy_id") != policy
                    or session.get("policy_selection_receipt_digest")
                        != packet.get("policy_selection_receipt_digest")
                    or session.get("status") != response.get("status")
                    or session.get("response") != dict(response)
                    or session.get("pending_query") is not None
                    or session.get("session_digest") != _digest({
                        field: value for field, value in session.items()
                        if field != "session_digest"})
                    or not isinstance(receipt, Mapping)
                    or set(receipt) != receipt_fields
                    or receipt.get("schema_version") !=
                        "sentientos.binary_policy_history_task_acquisition:v1"
                    or receipt.get("task_digest") != task_digest
                    or receipt.get("task_family_id") != task["task_family_id"]
                    or receipt.get("procedure_archive_digest") != expected_archive
                    or receipt.get("selected_query_policy_id") != policy
                    or receipt.get("policy_selection_receipt_digest")
                        != packet.get("policy_selection_receipt_digest")
                    or receipt.get("initial_candidate_count")
                        != len(task_candidates)
                    or receipt.get("final_candidate_count")
                        != len(session.get("current_candidates", []))
                    or receipt.get("feedback_records")
                        != session.get("feedback_records")
                    or receipt.get("feedback_label_count")
                        != len(session.get("feedback_records", []))
                    or receipt.get("response_digest") != _digest(dict(response))
                    or receipt.get("candidate_program_digest") != (
                        _digest(response["candidate_program"])
                        if response["candidate_program"] is not None else None)
                    or receipt.get("qualification_performed") is not False
                    or receipt.get("heldout_answers_accessed") is not False
                    or receipt.get("target_output_values_accessed") is not False
                    or receipt.get("persistent_write_performed") is not False
                    or receipt.get("authority") is not False
                    or receipt.get("acquisition_digest") != _digest({
                        field: value for field, value in receipt.items()
                        if field != "acquisition_digest"})):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_source_runner_packet_invalid")
            responses[policy][task_digest] = dict(response)
            selections[policy][task_digest] = packet[
                "policy_selection_receipt_digest"]
            acquisition_receipts[policy][task_digest] = dict(receipt)
            packet_digests[policy][task_digest] = packet["packet_digest"]
            acquisition_digests[policy][task_digest] = receipt[
                "acquisition_digest"]

    try:
        close_packet = close_binary_policy_history_source_roster(
            source_roster=source, candidate_archive=archive,
            freeze_digest=request["freeze_digest"],
            program_responses_by_policy=responses,
            selection_receipt_digests_by_policy=selections,
            acquisition_receipts_by_policy=acquisition_receipts,
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=signing_key_id, signer=key.sign)
    except (BaselineScoreError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_source_close_invalid") from exc
    semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_source_result:v1",
        "action": "binary_source_close",
        "freeze_digest": request["freeze_digest"],
        "runner_packet_digests_by_policy": packet_digests,
        "acquisition_receipt_digests_by_policy": acquisition_digests,
        "close_packet": close_packet,
        "selector_history_validated": True,
        "complete_process_costs_validated": False,
        "answer_values_revealed": False,
        "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def _build_binary_generation_outcome_records(*, close_packet: Mapping[str, Any],
        target_cohort: Mapping[str, Any], generation_index: int,
        runner_packets_by_arm: Mapping[str, Mapping[str, Mapping[str, Any]]],
        selector_replay_by_arm: Mapping[str, Mapping[str, Mapping[str, Any]]]
        ) -> dict[str, dict[str, dict[str, Any]]]:
    """Build answer-free, selected-strategy outcomes from a closed generation."""
    from work.acquisition_strategy_history_ablation import (
        build_acquisition_strategy_outcome_record,
    )
    from work.binary_policy_history_baseline_scorer import (
        ARMS, TASKS_PER_GENERATION, baseline_query_task_profile_digest,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    receipt = (close_packet.get("close_receipt")
        if isinstance(close_packet, Mapping) else None)
    scores = (close_packet.get("score_packets_by_arm")
        if isinstance(close_packet, Mapping) else None)
    start = generation_index * TASKS_PER_GENERATION
    tasks = target_cohort.get("tasks", [])[start:start + TASKS_PER_GENERATION]
    tasks_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks}
    if (not isinstance(receipt, Mapping) or not isinstance(scores, Mapping)
            or set(runner_packets_by_arm) != set(ARMS)
            or set(selector_replay_by_arm) != set(ARMS)
            or len(tasks_by_digest) != TASKS_PER_GENERATION):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_outcome_roster_invalid")
    records_by_arm: dict[str, dict[str, dict[str, Any]]] = {}
    for arm in ARMS:
        if (set(runner_packets_by_arm[arm]) != set(tasks_by_digest)
                or set(selector_replay_by_arm[arm]) != set(tasks_by_digest)
                or not isinstance(scores.get(arm), Mapping)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_outcome_roster_invalid")
        records_by_arm[arm] = {}
        evidence_bindings: dict[str, dict[str, Any]] = {}
        close_digest = receipt.get("close_digest")
        for task_digest, task in tasks_by_digest.items():
            packet = runner_packets_by_arm[arm][task_digest]
            selection = selector_replay_by_arm[arm][task_digest]
            acquisition = packet.get("acquisition_receipt")
            score_packet = scores[arm].get(task_digest)
            if (not isinstance(acquisition, Mapping)
                    or not isinstance(score_packet, Mapping)
                    or selection.get("selection_receipt_digest")
                        != packet.get("policy_selection_receipt_digest")
                    or selection.get("selected_query_policy_id")
                        != acquisition.get("selected_query_policy_id")
                    or receipt.get("policy_selection_receipt_digests_by_arm", {})
                        .get(arm, {}).get(task_digest)
                        != selection.get("selection_receipt_digest")
                    or receipt.get("selected_query_policy_ids_by_arm", {})
                        .get(arm, {}).get(task_digest)
                        != selection.get("selected_query_policy_id")
                    or receipt.get("acquisition_receipt_digests_by_arm", {})
                        .get(arm, {}).get(task_digest)
                        != acquisition.get("acquisition_digest")):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_outcome_binding_invalid")
            score = score_packet.get("score")
            qualified = score_packet.get("candidate_qualified") is True
            if (qualified and not isinstance(score, Mapping)):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_outcome_score_invalid")
            response = packet.get("response")
            termination_status = ("qualified" if qualified else
                "abstained" if isinstance(response, Mapping)
                    and response.get("status") == "abstained" else "failed")
            strategy_id = selection["selected_query_policy_id"]
            record_id = (f"binary-g{generation_index}-{arm}-"
                f"{task_digest[7:]}" )
            evidence_ref = {"evidence_id": record_id,
                "evidence_digest": close_digest,
                "evidence_type": "independently_scored_strategy_outcome"}
            bindings = {
                "record_id": record_id,
                "strategy_id": strategy_id,
                "strategy_revision_digest": selection[
                    "selected_strategy_revision_digest"],
                "source_task_digest": task_digest,
                "task_profile_digest": baseline_query_task_profile_digest(
                    task=task),
                "procedure_archive_digest": selection[
                    "procedure_archive_digest"],
                "termination_status": termination_status,
                "pair_evaluations": 0,
                "candidate_example_evaluations": (
                    acquisition["query_selection_program_probe_evaluations"]
                    + acquisition["feedback_filter_program_evaluations"]),
                "feedback_label_count": acquisition["feedback_label_count"],
                "selection_work_units": selection["selection_work_units"],
                "elapsed_ns": None,
                "peak_memory_bytes": None,
                "candidate_selection_digest": selection[
                    "selection_receipt_digest"],
                "qualified_procedure_digest": (score.get(
                    "candidate_program_digest") if qualified else None),
            }
            evidence_bindings[record_id] = bindings

            def verify_outcome(*, evidence_ref: Mapping[str, Any],
                    expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
                expected = evidence_bindings.get(str(
                    expected_bindings.get("record_id")))
                if (expected is None or dict(expected_bindings) != expected
                        or dict(evidence_ref) != evidence_ref_base | {
                            "evidence_type":
                                "independently_scored_strategy_outcome"}):
                    return {}
                return {"evidence_id": evidence_ref["evidence_id"],
                    "evidence_digest": evidence_ref["evidence_digest"],
                    "verified": True, "bindings": dict(expected)}

            evidence_ref_base = {"evidence_id": record_id,
                "evidence_digest": close_digest}
            try:
                record = build_acquisition_strategy_outcome_record(
                    **bindings, evidence_ref=evidence_ref,
                    evidence_verifier=verify_outcome)
            except (TypeError, ValueError) as exc:
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_outcome_record_invalid"
                    ) from exc
            records_by_arm[arm][task_digest] = record
    return records_by_arm


def _process_binary_generation_close(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str,
        read_response: Any = None, read_source_close_result: Any = None,
        read_generation_result: Any = None
        ) -> dict[str, Any]:
    """Close one frozen four-arm generation from sealed runner packets.

    This adapter validates packet provenance and delegates qualification and
    held-out scoring to the baseline scorer. It replays no-history and
    source-history policy selection before signing a separate replay
    attestation. Cumulative generations admit only contiguous, recursively
    verified prior outcome inventories. Complete lifecycle-cost receipts
    remain outside this close.
    """
    from work.binary_policy_history_baseline_scorer import (
        ARMS, GENERATIONS, TASKS_PER_GENERATION, BaselineScoreError,
        close_baseline_generation)
    from work.binary_policy_history_candidate_library import (
        verify_binary_policy_history_candidate_library)
    from work.binary_policy_history_selection import (
        binary_policy_procedure_archive_digest)
    from cryptography.hazmat.primitives import serialization

    if read_response is None:
        read_response = _read_runner_response
    if read_source_close_result is None:
        read_source_close_result = _read_binary_source_close_result
    if read_generation_result is None:
        read_generation_result = _read_binary_generation_result

    def has_raw_answer(value: Any) -> bool:
        if isinstance(value, Mapping):
            return any(field in {"target_output", "raw_target_output",
                    "target_answer", "heldout_answer", "heldout_answers"}
                or has_raw_answer(item) for field, item in value.items())
        if isinstance(value, list):
            return any(has_raw_answer(item) for item in value)
        return False

    fields = {"schema_version", "action", "freeze_digest",
        "generation_index", "response_names_by_arm",
        "selection_contexts_by_arm"}
    if (not isinstance(request, Mapping) or set(request) != fields
            or request.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_generation_close_request:v3"
            or request.get("action") != "binary_generation_close"
            or not _valid_digest(request.get("freeze_digest"))
            or type(request.get("generation_index")) is not int
            or not 0 <= request["generation_index"] < GENERATIONS
            or not isinstance(request.get("response_names_by_arm"), Mapping)
            or set(request["response_names_by_arm"]) != set(ARMS)
            or not isinstance(request.get("selection_contexts_by_arm"), Mapping)
            or set(request["selection_contexts_by_arm"]) != set(ARMS)):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_request_invalid")
    expected_history_condition = {
        "no-history": "no-history",
        "static-relevant": "static-relevant",
        "cumulative-relevant": "cumulative-relevant",
        "irrelevant-history": "irrelevant-history",
    }
    contexts = request["selection_contexts_by_arm"]
    for arm, condition in expected_history_condition.items():
        context = contexts[arm]
        expected_context_fields = ({"history_condition"}
            if condition == "no-history" else {
                "history_condition", "source_close_result_name"})
        if condition == "cumulative-relevant":
            expected_context_fields.add("prior_generation_result_names")
        if (not isinstance(context, Mapping)
                or set(context) != expected_context_fields
                or context.get("history_condition") != condition
                or (condition != "no-history"
                    and (not isinstance(context.get("source_close_result_name"),
                            str)
                        or _NAME.fullmatch(context[
                            "source_close_result_name"]) is None
                        or not context["source_close_result_name"].endswith(
                            ".result.json")))):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_selection_context_invalid")
        if condition == "cumulative-relevant":
            prior_names = context.get("prior_generation_result_names")
            if (not isinstance(prior_names, list)
                    or len(prior_names) != request["generation_index"]
                    or any(not isinstance(name, str)
                        or _NAME.fullmatch(name) is None
                        or not name.endswith(".result.json")
                        for name in prior_names)
                    or len(set(prior_names)) != len(prior_names)):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_history_prefix_invalid")
    if (not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "target_cohort",
                "source_roster", "candidate_archive"}
            or bundle.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_bundle:v1"):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_bundle_invalid")
    freeze, target, source, archive = (bundle["freeze"],
        bundle["target_cohort"], bundle["source_roster"],
        bundle["candidate_archive"])
    freeze_fields = {"schema_version", "protocol_digest", "signing_key_id",
        "target_cohort_digest", "target_audit_digest", "source_roster_digest",
        "source_audit_digest", "preserved_bundle_overlap_audit_digest",
        "preserved_bundle_overlap_audit", "candidate_archive_digest",
        "candidate_archive_file_digest", "implementation_file_digests",
        "scorer_software_digest", "target_task_count", "source_task_count",
        "answer_values_recorded", "authority", "freeze_digest"}
    if (not isinstance(freeze, Mapping) or set(freeze) != freeze_fields
            or freeze.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_freeze:v2"
            or freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("answer_values_recorded") is not False
            or freeze.get("authority") is not False
            or not _valid_binary_history_overlap_audit(
                freeze.get("preserved_bundle_overlap_audit"))
            or freeze.get("preserved_bundle_overlap_audit_digest")
                != freeze["preserved_bundle_overlap_audit"]["audit_digest"]
            or freeze.get("signing_key_id") != signing_key_id
            or not isinstance(target, Mapping) or not isinstance(source, Mapping)
            or not isinstance(archive, Mapping)
            or not isinstance(target.get("tasks"), list)
            or not isinstance(source.get("tasks"), list)
            or not isinstance(archive.get("candidates"), list)
            or freeze.get("target_cohort_digest") != _digest(target)
            or freeze.get("source_roster_digest") != _digest(source)
            or freeze.get("candidate_archive_file_digest")
                != _bytes_digest(_canonical(archive))
            or freeze.get("candidate_archive_digest")
                != archive.get("archive_digest")
            or freeze.get("target_task_count") != len(target["tasks"])
            or freeze.get("source_task_count") != len(source["tasks"])
            or freeze.get("implementation_file_digests")
                != current_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_scorer_software_digest()
            or request["freeze_digest"] != _digest({key: value
                for key, value in freeze.items() if key != "freeze_digest"})):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_freeze_invalid")
    try:
        verify_binary_policy_history_candidate_library(cohort=target,
            archive=archive, source_tasks=source["tasks"])
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_archive_invalid") from exc

    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest)
    start = request["generation_index"] * TASKS_PER_GENERATION
    tasks = target["tasks"][start:start + TASKS_PER_GENERATION]
    task_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks}
    if len(tasks) != TASKS_PER_GENERATION or len(task_by_digest) != len(tasks):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_roster_invalid")

    names_by_arm = request["response_names_by_arm"]
    if any(not isinstance(names_by_arm[arm], Mapping)
            or set(names_by_arm[arm]) != set(task_by_digest)
            or any(not isinstance(name, str)
                or _RESPONSE_NAME.fullmatch(name) is None
                for name in names_by_arm[arm].values()) for arm in ARMS):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_roster_invalid")

    responses: dict[str, dict[str, Mapping[str, Any]]] = {}
    runner_packets: dict[str, dict[str, Mapping[str, Any]]] = {}
    packet_digests: dict[str, dict[str, str]] = {}
    acquisition_receipt_digests: dict[str, dict[str, str]] = {}
    selection_receipt_digests: dict[str, dict[str, str]] = {}
    selected_policy_ids: dict[str, dict[str, str]] = {}
    for arm in ARMS:
        responses[arm] = {}
        runner_packets[arm] = {}
        packet_digests[arm] = {}
        acquisition_receipt_digests[arm] = {}
        selection_receipt_digests[arm] = {}
        selected_policy_ids[arm] = {}
        for task_digest in sorted(task_by_digest):
            try:
                packet = read_response(arm_condition=arm,
                    response_name=names_by_arm[arm][task_digest])
            except (OSError, TypeError, ValueError) as exc:
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_response_unavailable") from exc
            semantic = ({field: value for field, value in packet.items()
                if field != "packet_digest"} if isinstance(packet, Mapping)
                else {})
            receipt = packet.get("acquisition_receipt") if isinstance(
                packet, Mapping) else None
            response = packet.get("response") if isinstance(packet, Mapping) else None
            task = task_by_digest[task_digest]
            task_candidates = [candidate for candidate in archive["candidates"]
                if candidate.get("task_family_id") == task["task_family_id"]]
            expected_archive_digest = binary_policy_procedure_archive_digest(
                task_candidates)
            receipt_fields = {"schema_version", "task_digest", "task_family_id",
                "procedure_archive_digest", "policy_selection_receipt_digest",
                "selected_query_policy_id", "initial_candidate_count",
                "final_candidate_count", "feedback_label_count",
                "query_selection_program_probe_evaluations",
                "feedback_filter_program_evaluations", "remaining_probe_count",
                "feedback_records", "response_digest", "candidate_program_digest",
                "qualification_performed", "heldout_answers_accessed",
                "target_output_values_accessed", "persistent_write_performed",
                "authority", "acquisition_digest"}
            session = packet.get("session") if isinstance(packet, Mapping) else None
            response_fields_valid = (isinstance(response, Mapping)
                and set(response) == {"schema_version", "task_digest", "status",
                    "candidate_program"}
                and response.get("schema_version") == PROGRAM_RESPONSE_SCHEMA
                and response.get("task_digest") == task_digest
                and response.get("status") in {"candidate", "abstained"})
            if (not isinstance(packet, Mapping)
                    or set(packet) != {"schema_version", "action", "arm_condition",
                        "task_digest", "protocol_digest", "scorer_software_digest",
                        "signing_key_id", "policy_selection_receipt_digest", "status",
                        "session", "feedback_request", "response",
                        "acquisition_receipt", "target_output_value_accessed",
                        "authority", "packet_digest"}
                    or packet.get("schema_version") !=
                        "sentientos.binary_policy_history_runner_output:v1"
                    or packet.get("action") not in {"begin", "advance"}
                    or packet.get("arm_condition") != arm
                    or packet.get("task_digest") != task_digest
                    or packet.get("protocol_digest") != freeze["protocol_digest"]
                    or packet.get("scorer_software_digest")
                        != freeze["scorer_software_digest"]
                    or packet.get("signing_key_id") != signing_key_id
                    or packet.get("status") != response.get("status")
                    or packet.get("status") not in {"candidate", "abstained"}
                    or packet.get("feedback_request") is not None
                    or not isinstance(session, Mapping)
                    or not response_fields_valid
                    or not isinstance(receipt, Mapping)
                    or set(receipt) != receipt_fields
                    or packet.get("target_output_value_accessed") is not False
                    or packet.get("authority") is not False
                    or has_raw_answer(packet)
                    or packet.get("packet_digest") != _digest(semantic)
                    or not _valid_digest(packet.get(
                        "policy_selection_receipt_digest"))
                    or session.get("schema_version") !=
                        "sentientos.binary_policy_history_task_acquisition_session:v1"
                    or session.get("task_digest") != task_digest
                    or session.get("task_family_id") != task["task_family_id"]
                    or session.get("procedure_archive_digest")
                        != expected_archive_digest
                    or session.get("initial_candidate_count")
                        != len(task_candidates)
                    or session.get("policy_selection_receipt_digest")
                        != packet.get("policy_selection_receipt_digest")
                    or not isinstance(session.get("current_candidates"), list)
                    or not isinstance(session.get("feedback_records"), list)
                    or not isinstance(session.get("remaining_probe_pool"), list)
                    or session.get("status") != response.get("status")
                    or session.get("response") != dict(response)
                    or session.get("session_digest") != _digest({
                        field: value for field, value in session.items()
                        if field != "session_digest"})
                    or receipt.get("schema_version") !=
                        "sentientos.binary_policy_history_task_acquisition:v1"
                    or receipt.get("task_digest") != task_digest
                    or receipt.get("task_family_id") != task["task_family_id"]
                    or receipt.get("procedure_archive_digest")
                        != expected_archive_digest
                    or receipt.get("policy_selection_receipt_digest")
                        != packet.get("policy_selection_receipt_digest")
                    or receipt.get("selected_query_policy_id")
                        != session.get("selected_query_policy_id")
                    or receipt.get("selected_query_policy_id") not in {
                        "maximum_entropy:v1", "first_discriminating_split:v1"}
                    or receipt.get("initial_candidate_count")
                        != len(task_candidates)
                    or receipt.get("final_candidate_count")
                        != len(session.get("current_candidates", []))
                    or (response.get("status") == "candidate"
                        and not any(candidate.get("program")
                            == response.get("candidate_program")
                            for candidate in session["current_candidates"]))
                    or receipt.get("feedback_records")
                        != session.get("feedback_records")
                    or receipt.get("feedback_label_count")
                        != len(session.get("feedback_records", []))
                    or receipt.get("query_selection_program_probe_evaluations")
                        != session.get("query_selection_program_probe_evaluations")
                    or receipt.get("feedback_filter_program_evaluations")
                        != session.get("feedback_filter_program_evaluations")
                    or receipt.get("remaining_probe_count")
                        != len(session.get("remaining_probe_pool", []))
                    or type(receipt.get("query_selection_program_probe_evaluations"))
                        is not int
                    or type(receipt.get("feedback_filter_program_evaluations"))
                        is not int
                    or receipt.get("qualification_performed") is not False
                    or receipt.get("heldout_answers_accessed") is not False
                    or receipt.get("target_output_values_accessed") is not False
                    or receipt.get("persistent_write_performed") is not False
                    or receipt.get("authority") is not False
                    or not _valid_digest(receipt.get("acquisition_digest"))
                    or receipt.get("acquisition_digest") != _digest({
                        field: value for field, value in receipt.items()
                        if field != "acquisition_digest"})
                    or receipt.get("response_digest") != _digest(
                        dict(response))
                    or receipt.get("candidate_program_digest") != (
                        _digest(response["candidate_program"])
                        if response["candidate_program"] is not None else None)):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_runner_packet_invalid")
            responses[arm][task_digest] = response
            runner_packets[arm][task_digest] = packet
            packet_digests[arm][task_digest] = packet["packet_digest"]
            acquisition_receipt_digests[arm][task_digest] = receipt[
                "acquisition_digest"]
            selection_receipt_digests[arm][task_digest] = packet[
                "policy_selection_receipt_digest"]
            selected_policy_ids[arm][task_digest] = session[
                "selected_query_policy_id"]
    try:
        close_packet = close_baseline_generation(cohort=target,
            generation_index=request["generation_index"],
            program_responses_by_arm=responses,
            policy_selection_receipt_digests_by_arm=selection_receipt_digests,
            acquisition_receipt_digests_by_arm=acquisition_receipt_digests,
            selected_query_policy_ids_by_arm=selected_policy_ids,
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=signing_key_id, signer=key.sign)
    except (BaselineScoreError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_close_invalid") from exc

    # Rebuild every policy choice from its declared history context. The close
    # receipt binds the selected policy and selection digest; this replay binds
    # those values to the actual no-history or signed source-history inputs.
    from work.binary_policy_history_baseline_scorer import (
        build_binary_policy_history_empty_history_selection,
        baseline_query_task_profile_digest,
    )
    source_results: dict[str, Mapping[str, Any]] = {}
    prior_results: dict[str, Mapping[str, Any]] = {}
    selector_replay_by_arm: dict[str, dict[str, dict[str, Any]]] = {}
    for arm in ARMS:
        context = contexts[arm]
        condition = context["history_condition"]
        selector_replay_by_arm[arm] = {}
        source_result = None
        if condition != "no-history":
            source_name = context["source_close_result_name"]
            if source_name not in source_results:
                try:
                    source_results[source_name] = read_source_close_result(
                        result_name=source_name)
                except (OSError, TypeError, ValueError) as exc:
                    raise CycleOraclePacketError(
                        "cycle_oracle_binary_generation_source_close_unavailable"
                        ) from exc
            source_result = source_results[source_name]
        prior_generation_results: list[Mapping[str, Any]] = []
        if condition == "cumulative-relevant":
            for prior_name in context["prior_generation_result_names"]:
                if prior_name not in prior_results:
                    try:
                        prior_results[prior_name] = read_generation_result(
                            result_name=prior_name)
                    except (OSError, TypeError, ValueError) as exc:
                        raise CycleOraclePacketError(
                            "cycle_oracle_binary_generation_history_result_unavailable"
                            ) from exc
                prior_generation_results.append(prior_results[prior_name])
        prior_close_digests: list[str] = []
        for task_digest, task in task_by_digest.items():
            packet = runner_packets[arm][task_digest]
            candidates = [candidate for candidate in archive["candidates"]
                if candidate.get("task_family_id") == task["task_family_id"]]
            probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                for row in task["probe_rows"]
                if row.get("role") == "acquisition"]
            try:
                if condition == "no-history":
                    selection, _, _, _ = (
                        build_binary_policy_history_empty_history_selection(
                            candidates=candidates,
                            acquisition_probe_pool=probes, task=task,
                            freeze_digest=request["freeze_digest"],
                            default_strategy_id="maximum_entropy:v1"))
                    source_close_digest = None
                else:
                    (selection, _, _, _, source_close_digest,
                        prior_close_digests) = (
                        _build_binary_history_selection(
                            history_condition=condition, task=task,
                            candidates=candidates,
                            acquisition_probe_pool=probes,
                            source_close_result=source_result, bundle=bundle,
                            signing_key_id=signing_key_id,
                            prior_generation_results=prior_generation_results,
                            generation_index=request["generation_index"],
                            public_key=key.public_key().public_bytes(
                                serialization.Encoding.Raw,
                                serialization.PublicFormat.Raw)))
            except (BaselineScoreError, KeyError, TypeError, ValueError) as exc:
                if isinstance(exc, CycleOraclePacketError):
                    raise
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_selection_replay_invalid"
                    ) from exc
            if (selection.get("selection_receipt_digest")
                    != packet["policy_selection_receipt_digest"]
                    or selection.get("selected_strategy_id")
                    != packet["session"]["selected_query_policy_id"]):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_selection_replay_mismatch")
            selection_record = selection.get("history_selection_record")
            if not isinstance(selection_record, Mapping):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_selection_replay_invalid")
            selector_replay_by_arm[arm][task_digest] = {
                "history_condition": condition,
                "source_close_digest": source_close_digest,
                "prior_generation_close_digests": prior_close_digests,
                "task_profile_digest": baseline_query_task_profile_digest(
                    task=task),
                "procedure_archive_digest": selection[
                    "procedure_archive_digest"],
                "selection_receipt_digest": selection[
                    "selection_receipt_digest"],
                "selected_query_policy_id": selection[
                    "selected_strategy_id"],
                "selected_strategy_revision_digest": selection[
                    "selected_strategy_revision_digest"],
                "history_records_scanned": selection.get(
                    "history_records_scanned"),
                "matching_history_record_count": selection_record.get(
                    "matching_history_record_count"),
                "selection_work_units": selection.get(
                    "selection_work_units"),
            }

    target_outcome_records_by_arm = (
        _build_binary_generation_outcome_records(
            close_packet=close_packet, target_cohort=target,
            generation_index=request["generation_index"],
            runner_packets_by_arm=runner_packets,
            selector_replay_by_arm=selector_replay_by_arm))
    outcome_inventory_rows = sorted(({
        "arm_condition": arm,
        "task_digest": task_digest,
        "record_id": record["record_id"],
        "record_digest": record["record_digest"],
    } for arm, rows in target_outcome_records_by_arm.items()
        for task_digest, record in rows.items()),
        key=lambda row: (row["arm_condition"], row["task_digest"]))
    outcome_inventory_digest = _digest(outcome_inventory_rows)
    replay_digest = _digest(selector_replay_by_arm)
    replay_attestation_semantic = {
        "schema_version": (
            "sentientos.binary_policy_history_generation_selector_replay_attestation:v1"),
        "freeze_digest": request["freeze_digest"],
        "generation_index": request["generation_index"],
        "close_digest": close_packet["close_receipt"]["close_digest"],
        "selector_replay_digest": replay_digest,
        "outcome_inventory_digest": outcome_inventory_digest,
        "outcome_record_count": len(outcome_inventory_rows),
        "signing_key_id": signing_key_id,
        "selector_history_validated": True,
        "authority": False,
    }
    try:
        replay_signature = key.sign(_canonical(replay_attestation_semantic))
    except Exception as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_selection_attestation_failed"
            ) from exc
    replay_attestation = {**replay_attestation_semantic,
        "signature": base64.urlsafe_b64encode(replay_signature).decode(
            "ascii").rstrip("=")}
    semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_generation_result:v3",
        "action": "binary_generation_close",
        "freeze_digest": request["freeze_digest"],
        "generation_index": request["generation_index"],
        "runner_packet_digests_by_arm": packet_digests,
        "acquisition_receipt_digests_by_arm": acquisition_receipt_digests,
        "close_packet": close_packet,
        "selector_replay_by_arm": selector_replay_by_arm,
        "target_outcome_records_by_arm": target_outcome_records_by_arm,
        "selector_replay_attestation": replay_attestation,
        "selector_history_validated": True,
        "complete_process_costs_validated": False,
        "answer_values_revealed": False,
        "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def verify_binary_generation_selector_replay_attestation(*,
        attestation: Mapping[str, Any],
        selector_replay_by_arm: Mapping[str, Any],
        target_outcome_records_by_arm: Mapping[str, Any],
        close_packet: Mapping[str, Any], freeze_digest: str,
        generation_index: int, signing_key_id: str,
        public_key: bytes) -> dict[str, Any]:
    """Verify oracle replay of every arm's signed generation selection."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PublicKey,
    )

    fields = {"schema_version", "freeze_digest", "generation_index",
        "close_digest", "selector_replay_digest", "signing_key_id",
        "outcome_inventory_digest", "outcome_record_count",
        "selector_history_validated", "authority", "signature"}
    try:
        close = (close_packet.get("close_receipt")
            if isinstance(close_packet, Mapping) else None)
        from work.binary_policy_history_baseline_scorer import (
            verify_baseline_generation_close,
        )
        from work.binary_policy_history_baseline_scorer import ARMS
        if (not isinstance(close, Mapping)
                or not isinstance(target_outcome_records_by_arm, Mapping)
                or set(target_outcome_records_by_arm) != set(ARMS)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_selector_attestation_invalid")
        task_digests_by_arm = close.get("task_digests_by_arm")
        if (not isinstance(task_digests_by_arm, Mapping)
                or set(task_digests_by_arm) != set(ARMS)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_selector_attestation_invalid")
        verify_baseline_generation_close(close_packet=close_packet,
            cohort_digest=close["cohort_digest"],
            protocol_digest=close["protocol_digest"],
            scorer_software_digest=close["scorer_software_digest"],
            signing_key_id=signing_key_id, public_key=public_key)
        inventory_rows: list[dict[str, Any]] = []
        for arm in ARMS:
            records = target_outcome_records_by_arm[arm]
            task_digests = task_digests_by_arm[arm]
            if (not isinstance(records, Mapping)
                    or not isinstance(task_digests, list)
                    or set(records) != set(task_digests)):
                raise CycleOraclePacketError(
                    "cycle_oracle_binary_generation_selector_attestation_invalid")
            for task_digest, record in records.items():
                if (not isinstance(record, Mapping)
                        or record.get("source_task_digest") != task_digest
                        or not _valid_digest(record.get("record_digest"))
                        or record.get("record_digest") != _digest({
                            name: value for name, value in record.items()
                            if name != "record_digest"})
                        or record.get("answer_values_recorded") is not False
                        or record.get("heldout_answers_accessed") is not False
                        or record.get("authority") is not False
                        or not isinstance(record.get("evidence_ref"), Mapping)
                        or record["evidence_ref"].get("evidence_id")
                            != record.get("record_id")
                        or record["evidence_ref"].get("evidence_type")
                            != "independently_scored_strategy_outcome"
                        or record["evidence_ref"].get("evidence_digest")
                            != close.get("close_digest")):
                    raise CycleOraclePacketError(
                        "cycle_oracle_binary_generation_selector_attestation_invalid")
                inventory_rows.append({"arm_condition": arm,
                    "task_digest": task_digest,
                    "record_id": record.get("record_id"),
                    "record_digest": record["record_digest"]})
        record_ids = [row["record_id"] for row in inventory_rows]
        if (any(not isinstance(record_id, str) for record_id in record_ids)
                or len(record_ids) != len(set(record_ids))):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_selector_attestation_invalid")
        inventory_rows.sort(key=lambda row: (row["arm_condition"],
            row["task_digest"]))
        if (not isinstance(attestation, Mapping)
                or set(attestation) != fields
                or attestation.get("schema_version") !=
                    "sentientos.binary_policy_history_generation_selector_replay_attestation:v1"
                or attestation.get("freeze_digest") != freeze_digest
                or attestation.get("generation_index") != generation_index
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("selector_history_validated") is not True
                or attestation.get("authority") is not False
                or not _valid_digest(attestation.get("close_digest"))
                or not _valid_digest(attestation.get(
                    "selector_replay_digest"))
                or attestation.get("selector_replay_digest")
                    != _digest(selector_replay_by_arm)
                or not _valid_digest(attestation.get(
                    "outcome_inventory_digest"))
                or type(attestation.get("outcome_record_count")) is not int
                or attestation["outcome_record_count"] != len(inventory_rows)
                or attestation["outcome_inventory_digest"]
                    != _digest(inventory_rows)
                or attestation.get("close_digest")
                    != close.get("close_digest")
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation.get("signature"), str)):
            raise CycleOraclePacketError(
                "cycle_oracle_binary_generation_selector_attestation_invalid")
        encoded = attestation["signature"]
        signature = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        semantic = {name: value for name, value in attestation.items()
            if name != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(semantic))
    except (ValueError, TypeError, InvalidSignature) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_generation_selector_attestation_invalid"
            ) from exc
    return {"selector_history_validated": True,
        "selector_replay_digest": attestation["selector_replay_digest"],
        "outcome_inventory_digest": attestation[
            "outcome_inventory_digest"],
        "outcome_record_count": attestation["outcome_record_count"],
        "close_digest": attestation["close_digest"], "authority": False}


def _show_key() -> dict[str, Any]:
    """Return the provisioned oracle identity without exposing its secret."""
    _, public, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
    return {"signing_key_id": key_id, "oracle_public_key_hex": public.hex(),
        "authority": False}


def _response_path(*, arm_condition: str, response_name: str) -> Path:
    if (arm_condition not in _ARM_SLUGS
            or not isinstance(response_name, str)
            or _RESPONSE_NAME.fullmatch(response_name) is None):
        raise CycleOraclePacketError("cycle_oracle_response_name_invalid")
    return RESPONSES / _ARM_SLUGS[arm_condition] / response_name


def _read_treatment_runner_response(*, treatment_id: str,
        response_name: str) -> dict[str, Any]:
    slug = _TREATMENT_SLUGS.get(treatment_id)
    if (slug is None or not isinstance(response_name, str)
            or _RESPONSE_NAME.fullmatch(response_name) is None):
        raise CycleOraclePacketError(
            "cycle_oracle_treatment_response_name_invalid")
    path = RESPONSES / slug / response_name
    _check_directory(path=path.parent, owner=f"sc-runner-{slug}",
        group=f"sc-out-{slug}", mode=0o2770)
    return _read_json(path=path, owner=f"sc-runner-{slug}",
        group=f"sc-out-{slug}", mode=0o640)


def _read_runner_response(*, arm_condition: str,
        response_name: str) -> dict[str, Any]:
    path = _response_path(arm_condition=arm_condition,
        response_name=response_name)
    _check_directory(path=path.parent,
        owner=f"sc-runner-{_ARM_SLUGS[arm_condition]}",
        group=f"sc-out-{_ARM_SLUGS[arm_condition]}", mode=0o2770)
    return _read_json(path=path, owner=f"sc-runner-{_ARM_SLUGS[arm_condition]}",
        group=f"sc-out-{_ARM_SLUGS[arm_condition]}", mode=0o640)


def _load_binary_history_bundle_for_freeze(*, freeze_digest: str
        ) -> dict[str, Any]:
    """Resolve exactly one sealed binary-history bundle by its commitment."""
    if not _valid_digest(freeze_digest):
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_freeze_digest_invalid")
    paths = [BASELINE_BUNDLE_PATH]
    paths.extend(path for path in PRIVATE.glob(
        "binary-history-baseline-bundle-*.json")
        if re.fullmatch(
            r"binary-history-baseline-bundle-[0-9a-f]{16}\.json",
            path.name) is not None)
    paths.extend(path for path in PRIVATE.glob(
        "native-query-policy-pilot-bundle-*.json")
        if re.fullmatch(
            r"native-query-policy-pilot-bundle-[0-9a-f]{16}\.json",
            path.name) is not None)
    matches: list[dict[str, Any]] = []
    for path in paths:
        try:
            bundle = _read_json(path=path, owner=CUSTODIAN,
                group=SEALED_GROUP, mode=0o440)
        except FileNotFoundError:
            continue
        freeze = bundle.get("freeze") if isinstance(bundle, Mapping) else None
        if isinstance(freeze, Mapping) and freeze.get(
                "freeze_digest") == freeze_digest:
            matches.append(bundle)
    if len(matches) != 1:
        raise CycleOraclePacketError(
            "cycle_oracle_binary_history_bundle_resolution_invalid")
    return matches[0]


def _atomic_publish(*, path: Path, payload: Mapping[str, Any]) -> str:
    import grp

    encoded = _canonical(payload)
    digest = _bytes_digest(encoded)
    if path.exists():
        existing = _read_json(path=path, owner=ORACLE, group=SEALED_GROUP,
            mode=0o640)
        if _canonical(existing) != encoded:
            raise CycleOraclePacketError("cycle_oracle_packet_collision")
        return digest
    temporary = path.parent / ("." + path.name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchown(descriptor, os.geteuid(), grp.getgrnam(SEALED_GROUP).gr_gid)
        os.fchmod(descriptor, 0o640)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            existing = _read_json(path=path, owner=ORACLE,
                group=SEALED_GROUP, mode=0o640)
            if _canonical(existing) != encoded:
                raise CycleOraclePacketError("cycle_oracle_packet_collision")
        _check_regular_file(path=path, owner=ORACLE, group=SEALED_GROUP,
            mode=0o640)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return digest


def _check_freeze(*, freeze: Mapping[str, Any], cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], request: Mapping[str, Any],
        source_archive: Mapping[str, Any] | None = None) -> None:
    common_fields = {"schema_version", "cohort_digest", "seed_cohort_digest",
        "source_archive_digest", "source_close_digest", "protocol_digest",
        "scorer_software_digest", "signing_key_id",
        "implementation_file_digests", "authority"}
    schema_version = freeze.get("schema_version")
    external_sequence = schema_version == EXTERNAL_SEQUENCE_FREEZE_SCHEMA
    failure_conflict_no_library = (
        schema_version == FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA)
    failure_conflict_cache_ablation_no_library = (
        schema_version == FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA)
    fail_fast_support_no_library = (
        schema_version == FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA)
    shared_prefix_support_no_library = (
        schema_version == SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA)
    fields = (common_fields | {"sequence_depth_audit", "source_mode",
        "external_source_evidence_digest"} if external_sequence else
        common_fields | {"sequence_depth_audit"}
            if schema_version == SEQUENCE_FREEZE_SCHEMA else
        common_fields | {"source_mode", "orchestration_file_digests"}
            if failure_conflict_cache_ablation_no_library else
        common_fields | {"source_mode"}
            if (failure_conflict_no_library
                or failure_conflict_cache_ablation_no_library
                or fail_fast_support_no_library
                or shared_prefix_support_no_library) else
        common_fields)
    files = freeze.get("implementation_file_digests")
    if (set(freeze) != fields
            or schema_version not in {FREEZE_SCHEMA, SEQUENCE_FREEZE_SCHEMA,
                EXTERNAL_SEQUENCE_FREEZE_SCHEMA,
                FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA,
                FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA,
                FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA,
                SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA}
            or freeze.get("cohort_digest") != _digest(cohort)
            or freeze.get("seed_cohort_digest") != _digest(seed_cohort)
            or not _valid_digest(freeze.get("source_archive_digest"))
            or ((failure_conflict_no_library
                    or failure_conflict_cache_ablation_no_library)
                and (freeze.get("source_archive_digest")
                        != _digest(NO_LIBRARY_SOURCE_ARCHIVE)
                    or freeze.get("source_close_digest") is not None
                    or freeze.get("source_mode")
                        != "empty_procedure_archive"))
            or (fail_fast_support_no_library
                and (freeze.get("source_archive_digest")
                        != _digest(NO_LIBRARY_SOURCE_ARCHIVE)
                    or freeze.get("source_close_digest") is not None
                    or freeze.get("source_mode")
                        != "empty_procedure_archive"))
            or (shared_prefix_support_no_library
                and (freeze.get("source_archive_digest")
                        != _digest(NO_LIBRARY_SOURCE_ARCHIVE)
                    or freeze.get("source_close_digest") is not None
                    or freeze.get("source_mode")
                        != "empty_procedure_archive"))
            or (not external_sequence and not failure_conflict_no_library
                and not failure_conflict_cache_ablation_no_library
                and not fail_fast_support_no_library
                and not shared_prefix_support_no_library
                and not _valid_digest(freeze.get("source_close_digest")))
            or (external_sequence
                and (freeze.get("source_close_digest") is not None
                    or freeze.get("source_mode")
                        != "external_retained_archive"
                    or not _valid_digest(
                        freeze.get("external_source_evidence_digest"))))
            or request.get("seed_cohort_digest") != _digest(seed_cohort)
            or freeze.get("protocol_digest") != request.get("protocol_digest")
            or freeze.get("scorer_software_digest")
                != request.get("scorer_software_digest")
            or freeze.get("signing_key_id") != request.get("signing_key_id")
            or freeze.get("authority") is not False
            or not isinstance(files, Mapping)
            or set(files) != set(_IMPLEMENTATION_FILES)
            or (failure_conflict_cache_ablation_no_library
                and (not isinstance(freeze.get("orchestration_file_digests"),
                        Mapping)
                    or set(freeze["orchestration_file_digests"])
                        != set(FAILURE_CONFLICT_CACHE_ABLATION_ORCHESTRATION_FILES)))):
        raise CycleOraclePacketError("cycle_oracle_freeze_binding_invalid")
    try:
        audit_cycle_seed_cohort(cohort=seed_cohort)
    except BooleanProcedureScoreError as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_seed_roster_invalid") from exc
    conditions = cohort.get("conditions") if isinstance(cohort, Mapping) else None
    generations = cohort.get("generations") if isinstance(cohort, Mapping) else None
    sequence_tasks = []
    if (isinstance(conditions, list) and conditions
            and isinstance(generations, list)):
        for generation in generations:
            tasks_by_condition = (generation.get("tasks_by_condition")
                if isinstance(generation, Mapping) else None)
            tasks = (tasks_by_condition.get(conditions[0])
                if isinstance(tasks_by_condition, Mapping) else None)
            if isinstance(tasks, list):
                sequence_tasks.extend(task for task in tasks
                    if isinstance(task, Mapping)
                    and task.get("input_type") == "sequence_text")
    if sequence_tasks:
        if schema_version not in {SEQUENCE_FREEZE_SCHEMA,
                EXTERNAL_SEQUENCE_FREEZE_SCHEMA}:
            raise CycleOraclePacketError(
                "cycle_oracle_sequence_depth_certificate_unfrozen")
        if (not isinstance(source_archive, Mapping)
                or source_archive.get("archive_digest")
                    != freeze["source_archive_digest"]):
            raise CycleOraclePacketError(
                "cycle_oracle_sequence_depth_archive_unavailable")
        try:
            sequence_depth_audit = audit_sequence_cycle_minimum_depth(
                cohort=cohort, source_archive=source_archive)
        except BooleanProcedureScoreError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_sequence_depth_audit_invalid") from exc
        if freeze.get("sequence_depth_audit") != sequence_depth_audit:
            raise CycleOraclePacketError(
                "cycle_oracle_sequence_depth_audit_binding_invalid")
    elif (schema_version in {SEQUENCE_FREEZE_SCHEMA,
                EXTERNAL_SEQUENCE_FREEZE_SCHEMA}
            and freeze.get("sequence_depth_audit") is not None):
        raise CycleOraclePacketError(
            "cycle_oracle_sequence_depth_audit_unexpected")
    observed = current_implementation_file_digests()
    scorer_digest = _digest({relative: observed[relative]
        for relative in _SCORER_FILES})
    if (dict(files) != observed
            or scorer_digest != request["scorer_software_digest"]):
        raise CycleOraclePacketError("cycle_oracle_implementation_pin_mismatch")
    if (failure_conflict_cache_ablation_no_library
            and dict(freeze["orchestration_file_digests"]) != {
                relative: observed[relative]
                for relative in FAILURE_CONFLICT_CACHE_ABLATION_ORCHESTRATION_FILES}):
        raise CycleOraclePacketError("cycle_oracle_implementation_pin_mismatch")


def _check_source_freeze(*, freeze: Mapping[str, Any],
        source_seed_cohort: Mapping[str, Any],
        request: Mapping[str, Any]) -> None:
    fields = {"schema_version", "source_seed_cohort_digest",
        "bootstrap_archive_digest", "protocol_digest",
        "scorer_software_digest", "signing_key_id",
        "implementation_file_digests", "authority"}
    files = freeze.get("implementation_file_digests")
    source_digest = _digest(source_seed_cohort)
    if (set(freeze) != fields
            or freeze.get("schema_version") != SOURCE_FREEZE_SCHEMA
            or freeze.get("source_seed_cohort_digest") != source_digest
            or freeze.get("bootstrap_archive_digest")
                != SOURCE_BOOTSTRAP_ARCHIVE_DIGEST
            or request.get("cohort_digest") != source_digest
            or request.get("seed_cohort_digest") != source_digest
            or freeze.get("protocol_digest") != request.get("protocol_digest")
            or freeze.get("scorer_software_digest")
                != request.get("scorer_software_digest")
            or freeze.get("signing_key_id") != request.get("signing_key_id")
            or freeze.get("authority") is not False
            or not isinstance(files, Mapping)
            or set(files) != set(_IMPLEMENTATION_FILES)):
        raise CycleOraclePacketError("cycle_oracle_source_freeze_invalid")
    try:
        audit_cycle_seed_cohort(cohort=source_seed_cohort)
    except BooleanProcedureScoreError as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_source_seed_roster_invalid") from exc
    observed = current_implementation_file_digests()
    scorer_digest = _digest({relative: observed[relative]
        for relative in _SCORER_FILES})
    if (dict(files) != observed
            or scorer_digest != request["scorer_software_digest"]):
        raise CycleOraclePacketError("cycle_oracle_implementation_pin_mismatch")


def _process_request(*, request: Mapping[str, Any],
        cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        key: Any, public_key: bytes,
        key_id: str,
        expected_source_archive_digest: str | None = None,
        sequence_minimum_depth_certificates: Mapping[str,
            Mapping[str, Any]] | None = None
        ) -> dict[str, Any]:
    common = {"schema_version", "action", "cohort_digest",
        "seed_cohort_digest",
        "protocol_digest", "scorer_software_digest", "signing_key_id"}
    if (not isinstance(request, Mapping)
            or request.get("schema_version") != REQUEST_SCHEMA
            or request.get("cohort_digest") != _digest(cohort)
            or request.get("seed_cohort_digest") != _digest(seed_cohort)
            or not _valid_digest(request.get("protocol_digest"))
            or not _valid_digest(request.get("scorer_software_digest"))
            or request.get("signing_key_id") != key_id):
        raise CycleOraclePacketError("cycle_oracle_request_invalid")
    if expected_source_archive_digest is not None:
        policies = []
        def find_archive_bindings(value: Any, *, depth: int = 0) -> None:
            if depth > 12 or not isinstance(value, Mapping):
                return
            if "procedure_archive_digest" in value:
                policies.append(value)
            for child in value.values():
                if isinstance(child, Mapping):
                    find_archive_bindings(child, depth=depth + 1)

        find_archive_bindings(request)
        if any(policy.get("procedure_archive_digest")
                != expected_source_archive_digest for policy in policies):
            raise CycleOraclePacketError(
                "cycle_oracle_source_archive_binding_invalid")
    if request.get("action") == "qualification":
        expected = common | {"generation_index", "arm_condition", "task_digest", "response_name",
            "strategy_policy", "strategy_policy_attestation"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        runner_packet = _read_runner_response(
            arm_condition=request["arm_condition"],
            response_name=request["response_name"])
        packet = score_qualification_packet(cohort=cohort,
            generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=request["task_digest"], runner_packet=runner_packet,
            strategy_policy=request["strategy_policy"],
            strategy_policy_attestation=request[
                "strategy_policy_attestation"],
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
        return {**packet, "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "treatment_qualification":
        expected = common | {"generation_index", "arm_condition", "task_digest",
            "response_name", "treatment_binding",
            "treatment_binding_attestation"}
        if (set(request) != expected
                or type(request.get("generation_index")) is not int
                or request.get("arm_condition") not in CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            binding = verify_cycle_treatment_binding(
                binding=request["treatment_binding"])
        except (TypeError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_binding_invalid") from exc
        if (binding["protocol_digest"] != request["protocol_digest"]
                or binding["task_digest"] != request["task_digest"]):
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_binding_scope_invalid")
        runner_packet = _read_treatment_runner_response(
            treatment_id=binding["treatment_id"],
            response_name=request["response_name"])
        packet = score_treatment_qualification_packet(
            cohort=cohort, generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=request["task_digest"],
            treatment_binding=binding,
            treatment_binding_attestation=request[
                "treatment_binding_attestation"],
            runner_packet=runner_packet,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
        return {**packet, "oracle_public_key_hex": public_key.hex()}
    if request.get("action") in {
            "treatment_generation_close",
            "procedure_history_generation_close_v2",
            "failure_conflict_generation_close_v3",
            "fail_fast_generation_close_v4",
            "shared_prefix_generation_close_v5",
            "failure_conflict_cache_ablation_generation_close_v6"}:
        treatment_version = ("v2" if request.get("action")
            == "procedure_history_generation_close_v2" else
            "v3" if request.get("action")
            == "failure_conflict_generation_close_v3" else
            "v4" if request.get("action")
            == "fail_fast_generation_close_v4" else
            "v5" if request.get("action")
            == "shared_prefix_generation_close_v5" else
            "v6" if request.get("action")
            == "failure_conflict_cache_ablation_generation_close_v6" else "v1")
        treatment_arm_map = (
            TREATMENT_ARM_CONDITION_V6 if treatment_version == "v6" else
            TREATMENT_ARM_CONDITION_V5 if treatment_version == "v5" else
            TREATMENT_ARM_CONDITION_V4 if treatment_version == "v4" else
            TREATMENT_ARM_CONDITION_V3 if treatment_version == "v3" else
            TREATMENT_ARM_CONDITION_V2 if treatment_version == "v2" else
            TREATMENT_ARM_CONDITION)
        expected = common | {"generation_index", "treatment_results"}
        treatment_ids = set(treatment_arm_map)
        if (set(request) != expected
                or type(request.get("generation_index")) is not int
                or not isinstance(request.get("treatment_results"), Mapping)
                or set(request["treatment_results"]) != treatment_ids):
            raise CycleOraclePacketError(
                "cycle_oracle_request_fields_invalid")
        generation_index = request["generation_index"]
        try:
            generation = cohort["generations"][generation_index]
            tasks_by_condition = generation["tasks_by_condition"]
        except (IndexError, KeyError, TypeError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_generation_scope_invalid") from exc
        treatment_results = request["treatment_results"]
        packets_by_treatment: dict[str, dict[str, Mapping[str, Any]]] = {}
        bindings_by_treatment: dict[str, dict[str, Mapping[str, Any]]] = {}
        attestations_by_treatment: dict[str, dict[str, Mapping[str, Any]]] = {}
        for treatment_id, arm_condition in treatment_arm_map.items():
            tasks = tasks_by_condition.get(arm_condition)
            rows = treatment_results[treatment_id]
            if not isinstance(tasks, list) or not isinstance(rows, Mapping):
                raise CycleOraclePacketError(
                    "cycle_oracle_treatment_generation_incomplete")
            expected_digests = {boolean_procedure_task_digest(task=task)
                for task in tasks}
            if set(rows) != expected_digests:
                raise CycleOraclePacketError(
                    "cycle_oracle_treatment_generation_incomplete")
            packets_by_treatment[treatment_id] = {}
            bindings_by_treatment[treatment_id] = {}
            attestations_by_treatment[treatment_id] = {}
            for task_digest, row in rows.items():
                if (not isinstance(row, Mapping)
                        or set(row) != {"response_name", "treatment_binding",
                            "treatment_binding_attestation"}
                        or not isinstance(row.get("response_name"), str)
                        or _RESPONSE_NAME.fullmatch(
                            row["response_name"]) is None):
                    raise CycleOraclePacketError(
                        "cycle_oracle_treatment_generation_incomplete")
                binding = row["treatment_binding"]
                try:
                    checked_binding = verify_cycle_treatment_binding(
                        binding=binding)
                except (TypeError, ValueError) as exc:
                    raise CycleOraclePacketError(
                        "cycle_oracle_treatment_binding_invalid") from exc
                if (checked_binding["task_digest"] != task_digest
                        or checked_binding["treatment_id"] != treatment_id
                        or checked_binding["protocol_digest"]
                            != request["protocol_digest"]):
                    raise CycleOraclePacketError(
                        "cycle_oracle_treatment_binding_scope_invalid")
                packets_by_treatment[treatment_id][task_digest] = (
                    _read_treatment_runner_response(
                        treatment_id=treatment_id,
                        response_name=row["response_name"]))
                bindings_by_treatment[treatment_id][task_digest] = (
                    checked_binding)
                attestations_by_treatment[treatment_id][task_digest] = (
                    row["treatment_binding_attestation"])
        packet = close_treatment_generation_packet(
            cohort=cohort, generation_index=generation_index,
            runner_packets=packets_by_treatment,
            treatment_bindings=bindings_by_treatment,
            treatment_binding_attestations=attestations_by_treatment,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign,
            treatment_version=treatment_version)
        return packet
    if request.get("action") == "treatment_binding_attestation":
        expected = common | {"generation_index", "arm_condition",
            "treatment_binding"}
        if (set(request) != expected
                or type(request.get("generation_index")) is not int
                or request.get("arm_condition") not in CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            binding = verify_cycle_treatment_binding(
                binding=request["treatment_binding"])
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_binding_invalid") from exc
        if binding["protocol_digest"] != request["protocol_digest"]:
            raise CycleOraclePacketError(
                "cycle_oracle_treatment_binding_scope_invalid")
        task = _find_task(cohort=cohort,
            generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=binding["task_digest"])
        attestation = create_cycle_treatment_attestation(
            binding=binding,
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, signer=key.sign)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "treatment_binding_attestation",
            "cohort_digest": request["cohort_digest"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "generation_index": request["generation_index"],
            "arm_condition": request["arm_condition"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "task_digest": boolean_procedure_task_digest(task=task),
            "treatment_binding": binding,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "policy_attestation":
        expected = common | {"generation_index", "strategy_policy"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        policy = request["strategy_policy"]
        try:
            checked = verify_cycle_strategy_policy(policy=policy)
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_policy_invalid") from exc
        if (checked["history_policy"] not in {"none", "ordinary_exposure"}
                or checked["generation_index"] != request["generation_index"]):
            # History-selected policy attestations need oracle-side replay of
            # their protected evidence bundle. A caller-supplied selection
            # record is not sufficient evidence.
            raise CycleOraclePacketError(
                "cycle_oracle_policy_history_reverification_required")
        task = _find_task(cohort=cohort,
            generation_index=request["generation_index"],
            arm_condition=checked["arm_condition"],
            task_digest=checked["task_digest"])
        if checked["task_profile_digest"] != cycle_task_profile_digest(
                task=task):
            raise CycleOraclePacketError(
                "cycle_oracle_policy_task_profile_mismatch")
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, policy=checked, signer=key.sign)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "policy_attestation",
            "cohort_digest": request["cohort_digest"],
            "generation_index": request["generation_index"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "strategy_policy": checked,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "history_policy_attestation":
        expected = common | {"generation_index", "strategy_policy",
            "seed_close_result_name"}
        if not isinstance(request.get("strategy_policy"), Mapping):
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_scope_invalid")
        try:
            supplied = verify_cycle_strategy_policy(
                policy=request["strategy_policy"])
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_policy_invalid") from exc
        is_static = supplied.get("history_policy") == "static_seed"
        is_cumulative = (supplied.get("history_policy")
            == "cumulative_closed_generations")
        if is_cumulative:
            expected.add("generation_close_result_names")
        if (set(request) != expected
                or type(request.get("generation_index")) is not int
                or request.get("generation_index")
                    != supplied.get("generation_index")
                or (is_static and (supplied.get("arm_condition") not in {
                        "no-library-static-history",
                        "library-static-history"}
                    or supplied.get("history_source_ids") != ["seed"]))
                or (is_cumulative and supplied.get("arm_condition") not in {
                    "no-library-cumulative-history",
                    "library-cumulative-history"})
                or not (is_static or is_cumulative)):
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_scope_invalid")
        task = _find_task(cohort=cohort,
            generation_index=supplied["generation_index"],
            arm_condition=supplied["arm_condition"],
            task_digest=supplied["task_digest"])
        profile_digest = cycle_task_profile_digest(task=task)
        target_program_depth = cycle_scorer._recursive_program_cost(
            task["program"])
        if supplied.get("task_profile_digest") != profile_digest:
            raise CycleOraclePacketError(
                "cycle_oracle_policy_task_profile_mismatch")
        receipt = _read_seed_close_result(
            result_name=request["seed_close_result_name"])
        generation_results: list[Mapping[str, Any]] = []
        if is_cumulative:
            names = request.get("generation_close_result_names")
            if (not isinstance(names, list)
                    or len(names) != supplied["generation_index"]
                    or any(not isinstance(name, str)
                        or _NAME.fullmatch(name) is None
                        or not name.endswith(".result.json")
                        for name in names)
                    or len(set(names)) != len(names)):
                raise CycleOraclePacketError(
                    "cycle_oracle_generation_history_prefix_invalid")
            generation_results = [_read_generation_close_result(
                result_name=name) for name in names]
            selection = _select_cumulative_history(
                seed_receipt=receipt, seed_cohort=seed_cohort, cohort=cohort,
                arm_condition=supplied["arm_condition"],
                target_generation_index=supplied["generation_index"],
                generation_close_results=generation_results,
                task_profile_digest=profile_digest,
                procedure_archive_digest=supplied[
                    "procedure_archive_digest"],
                strategy_revision_digests=supplied[
                    "strategy_revision_digests"],
                protocol_digest=request["protocol_digest"],
                scorer_software_digest=request["scorer_software_digest"],
                signing_key_id=key_id, public_key=public_key,
                target_program_depth=target_program_depth)
            expected_history_sources = ["seed", *(
                f"generation-{index}"
                for index in range(supplied["generation_index"]))]
            expected_closures = [receipt["close_digest"], *(
                result["close_receipt"]["close_digest"]
                for result in generation_results)]
        else:
            selection = _select_seed_history(receipt=receipt,
                seed_cohort=seed_cohort,
                task_profile_digest=profile_digest,
                procedure_archive_digest=supplied[
                    "procedure_archive_digest"],
                strategy_revision_digests=supplied[
                    "strategy_revision_digests"],
                protocol_digest=request["protocol_digest"],
                scorer_software_digest=request["scorer_software_digest"],
                signing_key_id=key_id, public_key=public_key,
                target_generation_index=supplied["generation_index"],
                target_program_depth=target_program_depth)
            expected_history_sources = ["seed"]
            expected_closures = [receipt["close_digest"]]
        expected_policy = build_cycle_strategy_policy(
            arm_condition=supplied["arm_condition"],
            task_digest=supplied["task_digest"],
            task_profile_digest=profile_digest,
            generation_index=supplied["generation_index"],
            history_source_ids=expected_history_sources,
            history_closure_digests=expected_closures,
            strategy_revision_digests=supplied[
                "strategy_revision_digests"],
            selection_record=selection,
            procedure_archive_digest=supplied[
                "procedure_archive_digest"],
            library_inventory_digest=supplied.get(
                "library_inventory_digest"))
        if dict(supplied) != expected_policy:
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_replay_mismatch")
        if is_cumulative:
            selection_inputs = {
                "seed_receipt": receipt, "seed_cohort": seed_cohort,
                "cohort": cohort, "arm_condition": supplied[
                    "arm_condition"],
                "target_generation_index": supplied["generation_index"],
                "generation_close_results": generation_results,
                "task_profile_digest": profile_digest,
                "target_program_depth": target_program_depth,
                "procedure_archive_digest": supplied[
                    "procedure_archive_digest"],
                "strategy_revision_digests": supplied[
                    "strategy_revision_digests"],
                "protocol_digest": request["protocol_digest"],
                "scorer_software_digest": request[
                    "scorer_software_digest"],
                "signing_key_id": key_id, "public_key": public_key,
            }
        else:
            selection_inputs = {
                "receipt": receipt, "seed_cohort": seed_cohort,
                "target_generation_index": supplied["generation_index"],
                "task_profile_digest": profile_digest,
                "target_program_depth": target_program_depth,
                "procedure_archive_digest": supplied[
                    "procedure_archive_digest"],
                "strategy_revision_digests": supplied[
                    "strategy_revision_digests"],
                "protocol_digest": request["protocol_digest"],
                "scorer_software_digest": request[
                    "scorer_software_digest"],
                "signing_key_id": key_id, "public_key": public_key,
            }

        def reverify_selection(*, selection_record: Mapping[str, Any],
                **inputs: Any) -> dict[str, Any]:
            replay = (_select_cumulative_history(**inputs) if is_cumulative
                else _select_seed_history(**inputs))
            if dict(selection_record) != replay:
                raise CycleOraclePacketError(
                    "cycle_oracle_history_selection_replay_mismatch")
            return {"selection_digest": replay["selection_digest"],
                "outcome_receipts_reverified": True,
                "history_inventory_reverified": True,
                "authority": False}

        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, policy=expected_policy, signer=key.sign,
            selection_record=selection, selection_inputs=selection_inputs,
            selection_reverifier=reverify_selection)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "history_policy_attestation",
            "cohort_digest": request["cohort_digest"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "generation_index": supplied["generation_index"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "strategy_policy": expected_policy,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "history_policy_attestation_batch":
        expected = common | {"generation_index", "strategy_policies",
            "seed_close_result_name"}
        raw_policies = request.get("strategy_policies")
        if (not isinstance(raw_policies, list) or not raw_policies
                or len(raw_policies) > MAX_TARGET_TASKS_PER_GENERATION
                or any(not isinstance(policy, Mapping)
                    for policy in raw_policies)):
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_batch_invalid")
        try:
            supplied_policies = [verify_cycle_strategy_policy(policy=policy)
                for policy in raw_policies]
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_batch_invalid") from exc
        first = supplied_policies[0]
        arm_condition = first.get("arm_condition")
        history_policy = first.get("history_policy")
        generation_index = request.get("generation_index")
        is_static = history_policy == "static_seed"
        is_cumulative = history_policy == "cumulative_closed_generations"
        allowed_arms = ({
            "no-library-static-history", "library-static-history"}
            if is_static else {
            "no-library-cumulative-history", "library-cumulative-history"})
        if (not (is_static or is_cumulative)
                or arm_condition not in allowed_arms
                or type(generation_index) is not int
                or not 0 <= generation_index < 3
                or any(policy.get("arm_condition") != arm_condition
                    or policy.get("history_policy") != history_policy
                    or policy.get("generation_index") != generation_index
                    for policy in supplied_policies)
                or len({policy.get("task_digest")
                    for policy in supplied_policies}) != len(supplied_policies)):
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_batch_invalid")
        if is_cumulative:
            expected.add("generation_close_result_names")
        if set(request) != expected:
            raise CycleOraclePacketError(
                "cycle_oracle_history_policy_batch_invalid")

        task_profiles: list[str] = []
        profile_depths: dict[str, int] = {}
        for supplied in supplied_policies:
            task = _find_task(cohort=cohort,
                generation_index=generation_index, arm_condition=arm_condition,
                task_digest=supplied["task_digest"])
            profile = cycle_task_profile_digest(task=task)
            if supplied.get("task_profile_digest") != profile:
                raise CycleOraclePacketError(
                    "cycle_oracle_policy_task_profile_mismatch")
            task_profiles.append(profile)
            profile_depths[profile] = cycle_scorer._recursive_program_cost(
                task["program"])

        receipt = _read_seed_close_result(
            result_name=request["seed_close_result_name"])
        generation_results: list[Mapping[str, Any]] = []
        if is_cumulative:
            names = request.get("generation_close_result_names")
            if (not isinstance(names, list) or len(names) != generation_index
                    or any(not isinstance(name, str)
                        or _NAME.fullmatch(name) is None
                        or not name.endswith(".result.json")
                        for name in names)
                    or len(set(names)) != len(names)):
                raise CycleOraclePacketError(
                    "cycle_oracle_generation_history_prefix_invalid")
            generation_results = [_read_generation_close_result(
                result_name=name) for name in names]
        expected_history_sources = ["seed", *(
            f"generation-{index}" for index in range(generation_index)
            if is_cumulative)]
        expected_closures = [receipt["close_digest"], *(
            result["close_receipt"]["close_digest"]
            for result in generation_results)]

        selection_cache: dict[str, tuple[Mapping[str, Any],
            Mapping[str, Any], Mapping[str, Any]]] = {}
        for profile_digest in sorted(set(task_profiles)):
            selector_inputs: dict[str, Any] = {
                "task_profile_digest": profile_digest,
                "target_program_depth": profile_depths[profile_digest],
                "procedure_archive_digest": first[
                    "procedure_archive_digest"],
                "strategy_revision_digests": first[
                    "strategy_revision_digests"],
                "protocol_digest": request["protocol_digest"],
                "scorer_software_digest": request[
                    "scorer_software_digest"],
                "signing_key_id": key_id, "public_key": public_key,
            }
            if is_cumulative:
                selection = _select_cumulative_history(
                    seed_receipt=receipt, seed_cohort=seed_cohort,
                    cohort=cohort, arm_condition=arm_condition,
                    target_generation_index=generation_index,
                    generation_close_results=generation_results,
                    **selector_inputs)
                selection_inputs = {
                    "seed_receipt": receipt, "seed_cohort": seed_cohort,
                    "cohort": cohort, "arm_condition": arm_condition,
                    "target_generation_index": generation_index,
                    "generation_close_results": generation_results,
                    **selector_inputs}
            else:
                selection = _select_seed_history(receipt=receipt,
                    seed_cohort=seed_cohort,
                    target_generation_index=generation_index,
                    **selector_inputs)
                selection_inputs = {
                    "receipt": receipt, "seed_cohort": seed_cohort,
                    "target_generation_index": generation_index,
                    **selector_inputs}
            selection_cache[profile_digest] = (
                selection, selection_inputs,
                {"selection_digest": selection["selection_digest"],
                    "outcome_receipts_reverified": True,
                    "history_inventory_reverified": True,
                    "authority": False})

        attested_policies: list[dict[str, Any]] = []
        for supplied, profile_digest in zip(supplied_policies, task_profiles):
            selection, selection_inputs, selection_proof = (
                selection_cache[profile_digest])
            expected_policy = build_cycle_strategy_policy(
                arm_condition=arm_condition,
                task_digest=supplied["task_digest"],
                task_profile_digest=profile_digest,
                generation_index=generation_index,
                history_source_ids=expected_history_sources,
                history_closure_digests=expected_closures,
                strategy_revision_digests=first[
                    "strategy_revision_digests"],
                selection_record=selection,
                procedure_archive_digest=first[
                    "procedure_archive_digest"],
                library_inventory_digest=supplied.get(
                    "library_inventory_digest"))
            if supplied != expected_policy:
                raise CycleOraclePacketError(
                    "cycle_oracle_history_policy_replay_mismatch")

            def reuse_verified_selection(*, selection_record: Mapping[str, Any],
                    **inputs: Any) -> dict[str, Any]:
                if (dict(selection_record) != dict(selection)
                        or inputs != dict(selection_inputs)):
                    raise CycleOraclePacketError(
                        "cycle_oracle_history_selection_replay_mismatch")
                return dict(selection_proof)

            attestation = create_cycle_strategy_policy_attestation(
                protocol_digest=request["protocol_digest"],
                scorer_software_digest=request["scorer_software_digest"],
                signing_key_id=key_id, policy=expected_policy, signer=key.sign,
                selection_record=selection, selection_inputs=selection_inputs,
                selection_reverifier=reuse_verified_selection)
            attested_policies.append({"strategy_policy": expected_policy,
                "attestation": attestation})
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "history_policy_attestation_batch",
            "cohort_digest": request["cohort_digest"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "generation_index": generation_index,
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "policy_attestations": attested_policies,
            "history_profile_count": len(selection_cache),
            "history_selection_build_count": len(selection_cache),
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_policy_attestation":
        expected = common | {"seed_task_index", "strategy_policy"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            audit_cycle_seed_cohort(cohort=seed_cohort)
            policy = verify_cycle_strategy_policy(
                policy=request["strategy_policy"])
        except (BooleanProcedureScoreError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_invalid") from exc
        index = request["seed_task_index"]
        if (policy.get("schema_version") != SEED_POLICY_SCHEMA
                or type(index) is not int
                or not 0 <= index < len(seed_cohort["tasks"])):
            raise CycleOraclePacketError("cycle_oracle_seed_policy_invalid")
        entry = seed_cohort["tasks"][index]
        if (policy["seed_task_index"] != index
                or policy["seed_design_digest"]
                    != seed_cohort["seed_design_digest"]
                or policy["seed_priority_strategy_id"]
                    != entry["strategy_priority_id"]
                or policy["task_digest"]
                    != boolean_procedure_task_digest(task=entry["task"])
                or policy["task_profile_digest"]
                    != cycle_task_profile_digest(task=entry["task"])
                or policy["generation_index"] != entry["generation_index"]
                or policy["arm_condition"] != "no-library-no-history"):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_binding_invalid")
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, policy=policy, signer=key.sign)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "seed_policy_attestation",
            "cohort_digest": request["cohort_digest"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "seed_task_index": index,
            "generation_index": entry["generation_index"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "strategy_policy": policy,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_qualification":
        expected = common | {"generation_index", "seed_task_index", "arm_condition", "task_digest",
            "response_name", "strategy_policy", "strategy_policy_attestation"}
        if (set(request) != expected
                or request.get("arm_condition") != "no-library-no-history"):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            policy = verify_cycle_strategy_policy(
                policy=request["strategy_policy"])
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_invalid") from exc
        index = request["seed_task_index"]
        if type(index) is not int or not 0 <= index < len(seed_cohort["tasks"]):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        entry = seed_cohort["tasks"][index]
        if (policy.get("schema_version") != SEED_POLICY_SCHEMA
                or policy.get("task_digest") != request["task_digest"]
                or policy.get("seed_task_index") != index
                or policy.get("seed_design_digest")
                    != seed_cohort["seed_design_digest"]
                or policy.get("seed_priority_strategy_id")
                    != entry["strategy_priority_id"]
                or policy.get("generation_index")
                    != entry["generation_index"]
                or request["generation_index"] != entry["generation_index"]
                or request["task_digest"]
                    != boolean_procedure_task_digest(task=entry["task"])):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_binding_invalid")
        runner_packet = _read_runner_response(
            arm_condition=request["arm_condition"],
            response_name=request["response_name"])
        packet = score_qualification_packet(cohort=seed_cohort,
            generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=request["task_digest"], runner_packet=runner_packet,
            strategy_policy=request["strategy_policy"],
            strategy_policy_attestation=request[
                "strategy_policy_attestation"],
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign,
            seed_task_index=request["seed_task_index"])
        return {**packet, "action": "seed_qualification_feedback",
            "seed_task_index": request["seed_task_index"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_close":
        expected = common | {"responses", "policy_bindings"}
        if (set(request) != expected
                or not isinstance(request.get("responses"), Mapping)
                or not isinstance(request.get("policy_bindings"), Mapping)):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        responses = request["responses"]
        raw_bindings = request["policy_bindings"]
        task_digests = {
            boolean_procedure_task_digest(task=entry["task"])
            for entry in seed_cohort["tasks"]}
        if set(responses) != task_digests or set(raw_bindings) != task_digests:
            raise CycleOraclePacketError("cycle_oracle_seed_close_incomplete")
        runner_packets = {
            task_digest: _read_runner_response(
                arm_condition="no-library-no-history",
                response_name=response_name)
            for task_digest, response_name in responses.items()}
        bindings = {}
        for task_digest, binding in raw_bindings.items():
            if (not isinstance(binding, Mapping)
                    or set(binding) != {"strategy_policy",
                        "strategy_policy_attestation"}):
                raise CycleOraclePacketError(
                    "cycle_oracle_seed_close_incomplete")
            bindings[task_digest] = {
                "policy": binding["strategy_policy"],
                "attestation": binding["strategy_policy_attestation"],
            }
        receipt = close_boolean_procedure_cycle_seed_cohort(
            cohort=seed_cohort, accepted_responses=runner_packets,
            policy_bindings=bindings,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
        return receipt
    if request.get("action") == "generation_close":
        expected = common | {"generation_index", "responses", "policy_bindings"}
        if (set(request) != expected
                or not isinstance(request.get("responses"), Mapping)
                or not isinstance(request.get("policy_bindings"), Mapping)):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        response_refs = request["responses"]
        if set(response_refs) != set(CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        policy_bindings = request["policy_bindings"]
        if set(policy_bindings) != set(CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        packets = {}
        for condition in CYCLE_CONDITIONS:
            refs = response_refs[condition]
            bindings = policy_bindings[condition]
            if (not isinstance(refs, Mapping)
                    or not isinstance(bindings, Mapping)
                    or set(refs) != set(bindings)):
                raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
            packets[condition] = {task_digest: _read_runner_response(
                arm_condition=condition, response_name=response_name)
                for task_digest, response_name in refs.items()}
        return close_generation_packet(cohort=cohort,
            generation_index=request["generation_index"],
            runner_packets=packets,
            policy_bindings=policy_bindings,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign,
            sequence_minimum_depth_certificates=(
                sequence_minimum_depth_certificates))
    raise CycleOraclePacketError("cycle_oracle_action_invalid")


def _initialize_key() -> dict[str, Any]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )
    import grp
    import pwd

    if os.geteuid() != pwd.getpwnam(ORACLE).pw_uid:
        raise CycleOraclePacketError("cycle_oracle_identity_required")
    _check_directory(path=SCORES, owner=ORACLE, group=SEALED_GROUP,
        mode=0o2770)
    if SIGNING_KEY_PATH.exists() or SIGNING_KEY_PATH.is_symlink():
        raise CycleOraclePacketError("cycle_oracle_signing_key_already_exists")
    key = Ed25519PrivateKey.generate()
    encoded = key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    descriptor = os.open(SIGNING_KEY_PATH,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchown(descriptor, os.geteuid(), grp.getgrnam(SEALED_GROUP).gr_gid)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            SIGNING_KEY_PATH.unlink()
        except OSError:
            pass
        raise
    loaded, public, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
    del loaded
    return {"signing_key_id": key_id, "oracle_public_key_hex": public.hex(),
        "authority": False}


def _process_native_query_policy_pilot_feedback(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str) -> dict[str, Any]:
    """Oracle route for a private, freshly frozen dynamic candidate pool."""
    from cryptography.hazmat.primitives import serialization
    from work.native_query_policy_pilot import (
        PILOT_BUNDLE_SCHEMA,
        create_matched_query_policy_feedback_packet,
        verify_matched_query_policy_pilot_bundle,
    )

    base_fields = {"schema_version", "action", "freeze_digest",
        "task_digest", "task_family_id", "selected_query_policy_id",
        "policy_selection_receipt_digest", "sequence_index", "query"}
    expected_fields = base_fields | (
        {"prior_feedback_packets"} if isinstance(request, Mapping)
        and type(request.get("sequence_index")) is int
        and request["sequence_index"] > 0 else set())
    if (not isinstance(request, Mapping)
            or set(request) != expected_fields
            or request.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_oracle_request:v1"
            or request.get("action") != "binary_history_feedback"
            or not _valid_digest(request.get("freeze_digest"))
            or not _valid_digest(request.get("task_digest"))
            or not isinstance(request.get("task_family_id"), str)
            or not isinstance(request.get("query"), Mapping)
            or type(request.get("sequence_index")) is not int
            or request["sequence_index"] < 0
            or not isinstance(bundle, Mapping)
            or bundle.get("schema_version") != PILOT_BUNDLE_SCHEMA):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_request_invalid")
    try:
        verification = verify_matched_query_policy_pilot_bundle(bundle=bundle)
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_bundle_invalid") from exc
    freeze = bundle["freeze"]
    if (freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("signing_key_id") != signing_key_id):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_freeze_binding_invalid")
    task_digest = request["task_digest"]
    task = next((item for item in bundle["tasks"]
        if boolean_procedure_task_digest(task=item) == task_digest), None)
    inventory = next((item for item in bundle["inventories"]
        if item.get("task_digest") == task_digest), None)
    if (not isinstance(task, Mapping) or not isinstance(inventory, Mapping)
            or task.get("task_family_id") != request["task_family_id"]):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_task_invalid")
    prior_packets = request.get("prior_feedback_packets", [])
    if (not isinstance(prior_packets, list)
            or len(prior_packets) != request["sequence_index"]):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_prior_feedback_invalid")
    prior_inner_packets = []
    outer_fields = {"schema_version", "action", "freeze_digest",
        "task_digest", "task_family_id", "selected_query_policy_id",
        "policy_selection_receipt_digest", "sequence_index",
        "history_condition", "source_close_digest",
        "prior_generation_close_digests", "feedback_packet",
        "target_output_value_accessed", "authority", "packet_digest"}
    for index, prior in enumerate(prior_packets):
        if (not isinstance(prior, Mapping) or set(prior) != outer_fields
                or prior.get("schema_version") !=
                    "sentientos.binary_policy_history_baseline_feedback_result:v1"
                or prior.get("action") != "binary_history_feedback"
                or prior.get("freeze_digest") != request["freeze_digest"]
                or prior.get("task_digest") != task_digest
                or prior.get("task_family_id") != task["task_family_id"]
                or prior.get("selected_query_policy_id")
                    != request["selected_query_policy_id"]
                or prior.get("policy_selection_receipt_digest")
                    != request["policy_selection_receipt_digest"]
                or prior.get("sequence_index") != index
                or prior.get("history_condition") != "no-history"
                or prior.get("source_close_digest") is not None
                or prior.get("prior_generation_close_digests") != []
                or prior.get("target_output_value_accessed") is not False
                or prior.get("authority") is not False
                or not isinstance(prior.get("feedback_packet"), Mapping)
                or prior.get("packet_digest") != _digest({key: value
                    for key, value in prior.items() if key != "packet_digest"})):
            raise CycleOraclePacketError(
                "cycle_oracle_query_policy_pilot_prior_feedback_invalid")
        prior_inner_packets.append(dict(prior["feedback_packet"]))
    try:
        raw_public_key = key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        feedback_packet = create_matched_query_policy_feedback_packet(
            task=task, inventory=inventory,
            freeze_digest=request["freeze_digest"],
            selected_query_policy_id=request["selected_query_policy_id"],
            policy_selection_receipt_digest=request[
                "policy_selection_receipt_digest"],
            query=request["query"], sequence_index=request["sequence_index"],
            protocol_digest=freeze["protocol_digest"],
            scorer_software_digest=freeze["scorer_software_digest"],
            signing_key_id=signing_key_id, signer=key.sign,
            public_key=raw_public_key,
            prior_feedback_packets=prior_inner_packets)
    except (KeyError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_feedback_invalid") from exc
    semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_feedback_result:v1",
        "action": "binary_history_feedback",
        "freeze_digest": request["freeze_digest"],
        "task_digest": task_digest,
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": request["selected_query_policy_id"],
        "policy_selection_receipt_digest": request[
            "policy_selection_receipt_digest"],
        "sequence_index": request["sequence_index"],
        "history_condition": "no-history",
        "source_close_digest": None,
        "prior_generation_close_digests": [],
        "feedback_packet": feedback_packet,
        "target_output_value_accessed": False, "authority": False}
    return {**semantic, "packet_digest": _digest(semantic)}


def _process_native_query_policy_pilot_score(*, request: Mapping[str, Any],
        bundle: Mapping[str, Any], key: Any, signing_key_id: str,
        oracle_public_key: bytes) -> dict[str, Any]:
    """Independently qualify and score one dynamic-pool runner response."""
    from base64 import urlsafe_b64encode
    from work.native_query_policy_pilot import (
        PILOT_BUNDLE_SCHEMA,
        QUERY_POLICY_IDS,
        verify_matched_query_policy_pilot_bundle,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        score_boolean_procedure_cycle_qualification,
        score_boolean_procedure_cycle_program,
    )
    from work.binary_policy_history_baseline_scorer import (
        build_binary_policy_history_empty_history_selection,
        verify_binary_policy_history_feedback_receipt,
    )
    from work.binary_policy_history_acquisition import (
        advance_binary_policy_history_acquisition_session,
        begin_binary_policy_history_acquisition_session,
    )

    fields = {"schema_version", "action", "freeze_digest", "task_digest",
        "task_family_id", "selected_query_policy_id",
        "policy_selection_receipt_digest", "runner_packet",
        "feedback_packets"}
    if (not isinstance(request, Mapping) or set(request) != fields
            or request.get("schema_version") !=
                "sentientos.native_query_policy_pilot_score_request:v1"
            or request.get("action") != "native_query_policy_pilot_score"
            or not _valid_digest(request.get("freeze_digest"))
            or not _valid_digest(request.get("task_digest"))
            or not isinstance(request.get("task_family_id"), str)
            or request.get("selected_query_policy_id") not in QUERY_POLICY_IDS
            or not _valid_digest(request.get("policy_selection_receipt_digest"))
            or not isinstance(request.get("runner_packet"), Mapping)
            or not isinstance(request.get("feedback_packets"), list)
            or not isinstance(bundle, Mapping)
            or bundle.get("schema_version") != PILOT_BUNDLE_SCHEMA
            or not isinstance(oracle_public_key, bytes)
            or len(oracle_public_key) != 32):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_request_invalid")
    try:
        verify_matched_query_policy_pilot_bundle(bundle=bundle)
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_bundle_invalid") from exc
    freeze = bundle["freeze"]
    if (freeze.get("freeze_digest") != request["freeze_digest"]
            or freeze.get("signing_key_id") != signing_key_id):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_freeze_binding_invalid")
    task = next((row for row in bundle["tasks"]
        if boolean_procedure_task_digest(task=row) == request["task_digest"]),
        None)
    inventory = next((row for row in bundle["inventories"]
        if row.get("task_digest") == request["task_digest"]), None)
    runner = request["runner_packet"]
    if (not isinstance(task, Mapping) or not isinstance(inventory, Mapping)
            or task.get("task_family_id") != request["task_family_id"]
            or inventory.get("query_arm_eligible") is not True
            or runner.get("schema_version") !=
                "sentientos.binary_policy_history_runner_output:v1"
            or set(runner) != {"schema_version", "action", "arm_condition",
                "task_digest", "protocol_digest", "scorer_software_digest",
                "signing_key_id", "policy_selection_receipt_digest", "status",
                "session", "feedback_request", "response",
                "acquisition_receipt", "target_output_value_accessed",
                "authority", "packet_digest"}
            or runner.get("action") not in {"begin", "advance"}
            or runner.get("arm_condition") != "no-history"
            or runner.get("protocol_digest") != freeze["protocol_digest"]
            or runner.get("scorer_software_digest")
                != freeze["scorer_software_digest"]
            or runner.get("signing_key_id") != signing_key_id
            or runner.get("task_digest") != request["task_digest"]
            or runner.get("policy_selection_receipt_digest")
                != request["policy_selection_receipt_digest"]
            or not _valid_digest(runner.get("packet_digest"))
            or runner.get("packet_digest") != _digest({key: value
                for key, value in runner.items() if key != "packet_digest"})
            or runner.get("target_output_value_accessed") is not False
            or runner.get("authority") is not False
            or runner.get("status") not in {"candidate", "abstained"}
            or not isinstance(runner.get("response"), Mapping)
            or runner.get("feedback_request") is not None
            or not isinstance(runner.get("session"), Mapping)
            or not isinstance(runner.get("acquisition_receipt"), Mapping)):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_runner_binding_invalid")
    receipt = runner["acquisition_receipt"]
    policy_id = request["selected_query_policy_id"]
    from work.native_query_policy_pilot import verify_matched_query_policy_inventory
    arm = verify_matched_query_policy_inventory(task=task,
        inventory=inventory)["arm_inputs"].get(policy_id)
    if not isinstance(arm, Mapping):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_selection_invalid")
    try:
        selection, _, _, _ = build_binary_policy_history_empty_history_selection(
            candidates=arm["candidates"],
            acquisition_probe_pool=arm["acquisition_probe_pool"], task=task,
            freeze_digest=request["freeze_digest"],
            default_strategy_id=policy_id)
    except (TypeError, ValueError, KeyError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_selection_invalid") from exc
    if (selection.get("selection_receipt_digest")
            != request["policy_selection_receipt_digest"]
            or selection.get("selected_strategy_id") != policy_id):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_selection_invalid")
    if (receipt.get("selected_query_policy_id") != policy_id
            or receipt.get("task_digest") != request["task_digest"]
            or receipt.get("task_family_id") != task["task_family_id"]
            or receipt.get("policy_selection_receipt_digest")
                != request["policy_selection_receipt_digest"]
            or type(receipt.get("feedback_label_count")) is not int
            or receipt["feedback_label_count"] < 0
            or receipt["feedback_label_count"] > inventory[
                "max_feedback_labels"]):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_receipt_invalid")
    if (not isinstance(receipt.get("feedback_records"), list)
            or len(receipt["feedback_records"])
                != receipt["feedback_label_count"]
            or len(request["feedback_packets"])
                != receipt["feedback_label_count"]
            or receipt.get("acquisition_digest") != _digest({
                key: value for key, value in receipt.items()
                if key != "acquisition_digest"})
            or runner.get("status") != runner["response"].get("status")
            or runner["response"].get("task_digest")
                != request["task_digest"]):
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_receipt_invalid")
    try:
        replay = advance_binary_policy_history_acquisition_session(
            session=begin_binary_policy_history_acquisition_session(
                task_digest=request["task_digest"],
                task_family_id=request["task_family_id"],
                candidates=arm["candidates"],
                acquisition_probe_pool=arm["acquisition_probe_pool"],
                selected_query_policy_id=policy_id,
                policy_selection_receipt_digest=request[
                    "policy_selection_receipt_digest"],
                max_feedback_labels=inventory["max_feedback_labels"]))
        for index, outer_packet in enumerate(request["feedback_packets"]):
            outer_fields = {"schema_version", "action", "freeze_digest",
                "task_digest", "task_family_id", "selected_query_policy_id",
                "policy_selection_receipt_digest", "sequence_index",
                "history_condition", "source_close_digest",
                "prior_generation_close_digests", "feedback_packet",
                "target_output_value_accessed", "authority", "packet_digest"}
            if (not isinstance(outer_packet, Mapping)
                    or set(outer_packet) != outer_fields
                    or outer_packet.get("schema_version") !=
                        "sentientos.binary_policy_history_baseline_feedback_result:v1"
                    or outer_packet.get("action") != "binary_history_feedback"
                    or outer_packet.get("freeze_digest")
                        != request["freeze_digest"]
                    or outer_packet.get("task_digest")
                        != request["task_digest"]
                    or outer_packet.get("task_family_id")
                        != request["task_family_id"]
                    or outer_packet.get("selected_query_policy_id") != policy_id
                    or outer_packet.get("policy_selection_receipt_digest")
                        != request["policy_selection_receipt_digest"]
                    or outer_packet.get("sequence_index") != index
                    or outer_packet.get("history_condition") != "no-history"
                    or outer_packet.get("source_close_digest") is not None
                    or outer_packet.get("prior_generation_close_digests") != []
                    or outer_packet.get("target_output_value_accessed") is not False
                    or outer_packet.get("authority") is not False
                    or outer_packet.get("packet_digest") != _digest({
                        key: value for key, value in outer_packet.items()
                        if key != "packet_digest"})):
                raise ValueError("query_policy_pilot_feedback_packet_invalid")
            signed_feedback = outer_packet["feedback_packet"]
            if (not isinstance(signed_feedback, Mapping)
                    or set(signed_feedback) != {"schema_version", "feedback",
                        "receipt", "raw_target_output_released", "authority"}
                    or signed_feedback.get("schema_version") !=
                        "sentientos.binary_policy_history_oracle_feedback:v1"
                    or signed_feedback.get("raw_target_output_released") is not False
                    or signed_feedback.get("authority") is not False
                    or not isinstance(signed_feedback.get("feedback"), Mapping)
                    or not isinstance(signed_feedback.get("receipt"), Mapping)):
                raise ValueError("query_policy_pilot_feedback_packet_invalid")

            def verify_feedback(*, evidence_ref: Mapping[str, Any],
                    expected_bindings: Mapping[str, Any]) -> Mapping[str, Any]:
                return verify_binary_policy_history_feedback_receipt(
                    evidence_ref=evidence_ref,
                    expected_bindings=expected_bindings,
                    receipt=signed_feedback["receipt"],
                    protocol_digest=freeze["protocol_digest"],
                    scorer_software_digest=freeze["scorer_software_digest"],
                    signing_key_id=signing_key_id, public_key=oracle_public_key)

            replay = advance_binary_policy_history_acquisition_session(
                session=replay["session"],
                feedback=signed_feedback["feedback"],
                feedback_evidence_verifier=verify_feedback)
        if (replay.get("feedback_request") is not None
                or replay.get("response") != runner.get("response")
                or replay.get("session") != runner.get("session")
                or replay.get("acquisition_receipt") != receipt):
            raise ValueError("query_policy_pilot_runner_replay_mismatch")
    except (KeyError, TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_runner_replay_invalid") from exc
    try:
        qualification = score_boolean_procedure_cycle_qualification(task=task,
            response=runner["response"])
    except (TypeError, ValueError) as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_query_policy_pilot_score_execution_invalid") from exc
    heldout_score = None
    if qualification.get("candidate_qualified") is True:
        try:
            heldout_score = score_boolean_procedure_cycle_program(task=task,
                response=runner["response"])
        except (TypeError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_query_policy_pilot_score_execution_invalid") from exc
    semantic = {"schema_version":
            "sentientos.native_query_policy_pilot_score_packet:v1",
        "action": "native_query_policy_pilot_score",
        "freeze_digest": request["freeze_digest"],
        "protocol_digest": freeze["protocol_digest"],
        "task_digest": request["task_digest"],
        "task_family_id": request["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": request[
            "policy_selection_receipt_digest"],
        "runner_packet_digest": runner.get("packet_digest"),
        "qualification_packet": qualification,
        "candidate_qualified": qualification["candidate_qualified"],
        "heldout_score_packet": heldout_score,
        "heldout_answers_accessed": heldout_score is not None,
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False}
    signature = urlsafe_b64encode(key.sign(_canonical(semantic))).decode(
        "ascii").rstrip("=")
    attestation = {"signing_key_id": signing_key_id,
        "oracle_public_key_hex": oracle_public_key.hex(),
        "signature": signature}
    packet = {**semantic, "attestation": attestation}
    return {**packet, "packet_digest": _digest(packet)}


def _ensure_key() -> dict[str, Any]:
    """Return the existing public identity or initialize it once if absent."""
    if SIGNING_KEY_PATH.exists() or SIGNING_KEY_PATH.is_symlink():
        return _show_key()
    return _initialize_key()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_name", nargs="?")
    parser.add_argument("--initialize-key", action="store_true")
    parser.add_argument("--show-key", action="store_true")
    parser.add_argument("--ensure-key", action="store_true")
    args = parser.parse_args(argv)
    try:
        import pwd
        if os.geteuid() != pwd.getpwnam(ORACLE).pw_uid:
            raise CycleOraclePacketError("cycle_oracle_identity_required")
        if args.initialize_key:
            if args.request_name is not None or args.show_key or args.ensure_key:
                raise CycleOraclePacketError("cycle_oracle_arguments_invalid")
            print(json.dumps(_initialize_key(), sort_keys=True,
                separators=(",", ":")))
            return 0
        if args.show_key:
            if args.request_name is not None or args.ensure_key:
                raise CycleOraclePacketError("cycle_oracle_arguments_invalid")
            print(json.dumps(_show_key(), sort_keys=True,
                separators=(",", ":")))
            return 0
        if args.ensure_key:
            if args.request_name is not None:
                raise CycleOraclePacketError("cycle_oracle_arguments_invalid")
            print(json.dumps(_ensure_key(), sort_keys=True,
                separators=(",", ":")))
            return 0
        if not _valid_oracle_request_name(args.request_name):
            raise CycleOraclePacketError("cycle_oracle_request_name_invalid")
        _check_directory(path=PRIVATE, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o750)
        _check_directory(path=SCORES, owner=ORACLE,
            group=SEALED_GROUP, mode=0o2770)
        request_path = SCORES / args.request_name
        request = _read_json(path=request_path, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o440)
        if request.get("action") in {"binary_history_feedback",
                "binary_history_policy_selection",
                "binary_source_close", "binary_generation_close",
                "native_query_policy_pilot_score"}:
            bundle = _load_binary_history_bundle_for_freeze(
                freeze_digest=request.get("freeze_digest"))
            key, _, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
            if (bundle.get("schema_version") ==
                    "sentientos.native_query_policy_pilot_bundle:v1"):
                if request.get("action") == "native_query_policy_pilot_score":
                    packet = _process_native_query_policy_pilot_score(
                        request=request, bundle=bundle, key=key,
                        signing_key_id=key_id, oracle_public_key=public_key)
                elif request.get("action") != "binary_history_feedback":
                    raise CycleOraclePacketError(
                        "cycle_oracle_query_policy_pilot_action_invalid")
                else:
                    packet = _process_native_query_policy_pilot_feedback(
                        request=request, bundle=bundle, key=key,
                        signing_key_id=key_id)
            elif request.get("action") == "binary_history_feedback":
                packet = _process_binary_history_feedback(request=request,
                    bundle=bundle, key=key, signing_key_id=key_id)
            elif request.get("action") == "binary_history_policy_selection":
                packet = _process_binary_history_policy_selection(
                    request=request, bundle=bundle, key=key,
                    signing_key_id=key_id)
            elif request.get("action") == "binary_source_close":
                packet = _process_binary_source_close(request=request,
                    bundle=bundle, key=key, signing_key_id=key_id)
            else:
                packet = _process_binary_generation_close(request=request,
                    bundle=bundle, key=key, signing_key_id=key_id)
            output_path = SCORES / (args.request_name[:-5] + ".result.json")
            packet_digest = _atomic_publish(path=output_path, payload=packet)
            print(json.dumps({"result_name": output_path.name,
                "packet_digest": packet_digest, "authority": False},
                sort_keys=True, separators=(",", ":")))
            return 0
        expected_archive_digest = None
        source_action_map = {
            "source_seed_policy_attestation": "seed_policy_attestation",
            "source_seed_qualification": "seed_qualification",
            "source_seed_close": "seed_close",
        }
        if request.get("action") in source_action_map:
            seed_cohort = _read_json(path=SOURCE_SEED_COHORT_PATH,
                owner=CUSTODIAN, group=SEALED_GROUP, mode=0o640)
            cohort = seed_cohort
            freeze = _read_json(path=SOURCE_FREEZE_PATH, owner=CUSTODIAN,
                group=SEALED_GROUP, mode=0o440)
            _check_source_freeze(freeze=freeze,
                source_seed_cohort=seed_cohort, request=request)
            expected_archive_digest = SOURCE_BOOTSTRAP_ARCHIVE_DIGEST
            request = {**request,
                "action": source_action_map[request["action"]]}
        else:
            cohort = _read_json(path=COHORT_PATH, owner=CUSTODIAN,
                group=SEALED_GROUP, mode=0o640)
            seed_cohort = _read_json(path=SEED_COHORT_PATH, owner=CUSTODIAN,
                group=SEALED_GROUP, mode=0o640)
            freeze = _read_json(path=FREEZE_PATH, owner=CUSTODIAN,
                group=SEALED_GROUP, mode=0o440)
            sequence_tasks = [task for generation in cohort["generations"]
                for task in generation["tasks_by_condition"][
                    cohort["conditions"][0]]
                if isinstance(task, Mapping)
                and task.get("input_type") == "sequence_text"]
            source_archive = (_read_json(path=SOURCE_ARCHIVE_PATH,
                owner=CUSTODIAN, group=SEALED_GROUP, mode=0o440)
                if sequence_tasks else None)
            _check_freeze(freeze=freeze, cohort=cohort,
                seed_cohort=seed_cohort, request=request,
                source_archive=source_archive)
            expected_archive_digest = freeze["source_archive_digest"]
        key, public_key, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
        packet = _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public_key,
            key_id=key_id,
            expected_source_archive_digest=expected_archive_digest,
            sequence_minimum_depth_certificates=(
                {row["task_digest"]: row["certificate"]
                    for row in freeze["sequence_depth_audit"][
                        "task_certificates"]}
                if freeze.get("sequence_depth_audit") is not None else None))
        output_path = SCORES / (args.request_name[:-5] + ".result.json")
        packet_digest = _atomic_publish(path=output_path, payload=packet)
        print(json.dumps({"result_name": output_path.name,
            "packet_digest": packet_digest, "authority": False},
            sort_keys=True, separators=(",", ":")))
        return 0
    except (CycleOraclePacketError, BooleanProcedureScoreError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
