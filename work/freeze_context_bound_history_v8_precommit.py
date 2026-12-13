"""Freeze the single-memory v8 target cohort before target generation.

This CPU-only freezer reads a source cohort plan, private roster/key bytes,
and an answer-free candidate audit. It does not open source task plans,
candidate records, target files, or target scoring keys.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
from typing import Any

from scripts.prepare_variable_mapping_source_task import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    verify_variable_mapping_application_roster,
)
from work.negative_guidance_intervention import digest
from work.context_bound_history_v8_scoring import output_schema_digest_for
from work.typed_candidate_sign_test_power import minimum_fixed_blocks
from work.context_bound_history_v8_source_bundle import (
    MAX_ARCHIVE_BYTES,
    SCHEMA as SOURCE_BUNDLE_SCHEMA,
    build_source_archive,
    manifest_digest as source_bundle_manifest_digest,
    verify_source_archive,
)


SCHEMA = "sentientos.context_bound_history_v8_precommit:v3"
STATUS = "v8_response_v3_source_archived_precommitted_before_generation"
PLAN_SCHEMA = "sentientos.variable_mapping_source_cohort_plan:v7"
AUDIT_SCHEMA = "sentientos.variable_mapping_history_candidate_audit:v5"
PAIR_COUNT = 18
SOURCE_RUNS_PER_PAIR = 3
SOURCE_SLOT_COUNT = PAIR_COUNT * SOURCE_RUNS_PER_PAIR
UNAVAILABLE_CANDIDATE_STATUSES = {
    "unscorable_source_record_unavailable",
    "insufficient_positive_support",
    "non_integer_affine_support",
    "conflicting_positive_support",
}
AVAILABLE_CANDIDATE_STATUSES = {
    "candidate_matches_task",
    "candidate_differs_from_task",
}
PROBE_COUNT = 12
RECURRING_TARGET_COUNT = 64
CONTROL_CONDITIONS = ["changed", "unseen", "foreign_recurring"]
# Earlier V8 target preparations cover 30,001..210,000. Frozen r6/r7
# successors reserved 210,001..270,000, and terminal r8 consumed
# 270,001..300,000 without producing a score. Preserve every range; r9 starts
# at 300,001. V7 later evaluated 510,001..540,000; reserve that cohort too so
# future ranges cannot accidentally reuse its probe inputs.
TARGET_INPUT_RANGE = [300_001, 330_001]
PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
    [30_001, 90_001],
    [90_001, 120_001],
    [120_001, 150_001],
    [150_001, 180_001],
    [180_001, 210_001],
    [210_001, 240_001],
    [240_001, 270_001],
    [270_001, 300_001],
    [510_001, 540_001],
]


def _analysis_plan() -> dict[str, Any]:
    minimum_blocks, achieved_power = minimum_fixed_blocks(
        tie_probability=0.20, alpha=0.025, win_probability=0.70,
        target_power=0.80)
    if minimum_blocks != RECURRING_TARGET_COUNT:
        raise ValueError("v8_target_count_not_minimum_at_registered_power")
    return {
        "primary_unit": "paired_target_task",
        "primary_test": "one_sided_exact_sign_test",
        "task_block_sampling": (
            "independent_uniform_with_replacement_across_task_blocks"),
        "alpha": 0.025,
        "planning_history_win_probability_among_non_ties": 0.70,
        "planning_tie_probability": 0.20,
        "target_power": 0.80,
        "minimum_recurring_target_count": minimum_blocks,
        "exact_planning_power": achieved_power,
        "recurring_target_count": RECURRING_TARGET_COUNT,
        "required_model_invocations": 2 * RECURRING_TARGET_COUNT,
        "generalization_across_memories_claimed": False,
    }


IMPLEMENTATION_FILES = (
    "work/freeze_context_bound_history_v8_precommit.py",
    "work/prepare_context_bound_history_v8_targets.py",
    "work/prepare_context_bound_history_v8_prompt_pairs.py",
    "work/audit_context_bound_history_v8_prompt_fit.py",
    "work/freeze_context_bound_history_v8_execution_plan.py",
    "work/context_bound_history_v8_protocol.py",
    "work/context_bound_history_v8_task_contract.py",
    "work/context_bound_history_v8_owner_gate.py",
    "work/context_bound_history_v8_scoring.py",
    "work/build_context_bound_history_response_pair.py",
    "work/run_context_bound_history_v8.py",
    "work/score_context_bound_history_v8.py",
    "work/score_context_bound_history_v8_corrected.py",
    "work/validate_cpu_vocab_tokenizer_service_identity_v2.py",
    "work/typed_candidate_sign_test_power.py",
    "work/v7_context_bound_history_pair_protocol.py",
    "work/negative_guidance_intervention.py",
    "work/verified_history_support_evidence.py",
    "work/verified_guideline_applicability.py",
    "work/executable_developmental_candidate.py",
    "work/experience_induction_guideline_selection.py",
    "work/experience_induction_target_evaluation.py",
    "work/audit_affine_support_owner_receipts.py",
    "work/audit_token_matched_representation_prompts.py",
    "work/audit_variable_mapping_history_candidates.py",
    "work/score_history_derived_relation_candidate.py",
    "work/rootless_history_boundary_campaign.py",
    "work/validate_cpu_vocab_tokenizer_service_identity.py",
    "work/cpu_vocab_tokenizer_worker.py",
    "work/cpu_vocab_tokenizer_runtime_lock_20261208.json",
    "scripts/prepare_variable_mapping_source_task.py",
    "scripts/preflight_resident_historical_examples_pair.py",
    "sentientos/config.py",
    "sentientos/developmental_model_replacement_experiment.py",
    "sentientos/developmental_history_intervention_experiment.py",
    "sentientos/objective_task_family_registry.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model.py",
    "sentientos/local_model_authority.py",
    "sentientos/local_runtime_provisioning.py",
    "sentientos/resident_developmental_cognition.py",
    "sentientos/resident_developmental_writeback.py",
    "sentientos/rootless_experimental_local_model.py",
    "sentientos/rootless_experimental_epistemic_session.py",
    "sentientos/strict_json.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/windows_handle_custody.py",
    "work/context_bound_history_v8_source_bundle.py",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _private_read(path: Path, *, maximum: int) -> bytes:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_precommit_input_symlink")
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_precommit_input_nofollow_unsupported")
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(absolute, flags)
    except OSError as exc:
        raise ValueError("v8_precommit_input_unavailable") from exc
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        try:
            parent_before = os.stat(absolute.parent, follow_symlinks=False)
        except OSError as exc:
            raise ValueError("v8_precommit_input_parent_changed") from exc
        parent_mode = stat.S_IMODE(parent_before.st_mode)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or stat.S_IMODE(before.st_mode) & 0o077
                or parent_mode & 0o077 or not stat.S_ISDIR(parent_before.st_mode)
                or before.st_size > maximum):
            raise ValueError("v8_precommit_input_not_private")
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    identity_before = (before.st_dev, before.st_ino, before.st_nlink,
        before.st_mode, before.st_size, before.st_mtime_ns,
        before.st_ctime_ns)
    identity_after = (after.st_dev, after.st_ino, after.st_nlink,
        after.st_mode, after.st_size, after.st_mtime_ns,
        after.st_ctime_ns)
    try:
        named = os.stat(absolute, follow_symlinks=False)
        parent_after = os.stat(absolute.parent, follow_symlinks=False)
    except OSError as exc:
        raise ValueError("v8_precommit_input_name_changed") from exc
    if (len(raw) > maximum or len(raw) != after.st_size
            or identity_before != identity_after
            or not stat.S_ISREG(named.st_mode) or named.st_nlink != 1
            or stat.S_IMODE(named.st_mode) & 0o077
            or (named.st_dev, named.st_ino, named.st_nlink, named.st_mode,
                named.st_size, named.st_mtime_ns, named.st_ctime_ns)
                != (after.st_dev, after.st_ino, after.st_nlink, after.st_mode,
                    after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            or not stat.S_ISDIR(parent_after.st_mode)
            or stat.S_IMODE(parent_after.st_mode) & 0o077
            or (parent_before.st_dev, parent_before.st_ino)
                != (parent_after.st_dev, parent_after.st_ino)):
        raise ValueError("v8_precommit_input_changed")
    return raw


def _object(raw: bytes, code: str) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(code)
            result[key] = value
        return result
    try:
        value = json.loads(raw.decode("utf-8", "strict"),
            object_pairs_hook=unique_object,
            parse_constant=lambda _token: (_ for _ in ()).throw(
                ValueError(code)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(code) from exc
    if not isinstance(value, dict):
        raise ValueError(code)
    return value


def _private_directory(path: Path, *, root: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_precommit_directory_symlink")
    try:
        resolved = absolute.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise ValueError("v8_precommit_directory_outside_custody") from exc
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_precommit_directory_not_private")
    return resolved


def _implementation_hashes(repository: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for relative in IMPLEMENTATION_FILES:
        source = repository / relative
        if source.is_symlink() or not source.is_file():
            raise ValueError("v8_precommit_implementation_missing")
        result[relative] = hashlib.sha256(source.read_bytes()).hexdigest()
    return result


def _write_new_private_bytes(path: Path, raw: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(path.parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def freeze(*, workspace: Path, source_plan_path: Path,
        source_roster_path: Path, source_key_path: Path,
        candidate_audit_path: Path, target_cohort_path: Path,
        output_path: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("v8_precommit_requires_posix_custody")
    workspace_absolute = Path(os.path.abspath(workspace))
    if any(parent.is_symlink()
            for parent in (workspace_absolute, *workspace_absolute.parents)):
        raise ValueError("v8_precommit_workspace_symlink")
    workspace = workspace_absolute.resolve(strict=True)
    custody_path = workspace / "sentientos-data" / "rootless-experimental"
    if any(parent.is_symlink()
            for parent in (custody_path, *custody_path.parents)):
        raise ValueError("v8_precommit_custody_symlink")
    custody = custody_path.resolve(strict=True)

    target_cohort_path = Path(os.path.abspath(target_cohort_path))
    output_path = Path(os.path.abspath(output_path))
    target_parent = _private_directory(target_cohort_path.parent, root=custody)
    output_parent = _private_directory(output_path.parent, root=custody)
    receipt_path = target_parent / "target-preparation-receipt.json"
    source_bundle_path = output_parent / (output_path.name + ".source.zip")
    if (target_parent != output_parent or target_cohort_path.exists()
            or target_cohort_path.is_symlink() or output_path.exists()
            or output_path.is_symlink() or receipt_path.exists()
            or receipt_path.is_symlink() or source_bundle_path.exists()
            or source_bundle_path.is_symlink()):
        raise ValueError("v8_precommit_output_path_invalid")

    source_plan_path = Path(os.path.abspath(source_plan_path))
    source_roster_path = Path(os.path.abspath(source_roster_path))
    source_key_path = Path(os.path.abspath(source_key_path))
    candidate_audit_path = Path(os.path.abspath(candidate_audit_path))
    for source in (source_plan_path, source_roster_path, source_key_path):
        try:
            source.resolve(strict=True).relative_to(custody)
        except (OSError, ValueError) as exc:
            raise ValueError("v8_precommit_source_outside_custody") from exc
    try:
        candidate_audit_path.resolve(strict=True).relative_to(
            workspace / "sentientos-data")
    except (OSError, ValueError) as exc:
        raise ValueError("v8_precommit_audit_outside_data") from exc

    plan_raw = _private_read(source_plan_path, maximum=8_000_000)
    roster_raw = _private_read(source_roster_path, maximum=8_000_000)
    key_raw = _private_read(source_key_path, maximum=4096)
    audit_raw = _private_read(candidate_audit_path, maximum=8_000_000)
    plan = _object(plan_raw, "v8_precommit_source_plan_invalid")
    roster = _object(roster_raw, "v8_precommit_source_roster_invalid")
    audit = _object(audit_raw, "v8_precommit_candidate_audit_invalid")
    roster_file_sha256 = hashlib.sha256(roster_raw).hexdigest()
    key_file_sha256 = "sha256:" + hashlib.sha256(key_raw).hexdigest()
    loaded_roster = _read_private_variable_mapping_roster(source_roster_path)
    key_text, loaded_key_sha256 = _read_private_variable_mapping_key(
        source_key_path)
    if (roster != loaded_roster or loaded_key_sha256 != key_file_sha256
            or plan.get("task_commitment_key_file_sha256")
                != key_file_sha256
            or audit.get("roster_key_file_sha256") != key_file_sha256):
        raise ValueError("v8_precommit_roster_key_binding_invalid")
    roster_seed = roster.get("roster_seed")
    if type(roster_seed) is not int:
        raise ValueError("v8_precommit_roster_seed_invalid")
    verify_variable_mapping_application_roster(key_text,
        roster_seed=roster_seed, roster=roster)
    plan_body = {key: value for key, value in plan.items()
        if key != "cohort_plan_digest"}
    audit_body = {key: value for key, value in audit.items()
        if key != "audit_digest"}
    slots = plan.get("source_slots")
    if (plan.get("schema_version") != PLAN_SCHEMA
            or plan.get("cohort_plan_digest") != digest(plan_body)
            or plan.get("pair_count") != PAIR_COUNT
            or plan.get("source_slot_count") != SOURCE_SLOT_COUNT
            or plan.get("inference_performed") is not False
            or plan.get("authority") is not False
            or not isinstance(slots, list) or len(slots) != SOURCE_SLOT_COUNT):
        raise ValueError("v8_precommit_source_plan_scope_invalid")
    pair_order: list[str] = []
    run_indices: dict[str, set[int]] = {}
    run_counts: dict[str, int] = {}
    for slot in slots:
        if (not isinstance(slot, dict)
                or not isinstance(slot.get("pair_id"), str)
                or type(slot.get("source_run_index")) is not int):
            raise ValueError("v8_precommit_source_slot_invalid")
        pair_id, run_index = slot["pair_id"], slot["source_run_index"]
        if pair_id not in run_indices:
            pair_order.append(pair_id)
            run_indices[pair_id] = set()
            run_counts[pair_id] = 0
        run_indices[pair_id].add(run_index)
        run_counts[pair_id] += 1
    if (len(pair_order) != PAIR_COUNT
            or any(indices != set(range(1, SOURCE_RUNS_PER_PAIR + 1))
                for indices in run_indices.values())
            or any(count != SOURCE_RUNS_PER_PAIR
                for count in run_counts.values())):
        raise ValueError("v8_precommit_source_pair_order_invalid")

    reports = audit.get("pairs")
    if (audit.get("schema_version") != AUDIT_SCHEMA
            or audit.get("audit_digest") != digest(audit_body)
            or audit.get("cohort_plan_digest") != plan["cohort_plan_digest"]
            or audit.get("roster_digest") != plan.get("roster_digest")
            or any(type(audit.get(field)) is not int for field in (
                "pair_count", "source_task_count",
                "candidate_available_count", "candidate_unavailable_count"))
            or audit.get("pair_count") != PAIR_COUNT
            or audit.get("source_task_count") != SOURCE_SLOT_COUNT
            or audit.get("candidate_available_count") != 1
            or audit.get("candidate_unavailable_count") != PAIR_COUNT - 1
            or audit.get("authority") is not False
            or audit.get("learning_established") is not False
            or audit.get("inference_performed") is not False
            or not isinstance(reports, list) or len(reports) != PAIR_COUNT):
        raise ValueError("v8_precommit_candidate_audit_binding_invalid")
    report_ids: list[str] = []
    available: list[dict[str, Any]] = []
    status_counts = {status: 0 for status in (
        UNAVAILABLE_CANDIDATE_STATUSES | AVAILABLE_CANDIDATE_STATUSES)}
    match_count = mismatch_count = unscorable_count = unusable_score_count = 0
    for row in reports:
        if (not isinstance(row, dict)
                or not isinstance(row.get("pair_id"), str)
                or type(row.get("candidate_available")) is not bool
                or not isinstance(row.get("candidate_status"), str)
                or row.get("candidate_status") not in (
                    UNAVAILABLE_CANDIDATE_STATUSES
                    | AVAILABLE_CANDIDATE_STATUSES)
                or type(row.get("candidate_matches_private_task")) is not bool
                or row.get("private_mapping_retained") is not False
                or type(row.get("source_run_count")) is not int
                or row.get("source_run_count") != SOURCE_RUNS_PER_PAIR
                or type(row.get("verified_positive_example_count")) is not int
                or type(row.get("verified_positive_distinct_input_count")) is not int
                or type(row.get("unusable_source_score_count")) is not int):
            raise ValueError("v8_precommit_candidate_report_invalid")
        pair_id = row["pair_id"]
        is_available = row["candidate_available"]
        status = row["candidate_status"]
        matches_private_task = status == "candidate_matches_task"
        status_available = status in AVAILABLE_CANDIDATE_STATUSES
        positive_count = row["verified_positive_example_count"]
        distinct_count = row["verified_positive_distinct_input_count"]
        unusable_count = row["unusable_source_score_count"]
        if (row["candidate_matches_private_task"] is not matches_private_task
                or is_available is not status_available
                or positive_count < 0 or distinct_count < 0
                or distinct_count > positive_count
                or not 0 <= unusable_count <= SOURCE_RUNS_PER_PAIR
                or (is_available and (distinct_count < 3 or unusable_count != 0))
                or (status == "insufficient_positive_support"
                    and (distinct_count >= 3 or unusable_count != 0))
                or (status in {"non_integer_affine_support",
                    "conflicting_positive_support"}
                    and (distinct_count < 3 or unusable_count != 0))
                or (status == "unscorable_source_record_unavailable"
                    and (unusable_count == 0 or positive_count != 0
                        or distinct_count != 0))):
            raise ValueError("v8_precommit_candidate_report_semantics_invalid")
        status_counts[status] += 1
        match_count += int(matches_private_task)
        mismatch_count += int(status == "candidate_differs_from_task")
        unscorable_count += int(status == "unscorable_source_record_unavailable")
        unusable_score_count += unusable_count
        report_ids.append(pair_id)
        if is_available:
            available.append(row)
    if (len(report_ids) != PAIR_COUNT
            or len(set(report_ids)) != PAIR_COUNT
            or set(report_ids) != set(pair_order)
            or len(available) != 1
            or audit.get("status_counts") != status_counts
            or type(audit.get("candidate_match_count")) is not int
            or audit.get("candidate_match_count") != match_count
            or type(audit.get("candidate_mismatch_count")) is not int
            or audit.get("candidate_mismatch_count") != mismatch_count
            or type(audit.get("unscorable_pair_count")) is not int
            or audit.get("unscorable_pair_count") != unscorable_count
            or type(audit.get("unusable_source_score_count")) is not int
            or audit.get("unusable_source_score_count") != unusable_score_count):
        raise ValueError("v8_precommit_candidate_identity_invalid")
    candidate_pair_id = available[0]["pair_id"]
    roster_pairs = roster.get("pairs")
    if (roster.get("schema_version")
            != "sentientos.variable_mapping_application_roster:v3"
            or roster.get("roster_digest") != plan.get("roster_digest")
            or not isinstance(roster_pairs, list)
            or sum(isinstance(row, dict)
                and row.get("pair_id") == candidate_pair_id
                for row in roster_pairs) != 1):
        raise ValueError("v8_precommit_candidate_roster_binding_invalid")

    repository = Path(__file__).resolve().parents[1]
    source_bundle_raw, source_manifest = build_source_archive(
        repository, IMPLEMENTATION_FILES)
    implementation_hashes = {
        row["path"]: row["sha256"] for row in source_manifest}
    if implementation_hashes != _implementation_hashes(repository):
        raise ValueError("v8_precommit_source_changed_during_capture")
    source_bundle = {
        "schema_version": SOURCE_BUNDLE_SCHEMA,
        "archive_path": str(source_bundle_path.resolve(strict=False)),
        "archive_sha256": hashlib.sha256(source_bundle_raw).hexdigest(),
        "archive_size_bytes": len(source_bundle_raw),
        "files": source_manifest,
        "manifest_digest": source_bundle_manifest_digest(source_manifest),
    }
    if len(source_bundle_raw) > MAX_ARCHIVE_BYTES:
        raise ValueError("v8_precommit_source_bundle_size_limit")
    verify_source_archive(source_bundle_raw, descriptor=source_bundle,
        expected_hashes=implementation_hashes)
    _write_new_private_bytes(source_bundle_path, source_bundle_raw)
    stored_source_bundle = _private_read(source_bundle_path,
        maximum=MAX_ARCHIVE_BYTES)
    verify_source_archive(stored_source_bundle, descriptor=source_bundle,
        expected_hashes=implementation_hashes)
    generation_seed = secrets.randbits(32)
    generation = {
        "profile": "single_owner_verified_memory_64_independent_task_blocks",
        "candidate_source_pair_id": candidate_pair_id,
        "recurring_target_count": RECURRING_TARGET_COUNT,
        "control_conditions": CONTROL_CONDITIONS,
        "control_tasks_per_condition": 1,
        "total_target_task_count": RECURRING_TARGET_COUNT + len(
            CONTROL_CONDITIONS),
        "probes_per_task": PROBE_COUNT,
        "probe_input_range_exclusive": TARGET_INPUT_RANGE,
        "probe_sampling": (
            "independent_uniform_blocks_with_replacement_across_tasks_"
            "and_without_replacement_within_task_after_source_and_prior_"
            "range_exclusions"),
        "prior_exposed_target_probe_ranges_exclusive":
            PRIOR_EXPOSED_TARGET_PROBE_RANGES,
        "support_examples_per_task": 0,
        "task_family_schema": "sentientos.affine_prediction_task_family_suite:v8",
        "response_contract_version": 3,
        "response_schema_digest": output_schema_digest_for(3),
        # Reuse the version recorded by the terminal r6 preregistration and
        # refuse execution on a different runtime. Exact v3 compatibility is
        # still an explicit pre-inference prerequisite.
        "runtime_version": "0.40.21",
        "generation_seed": generation_seed,
    }
    analysis = _analysis_plan()
    body = {
        "schema_version": SCHEMA,
        "status": STATUS,
        "workspace_path": str(workspace),
        "source_cohort_plan_path": str(source_plan_path.resolve(strict=True)),
        "source_cohort_plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "source_cohort_plan_digest": plan["cohort_plan_digest"],
        "source_pair_order": pair_order,
        "source_pair_count": PAIR_COUNT,
        "source_slot_count": SOURCE_SLOT_COUNT,
        "source_roster_path": str(source_roster_path.resolve(strict=True)),
        "source_roster_file_sha256": roster_file_sha256,
        "source_roster_digest": plan.get("roster_digest"),
        "source_key_path": str(source_key_path.resolve(strict=True)),
        "source_key_file_sha256": key_file_sha256,
        "candidate_audit_path": str(candidate_audit_path.resolve(strict=True)),
        "candidate_audit_file_sha256": hashlib.sha256(audit_raw).hexdigest(),
        "candidate_audit_digest": audit["audit_digest"],
        "audited_candidate_count": 1,
        "candidate_source_pair_id": candidate_pair_id,
        "candidate_selection_policy": "only_candidate_in_bound_source_audit",
        "target_cohort_path": str(target_cohort_path.resolve(strict=False)),
        "target_preparation_receipt_path": str(receipt_path),
        "target_generation": generation,
        "analysis_plan": analysis,
        "implementation_sha256": implementation_hashes,
        "implementation_source_bundle": source_bundle,
        "ordering_attestation": (
            "operator_asserted_frozen_before_target_generation"),
        "ordering_attestation_authenticated": False,
        "source_task_plans_read": False,
        "source_outputs_read": False,
        "candidate_records_read": False,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    result = {**body, "precommit_digest": digest(body)}
    encoded = _canonical(result) + b"\n"
    descriptor = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(output_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {
        "status": result["status"],
        "precommit_digest": result["precommit_digest"],
        "source_bundle_sha256": source_bundle["archive_sha256"],
        "source_bundle_file_count": len(source_manifest),
        "candidate_audit_digest": audit["audit_digest"],
        "candidate_source_pair_id": candidate_pair_id,
        "recurring_target_count": RECURRING_TARGET_COUNT,
        "planned_model_invocations": 2 * RECURRING_TARGET_COUNT,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("workspace", "source-plan", "source-roster", "source-key",
            "candidate-audit", "target-cohort", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = freeze(workspace=args.workspace,
        source_plan_path=args.source_plan, source_roster_path=args.source_roster,
        source_key_path=args.source_key,
        candidate_audit_path=args.candidate_audit,
        target_cohort_path=args.target_cohort, output_path=args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
