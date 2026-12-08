"""Execute the next complete batch of a frozen source schedule.

This coordinator leaves the pinned source checkout untouched. It invokes its
one-slot runner in frozen order, records the ordinary full-schedule ledger,
and may be invoked again only after a whole batch completed successfully.
It never retries a started slot. Private plans, ledgers, logs, and run outputs
must remain outside the repository.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from datetime import datetime, timezone
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _require_private_directory,
    load_verified_source_cohort_plan,
    load_verified_source_task_plan,
    source_history_boundary_digest,
)
from sentientos.local_model_authority import stream_sha256
from work.audit_variable_mapping_source_execution import (
    MAX_LEDGER_BYTES,
    _json_object,
    _read_private_file,
)
from work.negative_guidance_intervention import digest
from work.variable_mapping_source_execution_schedule import build as build_schedule


REPO = Path(__file__).resolve().parents[1]
MAX_SCHEDULE_BYTES = 8 * 1024 * 1024


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z")


def _append_event(path: Path, event: Mapping[str, Any]) -> None:
    raw = (json.dumps(dict(event), sort_keys=True, separators=(",", ":"))
        + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("variable_mapping_execution_ledger_file_invalid")
        if info.st_mode & 0o077:
            os.fchmod(fd, 0o600)
        with os.fdopen(fd, "ab", closefd=False) as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        os.close(fd)


def _acquire_window_lock(path: Path, schedule_digest: str) -> None:
    if path.is_symlink():
        raise ValueError("variable_mapping_execution_lock_invalid")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except FileExistsError as exc:
        raise ValueError("variable_mapping_execution_window_already_active") from exc
    raw = (json.dumps({"pid": os.getpid(), "started_at_utc": _utc_now(),
        "schedule_digest": schedule_digest}, sort_keys=True) + "\n").encode(
            "utf-8")
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def _release_window_lock(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _read_schedule(path: Path) -> dict[str, Any]:
    raw = _read_private_file(path, max_bytes=MAX_SCHEDULE_BYTES)
    return _json_object(raw, "variable_mapping_execution_schedule_invalid")


def _scheduled_slots(schedule: Mapping[str, Any]) -> list[tuple[int, int, dict[str, Any]]]:
    rows: list[tuple[int, int, dict[str, Any]]] = []
    batches = schedule.get("batches")
    if not isinstance(batches, list) or not batches:
        raise ValueError("variable_mapping_execution_schedule_batches_invalid")
    for batch in batches:
        if not isinstance(batch, Mapping):
            raise ValueError("variable_mapping_execution_schedule_batch_invalid")
        batch_index = batch.get("batch_index")
        batch_slots = batch.get("slots")
        if type(batch_index) is not int or not isinstance(batch_slots, list):
            raise ValueError("variable_mapping_execution_schedule_batch_invalid")
        for slot_index, slot in enumerate(batch_slots, start=1):
            if not isinstance(slot, Mapping):
                raise ValueError("variable_mapping_execution_schedule_slot_invalid")
            rows.append((batch_index, slot_index, dict(slot)))
    if len(rows) != schedule.get("source_slot_count"):
        raise ValueError("variable_mapping_execution_schedule_slot_count_invalid")
    return rows


def _validate_completed_prefix(*, ledger_path: Path,
        schedule: Mapping[str, Any], cohort: Mapping[str, Any],
        model_manifest_digest: str, history_root: Path) -> int:
    """Return completed slot count; accept only a clean whole-batch prefix."""
    raw = _read_private_file(ledger_path, max_bytes=MAX_LEDGER_BYTES)
    try:
        lines = raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise ValueError("variable_mapping_execution_ledger_invalid") from exc
    slots = _scheduled_slots(schedule)
    if not lines or len(lines) > len(slots) * 2 + 2:
        raise ValueError("variable_mapping_execution_ledger_event_count_invalid")
    events = [_json_object(line.encode("utf-8"),
        "variable_mapping_execution_ledger_event_invalid") for line in lines]
    if events[0].get("event") != "schedule_started":
        raise ValueError("variable_mapping_execution_ledger_schedule_start_missing")
    header = events[0]
    if (header.get("schedule_digest") != schedule.get("schedule_digest")
            or header.get("slot_count") != len(slots)
            or header.get("planned_model_invocations")
                != schedule.get("planned_model_invocation_count")
            or header.get("selected_history_boundary_digest")
                != cohort.get("source_history_boundary_digest")
            or header.get("source_revision")
                != cohort.get("source_repository_revision")
            or header.get("selected_history_root") != str(history_root)
            or header.get("model_manifest_digest") != model_manifest_digest):
        raise ValueError("variable_mapping_execution_ledger_header_mismatch")

    positions = {(batch, str(slot.get("run_id")), slot_index): position
        for position, (batch, slot_index, slot) in enumerate(slots, start=1)}
    active: dict[int, Mapping[str, Any]] = {}
    statuses = ["unallocated"] * len(slots)
    started = 0
    for event in events[1:]:
        kind = event.get("event")
        if kind == "schedule_finished":
            raise ValueError("variable_mapping_execution_schedule_already_terminal")
        if kind == "slot_started":
            batch = event.get("batch_index")
            slot_index = event.get("batch_slot_index")
            run_id = event.get("run_id")
            if type(batch) is not int or type(slot_index) is not int \
                    or not isinstance(run_id, str):
                raise ValueError("variable_mapping_execution_ledger_start_invalid")
            position = positions.get((batch, run_id, slot_index))
            if (position is None or position != started + 1
                    or statuses[position - 1] != "unallocated"
                    or event.get("global_slot_index") != position
                    or event.get("schedule_digest")
                        != schedule.get("schedule_digest")):
                raise ValueError("variable_mapping_execution_ledger_slot_order_invalid")
            slot = slots[position - 1][2]
            if (event.get("plan_digest") != slot.get("plan_digest")
                    or event.get("source_run_index")
                        != slot.get("source_run_index")):
                raise ValueError("variable_mapping_execution_ledger_start_binding_invalid")
            active[position] = event
            statuses[position - 1] = "started"
            started += 1
        elif kind == "slot_finished":
            position = event.get("global_slot_index")
            if type(position) is not int or position not in active:
                raise ValueError("variable_mapping_execution_ledger_finish_unmatched")
            start = active[position]
            slot = slots[position - 1][2]
            if (event.get("run_id") != start.get("run_id")
                    or event.get("plan_digest") != start.get("plan_digest")
                    or event.get("batch_index") != start.get("batch_index")
                    or event.get("batch_slot_index")
                        != start.get("batch_slot_index")
                    or event.get("status") != "completed"
                    or type(event.get("exit_code")) is not int
                    or event.get("exit_code") != 0
                    or event.get("run_id") != slot.get("run_id")):
                raise ValueError("variable_mapping_execution_ledger_finish_invalid")
            statuses[position - 1] = "completed"
            del active[position]
        else:
            raise ValueError("variable_mapping_execution_ledger_event_unsupported")

    if active:
        raise ValueError("variable_mapping_execution_slot_outcome_uncertain")
    completed = statuses.count("completed")
    if any(value != "completed" for value in statuses[:completed]) \
            or any(value != "unallocated" for value in statuses[completed:]):
        raise ValueError("variable_mapping_execution_ledger_prefix_invalid")
    batch_sizes = [len(batch.get("slots", ()))
        for batch in schedule.get("batches", ())]
    if any(size <= 0 for size in batch_sizes):
        raise ValueError("variable_mapping_execution_schedule_batch_size_invalid")
    boundaries: set[int] = set()
    total = 0
    for size in batch_sizes:
        total += size
        boundaries.add(total)
    if completed and completed not in boundaries:
        raise ValueError("variable_mapping_execution_pause_not_at_batch_boundary")
    return completed


def _validate_paths(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path, schedule_path: Path, history_root: Path,
        model_manifest: Path, workspace: Path, source_repo: Path,
        ledger_path: Path, logs_directory: Path,
        git_wrapper_directory: Path) -> None:
    for path in (cohort_plan_path, roster_path, key_path, schedule_path,
            history_root, model_manifest, workspace, source_repo,
            git_wrapper_directory):
        if path.is_symlink():
            raise ValueError("variable_mapping_execution_input_symlink_invalid")
    for path in (cohort_plan_path, roster_path, key_path, schedule_path,
            history_root, model_manifest, workspace):
        resolved = path.resolve(strict=True)
        if REPO == resolved or REPO in resolved.parents:
            raise ValueError("variable_mapping_execution_input_inside_repository")
    source_repo = source_repo.resolve(strict=True)
    if REPO == source_repo or REPO in source_repo.parents:
        raise ValueError("variable_mapping_execution_pinned_source_inside_coordinator")
    if not (source_repo / "scripts" /
            "run_variable_mapping_source_task.py").is_file():
        raise ValueError("variable_mapping_execution_pinned_source_invalid")
    for directory in (cohort_plan_path.parent, roster_path.parent,
            key_path.parent, schedule_path.parent, history_root,
            workspace, model_manifest.parent, git_wrapper_directory):
        _require_private_directory(directory)
    for path in (ledger_path, logs_directory):
        resolved = path.resolve(strict=False)
        if REPO == resolved or REPO in resolved.parents:
            raise ValueError("variable_mapping_execution_output_inside_repository")
    wrapper = git_wrapper_directory / "git"
    if (wrapper.is_symlink() or not wrapper.is_file()
            or wrapper.stat().st_mode & 0o077
            or not os.access(wrapper, os.X_OK)):
        raise ValueError("variable_mapping_execution_git_wrapper_invalid")
    _require_private_directory(ledger_path.parent)
    _require_private_directory(logs_directory.parent)


def _verify_pinned_checkout(*, source_repo: Path,
        git_wrapper_directory: Path, expected_revision: str) -> None:
    env = {**os.environ, "PATH": str(git_wrapper_directory) + os.pathsep
        + os.environ.get("PATH", "")}
    try:
        revision = subprocess.run(["git", "rev-parse", "--verify", "HEAD"],
            cwd=source_repo, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10,
            check=True).stdout.decode("ascii", errors="strict").strip()
        status = subprocess.run(["git", "status", "--porcelain=v1", "-z",
            "--untracked-files=all"], cwd=source_repo, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=10, check=True).stdout
    except (OSError, UnicodeError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as exc:
        raise ValueError("variable_mapping_execution_pinned_source_unavailable") from exc
    if revision != expected_revision or status:
        raise ValueError("variable_mapping_execution_pinned_source_mismatch")


def execute_next_batch(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path, schedule_path: Path, history_root: Path,
        model_manifest: Path, model_name: str, backend_seed: int,
        gpu_layers: int, workspace: Path, python_executable: Path,
        source_repo: Path, ledger_path: Path, logs_directory: Path,
        git_wrapper_directory: Path,
        preflight_only: bool = False) -> dict[str, Any]:
    paths = (cohort_plan_path, roster_path, key_path, schedule_path,
        history_root, model_manifest, workspace, source_repo, ledger_path,
        logs_directory, git_wrapper_directory)
    if any(path.is_symlink() for path in paths):
        raise ValueError("variable_mapping_execution_path_symlink_invalid")
    cohort_plan_path = cohort_plan_path.resolve(strict=True)
    roster_path = roster_path.resolve(strict=True)
    key_path = key_path.resolve(strict=True)
    schedule_path = schedule_path.resolve(strict=True)
    history_root = history_root.resolve(strict=True)
    model_manifest = model_manifest.resolve(strict=True)
    workspace = workspace.resolve(strict=True)
    source_repo = source_repo.resolve(strict=True)
    # Preserve a virtualenv launcher's path; resolving its symlink can bypass
    # pyvenv.cfg and change the pinned runtime dependencies.
    python_executable = Path(os.path.abspath(python_executable))
    if not python_executable.is_file() or REPO == python_executable \
            or REPO in python_executable.parents:
        raise ValueError("variable_mapping_execution_python_invalid")
    git_wrapper_directory = git_wrapper_directory.resolve(strict=True)
    ledger_path = ledger_path.resolve(strict=False)
    logs_directory = logs_directory.resolve(strict=False)
    _validate_paths(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path,
        schedule_path=schedule_path, history_root=history_root,
        model_manifest=model_manifest, workspace=workspace,
        source_repo=source_repo, ledger_path=ledger_path,
        logs_directory=logs_directory,
        git_wrapper_directory=git_wrapper_directory)

    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    schedule = _read_schedule(schedule_path)
    if schedule != build_schedule(cohort_plan_path=cohort_plan_path,
            roster_path=roster_path, key_path=key_path):
        raise ValueError("variable_mapping_execution_schedule_mismatch")
    if (schedule.get("cohort_plan_digest") != cohort.get("cohort_plan_digest")
            or schedule.get("source_history_boundary_digest")
                != cohort.get("source_history_boundary_digest")):
        raise ValueError("variable_mapping_execution_schedule_cohort_mismatch")
    _verify_pinned_checkout(source_repo=source_repo,
        git_wrapper_directory=git_wrapper_directory,
        expected_revision=cohort["source_repository_revision"])

    config = cohort.get("model_configuration")
    manifest_digest, manifest_size = stream_sha256(model_manifest)
    if (not isinstance(config, Mapping)
            or model_name != config.get("model_name")
            or "sha256:" + manifest_digest != config.get("model_manifest_digest")
            or manifest_size != config.get("model_manifest_size")
            or backend_seed != config.get("backend_seed")
            or gpu_layers != config.get("gpu_layers")):
        raise ValueError("variable_mapping_execution_model_configuration_mismatch")

    slots = _scheduled_slots(schedule)
    batches = schedule["batches"]
    lock_path = ledger_path.with_name(ledger_path.name + ".window-lock")
    if not ledger_path.exists():
        if logs_directory.exists():
            if not logs_directory.is_dir() or logs_directory.is_symlink():
                raise ValueError("variable_mapping_execution_logs_path_invalid")
            if any(logs_directory.iterdir()):
                raise ValueError("variable_mapping_execution_orphan_logs_present")
            _require_private_directory(logs_directory)
        completed_before = 0
        batch_index = batches[0]["batch_index"]
    else:
        if not logs_directory.exists() or logs_directory.is_symlink():
            raise ValueError("variable_mapping_execution_logs_directory_invalid")
        _require_private_directory(logs_directory)
        completed_before = _validate_completed_prefix(
            ledger_path=ledger_path, schedule=schedule, cohort=cohort,
            model_manifest_digest="sha256:" + manifest_digest,
            history_root=history_root)
        for prior in slots[:completed_before]:
            prior_log = logs_directory / (prior[2]["run_id"] + ".log")
            if (prior_log.is_symlink() or not prior_log.is_file()
                    or (os.name != "nt"
                        and prior_log.stat().st_mode & 0o077)):
                raise ValueError("variable_mapping_execution_completed_log_invalid")
        if completed_before == len(slots):
            if preflight_only:
                if lock_path.exists() or lock_path.is_symlink():
                    raise ValueError("variable_mapping_execution_window_already_active")
                return {"schedule_digest": schedule["schedule_digest"],
                    "batch_index": None, "slots_completed_this_window": 0,
                    "slots_completed_total": len(slots), "slots_remaining": 0,
                    "status": "finalize_only", "model_calls": 0,
                    "authority": False}
            _acquire_window_lock(lock_path, schedule["schedule_digest"])
            try:
                # Another invocation may have finalized the schedule while this
                # one was checking its prefix. Recheck under the exclusive lock.
                if _validate_completed_prefix(ledger_path=ledger_path,
                        schedule=schedule, cohort=cohort,
                        model_manifest_digest="sha256:" + manifest_digest,
                        history_root=history_root) != len(slots):
                    raise ValueError("variable_mapping_execution_final_prefix_changed")
                _append_event(ledger_path, {"event": "schedule_finished",
                    "status": "complete", "slots_started": len(slots),
                    "finished_at_utc": _utc_now()})
            finally:
                _release_window_lock(lock_path)
            return {"schedule_digest": schedule["schedule_digest"],
                "batch_index": None, "slots_completed_this_window": 0,
                "slots_completed_total": len(slots), "slots_remaining": 0,
                "status": "complete", "ledger_digest":
                    "sha256:" + hashlib.sha256(ledger_path.read_bytes()).hexdigest(),
                "authority": False}
        next_position = completed_before
        batch_index = slots[next_position][0]
        if any(slot[0] != batch_index
                for slot in slots[next_position:next_position
                    + len(next(batch["slots"] for batch in batches
                        if batch["batch_index"] == batch_index))]):
            raise ValueError("variable_mapping_execution_batch_boundary_invalid")

    # Preflight every plan in the next batch before allocating any slot. This
    # prevents a malformed later plan from causing an avoidable partial batch.
    current_batch = [row for row in slots if row[0] == batch_index]
    if len(current_batch) != next(batch["source_slot_count"]
            for batch in batches if batch["batch_index"] == batch_index):
        raise ValueError("variable_mapping_execution_batch_coverage_invalid")
    for _batch, _slot_index, slot in current_batch:
        plan_path = (cohort_plan_path.parent / slot["plan_path"]).resolve(strict=True)
        plan, _task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=roster_path, key_path=key_path)
        if plan.get("plan_digest") != slot.get("plan_digest") \
                or plan.get("run_id") != slot.get("run_id"):
            raise ValueError("variable_mapping_execution_slot_plan_mismatch")
        log_path = logs_directory / (slot["run_id"] + ".log")
        if log_path.exists() or log_path.is_symlink():
            raise ValueError("variable_mapping_execution_unallocated_log_exists")

    if preflight_only:
        if lock_path.exists() or lock_path.is_symlink():
            raise ValueError("variable_mapping_execution_window_already_active")
        if (source_history_boundary_digest(history_root)
                != cohort.get("source_history_boundary_digest")):
            raise ValueError("variable_mapping_execution_history_boundary_mismatch")
        batch = next(batch for batch in batches
            if batch["batch_index"] == batch_index)
        slot_timeout = (3 * cohort["execution_limits"][
            "inference_timeout_seconds"] + 120)
        return {
            "schema_version": "sentientos.variable_mapping_source_window_preflight:v1",
            "cohort_plan_digest": cohort["cohort_plan_digest"],
            "roster_digest": cohort["roster_digest"],
            "schedule_digest": schedule["schedule_digest"],
            "source_repository_revision": cohort["source_repository_revision"],
            "source_history_boundary_digest":
                cohort["source_history_boundary_digest"],
            "model_configuration_digest": digest(config),
            "model_manifest_digest": "sha256:" + manifest_digest,
            "next_batch_index": batch_index,
            "source_slot_count": batch["source_slot_count"],
            "planned_model_invocations":
                batch["planned_model_invocation_count"],
            "slot_timeout_ceiling_seconds": slot_timeout,
            "batch_timeout_ceiling_seconds":
                batch["source_slot_count"] * slot_timeout,
            "validation_overhead_bounded": False,
            "slots_completed_before": completed_before,
            "slots_remaining_after_batch": len(slots) - completed_before
                - batch["source_slot_count"],
            "model_calls": 0,
            "inference_performed": False,
            "authority": False,
        }

    _acquire_window_lock(lock_path, schedule["schedule_digest"])
    try:
        # Revalidate every execution-defining input after acquiring the lock.
        # The files are private, but this closes the preflight-to-launch gap
        # and catches a changed history snapshot between operator windows.
        locked_cohort = load_verified_source_cohort_plan(
            cohort_plan_path=cohort_plan_path, target_plan_path=None,
            roster_path=roster_path, key_path=key_path)
        locked_schedule = _read_schedule(schedule_path)
        locked_manifest_digest, locked_manifest_size = stream_sha256(
            model_manifest)
        if (locked_cohort.get("cohort_plan_digest")
                != cohort.get("cohort_plan_digest")
                or locked_schedule != schedule
                or locked_schedule != build_schedule(
                    cohort_plan_path=cohort_plan_path,
                    roster_path=roster_path, key_path=key_path)
                or "sha256:" + locked_manifest_digest
                    != config.get("model_manifest_digest")
                or locked_manifest_size != config.get("model_manifest_size")
                or source_history_boundary_digest(history_root)
                    != cohort.get("source_history_boundary_digest")):
            raise ValueError("variable_mapping_execution_inputs_changed_under_lock")
        _verify_pinned_checkout(source_repo=source_repo,
            git_wrapper_directory=git_wrapper_directory,
            expected_revision=cohort["source_repository_revision"])

        # Another invocation may have completed this prefix after our initial
        # preflight but before we acquired the lock. Re-read under the lock so
        # a stale caller can never allocate the same run IDs twice.
        current_completed = (_validate_completed_prefix(
            ledger_path=ledger_path, schedule=schedule, cohort=cohort,
            model_manifest_digest="sha256:" + manifest_digest,
            history_root=history_root) if ledger_path.exists() else 0)
        if current_completed != completed_before:
            raise ValueError("variable_mapping_execution_prefix_changed")

        for _batch, _slot_index, slot in current_batch:
            plan_path = (cohort_plan_path.parent / slot["plan_path"]).resolve(strict=True)
            plan, _task = load_verified_source_task_plan(
                plan_path=plan_path, roster_path=roster_path, key_path=key_path)
            if (plan.get("plan_digest") != slot.get("plan_digest")
                    or plan.get("run_id") != slot.get("run_id")):
                raise ValueError("variable_mapping_execution_slot_plan_changed_under_lock")
            log_path = logs_directory / (slot["run_id"] + ".log")
            if log_path.exists() or log_path.is_symlink():
                raise ValueError("variable_mapping_execution_unallocated_log_exists")
        if not ledger_path.exists():
            if logs_directory.exists() and any(logs_directory.iterdir()):
                raise ValueError("variable_mapping_execution_orphan_logs_present")
            if not logs_directory.exists():
                logs_directory.mkdir(mode=0o700)
                if os.name != "nt":
                    logs_directory.chmod(0o700)
        if not logs_directory.is_dir() or logs_directory.is_symlink():
            raise ValueError("variable_mapping_execution_logs_directory_invalid")
        _require_private_directory(logs_directory)
        if not ledger_path.exists():
            _append_event(ledger_path, {
                "event": "schedule_started",
                "schedule_digest": schedule["schedule_digest"],
                "slot_count": len(slots),
                "planned_model_invocations": schedule[
                    "planned_model_invocation_count"],
                "selected_history_boundary_digest":
                    cohort["source_history_boundary_digest"],
                "selected_history_root": str(history_root),
                "source_revision": cohort["source_repository_revision"],
                "model_manifest_digest": "sha256:" + manifest_digest,
                "started_at_utc": _utc_now(),
            })

        first_index = completed_before
        selected = [row for index, row in enumerate(slots)
            if row[0] == batch_index and index >= first_index]
        expected_batch_size = next(batch["source_slot_count"]
            for batch in batches if batch["batch_index"] == batch_index)
        if len(selected) != expected_batch_size:
            raise ValueError("variable_mapping_execution_batch_remainder_invalid")
        timeout = (3 * cohort["execution_limits"][
            "inference_timeout_seconds"] + 120)
        runner_script = source_repo / "scripts" / \
            "run_variable_mapping_source_task.py"
        started_this_window = 0
        completed_this_window = 0
        terminal_failure = False
        for offset, (slot_batch, batch_slot_index, slot) in enumerate(selected):
            global_index = first_index + offset + 1
            if slot_batch != batch_index:
                raise ValueError("variable_mapping_execution_batch_order_invalid")
            plan_path = (cohort_plan_path.parent / slot["plan_path"]).resolve(strict=True)
            start_event = {
                "event": "slot_started", "global_slot_index": global_index,
                "batch_index": batch_index, "batch_slot_index": batch_slot_index,
                "source_run_index": slot["source_run_index"],
                "run_id": slot["run_id"], "plan_digest": slot["plan_digest"],
                "schedule_digest": schedule["schedule_digest"],
                "started_at_utc": _utc_now(),
            }
            _append_event(ledger_path, start_event)
            started_this_window += 1
            log_path = logs_directory / (slot["run_id"] + ".log")
            env = {**os.environ, "PATH": str(git_wrapper_directory) + os.pathsep
                + os.environ.get("PATH", ""),
                "SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE": slot["run_id"]}
            command = [str(python_executable), str(runner_script), "--run",
                "--plan", str(plan_path), "--cohort-plan", str(cohort_plan_path),
                "--roster", str(roster_path), "--key", str(key_path),
                "--prior-history-root", str(history_root),
                "--workspace", str(workspace), "--model-manifest",
                str(model_manifest), "--model-name", model_name,
                "--backend-seed", str(backend_seed), "--gpu-layers",
                str(gpu_layers)]
            began = datetime.now(timezone.utc)
            exit_code = 1
            try:
                with log_path.open("xb") as log:
                    if os.name != "nt":
                        os.chmod(log_path, 0o600)
                    try:
                        result = subprocess.run(command, cwd=source_repo,
                            env=env, stdin=subprocess.DEVNULL, stdout=log,
                            stderr=subprocess.STDOUT, timeout=timeout,
                            check=False)
                        exit_code = result.returncode
                    except subprocess.TimeoutExpired:
                        exit_code = 124
                    except KeyboardInterrupt:
                        exit_code = 130
            except OSError:
                exit_code = 127
            status = "completed" if exit_code == 0 else "terminal_failure"
            if status == "completed":
                completed_this_window += 1
            finished = datetime.now(timezone.utc)
            _append_event(ledger_path, {
                "event": "slot_finished", "global_slot_index": global_index,
                "batch_index": batch_index,
                "batch_slot_index": batch_slot_index,
                "run_id": slot["run_id"], "plan_digest": slot["plan_digest"],
                "status": status, "exit_code": exit_code,
                "elapsed_seconds": max(0.0, round(
                    (finished - began).total_seconds(), 3)),
                "finished_at_utc": finished.isoformat(
                    timespec="seconds").replace("+00:00", "Z"),
                "private_runner_log": str(log_path),
            })
            if status != "completed":
                terminal_failure = True
                break

        completed_total = completed_before + completed_this_window
        final = terminal_failure or completed_total == len(slots)
        if final:
            _append_event(ledger_path, {"event": "schedule_finished",
                "status": "complete" if not terminal_failure else "incomplete",
                "slots_started": completed_total + int(terminal_failure),
                "finished_at_utc": _utc_now()})
        return {
            "schema_version": "sentientos.variable_mapping_source_windowed_execution:v1",
            "schedule_digest": schedule["schedule_digest"],
            "batch_index": batch_index,
            "slots_completed_this_window": completed_this_window,
            "slots_started_this_window": started_this_window,
            "slots_completed_total": completed_total,
            "slots_remaining": len(slots) - completed_total,
            "status": ("incomplete" if terminal_failure else
                "complete" if completed_total == len(slots) else
                "batch_checkpoint_complete"),
            "ledger_digest": "sha256:" + hashlib.sha256(
                ledger_path.read_bytes()).hexdigest(),
            "authority": False,
        }
    finally:
        # A hard process kill leaves the lock behind. It is intentionally not
        # treated as stale or removed automatically on a later invocation.
        _release_window_lock(lock_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--prior-history-root", type=Path, required=True)
    parser.add_argument("--model-manifest", type=Path, required=True)
    parser.add_argument("--model-name", required=True)
    parser.add_argument("--backend-seed", type=int, required=True)
    parser.add_argument("--gpu-layers", type=int, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--source-repo", type=Path, required=True,
        help="clean checkout at the revision pinned by the frozen cohort")
    parser.add_argument("--git-wrapper-directory", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--logs-directory", type=Path, required=True)
    parser.add_argument("--preflight-only", action="store_true",
        help="validate the next window without creating output or invoking a model")
    args = parser.parse_args()
    if not 0 <= args.backend_seed <= 2**31 - 1:
        parser.error("--backend-seed must be between 0 and 2147483647")
    try:
        result = execute_next_batch(cohort_plan_path=args.cohort_plan,
            roster_path=args.roster, key_path=args.key,
            schedule_path=args.schedule,
            history_root=args.prior_history_root,
            model_manifest=args.model_manifest, model_name=args.model_name,
            backend_seed=args.backend_seed, gpu_layers=args.gpu_layers,
            workspace=args.workspace, python_executable=args.python,
            source_repo=args.source_repo, ledger_path=args.ledger,
            logs_directory=args.logs_directory,
            git_wrapper_directory=args.git_wrapper_directory,
            preflight_only=args.preflight_only)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] != "incomplete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
