"""Verify an answer-free audit of a frozen variable-mapping execution ledger.

This CPU-only audit binds every scheduled slot to its ledger status. It never
reads run outputs, answer vectors, or task mappings.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _read_private_plan,
    _require_private_directory,
    _write_private_plan,
)
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _require_output_outside,
)
from work.variable_mapping_source_execution_schedule import build as build_schedule


SCHEMA = "sentientos.variable_mapping_source_execution_audit:v2"
MAX_LEDGER_BYTES = 4 * 1024 * 1024


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("variable_mapping_execution_duplicate_json_key")
        result[key] = value
    return result


def _json_object(raw: bytes, error_code: str) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("variable_mapping_execution_json_constant:" + item)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(error_code) from exc
    if not isinstance(value, dict):
        raise ValueError(error_code)
    return value


def _read_private_file(path: Path, *, max_bytes: int) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("variable_mapping_execution_private_file_invalid")
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        raise ValueError("variable_mapping_execution_private_file_permissions_invalid")
    raw = path.read_bytes()
    if len(raw) > max_bytes:
        raise ValueError("variable_mapping_execution_private_file_too_large")
    return raw


def audit(*, cohort_plan_path: Path, roster_path: Path, key_path: Path,
        schedule_path: Path, ledger_path: Path) -> dict[str, Any]:
    """Reconstruct slot outcomes and emit counts/digests only."""
    cohort_plan_path = cohort_plan_path.resolve(strict=True)
    roster_path = roster_path.resolve(strict=True)
    key_path = key_path.resolve(strict=True)
    schedule_path = schedule_path.resolve(strict=True)
    ledger_path = ledger_path.resolve(strict=True)
    _require_private_directory(cohort_plan_path.parent)
    _require_private_directory(schedule_path.parent)
    _require_private_directory(ledger_path.parent)

    from scripts.prepare_variable_mapping_source_task import (
        load_verified_source_cohort_plan,
    )

    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    schedule_raw = _read_private_file(schedule_path, max_bytes=8 * 1024 * 1024)
    recorded_schedule = _json_object(schedule_raw,
        "variable_mapping_execution_schedule_invalid")
    rebuilt_schedule = build_schedule(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path,
        focused_pair_id=recorded_schedule.get("focused_pair_id"),
        focused_source_run_index=recorded_schedule.get("source_run_index"))
    if recorded_schedule != rebuilt_schedule:
        raise ValueError("variable_mapping_execution_schedule_mismatch")

    batches = recorded_schedule.get("batches")
    slots: list[dict[str, Any]] = []
    batch_slot_positions: dict[tuple[int, str, int], int] = {}
    for batch in batches if isinstance(batches, list) else ():
        batch_index = batch.get("batch_index")
        batch_slots = batch.get("slots")
        if type(batch_index) is not int or not isinstance(batch_slots, list):
            raise ValueError("variable_mapping_execution_schedule_batch_invalid")
        for batch_slot_index, slot in enumerate(batch_slots, start=1):
            if not isinstance(slot, Mapping):
                raise ValueError("variable_mapping_execution_schedule_slot_invalid")
            slots.append(dict(slot))
            batch_slot_positions[(batch_index, str(slot.get("run_id")),
                batch_slot_index)] = len(slots)
    if (len(slots) != recorded_schedule.get("source_slot_count")
            or recorded_schedule.get("cohort_pair_count", recorded_schedule.get(
                "pair_count")) != cohort.get("pair_count")):
        raise ValueError("variable_mapping_execution_schedule_slot_count_invalid")

    ledger_raw = _read_private_file(ledger_path, max_bytes=MAX_LEDGER_BYTES)
    try:
        lines = ledger_raw.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise ValueError("variable_mapping_execution_ledger_invalid") from exc
    if not lines or len(lines) > len(slots) * 4 + 2:
        raise ValueError("variable_mapping_execution_ledger_event_count_invalid")
    events = [_json_object(line.encode("utf-8"),
        "variable_mapping_execution_ledger_event_invalid") for line in lines]

    statuses = ["unallocated"] * len(slots)
    active: dict[int, dict[str, Any]] = {}
    started = 0
    schedule_started = False
    schedule_finished: dict[str, Any] | None = None
    for event in events:
        kind = event.get("event")
        if schedule_finished is not None:
            raise ValueError("variable_mapping_execution_ledger_event_after_finish")
        if kind == "schedule_started":
            if (schedule_started or started or event is not events[0]
                    or event.get("schedule_digest")
                        != recorded_schedule.get("schedule_digest")
                    or event.get("slot_count") != len(slots)
                    or event.get("planned_model_invocations")
                        != recorded_schedule.get("planned_model_invocation_count")
                    or event.get("selected_history_boundary_digest")
                        != cohort.get("source_history_boundary_digest")
                    or event.get("source_revision")
                        != cohort.get("source_repository_revision")
                    or event.get("model_manifest_digest")
                        != cohort.get("model_configuration", {}).get(
                            "model_manifest_digest")):
                raise ValueError("variable_mapping_execution_ledger_schedule_start_invalid")
            schedule_started = True
        elif kind == "slot_started":
            if not schedule_started:
                raise ValueError("variable_mapping_execution_ledger_schedule_start_missing")
            batch_index = event.get("batch_index")
            batch_slot_index = event.get("batch_slot_index")
            run_id = event.get("run_id")
            if (type(batch_index) is not int or type(batch_slot_index) is not int
                    or not isinstance(run_id, str)):
                raise ValueError("variable_mapping_execution_ledger_start_invalid")
            position = batch_slot_positions.get((batch_index, run_id, batch_slot_index))
            if (position is None or position in active
                    or position != started + 1
                    or statuses[position - 1] != "unallocated"):
                raise ValueError("variable_mapping_execution_ledger_slot_reused")
            slot = slots[position - 1]
            if (event.get("global_slot_index") != position
                    or event.get("plan_digest") != slot.get("plan_digest")
                    or event.get("schedule_digest")
                        != recorded_schedule.get("schedule_digest")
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
            slot = slots[position - 1]
            start = active[position]
            status = event.get("status")
            exit_code = event.get("exit_code")
            if (event.get("run_id") != start.get("run_id")
                    or event.get("plan_digest") != start.get("plan_digest")
                    or type(exit_code) is not int
                    or status not in {"completed", "terminal_failure"}
                    or (status == "completed" and exit_code != 0)
                    or (status == "terminal_failure" and exit_code == 0)
                    or event.get("batch_index") != start.get("batch_index")
                    or event.get("batch_slot_index")
                        != start.get("batch_slot_index")
                    or slot.get("run_id") != event.get("run_id")):
                raise ValueError("variable_mapping_execution_ledger_finish_binding_invalid")
            statuses[position - 1] = status
            del active[position]
        elif kind == "schedule_finished":
            expected_status = ("complete" if all(value == "completed"
                for value in statuses) else "incomplete")
            if (active or type(event.get("slots_started")) is not int
                    or event.get("slots_started") != started
                    or event.get("status") != expected_status):
                raise ValueError("variable_mapping_execution_ledger_schedule_finish_invalid")
            schedule_finished = event
        else:
            raise ValueError("variable_mapping_execution_ledger_event_unsupported")
    if not schedule_started or schedule_finished is None or active:
        raise ValueError("variable_mapping_execution_ledger_not_terminal")

    status_counts = {status: statuses.count(status)
        for status in ("completed", "terminal_failure", "unallocated")}
    scheduled_task_digests = [slot["task_digest"] for slot in slots]
    completed_task_digests = [slot["task_digest"]
        for slot, status in zip(slots, statuses, strict=True)
        if status == "completed"]
    if (any(not isinstance(value, str)
                or not value.startswith("sha256:") or len(value) != 71
            for value in (*scheduled_task_digests, *completed_task_digests))
            or len(set(scheduled_task_digests)) != len(scheduled_task_digests)):
        raise ValueError("variable_mapping_execution_schedule_task_digests_invalid")
    body = {
        "schema_version": SCHEMA,
        "cohort_plan_digest": cohort["cohort_plan_digest"],
        "roster_digest": cohort["roster_digest"],
        "source_history_boundary_digest":
            cohort["source_history_boundary_digest"],
        "model_configuration_digest": digest(cohort["model_configuration"]),
        "schedule_digest": recorded_schedule["schedule_digest"],
        "ledger_digest": "sha256:" + hashlib.sha256(ledger_raw).hexdigest(),
        "pair_count": recorded_schedule["pair_count"],
        "source_task_count": len(slots),
        "scheduled_source_task_digests": scheduled_task_digests,
        "completed_source_task_digests": completed_task_digests,
        "slot_status_counts": status_counts,
        "started_slot_count": started,
        "answer_values_retained": False,
        "relation_values_probe_values_and_answers_retained": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--schedule", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    inputs = [args.cohort_plan, args.roster, args.key, args.schedule, args.ledger]
    _require_output_outside(args.output,
        [path.resolve(strict=True).parent for path in inputs])
    _require_private_directory(args.output.parent.resolve(strict=True))
    report = audit(cohort_plan_path=args.cohort_plan, roster_path=args.roster,
        key_path=args.key, schedule_path=args.schedule,
        ledger_path=args.ledger)
    if args.verify_existing:
        if _read_private_plan(args.output) != report:
            raise ValueError("variable_mapping_execution_audit_mismatch")
        print("verified")
    else:
        _write_private_plan(args.output, report)
        print("created")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
