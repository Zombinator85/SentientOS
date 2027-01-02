"""Answer-free operational progress for cognition lifecycle runs.

This public snapshot is separate from the sealed checkpoint, process-cost
receipts, cohort, and scoring packets. It has no task IDs, candidates, outputs,
receipt digests, or answers.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from tools.cognition_cycle_paths import cycle_root, cycle_run_id


PUBLIC_PROGRESS_FILENAME = "public-progress.json"
PUBLIC_PROGRESS_SCHEMA_V1 = "sentientos.boolean_cycle_public_progress:v1"
PUBLIC_PROGRESS_SCHEMA = "sentientos.boolean_cycle_public_progress:v2"
MAX_PUBLIC_PROGRESS_BYTES = 4096
_ARM_CONDITIONS = {
    "no-library-no-history", "library-no-history",
    "no-library-static-history", "library-static-history",
    "no-library-cumulative-history", "library-cumulative-history",
    "ordinary-exposure",
}
_STAGE = re.compile(r"[a-z][a-z0-9_]{0,79}\Z")
_RUN_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,47}\Z")


class PublicProgressError(ValueError):
    """A public progress snapshot is malformed or unsafe to publish."""


def validate_public_progress(*, progress: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the exact allowlist for the operational-only snapshot."""
    expected = {
        "schema_version", "run_id", "status", "started_at_unix_ns",
        "updated_at_unix_ns", "elapsed_seconds", "generation_index",
        "arm_condition", "completed_targets_in_arm", "target_count_in_arm",
        "last_successful_stage_transition", "authority", "scope",
    }
    if not isinstance(progress, Mapping) or set(progress) != expected:
        raise PublicProgressError("public_progress_fields_invalid")
    run_id = progress.get("run_id")
    if run_id is not None and (not isinstance(run_id, str)
            or _RUN_ID.fullmatch(run_id) is None):
        raise PublicProgressError("public_progress_run_id_invalid")
    schema = progress.get("schema_version")
    allowed_statuses = ({"running", "completed"}
        if schema == PUBLIC_PROGRESS_SCHEMA_V1 else
        {"running", "completed", "failed"}
        if schema == PUBLIC_PROGRESS_SCHEMA else set())
    if progress.get("status") not in allowed_statuses:
        raise PublicProgressError("public_progress_status_invalid")
    started = progress.get("started_at_unix_ns")
    updated = progress.get("updated_at_unix_ns")
    elapsed = progress.get("elapsed_seconds")
    if (type(started) is not int or started < 0
            or type(updated) is not int or updated < started
            or type(elapsed) is not int or elapsed < 0
            or elapsed != (updated - started) // 1_000_000_000):
        raise PublicProgressError("public_progress_time_invalid")
    generation = progress.get("generation_index")
    if generation is not None and (type(generation) is not int
            or not 0 <= generation < 3):
        raise PublicProgressError("public_progress_generation_invalid")
    arm = progress.get("arm_condition")
    if arm is not None and arm not in _ARM_CONDITIONS:
        raise PublicProgressError("public_progress_arm_invalid")
    completed = progress.get("completed_targets_in_arm")
    target_count = progress.get("target_count_in_arm")
    if (type(completed) is not int or completed < 0
            or type(target_count) is not int or target_count < 0
            or completed > target_count):
        raise PublicProgressError("public_progress_target_count_invalid")
    stage = progress.get("last_successful_stage_transition")
    if not isinstance(stage, str) or _STAGE.fullmatch(stage) is None:
        raise PublicProgressError("public_progress_stage_invalid")
    if (schema not in {PUBLIC_PROGRESS_SCHEMA_V1, PUBLIC_PROGRESS_SCHEMA}
            or progress.get("authority") is not False
            or progress.get("scope") != "operational-only"):
        raise PublicProgressError("public_progress_binding_invalid")
    return dict(progress)


def make_public_progress(*, run_id: str | None, status: str,
        started_at_unix_ns: int, generation_index: int | None,
        arm_condition: str | None, completed_targets_in_arm: int,
        target_count_in_arm: int, last_successful_stage_transition: str,
        updated_at_unix_ns: int | None = None) -> dict[str, Any]:
    """Build a snapshot containing only bounded, non-experimental fields."""
    updated = time.time_ns() if updated_at_unix_ns is None else updated_at_unix_ns
    return validate_public_progress(progress={
        "schema_version": PUBLIC_PROGRESS_SCHEMA,
        "run_id": run_id,
        "status": status,
        "started_at_unix_ns": started_at_unix_ns,
        "updated_at_unix_ns": updated,
        "elapsed_seconds": max(0, (updated - started_at_unix_ns)
            // 1_000_000_000),
        "generation_index": generation_index,
        "arm_condition": arm_condition,
        "completed_targets_in_arm": completed_targets_in_arm,
        "target_count_in_arm": target_count_in_arm,
        "last_successful_stage_transition":
            last_successful_stage_transition,
        "authority": False,
        "scope": "operational-only",
    })


def _checked_root(root: Path) -> Path:
    try:
        info = root.lstat()
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode)
                or info.st_uid != 0 or info.st_gid != 0
                or stat.S_IMODE(info.st_mode) != 0o711
                or root.resolve(strict=True) != root.absolute()):
            raise PublicProgressError("public_progress_root_invalid")
    except PublicProgressError:
        raise
    except OSError as exc:
        raise PublicProgressError("public_progress_root_unavailable") from exc
    return root


def _check_file(path: Path) -> None:
    try:
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode)
                or info.st_uid != 0 or info.st_gid != 0
                or stat.S_IMODE(info.st_mode) != 0o644
                or info.st_size > MAX_PUBLIC_PROGRESS_BYTES
                or path.resolve(strict=True) != path.absolute()):
            raise PublicProgressError("public_progress_file_invalid")
    except PublicProgressError:
        raise
    except OSError as exc:
        raise PublicProgressError("public_progress_file_unavailable") from exc


def _decode(raw: bytes) -> dict[str, Any]:
    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("public_progress_duplicate_field")
            value[key] = item
        return value

    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=closed_object)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise PublicProgressError("public_progress_json_invalid") from exc
    return validate_public_progress(progress=value)


def read_public_progress(*, root: Path | None = None) -> dict[str, Any] | None:
    """Read only the world-readable operational snapshot."""
    root = _checked_root(cycle_root() if root is None else root)
    path = root / PUBLIC_PROGRESS_FILENAME
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    _check_file(path)
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0))
    try:
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_gid != 0 or stat.S_IMODE(info.st_mode) != 0o644
                or info.st_size > MAX_PUBLIC_PROGRESS_BYTES):
            raise PublicProgressError("public_progress_file_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = -1
            return _decode(handle.read())
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def write_public_progress(*, progress: Mapping[str, Any],
        root: Path | None = None) -> None:
    """Atomically publish a best-effort snapshot, never signed evidence."""
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise PublicProgressError("public_progress_root_required")
    root = _checked_root(cycle_root() if root is None else root)
    checked = validate_public_progress(progress=progress)
    target = root / PUBLIC_PROGRESS_FILENAME
    try:
        target.lstat()
    except FileNotFoundError:
        pass
    else:
        _check_file(target)
    raw = (json.dumps(checked, sort_keys=True, separators=(",", ":"))
        + "\n").encode("utf-8")
    if len(raw) > MAX_PUBLIC_PROGRESS_BYTES:
        raise PublicProgressError("public_progress_size_invalid")
    temporary = root / f".public-progress-{secrets.token_hex(8)}.tmp"
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        os.fchown(descriptor, 0, 0)
        os.fchmod(descriptor, 0o644)
        with os.fdopen(descriptor, "wb") as handle:
            descriptor = -1
            handle.write(raw)
        os.replace(temporary, target)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def publish_progress(*, status: str, started_at_unix_ns: int,
        generation_index: int | None, arm_condition: str | None,
        completed_targets_in_arm: int, target_count_in_arm: int,
        last_successful_stage_transition: str) -> None:
    """Publish current safe progress without reading sealed run contents."""
    write_public_progress(progress=make_public_progress(
        run_id=cycle_run_id(), status=status,
        started_at_unix_ns=started_at_unix_ns,
        generation_index=generation_index, arm_condition=arm_condition,
        completed_targets_in_arm=completed_targets_in_arm,
        target_count_in_arm=target_count_in_arm,
        last_successful_stage_transition=last_successful_stage_transition))


def publish_failed_progress(*, root: Path | None = None) -> bool:
    """Mark this run's existing operational snapshot failed, without details."""
    run_id = cycle_run_id()
    current = read_public_progress(root=root)
    if (current is None or current.get("status") != "running"
            or current.get("run_id") != run_id):
        return False
    failed = make_public_progress(run_id=run_id, status="failed",
        started_at_unix_ns=current["started_at_unix_ns"],
        generation_index=current["generation_index"],
        arm_condition=current["arm_condition"],
        completed_targets_in_arm=current["completed_targets_in_arm"],
        target_count_in_arm=current["target_count_in_arm"],
        last_successful_stage_transition=(
            current["last_successful_stage_transition"]))
    write_public_progress(progress=failed, root=root)
    return True
