"""Execute one frozen variable-mapping schedule serially, without retries.

Private plans, schedules, ledgers, and run outputs stay outside the repository.
The runner stops on the first failed slot and never resumes an existing ledger.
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
)
from sentientos.local_model_authority import stream_sha256
from work.audit_variable_mapping_source_execution import _json_object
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


def _read_schedule(path: Path, *, max_bytes: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("variable_mapping_execution_schedule_file_invalid")
    info = path.stat()
    if info.st_mode & 0o077 or info.st_size > max_bytes:
        raise ValueError("variable_mapping_execution_schedule_file_not_private")
    return path.read_bytes()


def _validate_paths(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path, schedule_path: Path, history_root: Path,
        model_manifest: Path, workspace: Path, ledger_path: Path,
        logs_directory: Path, git_wrapper_directory: Path) -> None:
    for path in (cohort_plan_path, roster_path, key_path, schedule_path,
            history_root, model_manifest, workspace):
        resolved = path.resolve(strict=True)
        if REPO == resolved or REPO in resolved.parents:
            raise ValueError("variable_mapping_execution_input_inside_repository")
    for directory in (cohort_plan_path.parent, roster_path.parent,
            key_path.parent, schedule_path.parent, history_root,
            workspace, model_manifest.parent, git_wrapper_directory):
        _require_private_directory(directory)
    for path in (ledger_path, logs_directory):
        resolved = path.resolve(strict=False)
        if REPO == resolved or REPO in resolved.parents:
            raise ValueError("variable_mapping_execution_output_inside_repository")
    if ledger_path.exists() or ledger_path.is_symlink():
        raise ValueError("variable_mapping_execution_ledger_already_exists")
    if logs_directory.exists() or logs_directory.is_symlink():
        raise ValueError("variable_mapping_execution_logs_already_exist")
    wrapper = git_wrapper_directory / "git"
    if (wrapper.is_symlink() or not wrapper.is_file()
            or wrapper.stat().st_mode & 0o077
            or not os.access(wrapper, os.X_OK)):
        raise ValueError("variable_mapping_execution_git_wrapper_invalid")
    _require_private_directory(ledger_path.parent)
    _require_private_directory(logs_directory.parent)


def execute(*, cohort_plan_path: Path, roster_path: Path, key_path: Path,
        schedule_path: Path, history_root: Path, model_manifest: Path,
        model_name: str, backend_seed: int, gpu_layers: int,
        workspace: Path, python_executable: Path, ledger_path: Path,
        logs_directory: Path,
        git_wrapper_directory: Path) -> dict[str, Any]:
    """Run all scheduled slots in order, stopping at the first failure."""
    if any(path.is_symlink() for path in (
            cohort_plan_path, roster_path, key_path, schedule_path,
            history_root, model_manifest, workspace, ledger_path,
            logs_directory, git_wrapper_directory)):
        raise ValueError("variable_mapping_execution_path_symlink_invalid")
    cohort_plan_path = cohort_plan_path.resolve(strict=True)
    roster_path = roster_path.resolve(strict=True)
    key_path = key_path.resolve(strict=True)
    schedule_path = schedule_path.resolve(strict=True)
    history_root = history_root.resolve(strict=True)
    model_manifest = model_manifest.resolve(strict=True)
    workspace = workspace.resolve(strict=True)
    # Preserve a virtualenv's launcher path. Resolving its symlink can bypass
    # pyvenv.cfg and run system Python without the pinned dependencies.
    python_executable = Path(os.path.abspath(python_executable))
    if (not python_executable.is_file()
            or REPO == python_executable or REPO in python_executable.parents):
        raise ValueError("variable_mapping_execution_python_invalid")
    git_wrapper_directory = git_wrapper_directory.resolve(strict=True)
    ledger_path = ledger_path.resolve(strict=False)
    logs_directory = logs_directory.resolve(strict=False)
    _validate_paths(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path, schedule_path=schedule_path,
        history_root=history_root, model_manifest=model_manifest,
        workspace=workspace, ledger_path=ledger_path,
        logs_directory=logs_directory,
        git_wrapper_directory=git_wrapper_directory)

    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    schedule_raw = _read_schedule(schedule_path, max_bytes=MAX_SCHEDULE_BYTES)
    schedule = _json_object(schedule_raw,
        "variable_mapping_execution_schedule_invalid")
    rebuilt = build_schedule(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path,
        focused_pair_id=schedule.get("focused_pair_id"),
        focused_source_run_index=schedule.get("source_run_index"))
    if schedule != rebuilt:
        raise ValueError("variable_mapping_execution_schedule_mismatch")
    if (schedule.get("cohort_plan_digest") != cohort.get("cohort_plan_digest")
            or schedule.get("source_history_boundary_digest")
                != cohort.get("source_history_boundary_digest")):
        raise ValueError("variable_mapping_execution_schedule_cohort_mismatch")

    config = cohort.get("model_configuration")
    manifest_digest, manifest_size = stream_sha256(model_manifest)
    if (not isinstance(config, Mapping)
            or model_name != config.get("model_name")
            or "sha256:" + manifest_digest != config.get("model_manifest_digest")
            or manifest_size != config.get("model_manifest_size")
            or backend_seed != config.get("backend_seed")
            or gpu_layers != config.get("gpu_layers")):
        raise ValueError("variable_mapping_execution_model_configuration_mismatch")

    slots: list[tuple[int, int, dict[str, Any]]] = []
    for batch in schedule["batches"]:
        for batch_slot_index, slot in enumerate(batch["slots"], start=1):
            slots.append((batch["batch_index"], batch_slot_index, dict(slot)))
    if len(slots) != schedule["source_slot_count"]:
        raise ValueError("variable_mapping_execution_slot_count_invalid")

    logs_directory.mkdir(mode=0o700)
    logs_directory.chmod(0o700)
    _require_private_directory(logs_directory)
    ledger_header = {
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
    }
    _append_event(ledger_path, ledger_header)
    started = 0
    completed = 0
    terminal_failure = 0
    runner_script = REPO / "scripts" / "run_variable_mapping_source_task.py"
    timeout = (3 * cohort["execution_limits"]["inference_timeout_seconds"]
        + 120)
    for global_index, (batch_index, batch_slot_index, slot) in enumerate(
            slots, start=1):
        plan_path = (cohort_plan_path.parent / slot["plan_path"]).resolve(strict=True)
        plan, _task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=roster_path, key_path=key_path)
        if (plan.get("plan_digest") != slot.get("plan_digest")
                or plan.get("run_id") != slot.get("run_id")):
            raise ValueError("variable_mapping_execution_slot_plan_mismatch")
        start_event = {
            "event": "slot_started", "global_slot_index": global_index,
            "batch_index": batch_index, "batch_slot_index": batch_slot_index,
            "source_run_index": slot["source_run_index"],
            "run_id": slot["run_id"], "plan_digest": slot["plan_digest"],
            "schedule_digest": schedule["schedule_digest"],
            "started_at_utc": _utc_now(),
        }
        _append_event(ledger_path, start_event)
        started += 1
        log_path = logs_directory / (slot["run_id"] + ".log")
        env = {
            **os.environ,
            "PATH": str(git_wrapper_directory) + os.pathsep
                + os.environ.get("PATH", ""),
            "SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE": slot["run_id"],
        }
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
        status = "terminal_failure"
        try:
            try:
                with log_path.open("xb") as log:
                    os.chmod(log_path, 0o600)
                    try:
                        result = subprocess.run(command, cwd=REPO, env=env,
                            stdin=subprocess.DEVNULL, stdout=log,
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
                completed += 1
            else:
                terminal_failure += 1
        finally:
            finished = datetime.now(timezone.utc)
            elapsed = max(0.0, (finished - began).total_seconds())
            _append_event(ledger_path, {
                "event": "slot_finished", "global_slot_index": global_index,
                "batch_index": batch_index, "batch_slot_index": batch_slot_index,
                "run_id": slot["run_id"], "plan_digest": slot["plan_digest"],
                "status": status, "exit_code": exit_code,
                "elapsed_seconds": round(elapsed, 3),
                "finished_at_utc": finished.isoformat(timespec="seconds").replace(
                    "+00:00", "Z"),
                "private_runner_log": str(log_path),
            })
        if status != "completed":
            break

    finished_status = "complete" if completed == len(slots) else "incomplete"
    _append_event(ledger_path, {
        "event": "schedule_finished", "status": finished_status,
        "slots_started": started, "finished_at_utc": _utc_now(),
    })
    return {
        "schema_version": "sentientos.variable_mapping_source_schedule_execution:v1",
        "schedule_digest": schedule["schedule_digest"],
        "slot_count": len(slots), "slots_started": started,
        "slots_completed": completed, "terminal_failures": terminal_failure,
        "slots_unallocated": len(slots) - started,
        "ledger_digest": "sha256:" + hashlib.sha256(
            ledger_path.read_bytes()).hexdigest(),
        "slot_execution_started": started > 0,
        "authority": False,
    }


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
    parser.add_argument("--python", type=Path, required=True,
        help="interpreter containing the pinned cognition runtime dependencies")
    parser.add_argument("--git-wrapper-directory", type=Path, required=True,
        help="private directory containing the repository-compatible git wrapper")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--logs-directory", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = execute(cohort_plan_path=args.cohort_plan,
            roster_path=args.roster, key_path=args.key,
            schedule_path=args.schedule,
            history_root=args.prior_history_root,
            model_manifest=args.model_manifest, model_name=args.model_name,
            backend_seed=args.backend_seed, gpu_layers=args.gpu_layers,
            workspace=args.workspace, python_executable=args.python,
            ledger_path=args.ledger, logs_directory=args.logs_directory,
            git_wrapper_directory=args.git_wrapper_directory)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["terminal_failures"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
