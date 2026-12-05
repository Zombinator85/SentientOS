"""Summarize completed correct-subset application pairs without inference."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.prepare_correct_subset_application_analysis import prepare as prepare_plan
from work.rootless_history_boundary_campaign import _persist_or_verify
from work.summarize_rootless_history_campaign_calibration import _read_json


SCORE_PREFIX = "correct_subset_application_pair_score_seed_"
SCORE_SCHEMAS = {
    "sentientos.correct_subset_application_pair_score:v1",
    "sentientos.correct_subset_application_pair_score:v2",
}
OUTCOMES = ("correct", "incorrect", "abstained")
_HEX_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
_SCOPED_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
PLANNED_VALID_TASK_SEEDS = frozenset({
    768250620, 768250621, 768250623, 768250624, 768250625, 768250626,
    768250627, 768250628, 768250629, 768250630, 768250631, 768250634,
    768250635, 768250636, 768250637, 768250642, 768250643, 768250645,
})


def summarize(score_root: Path, readiness_path: Path, *,
        protocol_root: Path | None = None,
        artifact_root: Path | None = None) -> dict[str, Any]:
    readiness = _read_json(readiness_path)
    target = readiness.get("planned_valid_pair_target")
    expected_completed = readiness.get("completed_receipt_bound_pair_count")
    expected_ready = readiness.get("additional_verified_ready_pair_count")
    if (readiness.get("schema_version") !=
            "sentientos.correct_subset_application_preinference_readiness:v1"
            or readiness.get("report_digest") != digest({
                key: value for key, value in readiness.items()
                if key != "report_digest"})
            or type(target) is not int or target < 1
            or target != len(PLANNED_VALID_TASK_SEEDS)
            or type(expected_completed) is not int or expected_completed < 0
            or type(expected_ready) is not int or expected_ready < 0
            or expected_completed + expected_ready != target):
        raise ValueError("correct_subset_application_readiness_invalid")

    ready_rows = readiness.get("verified_ready_pairs")
    ready_seeds = readiness.get("verified_ready_task_generation_seeds")
    if (not isinstance(ready_rows, list) or len(ready_rows) != expected_ready
            or any(not isinstance(row, dict) for row in ready_rows)
            or not isinstance(ready_seeds, list)
            or any(type(seed) is not int for seed in ready_seeds)
            or len(set(ready_seeds)) != expected_ready
            or {row.get("task_generation_seed") for row in ready_rows
                if isinstance(row, dict)} != set(ready_seeds)):
        raise ValueError("correct_subset_application_ready_pair_set_invalid")
    planned_order_counts: Counter[str] = Counter()
    planned_task_digests: list[str] = []
    protocol_dir = protocol_root or Path(__file__).resolve().parent
    artifact_dir = artifact_root or score_root
    for ready in ready_rows:
        seed = ready["task_generation_seed"]
        candidates = []
        for plan_path in protocol_dir.glob(
                f"correct_subset_application_analysis_plan_seed_{seed}*_20261202.json"):
            plan = _read_json(plan_path)
            if plan.get("analysis_plan_digest") == ready.get("analysis_plan_digest"):
                candidates.append(plan)
        if len(candidates) != 1:
            raise ValueError("correct_subset_application_ready_plan_ambiguous")
        plan = candidates[0]
        if (plan.get("analysis_plan_digest") != digest({
                    key: value for key, value in plan.items()
                    if key != "analysis_plan_digest"})
                or plan.get("owner_pair_preview_digest")
                    != ready.get("pair_preview_digest")
                or plan.get("preflight_report_digest")
                    != ready.get("preflight_report_digest")
                or not isinstance(plan.get("task_digest"), str)
                or not plan.get("task_digest")
                or plan.get("arm_order") not in (
                    ["application_instruction_present",
                        "application_instruction_omitted"],
                    ["application_instruction_omitted",
                        "application_instruction_present"])):
            raise ValueError("correct_subset_application_ready_plan_binding_invalid")
        planned_task_digests.append(plan["task_digest"])
        planned_order_counts["first:" + plan["arm_order"][0]] += 1

    paths = sorted(score_root.glob(SCORE_PREFIX + "*.json"))
    scores: list[tuple[int, dict[str, Any], str, tuple[str, str]]] = []
    seen_seeds: set[int] = set()
    seen_runs: set[str] = set()
    seen_plans: set[str] = set()
    seen_tasks: set[str] = set()
    shared_context: dict[str, Any] | None = None
    arm_order_counts: Counter[str] = Counter()
    score_schema_counts: Counter[str] = Counter()
    wrong_answer_comparison = Counter()
    for path in paths:
        match = re.fullmatch(
            r"correct_subset_application_pair_score_seed_(\d+)_20261202"
            r"(?:_run_v\d+)?\.json", path.name)
        if match is None:
            raise ValueError("correct_subset_application_score_filename_invalid")
        seed = int(match.group(1))
        version_suffix = ("_run_v" + re.search(
            r"_run_v(\d+)", path.name).group(1)
            if re.search(r"_run_v(\d+)", path.name) else "")
        protocol_stem = (
            f"correct_subset_application_{{kind}}_seed_{seed}_20261202"
            f"{version_suffix}.json")
        preview_path = artifact_dir / protocol_stem.format(kind="prompt_preview")
        preview = _read_json(preview_path)
        analysis_path = (Path(__file__).resolve().parent
            / protocol_stem.format(kind="analysis_plan"))
        if not analysis_path.is_file():
            analysis_path = score_root / protocol_stem.format(
                kind="analysis_plan")
        analysis = _read_json(analysis_path)
        verification_path = artifact_dir / protocol_stem.format(
            kind="prompt_preview_verification")
        reconstructed_plan = prepare_plan(preview_path, verification_path)
        report = _read_json(path)
        ablation = preview.get("correct_subset_application_instruction_ablation")
        if (preview.get("schema_version") !=
                "sentientos.resident_correct_subset_application_prompt_preview:v1"
                or preview.get("task_generation_seed") != seed
                or preview.get("task_family_id") != readiness.get("task_family_id")
                or not isinstance(ablation, dict)
                or analysis.get("schema_version") !=
                    "sentientos.correct_subset_application_analysis_plan:v1"
                or analysis != reconstructed_plan
                or analysis.get("owner_pair_preview_digest")
                    != preview.get("pair_preview_digest")
                or analysis.get("task_digest") != preview.get("task_digest")
                or analysis.get("task_family_id") != preview.get("task_family_id")
                or analysis.get("probe_count") != preview.get("transfer_probe_count")
                or analysis.get("invocation_prompt_digests")
                    != preview.get("invocation_prompt_digests")
                or analysis.get("history_record_set_digest")
                    != ablation.get("selected_record_set_digest")
                or not isinstance(analysis.get("task_digest"), str)
                or analysis["task_digest"] in seen_tasks):
            raise ValueError("correct_subset_application_pair_protocol_binding_invalid")
        context = {
            "task_family_id": preview["task_family_id"],
            "source_model_identity_digest": preview["source_model_identity_digest"],
            "snapshot_digest": preview["snapshot_digest"],
            "source_receipt_digest": preview["source_receipt_digest"],
            "generation_config_digest": preview["generation_config_digest"],
            "owner_prompt_char_budget": preview["owner_prompt_char_budget"],
            "preflight_source_sha256": preview["preflight_source_sha256"],
            "resident_cognition_source_sha256": preview[
                "resident_cognition_source_sha256"],
            "task_factory_source_sha256": preview["task_factory_source_sha256"],
            "source_cycle_id": preview["cycle_root_id"],
            "history_record_set_digest": ablation["selected_record_set_digest"],
        }
        if shared_context is None:
            shared_context = context
        elif shared_context != context:
            raise ValueError("correct_subset_application_cross_pair_context_mismatch")
        score_schema = report.get("schema_version")
        if (seed in seen_seeds
                or score_schema not in SCORE_SCHEMAS
                or report.get("analysis_is_descriptive_single_pair") is not True
                or report.get("authority") is not False
                or report.get("learning_established") is not False
                or report.get("probe_count") != 12
                or report.get("score_digest") != digest({
                    key: value for key, value in report.items()
                    if key != "score_digest"})
                or report.get("analysis_plan_digest")
                    != analysis.get("analysis_plan_digest")
                or report.get("preflight_report_digest")
                    != analysis.get("preflight_report_digest")
                or report.get("owner_pair_preview_digest")
                    != preview.get("pair_preview_digest")
                or not isinstance(report.get("run_id"), str)
                or report["run_id"] in seen_runs
                or not isinstance(report.get("analysis_plan_digest"), str)
                or report["analysis_plan_digest"] in seen_plans):
            raise ValueError("correct_subset_application_pair_score_invalid")
        arms = report.get("by_arm")
        if not isinstance(arms, dict) or set(arms) != {
                "application_instruction_present", "application_instruction_omitted"}:
            raise ValueError("correct_subset_application_pair_arms_invalid")
        for arm in arms.values():
            counts = arm.get("outcome_counts") if isinstance(arm, dict) else None
            if (not isinstance(counts, dict) or set(counts) != set(OUTCOMES)
                    or any(type(counts[item]) is not int or counts[item] < 0
                        for item in OUTCOMES)
                    or sum(counts.values()) != 12
                    or type(arm.get("correct_count")) is not int
                    or arm["correct_count"] != counts["correct"]
                    or type(arm.get("answered_count")) is not int
                    or arm["answered_count"] !=
                        counts["correct"] + counts["incorrect"]
                    or type(arm.get(
                        "answered_confidence_brier_squared_error_sum")) is not int
                    or arm["answered_confidence_brier_squared_error_sum"] < 0
                    or type(arm.get("brier_scored_answer_count")) is not int
                    or arm["answered_confidence_brier_squared_error_sum"] >
                        arm["brier_scored_answer_count"] * 100_000_000
                    or not 0 <= arm["brier_scored_answer_count"] <= arm[
                        "answered_count"]
                    or not isinstance(arm.get("receipt_digest"), str)
                    or _HEX_DIGEST.fullmatch(arm["receipt_digest"]) is None
                    or not isinstance(arm.get("objective_score_digest"), str)
                    or _SCOPED_DIGEST.fullmatch(
                        arm["objective_score_digest"]) is None):
                raise ValueError("correct_subset_application_pair_counts_invalid")
        expected_delta = (arms["application_instruction_present"]["correct_count"]
            - arms["application_instruction_omitted"]["correct_count"])
        report_delta = report.get(
            "application_instruction_present_minus_omitted_correct_count")
        if type(report_delta) is not int or report_delta != expected_delta:
            raise ValueError("correct_subset_application_pair_delta_invalid")
        transitions = report.get("omitted_to_present_outcome_transitions")
        if not isinstance(transitions, dict) or set(transitions) != set(OUTCOMES):
            raise ValueError("correct_subset_application_pair_transitions_invalid")
        if any(not isinstance(transitions[before], dict)
                or set(transitions[before]) != set(OUTCOMES)
                or any(type(transitions[before][after]) is not int
                    or transitions[before][after] < 0 for after in OUTCOMES)
                for before in OUTCOMES):
            raise ValueError("correct_subset_application_pair_transitions_invalid")
        if any(sum(transitions[before].values()) != arms[
                "application_instruction_omitted"]["outcome_counts"][before]
                for before in OUTCOMES) or any(sum(
                    transitions[before][after] for before in OUTCOMES)
                != arms["application_instruction_present"]["outcome_counts"][after]
                for after in OUTCOMES):
            raise ValueError("correct_subset_application_pair_transition_margins_invalid")
        score_schema_counts[score_schema] += 1
        if score_schema == "sentientos.correct_subset_application_pair_score:v2":
            comparison = report.get("incorrect_to_incorrect_answer_comparison")
            if (not isinstance(comparison, dict)
                    or set(comparison) != {"paired_incorrect_count",
                        "same_wrong_answer_count", "changed_wrong_answer_count",
                        "answer_values_retained"}
                    or comparison.get("answer_values_retained") is not False
                    or any(type(comparison.get(key)) is not int
                        or comparison[key] < 0 for key in (
                            "paired_incorrect_count", "same_wrong_answer_count",
                            "changed_wrong_answer_count"))
                    or comparison["paired_incorrect_count"] != transitions[
                        "incorrect"]["incorrect"]
                    or comparison["same_wrong_answer_count"]
                        + comparison["changed_wrong_answer_count"]
                            != comparison["paired_incorrect_count"]):
                raise ValueError(
                    "correct_subset_application_wrong_answer_comparison_invalid")
            wrong_answer_comparison.update(comparison)
        seen_seeds.add(seed)
        seen_runs.add(report["run_id"])
        seen_plans.add(report["analysis_plan_digest"])
        seen_tasks.add(analysis["task_digest"])
        arm_order = tuple(analysis["arm_order"])
        arm_order_counts["first:" + arm_order[0]] += 1
        scores.append((seed, report, analysis["task_digest"], arm_order))

    if len(scores) != expected_completed:
        raise ValueError("correct_subset_application_completed_score_count_mismatch")
    if (seen_seeds & set(ready_seeds)
            or seen_seeds | set(ready_seeds) != PLANNED_VALID_TASK_SEEDS
            or len(set(planned_task_digests)) != expected_ready
            or set(planned_task_digests) & seen_tasks):
        raise ValueError("correct_subset_application_cohort_membership_invalid")
    score_rows = []
    total_counts = {arm: Counter() for arm in (
        "application_instruction_omitted", "application_instruction_present")}
    total_brier = {arm: {"squared_error_sum_basis_points_squared": 0,
        "scored_answer_count": 0} for arm in total_counts}
    total_transitions: Counter[tuple[str, str]] = Counter()
    order_strata: dict[str, dict[str, Any]] = {}
    pair_deltas: list[int] = []
    for seed, report, task_digest, arm_order in scores:
        omitted = report["by_arm"]["application_instruction_omitted"]
        present = report["by_arm"]["application_instruction_present"]
        delta = present["correct_count"] - omitted["correct_count"]
        pair_deltas.append(delta)
        order_key = "first:" + arm_order[0]
        stratum = order_strata.setdefault(order_key, {
            "pair_deltas": [],
            "by_arm": {arm: Counter() for arm in total_counts},
            "transitions": Counter(),
        })
        stratum["pair_deltas"].append(delta)
        for arm in total_counts:
            total_counts[arm].update(report["by_arm"][arm]["outcome_counts"])
            stratum["by_arm"][arm].update(
                report["by_arm"][arm]["outcome_counts"])
            total_brier[arm]["squared_error_sum_basis_points_squared"] += report[
                "by_arm"][arm]["answered_confidence_brier_squared_error_sum"]
            total_brier[arm]["scored_answer_count"] += report[
                "by_arm"][arm]["brier_scored_answer_count"]
        for before in OUTCOMES:
            for after in OUTCOMES:
                total_transitions[before, after] += report[
                    "omitted_to_present_outcome_transitions"][before][after]
                stratum["transitions"][before, after] += report[
                    "omitted_to_present_outcome_transitions"][before][after]
        score_rows.append({
            "task_generation_seed": seed,
            "task_digest": task_digest,
            "arm_order": list(arm_order),
            "run_id": report["run_id"],
            "analysis_plan_digest": report["analysis_plan_digest"],
            "pair_preview_digest": report["owner_pair_preview_digest"],
            "pair_score_digest": report["score_digest"],
            "omitted_correct_count": omitted["correct_count"],
            "present_correct_count": present["correct_count"],
            "present_minus_omitted_correct_count": delta,
        })

    aggregate = {
        arm: {outcome: total_counts[arm][outcome] for outcome in OUTCOMES}
        for arm in total_counts
    }
    transition_aggregate = {before: {
        after: total_transitions[before, after] for after in OUTCOMES}
        for before in OUTCOMES}
    order_stratified = {}
    for order_key, stratum in sorted(order_strata.items()):
        deltas = stratum["pair_deltas"]
        order_stratified[order_key] = {
            "pair_count": len(deltas),
            "correct_count_difference_present_minus_omitted": sum(deltas),
            "positive_pair_delta_count": sum(value > 0 for value in deltas),
            "zero_pair_delta_count": sum(value == 0 for value in deltas),
            "negative_pair_delta_count": sum(value < 0 for value in deltas),
            "by_arm": {arm: {outcome: stratum["by_arm"][arm][outcome]
                for outcome in OUTCOMES} for arm in total_counts},
            "omitted_to_present_outcome_transitions": {
                before: {after: stratum["transitions"][before, after]
                    for after in OUTCOMES} for before in OUTCOMES},
        }
    calibration_summary = {}
    for arm, values in total_brier.items():
        scored_count = values["scored_answer_count"]
        squared_error_sum = values["squared_error_sum_basis_points_squared"]
        calibration_summary[arm] = {
            **values,
            "normalized_mean_brier_score_millionths": (
                (squared_error_sum + scored_count * 50) // (scored_count * 100)
                if scored_count else None),
        }
    normalized_brier_difference = (
        calibration_summary["application_instruction_present"][
            "normalized_mean_brier_score_millionths"]
        - calibration_summary["application_instruction_omitted"][
            "normalized_mean_brier_score_millionths"]
        if all(calibration_summary[arm][
                "normalized_mean_brier_score_millionths"] is not None
            for arm in total_brier) else None)
    projected_order_counts = Counter(arm_order_counts)
    projected_order_counts.update(planned_order_counts)
    cohort_complete = len(scores) == target
    aggregate_correct_delta = (
        total_counts["application_instruction_present"]["correct"]
        - total_counts["application_instruction_omitted"]["correct"])
    largest_positive_pair_delta = max(
        (value for value in pair_deltas if value > 0), default=None)
    pair_deltas_ordered = sorted(pair_deltas)
    middle = len(pair_deltas_ordered) // 2
    median_pair_delta = (
        pair_deltas_ordered[middle] if len(pair_deltas_ordered) % 2
        else (pair_deltas_ordered[middle - 1] + pair_deltas_ordered[middle]) / 2
        if pair_deltas_ordered else None)
    report = {
        "schema_version": (
            "sentientos.correct_subset_application_interim_cohort_summary:v12"
            if score_schema_counts.get(
                "sentientos.correct_subset_application_pair_score:v2", 0)
            else "sentientos.correct_subset_application_interim_cohort_summary:v11"),
        "readiness_report_digest": readiness.get("report_digest"),
        "planned_valid_pair_target": target,
        "completed_receipt_bound_pair_count": len(scores),
        "additional_verified_ready_pair_count": expected_ready,
        "unrun_ready_pair_count": expected_ready,
        "cohort_complete": cohort_complete,
        "model_invoked_during_summarization": False,
        "source_pair_scores_are_inference_results": True,
        "authority": False,
        "learning_established": False,
        "analysis_posture": ("descriptive_complete_planned_cohort"
            if cohort_complete else "interim_descriptive_only_incomplete_cohort"),
        "shared_source_context": shared_context,
        "shared_source_context_digest": digest(shared_context),
        "unique_task_instance_count": len(seen_tasks),
        "verified_ready_unrun_task_instance_count": len(set(planned_task_digests)),
        "completed_and_ready_unique_task_instance_count": (
            len(seen_tasks | set(planned_task_digests))),
        "arm_order_counts": dict(sorted(arm_order_counts.items())),
        "verified_ready_unrun_arm_order_counts": dict(sorted(
            planned_order_counts.items())),
        "projected_final_arm_order_counts_if_all_ready_pairs_run": dict(
            sorted(projected_order_counts.items())),
        "by_arm": aggregate,
        "calibration": calibration_summary,
        "answered_only_normalized_brier_difference_present_minus_omitted_millionths": (
            normalized_brier_difference),
        "answered_accuracy": {arm: {
            "correct_count": total_counts[arm]["correct"],
            "answered_count": (total_counts[arm]["correct"]
                + total_counts[arm]["incorrect"]),
        } for arm in total_counts},
        "omitted_to_present_outcome_transitions": transition_aggregate,
        "order_stratified_descriptive_results": order_stratified,
        "completed_pair_present_minus_omitted_correct_deltas": pair_deltas,
        "mean_completed_pair_correct_delta_numerator": aggregate_correct_delta,
        "mean_completed_pair_correct_delta_denominator": len(pair_deltas),
        "median_completed_pair_correct_delta": median_pair_delta,
        "largest_positive_completed_pair_delta": largest_positive_pair_delta,
        "post_hoc_largest_positive_pair_sensitivity": {
            "post_hoc_descriptive_only": True,
            "removed_pair_count": 1 if largest_positive_pair_delta is not None else 0,
            "aggregate_correct_delta_after_removal": (
                aggregate_correct_delta - largest_positive_pair_delta
                if largest_positive_pair_delta is not None else aggregate_correct_delta),
            "inferential_claim": False,
        },
        "positive_pair_delta_count": sum(value > 0 for value in pair_deltas),
        "zero_pair_delta_count": sum(value == 0 for value in pair_deltas),
        "negative_pair_delta_count": sum(value < 0 for value in pair_deltas),
        "aggregate_correct_count_difference_present_minus_omitted": (
            aggregate_correct_delta),
        "pairs": score_rows,
    }
    if score_schema_counts.get("sentientos.correct_subset_application_pair_score:v2", 0):
        report["pair_score_schema_counts"] = dict(sorted(score_schema_counts.items()))
        report["incorrect_to_incorrect_answer_comparison"] = {
            "scored_pair_count": score_schema_counts[
                "sentientos.correct_subset_application_pair_score:v2"],
            "paired_incorrect_count": wrong_answer_comparison[
                "paired_incorrect_count"],
            "same_wrong_answer_count": wrong_answer_comparison[
                "same_wrong_answer_count"],
            "changed_wrong_answer_count": wrong_answer_comparison[
                "changed_wrong_answer_count"],
            "answer_values_retained": False,
            "same_answer_proves_rejected_rule_repetition": False,
        }
    return {**report, "summary_digest": digest(report)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-root", type=Path, required=True)
    parser.add_argument("--readiness", type=Path, required=True)
    parser.add_argument("--protocol-root", type=Path,
        help="directory containing the frozen per-seed analysis plans")
    parser.add_argument("--artifact-root", type=Path,
        help="directory containing the frozen per-seed previews and verifications")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    report = summarize(args.score_root, args.readiness,
        protocol_root=args.protocol_root, artifact_root=args.artifact_root)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
