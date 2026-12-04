"""Reduce 18 frozen variable-mapping pair scores without inference."""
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
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside


PAIR_COUNT = 18
PROBE_COUNT = 12
ARMS = ("application_instruction_omitted", "application_instruction_present")
OUTCOMES = ("correct", "incorrect", "abstained")
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_SCOPED = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("variable_mapping_cohort_json_duplicate_key")
        result[key] = value
    return result


def _read(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("variable_mapping_cohort_input_too_large")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_cohort_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_cohort_object_required")
    return value


def _pair_plan_semantic(row: dict[str, Any], cohort_digest: str,
        roster_digest: str) -> dict[str, Any]:
    semantic = {
        "schema_version": "sentientos.variable_mapping_application_pair_analysis_plan:v2",
        "cohort_plan_digest": cohort_digest,
        "pair_id": row["pair_id"],
        "roster_digest": roster_digest,
        "base_analysis_plan_digest": row["base_analysis_plan_digest"],
        "preflight_report_digest": row["preflight_report_digest"],
        "pair_preview_digest": row["pair_preview_digest"],
        "task_digest": row["task_digest"],
        "probe_binding_set_digest": row["probe_binding_set_digest"],
        "history_record_set_digest": row["history_record_set_digest"],
        "slope_sign_stratum": row["slope_sign_stratum"],
        "offset_stratum": row["offset_stratum"],
        "task_generation_seed": row["task_generation_seed"],
        "arm_order": row["application_arm_order"],
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "pair_analysis_plan_digest": digest(semantic)}


def summarize(plan: dict[str, Any], score_paths: list[Path]) -> dict[str, Any]:
    if (plan.get("schema_version") !=
            "sentientos.variable_mapping_application_cohort_analysis_plan:v2"
            or type(plan.get("pair_count")) is not int
            or plan["pair_count"] != PAIR_COUNT
            or plan.get("probe_count_per_pair") != PROBE_COUNT
            or plan.get("inference_performed") is not False
            or plan.get("learning_established") is not False
            or plan.get("authority") is not False
            or len(score_paths) != PAIR_COUNT):
        raise ValueError("variable_mapping_cohort_plan_invalid")
    cohort_semantic = {key: value for key, value in plan.items()
        if key not in {"cohort_plan_digest", "pair_analysis_plans"}}
    cohort_digest = plan.get("cohort_plan_digest")
    rows = plan.get("pairs")
    if (not isinstance(cohort_digest, str) or _SCOPED.fullmatch(cohort_digest) is None
            or cohort_digest != digest(cohort_semantic)
            or not isinstance(rows, list) or len(rows) != PAIR_COUNT
            or not isinstance(plan.get("pair_analysis_plans"), list)
            or len(plan["pair_analysis_plans"]) != PAIR_COUNT):
        raise ValueError("variable_mapping_cohort_plan_digest_invalid")
    by_id = {row.get("pair_id"): row for row in rows if isinstance(row, dict)}
    if (len(by_id) != PAIR_COUNT
            or not isinstance(plan.get("roster_digest"), str)
            or _SCOPED.fullmatch(plan["roster_digest"]) is None
            or any(not isinstance(row.get("pair_id"), str)
                or not isinstance(row.get("task_generation_seed"), int)
                or type(row.get("task_generation_seed")) is not int
                or any(not isinstance(row.get(field), str)
                    or _SCOPED.fullmatch(row[field]) is None for field in (
                        "task_digest", "protocol_digest", "preflight_report_digest",
                        "pair_preview_digest", "probe_binding_set_digest",
                        "base_analysis_plan_digest", "history_record_set_digest"))
                for row in rows)):
        raise ValueError("variable_mapping_cohort_pair_roster_invalid")
    expected_plans = [_pair_plan_semantic(row, cohort_digest,
        plan["roster_digest"]) for row in sorted(rows, key=lambda item: item["pair_id"])]
    if plan["pair_analysis_plans"] != expected_plans:
        raise ValueError("variable_mapping_cohort_pair_plans_invalid")
    slope_counts = Counter(row.get("slope_sign_stratum") for row in rows)
    offset_counts = Counter(row.get("offset_stratum") for row in rows)
    arm_order_counts = Counter(tuple(row.get("application_arm_order", ()))
        for row in rows)
    if (slope_counts != Counter({"negative": 9, "positive": 9})
            or offset_counts != Counter({"low": 6, "middle": 6, "high": 6})
            or arm_order_counts != Counter({
                ("application_instruction_present",
                    "application_instruction_omitted"): 9,
                ("application_instruction_omitted",
                    "application_instruction_present"): 9})
            or len({row.get("task_generation_seed") for row in rows}) != PAIR_COUNT
            or len({row.get("task_digest") for row in rows}) != PAIR_COUNT):
        raise ValueError("variable_mapping_cohort_plan_allocation_invalid")

    scores: dict[str, dict[str, Any]] = {}
    receipt_digests: set[str] = set()
    run_ids: set[str] = set()
    for path in score_paths:
        report = _read(path)
        pair_id = report.get("pair_id")
        row = by_id.get(pair_id)
        pair_plan = next((item for item in expected_plans
            if item["pair_id"] == pair_id), None)
        if (row is None or pair_plan is None
                or report.get("schema_version") !=
                    "sentientos.variable_mapping_application_pair_score:v2"
                or report.get("cohort_plan_digest") != cohort_digest
                or report.get("pair_analysis_plan_digest") !=
                    pair_plan["pair_analysis_plan_digest"]
                or report.get("task_digest") != row["task_digest"]
                or report.get("task_generation_seed") != row["task_generation_seed"]
                or report.get("analysis_plan_digest")
                    != row["base_analysis_plan_digest"]
                or report.get("run_id") != "rootless-cognition-cycle-"
                    + row["base_analysis_plan_digest"][7:27]
                or report.get("arm_order") != row["application_arm_order"]
                or report.get("preflight_report_digest") !=
                    row["preflight_report_digest"]
                or report.get("pair_preview_digest") != row["pair_preview_digest"]
                or report.get("probe_count") != PROBE_COUNT
                or report.get("pair_status") not in {
                    "scored", "unscorable_response_contract_failure"}
                or report.get("inference_performed") is not True
                or report.get("authority") is not False
                or report.get("learning_established") is not False
                or report.get("score_digest") != digest({key: value
                    for key, value in report.items() if key != "score_digest"})
                or pair_id in scores):
            raise ValueError("variable_mapping_cohort_pair_score_binding_invalid")
        if report["run_id"] in run_ids:
            raise ValueError("variable_mapping_cohort_run_reused")
        run_ids.add(report["run_id"])
        arms = report.get("by_arm")
        if not isinstance(arms, dict) or set(arms) != set(ARMS):
            raise ValueError("variable_mapping_cohort_pair_arms_invalid")
        failure_counts: dict[str, int] = {}
        for arm in ARMS:
            summary = arms[arm]
            if not isinstance(summary, dict):
                raise ValueError("variable_mapping_cohort_pair_counts_invalid")
            failure_count = summary.get("response_contract_failure_count")
            if (type(failure_count) is not int
                    or not 0 <= failure_count <= 1
                    or not isinstance(summary.get("receipt_digest"), str)
                    or _HEX.fullmatch(summary["receipt_digest"]) is None
                    or not isinstance(summary.get("objective_score_digest"), str)
                    or _SCOPED.fullmatch(summary["objective_score_digest"]) is None):
                raise ValueError("variable_mapping_cohort_pair_counts_invalid")
            identity_copy = summary.get("identity_copy_answer_diagnostic")
            if (not isinstance(identity_copy, dict)
                    or identity_copy.get("answer_values_retained") is not False
                    or identity_copy.get("probe_count") != PROBE_COUNT):
                raise ValueError(
                    "variable_mapping_cohort_identity_copy_diagnostic_invalid")
            if identity_copy.get("status") == "scored":
                counts = (identity_copy.get("answers_equal_to_probe_count"),
                    identity_copy.get("incorrect_answers_equal_to_probe_count"),
                    identity_copy.get("answered_probe_count"))
                if (identity_copy.get("failure_status") is not None
                        or any(type(value) is not int or value < 0
                            or value > PROBE_COUNT for value in counts)
                        or counts[1] > counts[0] or counts[0] > counts[2]):
                    raise ValueError(
                        "variable_mapping_cohort_identity_copy_counts_invalid")
            elif identity_copy.get("status") == "response_contract_failure":
                if (failure_count != 1
                        or identity_copy.get("failure_status") not in {
                            "invalid_answer", "output_unavailable",
                            "output_truncated"}
                        or any(identity_copy.get(field) is not None for field in (
                            "answers_equal_to_probe_count",
                            "incorrect_answers_equal_to_probe_count",
                            "answered_probe_count"))):
                    raise ValueError(
                        "variable_mapping_cohort_identity_copy_failure_invalid")
            else:
                raise ValueError(
                    "variable_mapping_cohort_identity_copy_status_invalid")
            failure_counts[arm] = failure_count
            if summary["receipt_digest"] in receipt_digests:
                raise ValueError("variable_mapping_cohort_receipt_reused")
            receipt_digests.add(summary["receipt_digest"])
        if report["pair_status"] == "unscorable_response_contract_failure":
            statuses = report.get("response_contract_failure_status_by_arm")
            if (not isinstance(statuses, dict) or set(statuses) != set(ARMS)
                    or not any(failure_counts.values())
                    or any((statuses[arm] is None) != (failure_counts[arm] == 0)
                        or ("outcome_counts" in arms[arm])
                        or (statuses[arm] is not None and statuses[arm] not in {
                            "invalid_answer", "output_unavailable", "output_truncated"})
                        for arm in ARMS)
                    or "application_instruction_present_minus_omitted_correct_count"
                        in report
                    or "omitted_to_present_outcome_transitions" in report):
                raise ValueError("variable_mapping_cohort_pair_failure_status_invalid")
        else:
            if any(failure_counts.values()):
                raise ValueError("variable_mapping_cohort_scored_pair_has_failure")
            for arm in ARMS:
                summary = arms[arm]
                if summary["identity_copy_answer_diagnostic"].get(
                        "status") != "scored":
                    raise ValueError(
                        "variable_mapping_cohort_scored_identity_copy_missing")
                counts = summary.get("outcome_counts")
                if (not isinstance(counts, dict) or set(counts) != set(OUTCOMES)
                        or any(type(counts[outcome]) is not int or counts[outcome] < 0
                            for outcome in OUTCOMES)
                        or sum(counts.values()) != PROBE_COUNT
                        or type(summary.get("correct_count")) is not int
                        or summary["correct_count"] != counts["correct"]
                        or type(summary.get("answered_count")) is not int
                        or summary["answered_count"] != counts["correct"] + counts["incorrect"]
                        or identity_copy["answered_probe_count"] != summary[
                            "answered_count"]
                        or identity_copy[
                            "incorrect_answers_equal_to_probe_count"] > counts[
                                "incorrect"]
                        or identity_copy[
                            "answers_equal_to_probe_count"] - identity_copy[
                                "incorrect_answers_equal_to_probe_count"] > counts[
                                    "correct"]):
                    raise ValueError("variable_mapping_cohort_pair_counts_invalid")
            expected_delta = (arms["application_instruction_present"]["correct_count"]
                - arms["application_instruction_omitted"]["correct_count"])
            if report.get("application_instruction_present_minus_omitted_correct_count") != expected_delta:
                raise ValueError("variable_mapping_cohort_pair_delta_invalid")
            transitions = report.get("omitted_to_present_outcome_transitions")
            if (not isinstance(transitions, dict) or set(transitions) != set(OUTCOMES)
                    or any(not isinstance(transitions[before], dict)
                        or set(transitions[before]) != set(OUTCOMES)
                        or any(type(transitions[before][after]) is not int
                            or transitions[before][after] < 0 for after in OUTCOMES)
                        for before in OUTCOMES)
                    or any(sum(transitions[before].values()) != arms[
                        "application_instruction_omitted"]["outcome_counts"][before]
                        for before in OUTCOMES)
                    or any(sum(transitions[before][after] for before in OUTCOMES)
                        != arms["application_instruction_present"]["outcome_counts"][after]
                        for after in OUTCOMES)):
                raise ValueError("variable_mapping_cohort_pair_transitions_invalid")
        if (report.get("slope_sign_stratum") != row["slope_sign_stratum"]
                or report.get("offset_stratum") != row["offset_stratum"]):
            raise ValueError("variable_mapping_cohort_pair_stratum_invalid")
        scores[pair_id] = report

    if set(scores) != set(by_id):
        raise ValueError("variable_mapping_cohort_score_coverage_incomplete")
    totals = {arm: Counter() for arm in ARMS}
    transitions_total: Counter[tuple[str, str]] = Counter()
    strata: dict[str, dict[str, Any]] = {}
    pair_deltas: list[int] = []
    output_pairs = []
    for row in sorted(rows, key=lambda item: item["pair_id"]):
        report = scores[row["pair_id"]]
        scored = report["pair_status"] == "scored"
        delta = (report["application_instruction_present_minus_omitted_correct_count"]
            if scored else None)
        if scored:
            pair_deltas.append(delta)
        for dimension, stratum in (("slope_sign", row["slope_sign_stratum"]),
                ("offset", row["offset_stratum"])):
            bucket = strata.setdefault(dimension + ":" + stratum, {
                "pair_count": 0, "pair_deltas": [],
                "scored_pair_count": 0, "unscorable_pair_count": 0,
                "by_arm": {arm: Counter() for arm in ARMS},
                "answered_count_by_arm": Counter(),
                "identity_copy_answers_by_arm": Counter(),
                "identity_copy_errors_by_arm": Counter(),
                "identity_copy_answered_probes_by_arm": Counter(),
                "response_contract_failures": Counter()})
            bucket["pair_count"] += 1
            if scored:
                bucket["scored_pair_count"] += 1
                bucket["pair_deltas"].append(delta)
                for arm in ARMS:
                    bucket["by_arm"][arm].update(
                        report["by_arm"][arm]["outcome_counts"])
                    bucket["answered_count_by_arm"][arm] += report[
                        "by_arm"][arm]["answered_count"]
                    diagnostic = report["by_arm"][arm][
                        "identity_copy_answer_diagnostic"]
                    bucket["identity_copy_answers_by_arm"][arm] += diagnostic[
                        "answers_equal_to_probe_count"]
                    bucket["identity_copy_errors_by_arm"][arm] += diagnostic[
                        "incorrect_answers_equal_to_probe_count"]
                    bucket["identity_copy_answered_probes_by_arm"][arm] += (
                        diagnostic["answered_probe_count"])
            else:
                bucket["unscorable_pair_count"] += 1
            for arm in ARMS:
                bucket["response_contract_failures"][arm] += report[
                    "by_arm"][arm]["response_contract_failure_count"]
        if scored:
            for arm in ARMS:
                totals[arm].update(report["by_arm"][arm]["outcome_counts"])
            for before in OUTCOMES:
                for after in OUTCOMES:
                    transitions_total[before, after] += report[
                        "omitted_to_present_outcome_transitions"][before][after]
        output_pairs.append({
            "pair_id": row["pair_id"],
            "task_generation_seed": row["task_generation_seed"],
            "task_digest": row["task_digest"],
            "run_id": report["run_id"],
            "slope_sign_stratum": row["slope_sign_stratum"],
            "offset_stratum": row["offset_stratum"],
            "arm_order": row["application_arm_order"],
            "pair_score_digest": report["score_digest"],
            "pair_status": report["pair_status"],
            "present_minus_omitted_correct_count": delta,
            "answered_count_by_arm": ({arm: report["by_arm"][arm][
                "answered_count"] for arm in ARMS} if scored else None),
            "response_contract_failure_status_by_arm": report.get(
                "response_contract_failure_status_by_arm"),
            "identity_copy_answer_diagnostic_by_arm": {arm: report[
                "by_arm"][arm]["identity_copy_answer_diagnostic"]
                for arm in ARMS},
        })
    stratum_report = {}
    for name, bucket in sorted(strata.items()):
        deltas = bucket["pair_deltas"]
        stratum_report[name] = {
            "pair_count": bucket["pair_count"],
            "scored_pair_count": bucket["scored_pair_count"],
            "unscorable_pair_count": bucket["unscorable_pair_count"],
            "mean_correct_count_difference_numerator": sum(deltas),
            "mean_correct_count_difference_denominator": len(deltas),
            "positive_pair_delta_count": sum(value > 0 for value in deltas),
            "zero_pair_delta_count": sum(value == 0 for value in deltas),
            "negative_pair_delta_count": sum(value < 0 for value in deltas),
            "by_arm": {arm: {outcome: bucket["by_arm"][arm][outcome]
                for outcome in OUTCOMES} for arm in ARMS},
            "answered_count_by_arm": {arm: bucket[
                "answered_count_by_arm"][arm] for arm in ARMS},
            "identity_copy_answer_count_by_arm": {arm: bucket[
                "identity_copy_answers_by_arm"][arm] for arm in ARMS},
            "incorrect_identity_copy_answer_count_by_arm": {arm: bucket[
                "identity_copy_errors_by_arm"][arm] for arm in ARMS},
            "identity_copy_scored_answer_count_by_arm": {arm: bucket[
                "identity_copy_answered_probes_by_arm"][arm] for arm in ARMS},
            "response_contract_failure_count_by_arm": dict(
                sorted(bucket["response_contract_failures"].items())),
        }
    scored_pair_count = len(pair_deltas)
    unscorable_pair_count = PAIR_COUNT - scored_pair_count
    report = {
        "schema_version": "sentientos.variable_mapping_application_cohort_summary:v2",
        "cohort_plan_digest": cohort_digest,
        "pair_count": PAIR_COUNT,
        "probe_count_per_pair": PROBE_COUNT,
        "total_probe_slots_per_arm": PAIR_COUNT * PROBE_COUNT,
        "cohort_complete": unscorable_pair_count == 0,
        "scored_pair_count": scored_pair_count,
        "unscorable_pair_count": unscorable_pair_count,
        "scored_probe_slots_per_arm": scored_pair_count * PROBE_COUNT,
        "model_invoked_during_summarization": False,
        "by_arm": {arm: {outcome: totals[arm][outcome] for outcome in OUTCOMES}
            for arm in ARMS},
        "answered_count_by_arm": {arm: totals[arm]["correct"]
            + totals[arm]["incorrect"] for arm in ARMS},
        "identity_copy_answer_count_by_arm": {arm: sum(
            scores[row["pair_id"]]["by_arm"][arm][
                "identity_copy_answer_diagnostic"][
                    "answers_equal_to_probe_count"]
            for row in rows if scores[row["pair_id"]]["pair_status"] == "scored")
            for arm in ARMS},
        "incorrect_identity_copy_answer_count_by_arm": {arm: sum(
            scores[row["pair_id"]]["by_arm"][arm][
                "identity_copy_answer_diagnostic"][
                    "incorrect_answers_equal_to_probe_count"]
            for row in rows if scores[row["pair_id"]]["pair_status"] == "scored")
            for arm in ARMS},
        "identity_copy_scored_answer_count_by_arm": {arm: sum(
            scores[row["pair_id"]]["by_arm"][arm][
                "identity_copy_answer_diagnostic"]["answered_probe_count"]
            for row in rows if scores[row["pair_id"]]["pair_status"] == "scored")
            for arm in ARMS},
        "aggregate_correct_count_difference_present_minus_omitted": (
            totals["application_instruction_present"]["correct"]
            - totals["application_instruction_omitted"]["correct"]
            if scored_pair_count else None),
        "mean_pair_correct_count_difference_numerator": sum(pair_deltas),
        "mean_pair_correct_count_difference_denominator": scored_pair_count,
        "positive_pair_delta_count": sum(value > 0 for value in pair_deltas),
        "zero_pair_delta_count": sum(value == 0 for value in pair_deltas),
        "negative_pair_delta_count": sum(value < 0 for value in pair_deltas),
        "omitted_to_present_outcome_transitions": {before: {
            after: transitions_total[before, after] for after in OUTCOMES}
            for before in OUTCOMES},
        "transition_table_scored_pair_count": scored_pair_count,
        "stratum_summaries": stratum_report,
        "response_contract_failure_count_by_arm": {arm: sum(
            scores[row["pair_id"]]["by_arm"][arm][
                "response_contract_failure_count"] for row in rows)
            for arm in ARMS},
        "pairs": output_pairs,
        "inferential_significance_test": False,
        "causal_learning_claim": False,
        "authority": False,
    }
    return {**report, "summary_digest": digest(report)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--pair-scores", type=Path, nargs=PAIR_COUNT, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    plan = _read(args.cohort_plan.resolve(strict=True))
    scores = [path.resolve(strict=True) for path in args.pair_scores]
    _require_output_outside(args.output, [args.cohort_plan, *scores])
    report = summarize(plan, scores)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
