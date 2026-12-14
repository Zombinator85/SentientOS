"""Freeze a complete nonadaptive execution order for a v6 source cohort.

This CPU-only schedule contains private plan locators and provenance digests,
not probe inputs, answers, or held-out application material. It does not run a
model or authorize inference.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
from typing import Any, Mapping

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
    SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA,
    load_verified_source_cohort_plan,
)
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
SOURCE_RUN_COUNT = 3
SOURCE_CONDITIONS = (
    "history_present", "history_withheld", "history_restored")
SCHEDULE_SCHEMA = "sentientos.variable_mapping_source_execution_schedule:v1"
FOCUSED_SCHEDULE_SCHEMA = "sentientos.variable_mapping_source_execution_schedule:v2"
SINGLE_SOURCE_SCHEDULE_SCHEMA = "sentientos.variable_mapping_source_execution_schedule:v3"
SLOT_FIELDS = (
    "pair_id", "source_run_index", "plan_path", "plan_digest", "run_id",
    "task_digest", "request_digest")


def _focus_pair_id(cohort_plan_digest: str) -> str:
    """Choose one source mapping from the frozen plan, before outcomes exist."""
    if (not isinstance(cohort_plan_digest, str)
            or not cohort_plan_digest.startswith("sha256:")):
        raise ValueError("source_execution_schedule_cohort_digest_invalid")
    selector = hashlib.sha256(
        b"sentientos.variable_mapping_feedback_focus_pair:v1\0"
        + cohort_plan_digest.encode("ascii")).digest()
    index = int.from_bytes(selector[:8], "big") % PAIR_COUNT + 1
    return f"variable-mapping-{index:02d}"


def build(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path, focused_pair_id: str | None = None,
        focused_source_run_index: int | None = None
        ) -> dict[str, Any]:
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    if (cohort.get("schema_version") not in {
                SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
                SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}
            or cohort.get("pair_count") != PAIR_COUNT
            or cohort.get("source_slot_count") != PAIR_COUNT * SOURCE_RUN_COUNT):
        raise ValueError("source_execution_schedule_requires_complete_batched_cohort")
    raw_slots = cohort.get("source_slots")
    if not isinstance(raw_slots, list) or len(raw_slots) != PAIR_COUNT * SOURCE_RUN_COUNT:
        raise ValueError("source_execution_schedule_slot_count_invalid")

    expected_pairs = {f"variable-mapping-{index:02d}"
        for index in range(1, PAIR_COUNT + 1)}
    selected_focus = _focus_pair_id(cohort["cohort_plan_digest"])
    if (focused_pair_id is not None
            and (not isinstance(focused_pair_id, str)
                or focused_pair_id != selected_focus)):
        raise ValueError("source_execution_schedule_focus_pair_invalid")
    if (focused_source_run_index is not None
            and (focused_pair_id is None
                or type(focused_source_run_index) is not int
                or focused_source_run_index not in range(1, SOURCE_RUN_COUNT + 1))):
        raise ValueError("source_execution_schedule_focus_run_invalid")
    scheduled_pairs = ({focused_pair_id} if focused_pair_id is not None
        else expected_pairs)
    batches: list[dict[str, Any]] = []
    seen: set[tuple[str, int]] = set()
    run_indices = ((focused_source_run_index,)
        if focused_source_run_index is not None
        else tuple(range(1, SOURCE_RUN_COUNT + 1)))
    for run_index in run_indices:
        selected = [slot for slot in raw_slots
            if isinstance(slot, Mapping)
            and slot.get("source_run_index") == run_index
            and (focused_source_run_index is None
                or run_index == focused_source_run_index)
            and slot.get("pair_id") in scheduled_pairs]
        pair_ids = {slot.get("pair_id") for slot in selected}
        if (len(selected) != len(scheduled_pairs)
                or pair_ids != scheduled_pairs
                or any(type(slot.get("source_run_index")) is not int
                    or any(not isinstance(slot.get(field), str)
                        for field in SLOT_FIELDS if field != "source_run_index")
                    for slot in selected)):
            raise ValueError("source_execution_schedule_batch_coverage_invalid")
        selected.sort(key=lambda slot: slot["pair_id"])
        batch_slots = []
        for slot in selected:
            key = (slot["pair_id"], run_index)
            if key in seen:
                raise ValueError("source_execution_schedule_slot_reused")
            seen.add(key)
            batch_slots.append({field: slot[field] for field in SLOT_FIELDS})
        batch_calls = len(batch_slots) * len(SOURCE_CONDITIONS)
        timeout_seconds = cohort["execution_limits"].get(
            "inference_timeout_seconds")
        if type(timeout_seconds) is not int or timeout_seconds <= 0:
            raise ValueError("source_execution_schedule_timeout_invalid")
        batches.append({
            "batch_index": run_index,
            "source_run_index": run_index,
            "source_slot_count": len(batch_slots),
            "planned_model_invocation_count": batch_calls,
            "timeout_only_upper_bound_seconds": batch_calls * timeout_seconds,
            "slots": batch_slots,
        })

    expected_scheduled_slots = len(scheduled_pairs) * len(run_indices)
    if len(seen) != expected_scheduled_slots:
        raise ValueError("source_execution_schedule_cohort_coverage_invalid")
    total_calls = sum(row["planned_model_invocation_count"] for row in batches)
    timeout_seconds = cohort["execution_limits"]["inference_timeout_seconds"]
    body = {
        "schema_version": (SINGLE_SOURCE_SCHEDULE_SCHEMA
            if focused_source_run_index is not None else
            FOCUSED_SCHEDULE_SCHEMA if focused_pair_id is not None else
            SCHEDULE_SCHEMA),
        "cohort_plan_digest": cohort["cohort_plan_digest"],
        "roster_digest": cohort["roster_digest"],
        "source_history_boundary_digest":
            cohort["source_history_boundary_digest"],
        "source_repository_revision": cohort["source_repository_revision"],
        "model_configuration_digest": digest(cohort["model_configuration"]),
        "conditions_per_source_task": list(SOURCE_CONDITIONS),
        "pair_count": len(scheduled_pairs),
        **({"cohort_pair_count": PAIR_COUNT,
            "focused_pair_id": focused_pair_id,
            "focused_pair_selection_rule":
                "cohort_plan_digest_hash_mod_pair_count:v1"}
            if focused_pair_id is not None else {}),
        "source_runs_per_pair": (1 if focused_source_run_index is not None
            else SOURCE_RUN_COUNT),
        **({"source_run_index": focused_source_run_index,
            "cohort_source_runs_per_pair": SOURCE_RUN_COUNT,
            "single_source_exploratory_pilot": True}
            if focused_source_run_index is not None else {}),
        "source_slot_count": len(seen),
        "planned_model_invocation_count": total_calls,
        "inference_timeout_seconds_per_call": timeout_seconds,
        "timeout_only_upper_bound_seconds": total_calls * timeout_seconds,
        "timeout_only_upper_bound_minutes": total_calls * timeout_seconds / 60,
        "batches": batches,
        "stop_rule": (
            ("Execute only the preselected source attempt for the named mapping. "
                "This is a single-source exploratory acquisition; retain its "
                "independently scored labels as historical evidence, without "
                "claiming accumulated learning. Do not retry or replace a "
                "terminal slot.")
            if focused_source_run_index is not None else
            ("Execute the three preselected source attempts for the named "
                "mapping in order. Selection is frozen before inference; do "
                "not replace or stop slots based on answer yield. Preserve "
                "all terminal records and do not retry a terminal slot.")
            if focused_pair_id is not None else
            "Execute the frozen batches in order. Do not select, replace, "
            "omit, or stop slots based on observed answer yield. A protocol "
            "validity failure or operator resource pause may leave the cohort "
            "incomplete; preserve all completed and terminal slot records, "
            "and do not retry a terminal slot."),
        "held_out_material_included": False,
        "inference_performed": False,
        "authority": False,
    }
    return {**body, "schedule_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--focused-source-feedback", action="store_true",
        help="select one mapping deterministically from the cohort digest")
    parser.add_argument("--focused-source-feedback-run-index", type=int,
        choices=range(1, SOURCE_RUN_COUNT + 1),
        help="run one preselected source attempt for an exploratory pilot")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    cohort_plan = args.cohort_plan.resolve(strict=True)
    roster = args.roster.resolve(strict=True)
    key = args.key.resolve(strict=True)
    _require_output_outside(args.output, [cohort_plan.parent,
        roster.parent, key.parent])
    try:
        focused_pair_id = None
        if args.focused_source_feedback and args.focused_source_feedback_run_index:
            parser.error("choose focused-source-feedback or its run-index variant")
        if args.focused_source_feedback or args.focused_source_feedback_run_index:
            cohort = load_verified_source_cohort_plan(
                cohort_plan_path=cohort_plan, target_plan_path=None,
                roster_path=roster, key_path=key)
            focused_pair_id = _focus_pair_id(cohort["cohort_plan_digest"])
        report = build(cohort_plan_path=cohort_plan,
            roster_path=roster, key_path=key,
            focused_pair_id=focused_pair_id,
            focused_source_run_index=args.focused_source_feedback_run_index)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
