from __future__ import annotations

import json
from pathlib import Path

import pytest

from work import audit_variable_mapping_source_execution as execution_audit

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
        "source_slot_count": 1,
        "planned_model_invocation_count": 3,
        "batches": [{"batch_index": 1, "slots": [{
            "run_id": "source-run-1", "plan_digest": "sha256:" + "b" * 64,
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
