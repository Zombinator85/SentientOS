"""Generate precommitted, support-free v8 targets and owner receipts.

Generation is CPU-only. The target builder validates its precommit and every
source task plan before creating the output tree. It creates private scoring
keys but never reads them, reads no source answers/candidate records, and does
not render prompts or invoke a model. Preserve a partial output tree on error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import stat
from typing import Any

from scripts.prepare_variable_mapping_source_task import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    _source_recurrence_context_id,
    _source_unseen_recurrence_context_id,
    load_verified_source_cohort_plan,
    load_verified_source_task_plan,
)
from work.context_bound_history_v8_owner_gate import (
    create_target_owner_receipt,
    verify_target_owner_receipt,
)
from work.context_bound_history_v8_task_contract import (
    build_v8_target_contract,
    build_v8_target_contract_v3,
)
from work.context_bound_history_v8_scoring import output_schema_digest_for
from work.freeze_context_bound_history_v8_precommit import (
    CONTROL_CONDITIONS,
    PAIR_COUNT,
    PROBE_COUNT,
    RECURRING_TARGET_COUNT,
    SCHEMA as PRECOMMIT_SCHEMA,
    STATUS as PRECOMMIT_STATUS,
    SOURCE_SLOT_COUNT,
    PRIOR_EXPOSED_TARGET_PROBE_RANGES,
    TARGET_INPUT_RANGE,
    _analysis_plan,
    _implementation_hashes,
    _object,
    _private_read,
)
from work.context_bound_history_v8_source_bundle import (
    verify_source_bundle_file,
)
from work.negative_guidance_intervention import digest


RECEIPT_SCHEMA = "sentientos.context_bound_history_v8_preparation_receipt:v1"
MANIFEST_SCHEMA = "sentientos.context_bound_history_v8_target_manifest:v1"
BUILDER_PATH = "work/prepare_context_bound_history_v8_targets.py"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sync_directory(path: Path) -> None:
    if not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_target_directory_sync_unsupported")
    before = path.lstat()
    if (not stat.S_ISDIR(before.st_mode)
            or stat.S_IMODE(before.st_mode) & 0o077):
        raise ValueError("v8_target_directory_sync_not_private")
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0))
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISDIR(metadata.st_mode)
                or stat.S_IMODE(metadata.st_mode) & 0o077):
            raise ValueError("v8_target_directory_sync_not_private")
        if (metadata.st_dev, metadata.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("v8_target_directory_sync_identity_changed")
        os.fsync(descriptor)
        after = path.lstat()
        if ((after.st_dev, after.st_ino) != (metadata.st_dev, metadata.st_ino)
                or not stat.S_ISDIR(after.st_mode)
                or stat.S_IMODE(after.st_mode) & 0o077):
            raise ValueError("v8_target_directory_sync_identity_changed")
    finally:
        os.close(descriptor)


def _write_new(path: Path, value: Any) -> bytes:
    raw = _canonical(value) + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)
    return raw


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_target_directory_symlink")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_target_directory_not_private")
    return resolved


def _write_private_bytes(path: Path, raw: bytes) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    _sync_directory(path.parent)


def _copy_private(source: Path, destination: Path, *, workspace: Path,
        maximum: int) -> tuple[bytes, str]:
    raw = _private_read(source, maximum=maximum)
    _write_private_bytes(destination, raw)
    return raw, hashlib.sha256(raw).hexdigest()


def _sync_tree(root: Path) -> None:
    directories: list[Path] = []
    for current, directory_names, file_names in os.walk(root,
            topdown=True, followlinks=False):
        directory = Path(current)
        if (directory.is_symlink()
                or stat.S_IMODE(directory.stat().st_mode) & 0o077):
            raise ValueError("v8_target_tree_not_private")
        directories.append(directory)
        for name in directory_names:
            child = directory / name
            if child.is_symlink() or not child.is_dir():
                raise ValueError("v8_target_tree_invalid")
        for name in file_names:
            child = directory / name
            if child.is_symlink():
                raise ValueError("v8_target_tree_invalid")
            descriptor = os.open(child, os.O_RDONLY
                | getattr(os, "O_NOFOLLOW", 0)
                | getattr(os, "O_CLOEXEC", 0))
            try:
                metadata = os.fstat(descriptor)
                if (not stat.S_ISREG(metadata.st_mode)
                        or metadata.st_nlink != 1
                        or stat.S_IMODE(metadata.st_mode) & 0o077):
                    raise ValueError("v8_target_file_not_private")
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    for directory in reversed(directories):
        descriptor = os.open(directory, os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _verify_precommit(*, precommit_path: Path, workspace: Path,
        source_plan_path: Path, source_roster_path: Path,
        source_key_path: Path, candidate_audit_path: Path,
        output_root: Path) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(precommit_path, maximum=1_000_000)
    precommit = _object(raw, "v8_target_precommit_invalid")
    body = {key: value for key, value in precommit.items()
        if key != "precommit_digest"}
    generation = precommit.get("target_generation")
    analysis = precommit.get("analysis_plan")
    candidate_pair_id = precommit.get("candidate_source_pair_id")
    if (not isinstance(generation, dict)
            or not isinstance(candidate_pair_id, str)
            or generation != {
                "profile": "single_owner_verified_memory_64_independent_task_blocks",
                "candidate_source_pair_id": candidate_pair_id,
                "recurring_target_count": RECURRING_TARGET_COUNT,
                "control_conditions": CONTROL_CONDITIONS,
                "control_tasks_per_condition": 1,
                "total_target_task_count": RECURRING_TARGET_COUNT
                    + len(CONTROL_CONDITIONS),
                "probes_per_task": PROBE_COUNT,
                "probe_input_range_exclusive": TARGET_INPUT_RANGE,
                "probe_sampling": (
                    "independent_uniform_blocks_with_replacement_across_tasks_"
                    "and_without_replacement_within_task_after_source_and_prior_"
                    "range_exclusions"),
                "prior_exposed_target_probe_ranges_exclusive":
                    PRIOR_EXPOSED_TARGET_PROBE_RANGES,
                "support_examples_per_task": 0,
                "task_family_schema":
                    "sentientos.affine_prediction_task_family_suite:v8",
                "response_contract_version": 3,
                "response_schema_digest": output_schema_digest_for(3),
                "runtime_version": "0.40.21",
                "generation_seed": generation.get("generation_seed"),
            }
            or type(generation.get("generation_seed")) is not int
            or not 0 <= generation["generation_seed"] <= 2**32 - 1
            or analysis != _analysis_plan()):
        raise ValueError("v8_target_precommit_design_invalid")
    schema = precommit.get("schema_version")
    status = precommit.get("status")
    if (schema != PRECOMMIT_SCHEMA or status != PRECOMMIT_STATUS
            or precommit.get("precommit_digest") != digest(body)
            or precommit.get("target_cohort_path")
                != str(Path(os.path.abspath(output_root)))
            or precommit.get("candidate_source_pair_id")
                != generation.get("candidate_source_pair_id")
            or precommit.get("implementation_sha256")
                != _implementation_hashes(Path(__file__).resolve().parents[1])):
        raise ValueError("v8_target_precommit_binding_invalid")

    if schema == PRECOMMIT_SCHEMA:
        descriptor = precommit.get("implementation_source_bundle")
        if not isinstance(descriptor, dict):
            raise ValueError("v8_target_source_bundle_missing")
        bundle_path = Path(str(descriptor.get("archive_path", "")))
        workspace_root = _private_directory(workspace)
        custody_root = (workspace_root / "sentientos-data"
            / "rootless-experimental").resolve(strict=True)
        verify_source_bundle_file(path=bundle_path, descriptor=descriptor,
            expected_hashes=precommit["implementation_sha256"],
            custody_root=custody_root,
            expected_parent=precommit_path.parent)

    inputs = (
        (source_plan_path, "source_cohort_plan_path",
            "source_cohort_plan_sha256", 8_000_000),
        (source_roster_path, "source_roster_path",
            "source_roster_file_sha256", 8_000_000),
        (source_key_path, "source_key_path",
            "source_key_file_sha256", 4096),
        (candidate_audit_path, "candidate_audit_path",
            "candidate_audit_file_sha256", 8_000_000),
    )
    for path, path_field, hash_field, maximum in inputs:
        absolute = Path(os.path.abspath(path)).resolve(strict=True)
        observed_sha256 = hashlib.sha256(_private_read(absolute,
            maximum=maximum)).hexdigest()
        if hash_field == "source_key_file_sha256":
            observed_sha256 = "sha256:" + observed_sha256
        if (str(absolute) != precommit.get(path_field)
                or observed_sha256 != precommit.get(hash_field)):
            raise ValueError("v8_target_precommit_input_changed")
    workspace = _private_directory(workspace)
    if precommit.get("workspace_path") != str(workspace):
        raise ValueError("v8_target_precommit_workspace_mismatch")
    try:
        Path(precommit["target_cohort_path"]).resolve(strict=False).relative_to(
            (workspace / "sentientos-data" / "rootless-experimental")
                .resolve(strict=True))
    except (KeyError, OSError, ValueError) as exc:
        raise ValueError("v8_target_precommit_target_outside_custody") from exc
    return precommit, raw


def _source_task_roster(*, precommit: dict[str, Any],
        source_plan_path: Path, source_roster_path: Path,
        source_key_path: Path) -> tuple[dict[str, Any], dict[str, Any],
        dict[str, tuple[dict[str, Any], Any]], set[int], set[str]]:
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=source_plan_path, target_plan_path=None,
        roster_path=source_roster_path, key_path=source_key_path)
    if (cohort.get("schema_version")
            != "sentientos.variable_mapping_source_cohort_plan:v7"
            or cohort.get("cohort_plan_digest")
                != precommit.get("source_cohort_plan_digest")
            or cohort.get("pair_count") != PAIR_COUNT
            or cohort.get("source_slot_count") != SOURCE_SLOT_COUNT):
        raise ValueError("v8_target_source_cohort_binding_invalid")
    key, key_sha = _read_private_variable_mapping_key(source_key_path)
    roster = _read_private_variable_mapping_roster(source_roster_path)
    if (roster.get("roster_digest") != precommit.get("source_roster_digest")
            or key_sha != precommit.get("source_key_file_sha256")):
        raise ValueError("v8_target_source_roster_binding_invalid")
    seed = roster.get("roster_seed")
    pairs = roster.get("pairs")
    if (type(seed) is not int or not isinstance(pairs, list)
            or any(not isinstance(row, dict) for row in pairs)):
        raise ValueError("v8_target_source_roster_invalid")

    slots = cohort.get("source_slots")
    if not isinstance(slots, list) or len(slots) != SOURCE_SLOT_COUNT:
        raise ValueError("v8_target_source_slots_invalid")
    source_tasks: dict[str, tuple[dict[str, Any], Any]] = {}
    source_probes: set[int] = set()
    seen_task_digests: set[str] = set()
    root = source_plan_path.resolve(strict=True).parent
    for slot in slots:
        if not isinstance(slot, dict):
            raise ValueError("v8_target_source_slot_invalid")
        relative = Path(str(slot.get("plan_path", "")))
        if (relative.is_absolute() or relative.is_symlink()
                or len(relative.parts) != 2
                or relative.parts[0] != "source-task-plans"):
            raise ValueError("v8_target_source_plan_path_invalid")
        plan_path = root / relative
        if any(root.joinpath(*relative.parts[:index]).is_symlink()
                for index in range(1, len(relative.parts) + 1)):
            raise ValueError("v8_target_source_plan_path_invalid")
        plan, task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=source_roster_path,
            key_path=source_key_path)
        if (plan.get("plan_digest") != slot.get("plan_digest")
                or plan.get("run_id") != slot.get("run_id")
                or plan.get("pair_id") != slot.get("pair_id")
                or plan.get("source_run_index")
                    != slot.get("source_run_index")):
            raise ValueError("v8_target_source_plan_slot_mismatch")
        descriptor = task.public_descriptor()
        probes = descriptor.get("probe_inputs")
        plan_descriptor = plan.get("task_descriptor")
        if (not isinstance(plan_descriptor, dict)
                or plan_descriptor.get("task_digest") != slot.get("task_digest")
                or descriptor.get("task_digest") != slot.get("task_digest")
                or not isinstance(probes, list) or not probes
                or any(type(value) is not int for value in probes)):
            raise ValueError("v8_target_source_probe_roster_invalid")
        if descriptor["task_digest"] in seen_task_digests:
            raise ValueError("v8_target_duplicate_source_task_digest")
        seen_task_digests.add(descriptor["task_digest"])
        source_probes.update(probes)
        if plan["source_run_index"] == 1:
            if plan["pair_id"] in source_tasks:
                raise ValueError("v8_target_duplicate_source_pair")
            source_tasks[plan["pair_id"]] = (plan, task)
    if (len(source_tasks) != PAIR_COUNT
            or len(seen_task_digests) != SOURCE_SLOT_COUNT):
        raise ValueError("v8_target_source_pair_roster_invalid")
    candidate_pair_id = precommit.get("candidate_source_pair_id")
    if candidate_pair_id not in source_tasks:
        raise ValueError("v8_target_candidate_source_pair_missing")
    return (roster, {"key": key, "seed": seed, "pairs": pairs},
        source_tasks, source_probes, seen_task_digests)


def _make_one(*, root: Path, task_index: int, condition: str,
        candidate_pair_id: str, context_owner_pair_id: str,
        mapping: tuple[int, int], probes: list[int], context_id: str,
        context_status: str, precommit: dict[str, Any], workspace: Path,
        copied_roster_sha256: str, copied_key_sha256: str,
        roster_path: Path, key_path: Path,
        builder_source_sha256: str) -> dict[str, Any]:
    task_root = root / "tasks" / f"task-{task_index:03d}"
    for directory in (task_root, task_root / "target-request",
            task_root / "scoring-key", task_root / "owner-receipt"):
        directory.mkdir(mode=0o700)
    _sync_directory(task_root.parent)
    _sync_directory(task_root)
    response_contract_version = precommit["target_generation"][
        "response_contract_version"]
    contract_builder = (build_v8_target_contract_v3
        if response_contract_version == 3 else build_v8_target_contract)
    request, request_raw, scoring_key = contract_builder(
        multiplier=mapping[0], offset=mapping[1], probe_inputs=probes,
        recurrence_context_id=context_id,
        recurrence_context_status=context_status)
    task_digest = request["task_descriptor"]["task_digest"]
    target_row = {
        "task_digest": task_digest,
        "context_condition": condition,
        "candidate_source_pair_id": candidate_pair_id,
        "context_owner_pair_id": context_owner_pair_id,
    }
    receipt = create_target_owner_receipt(request=request,
        request_file_bytes=request_raw, target_row=target_row,
        roster_path=roster_path, key_path=key_path, workspace=workspace,
        precommit_digest=precommit["precommit_digest"],
        expected_roster_file_sha256=copied_roster_sha256,
        expected_key_file_sha256=copied_key_sha256,
        builder_source_sha256=builder_source_sha256)
    request_path = task_root / "target-request" / "request.json"
    key_path_out = task_root / "scoring-key" / "answer-key.json"
    receipt_path = task_root / "owner-receipt" / "owner-receipt.json"
    _write_private_bytes(request_path, request_raw)
    key_raw = _write_new(key_path_out, scoring_key)
    receipt_raw = _write_new(receipt_path, receipt)
    plan_body = {
        "schema_version": "sentientos.affine_v8_target_plan:v1",
        **target_row,
        "target_request_relative_path": str(request_path.relative_to(root)),
        "target_request_sha256": hashlib.sha256(request_raw).hexdigest(),
        "target_scoring_key_relative_path": str(
            key_path_out.relative_to(root)),
        "target_scoring_key_sha256": hashlib.sha256(key_raw).hexdigest(),
        "owner_receipt_relative_path": str(receipt_path.relative_to(root)),
        "owner_receipt_sha256": hashlib.sha256(receipt_raw).hexdigest(),
        "owner_receipt_digest": receipt["receipt_digest"],
        "probe_count": len(probes),
        "support_example_count": 0,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    plan = {**plan_body, "plan_digest": digest(plan_body)}
    plan_path = task_root / "target-plan.json"
    plan_raw = _write_new(plan_path, plan)
    return {
        **target_row,
        "target_plan_relative_path": str(plan_path.relative_to(root)),
        "target_plan_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "target_request_sha256": hashlib.sha256(request_raw).hexdigest(),
        "target_scoring_key_sha256": hashlib.sha256(key_raw).hexdigest(),
        "owner_receipt_digest": receipt["receipt_digest"],
    }


def prepare(*, output_root: Path, workspace: Path,
        source_plan_path: Path, source_roster_path: Path,
        source_key_path: Path, candidate_audit_path: Path,
        precommit_path: Path) -> dict[str, Any]:
    if os.name != "posix" or output_root.exists() or output_root.is_symlink():
        raise ValueError("v8_target_output_invalid")
    workspace = _private_directory(workspace)
    output_root = Path(os.path.abspath(output_root))
    precommit, precommit_raw = _verify_precommit(
        precommit_path=precommit_path, workspace=workspace,
        source_plan_path=source_plan_path,
        source_roster_path=source_roster_path, source_key_path=source_key_path,
        candidate_audit_path=candidate_audit_path, output_root=output_root)
    precommit_parent = _private_directory(precommit_path.parent)
    if precommit_parent != _private_directory(output_root.parent):
        raise ValueError("v8_target_precommit_output_parent_mismatch")
    parent = _private_directory(output_root.parent)
    try:
        output_root.relative_to((workspace / "sentientos-data"
            / "rootless-experimental").resolve(strict=True))
    except ValueError as exc:
        raise ValueError("v8_target_output_outside_custody") from exc
    if stat.S_IMODE(parent.stat().st_mode) & 0o077:
        raise ValueError("v8_target_output_parent_not_private")

    _roster, private_context, source_tasks, source_probes, source_task_digests = (
        _source_task_roster(precommit=precommit,
            source_plan_path=source_plan_path,
            source_roster_path=source_roster_path,
            source_key_path=source_key_path))
    candidate_pair_id = precommit["candidate_source_pair_id"]
    candidate_plan, candidate_task = source_tasks[candidate_pair_id]
    candidate_context_id = _source_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=candidate_pair_id)
    next_pair_id = next(pair_id for pair_id in precommit["source_pair_order"]
        if pair_id != candidate_pair_id)
    next_plan, next_task = source_tasks[next_pair_id]
    next_context_id = _source_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=next_pair_id)
    unseen_context_id = _source_unseen_recurrence_context_id(
        key=private_context["key"], roster_seed=private_context["seed"],
        pair_id=candidate_pair_id)
    rng_seed = precommit["target_generation"]["generation_seed"]
    if type(rng_seed) is not int:
        raise ValueError("v8_target_generation_seed_invalid")
    rng = random.Random(rng_seed)
    lower, upper = TARGET_INPUT_RANGE
    prior_ranges = precommit["target_generation"].get(
        "prior_exposed_target_probe_ranges_exclusive")
    if (not isinstance(prior_ranges, list)
            or prior_ranges != PRIOR_EXPOSED_TARGET_PROBE_RANGES
            or any(not isinstance(bounds, list) or len(bounds) != 2
                or any(type(bound) is not int for bound in bounds)
                or bounds[0] >= bounds[1] for bounds in prior_ranges)):
        raise ValueError("v8_target_prior_exposed_ranges_invalid")
    excluded_probes = {value for lower_bound, upper_bound in prior_ranges
        for value in range(lower_bound, upper_bound)}
    available = sorted(set(range(lower, upper)) - source_probes
        - excluded_probes)
    if len(available) < PROBE_COUNT:
        raise ValueError("v8_target_probe_population_exhausted")
    schedule: list[dict[str, Any]] = []
    for index in range(RECURRING_TARGET_COUNT):
        # Each task block is an independent sample from the eligible universe.
        # Sampling without replacement inside a block guarantees unique probes
        # in a request; allowing reuse across blocks matches the independent
        # task-block assumption used by the exact sign-test power plan.
        probes = rng.sample(available, PROBE_COUNT)
        schedule.append({
            "condition": "recurring",
            "owner_pair_id": candidate_pair_id,
            "mapping": (candidate_task.multiplier, candidate_task.offset),
            "context_id": candidate_context_id,
            "context_status": "stable",
            "probes": probes,
        })
    changed_multiplier = (candidate_task.multiplier + 1
        if candidate_task.multiplier + 1 != 0
        else candidate_task.multiplier - 1)
    changed_offset = (candidate_task.offset + 1
        if candidate_task.offset < 1_000_000
        else candidate_task.offset - 1)
    changed_mapping = (changed_multiplier, changed_offset)
    control_specs = (
        ("changed", candidate_pair_id, changed_mapping,
            candidate_context_id, "changed"),
        ("unseen", candidate_pair_id,
            (next_task.multiplier, next_task.offset),
            unseen_context_id, "unseen"),
        ("foreign_recurring", next_pair_id,
            (next_task.multiplier, next_task.offset),
            next_context_id, "stable"),
    )
    for condition, owner_id, mapping, context_id, context_status in control_specs:
        probes = rng.sample(available, PROBE_COUNT)
        schedule.append({
            "condition": condition,
            "owner_pair_id": owner_id,
            "mapping": mapping,
            "context_id": context_id,
            "context_status": context_status,
            "probes": probes,
        })

    output_root.mkdir(mode=0o700)
    os.chmod(output_root, 0o700)
    _sync_directory(output_root.parent)
    _sync_directory(output_root)
    roster_copy_path = output_root / "context-roster.json"
    key_copy_path = output_root / "context-roster-key.txt"
    roster_raw, copied_roster_sha256 = _copy_private(
        source_roster_path, roster_copy_path, workspace=workspace,
        maximum=8_000_000)
    key_raw, copied_key_sha256 = _copy_private(
        source_key_path, key_copy_path, workspace=workspace, maximum=4096)
    if (hashlib.sha256(roster_raw).hexdigest()
            != precommit["source_roster_file_sha256"]
            or "sha256:" + hashlib.sha256(key_raw).hexdigest()
                != precommit["source_key_file_sha256"]):
        raise ValueError("v8_target_context_copy_binding_invalid")

    builder_source_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (output_root / "tasks").mkdir(mode=0o700)
    _sync_directory(output_root)
    task_rows = []
    for task_index, row in enumerate(schedule, 1):
        task_rows.append(_make_one(root=output_root, task_index=task_index,
            condition=row["condition"], candidate_pair_id=candidate_pair_id,
            context_owner_pair_id=row["owner_pair_id"],
            mapping=row["mapping"], probes=row["probes"],
            context_id=row["context_id"], context_status=row["context_status"],
            precommit=precommit, workspace=output_root,
            copied_roster_sha256=copied_roster_sha256,
            copied_key_sha256=copied_key_sha256,
            roster_path=roster_copy_path, key_path=key_copy_path,
            builder_source_sha256=builder_source_sha256))

    counts = {condition: sum(row["context_condition"] == condition
        for row in task_rows)
        for condition in ["recurring", *CONTROL_CONDITIONS]}
    if (counts.get("recurring") != RECURRING_TARGET_COUNT
            or any(counts.get(condition) != 1
                for condition in CONTROL_CONDITIONS)
            or len({row["task_digest"] for row in task_rows})
                != len(task_rows)):
        raise ValueError("v8_target_roster_counts_invalid")
    manifest_body = {
        "schema_version": MANIFEST_SCHEMA,
        "status": "v8_single_memory_targets_generated_support_free",
        "precommit_digest": precommit["precommit_digest"],
        "precommit_file_sha256": hashlib.sha256(precommit_raw).hexdigest(),
        "source_cohort_plan_digest": precommit["source_cohort_plan_digest"],
        "candidate_audit_digest": precommit["candidate_audit_digest"],
        "candidate_source_pair_id": candidate_pair_id,
        "source_task_plan_count_read": SOURCE_SLOT_COUNT,
        "source_task_digests": sorted(source_task_digests),
        "source_task_digest_set_digest": digest(sorted(source_task_digests)),
        "source_outputs_read": False,
        "candidate_records_read": False,
        "source_target_probe_overlap_count": 0,
        "target_generation": precommit["target_generation"],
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
    }
    manifest = {**manifest_body, "manifest_digest": digest(manifest_body)}
    manifest_raw = _write_new(output_root / "cohort-manifest.json", manifest)

    # Recheck all target receipts using only requests and copied context custody.
    for row in task_rows:
        task_root = output_root / Path(row["target_plan_relative_path"]).parent
        plan = _object((task_root / "target-plan.json").read_bytes(),
            "v8_target_plan_invalid")
        plan_body = {key: value for key, value in plan.items()
            if key != "plan_digest"}
        request_path = task_root / "target-request" / "request.json"
        request_raw = request_path.read_bytes()
        request = _object(request_raw, "v8_target_request_invalid")
        receipt = _object((task_root / "owner-receipt"
            / "owner-receipt.json").read_bytes(), "v8_target_receipt_invalid")
        target_row = {
            "task_digest": row["task_digest"],
            "context_condition": row["context_condition"],
            "candidate_source_pair_id": row["candidate_source_pair_id"],
            "context_owner_pair_id": row["context_owner_pair_id"],
        }
        proof = verify_target_owner_receipt(receipt=receipt,
            request=request, request_file_bytes=request_raw,
            target_row=target_row, roster_path=roster_copy_path,
            key_path=key_copy_path, workspace=output_root,
            precommit_digest=precommit["precommit_digest"],
            expected_roster_file_sha256=copied_roster_sha256,
            expected_key_file_sha256=copied_key_sha256,
            expected_builder_source_sha256=builder_source_sha256)
        if (plan.get("plan_digest") != digest(plan_body)
                or plan.get("task_digest") != row["task_digest"]
                or plan.get("owner_receipt_digest")
                    != receipt.get("receipt_digest")
                or hashlib.sha256(request_raw).hexdigest()
                    != row["target_request_sha256"]
                or proof.get("task_digest") != row["task_digest"]
                or request.get("target_support_examples") != []):
            raise ValueError("v8_target_owner_receipt_recheck_failed")

    _sync_tree(output_root)
    receipt_body = {
        "schema_version": RECEIPT_SCHEMA,
        "status": "v8_support_free_targets_generated_and_owner_reverified",
        "precommit_digest": precommit["precommit_digest"],
        "target_manifest_digest": manifest["manifest_digest"],
        "target_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
        "target_task_count": len(task_rows),
        "condition_counts": counts,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    receipt = {**receipt_body, "receipt_digest": digest(receipt_body)}
    receipt_raw = _write_new(Path(precommit[
        "target_preparation_receipt_path"]), receipt)
    parent_descriptor = os.open(Path(precommit[
        "target_preparation_receipt_path"]).parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(parent_descriptor)
    finally:
        os.close(parent_descriptor)
    _sync_tree(output_root)
    return {
        "status": receipt["status"],
        "precommit_digest": precommit["precommit_digest"],
        "target_manifest_digest": manifest["manifest_digest"],
        "target_task_count": len(task_rows),
        "condition_counts": counts,
        "target_scoring_keys_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "receipt_file_sha256": hashlib.sha256(receipt_raw).hexdigest(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output-root", "workspace", "source-plan", "source-roster",
            "source-key", "candidate-audit", "precommit"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = prepare(output_root=args.output_root, workspace=args.workspace,
        source_plan_path=args.source_plan,
        source_roster_path=args.source_roster, source_key_path=args.source_key,
        candidate_audit_path=args.candidate_audit,
        precommit_path=args.precommit)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
