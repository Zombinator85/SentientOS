from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from tools import cognition_cycle_public_progress as progress


pytestmark = pytest.mark.no_legacy_skip


def _record(**overrides):
    values = {
        "run_id": "smoke-cycle",
        "status": "running",
        "started_at_unix_ns": 1_000_000_000,
        "updated_at_unix_ns": 2_000_000_000,
        "generation_index": 0,
        "arm_condition": "library-no-history",
        "completed_targets_in_arm": 2,
        "target_count_in_arm": 4,
        "last_successful_stage_transition": "target_attempt_resolved",
    }
    values.update(overrides)
    return progress.make_public_progress(**values)


def test_public_progress_has_closed_answer_free_field_allowlist():
    record = _record()

    assert set(record) == {
        "schema_version", "run_id", "status", "started_at_unix_ns",
        "updated_at_unix_ns", "elapsed_seconds", "generation_index",
        "arm_condition", "completed_targets_in_arm", "target_count_in_arm",
        "last_successful_stage_transition", "authority", "scope",
    }
    assert record["authority"] is False
    assert record["scope"] == "operational-only"

    record["candidate"] = "must not be published"
    with pytest.raises(progress.PublicProgressError,
            match="public_progress_fields_invalid"):
        progress.validate_public_progress(progress=record)


def test_public_progress_rejects_invalid_counts_and_status():
    with pytest.raises(progress.PublicProgressError,
            match="public_progress_target_count_invalid"):
        _record(completed_targets_in_arm=5, target_count_in_arm=4)
    with pytest.raises(progress.PublicProgressError,
            match="public_progress_status_invalid"):
        _record(status="scored")


def test_public_progress_atomic_write_read_and_permissions(tmp_path: Path):
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        pytest.skip("root-owned WSL namespace contract")

    root = tmp_path / "run"
    root.mkdir(mode=0o711)
    root.chmod(0o711)
    first = _record()
    progress.write_public_progress(progress=first, root=root)

    path = root / progress.PUBLIC_PROGRESS_FILENAME
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode)
    assert (info.st_uid, info.st_gid) == (0, 0)
    assert stat.S_IMODE(info.st_mode) == 0o644
    assert progress.read_public_progress(root=root) == first

    completed = _record(status="completed",
        last_successful_stage_transition="lifecycle_completed",
        updated_at_unix_ns=3_000_000_000)
    progress.write_public_progress(progress=completed, root=root)
    assert progress.read_public_progress(root=root) == completed


def test_public_progress_reader_rejects_symlink_snapshot(tmp_path: Path):
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        pytest.skip("root-owned WSL namespace contract")

    root = tmp_path / "run"
    root.mkdir(mode=0o711)
    root.chmod(0o711)
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    (root / progress.PUBLIC_PROGRESS_FILENAME).symlink_to(target)

    with pytest.raises(progress.PublicProgressError,
            match="public_progress_file_invalid"):
        progress.read_public_progress(root=root)
