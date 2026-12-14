from __future__ import annotations

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from work import audit_variable_mapping_source_execution as execution_audit
from work import run_variable_mapping_source_execution_schedule as schedule_runner

pytestmark = pytest.mark.no_legacy_skip


def _fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    plan = root / "cohort-plan.json"
    roster = root / "roster.json"
    key = root / "key"
    schedule_path = root / "schedule.json"
    ledger_path = root / "ledger.jsonl"
    for path in (plan, roster, key):
        path.write_text("{}", encoding="utf-8")
        path.chmod(0o600)

    schedule = {
        "schedule_digest": "sha256:" + "a" * 64,
        "pair_count": 1,
        "source_slot_count": 1,
        "planned_model_invocation_count": 3,
        "batches": [{"batch_index": 1, "slots": [{
            "run_id": "source-run-1", "plan_digest": "sha256:" + "b" * 64,
            "task_digest": "sha256:" + "c" * 64,
            "source_run_index": 1,
        }]}],
    }
    schedule_path.write_text(json.dumps(schedule), encoding="utf-8")
    schedule_path.chmod(0o600)
    cohort = {
        "cohort_plan_digest": "sha256:" + "c" * 64,
        "roster_digest": "sha256:" + "d" * 64,
        "source_history_boundary_digest": "sha256:" + "e" * 64,
        "source_repository_revision": "f" * 40,
        "model_configuration": {"model_manifest_digest": "sha256:" + "f" * 64},
        "pair_count": 1,
        "source_slot_count": 1,
    }
    monkeypatch.setattr(execution_audit,
        "build_schedule", lambda **_kwargs: schedule)
    import scripts.prepare_variable_mapping_source_task as plan_module
    monkeypatch.setattr(plan_module, "load_verified_source_cohort_plan",
        lambda **_kwargs: cohort)
    return root, plan, roster, key, schedule_path, ledger_path, schedule, cohort


def test_source_plan_revision_uses_native_git_in_wsl_mounted_checkout(
        monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.prepare_variable_mapping_source_task as plan_module

    monkeypatch.setattr(plan_module, "os", SimpleNamespace(
        name="posix", environ=plan_module.os.environ))
    monkeypatch.setattr(plan_module, "REPOSITORY_ROOT", Path("/mnt/c/repo"))
    monkeypatch.delenv("SENTIENTOS_SOURCE_PROVENANCE_GIT", raising=False)
    monkeypatch.setattr(plan_module.shutil, "which",
        lambda name: "/mnt/c/Program Files/Git/cmd/git.exe"
            if name == "git.exe" else None)
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(stdout=b"a" * 40 + b"\n" if args[1]
            == "rev-parse" else b"")

    monkeypatch.setattr(plan_module.subprocess, "run", fake_run)

    assert plan_module.current_clean_source_revision() == "a" * 40
    assert [call[0][0] for call in calls] == [
        "/mnt/c/Program Files/Git/cmd/git.exe",
        "/mnt/c/Program Files/Git/cmd/git.exe"]
    assert all(call[1]["cwd"] == Path("/mnt/c/repo") for call in calls)


def _write_failed_ledger(path: Path, schedule: dict, cohort: dict) -> None:
    events = [
        {"event": "schedule_started", "schedule_digest": schedule[
            "schedule_digest"], "slot_count": 1,
         "planned_model_invocations": 3,
         "selected_history_boundary_digest": cohort[
             "source_history_boundary_digest"],
         "source_revision": cohort["source_repository_revision"],
         "model_manifest_digest": cohort["model_configuration"][
             "model_manifest_digest"]},
        {"event": "slot_started", "global_slot_index": 1,
         "batch_index": 1, "batch_slot_index": 1,
         "run_id": "source-run-1", "plan_digest": "sha256:" + "b" * 64,
         "schedule_digest": schedule["schedule_digest"],
         "source_run_index": 1},
        {"event": "slot_finished", "global_slot_index": 1,
         "batch_index": 1, "batch_slot_index": 1,
         "run_id": "source-run-1", "plan_digest": "sha256:" + "b" * 64,
         "exit_code": 1, "status": "terminal_failure"},
        {"event": "schedule_finished", "slots_started": 1,
         "status": "incomplete"},
    ]
    path.write_text("".join(json.dumps(row) + "\n" for row in events),
        encoding="utf-8")
    path.chmod(0o600)


def test_audit_records_terminal_failure_without_answers(tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    (_root, plan, roster, key, schedule_path, ledger_path,
        schedule, cohort) = _fixture(tmp_path, monkeypatch)
    _write_failed_ledger(ledger_path, schedule, cohort)

    report = execution_audit.audit(cohort_plan_path=plan,
        roster_path=roster, key_path=key, schedule_path=schedule_path,
        ledger_path=ledger_path)

    assert report["schema_version"] == execution_audit.SCHEMA
    assert report["slot_status_counts"] == {
        "completed": 0, "terminal_failure": 1, "unallocated": 0}
    assert report["started_slot_count"] == 1
    assert report["answer_values_retained"] is False
    assert "run_id" not in report and "pair_id" not in report


def test_audit_rejects_retry_of_a_terminal_slot(tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    (_root, plan, roster, key, schedule_path, ledger_path,
        schedule, cohort) = _fixture(tmp_path, monkeypatch)
    _write_failed_ledger(ledger_path, schedule, cohort)
    events = [json.loads(line) for line in ledger_path.read_text().splitlines()]
    events.insert(-1, dict(events[1]))
    ledger_path.write_text("".join(json.dumps(row) + "\n" for row in events),
        encoding="utf-8")
    ledger_path.chmod(0o600)

    with pytest.raises(ValueError,
            match="variable_mapping_execution_ledger_slot_reused"):
        execution_audit.audit(cohort_plan_path=plan, roster_path=roster,
            key_path=key, schedule_path=schedule_path,
            ledger_path=ledger_path)


def test_schedule_runner_stops_after_first_failed_slot(tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "private"
    root.mkdir(mode=0o700)
    root.chmod(0o700)
    plan_dir = root / "plans"
    task_dir = plan_dir / "source-task-plans"
    roster_dir = root / "roster"
    history = root / "history"
    workspace = root / "workspace"
    manifest_dir = root / "manifest"
    git_wrapper_dir = root / "git-wrapper"
    python_env_dir = root / "python-env"
    python_bin_dir = root / "python-env" / "bin"
    pilot = root / "pilot"
    for directory in (plan_dir, task_dir, roster_dir, history, workspace,
            manifest_dir, git_wrapper_dir, python_env_dir, python_bin_dir,
            pilot):
        directory.mkdir(mode=0o700)
        directory.chmod(0o700)
    cohort_path = plan_dir / "source-cohort-plan.json"
    roster_path = roster_dir / "roster.json"
    key_path = roster_dir / "key"
    manifest_path = manifest_dir / "model.json"
    schedule_path = pilot / "schedule.json"
    for path in (cohort_path, roster_path, key_path, manifest_path):
        path.write_text("{}", encoding="utf-8")
        path.chmod(0o600)
    wrapper_path = git_wrapper_dir / "git"
    wrapper_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    wrapper_path.chmod(0o700)
    python_launcher = python_bin_dir / "python"
    python_launcher.symlink_to(Path(sys.executable))
    schedule = {
        "schedule_digest": "sha256:" + "a" * 64,
        "cohort_plan_digest": "sha256:" + "e" * 64,
        "pair_count": 1,
        "source_slot_count": 2,
        "planned_model_invocation_count": 6,
        "batches": [{"batch_index": 1, "slots": [
            {"run_id": "run-1", "plan_path": "source-task-plans/one.json",
                 "plan_digest": "sha256:" + "b" * 64,
                 "task_digest": "sha256:" + "7" * 64,
                 "source_run_index": 1},
            {"run_id": "run-2", "plan_path": "source-task-plans/two.json",
                 "plan_digest": "sha256:" + "c" * 64,
                 "task_digest": "sha256:" + "8" * 64,
                 "source_run_index": 1},
        ]}],
        "source_history_boundary_digest": "sha256:" + "d" * 64,
    }
    schedule_path.write_text(json.dumps(schedule), encoding="utf-8")
    schedule_path.chmod(0o600)
    one = task_dir / "one.json"
    two = task_dir / "two.json"
    for path in (one, two):
        path.write_text("{}", encoding="utf-8")
        path.chmod(0o600)
    cohort = {
        "cohort_plan_digest": "sha256:" + "e" * 64,
        "roster_digest": "sha256:" + "f" * 64,
        "source_history_boundary_digest": schedule[
            "source_history_boundary_digest"],
        "source_repository_revision": "1" * 40,
        "source_slot_count": 2,
        "pair_count": 1,
        "model_configuration": {
            "model_name": "pinned-model",
            "model_manifest_digest": "sha256:" + "9" * 64,
            "model_manifest_size": 2,
            "backend_seed": 42,
            "gpu_layers": 32,
        },
        "execution_limits": {"inference_timeout_seconds": 180},
    }
    monkeypatch.setattr(schedule_runner,
        "load_verified_source_cohort_plan", lambda **_kwargs: cohort)
    monkeypatch.setattr(schedule_runner,
        "build_schedule", lambda **_kwargs: schedule)
    monkeypatch.setattr(schedule_runner, "stream_sha256",
        lambda _path: ("9" * 64, 2))
    monkeypatch.setattr(schedule_runner, "load_verified_source_task_plan",
        lambda *, plan_path, **_kwargs: ({
            "plan_digest": schedule["batches"][0]["slots"][
                0 if plan_path.name == "one.json" else 1]["plan_digest"],
            "run_id": "run-1" if plan_path.name == "one.json" else "run-2",
        }, None))

    calls: list[dict[str, object]] = []
    def fail_first_slot(command, **kwargs):
        calls.append({"command": command, "env": kwargs["env"]})
        return SimpleNamespace(returncode=7)
    monkeypatch.setattr(schedule_runner.subprocess, "run", fail_first_slot)

    ledger_path = pilot / "ledger.jsonl"
    logs_directory = pilot / "logs"
    result = schedule_runner.execute(cohort_plan_path=cohort_path,
        roster_path=roster_path, key_path=key_path,
        schedule_path=schedule_path, history_root=history,
        model_manifest=manifest_path, model_name="pinned-model",
        backend_seed=42, gpu_layers=32, workspace=workspace,
        python_executable=python_launcher, ledger_path=ledger_path,
        logs_directory=logs_directory,
        git_wrapper_directory=git_wrapper_dir)

    assert result["slots_started"] == 1
    assert result["slots_completed"] == 0
    assert result["terminal_failures"] == 1
    assert result["slots_unallocated"] == 1
    assert len(calls) == 1
    assert calls[0]["command"][0] == str(python_launcher)
    assert calls[0]["env"]["SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE"] == "run-1"
    assert calls[0]["env"]["PATH"].startswith(str(git_wrapper_dir))
    monkeypatch.setattr(execution_audit, "build_schedule",
        lambda **_kwargs: schedule)
    import scripts.prepare_variable_mapping_source_task as plan_module
    monkeypatch.setattr(plan_module, "load_verified_source_cohort_plan",
        lambda **_kwargs: cohort)
    audit_report = execution_audit.audit(cohort_plan_path=cohort_path,
        roster_path=roster_path, key_path=key_path,
        schedule_path=schedule_path, ledger_path=ledger_path)
    assert audit_report["slot_status_counts"] == {
        "completed": 0, "terminal_failure": 1, "unallocated": 1}
