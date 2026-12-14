#!/usr/bin/env python3
"""Freeze a resident historical-examples pair without loading or invoking a model."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_strategy_inclusion_pair import (
    _LocalReceiptVerifier,
    _NoInferenceInvoker,
    _copy_without_symlinks,
    _plan_bound_identity,
    _read_receipt,
    _source_kinds_from_history,
)
from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.developmental_model_replacement_experiment import (
    ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
    ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    ObjectivePredictionTask,
    derive_rootless_task_commitment_nonces,
    verify_variable_mapping_application_roster,
    variable_mapping_application_task_set,
    rootless_integer_affine_transfer_task_pair,
)
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import (
    ResidentDevelopmentalCognitionConfig,
    ResidentDevelopmentalCognitionOwner,
    _task_family_history_examples,
    validate_historical_examples_execution_protocol,
)
from sentientos.resident_developmental_writeback import (
    DevelopmentalHistoryStore,
    ResidentDevelopmentalWritebackController,
)
from sentientos.windows_handle_custody import (
    WindowsHandleCustodyError,
    read_explicit_file,
)
from sentientos.runtime_admission import (
    AdmissionLedger,
    RuntimeAdmissionAuthority,
    RuntimeAdmissionVerifier,
)
from sentientos.world_state_board import WorldStateBoardBuilder, validate_snapshot
from work.historical_examples_intervention import (
    HistoricalExamplesPairJournal,
    _digest,
    derive_historical_examples_objective_request_bindings,
    prepare_historical_examples_pair,
    validate_historical_examples_protocol,
)
from work.negative_guidance_intervention import (
    ARMS as NEGATIVE_GUIDANCE_ARMS,
    prepare_negative_guidance_pair,
    validate_negative_guidance_execution_protocol,
    validate_negative_guidance_protocol,
)

# Response v2 adds output fields, and vector-check prompts can be especially
# dense. Keep both defaults below the source request limit so later inference
# has room for its full generation budget. This character cap is a heuristic,
# not a token count; backend prompt-token telemetry remains authoritative.
V2_DEFAULT_OWNER_PROMPT_CHAR_BUDGET = 24_000


def _generation_binding(*, invoker: Any, receipt: Mapping[str, Any],
        request_builder: Any | None) -> dict[str, Any]:
    requests = [item for item in invoker.requests
        if isinstance(getattr(item, "upstream_evidence", None), Mapping)
        and "objective_task_plan_digest" in item.upstream_evidence]
    if len(requests) != 2:
        raise ValueError("historical_examples_preview_requests_missing")
    if request_builder is None:
        generation = receipt.get("generation_config")
        if not isinstance(generation, Mapping):
            raise ValueError("historical_examples_generation_config_missing")
        source_actual = generation.get("actual_generation_parameters")
        if not isinstance(source_actual, Mapping):
            raise ValueError("historical_examples_actual_generation_parameters_missing")
        arm_configs = []
        for request in requests:
            actual = dict(source_actual)
            actual["max_new_tokens"] = min(request.budget.max_new_tokens,
                int(source_actual.get("max_new_tokens",
                    request.budget.max_new_tokens)))
            actual["temperature"] = 0
            actual["structured_output_schema"] = (
                dict(request.structured_output_schema)
                if request.structured_output_schema is not None else None)
            actual["use_model_chat_template"] = False
            arm_configs.append({**request.budget.to_dict(),
                "actual_generation_parameters": {
                    key: value for key, value in actual.items()
                    if value is not None}})
        if arm_configs[0] != arm_configs[1]:
            raise ValueError("historical_examples_generation_configs_differ")
        return arm_configs[0]
    record = request_builder.authority_map.record_for_active_identity(
        request_builder.model.active_identity,
        "resident_developmental_history_intervention_experiment")
    if record is None:
        raise ValueError("historical_examples_model_authority_record_missing")

    def arm_config(request: Any) -> dict[str, Any]:
        actual = {
            "max_new_tokens": min(request.budget.max_new_tokens,
                int(record.generation_ceilings.get("max_new_tokens",
                    request.budget.max_new_tokens))),
            "temperature": 0,
            "structured_output_schema": (dict(request.structured_output_schema)
                if request.structured_output_schema is not None else None),
            "use_model_chat_template": False,
        }
        actual = {key: value for key, value in actual.items() if value is not None}
        return {**request.budget.to_dict(),
            "actual_generation_parameters": actual}

    included, omitted = (arm_config(request) for request in requests)
    if included != omitted:
        raise ValueError("historical_examples_generation_configs_differ")
    return included


def _randomized_arm_order(assignment_seed: str) -> tuple[str, str]:
    """Assign order from a separate OS-random seed, not the task seed."""
    if (not isinstance(assignment_seed, str) or len(assignment_seed) != 64
            or any(character not in "0123456789abcdef"
                for character in assignment_seed)):
        raise ValueError("historical_examples_arm_order_seed_invalid")
    return (("examples_included", "examples_omitted")
        if int(assignment_seed[-1], 16) & 1 == 0 else
        ("examples_omitted", "examples_included"))


def _negative_guidance_arm_order(assignment_seed: str) -> tuple[str, str]:
    if (not isinstance(assignment_seed, str) or len(assignment_seed) != 64
            or any(character not in "0123456789abcdef"
                for character in assignment_seed)):
        raise ValueError("negative_guidance_arm_order_seed_invalid")
    return (NEGATIVE_GUIDANCE_ARMS if int(assignment_seed[-1], 16) & 1 == 0
        else tuple(reversed(NEGATIVE_GUIDANCE_ARMS)))


def _read_private_task_commitment_key(path: Path) -> tuple[str, str]:
    """Read a 256-bit matched-task key without following links or exposing it."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise ValueError("historical_examples_task_commitment_key_unreadable") from exc
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_size != 64
                or metadata.st_nlink != 1
                or (os.name != "nt" and metadata.st_mode & 0o077)):
            raise ValueError("historical_examples_task_commitment_key_not_private")
        raw = os.read(descriptor, 65)
        after = os.fstat(descriptor)
        if (len(raw) != 64 or after.st_size != 64
                or after.st_ino != metadata.st_ino
                or after.st_dev != metadata.st_dev
                or after.st_mtime_ns != metadata.st_mtime_ns):
            raise ValueError("historical_examples_task_commitment_key_changed")
    finally:
        os.close(descriptor)
    try:
        key = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError("historical_examples_task_commitment_key_invalid") from exc
    if len(key) != 64 or any(character not in "0123456789abcdef" for character in key):
        raise ValueError("historical_examples_task_commitment_key_invalid")
    return key, "sha256:" + hashlib.sha256(raw).hexdigest()


def _read_history_record_allowlist(path: Path
        ) -> tuple[dict[str, Any], str]:
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise ValueError("historical_examples_record_allowlist_unreadable") from exc
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1
                or metadata.st_size > 256 * 1024):
            raise ValueError("historical_examples_record_allowlist_invalid")
        raw = os.read(descriptor, metadata.st_size + 1)
        after = os.fstat(descriptor)
        if (len(raw) != metadata.st_size or after.st_size != metadata.st_size
                or after.st_ino != metadata.st_ino or after.st_dev != metadata.st_dev
                or after.st_mtime_ns != metadata.st_mtime_ns):
            raise ValueError("historical_examples_record_allowlist_changed")
    finally:
        os.close(descriptor)
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("historical_examples_record_allowlist_nonstandard_json")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("historical_examples_record_allowlist_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("historical_examples_record_allowlist_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "allowlist_digest"}
    ids = value.get("record_ids")
    digests = value.get("record_digests")
    schema = value.get("schema_version")
    valid_basis = (
        schema == "sentientos.historical_examples_record_allowlist:v1"
        and value.get("basis") ==
            "intersection_of_verified_matched_preflight_history_sets") or (
        schema == "sentientos.historical_examples_record_allowlist:v2"
        and value.get("basis") ==
            "verified_single_source_candidate_record"
        and isinstance(value.get("source_candidate_binding_digest"), str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value[
            "source_candidate_binding_digest"]) is not None) or (
        schema == "sentientos.historical_examples_record_allowlist:v3"
        and value.get("basis") ==
            "single_verified_source_feedback_record_for_pilot:v1"
        and isinstance(value.get("source_feedback_binding"), Mapping)
        and value["source_feedback_binding"].get("schema_version") ==
            "sentientos.single_source_feedback_transfer_binding:v1"
        and isinstance(value.get("source_feedback_binding_digest"), str)
        and value["source_feedback_binding_digest"] == _digest(dict(
            value["source_feedback_binding"]))
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value[
            "source_feedback_binding_digest"]) is not None) or (
        schema == "sentientos.historical_examples_record_allowlist:v4"
        and value.get("basis") ==
            "verified_multi_run_source_evaluator_feedback:v1"
        and isinstance(value.get("source_feedback_binding"), Mapping)
        and value["source_feedback_binding"].get("schema_version") ==
            "sentientos.multi_run_source_feedback_transfer_binding:v1"
        and isinstance(value.get("source_feedback_binding_digest"), str)
        and value["source_feedback_binding_digest"] == _digest(dict(
            value["source_feedback_binding"]))
        and re.fullmatch(r"sha256:[0-9a-f]{64}", value[
            "source_feedback_binding_digest"]) is not None)
    if (schema == "sentientos.historical_examples_record_allowlist:v3"
            and valid_basis):
        if not isinstance(ids, list) or not isinstance(digests, dict):
            raise ValueError(
                "historical_examples_source_feedback_allowlist_binding_invalid")
        binding_value = value.get("source_feedback_binding")
        if not isinstance(binding_value, Mapping):
            raise ValueError(
                "historical_examples_source_feedback_allowlist_binding_invalid")
        binding = binding_value
        if (len(ids) != 1
                or binding.get("source_record_id") != ids[0]
                or not isinstance(binding.get("source_record_digest"), str)
                or digests.get(ids[0]) !=
                    binding.get("source_record_digest")
                or type(binding.get("source_feedback_example_count")) is not int
                or binding.get("source_feedback_example_count", 0) <= 0
                or not isinstance(binding.get("source_feedback_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    binding["source_feedback_digest"]) is None
                or value.get("source_feedback_binding_digest") != _digest(
                    dict(binding))):
            raise ValueError(
                "historical_examples_source_feedback_allowlist_binding_invalid")
    if (schema == "sentientos.historical_examples_record_allowlist:v4"
            and valid_basis):
        binding = value["source_feedback_binding"]
        source_run_ids = binding.get("source_run_ids")
        source_task_digests = binding.get("source_task_digests")
        source_record_ids = binding.get("source_record_ids")
        source_record_digests = binding.get("source_record_digests")
        source_score_digests = binding.get("source_score_digests")
        writeback_digests = binding.get("writeback_receipt_digests")
        digest_fields = ("source_candidate_audit_digest",
            "cohort_plan_digest", "roster_digest")
        if (not isinstance(binding.get("pair_id"), str)
                or re.fullmatch(r"variable-mapping-[0-9]{2}",
                    binding["pair_id"]) is None
                or any(not isinstance(binding.get(field), str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        binding[field]) is None for field in digest_fields)
                or not isinstance(source_run_ids, list)
                or len(source_run_ids) != 3
                or any(not isinstance(item, str)
                    or re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}",
                        item) is None for item in source_run_ids)
                or len(set(source_run_ids)) != 3
                or not isinstance(source_task_digests, list)
                or len(source_task_digests) != 3
                or any(not isinstance(item, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", item) is None
                    for item in source_task_digests)
                or len(set(source_task_digests)) != 3
                or not isinstance(source_record_ids, list)
                or source_record_ids != ids
                or not isinstance(source_record_digests, dict)
                or source_record_digests != digests
                or not isinstance(source_score_digests, list)
                or len(source_score_digests) != 3
                or any(not isinstance(item, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", item) is None
                    for item in source_score_digests)
                or len(set(source_score_digests)) != 3
                or not isinstance(writeback_digests, list)
                or len(writeback_digests) != 3
                or any(not isinstance(item, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", item) is None
                    for item in writeback_digests)
                or len(set(writeback_digests)) != 3
                or binding.get("source_feedback_example_count") != 42
                or binding.get("source_feedback_distinct_input_count") != 42
                or binding.get("candidate_matches_private_task") is not True):
            raise ValueError(
                "historical_examples_source_feedback_allowlist_binding_invalid")
    if (not valid_basis
            or not isinstance(ids, list) or not 1 <= len(ids) <= 8
            or any(not isinstance(item, str) or not item.startswith("devrec-")
                for item in ids)
            or len(ids) != len(set(ids))
            or not isinstance(digests, dict) or set(digests) != set(ids)
            or any(not isinstance(item, str) or len(item) != 71
                or not item.startswith("sha256:")
                or any(char not in "0123456789abcdef" for char in item[7:])
                for item in digests.values())
            or value.get("allowlist_digest") != _digest(semantic)
            or value.get("inference_performed") is not False
            or value.get("learning_established") is not False
            or value.get("authority") is not False):
        raise ValueError("historical_examples_record_allowlist_binding_invalid")
    return value, "sha256:" + hashlib.sha256(raw).hexdigest()


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("historical_examples_record_allowlist_duplicate_key")
        value[key] = item
    return value


def _read_pinned_cycle_receipt(*, cycle_root: Path,
        source_binding: Mapping[str, Any]) -> tuple[Path, dict[str, Any]]:
    """Resolve the owner receipt only from an explicit, verified file hash.

    This supports incomplete cycle directories whose terminal summary is
    missing while preserving identity custody: the pinned receipt must match
    the preregistered run identity and the caller must bind its exact bytes.
    """
    receipt_id = source_binding.get("owner_source_receipt_id")
    expected_file_sha256 = source_binding.get(
        "owner_source_receipt_file_sha256")
    expected_identity_digest = source_binding.get(
        "owner_model_identity_digest")
    if (not isinstance(receipt_id, str)
            or re.fullmatch(r"lmrec-[0-9a-f]{24}", receipt_id) is None
            or not isinstance(expected_file_sha256, str)
            or re.fullmatch(r"[0-9a-f]{64}", expected_file_sha256) is None
            or not isinstance(expected_identity_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                expected_identity_digest) is None):
        raise ValueError("historical_examples_pinned_receipt_binding_invalid")
    receipt_root = cycle_root / "inference-custody" / "receipts"
    if receipt_root.is_symlink() or not receipt_root.is_dir():
        raise ValueError("cycle_receipt_root_unavailable")
    receipt_path = receipt_root / f"{receipt_id}.json"
    try:
        descriptor = os.open(receipt_path,
            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise ValueError("historical_examples_pinned_receipt_unreadable") from exc
    try:
        before = os.fstat(descriptor)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > 4 * 1024 * 1024):
            raise ValueError("historical_examples_pinned_receipt_invalid")
        raw = os.read(descriptor, before.st_size + 1)
        after = os.fstat(descriptor)
        if (len(raw) != before.st_size or after.st_size != before.st_size
                or after.st_ino != before.st_ino or after.st_dev != before.st_dev
                or after.st_mtime_ns != before.st_mtime_ns
                or hashlib.sha256(raw).hexdigest() != expected_file_sha256):
            raise ValueError("historical_examples_pinned_receipt_changed")
    finally:
        os.close(descriptor)
    try:
        receipt = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("historical_examples_pinned_receipt_nonstandard_json")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("historical_examples_pinned_receipt_invalid") from exc
    if not isinstance(receipt, dict):
        raise ValueError("historical_examples_pinned_receipt_invalid")
    valid, reasons = validate_receipt(receipt)
    if (not valid or receipt.get("receipt_id") != receipt_id
            or receipt.get("status") != "admitted_completed"):
        raise ValueError("historical_examples_pinned_receipt_semantics_invalid:"+
            ",".join(reasons))

    prereg_path = cycle_root / "preregistration.json"
    try:
        prereg_fd = os.open(prereg_path,
            os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as exc:
        raise ValueError("historical_examples_pinned_preregistration_unreadable") from exc
    try:
        prereg_before = os.fstat(prereg_fd)
        if (not stat.S_ISREG(prereg_before.st_mode)
                or prereg_before.st_size > 4 * 1024 * 1024):
            raise ValueError("historical_examples_pinned_preregistration_invalid")
        prereg_raw = os.read(prereg_fd, prereg_before.st_size + 1)
        prereg_after = os.fstat(prereg_fd)
        if (len(prereg_raw) != prereg_before.st_size
                or prereg_after.st_size != prereg_before.st_size
                or prereg_after.st_ino != prereg_before.st_ino
                or prereg_after.st_dev != prereg_before.st_dev
                or prereg_after.st_mtime_ns != prereg_before.st_mtime_ns):
            raise ValueError("historical_examples_pinned_preregistration_changed")
    finally:
        os.close(prereg_fd)
    try:
        prereg = json.loads(prereg_raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("historical_examples_pinned_preregistration_nonstandard_json")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("historical_examples_pinned_preregistration_invalid") from exc
    if not isinstance(prereg, dict):
        raise ValueError("historical_examples_pinned_preregistration_invalid")
    prereg_digest = prereg.get("preregistration_digest")
    prereg_body = {key: value for key, value in prereg.items()
        if key != "preregistration_digest"}
    if (not isinstance(prereg_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}", prereg_digest) is None
            or _digest(prereg_body) != "sha256:" + prereg_digest
            or prereg.get("run_id") != cycle_root.name
            or prereg.get("model_identity") != receipt.get("request", {}).get(
                "active_model_identity")
            or _digest(prereg.get("model_identity")) !=
                expected_identity_digest
            or not str(receipt.get("request", {}).get("correlation_id", ""))
                .startswith(cycle_root.name + ":")):
        raise ValueError("historical_examples_pinned_receipt_identity_mismatch")
    return receipt_path, receipt


def _source_file_sha256(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("historical_examples_source_file_invalid")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _history_probe_overlap_audit(*, history_root: Path,
        task_probe_inputs: Any) -> dict[str, Any]:
    """Measure exact probe reuse across all recursively stored history inputs."""
    if (not isinstance(task_probe_inputs, (list, tuple))
            or not task_probe_inputs
            or any(type(value) is not int for value in task_probe_inputs)
            or len(set(task_probe_inputs)) != len(task_probe_inputs)):
        raise ValueError("historical_examples_task_probe_inputs_invalid")
    records_root = history_root / "records"
    if records_root.is_symlink() or not records_root.is_dir():
        raise ValueError("historical_examples_history_records_unavailable")
    paths = sorted(records_root.glob("*.json"))
    if not paths or any(path.is_symlink() or not path.is_file() for path in paths):
        raise ValueError("historical_examples_history_records_invalid")
    historical_inputs: list[int] = []

    def collect(value: Any) -> None:
        if isinstance(value, Mapping):
            for key, item in value.items():
                if key in {"probe_input", "input"}:
                    if type(item) is not int:
                        raise ValueError(
                            "historical_examples_history_probe_input_incomplete")
                    historical_inputs.append(item)
                elif key == "probe_inputs":
                    if (not isinstance(item, (list, tuple))
                            or any(type(probe) is not int for probe in item)):
                        raise ValueError(
                            "historical_examples_history_probe_input_incomplete")
                    historical_inputs.extend(item)
                collect(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)

    for path in paths:
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(
                "historical_examples_history_record_unreadable") from exc
        if not isinstance(record, Mapping):
            raise ValueError("historical_examples_history_record_invalid")
        collect(record)

    task_set = set(task_probe_inputs)
    history_set = set(historical_inputs)
    overlap = sorted(task_set & history_set)
    audit = {
        "schema_version":
            "sentientos.historical_examples_probe_history_overlap_audit:v1",
        "scope": "all_recursive_input_and_probe_fields_in_all_history_records",
        "history_record_count": len(paths),
        "history_probe_input_occurrence_count": len(historical_inputs),
        "history_probe_input_set_digest": _digest(sorted(history_set)),
        "task_probe_count": len(task_probe_inputs),
        "task_probe_input_digest": _digest(list(task_probe_inputs)),
        "overlapping_probe_input_count": len(overlap),
        "overlapping_probe_input_digest": _digest(overlap),
        "measurement_complete": True,
        "no_exact_overlap_detected": not overlap,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    if overlap:
        raise ValueError("historical_examples_held_out_probe_overlap_detected")
    return audit


def _copy_runner_seeded_resident_cognition(source_root: Path,
        copied_root: Path) -> dict[str, str]:
    """Reproduce the history/admission/recovery boundary copied by the runner."""
    from work.rootless_history_boundary_campaign import (
        _cognition_recovery_state_boundary, _history_boundary,
        _runtime_admission_boundary)

    if source_root.is_symlink() or not source_root.is_dir():
        raise ValueError("runtime_seed_source_root_invalid")
    source_root = source_root.resolve(strict=True)
    source_history = source_root / "history"
    source_state = source_root / "state"
    destination_history = copied_root / "history"
    destination_state = copied_root / "state"
    source_history_boundary = _history_boundary(source_history)
    source_admission_boundary = _runtime_admission_boundary(
        source_history, source_history_boundary)
    source_recovery_boundary = _cognition_recovery_state_boundary(source_state)

    copied_root.mkdir(mode=0o700, parents=True, exist_ok=False)
    _copy_without_symlinks(source_history, destination_history)
    destination_state.mkdir(mode=0o700, exist_ok=False)

    if source_admission_boundary is not None:
        destination_admission_path = destination_state / "runtime_admissions.json"
        try:
            admissions, revocations = AdmissionLedger(
                source_state / "runtime_admissions.json").load()
            destination_ledger = AdmissionLedger(destination_admission_path)
            destination_ledger.save(admissions, revocations)
            if destination_ledger.load() != (admissions, revocations):
                raise ValueError("runtime_seed_admission_copy_mismatch")
        except (OSError, ValueError, RuntimeError) as exc:
            raise ValueError("runtime_seed_admission_copy_failed") from exc

    cycle_root = source_root.parent
    for row in (source_recovery_boundary or {}).get("files", ()):
        relative = Path(row["path"])
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError("runtime_seed_recovery_path_invalid")
        source = (cycle_root / relative if relative.parts[0] ==
            "inference-custody" else source_state / relative)
        destination = (copied_root.parent / relative if relative.parts[0] ==
            "inference-custody" else destination_state / relative)
        if source.is_symlink() or not source.is_file():
            raise ValueError("runtime_seed_recovery_source_invalid")
        raw = source.read_bytes()
        if (len(raw) != row["size_bytes"]
                or hashlib.sha256(raw).hexdigest() != row["sha256"]):
            raise ValueError("runtime_seed_recovery_source_changed")
        destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(raw)
        try:
            destination.chmod(0o600)
        except OSError:
            pass

    copied_history_boundary = _history_boundary(destination_history)
    copied_admission_boundary = _runtime_admission_boundary(
        destination_history, copied_history_boundary)
    copied_recovery_boundary = _cognition_recovery_state_boundary(
        destination_state)
    final_history_boundary = _history_boundary(source_history)
    final_admission_boundary = _runtime_admission_boundary(
        source_history, final_history_boundary)
    final_recovery_boundary = _cognition_recovery_state_boundary(source_state)
    if (copied_history_boundary != source_history_boundary
            or copied_admission_boundary != source_admission_boundary
            or copied_recovery_boundary != source_recovery_boundary
            or final_history_boundary != source_history_boundary
            or final_admission_boundary != source_admission_boundary
            or final_recovery_boundary != source_recovery_boundary):
        raise ValueError("runtime_seed_boundary_copy_mismatch")
    return {
        "history_boundary_digest": source_history_boundary["boundary_digest"],
        "admission_boundary_digest": (source_admission_boundary["sha256"]
            if source_admission_boundary is not None else "none"),
        "recovery_boundary_digest": (source_recovery_boundary[
            "boundary_digest"] if source_recovery_boundary is not None else "none"),
    }


def build_preflight(*, cycle_root: Path, seed: int, journal_root: Path,
        plan_path: Path | None = None, cycle_index: int = 0,
        task_family_id: str = ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
        transfer_probe_count: int = 3,
        model_identity_backend_seed: int | None = None,
        history_record_allowlist_file: Path | None = None,
        owner_prompt_char_budget: int | None = None,
        objective_task: Any | None = None,
        task_commitment_nonces: tuple[str, ...] | None = None,
        task_commitment_key_file_sha256: str | None = None,
        expected_correct_support_examples_by_run: tuple[
            tuple[tuple[int, int], ...], ...
        ] | None = None,
        expected_source_feedback_examples_by_run: tuple[
            tuple[tuple[int, int], ...], ...
        ] | None = None,
        source_feedback_run_indices: tuple[int, ...] | None = None,
        expected_support_source_task_digests: tuple[str, ...] | None = None,
        variable_mapping_roster_digest: str | None = None,
        variable_mapping_pair_id: str | None = None,
        candidate_source_binding: Mapping[str, Any] | None = None,
        allow_recomputed_campaign_source_pin_mismatch: bool = False,
        arm_order_seed: str | None = None,
        transfer_response_contract_version: int = 1,
        ablation_target: str = "raw_examples",
        prompt_preview_only: bool = False,
        runtime_seeded_preview: bool = False,
        history_prompt_identity_policy: str | None = None,
        authority_map_observed_at: str | None = None) -> dict[str, Any]:
    variable_mapping_task = (
        task_family_id == VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY)
    candidate_bound_raw_example_task = (
        variable_mapping_task and candidate_source_binding is not None)
    feedback_source_application = (
        variable_mapping_task
        and expected_source_feedback_examples_by_run is not None)
    expected_nonce_count = (
        len(expected_support_source_task_digests) + 1
        if variable_mapping_task
            and isinstance(expected_support_source_task_digests, tuple)
        else 3 if variable_mapping_task else 2)
    if (type(transfer_response_contract_version) is not int
            or transfer_response_contract_version not in {1, 2}
            or type(transfer_probe_count) is not int
            or not 1 <= transfer_probe_count <= 16
            or (task_family_id not in {
                ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
                ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
                ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY}
                and not (variable_mapping_task and objective_task is not None
                    and (expected_correct_support_examples_by_run is not None
                        or expected_source_feedback_examples_by_run is not None)
                    and expected_support_source_task_digests is not None))
            or (feedback_source_application and (
                expected_correct_support_examples_by_run is not None
                or candidate_bound_raw_example_task
                or not isinstance(expected_source_feedback_examples_by_run, tuple)
                or not 1 <= len(expected_source_feedback_examples_by_run) <= 3
                or any(type(run_examples) is not tuple or not run_examples
                    for run_examples in
                        expected_source_feedback_examples_by_run)
                or not isinstance(source_feedback_run_indices, tuple)
                or len(source_feedback_run_indices) != len(
                    expected_source_feedback_examples_by_run)
                or any(type(index) is not int or not 1 <= index <= 3
                    for index in source_feedback_run_indices)
                or len(set(source_feedback_run_indices)) !=
                    len(source_feedback_run_indices)
                or not isinstance(expected_support_source_task_digests, tuple)
                or len(expected_support_source_task_digests) != len(
                    expected_source_feedback_examples_by_run)))
            or (variable_mapping_task and transfer_probe_count != 12)
            or (variable_mapping_task and not candidate_bound_raw_example_task
                and ablation_target != ("raw_examples"
                    if feedback_source_application else
                    "correct_subset_application_instruction"))
            or (variable_mapping_task and not candidate_bound_raw_example_task and (
                task_commitment_nonces is None
                or task_commitment_key_file_sha256 is None
                or not isinstance(variable_mapping_roster_digest, str)
                or len(variable_mapping_roster_digest) != 71
                or not variable_mapping_roster_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef"
                    for character in variable_mapping_roster_digest[7:])
                or not isinstance(variable_mapping_pair_id, str)
                or not variable_mapping_pair_id.startswith(
                    "variable-mapping-")
                or len(variable_mapping_pair_id) != len("variable-mapping-00")
                or not variable_mapping_pair_id[-2:].isdigit()))
            or (task_commitment_nonces is None) !=
            (task_commitment_key_file_sha256 is None)
            or (task_commitment_nonces is not None and (
                type(task_commitment_nonces) is not tuple
                or len(task_commitment_nonces) != expected_nonce_count
                or any(not isinstance(nonce, str) or len(nonce) != 64
                    or any(character not in "0123456789abcdef"
                        for character in nonce)
                    for nonce in task_commitment_nonces)
                or len(set(task_commitment_nonces)) != expected_nonce_count))
            or task_commitment_key_file_sha256 is not None
                and (not isinstance(task_commitment_key_file_sha256, str)
                    or len(task_commitment_key_file_sha256) != 71
                    or not task_commitment_key_file_sha256.startswith("sha256:")
                    or any(character not in "0123456789abcdef"
                        for character in task_commitment_key_file_sha256[7:]))):
        raise ValueError("historical_examples_task_commitment_key_binding_invalid")
    if candidate_bound_raw_example_task:
        binding = candidate_source_binding
        required_binding_fields = {
            "schema_version", "source_candidate_audit_digest",
            "source_record_id", "source_record_digest", "source_run_id",
            "source_run_digest", "source_score_digest", "source_task_digest",
            "writeback_receipt_digest", "positive_support_digest",
            "positive_support_count", "owner_source_receipt_id",
            "owner_source_receipt_file_sha256",
            "owner_model_identity_digest", "owner_preview_file_sha256"}
        support_rows = expected_correct_support_examples_by_run
        support_rows_valid = (
            isinstance(support_rows, tuple) and len(support_rows) == 1
            and isinstance(support_rows[0], tuple)
            and all(isinstance(row, tuple) and len(row) == 2
                and all(type(value) is int for value in row)
                for row in support_rows[0]))
        if (not isinstance(support_rows, tuple) or len(support_rows) != 1
                or not isinstance(support_rows[0], tuple)):
            raise ValueError(
                "historical_examples_candidate_bound_support_invalid")
        probe_values = ((objective_task.probe_input,
            *objective_task.additional_probe_inputs)
            if isinstance(objective_task, ObjectivePredictionTask) else ())
        if (not isinstance(binding, Mapping)
                or set(binding) != required_binding_fields
                or binding.get("schema_version") !=
                    "sentientos.variable_mapping_candidate_source_binding:v1"
                or any(not isinstance(binding.get(field), str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        binding[field]) is None
                    for field in ("source_candidate_audit_digest",
                        "source_record_digest", "source_run_digest",
                        "source_score_digest", "source_task_digest",
                        "writeback_receipt_digest", "positive_support_digest"))
                or not isinstance(binding.get("source_record_id"), str)
                or re.fullmatch(r"devrec-[0-9a-f]{24}",
                    binding["source_record_id"]) is None
                or not isinstance(binding.get("source_run_id"), str)
                or re.fullmatch(r"devexp-run-[0-9a-f]{24}",
                    binding["source_run_id"]) is None
                or not isinstance(binding.get("owner_source_receipt_id"), str)
                or re.fullmatch(r"lmrec-[0-9a-f]{24}",
                    binding["owner_source_receipt_id"]) is None
                or not isinstance(binding.get(
                    "owner_source_receipt_file_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", binding[
                    "owner_source_receipt_file_sha256"]) is None
                or not isinstance(binding.get("owner_model_identity_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", binding[
                    "owner_model_identity_digest"]) is None
                or not isinstance(binding.get("owner_preview_file_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", binding[
                    "owner_preview_file_sha256"]) is None
                or type(binding.get("positive_support_count")) is not int
                or binding["positive_support_count"] < 3
                or not support_rows_valid
                or len(support_rows[0]) != binding["positive_support_count"]
                or _digest([list(row) for row in support_rows[0]]) !=
                    binding["positive_support_digest"]
                or expected_support_source_task_digests !=
                    (binding["source_task_digest"],)
                or not isinstance(objective_task, ObjectivePredictionTask)
                or objective_task.task_family_id != task_family_id
                or objective_task.requires_task_family_history is not True
                or objective_task.family_contract_version != 5
                or objective_task.response_contract_version != 1
                or transfer_response_contract_version != 1
                or transfer_probe_count != 12
                or len(probe_values) != 12
                or any(type(value) is not int or not 10_001 <= value <= 20_000
                    for value in probe_values)
                or ablation_target != "raw_examples"
                or history_record_allowlist_file is None):
            raise ValueError("historical_examples_candidate_bound_raw_task_invalid")
    if (ablation_target not in {"raw_examples", "negative_guidance", "vector_check",
            "vector_check_positive_evidence",
            "correct_subset_rule", "correct_subset_application_instruction"}
            or prompt_preview_only != (ablation_target != "raw_examples")):
        raise ValueError("historical_examples_preflight_ablation_mode_invalid")
    if (type(runtime_seeded_preview) is not bool
            or runtime_seeded_preview and (
                not prompt_preview_only
                or ablation_target not in {"vector_check",
                    "vector_check_positive_evidence"})):
        raise ValueError("historical_examples_runtime_seed_preview_invalid")
    if arm_order_seed is None:
        arm_order_seed = secrets.token_hex(32)
    arm_order = _randomized_arm_order(arm_order_seed)
    cycle_root = cycle_root.resolve(strict=True)
    if candidate_bound_raw_example_task:
        receipt_path, receipt = _read_pinned_cycle_receipt(
            cycle_root=cycle_root,
            source_binding=candidate_source_binding or {})
    else:
        receipt_path, receipt = _read_receipt(cycle_root)
    history_allowlist: dict[str, Any] | None = None
    history_allowlist_file_sha256: str | None = None
    if history_record_allowlist_file is not None:
        history_allowlist, history_allowlist_file_sha256 = (
            _read_history_record_allowlist(history_record_allowlist_file))
        if (history_allowlist.get("cycle_root_id") != cycle_root.name
                or history_allowlist.get("source_receipt_digest") !=
                    receipt.get("receipt_digest")):
            raise ValueError("historical_examples_record_allowlist_source_mismatch")
    if candidate_bound_raw_example_task:
        binding = dict(candidate_source_binding or {})
        if not isinstance(objective_task, ObjectivePredictionTask):
            raise ValueError(
                "historical_examples_candidate_bound_raw_task_invalid")
        if (history_allowlist is None
                or history_allowlist.get("schema_version") !=
                    "sentientos.historical_examples_record_allowlist:v2"
                or history_allowlist.get("source_candidate_binding_digest")
                    != _digest(binding)
                or history_allowlist.get("task_digest") !=
                    objective_task.public_descriptor().get("task_digest")
                or history_allowlist.get("record_ids") != [
                    binding["source_record_id"]]
                or history_allowlist.get("record_digests") != {
                    binding["source_record_id"]:
                        binding["source_record_digest"]}):
            raise ValueError(
                "historical_examples_candidate_source_allowlist_mismatch")
    expected_support_record_count = len(
        expected_correct_support_examples_by_run
        or expected_source_feedback_examples_by_run or ())
    if variable_mapping_task and (history_allowlist is None
            or len(history_allowlist["record_ids"])
                != expected_support_record_count):
        raise ValueError(
            "variable_mapping_pair_local_support_record_count_mismatch")
    request = receipt.get("request")
    if not isinstance(request, Mapping):
        raise ValueError("historical_examples_source_receipt_request_missing")
    identity_override = None
    request_builder = None
    plan_binding = None
    if plan_path is not None:
        identity_override, request_builder, plan_binding = _plan_bound_identity(
            plan_path, cycle_index,
            backend_seed=model_identity_backend_seed,
            allow_recomputed_campaign_source_pin_mismatch=
                allow_recomputed_campaign_source_pin_mismatch,
            authority_map_observed_at=authority_map_observed_at)
    elif authority_map_observed_at is not None:
        raise ValueError("authority_map_observation_time_requires_plan")
    elif model_identity_backend_seed is not None:
        raise ValueError("model_identity_backend_seed_requires_campaign_plan")
    identity = (identity_override if identity_override is not None
        else request.get("active_model_identity"))
    if not isinstance(identity, Mapping) or not identity:
        raise ValueError("historical_examples_model_identity_missing")
    generation = receipt.get("generation_config")
    if not isinstance(generation, Mapping):
        raise ValueError("historical_examples_generation_config_missing")
    source_max_input_chars = generation.get("max_input_chars")
    timeout_seconds = generation.get("timeout_seconds")
    if (type(source_max_input_chars) is not int
            or not 1024 <= source_max_input_chars <= 48_000
            or type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 300):
        raise ValueError("historical_examples_generation_bounds_invalid")
    if owner_prompt_char_budget is None:
        owner_prompt_char_budget = (
            min(source_max_input_chars, V2_DEFAULT_OWNER_PROMPT_CHAR_BUDGET)
            if (transfer_response_contract_version == 2
                or ablation_target in {"vector_check", "vector_check_positive_evidence",
                    "correct_subset_application_instruction"}) else
            source_max_input_chars)
    if (type(owner_prompt_char_budget) is not int
            or not 1024 <= owner_prompt_char_budget <= source_max_input_chars):
        raise ValueError("historical_examples_owner_prompt_char_budget_invalid")

    source_root = cycle_root / "resident-cognition"
    with tempfile.TemporaryDirectory(prefix="sentientos-historical-examples-") as temp:
        copied_root = Path(temp) / "resident-cognition"
        runtime_seed_boundaries = None
        if runtime_seeded_preview:
            runtime_seed_boundaries = _copy_runner_seeded_resident_cognition(
                source_root, copied_root)
        else:
            _copy_without_symlinks(source_root, copied_root)
        history_root = copied_root / "history"
        state_root = copied_root / "state"
        config = ResidentDevelopmentalCognitionConfig(
            history_root=history_root, state_root=state_root,
            allowed_source_kinds=_source_kinds_from_history(history_root),
            max_selected_facts=32, max_retrieved_records=8,
            comparison_enabled=True, enabled=True,
            max_inference_timeout_seconds=timeout_seconds,
            max_inference_input_chars=owner_prompt_char_budget,
            ordinary_chat_correct_subset_affine_hypothesis_enabled=(
                ablation_target in {"correct_subset_rule",
                    "correct_subset_application_instruction"}))
        ledger = AdmissionLedger(state_root / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(
            history_root=history_root,
            admission_verifier=RuntimeAdmissionVerifier(
                definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        if history_allowlist is not None:
            for record_id in history_allowlist["record_ids"]:
                source_record = writeback.store.get(record_id)
                if source_record.record_digest != history_allowlist[
                        "record_digests"][record_id]:
                    raise ValueError(
                        "historical_examples_record_allowlist_record_digest_mismatch")
        invoker = _NoInferenceInvoker(request,
            identity_override=identity_override, request_builder=request_builder)
        owner = ResidentDevelopmentalCognitionOwner(config=config,
            writeback=writeback,
            admission_authority=RuntimeAdmissionAuthority(
                definitions=definitions, ledger=ledger),
            invoker=invoker, current_sequence=ledger.current_sequence,
            invocation_receipt_verifier=_LocalReceiptVerifier(cycle_root))
        owner.include_correct_subset_application_instruction = (
            ablation_target == "correct_subset_application_instruction")
        if variable_mapping_task:
            generated_task = objective_task
            if not isinstance(generated_task, ObjectivePredictionTask):
                raise ValueError(
                    "variable_mapping_objective_task_contract_invalid")
            if type(generated_task) is not ObjectivePredictionTask:
                raise ValueError(
                    "variable_mapping_objective_task_contract_invalid")
            if (generated_task.task_family_id !=
                        VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
                    or generated_task.requires_task_family_history is not True
                    or generated_task.family_contract_version != (
                        7 if feedback_source_application else 5)
                    or (feedback_source_application and (
                        not isinstance(generated_task.recurrence_context_id, str)
                        or generated_task.recurrence_context_status != "stable"))
                    or generated_task.history_task_family_ids
                    or type(generated_task.multiplier) is not int
                    or generated_task.multiplier not in {-3, -2, -1, 1, 2, 3}
                    or type(generated_task.offset) is not int
                    or not -15 <= generated_task.offset <= 15
                    or len((generated_task.probe_input,
                        *generated_task.additional_probe_inputs)) != 12
                    or any(type(value) is not int
                        or not (10_001 <= value <= 20_000
                            if candidate_bound_raw_example_task else
                            100 <= value <= 10_000) for value in (
                        generated_task.probe_input,
                        *generated_task.additional_probe_inputs))
                    or len(set((generated_task.probe_input,
                        *generated_task.additional_probe_inputs))) != 12):
                raise ValueError(
                    "variable_mapping_objective_task_contract_invalid")
        else:
            generated_task = rootless_integer_affine_transfer_task_pair(seed,
                task_family_id=task_family_id,
                transfer_probe_count=transfer_probe_count,
                transfer_response_contract_version=transfer_response_contract_version,
                commitment_nonces=task_commitment_nonces)[1]
        if history_prompt_identity_policy is not None:
            if history_prompt_identity_policy != (
                    "matched_cross_model_identity_omitted:v1"):
                raise ValueError(
                    "historical_examples_prompt_identity_policy_invalid")
            if objective_task is None:
                generated_task = replace(generated_task,
                    history_prompt_identity_policy=history_prompt_identity_policy)
            elif objective_task.public_descriptor().get(
                    "history_prompt_identity_policy") != history_prompt_identity_policy:
                raise ValueError(
                    "historical_examples_prompt_identity_policy_task_mismatch")
        if (objective_task is not None
                and (not callable(getattr(objective_task, "specification", None))
                    or objective_task.specification()
                        != generated_task.specification()
                    or task_commitment_nonces is not None
                        and getattr(objective_task, "commitment_nonce", None)
                            != task_commitment_nonces[-1 if variable_mapping_task
                                else 1])):
            raise ValueError("historical_examples_task_seed_binding_mismatch")
        task = objective_task if objective_task is not None else generated_task
        if getattr(task, "response_contract_version", 1) != \
                transfer_response_contract_version:
            raise ValueError("historical_examples_response_contract_mismatch")
        commitment_evidence = ({
            "candidate_source_binding": dict(candidate_source_binding or {}),
            "candidate_source_binding_digest": _digest(dict(
                candidate_source_binding or {})),
            "task_factory_source_sha256": _source_file_sha256(
                Path(__file__).resolve().parents[1]
                / "sentientos/developmental_model_replacement_experiment.py"),
            "preflight_source_sha256": _source_file_sha256(Path(__file__)),
            "resident_cognition_source_sha256": _source_file_sha256(
                Path(__file__).resolve().parents[1]
                / "sentientos/resident_developmental_cognition.py"),
        } if candidate_bound_raw_example_task else
        {} if task_commitment_nonces is None else {
            "task_commitment_key_file_sha256": task_commitment_key_file_sha256,
            **({"source_evidence_regime":
                    "verified_source_evaluator_feedback",
                "source_feedback_roster_digest": _digest({
                    "roster_digest": variable_mapping_roster_digest,
                    "source_task_digests": list(
                        expected_support_source_task_digests or ()),
                    **({"source_run_indices": list(
                        source_feedback_run_indices)}
                        if source_feedback_run_indices is not None
                            and len(source_feedback_run_indices) < 3 else {})})}
                if feedback_source_application else {}),
            **({"variable_mapping_roster_digest":
                variable_mapping_roster_digest}
                if variable_mapping_task else {}),
            **({"variable_mapping_pair_id": variable_mapping_pair_id}
                if variable_mapping_task else {}),
            **({"variable_mapping_support_task_digest_set": _digest({
                "task_digests": sorted(
                    expected_support_source_task_digests or ())})}
                if variable_mapping_task else {}),
            "task_factory_source_sha256": _source_file_sha256(
                Path(__file__).resolve().parents[1]
                / "sentientos/developmental_model_replacement_experiment.py"),
            "preflight_source_sha256": _source_file_sha256(Path(__file__)),
            "resident_cognition_source_sha256": _source_file_sha256(
                Path(__file__).resolve().parents[1]
                / "sentientos/resident_developmental_cognition.py"),
            "task_commitment_nonce_pair_digest": _digest({
                "schema_version": (
                    "sentientos.variable_mapping_task_commitment_set:v3"
                    if variable_mapping_task
                        and len(task_commitment_nonces) == 2 else
                    "sentientos.variable_mapping_task_commitment_set:v2"
                    if variable_mapping_task
                        and len(task_commitment_nonces) == 4 else
                    "sentientos.variable_mapping_task_commitment_set:v1"
                    if variable_mapping_task else
                    "sentientos.matched_task_commitment_pair:v1"),
                "task_generation_seed": seed,
                "task_family_id": task_family_id,
                **({"source_run_indices": list(
                        source_feedback_run_indices or ()),
                    "support_run_nonces": list(task_commitment_nonces[:-1]),
                    "held_out_nonce": task_commitment_nonces[-1]}
                    if variable_mapping_task
                        and len(task_commitment_nonces) == 2 else
                    {"support_run_nonces": list(task_commitment_nonces[:-1]),
                    "held_out_nonce": task_commitment_nonces[-1]}
                    if variable_mapping_task
                        and len(task_commitment_nonces) == 4 else
                    {"support_run_1_nonce": task_commitment_nonces[0],
                        "support_run_2_nonce": task_commitment_nonces[1],
                        "held_out_nonce": task_commitment_nonces[2]}
                    if variable_mapping_task else {
                        "acquisition_nonce": task_commitment_nonces[0],
                        "transfer_nonce": task_commitment_nonces[1]}),
            }),
        })
        task_descriptor = task.public_descriptor()
        if not isinstance(task_descriptor, Mapping):
            raise ValueError("historical_examples_task_description_invalid")
        if (history_allowlist is not None
                and history_allowlist.get("task_digest") !=
                    task_descriptor.get("task_digest")):
            raise ValueError("historical_examples_record_allowlist_task_mismatch")
        probe_overlap_audit = _history_probe_overlap_audit(
            history_root=history_root,
            task_probe_inputs=task_descriptor.get("probe_inputs"))
        snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
            2026, 11, 23, tzinfo=timezone.utc)).build((),
                manifest_id="resident-historical-examples-cpu-preflight")
        if not validate_snapshot(snapshot).valid:
            raise ValueError("historical_examples_synthetic_snapshot_invalid")
        preview = owner.preview_objective_historical_examples_pair(
            snapshot=snapshot,
            tick_id=f"historical-examples-cpu-preflight-{seed}",
            objective_task=task, ablation_target=ablation_target,
            history_record_allowlist=(tuple(history_allowlist["record_ids"])
                if history_allowlist is not None else None),
            require_candidate_relation_matches_task=(
                variable_mapping_task and not candidate_bound_raw_example_task),
            expected_correct_support_examples_by_run=(
                expected_correct_support_examples_by_run
                if variable_mapping_task and not candidate_bound_raw_example_task
                else None),
            expected_source_feedback_examples_by_run=(
                expected_source_feedback_examples_by_run
                if feedback_source_application else None),
            expected_support_source_task_digests=(
                expected_support_source_task_digests
                if variable_mapping_task and not candidate_bound_raw_example_task
                else None),
            allow_single_run_source_feedback_pilot=(
                feedback_source_application
                and len(expected_source_feedback_examples_by_run or ()) == 1))
        if history_allowlist is not None:
            ablation = preview.get({"raw_examples": "historical_examples_prompt_ablation",
                "negative_guidance": "historical_negative_guidance_ablation",
                "vector_check": "affine_vector_check_ablation",
                "vector_check_positive_evidence": "affine_vector_check_ablation",
                "correct_subset_rule": "correct_subset_affine_rule_ablation",
                "correct_subset_application_instruction":
                    "correct_subset_application_instruction_ablation"}[ablation_target])
            selected_ids = (ablation.get("selected_record_ids")
                if isinstance(ablation, Mapping) else None)
            selected_digests = (ablation.get("selected_record_digests")
                if isinstance(ablation, Mapping) else None)
            if (not isinstance(selected_ids, list)
                    or set(selected_ids) != set(history_allowlist["record_ids"])
                    or len(selected_ids) != len(history_allowlist["record_ids"])
                    or not isinstance(selected_digests, list)
                    or dict(zip(selected_ids, selected_digests, strict=True))
                        != history_allowlist["record_digests"]):
                raise ValueError(
                    "historical_examples_record_allowlist_selection_mismatch")
        generation_config = _generation_binding(invoker=invoker,
            receipt=receipt, request_builder=request_builder)
        generation_config_digest = "sha256:" + digest_payload(generation_config)

    descriptor = task.public_descriptor()
    specification = task.specification()
    if not isinstance(descriptor, Mapping) or not isinstance(specification, Mapping):
        raise ValueError("historical_examples_task_description_invalid")
    if prompt_preview_only:
        ablation = preview.get({
            "raw_examples": "historical_examples_prompt_ablation",
            "negative_guidance": "historical_negative_guidance_ablation",
            "vector_check": "affine_vector_check_ablation",
            "vector_check_positive_evidence": "affine_vector_check_ablation",
            "correct_subset_rule": "correct_subset_affine_rule_ablation",
            "correct_subset_application_instruction":
                "correct_subset_application_instruction_ablation",
        }[ablation_target])
        if not isinstance(ablation, Mapping):
            raise ValueError("negative_guidance_preflight_ablation_missing")
        journal = HistoricalExamplesPairJournal(
            store=DevelopmentalExperimentStore(journal_root))
        private_task_plan_digest = journal.persist_private_task_plan(
            objective_task=task)
        probes = descriptor.get("probe_inputs")
        multiplier = specification.get("multiplier")
        offset = specification.get("offset")
        if (not isinstance(probes, (list, tuple))
                or type(multiplier) is not int or type(offset) is not int):
            raise ValueError("negative_guidance_answer_key_invalid")
        answer_key = {_digest({
            "schema_version": "sentientos.objective_probe_binding:v1",
            "task_digest": descriptor["task_digest"],
            "probe_index": index, "probe_input": probe,
        }): multiplier * probe + offset for index, probe in enumerate(probes)}
        if set(answer_key) != set(preview.get("probe_binding_digests", ())):
            raise ValueError("negative_guidance_answer_key_binding_mismatch")
        identity_digest = "sha256:" + digest_payload(dict(identity))
        if ablation_target in {"vector_check", "vector_check_positive_evidence"}:
            if (identity_digest != preview["target_model_identity_digest"]
                    or preview["changed_context_fields"] != ["instruction"]):
                raise ValueError("vector_check_owner_binding_mismatch")
            vector_arms = ("vector_check_present", "vector_check_omitted")
            if arm_order[0] == "examples_omitted":
                vector_arms = (vector_arms[1], vector_arms[0])
            # Keep the full protocols, which include the probe inputs, inside the owner.
            # Verify the public digests by rebuilding from the journaled private task.
            arm_bindings = {arm: {key: row[key] for key in ("execution_tick_id",
                "protocol_digest", "objective_task_plan_digest")}
                for arm, row in preview["owner_protocols"].items()}
            return {
                "schema_version": (
                    "sentientos.resident_vector_check_prompt_preview:v2"
                    if owner_prompt_char_budget != source_max_input_chars else
                    "sentientos.resident_vector_check_prompt_preview:v1"),
                "cycle_root_id": cycle_root.name, "source_receipt_digest": receipt["receipt_digest"],
                "source_model_identity_digest": identity_digest, "task_generation_seed": seed,
                "arm_order_seed": arm_order_seed, "arm_order": list(vector_arms),
                "task_family_id": descriptor["task_family_id"], "task_digest": descriptor["task_digest"],
                "transfer_probe_count": len(probes), "private_task_plan_digest": private_task_plan_digest,
                "answer_key_digest": _digest(answer_key), "generation_config_digest": generation_config_digest,
                **({"owner_prompt_char_budget": owner_prompt_char_budget,
                    "source_max_input_chars": source_max_input_chars}
                    if owner_prompt_char_budget != source_max_input_chars else {}),
                "held_out_probe_overlap_audit": probe_overlap_audit, **commitment_evidence,
                "pair_preview_digest": preview["pair_preview_digest"], "owner_protocol_bindings": arm_bindings,
                "snapshot_digest": preview["snapshot_digest"], "probe_binding_digests": preview["probe_binding_digests"],
                "preview_request_digests": preview["preview_request_digests"],
                "invocation_prompt_digests": preview["invocation_prompt_digests"],
                "affine_vector_check_ablation": dict(ablation),
                **({"preview_state_seed_posture": "runner_history_seed_v1",
                    "runtime_seed_boundary_digests": runtime_seed_boundaries}
                    if runtime_seeded_preview else {}),
                "runtime_condition_created": False, "model_loaded": False, "model_invoked": False,
                "inference_performed": False, "learning_established": False, "authority": False,
            }
        if ablation_target == "correct_subset_rule":
            if (identity_digest != preview["target_model_identity_digest"]
                    or preview["changed_context_fields"] != ["developmental_history"]
                    or preview.get("hypothesis_values_retained") is not False):
                raise ValueError("correct_subset_rule_owner_binding_mismatch")
            correct_subset_arms = (
                "correct_subset_rule_present", "correct_subset_rule_omitted")
            if arm_order[0] == "examples_omitted":
                correct_subset_arms = (correct_subset_arms[1], correct_subset_arms[0])
            arm_bindings = {arm: {key: row[key] for key in ("execution_tick_id",
                "protocol_digest", "objective_task_plan_digest")}
                for arm, row in preview["owner_protocols"].items()}
            return {
                "schema_version": "sentientos.resident_correct_subset_rule_prompt_preview:v1",
                "cycle_root_id": cycle_root.name,
                "source_receipt_digest": receipt["receipt_digest"],
                "source_model_identity_digest": identity_digest,
                "task_generation_seed": seed,
                "arm_order_seed": arm_order_seed,
                "arm_order": list(correct_subset_arms),
                "task_family_id": descriptor["task_family_id"],
                "task_digest": descriptor["task_digest"],
                "transfer_probe_count": len(probes),
                "private_task_plan_digest": private_task_plan_digest,
                "answer_key_digest": _digest(answer_key),
                "generation_config_digest": generation_config_digest,
                **({"owner_prompt_char_budget": owner_prompt_char_budget,
                    "source_max_input_chars": source_max_input_chars}
                    if owner_prompt_char_budget != source_max_input_chars else {}),
                "held_out_probe_overlap_audit": probe_overlap_audit,
                **commitment_evidence,
                "pair_preview_digest": preview["pair_preview_digest"],
                "owner_protocol_bindings": arm_bindings,
                "snapshot_digest": preview["snapshot_digest"],
                "probe_binding_digests": preview["probe_binding_digests"],
                "preview_request_digests": preview["preview_request_digests"],
                "invocation_prompt_digests": preview["invocation_prompt_digests"],
                "correct_subset_affine_rule_ablation": dict(ablation),
                "runtime_condition_created": False,
                "model_loaded": False,
                "model_invoked": False,
                "inference_performed": False,
                "learning_established": False,
                "authority": False,
            }
        if ablation_target == "correct_subset_application_instruction":
            if (identity_digest != preview["target_model_identity_digest"]
                    or preview["changed_context_fields"] != ["instruction"]
                    or preview.get("hypothesis_values_retained") is not False
                    or preview.get("hypothesis_count") != 1):
                raise ValueError(
                    "correct_subset_application_owner_binding_mismatch")
            application_arms = (
                "application_instruction_present", "application_instruction_omitted")
            if arm_order[0] == "examples_omitted":
                application_arms = (application_arms[1], application_arms[0])
            arm_bindings = {arm: {key: row[key] for key in (
                "execution_tick_id", "protocol_digest",
                "objective_task_plan_digest")}
                for arm, row in preview["owner_protocols"].items()}
            return {
                "schema_version":
                    "sentientos.resident_correct_subset_application_prompt_preview:v1",
                "cycle_root_id": cycle_root.name,
                "source_receipt_digest": receipt["receipt_digest"],
                "source_model_identity_digest": identity_digest,
                "task_generation_seed": seed,
                "arm_order_seed": arm_order_seed,
                "arm_order": list(application_arms),
                "task_family_id": descriptor["task_family_id"],
                "task_digest": descriptor["task_digest"],
                "transfer_probe_count": len(probes),
                "private_task_plan_digest": private_task_plan_digest,
                "answer_key_digest": _digest(answer_key),
                "generation_config_digest": generation_config_digest,
                **({"owner_prompt_char_budget": owner_prompt_char_budget,
                    "source_max_input_chars": source_max_input_chars}
                    if owner_prompt_char_budget != source_max_input_chars else {}),
                "held_out_probe_overlap_audit": probe_overlap_audit,
                **commitment_evidence,
                "pair_preview_digest": preview["pair_preview_digest"],
                "owner_protocol_bindings": arm_bindings,
                "snapshot_digest": preview["snapshot_digest"],
                "probe_binding_digests": preview["probe_binding_digests"],
                "preview_request_digests": preview["preview_request_digests"],
                "invocation_prompt_digests": preview["invocation_prompt_digests"],
                "correct_subset_application_instruction_ablation": dict(ablation),
                **({"candidate_relation_matches_task": True}
                    if variable_mapping_task else {}),
                **({"source_feedback_examples_match_roster": True,
                    "source_evidence_regime":
                        "verified_source_evaluator_feedback"}
                    if feedback_source_application else
                    {"score_bound_support_examples_match_roster": True}
                    if variable_mapping_task else {}),
                "runtime_condition_created": False,
                "model_loaded": False,
                "model_invoked": False,
                "inference_performed": False,
                "learning_established": False,
                "authority": False,
            }
        protocol = prepare_negative_guidance_pair(preview=preview,
            target_model_identity_digest=identity_digest,
            task_digest=descriptor["task_digest"],
            private_task_plan_digest=private_task_plan_digest,
            generation_config_digest=generation_config_digest,
            answer_key_digest=_digest(answer_key),
            held_out_probe_overlap_audit=probe_overlap_audit,
            held_out_probe_overlap_audit_digest=_digest(probe_overlap_audit),
            arm_order=_negative_guidance_arm_order(arm_order_seed))
        return {
            "schema_version":
                ("sentientos.resident_negative_guidance_prompt_preview:v4"
                    if transfer_response_contract_version == 2 else
                "sentientos.resident_negative_guidance_prompt_preview:v3"
                    if owner_prompt_char_budget != source_max_input_chars else
                    "sentientos.resident_negative_guidance_prompt_preview:v2"
                    if task_commitment_nonces is not None else
                    "sentientos.resident_negative_guidance_prompt_preview:v1"),
            "cycle_root_id": cycle_root.name,
            "source_receipt_id": receipt.get("receipt_id"),
            "source_receipt_digest": receipt.get("receipt_digest"),
            "source_model_identity_digest": identity_digest,
            "task_generation_seed": seed,
            **({"owner_prompt_char_budget": owner_prompt_char_budget,
                "source_max_input_chars": source_max_input_chars}
                if owner_prompt_char_budget != source_max_input_chars else {}),
            "arm_order_seed": arm_order_seed,
            "arm_order_policy": "independent_os_random_seed_v1",
            **commitment_evidence,
            "task_family_id": descriptor.get("task_family_id"),
            **({"transfer_probe_count": len(probes)} if len(probes) != 3 else {}),
            "task_digest": descriptor.get("task_digest"),
            **({"transfer_response_contract_version": 2}
                if transfer_response_contract_version == 2 else {}),
            "private_task_plan_digest": private_task_plan_digest,
            "answer_key_digest": _digest(answer_key),
            "history_record_ids": list(ablation["selected_record_ids"]),
            "history_record_digests": list(ablation["selected_record_digests"]),
            "pair_preview_digest": preview.get("pair_preview_digest"),
            "owner_pair_preview": json.loads(json.dumps(preview,
                sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False)),
            "historical_negative_guidance_ablation": dict(ablation),
            "negative_guidance_execution_protocol": protocol,
            "generation_config_digest": generation_config_digest,
            "held_out_probe_overlap_audit": probe_overlap_audit,
            "runtime_condition_created": False,
            "model_loaded": False,
            "model_invoked": False,
            "inference_performed": False,
            "learning_established": False,
            "authority": False,
        }

    probes = descriptor.get("probe_inputs")
    multiplier = specification.get("multiplier")
    offset = specification.get("offset")
    if (not isinstance(probes, (list, tuple)) or not probes
            or any(type(value) is not int for value in probes)
            or type(multiplier) is not int or type(offset) is not int):
        raise ValueError("historical_examples_task_answer_key_invalid")
    answer_key = {_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": descriptor["task_digest"],
        "probe_index": index, "probe_input": probe,
    }): multiplier * probe + offset for index, probe in enumerate(probes)}
    if set(answer_key) != set(preview.get("probe_binding_digests", ())):
        raise ValueError("historical_examples_probe_answer_binding_mismatch")

    identity_digest = "sha256:" + digest_payload(dict(identity))
    journal = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(journal_root))
    private_task_plan_digest = journal.persist_private_task_plan(
        objective_task=task)
    prepared = prepare_historical_examples_pair(
        target_model_identity_digest=identity_digest,
        task_digest=descriptor["task_digest"],
        generation_config_digest=generation_config_digest,
        owner_prompt_pair_preview=preview,
        answer_key=answer_key,
        private_task_plan_digest=private_task_plan_digest,
        held_out_probe_overlap_audit_digest=_digest(probe_overlap_audit),
        arm_order=arm_order)
    protocol = prepared["protocol"]
    validate_historical_examples_protocol(protocol=protocol,
        target_model_identity_digest=identity_digest,
        task_digest=descriptor["task_digest"])
    journal.persist_preflight_audit(protocol=protocol,
        audit=probe_overlap_audit)
    journal.persist_protocol(protocol=protocol)
    objective_request_bindings = (
        derive_historical_examples_objective_request_bindings(
            protocol=protocol, objective_task=task))
    return {
        "schema_version": ("sentientos.resident_historical_examples_cpu_preflight:v11"
            if owner_prompt_char_budget != source_max_input_chars else
            "sentientos.resident_historical_examples_cpu_preflight:v10"
            if authority_map_observed_at is not None else
            "sentientos.resident_historical_examples_cpu_preflight:v9"
            if model_identity_backend_seed is not None else
            "sentientos.resident_historical_examples_cpu_preflight:v8"
            if descriptor.get("history_prompt_identity_policy") is not None else
            "sentientos.resident_historical_examples_cpu_preflight:v7"
            if task_commitment_nonces is not None else
            "sentientos.resident_historical_examples_cpu_preflight:v6"),
        "arm_order_policy": "independent_os_random_seed_v1",
        "arm_order_seed": arm_order_seed,
        "cycle_root_id": cycle_root.name,
        "source_receipt_id": receipt.get("receipt_id"),
        "source_receipt_digest": receipt.get("receipt_digest"),
        "source_model_identity_digest": identity_digest,
        **({"owner_prompt_char_budget": owner_prompt_char_budget,
            "source_max_input_chars": source_max_input_chars}
            if owner_prompt_char_budget != source_max_input_chars else {}),
        **({"model_identity_backend_seed": model_identity_backend_seed}
            if model_identity_backend_seed is not None else {}),
        "source_identity_posture": (
            "reconstructed_from_verified_historical_receipt" if plan_path is None
            else "reconstructed_from_verified_campaign_plan"),
        "plan_binding": plan_binding,
        **({"authority_map_observed_at": plan_binding[
                "authority_map_observed_at"]}
            if isinstance(plan_binding, Mapping) else {}),
        "task_generation_seed": seed,
        **({"history_record_allowlist_digest":
                history_allowlist["allowlist_digest"],
            "history_record_allowlist_file_sha256":
                history_allowlist_file_sha256}
            if history_allowlist is not None else {}),
        **commitment_evidence,
        "task_family_id": descriptor.get("task_family_id"),
        "transfer_probe_count": transfer_probe_count,
        "task_digest": descriptor["task_digest"],
        **({"source_feedback_examples_match_roster": True,
            "source_evidence_regime":
                "verified_source_evaluator_feedback"}
            if feedback_source_application else {}),
        **({"history_prompt_identity_policy": descriptor[
            "history_prompt_identity_policy"]}
            if descriptor.get("history_prompt_identity_policy") is not None else {}),
        "held_out_probe_overlap_audit": probe_overlap_audit,
        "snapshot_id": preview.get("snapshot_id"),
        "snapshot_digest": preview.get("snapshot_digest"),
        "owner_prompt_pair_preview_digest": preview.get("pair_preview_digest"),
        **({"history_prompt_identity_bindings_by_arm": preview[
            "history_prompt_identity_bindings_by_arm"]}
            if isinstance(preview.get(
                "history_prompt_identity_bindings_by_arm"), Mapping) else {}),
        "generation_config_digest": generation_config_digest,
        "answer_key_digest": protocol["answer_key_digest"],
        "private_task_plan_digest": private_task_plan_digest,
        "protocol_digest": protocol["protocol_digest"],
        "historical_examples_protocol": protocol,
        "objective_request_bindings_by_arm": objective_request_bindings,
        "objective_request_bindings_digest": _digest(
            objective_request_bindings),
        "protocol_persisted": True,
        "source_history_mutated": False,
        "model_loaded": False,
        "model_invoked": False,
        "inference_performed": False,
        "runtime_condition_created": False,
        "learning_established": False,
        "authority": False,
    }


def verify_preflight_report(*, cycle_root: Path, journal_root: Path,
        report_path: Path, seed: int,
        plan_path: Path | None = None, cycle_index: int = 0,
        task_family_id: str = ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
        transfer_probe_count: int | None = None,
        model_identity_backend_seed: int | None = None,
        history_record_allowlist_file: Path | None = None,
        owner_prompt_char_budget: int | None = None,
        task_commitment_nonces: tuple[str, ...] | None = None,
        task_commitment_key_file_sha256: str | None = None,
        expected_correct_support_examples_by_run: tuple[
            tuple[tuple[int, int], ...], ...
        ] | None = None,
        expected_source_feedback_examples_by_run: tuple[
            tuple[tuple[int, int], ...], ...
        ] | None = None,
        source_feedback_run_indices: tuple[int, ...] | None = None,
        expected_support_source_task_digests: tuple[str, ...] | None = None,
        variable_mapping_roster_digest: str | None = None,
        variable_mapping_pair_id: str | None = None,
        transfer_response_contract_version: int | None = None,
        history_prompt_identity_policy: str | None = None,
        authority_map_observed_at: str | None = None,
        allow_recomputed_campaign_source_pin_mismatch: bool = False
        ) -> dict[str, Any]:
    """Rebuild and compare the saved preflight from its exact private task."""
    try:
        saved = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("historical_examples_preflight_report_unreadable") from exc
    saved_transfer_probe_count = (saved.get("transfer_probe_count", 3)
        if isinstance(saved, Mapping) else 3)
    if (type(saved_transfer_probe_count) is not int
            or not 1 <= saved_transfer_probe_count <= 16
            or transfer_probe_count is not None
                and transfer_probe_count != saved_transfer_probe_count):
        raise ValueError("historical_examples_preflight_probe_count_mismatch")
    transfer_probe_count = saved_transfer_probe_count
    saved_owner_prompt_budget = (saved.get("owner_prompt_char_budget")
        if isinstance(saved, Mapping) else None)
    if (owner_prompt_char_budget is not None
            and owner_prompt_char_budget != saved_owner_prompt_budget):
        raise ValueError("historical_examples_owner_prompt_char_budget_mismatch")
    if isinstance(saved, Mapping) and saved.get("schema_version") in {
            "sentientos.resident_vector_check_prompt_preview:v1",
            "sentientos.resident_vector_check_prompt_preview:v2"}:
        saved_ablation = saved.get("affine_vector_check_ablation")
        saved_intervention = (saved_ablation.get("intervention")
            if isinstance(saved_ablation, Mapping) else None)
        journal = HistoricalExamplesPairJournal(store=DevelopmentalExperimentStore(journal_root))
        task = journal.load_private_task_plan(task_digest=saved["task_digest"],
            task_plan_digest=saved["private_task_plan_digest"])
        response_contract_version = getattr(task,
            "response_contract_version", 1)
        if (type(response_contract_version) is not int
                or response_contract_version not in {1, 2}
                or transfer_response_contract_version is not None
                    and transfer_response_contract_version
                        != response_contract_version):
            raise ValueError(
                "vector_check_prompt_preview_response_contract_mismatch")
        rebuilt = build_preflight(cycle_root=cycle_root, seed=seed, journal_root=journal_root,
            plan_path=plan_path, cycle_index=cycle_index, task_family_id=task_family_id,
            transfer_probe_count=transfer_probe_count, model_identity_backend_seed=model_identity_backend_seed,
            history_record_allowlist_file=history_record_allowlist_file,
            owner_prompt_char_budget=saved_owner_prompt_budget, objective_task=task,
            transfer_response_contract_version=response_contract_version,
            task_commitment_nonces=task_commitment_nonces, task_commitment_key_file_sha256=task_commitment_key_file_sha256,
            allow_recomputed_campaign_source_pin_mismatch=allow_recomputed_campaign_source_pin_mismatch,
            arm_order_seed=saved["arm_order_seed"],
            ablation_target=("vector_check_positive_evidence"
                if saved_intervention == "remove_only_positive_evidence_rederivation_check"
                else "vector_check"), prompt_preview_only=True,
            runtime_seeded_preview=(saved.get("preview_state_seed_posture")
                == "runner_history_seed_v1"),
            history_prompt_identity_policy=history_prompt_identity_policy,
            authority_map_observed_at=authority_map_observed_at)
        if rebuilt != saved:
            mismatched_fields = sorted(key for key in set(saved) | set(rebuilt)
                if saved.get(key) != rebuilt.get(key))
            diagnostic: dict[str, Any] = {
                "schema_version": (
                    "sentientos.vector_check_preview_reconstruction_diagnostic:v1"),
                "mismatched_fields": mismatched_fields,
                "expected_field_digests": {
                    key: _digest(saved.get(key)) for key in mismatched_fields},
                "observed_field_digests": {
                    key: _digest(rebuilt.get(key)) for key in mismatched_fields},
                "prompt_values_included": False,
                "authority": False,
            }
            expected_prompts = saved.get("invocation_prompt_digests")
            observed_prompts = rebuilt.get("invocation_prompt_digests")
            if (isinstance(expected_prompts, Mapping)
                    and isinstance(observed_prompts, Mapping)
                    and set(expected_prompts) == set(observed_prompts)
                    and all(isinstance(value, str)
                        and re.fullmatch(r"sha256:[0-9a-f]{64}", value)
                        for value in (*expected_prompts.values(),
                            *observed_prompts.values()))):
                diagnostic["per_arm_prompt_digests"] = {
                    arm: {"expected": expected_prompts[arm],
                        "observed": observed_prompts[arm]}
                    for arm in sorted(expected_prompts)}
            raise ValueError(
                "vector_check_prompt_preview_reconstruction_mismatch:" +
                json.dumps(diagnostic, sort_keys=True, separators=(",", ":")))
        return {"schema_version": "sentientos.vector_check_prompt_preview_verification:v1",
            "preflight_report_digest": _digest(saved), "pair_preview_digest": saved["pair_preview_digest"],
            "owner_prompt_pair_reconstructed": True, "held_out_probe_overlap_verified": True,
            "model_invoked": False, "learning_established": False}
    if (isinstance(saved, Mapping) and saved.get("schema_version")
            == "sentientos.resident_correct_subset_rule_prompt_preview:v1"):
        if saved.get("task_generation_seed") != seed:
            raise ValueError("correct_subset_rule_prompt_preview_seed_mismatch")
        journal = HistoricalExamplesPairJournal(
            store=DevelopmentalExperimentStore(journal_root))
        task = journal.load_private_task_plan(
            task_digest=saved["task_digest"],
            task_plan_digest=saved["private_task_plan_digest"])
        response_contract_version = getattr(task,
            "response_contract_version", 1)
        if (type(response_contract_version) is not int
                or response_contract_version not in {1, 2}
                or transfer_response_contract_version is not None
                    and transfer_response_contract_version
                        != response_contract_version):
            raise ValueError(
                "correct_subset_rule_prompt_preview_response_contract_mismatch")
        rebuilt = build_preflight(cycle_root=cycle_root, seed=seed,
            journal_root=journal_root, plan_path=plan_path,
            cycle_index=cycle_index, task_family_id=task_family_id,
            transfer_probe_count=transfer_probe_count,
            model_identity_backend_seed=model_identity_backend_seed,
            history_record_allowlist_file=history_record_allowlist_file,
            owner_prompt_char_budget=saved.get("owner_prompt_char_budget"),
            objective_task=task,
            transfer_response_contract_version=response_contract_version,
            task_commitment_nonces=task_commitment_nonces,
            task_commitment_key_file_sha256=task_commitment_key_file_sha256,
            allow_recomputed_campaign_source_pin_mismatch=
                allow_recomputed_campaign_source_pin_mismatch,
            arm_order_seed=saved["arm_order_seed"],
            ablation_target="correct_subset_rule", prompt_preview_only=True,
            history_prompt_identity_policy=history_prompt_identity_policy,
            authority_map_observed_at=authority_map_observed_at)
        if rebuilt != dict(saved):
            raise ValueError(
                "correct_subset_rule_prompt_preview_reconstruction_mismatch")
        return {
            "schema_version":
                "sentientos.correct_subset_rule_prompt_preview_verification:v1",
            "preflight_report_digest": _digest(dict(saved)),
            "pair_preview_digest": saved["pair_preview_digest"],
            "owner_prompt_pair_reconstructed": True,
            "held_out_probe_overlap_verified": True,
            "model_invoked": False,
            "learning_established": False,
        }
    if (isinstance(saved, Mapping) and saved.get("schema_version")
            == "sentientos.resident_correct_subset_application_prompt_preview:v1"):
        if saved.get("task_generation_seed") != seed:
            raise ValueError(
                "correct_subset_application_prompt_preview_seed_mismatch")
        journal = HistoricalExamplesPairJournal(
            store=DevelopmentalExperimentStore(journal_root))
        task = journal.load_private_task_plan(
            task_digest=saved["task_digest"],
            task_plan_digest=saved["private_task_plan_digest"])
        response_contract_version = getattr(task, "response_contract_version", 1)
        rebuilt = build_preflight(cycle_root=cycle_root, seed=seed,
            journal_root=journal_root, plan_path=plan_path,
            cycle_index=cycle_index, task_family_id=task_family_id,
            transfer_probe_count=transfer_probe_count,
            model_identity_backend_seed=model_identity_backend_seed,
            history_record_allowlist_file=history_record_allowlist_file,
            owner_prompt_char_budget=saved.get("owner_prompt_char_budget"),
            objective_task=task,
            transfer_response_contract_version=response_contract_version,
            task_commitment_nonces=task_commitment_nonces,
            task_commitment_key_file_sha256=task_commitment_key_file_sha256,
            expected_correct_support_examples_by_run=(
                expected_correct_support_examples_by_run),
            expected_source_feedback_examples_by_run=(
                expected_source_feedback_examples_by_run),
        source_feedback_run_indices=source_feedback_run_indices,
            expected_support_source_task_digests=(
                expected_support_source_task_digests),
            variable_mapping_roster_digest=variable_mapping_roster_digest,
            variable_mapping_pair_id=variable_mapping_pair_id,
            allow_recomputed_campaign_source_pin_mismatch=
                allow_recomputed_campaign_source_pin_mismatch,
            arm_order_seed=saved["arm_order_seed"],
            ablation_target="correct_subset_application_instruction",
            prompt_preview_only=True,
            history_prompt_identity_policy=history_prompt_identity_policy,
            authority_map_observed_at=authority_map_observed_at)
        if rebuilt != dict(saved):
            raise ValueError(
                "correct_subset_application_prompt_preview_reconstruction_mismatch")
        return {
            "schema_version":
                "sentientos.correct_subset_application_prompt_preview_verification:v1",
            "preflight_report_digest": _digest(dict(saved)),
            "pair_preview_digest": saved["pair_preview_digest"],
            "owner_prompt_pair_reconstructed": True,
            "held_out_probe_overlap_verified": True,
            "model_invoked": False,
            "learning_established": False,
        }
    if (isinstance(saved, Mapping) and saved.get("schema_version") in {
            "sentientos.resident_negative_guidance_prompt_preview:v1",
            "sentientos.resident_negative_guidance_prompt_preview:v2",
            "sentientos.resident_negative_guidance_prompt_preview:v3",
            "sentientos.resident_negative_guidance_prompt_preview:v4"}):
        if saved.get("task_generation_seed") != seed:
            raise ValueError("negative_guidance_prompt_preview_seed_mismatch")
        journal = HistoricalExamplesPairJournal(
            store=DevelopmentalExperimentStore(journal_root))
        task_digest = saved.get("task_digest")
        task_plan_digest = saved.get("private_task_plan_digest")
        if (not isinstance(task_digest, str)
                or not isinstance(task_plan_digest, str)):
            raise ValueError("negative_guidance_prompt_preview_task_binding_missing")
        task = journal.load_private_task_plan(task_digest=task_digest,
            task_plan_digest=task_plan_digest)
        saved_response_contract_version = saved.get(
            "transfer_response_contract_version", 1)
        if (type(saved_response_contract_version) is not int
                or saved_response_contract_version not in {1, 2}
                or transfer_response_contract_version is not None
                    and transfer_response_contract_version
                        != saved_response_contract_version
                or getattr(task, "response_contract_version", 1)
                    != saved_response_contract_version):
            raise ValueError("negative_guidance_response_contract_mismatch")
        protocol = saved.get("negative_guidance_execution_protocol")
        if not isinstance(protocol, Mapping):
            raise ValueError("negative_guidance_execution_protocol_missing")
        validate_negative_guidance_protocol(protocol,
            target_model_identity_digest=saved.get(
                "source_model_identity_digest"), task_digest=task_digest)
        for arm in NEGATIVE_GUIDANCE_ARMS:
            validate_negative_guidance_execution_protocol(
                protocol=protocol, objective_task=task, arm=arm,
                tick_id=protocol["owner_execution_tick_ids"][arm],
                accumulated_strategy_inclusion="included")
        saved_arm_order_seed = saved.get("arm_order_seed")
        legacy_frozen_order = saved_arm_order_seed is None
        if legacy_frozen_order:
            conditions = protocol.get("conditions")
            if conditions == list(NEGATIVE_GUIDANCE_ARMS):
                saved_arm_order_seed = "0" * 64
            elif conditions == list(reversed(NEGATIVE_GUIDANCE_ARMS)):
                saved_arm_order_seed = "0" * 63 + "1"
            else:
                raise ValueError(
                    "negative_guidance_legacy_arm_order_unreconstructable")
        rebuilt_preview = build_preflight(cycle_root=cycle_root, seed=seed,
            journal_root=journal_root, plan_path=plan_path,
            cycle_index=cycle_index, task_family_id=task_family_id,
            transfer_probe_count=transfer_probe_count,
            model_identity_backend_seed=model_identity_backend_seed,
            history_record_allowlist_file=history_record_allowlist_file,
            owner_prompt_char_budget=saved_owner_prompt_budget,
            transfer_response_contract_version=saved_response_contract_version,
            task_commitment_nonces=task_commitment_nonces,
            task_commitment_key_file_sha256=task_commitment_key_file_sha256,
            allow_recomputed_campaign_source_pin_mismatch=
                allow_recomputed_campaign_source_pin_mismatch,
            arm_order_seed=saved_arm_order_seed,
            ablation_target="negative_guidance",
            prompt_preview_only=True, objective_task=task)
        if legacy_frozen_order:
            rebuilt_preview.pop("arm_order_seed", None)
            rebuilt_preview.pop("arm_order_policy", None)
        if rebuilt_preview != dict(saved):
            raise ValueError("negative_guidance_prompt_preview_reconstruction_mismatch")
        return {"schema_version":
                "sentientos.negative_guidance_prompt_preview_verification:v1",
            "preflight_report_digest": _digest(dict(saved)),
            "pair_preview_digest": saved.get("pair_preview_digest"),
            "source_history_reconstructed": True,
            "owner_prompt_pair_reconstructed": True,
            "execution_protocol_verified": True,
            "resident_arm_bindings_verified": True,
            "held_out_probe_overlap_verified": True,
            "model_loaded": False, "model_invoked": False,
            "inference_performed": False, "learning_established": False,
            "authority": False}
    if (not isinstance(saved, Mapping)
            or saved.get("schema_version") not in {
                "sentientos.resident_historical_examples_cpu_preflight:v6",
                "sentientos.resident_historical_examples_cpu_preflight:v7",
                "sentientos.resident_historical_examples_cpu_preflight:v8",
                "sentientos.resident_historical_examples_cpu_preflight:v9",
                "sentientos.resident_historical_examples_cpu_preflight:v10",
                "sentientos.resident_historical_examples_cpu_preflight:v11"}
            or saved.get("task_generation_seed") != seed
            or not isinstance(saved.get("historical_examples_protocol"), Mapping)):
        raise ValueError("historical_examples_preflight_report_invalid")
    saved_identity_backend_seed = saved.get("model_identity_backend_seed")
    if (saved_identity_backend_seed is not None
            and (type(saved_identity_backend_seed) is not int
                or not 0 <= saved_identity_backend_seed <= 2**31 - 1)):
        raise ValueError("historical_examples_preflight_identity_backend_seed_invalid")
    if (model_identity_backend_seed is not None
            and model_identity_backend_seed != saved_identity_backend_seed):
        raise ValueError("historical_examples_preflight_identity_backend_seed_mismatch")
    model_identity_backend_seed = saved_identity_backend_seed
    request_bindings = saved.get("objective_request_bindings_by_arm")
    if (not isinstance(request_bindings, Mapping)
            or set(request_bindings) != {"examples_included", "examples_omitted"}
            or saved.get("objective_request_bindings_digest") !=
                _digest(request_bindings)):
        raise ValueError(
            "historical_examples_preflight_objective_request_bindings_invalid")
    protocol = saved["historical_examples_protocol"]
    validate_historical_examples_protocol(protocol=protocol)
    arm_order_seed = saved.get("arm_order_seed")
    if not isinstance(arm_order_seed, str) or not arm_order_seed:
        raise ValueError("historical_examples_preflight_arm_order_seed_invalid")
    if protocol.get("conditions") != list(
            _randomized_arm_order(arm_order_seed)):
        raise ValueError("historical_examples_preflight_arm_order_mismatch")
    journal = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(journal_root))
    stored_protocol = journal.load_protocol(
        protocol_digest=protocol["protocol_digest"])
    if stored_protocol != dict(protocol):
        raise ValueError("historical_examples_preflight_journal_mismatch")
    task = journal.load_task_for_protocol(
        protocol_digest=protocol["protocol_digest"])
    for arm in protocol["conditions"]:
        validate_historical_examples_execution_protocol(
            protocol=protocol, objective_task=task, arm=arm,
            tick_id=protocol["owner_execution_tick_ids"][arm])
    candidate_source_binding = saved.get("candidate_source_binding")
    reconstructed_support: tuple[tuple[tuple[int, int], ...], ...] | None = None
    reconstructed_source_feedback: tuple[
        tuple[tuple[int, int], ...], ...] | None = None
    reconstructed_source_task_digests: tuple[str, ...] | None = None
    if candidate_source_binding is not None:
        if (not isinstance(candidate_source_binding, Mapping)
                or saved.get("candidate_source_binding_digest") !=
                    _digest(dict(candidate_source_binding))
                or task_family_id != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
                or saved.get("task_family_id") != task_family_id):
            raise ValueError(
                "historical_examples_candidate_source_binding_invalid")
        source_record_id = candidate_source_binding.get("source_record_id")
        source_record_digest = candidate_source_binding.get(
            "source_record_digest")
        if (not isinstance(source_record_id, str)
                or not isinstance(source_record_digest, str)):
            raise ValueError(
                "historical_examples_candidate_source_binding_invalid")
        admitted = DevelopmentalHistoryStore(
            cycle_root / "resident-cognition" / "history").load_verified_admitted_records(
                record_digests={source_record_id: source_record_digest})
        if len(admitted) != 1:
            raise ValueError(
                "historical_examples_candidate_source_record_unavailable")
        source_record, admission_receipt = admitted[0]
        if (source_record.record_id != source_record_id
                or source_record.record_digest != source_record_digest
                or admission_receipt.receipt_digest !=
                    candidate_source_binding.get("writeback_receipt_digest")):
            raise ValueError(
                "historical_examples_candidate_source_record_binding_mismatch")
        source_experiences = _task_family_history_examples(
            source_record.candidate,
            task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY)
        if len(source_experiences) != 1:
            raise ValueError(
                "historical_examples_candidate_source_experience_invalid")
        source_experience = source_experiences[0]
        examples = source_experience.get("examples")
        if (not isinstance(examples, list) or not examples
                or any(not isinstance(row, Mapping)
                    or row.get("evaluator_correct") is not True
                    or type(row.get("probe_input")) is not int
                    or type(row.get("observed_answer")) is not int
                    for row in examples)):
            raise ValueError(
                "historical_examples_candidate_source_examples_invalid")
        support = tuple((row["probe_input"], row["observed_answer"])
            for row in examples)
        if (source_experience.get("source_run_id") !=
                candidate_source_binding.get("source_run_id")
                or source_experience.get("source_run_digest") !=
                    candidate_source_binding.get("source_run_digest")
                or source_experience.get("source_score_digest") !=
                    candidate_source_binding.get("source_score_digest")
                or source_experience.get("source_task_digest") !=
                    candidate_source_binding.get("source_task_digest")
                or len(support) != candidate_source_binding.get(
                    "positive_support_count")
                or _digest([list(row) for row in support]) !=
                    candidate_source_binding.get("positive_support_digest")):
            raise ValueError(
                "historical_examples_candidate_source_support_mismatch")
        from work.audit_variable_mapping_history_candidates import _fit_candidate
        candidate, fit_status, positive_count, distinct_count = _fit_candidate(
            list(support))
        if (candidate is None or fit_status != "consistent_candidate"
                or positive_count != len(support)
                or distinct_count != len(support)
                or candidate != (task.multiplier, task.offset)):
            raise ValueError(
                "historical_examples_candidate_source_task_mismatch")
        reconstructed_support = (support,)
        reconstructed_source_task_digests = (
            source_experience["source_task_digest"],)
    elif expected_source_feedback_examples_by_run is not None:
        if (task_family_id != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
                or saved.get("source_evidence_regime") !=
                    "verified_source_evaluator_feedback"
                or not isinstance(expected_support_source_task_digests, tuple)):
            raise ValueError(
                "historical_examples_feedback_source_binding_invalid")
        reconstructed_source_feedback = (
            expected_source_feedback_examples_by_run)
        reconstructed_source_task_digests = (
            expected_support_source_task_digests)
    rebuilt = build_preflight(cycle_root=cycle_root, seed=seed,
        journal_root=journal_root, plan_path=plan_path,
        cycle_index=cycle_index, task_family_id=task_family_id,
        transfer_probe_count=transfer_probe_count,
        model_identity_backend_seed=model_identity_backend_seed,
        history_record_allowlist_file=history_record_allowlist_file,
        owner_prompt_char_budget=saved_owner_prompt_budget,
        objective_task=task,
        task_commitment_nonces=task_commitment_nonces,
        task_commitment_key_file_sha256=task_commitment_key_file_sha256,
        expected_correct_support_examples_by_run=reconstructed_support,
        expected_source_feedback_examples_by_run=(
            reconstructed_source_feedback),
        source_feedback_run_indices=source_feedback_run_indices,
        expected_support_source_task_digests=(
            reconstructed_source_task_digests),
        variable_mapping_roster_digest=variable_mapping_roster_digest,
        variable_mapping_pair_id=variable_mapping_pair_id,
        candidate_source_binding=(dict(candidate_source_binding)
            if isinstance(candidate_source_binding, Mapping) else None),
        history_prompt_identity_policy=history_prompt_identity_policy,
        authority_map_observed_at=saved.get("authority_map_observed_at"),
        allow_recomputed_campaign_source_pin_mismatch=
            allow_recomputed_campaign_source_pin_mismatch,
        arm_order_seed=arm_order_seed,
        ablation_target=("raw_examples" if reconstructed_source_feedback
            is not None else "correct_subset_application_instruction"))
    if rebuilt != dict(saved):
        raise ValueError("historical_examples_preflight_reconstruction_mismatch")
    return {"schema_version":
            "sentientos.resident_historical_examples_preflight_verification:v7",
        "preflight_report_digest": _digest(dict(saved)),
        "protocol_digest": protocol["protocol_digest"],
        "private_task_plan_digest": protocol["private_task_plan_digest"],
        "objective_request_bindings_digest": _digest(request_bindings),
        "source_history_reconstructed": True,
        "owner_prompt_pair_reconstructed": True,
        "journal_protocol_verified": True,
        "resident_owner_protocol_gate_verified": True,
        "model_loaded": False, "model_invoked": False,
        "learning_established": False, "authority": False}


def _read_private_variable_mapping_roster(path: Path
        ) -> dict[str, Any]:
    try:
        resolved = Path(os.path.abspath(path))
        repository_root = Path(__file__).resolve().parents[1]
        if resolved == repository_root or repository_root in resolved.parents:
            raise ValueError("variable_mapping_roster_inside_repository")
        raw = read_explicit_file(resolved, max_bytes=256 * 1024,
            require_private_acl=True)
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=lambda _: (_ for _ in ()).throw(
                ValueError("variable_mapping_roster_nonstandard_json")))
    except (OSError, UnicodeError, json.JSONDecodeError,
            WindowsHandleCustodyError) as exc:
        raise ValueError("variable_mapping_roster_unreadable_or_not_private") from exc
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_roster_invalid")
    return value


def _read_private_variable_mapping_key(path: Path) -> tuple[str, str]:
    try:
        resolved = Path(os.path.abspath(path))
        repository_root = Path(__file__).resolve().parents[1]
        if resolved == repository_root or repository_root in resolved.parents:
            raise ValueError("variable_mapping_key_inside_repository")
        raw = read_explicit_file(resolved, max_bytes=64,
            require_private_acl=True)
        key = raw.decode("ascii")
    except (OSError, UnicodeError, WindowsHandleCustodyError) as exc:
        raise ValueError("variable_mapping_key_unreadable_or_not_private") from exc
    if (len(key) != 64
            or any(character not in "0123456789abcdef" for character in key)):
        raise ValueError("variable_mapping_key_invalid")
    return key, "sha256:" + hashlib.sha256(raw).hexdigest()


def _variable_mapping_task_bindings(*, master_key: str,
        roster: Mapping[str, Any], roster_seed: int, pair_id: str,
        response_contract_version: int,
        source_evaluator_feedback: bool = False,
        source_feedback_run_index: int | None = None
        ) -> tuple[ObjectivePredictionTask,
            tuple[tuple[tuple[int, int], ...], ...],
            tuple[str, ...], str, tuple[str, ...], tuple[int, ...]]:
    if roster.get("schema_version") not in {
            "sentientos.variable_mapping_application_roster:v2",
            "sentientos.variable_mapping_application_roster:v3"}:
        raise ValueError("variable_mapping_preflight_roster_version_unsupported")
    verification = verify_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, roster=roster)
    pairs = roster.get("pairs")
    if not isinstance(pairs, list):
        raise ValueError("variable_mapping_roster_pairs_invalid")
    matches = [row for row in pairs
        if isinstance(row, Mapping) and row.get("pair_id") == pair_id]
    if len(matches) != 1:
        raise ValueError("variable_mapping_roster_pair_id_invalid")
    row = matches[0]
    raw_support_inputs = row.get("support_inputs_by_run")
    raw_support_outputs = row.get("support_outputs_by_run")
    raw_probe_inputs = row.get("probe_inputs")
    raw_nonces = row.get("task_commitment_nonces")
    if (not isinstance(raw_support_inputs, list)
            or not isinstance(raw_support_outputs, list)
            or not isinstance(raw_probe_inputs, list)
            or not isinstance(raw_nonces, list)):
        raise ValueError("variable_mapping_roster_pair_fields_invalid")
    support_inputs_by_run = tuple(tuple(values)
        for values in raw_support_inputs)
    commitment_nonces = tuple(raw_nonces)
    selected_run_indices = tuple(range(1, len(support_inputs_by_run) + 1))
    if source_feedback_run_index is not None:
        if (not source_evaluator_feedback
                or type(source_feedback_run_index) is not int
                or not 1 <= source_feedback_run_index
                    <= len(support_inputs_by_run)):
            raise ValueError("variable_mapping_source_feedback_run_index_invalid")
        selected_run_indices = (source_feedback_run_index,)
        support_inputs_by_run = (
            support_inputs_by_run[source_feedback_run_index - 1],)
        commitment_nonces = (
            tuple(raw_nonces)[source_feedback_run_index - 1],
            tuple(raw_nonces)[-1])
        protocol_version = 4
    else:
        protocol_version = (3 if roster.get("schema_version") ==
            "sentientos.variable_mapping_application_roster:v3" else 2)
    recurrence_context_id = None
    family_contract_version = 5
    if source_evaluator_feedback:
        from scripts.prepare_variable_mapping_source_task import (
            _source_recurrence_context_id)
        recurrence_context_id = _source_recurrence_context_id(
            key=master_key, roster_seed=roster_seed, pair_id=pair_id)
        family_contract_version = 7
    tasks = variable_mapping_application_task_set(
        multiplier=row.get("multiplier"), offset=row.get("offset"),
        support_inputs_by_run=support_inputs_by_run,
        probe_inputs=tuple(raw_probe_inputs),
        commitment_nonces=commitment_nonces,
        response_contract_version=response_contract_version,
        protocol_version=protocol_version,
        family_contract_version=family_contract_version,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=("stable" if source_evaluator_feedback
            else None),
        source_evaluator_feedback=source_evaluator_feedback)
    expected_support_examples_by_run = tuple(
        tuple((probe_input, answer) for probe_input, answer in zip(
            raw_support_inputs[index - 1], raw_support_outputs[index - 1],
            strict=True))
        for index in selected_run_indices)
    support_task_digests = tuple(task.public_descriptor()["task_digest"]
        for task in tasks[:-1])
    return (tasks[-1], expected_support_examples_by_run,
        commitment_nonces, verification["roster_digest"],
        support_task_digests, selected_run_indices)


def build_variable_mapping_application_preflight(*, cycle_root: Path,
        seed: int, journal_root: Path, roster_file: Path,
        task_commitment_key_file: Path,
        roster_seed: int, pair_id: str,
        history_record_allowlist_file: Path,
        arm_order_seed: str | None = None,
        response_contract_version: int = 1,
        source_feedback_run_index: int | None = None,
        plan_path: Path | None = None, cycle_index: int = 0,
        model_identity_backend_seed: int | None = None,
        owner_prompt_char_budget: int | None = None,
        allow_recomputed_campaign_source_pin_mismatch: bool = False,
        source_evaluator_feedback: bool = False
        ) -> dict[str, Any]:
    """Build an owner-reconstructed pair preview from one private roster row."""
    if type(seed) is not int or not 0 < seed <= 2**32 - 1:
        raise ValueError("variable_mapping_preflight_key_binding_invalid")
    master_key, task_commitment_key_file_sha256 = (
        _read_private_variable_mapping_key(task_commitment_key_file))
    roster = _read_private_variable_mapping_roster(roster_file)
    task, expected_support, nonces, roster_digest, support_task_digests, \
        selected_run_indices = (
        _variable_mapping_task_bindings(master_key=master_key,
            roster=roster, roster_seed=roster_seed, pair_id=pair_id,
            response_contract_version=response_contract_version,
            source_evaluator_feedback=source_evaluator_feedback,
            source_feedback_run_index=source_feedback_run_index))
    return build_preflight(cycle_root=cycle_root, seed=seed,
        journal_root=journal_root, plan_path=plan_path, cycle_index=cycle_index,
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        transfer_probe_count=12,
        model_identity_backend_seed=model_identity_backend_seed,
        history_record_allowlist_file=history_record_allowlist_file,
        owner_prompt_char_budget=owner_prompt_char_budget,
        objective_task=task,
        task_commitment_nonces=nonces,
        task_commitment_key_file_sha256=task_commitment_key_file_sha256,
        expected_source_feedback_examples_by_run=(expected_support
            if source_evaluator_feedback else None),
        expected_correct_support_examples_by_run=(expected_support
            if not source_evaluator_feedback else None),
        expected_support_source_task_digests=support_task_digests,
        variable_mapping_roster_digest=roster_digest,
        variable_mapping_pair_id=pair_id,
        source_feedback_run_indices=(selected_run_indices
            if source_evaluator_feedback else None),
        allow_recomputed_campaign_source_pin_mismatch=
            allow_recomputed_campaign_source_pin_mismatch,
        arm_order_seed=arm_order_seed,
        transfer_response_contract_version=response_contract_version,
        ablation_target=("raw_examples" if source_evaluator_feedback else
            "correct_subset_application_instruction"),
        prompt_preview_only=not source_evaluator_feedback)


def verify_variable_mapping_application_preflight(*, cycle_root: Path,
        journal_root: Path, report_path: Path, seed: int,
        roster_file: Path, task_commitment_key_file: Path,
        roster_seed: int, pair_id: str,
        history_record_allowlist_file: Path,
        response_contract_version: int = 1,
        plan_path: Path | None = None, cycle_index: int = 0,
        source_feedback_run_index: int | None = None,
        model_identity_backend_seed: int | None = None,
        owner_prompt_char_budget: int | None = None,
        allow_recomputed_campaign_source_pin_mismatch: bool = False,
        source_evaluator_feedback: bool = False
        ) -> dict[str, Any]:
    """Replay a variable-mapping preview from its private roster and journals."""
    master_key, task_commitment_key_file_sha256 = (
        _read_private_variable_mapping_key(task_commitment_key_file))
    roster = _read_private_variable_mapping_roster(roster_file)
    _, expected_support, nonces, roster_digest, support_task_digests, \
        selected_run_indices = (
        _variable_mapping_task_bindings(master_key=master_key,
            roster=roster, roster_seed=roster_seed, pair_id=pair_id,
            response_contract_version=response_contract_version,
            source_evaluator_feedback=source_evaluator_feedback,
            source_feedback_run_index=source_feedback_run_index))
    return verify_preflight_report(cycle_root=cycle_root,
        journal_root=journal_root, report_path=report_path, seed=seed,
        plan_path=plan_path, cycle_index=cycle_index,
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        transfer_probe_count=12,
        model_identity_backend_seed=model_identity_backend_seed,
        history_record_allowlist_file=history_record_allowlist_file,
        owner_prompt_char_budget=owner_prompt_char_budget,
        task_commitment_nonces=nonces,
        task_commitment_key_file_sha256=task_commitment_key_file_sha256,
        expected_source_feedback_examples_by_run=(expected_support
            if source_evaluator_feedback else None),
        expected_correct_support_examples_by_run=(expected_support
            if not source_evaluator_feedback else None),
        expected_support_source_task_digests=support_task_digests,
        variable_mapping_roster_digest=roster_digest,
        variable_mapping_pair_id=pair_id,
        source_feedback_run_indices=(selected_run_indices
            if source_evaluator_feedback else None),
        transfer_response_contract_version=response_contract_version,
        allow_recomputed_campaign_source_pin_mismatch=
            allow_recomputed_campaign_source_pin_mismatch)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-root", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--cycle-index", type=int, default=0)
    parser.add_argument("--task-family", choices=(
        ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY,
        ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
        ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY,
        VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY),
        default=ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
        help="task family used for matched history and held-out probes")
    parser.add_argument("--variable-mapping-roster-file", type=Path,
        help="private roster file outside the repository for a variable-mapping pair")
    parser.add_argument("--variable-mapping-roster-seed", type=int,
        help="roster seed bound to the private variable-mapping file")
    parser.add_argument("--variable-mapping-pair-id",
        help="pair identifier within the private variable-mapping roster")
    parser.add_argument("--source-evaluator-feedback", action="store_true",
        help="preflight source tasks using verified evaluator feedback")
    parser.add_argument("--source-feedback-run-index", type=int,
        choices=(1, 2, 3),
        help="bind transfer to one preregistered source attempt")
    parser.add_argument("--transfer-probe-count", type=int,
        help="number of held-out probes per task (1 to 16; defaults to 3)")
    parser.add_argument("--transfer-response-contract-version", type=int,
        choices=(1, 2),
        help="use response v2 to report an inferred relation alongside answers")
    parser.add_argument("--model-identity-backend-seed", type=int,
        help="bind target identity to the fixed runner backend seed")
    parser.add_argument("--authority-map-observed-at",
        help="fixed aware timestamp for CPU-only authority-map parity audits")
    parser.add_argument("--history-record-allowlist-file", type=Path,
        help="digest-bound common history set from a matched parity audit")
    parser.add_argument("--owner-prompt-char-budget", type=int,
        help="cap owner history/context projection below the source request limit")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify-report", type=Path)
    parser.add_argument("--verification-output", type=Path)
    parser.add_argument("--ablation-target",
        choices=("raw_examples", "negative_guidance", "vector_check",
            "vector_check_positive_evidence",
            "correct_subset_rule", "correct_subset_application_instruction"),
        default="raw_examples")
    parser.add_argument("--prompt-preview-only", action="store_true")
    parser.add_argument("--runtime-seeded-preview", action="store_true",
        help="preview vector-check prompts from the runner's history/admission/recovery seed")
    parser.add_argument("--shared-task-commitment-key-file", type=Path,
        help="private 64-hex key reused by matched target preflights")
    parser.add_argument("--arm-order-seed",
        help="optional frozen 64-hex assignment seed for exact CPU preflight reconstruction")
    parser.add_argument("--history-prompt-identity-policy",
        choices=("matched_cross_model_identity_omitted:v1",),
        help="opt in to target-digest omission with controller identity evidence")
    parser.add_argument("--allow-recomputed-identity-recipe", action="store_true",
        help="allow the campaign planner source pin to differ only when the "+
            "current identity replay exactly matches the plan")
    args = parser.parse_args()
    if args.task_family == VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY:
        if (args.variable_mapping_roster_file is None
                or args.variable_mapping_roster_seed is None
                or args.variable_mapping_pair_id is None
                or args.shared_task_commitment_key_file is None
                or args.history_record_allowlist_file is None
                or args.ablation_target !=
                    ("raw_examples" if args.source_evaluator_feedback else
                        "correct_subset_application_instruction")
                or (args.source_feedback_run_index is not None
                    and not args.source_evaluator_feedback)
                or args.history_prompt_identity_policy is not None
                or args.authority_map_observed_at is not None
                or args.prompt_preview_only !=
                    (not args.source_evaluator_feedback)
                or (args.transfer_probe_count is not None
                    and args.transfer_probe_count != 12)):
            raise ValueError("variable_mapping_preflight_cli_arguments_invalid")
        response_version = args.transfer_response_contract_version or 1
        if args.verify_report is not None:
            result = verify_variable_mapping_application_preflight(
                cycle_root=args.cycle_root, journal_root=args.journal_root,
                report_path=args.verify_report, seed=args.seed,
                roster_file=args.variable_mapping_roster_file,
                task_commitment_key_file=args.shared_task_commitment_key_file,
                roster_seed=args.variable_mapping_roster_seed,
                pair_id=args.variable_mapping_pair_id,
                history_record_allowlist_file=
                    args.history_record_allowlist_file,
                response_contract_version=response_version,
                plan_path=args.plan, cycle_index=args.cycle_index,
                source_feedback_run_index=args.source_feedback_run_index,
                model_identity_backend_seed=args.model_identity_backend_seed,
                owner_prompt_char_budget=args.owner_prompt_char_budget,
                source_evaluator_feedback=args.source_evaluator_feedback,
                allow_recomputed_campaign_source_pin_mismatch=
                    args.allow_recomputed_identity_recipe)
            encoded = json.dumps(result, sort_keys=True, indent=2) + "\n"
            if args.verification_output is not None:
                args.verification_output.parent.mkdir(parents=True,
                    exist_ok=True)
                with args.verification_output.open("x", encoding="utf-8",
                        newline="\n") as stream:
                    stream.write(encoded)
            print(encoded, end="")
            return 0
        if args.output is None:
            raise ValueError("historical_examples_preflight_output_required")
        report = build_variable_mapping_application_preflight(
            cycle_root=args.cycle_root, seed=args.seed,
            journal_root=args.journal_root,
            roster_file=args.variable_mapping_roster_file,
            task_commitment_key_file=args.shared_task_commitment_key_file,
            roster_seed=args.variable_mapping_roster_seed,
            pair_id=args.variable_mapping_pair_id,
            history_record_allowlist_file=
                args.history_record_allowlist_file,
            arm_order_seed=args.arm_order_seed,
            response_contract_version=response_version,
            source_feedback_run_index=args.source_feedback_run_index,
            plan_path=args.plan, cycle_index=args.cycle_index,
            model_identity_backend_seed=args.model_identity_backend_seed,
            owner_prompt_char_budget=args.owner_prompt_char_budget,
            source_evaluator_feedback=args.source_evaluator_feedback,
            allow_recomputed_campaign_source_pin_mismatch=
                args.allow_recomputed_identity_recipe)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(encoded)
        summary = {key: report.get(key) for key in (
            "cycle_root_id", "task_generation_seed", "task_family_id",
            "task_digest", "variable_mapping_roster_digest",
            "variable_mapping_support_task_digest_set", "pair_preview_digest",
            "candidate_relation_matches_task",
            "score_bound_support_examples_match_roster", "model_loaded",
            "model_invoked", "inference_performed", "learning_established",
            "authority")}
        print(json.dumps(summary, sort_keys=True, indent=2))
        return 0
    task_commitment_nonces = None
    task_commitment_key_file_sha256 = None
    if args.shared_task_commitment_key_file is not None:
        master_key, task_commitment_key_file_sha256 = (
            _read_private_task_commitment_key(
                args.shared_task_commitment_key_file))
        task_commitment_nonces = derive_rootless_task_commitment_nonces(
            master_key, seed=args.seed,
            task_family_id=args.task_family)
    if args.verify_report is not None:
        result = verify_preflight_report(cycle_root=args.cycle_root,
            journal_root=args.journal_root, report_path=args.verify_report,
            seed=args.seed, plan_path=args.plan, cycle_index=args.cycle_index,
            task_family_id=args.task_family,
            transfer_probe_count=args.transfer_probe_count,
            model_identity_backend_seed=args.model_identity_backend_seed,
            history_record_allowlist_file=args.history_record_allowlist_file,
            owner_prompt_char_budget=args.owner_prompt_char_budget,
            transfer_response_contract_version=(
                args.transfer_response_contract_version),
            task_commitment_nonces=task_commitment_nonces,
            task_commitment_key_file_sha256=task_commitment_key_file_sha256,
            history_prompt_identity_policy=args.history_prompt_identity_policy,
            authority_map_observed_at=args.authority_map_observed_at,
            allow_recomputed_campaign_source_pin_mismatch=
                args.allow_recomputed_identity_recipe)
        encoded = json.dumps(result, sort_keys=True, indent=2) + "\n"
        if args.verification_output is not None:
            args.verification_output.parent.mkdir(parents=True, exist_ok=True)
            with args.verification_output.open("x", encoding="utf-8",
                    newline="\n") as stream:
                stream.write(encoded)
        print(encoded, end="")
        return 0
    if args.output is None:
        raise ValueError("historical_examples_preflight_output_required")
    report = build_preflight(cycle_root=args.cycle_root, seed=args.seed,
        journal_root=args.journal_root, plan_path=args.plan,
        cycle_index=args.cycle_index, task_family_id=args.task_family,
        transfer_probe_count=(args.transfer_probe_count
            if args.transfer_probe_count is not None else 3),
        model_identity_backend_seed=args.model_identity_backend_seed,
        ablation_target=args.ablation_target,
        history_record_allowlist_file=args.history_record_allowlist_file,
        owner_prompt_char_budget=args.owner_prompt_char_budget,
        prompt_preview_only=args.prompt_preview_only,
        runtime_seeded_preview=args.runtime_seeded_preview,
        history_prompt_identity_policy=args.history_prompt_identity_policy,
        authority_map_observed_at=args.authority_map_observed_at,
        arm_order_seed=args.arm_order_seed,
        task_commitment_nonces=task_commitment_nonces,
        task_commitment_key_file_sha256=task_commitment_key_file_sha256,
        transfer_response_contract_version=(
            args.transfer_response_contract_version or 1),
        allow_recomputed_campaign_source_pin_mismatch=
            args.allow_recomputed_identity_recipe)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    summary_fields = (("cycle_root_id", "task_generation_seed", "task_family_id",
        "task_digest", "task_commitment_key_file_sha256",
        "task_commitment_nonce_pair_digest", "task_factory_source_sha256",
        "preflight_source_sha256", "pair_preview_digest",
        "preview_state_seed_posture",
        "model_loaded", "model_invoked",
        "inference_performed", "runtime_condition_created",
        "learning_established", "authority") if args.prompt_preview_only else (
        "cycle_root_id", "task_generation_seed", "task_family_id",
        "task_digest", "task_commitment_key_file_sha256",
        "task_commitment_nonce_pair_digest", "task_factory_source_sha256",
        "preflight_source_sha256", "protocol_digest", "answer_key_digest",
        "objective_request_bindings_digest", "model_loaded", "model_invoked",
        "inference_performed", "runtime_condition_created",
        "learning_established", "authority"))
    print(json.dumps({key: report[key] for key in summary_fields
        if key in report},
        sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        print(f"preflight failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
