#!/usr/bin/env python3
"""Freeze and score the first 14-probe source batch across all 18 mappings."""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _read_private_plan,
    _require_private_directory,
    load_verified_source_cohort_plan,
    load_verified_source_task_plan,
)
from scripts.preflight_resident_historical_examples_pair import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
)
from sentientos.developmental_model_replacement_experiment import (
    verify_variable_mapping_application_roster,
)
from work.audit_variable_mapping_history_candidates import (
    _read_json,
    _verify_score,
)
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
PILOT_RUN_INDEX = 1
PILOT_PROBE_COUNT = 14
PILOT_CONDITIONS = ("history_present", "history_withheld", "history_restored")
PILOT_SCHEDULE_SCHEMA = "sentientos.variable_mapping_source_pilot_schedule:v1"
PILOT_SCORE_SCHEMA = "sentientos.variable_mapping_source_pilot_score:v1"


def _verified_v3_cohort(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    key, _key_file_digest = _read_private_variable_mapping_key(key_path)
    verified = verify_variable_mapping_application_roster(key,
        roster_seed=cohort["roster_seed"], roster=roster)
    if (cohort.get("schema_version") not in {
            "sentientos.variable_mapping_source_cohort_plan:v6",
            "sentientos.variable_mapping_source_cohort_plan:v7"}
            or roster.get("schema_version") !=
                "sentientos.variable_mapping_application_roster:v3"
            or cohort.get("source_slot_count") != 54
            or verified.get("pair_count") != PAIR_COUNT
            or verified.get("roster_digest") != cohort.get("roster_digest")):
        raise ValueError("variable_mapping_pilot_requires_verified_v3_cohort")
    return cohort, roster


def prepare(*, cohort_plan_path: Path, roster_path: Path,
        key_path: Path) -> dict[str, Any]:
    cohort, _roster = _verified_v3_cohort(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path)
    slots = cohort.get("source_slots")
    if not isinstance(slots, list):
        raise ValueError("variable_mapping_pilot_cohort_slots_invalid")
    selected = [slot for slot in slots if isinstance(slot, Mapping)
        and slot.get("source_run_index") == PILOT_RUN_INDEX]
    selected.sort(key=lambda slot: slot["pair_id"])
    expected_pair_ids = {f"variable-mapping-{index:02d}"
        for index in range(1, PAIR_COUNT + 1)}
    if ({slot.get("pair_id") for slot in selected} != expected_pair_ids
            or len(selected) != PAIR_COUNT
            or any(slot.get("task_digest") is None
                for slot in selected)):
        raise ValueError("variable_mapping_pilot_slot_coverage_invalid")
    body = {
        "schema_version": PILOT_SCHEDULE_SCHEMA,
        "cohort_plan_digest": cohort["cohort_plan_digest"],
        "roster_digest": cohort["roster_digest"],
        "source_repository_revision": cohort["source_repository_revision"],
        "source_history_boundary_digest":
            cohort["source_history_boundary_digest"],
        "model_configuration_digest": digest(cohort["model_configuration"]),
        "full_cohort_source_slot_count": cohort["source_slot_count"],
        "pilot_source_slot_count": PAIR_COUNT,
        "pilot_source_run_index": PILOT_RUN_INDEX,
        "probes_per_source_task": PILOT_PROBE_COUNT,
        "condition_ids": list(PILOT_CONDITIONS),
        "planned_model_invocation_count": PAIR_COUNT * len(PILOT_CONDITIONS),
        "pilot_slots": [{
            "pair_id": slot["pair_id"],
            "source_run_index": slot["source_run_index"],
            "plan_path": slot["plan_path"],
            "plan_digest": slot["plan_digest"],
            "run_id": slot["run_id"],
            "task_digest": slot["task_digest"],
            "request_digest": slot["request_digest"],
        } for slot in selected],
        "stop_rule": (
            "Score this predeclared first source batch across all mappings. "
            "Do not use observed answer yield to stop, select, replace, or "
            "omit any later source slot; all continuation slots are already "
            "frozen in the bound cohort. Stop only for a predeclared protocol "
            "validity failure or an operator resource pause, and report an "
            "incomplete cohort without outcome-based continuation."),
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "schedule_digest": digest(body)}


def score(*, cohort_plan_path: Path, roster_path: Path, key_path: Path,
        pilot_schedule_path: Path,
        source_run_roots: list[Path]) -> dict[str, Any]:
    if len(source_run_roots) != PAIR_COUNT:
        raise ValueError("variable_mapping_pilot_score_input_count_invalid")
    cohort, roster = _verified_v3_cohort(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path)
    schedule = _read_private_plan(pilot_schedule_path)
    schedule_body = {key: item for key, item in schedule.items()
        if key != "schedule_digest"}
    if (schedule.get("schema_version") != PILOT_SCHEDULE_SCHEMA
            or schedule.get("schedule_digest") != digest(schedule_body)
            or schedule.get("cohort_plan_digest") != cohort["cohort_plan_digest"]
            or schedule.get("roster_digest") != cohort["roster_digest"]
            or schedule.get("pilot_source_slot_count") != PAIR_COUNT
            or schedule.get("pilot_source_run_index") != PILOT_RUN_INDEX
            or schedule.get("probes_per_source_task") != PILOT_PROBE_COUNT
            or schedule.get("inference_performed") is not False
            or schedule.get("authority") is not False):
        raise ValueError("variable_mapping_pilot_schedule_binding_invalid")
    expected_schedule = prepare(cohort_plan_path=cohort_plan_path,
        roster_path=roster_path, key_path=key_path)
    if schedule != expected_schedule:
        raise ValueError("variable_mapping_pilot_schedule_reconstruction_mismatch")

    slot_by_id = {(slot["pair_id"], slot["source_run_index"]): slot
        for slot in cohort["source_slots"]}
    positive_counts: Counter[int] = Counter()
    score_status_counts: Counter[str] = Counter()
    pair_rows: list[dict[str, Any]] = []
    source_provenance_digests: set[str] = set()
    source_revisions: set[str] = set()
    correct_total = scoreable_probe_total = unscorable_task_count = 0
    incorrect_total = abstained_total = answered_total = 0
    source_result_digests: list[str] = []
    failure_stage_counts: Counter[str] = Counter()
    verified_inference_receipt_count = 0
    for slot, run_root in zip(
            schedule["pilot_slots"], source_run_roots, strict=True):
        pair_id = slot["pair_id"]
        cohort_slot = slot_by_id.get((pair_id, PILOT_RUN_INDEX))
        if (cohort_slot is None or any(cohort_slot.get(field) != slot.get(field)
                for field in ("plan_path", "plan_digest", "run_id",
                    "task_digest", "request_digest"))):
            raise ValueError("variable_mapping_pilot_slot_cohort_binding_invalid")
        plan_path = cohort_plan_path.parent / slot["plan_path"]
        plan, task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=roster_path, key_path=key_path)
        run_root = _require_private_directory(run_root)
        score_path = run_root / "variable-mapping-source-task-score.json"
        failure_path = run_root / "cycle-failure.json"
        if score_path.exists() == failure_path.exists():
            raise ValueError("variable_mapping_pilot_result_missing_or_ambiguous")
        if score_path.exists():
            score_value = _read_json(score_path)
            evidence, examples = _verify_score(score_value, plan=plan,
                task=task, run_root=run_root)
            if score_value.get("cohort_plan_digest") != cohort["cohort_plan_digest"]:
                raise ValueError(
                    "variable_mapping_pilot_score_cohort_binding_invalid")
            if evidence.get("source_repository_revision") != cohort[
                    "source_repository_revision"]:
                raise ValueError(
                    "variable_mapping_pilot_score_source_revision_mismatch")
            probe_count = score_value.get("probe_count")
            status = score_value.get("score_status")
            if (probe_count != PILOT_PROBE_COUNT
                    or status not in {"correct", "incorrect", "selective",
                        "invalid_answer"}):
                raise ValueError("variable_mapping_pilot_score_shape_invalid")
            source_result_digests.append(score_value["score_digest"])
            score_status_counts[status] += 1
            for receipt in score_value.get("source_receipts", []):
                verified_inference_receipt_count += (
                    receipt.get("output_digest") is not None)
            source_provenance_digests.add(evidence["source_provenance_digest"])
            source_revisions.add(evidence["source_repository_revision"])
            result_status = "scored"
            failure_stage = None
            if evidence.get("history_projection_posture") == "owner_score_unusable":
                positive_count = 0
                correct = 0
                unscorable_task_count += 1
                support_scoreable = False
            else:
                positive_count = len(examples)
                correct = score_value.get("correct_example_count")
                incorrect = score_value.get("incorrect_example_count")
                abstained = score_value.get("abstained_example_count")
                positive_inputs = [probe for probe, _answer in examples]
                if (type(correct) is not int or not 0 <= correct <= probe_count
                        or type(incorrect) is not int or incorrect < 0
                        or type(abstained) is not int or abstained < 0
                        or len(set(positive_inputs)) != positive_count
                        or positive_count != correct
                        or incorrect + abstained + correct != probe_count):
                    raise ValueError(
                        "variable_mapping_pilot_positive_support_mismatch")
                scoreable_probe_total += probe_count
                incorrect_total += incorrect
                abstained_total += abstained
                answered_total += correct + incorrect
                support_scoreable = True
        else:
            failure = _read_json(failure_path)
            expected_preregistration = plan["plan_digest"].removeprefix("sha256:")
            source_provenance = failure.get("source_provenance")
            failure_source_provenance = failure.get(
                "source_provenance_at_failure")
            if (failure.get("schema_version") !=
                    "sentientos.rootless_ollama_embodied_cognition_failure:v9"
                    or failure.get("status") != "incomplete"
                    or failure.get("run_id") != slot["run_id"]
                    or failure.get("run_preregistration_digest")
                        != expected_preregistration
                    or failure.get("model_id")
                        != plan["model_configuration"]["model_name"]
                    or failure.get("model_manifest_digest")
                        != plan["model_configuration"][
                            "model_manifest_digest"].removeprefix("sha256:")
                    or failure.get("gpu_layers_requested")
                        != plan["model_configuration"]["gpu_layers"]
                    or failure.get("source_provenance_stable_for_run") is not True
                    or not isinstance(source_provenance, Mapping)
                    or not isinstance(failure_source_provenance, Mapping)
                    or dict(source_provenance) != dict(failure_source_provenance)
                    or source_provenance.get("schema_version") !=
                        "sentientos.source_revision_provenance:v2"
                    or source_provenance.get("observation_status") != "observed"
                    or source_provenance.get("worktree_content_status") != "complete"
                    or source_provenance.get("repository_revision")
                        != cohort["source_repository_revision"]
                    or failure.get("causal_or_learning_claim_made") is not False
                    or not isinstance(failure.get("inference_receipts"), list)):
                raise ValueError("variable_mapping_pilot_failure_binding_invalid")
            source_provenance_digests.add(digest(dict(source_provenance)))
            source_revisions.add(source_provenance["repository_revision"])
            source_result_digests.append(digest(failure))
            status = "incomplete_run"
            score_status_counts[status] += 1
            failure_stage = failure.get("stage")
            if (not isinstance(failure_stage, str)
                    or re.fullmatch(r"[a-z0-9_]{1,64}", failure_stage) is None):
                failure_stage = "unknown"
            failure_stage_counts[failure_stage] += 1
            result_status = "incomplete"
            positive_count = 0
            correct = 0
            unscorable_task_count += 1
            support_scoreable = False
        correct_total += correct
        if support_scoreable:
            positive_counts[positive_count] += 1
        pair_rows.append({
            "pair_id": pair_id,
            "source_run_index": PILOT_RUN_INDEX,
            "task_digest": slot["task_digest"],
            "result_status": result_status,
            "result_digest": source_result_digests[-1],
            "score_status": status,
            "failure_stage": failure_stage,
            "history_projection_posture": (evidence[
                "history_projection_posture"] if result_status == "scored"
                else "not_scored_incomplete_run"),
            "support_scoreable": support_scoreable,
            "correct_distinct_positive_count": (positive_count
                if support_scoreable else None),
            "correct_count_in_scoreable_opportunities": (correct
                if support_scoreable else None),
            "incorrect_count_in_scoreable_opportunities": (incorrect
                if support_scoreable else None),
            "abstained_count_in_scoreable_opportunities": (abstained
                if support_scoreable else None),
            "answered_count_in_scoreable_opportunities": (
                correct + incorrect if support_scoreable else None),
            "candidate_support_gate_reached": (positive_count >= 3
                if support_scoreable else None),
        })
    if (scoreable_probe_total !=
            (PAIR_COUNT - unscorable_task_count) * PILOT_PROBE_COUNT
            or correct_total + incorrect_total + abstained_total
                != scoreable_probe_total
            or answered_total != correct_total + incorrect_total):
        raise ValueError("variable_mapping_pilot_outcome_totals_invalid")
    if len(source_provenance_digests) != 1 or len(source_revisions) != 1:
        raise ValueError("variable_mapping_pilot_source_provenance_mixed")
    if len({row["pair_id"] for row in pair_rows}) != PAIR_COUNT:
        raise ValueError("variable_mapping_pilot_pair_coverage_invalid")

    body = {
        "schema_version": PILOT_SCORE_SCHEMA,
        "cohort_plan_digest": cohort["cohort_plan_digest"],
        "pilot_schedule_digest": schedule["schedule_digest"],
        "roster_digest": roster["roster_digest"],
        "source_repository_revision": next(iter(source_revisions)),
        "source_provenance_digest": next(iter(source_provenance_digests)),
        "pair_count": PAIR_COUNT,
        "source_task_count": PAIR_COUNT,
        "source_runs_per_pair_observed": 1,
        "probes_per_source_task": PILOT_PROBE_COUNT,
        "scoreable_mapping_count": PAIR_COUNT - unscorable_task_count,
        "planned_probe_opportunities": PAIR_COUNT * PILOT_PROBE_COUNT,
        "scoreable_probe_opportunities": scoreable_probe_total,
        "correct_count_in_scoreable_opportunities": correct_total,
        "incorrect_count_in_scoreable_opportunities": incorrect_total,
        "abstained_count_in_scoreable_opportunities": abstained_total,
        "answered_count_in_scoreable_opportunities": answered_total,
        "answerability_over_scoreable_probe_opportunities": (
            answered_total / scoreable_probe_total
            if scoreable_probe_total else None),
        "unscorable_task_count": unscorable_task_count,
        "verified_inference_receipt_count": verified_inference_receipt_count,
        "correct_count_in_planned_opportunities": correct_total,
        "correct_yield_over_planned_opportunities":
            correct_total / (PAIR_COUNT * PILOT_PROBE_COUNT),
        "correct_yield_over_scoreable_probe_opportunities": (
            correct_total / scoreable_probe_total
            if scoreable_probe_total else None),
        "positive_support_count_histogram": {
            str(count): positive_counts[count]
            for count in sorted(positive_counts)},
        "positive_support_histogram_scope": "scoreable_mappings_only",
        "mapping_count_reaching_three_distinct_positives": sum(
            row["candidate_support_gate_reached"] is True
            for row in pair_rows),
        "source_task_result_status_counts": dict(sorted(score_status_counts.items())),
        "incomplete_failure_stage_counts": dict(sorted(failure_stage_counts.items())),
        "source_result_digest_set_commitment": digest(sorted(source_result_digests)),
        "mapping_results": sorted(pair_rows, key=lambda row: row["pair_id"]),
        "continuation_authorized": False,
        "model_inference_performed_by_analyzer": False,
        "learning_established": False,
        "authority": False,
        "private_paths_and_answer_values_retained": False,
    }
    return {**body, "pilot_score_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    prepare_parser = modes.add_parser("prepare")
    prepare_parser.add_argument("--cohort-plan", type=Path, required=True)
    prepare_parser.add_argument("--roster", type=Path, required=True)
    prepare_parser.add_argument("--key", type=Path, required=True)
    prepare_parser.add_argument("--output", type=Path, required=True)
    prepare_parser.add_argument("--verify-existing", action="store_true")
    score_parser = modes.add_parser("score")
    score_parser.add_argument("--cohort-plan", type=Path, required=True)
    score_parser.add_argument("--roster", type=Path, required=True)
    score_parser.add_argument("--key", type=Path, required=True)
    score_parser.add_argument("--pilot-schedule", type=Path, required=True)
    score_parser.add_argument("--source-run-roots", type=Path,
        nargs=PAIR_COUNT, required=True)
    score_parser.add_argument("--output", type=Path, required=True)
    score_parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()

    cohort_plan = args.cohort_plan.expanduser().resolve(strict=True)
    roster = args.roster.expanduser().resolve(strict=True)
    key = args.key.expanduser().resolve(strict=True)
    if args.command == "prepare":
        _require_output_outside(args.output, [cohort_plan.parent, roster.parent,
            key.parent])
        value = prepare(cohort_plan_path=cohort_plan, roster_path=roster,
            key_path=key)
    else:
        schedule = args.pilot_schedule.expanduser().resolve(strict=True)
        run_roots = [path.expanduser().resolve(strict=True)
            for path in args.source_run_roots]
        roots = {cohort_plan.parent, roster.parent, key.parent,
            schedule.parent, *run_roots}
        _require_output_outside(args.output, list(roots))
        value = score(cohort_plan_path=cohort_plan, roster_path=roster,
            key_path=key, pilot_schedule_path=schedule,
            source_run_roots=run_roots)
    print(_persist_or_verify(value, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
