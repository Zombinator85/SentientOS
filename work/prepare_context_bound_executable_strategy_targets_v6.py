"""Freeze and generate fresh executable-strategy targets behind the r9 gate.

This coordinator reuses the answer-free V8 task and owner-proof builders under
a new, source-pinned range. It verifies the exact r9 score receipt against its
source-pinned raw-file SHA-256 before it creates the inner cohort precommit or
any target request, scoring key, or owner receipt. The outer precommit binds
the score receipt, all relevant implementation files, and every owner input.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import secrets
import stat
from typing import Any

from work import freeze_context_bound_history_v8_precommit as v8_freezer
from work import prepare_context_bound_history_v8_targets as v8_target_builder
from work import context_bound_experimental_execution as execution_issuer
from work.negative_guidance_intervention import digest
from work.context_bound_history_v8_source_bundle import (
    MAX_ARCHIVE_BYTES,
    SCHEMA as SOURCE_BUNDLE_SCHEMA,
    build_source_archive,
    manifest_digest as source_bundle_manifest_digest,
    verify_source_archive,
    verify_source_bundle_file,
)
from work.context_bound_history_v8_transfer_v6_profile import (
    PRIOR_EXPOSED_RANGES as V6_PRIOR_EXPOSED_RANGES,
    TARGET_INPUT_RANGE as V6_TARGET_INPUT_RANGE,
)


SCHEMA = "sentientos.context_bound_executable_strategy_targets_precommit:v6"
GATE_RECEIPT_SCHEMA = (
    "sentientos.context_bound_executable_strategy_score_gate_receipt:v6")
GENERATION_RECEIPT_SCHEMA = (
    "sentientos.context_bound_executable_strategy_target_generation_receipt:v6")
TARGET_INPUT_RANGE = list(V6_TARGET_INPUT_RANGE)
PRIOR_EXPOSED_RANGES = [
    list(bounds) for bounds in V6_PRIOR_EXPOSED_RANGES]
IMPLEMENTATION_EXTRA_FILES = (
    "work/context_bound_experimental_execution.py",
    "work/prepare_context_bound_executable_strategy_targets_v6.py",
    "work/context_bound_history_v8_transfer_v6_profile.py",
    "work/context_bound_history_v8_transfer_v6_cli.py",
    "work/context_bound_executable_strategy_transfer_design_20261209.md",
    "work/context_bound_executable_strategy_transfer_replication_v6_20261212.md",
)
TARGET_PROBE_SAMPLING = (
    "simple_random_sample_without_replacement_across_all_67_task_blocks; "
    "each_block_contains_12_unique_probes_after_source_and_prior_range_exclusions")
INPUT_NAMES = (
    "source_plan", "source_roster", "source_key", "candidate_audit",
    "score_receipt",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _strict_object(raw: bytes, error_code: str) -> dict[str, Any]:
    return v8_freezer._object(raw, error_code)


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise ValueError("executable_strategy_directory_symlink")
    resolved = absolute.resolve(strict=True)
    metadata = resolved.stat()
    if (not stat.S_ISDIR(metadata.st_mode)
            or stat.S_IMODE(metadata.st_mode) & 0o077):
        raise ValueError("executable_strategy_directory_not_private")
    return resolved


def _private_file(path: Path, *, workspace: Path,
        maximum: int = 8_000_000) -> tuple[Path, bytes, str]:
    absolute = Path(os.path.abspath(path))
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise ValueError("executable_strategy_input_symlink")
    raw = v8_freezer._private_read(absolute, maximum=maximum)
    resolved = absolute.resolve(strict=True)
    sha256 = hashlib.sha256(raw).hexdigest()
    return resolved, raw, sha256


def _source_hashes(repository: Path) -> dict[str, str]:
    result = v8_freezer._implementation_hashes(repository)
    for relative in IMPLEMENTATION_EXTRA_FILES:
        source = repository / relative
        if source.is_symlink() or not source.is_file():
            raise ValueError("executable_strategy_implementation_missing")
        result[relative] = hashlib.sha256(source.read_bytes()).hexdigest()
    return dict(sorted(result.items()))


def _output_paths(*, precommit_path: Path, target_root: Path
        ) -> dict[str, str]:
    parent = target_root.parent
    return {
        "outer_precommit_path": str(precommit_path),
        "outer_implementation_source_bundle_path": str(
            parent / (precommit_path.name + ".source.zip")),
        "inner_v8_precommit_path": str(parent / "target-precommit.json"),
        "inner_v8_template_precommit_path": str(
            parent / "target-precommit-template.json"),
        "target_cohort_path": str(target_root),
        "target_preparation_receipt_path": str(
            parent / "target-preparation-receipt.json"),
        "score_gate_receipt_path": str(
            parent / "successor-score-verification-receipt.json"),
        "generation_receipt_path": str(
            parent / "successor-target-generation-receipt.json"),
    }


def freeze_precommit(*, workspace: Path, score_receipt_path: Path,
        source_plan_path: Path, source_roster_path: Path,
        source_key_path: Path, candidate_audit_path: Path,
        target_root: Path, precommit_path: Path,
        generation_seed: int | None = None) -> dict[str, Any]:
    """Verify r9 and freeze all sources and outputs before target generation."""
    if os.name != "posix":
        raise ValueError("executable_strategy_custody_requires_posix")
    workspace = _private_directory(workspace)
    custody = _private_directory(workspace / "sentientos-data"
        / "rootless-experimental")
    data_root = _private_directory(workspace / "sentientos-data")
    target_root = Path(os.path.abspath(target_root))
    precommit_path = Path(os.path.abspath(precommit_path))
    target_parent = _private_directory(target_root.parent)
    if target_parent != _private_directory(precommit_path.parent):
        raise ValueError("executable_strategy_precommit_parent_mismatch")
    try:
        target_root.relative_to(custody)
    except ValueError as exc:
        raise ValueError("executable_strategy_target_outside_custody") from exc
    outputs = _output_paths(precommit_path=precommit_path,
        target_root=target_root)
    for output in outputs.values():
        candidate = Path(output)
        if candidate.exists() or candidate.is_symlink():
            raise ValueError("executable_strategy_output_already_exists")

    if generation_seed is None:
        generation_seed = secrets.randbits(32)
    if type(generation_seed) is not int or not 0 <= generation_seed <= 2**32 - 1:
        raise ValueError("executable_strategy_generation_seed_invalid")

    paths: dict[str, str] = {}
    input_hashes: dict[str, str] = {}
    path_map = {
        "score_receipt": score_receipt_path,
        "source_plan": source_plan_path,
        "source_roster": source_roster_path,
        "source_key": source_key_path,
        "candidate_audit": candidate_audit_path,
    }
    for name, path in path_map.items():
        resolved, _raw, sha256 = _private_file(path, workspace=workspace,
            maximum=4096 if name == "source_key" else 8_000_000)
        if name in {"source_plan", "source_roster", "source_key"}:
            try:
                resolved.relative_to(custody)
            except ValueError as exc:
                raise ValueError("executable_strategy_owner_input_outside_custody") from exc
        elif name == "candidate_audit":
            try:
                resolved.relative_to(data_root)
            except ValueError as exc:
                raise ValueError("executable_strategy_audit_outside_data") from exc
        else:
            try:
                resolved.relative_to(custody)
            except ValueError as exc:
                raise ValueError("executable_strategy_score_outside_custody") from exc
        paths[name] = str(resolved)
        input_hashes[name] = sha256

    # This is the first semantic gate. It verifies the actual r9 file against
    # the raw-file hash source-pinned in the issuer before any output is made.
    score = execution_issuer._verify_v8_score_receipt(
        Path(paths["score_receipt"]))
    if (score["score_receipt_file_sha256"]
            != "sha256:" + input_hashes["score_receipt"]):
        raise ValueError("executable_strategy_score_receipt_hash_mismatch")

    repository = Path(__file__).resolve().parents[1]
    implementation_sha256 = _source_hashes(repository)
    source_bundle_path = Path(
        outputs["outer_implementation_source_bundle_path"])
    source_bundle_raw, source_manifest = build_source_archive(
        repository, list(implementation_sha256))
    captured_hashes = {row["path"]: row["sha256"]
        for row in source_manifest}
    if captured_hashes != implementation_sha256:
        raise ValueError("executable_strategy_source_changed_during_capture")
    source_bundle = {
        "schema_version": SOURCE_BUNDLE_SCHEMA,
        "archive_path": str(source_bundle_path.resolve(strict=False)),
        "archive_sha256": hashlib.sha256(source_bundle_raw).hexdigest(),
        "archive_size_bytes": len(source_bundle_raw),
        "files": source_manifest,
        "manifest_digest": source_bundle_manifest_digest(source_manifest),
    }
    if len(source_bundle_raw) > MAX_ARCHIVE_BYTES:
        raise ValueError("executable_strategy_source_bundle_size_limit")
    verify_source_archive(source_bundle_raw, descriptor=source_bundle,
        expected_hashes=implementation_sha256)
    v8_freezer._write_new_private_bytes(source_bundle_path, source_bundle_raw)
    stored_source_bundle = v8_freezer._private_read(source_bundle_path,
        maximum=MAX_ARCHIVE_BYTES)
    verify_source_archive(stored_source_bundle, descriptor=source_bundle,
        expected_hashes=implementation_sha256)
    body = {
        "schema_version": SCHEMA,
        "status": "r9_score_verified_successor_v6_frozen_before_target_generation",
        "workspace_path": str(workspace),
        "output_paths": outputs,
        "input_paths": paths,
        "input_file_sha256": input_hashes,
        "verified_v8_score_receipt": score,
        "implementation_sha256": implementation_sha256,
        "implementation_source_bundle": source_bundle,
        "successor_design": {
            "question": "context_bound_executable_strategy_application_on_fresh_targets",
            "target_task_family_schema": "sentientos.affine_prediction_task_family_suite:v8",
            "target_input_range_exclusive": TARGET_INPUT_RANGE,
            "prior_exposed_ranges_exclusive": PRIOR_EXPOSED_RANGES,
            "probe_sampling": TARGET_PROBE_SAMPLING,
            "all_target_task_probe_sets_disjoint": True,
            "generation_seed": generation_seed,
            "recurring_task_count": 64,
            "control_tasks": ["changed", "unseen", "foreign_recurring"],
            "probes_per_task": 12,
            "model_arms": ["current_only", "owner_approved_guidance"],
            "model_invocation_count": 128,
            "interpreter_arm": "owner_verified_per_target_bounded_rule_execution",
            "interpreter_model_invocations": 0,
            "primary_unit": "paired_target_task",
            "primary_test": "one_sided_exact_sign_test",
            "alpha": 0.025,
            "cross_memory_generalization_claimed": False,
            "resident_learning_established": False,
        },
        "pre_generation_invariants": {
            "score_receipt_verified_before_any_target_file": True,
            "score_receipt_file_sha256_bound": score[
                "score_receipt_file_sha256"],
            "scoring_keys_read": False,
            "target_outputs_read": False,
            "target_files_created": False,
            "model_inference_performed": False,
            "candidate_authority": False,
            "resident_integration": False,
        },
        "terminal_failure_policy": "preserve_partial_outputs_and_do_not_retry",
    }
    result = {**body, "precommit_digest": digest(body)}
    raw = _canonical(result) + b"\n"
    descriptor = os.open(precommit_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(target_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {
        "status": result["status"],
        "precommit_digest": result["precommit_digest"],
        "score_receipt_file_sha256": score["score_receipt_file_sha256"],
        "implementation_file_count": len(implementation_sha256),
        "target_range": TARGET_INPUT_RANGE,
        "generation_seed": generation_seed,
        "target_files_created": False,
        "model_inference_performed": False,
    }


def _load_and_verify_outer_precommit(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = v8_freezer._private_read(path, maximum=2_000_000)
    precommit = _strict_object(raw,
        "executable_strategy_precommit_invalid")
    body = {key: value for key, value in precommit.items()
        if key != "precommit_digest"}
    if (precommit.get("schema_version") != SCHEMA
            or precommit.get("status")
            != "r9_score_verified_successor_v6_frozen_before_target_generation"
            or precommit.get("precommit_digest") != digest(body)
            or precommit.get("successor_design", {}).get(
                "target_input_range_exclusive") != TARGET_INPUT_RANGE
            or precommit.get("successor_design", {}).get(
                "prior_exposed_ranges_exclusive") != PRIOR_EXPOSED_RANGES
            or precommit.get("successor_design", {}).get(
                "probe_sampling") != TARGET_PROBE_SAMPLING
            or precommit.get("successor_design", {}).get(
                "all_target_task_probe_sets_disjoint") is not True
            or precommit.get("pre_generation_invariants", {}).get(
                "target_files_created") is not False
            or precommit.get("pre_generation_invariants", {}).get(
                "score_receipt_verified_before_any_target_file") is not True):
        raise ValueError("executable_strategy_precommit_binding_invalid")
    return precommit, raw


def prepare_targets(*, outer_precommit_path: Path) -> dict[str, Any]:
    """Reverify the frozen score and sources, then generate the target cohort."""
    if os.name != "posix":
        raise ValueError("executable_strategy_custody_requires_posix")
    outer_precommit_path = Path(os.path.abspath(outer_precommit_path))
    precommit, outer_raw = _load_and_verify_outer_precommit(
        outer_precommit_path)
    workspace = _private_directory(Path(precommit["workspace_path"]))
    output_paths = precommit["output_paths"]
    target_root = Path(output_paths["target_cohort_path"])
    if str(outer_precommit_path.resolve(strict=True)) != precommit[
            "output_paths"]["outer_precommit_path"]:
        raise ValueError("executable_strategy_precommit_path_changed")
    target_parent = _private_directory(target_root.parent)
    if (target_root.exists() or target_root.is_symlink()
            or any(Path(output_paths[key]).exists()
                or Path(output_paths[key]).is_symlink()
                for key in ("inner_v8_precommit_path",
                    "target_preparation_receipt_path",
                    "score_gate_receipt_path", "generation_receipt_path"))):
        raise ValueError("executable_strategy_generation_already_started")

    repository = Path(__file__).resolve().parents[1]
    if precommit.get("implementation_sha256") != _source_hashes(repository):
        raise ValueError("executable_strategy_implementation_changed")
    source_bundle = precommit.get("implementation_source_bundle")
    source_bundle_path = Path(output_paths[
        "outer_implementation_source_bundle_path"])
    verify_source_bundle_file(path=source_bundle_path,
        descriptor=source_bundle,
        expected_hashes=precommit["implementation_sha256"],
        custody_root=workspace / "sentientos-data" / "rootless-experimental",
        expected_parent=target_parent)
    inputs = precommit.get("input_paths")
    expected_hashes = precommit.get("input_file_sha256")
    if (not isinstance(inputs, dict) or set(inputs) != set(INPUT_NAMES)
            or not isinstance(expected_hashes, dict)
            or set(expected_hashes) != set(INPUT_NAMES)):
        raise ValueError("executable_strategy_input_roster_invalid")
    for name in INPUT_NAMES:
        resolved, _raw, sha256 = _private_file(Path(inputs[name]),
            workspace=workspace,
            maximum=4096 if name == "source_key" else 8_000_000)
        if str(resolved) != inputs[name] or sha256 != expected_hashes[name]:
            raise ValueError("executable_strategy_input_changed")

    # Critical ordering point: revalidate the exact score bytes before the
    # inner precommit or any target request/key/owner receipt is written.
    score = execution_issuer._verify_v8_score_receipt(
        Path(inputs["score_receipt"]))
    if (score != precommit.get("verified_v8_score_receipt")
            or score["score_receipt_file_sha256"]
                != "sha256:" + expected_hashes["score_receipt"]):
        raise ValueError("executable_strategy_score_binding_changed")

    gate_body = {
        "schema_version": GATE_RECEIPT_SCHEMA,
        "status": "pinned_r9_score_reverified_before_target_generation",
        "successor_precommit_digest": precommit["precommit_digest"],
        "successor_precommit_file_sha256": hashlib.sha256(
            outer_raw).hexdigest(),
        "score_receipt_file_sha256": score[
            "score_receipt_file_sha256"],
        "score_receipt_digest": score["score_receipt_digest"],
        "precommit_digest": score["precommit_digest"],
        "execution_plan_digest": score["execution_plan_digest"],
        "validated_call_count": score["validated_call_count"],
        "recurring_scoring_key_count": score[
            "recurring_scoring_key_count"],
        "target_files_written_before_this_gate": False,
        "scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
    }
    gate_receipt = {**gate_body, "receipt_digest": digest(gate_body)}
    gate_path = Path(output_paths["score_gate_receipt_path"])
    descriptor = os.open(gate_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    gate_raw = _canonical(gate_receipt) + b"\n"
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(gate_raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(target_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    # Reuse the frozen V8 source validation and owner-proof primitives. Freeze
    # a V8-compatible template, then bind the corrected global sampling rule
    # and score-gated successor identity in the final inner precommit.
    v8_freezer.TARGET_INPUT_RANGE = list(TARGET_INPUT_RANGE)
    v8_freezer.PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
        list(bounds) for bounds in PRIOR_EXPOSED_RANGES]
    v8_target_builder.TARGET_INPUT_RANGE = list(TARGET_INPUT_RANGE)
    v8_target_builder.PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
        list(bounds) for bounds in PRIOR_EXPOSED_RANGES]
    template = v8_freezer.freeze(
        workspace=workspace,
        source_plan_path=Path(inputs["source_plan"]),
        source_roster_path=Path(inputs["source_roster"]),
        source_key_path=Path(inputs["source_key"]),
        candidate_audit_path=Path(inputs["candidate_audit"]),
        target_cohort_path=target_root,
        output_path=Path(output_paths["inner_v8_template_precommit_path"]))
    template_path = Path(output_paths["inner_v8_template_precommit_path"])
    inner_raw = v8_freezer._private_read(template_path, maximum=1_000_000)
    inner = v8_freezer._object(inner_raw, "v6_inner_template_invalid")
    inner_body = {key: value for key, value in inner.items()
        if key != "precommit_digest"}
    inner_body["target_generation"]["probe_sampling"] = TARGET_PROBE_SAMPLING
    inner_body["target_generation"]["all_target_task_probe_sets_disjoint"] = True
    inner_body["successor_binding"] = {
        "successor_precommit_digest": precommit["precommit_digest"],
        "successor_precommit_file_sha256": hashlib.sha256(
            outer_raw).hexdigest(),
        "score_receipt_file_sha256": score["score_receipt_file_sha256"],
        "target_sampler_source_sha256": precommit[
            "implementation_sha256"][
                "work/prepare_context_bound_executable_strategy_targets_v6.py"],
    }
    inner = {**inner_body, "precommit_digest": digest(inner_body)}
    inner_path = Path(output_paths["inner_v8_precommit_path"])
    inner_raw = _canonical(inner) + b"\n"
    descriptor = os.open(inner_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(inner_raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(target_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    # Resolve and bind all 54 source plans before creating the target tree.
    _roster, private_context, source_tasks, source_probes, source_task_digests = (
        v8_target_builder._source_task_roster(precommit=inner,
            source_plan_path=Path(inputs["source_plan"]),
            source_roster_path=Path(inputs["source_roster"]),
            source_key_path=Path(inputs["source_key"])))
    candidate_pair_id = inner["candidate_source_pair_id"]
    candidate_plan, candidate_task = source_tasks[candidate_pair_id]
    candidate_context_id = v8_target_builder._source_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=candidate_pair_id)
    next_pair_id = next(pair_id for pair_id in inner["source_pair_order"]
        if pair_id != candidate_pair_id)
    _next_plan, next_task = source_tasks[next_pair_id]
    next_context_id = v8_target_builder._source_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=next_pair_id)
    unseen_context_id = v8_target_builder._source_unseen_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=candidate_pair_id)

    excluded = {value for low, high in PRIOR_EXPOSED_RANGES
        for value in range(low, high)}
    available = sorted(set(range(*TARGET_INPUT_RANGE))
        - source_probes - excluded)
    probe_total = (v8_target_builder.RECURRING_TARGET_COUNT
        + len(v8_target_builder.CONTROL_CONDITIONS)) * v8_target_builder.PROBE_COUNT
    seed = inner["target_generation"]["generation_seed"]
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("v6_generation_seed_invalid")
    if len(available) < probe_total:
        raise ValueError("v6_disjoint_probe_population_exhausted")
    sampled = random.Random(seed).sample(available, probe_total)
    if len(set(sampled)) != probe_total:
        raise ValueError("v6_global_probe_sampling_not_unique")
    blocks = [sampled[index:index + v8_target_builder.PROBE_COUNT]
        for index in range(0, probe_total, v8_target_builder.PROBE_COUNT)]
    schedule: list[dict[str, Any]] = []
    for probes in blocks[:v8_target_builder.RECURRING_TARGET_COUNT]:
        schedule.append({"condition": "recurring", "owner_pair_id": candidate_pair_id,
            "mapping": (candidate_task.multiplier, candidate_task.offset),
            "context_id": candidate_context_id, "context_status": "stable",
            "probes": probes})
    changed_multiplier = (candidate_task.multiplier + 1
        if candidate_task.multiplier + 1 != 0 else candidate_task.multiplier - 1)
    changed_offset = (candidate_task.offset + 1
        if candidate_task.offset < 1_000_000 else candidate_task.offset - 1)
    control_specs = (
        ("changed", candidate_pair_id,
            (changed_multiplier, changed_offset), candidate_context_id, "changed"),
        ("unseen", candidate_pair_id, (next_task.multiplier, next_task.offset),
            unseen_context_id, "unseen"),
        ("foreign_recurring", next_pair_id,
            (next_task.multiplier, next_task.offset), next_context_id, "stable"),
    )
    for block, spec in zip(blocks[v8_target_builder.RECURRING_TARGET_COUNT:],
            control_specs, strict=True):
        condition, owner_id, mapping, context_id, context_status = spec
        schedule.append({"condition": condition, "owner_pair_id": owner_id,
            "mapping": mapping, "context_id": context_id,
            "context_status": context_status, "probes": block})

    target_root.mkdir(mode=0o700)
    os.chmod(target_root, 0o700)
    v8_target_builder._sync_directory(target_parent)
    v8_target_builder._sync_directory(target_root)
    roster_copy_path = target_root / "context-roster.json"
    key_copy_path = target_root / "context-roster-key.txt"
    roster_raw, copied_roster_sha256 = v8_target_builder._copy_private(
        Path(inputs["source_roster"]), roster_copy_path, workspace=workspace,
        maximum=8_000_000)
    key_raw, copied_key_sha256 = v8_target_builder._copy_private(
        Path(inputs["source_key"]), key_copy_path, workspace=workspace,
        maximum=4096)
    if (hashlib.sha256(roster_raw).hexdigest()
            != inner["source_roster_file_sha256"]
            or "sha256:" + hashlib.sha256(key_raw).hexdigest()
                != inner["source_key_file_sha256"]):
        raise ValueError("v6_context_copy_binding_invalid")
    builder_source_sha256 = hashlib.sha256(
        Path(v8_target_builder.__file__).read_bytes()).hexdigest()
    (target_root / "tasks").mkdir(mode=0o700)
    v8_target_builder._sync_directory(target_root)
    task_rows = []
    for task_index, row in enumerate(schedule, 1):
        task_rows.append(v8_target_builder._make_one(root=target_root,
            task_index=task_index, condition=row["condition"],
            candidate_pair_id=candidate_pair_id,
            context_owner_pair_id=row["owner_pair_id"],
            mapping=row["mapping"], probes=row["probes"],
            context_id=row["context_id"], context_status=row["context_status"],
            precommit=inner, workspace=target_root,
            copied_roster_sha256=copied_roster_sha256,
            copied_key_sha256=copied_key_sha256,
            roster_path=roster_copy_path, key_path=key_copy_path,
            builder_source_sha256=builder_source_sha256))
    if (len(task_rows) != 67
            or len({row["task_digest"] for row in task_rows}) != 67
            or len({probe for row in schedule for probe in row["probes"]})
                != probe_total):
        raise ValueError("v6_target_schedule_roster_invalid")
    counts = {condition: sum(row["context_condition"] == condition
        for row in task_rows)
        for condition in ["recurring", *v8_target_builder.CONTROL_CONDITIONS]}
    manifest_body = {
        "schema_version": v8_target_builder.MANIFEST_SCHEMA,
        "status": "v8_single_memory_targets_generated_support_free",
        "precommit_digest": inner["precommit_digest"],
        "precommit_file_sha256": hashlib.sha256(inner_raw).hexdigest(),
        "source_cohort_plan_digest": inner["source_cohort_plan_digest"],
        "candidate_audit_digest": inner["candidate_audit_digest"],
        "candidate_source_pair_id": candidate_pair_id,
        "source_task_plan_count_read": v8_target_builder.SOURCE_SLOT_COUNT,
        "source_task_digests": sorted(source_task_digests),
        "source_task_digest_set_digest": digest(sorted(source_task_digests)),
        "source_outputs_read": False,
        "candidate_records_read": False,
        "source_target_probe_overlap_count": 0,
        "target_generation": inner["target_generation"],
        "task_digest_salt_posture":
            "independent_os_random_256_bit_private_nonce_per_target",
        "target_task_count": len(task_rows),
        "condition_counts": counts,
        "target_task_rows": task_rows,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
        "all_target_task_probe_sets_disjoint": True,
        "unique_probe_count": probe_total,
    }
    manifest = {**manifest_body, "manifest_digest": digest(manifest_body)}
    manifest_raw = v8_target_builder._write_new(
        target_root / "cohort-manifest.json", manifest)

    for row in task_rows:
        task_root = target_root / Path(row["target_plan_relative_path"]).parent
        plan = v8_freezer._object((task_root / "target-plan.json").read_bytes(),
            "v6_target_plan_invalid")
        request_path = task_root / "target-request" / "request.json"
        request_raw = request_path.read_bytes()
        request = v8_freezer._object(request_raw, "v6_target_request_invalid")
        receipt = v8_freezer._object((task_root / "owner-receipt"
            / "owner-receipt.json").read_bytes(), "v6_target_receipt_invalid")
        target_row = {key: row[key] for key in ("task_digest",
            "context_condition", "candidate_source_pair_id",
            "context_owner_pair_id")}
        proof = v8_target_builder.verify_target_owner_receipt(
            receipt=receipt, request=request, request_file_bytes=request_raw,
            target_row=target_row, roster_path=roster_copy_path,
            key_path=key_copy_path, workspace=target_root,
            precommit_digest=inner["precommit_digest"],
            expected_roster_file_sha256=copied_roster_sha256,
            expected_key_file_sha256=copied_key_sha256,
            expected_builder_source_sha256=builder_source_sha256)
        if (plan.get("plan_digest") != digest({key: value for key, value
                    in plan.items() if key != "plan_digest"})
                or proof.get("task_digest") != row["task_digest"]
                or hashlib.sha256(request_raw).hexdigest()
                    != row["target_request_sha256"]
                or request.get("target_support_examples") != []):
            raise ValueError("v6_owner_receipt_recheck_failed")
    v8_target_builder._sync_tree(target_root)
    prep_body = {
        "schema_version": v8_target_builder.RECEIPT_SCHEMA,
        "status": "v8_support_free_targets_generated_and_owner_reverified",
        "precommit_digest": inner["precommit_digest"],
        "target_manifest_digest": manifest["manifest_digest"],
        "target_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
        "target_task_count": len(task_rows), "condition_counts": counts,
        "target_scoring_keys_read": False, "target_outputs_read": False,
        "model_inference_performed": False, "candidate_authority": False,
        "execution_authority": False, "resident_integration": False,
    }
    prep_receipt = {**prep_body, "receipt_digest": digest(prep_body)}
    prep_raw = v8_target_builder._write_new(
        Path(inner["target_preparation_receipt_path"]), prep_receipt)
    v8_target_builder._sync_tree(target_root)
    generated = {
        "target_manifest_digest": manifest["manifest_digest"],
        "target_task_count": len(task_rows), "condition_counts": counts,
        "target_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
        "target_preparation_receipt_sha256": hashlib.sha256(prep_raw).hexdigest(),
        "unique_probe_count": probe_total,
    }
    receipt_body = {
        "schema_version": GENERATION_RECEIPT_SCHEMA,
        "status": "r9_score_gated_targets_generated_and_owner_reverified",
        "successor_precommit_digest": precommit["precommit_digest"],
        "successor_precommit_file_sha256": hashlib.sha256(
            outer_raw).hexdigest(),
        "score_gate_receipt_digest": gate_receipt["receipt_digest"],
        "score_receipt_file_sha256": score[
            "score_receipt_file_sha256"],
        "inner_target_precommit_digest": inner["precommit_digest"],
        "target_manifest_digest": generated["target_manifest_digest"],
        "target_task_count": generated["target_task_count"],
        "condition_counts": generated["condition_counts"],
        "unique_probe_count": generated["unique_probe_count"],
        "scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "cross_memory_generalization_claimed": False,
    }
    generation_receipt = {**receipt_body,
        "receipt_digest": digest(receipt_body)}
    generation_raw = _canonical(generation_receipt) + b"\n"
    generation_path = Path(output_paths["generation_receipt_path"])
    descriptor = os.open(generation_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(generation_raw)
        stream.flush()
        os.fsync(stream.fileno())
    directory_fd = os.open(target_parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    return {
        "status": generation_receipt["status"],
        "successor_precommit_digest": precommit["precommit_digest"],
        "score_gate_receipt_digest": gate_receipt["receipt_digest"],
        "score_receipt_file_sha256": score[
            "score_receipt_file_sha256"],
        "target_manifest_digest": generated["target_manifest_digest"],
        "target_task_count": generated["target_task_count"],
        "condition_counts": generated["condition_counts"],
        "unique_probe_count": generated["unique_probe_count"],
        "model_inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    freeze_parser = subparsers.add_parser("freeze")
    for name in ("workspace", "score-receipt", "source-plan",
            "source-roster", "source-key", "candidate-audit",
            "target-root", "precommit"):
        freeze_parser.add_argument("--" + name, type=Path, required=True)
    freeze_parser.add_argument("--seed", type=int)
    prepare_parser = subparsers.add_parser("prepare")
    prepare_parser.add_argument("--precommit", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "freeze":
        result = freeze_precommit(
            workspace=args.workspace,
            score_receipt_path=args.score_receipt,
            source_plan_path=args.source_plan,
            source_roster_path=args.source_roster,
            source_key_path=args.source_key,
            candidate_audit_path=args.candidate_audit,
            target_root=args.target_root,
            precommit_path=args.precommit,
            generation_seed=args.seed)
    else:
        result = prepare_targets(outer_precommit_path=args.precommit)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
