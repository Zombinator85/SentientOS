"""Reconcile answer-free paired outcome summaries without model inference."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


ARMS = ("application_instruction_omitted", "application_instruction_present")
OUTCOMES = ("correct", "incorrect", "abstained")
SUMMARY_SCHEMA = "sentientos.correct_subset_application_series_partial_summary:v1"


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("series_summary_duplicate_key")
        result[key] = value
    return result


def _read_summary(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("series_summary_not_regular")
    if path.stat().st_size > 1_048_576:
        raise ValueError("series_summary_too_large")
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("series_summary_nonstandard_json:" + item)))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("series_summary_unreadable") from exc
    if not isinstance(value, dict):
        raise ValueError("series_summary_object_required")
    return value


def analyze(summary: Mapping[str, Any]) -> dict[str, Any]:
    if summary.get("schema_version") != SUMMARY_SCHEMA:
        raise ValueError("series_summary_schema_invalid")
    semantic = {key: value for key, value in summary.items()
        if key != "summary_digest"}
    if summary.get("summary_digest") != digest(semantic):
        raise ValueError("series_summary_digest_mismatch")
    pairs = summary.get("per_pair")
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("series_summary_pair_list_invalid")
    planned_target = summary.get("planned_valid_pair_target")
    if (summary.get("learning_established") is not False
            or summary.get("authority") is not False
            or summary.get("gpu_testing_paused") is not True
            or type(planned_target) is not int
            or planned_target <= len(pairs)
            or summary.get("status") != "paused_after_operator_gpu_use_request"):
        raise ValueError("series_summary_status_or_claim_invalid")
    aggregate = summary.get("aggregate_outcomes_by_arm")
    if (not isinstance(aggregate, Mapping)
            or set(aggregate) != set(ARMS)):
        raise ValueError("series_summary_aggregate_shape_invalid")

    transition: dict[str, dict[str, int]] = {
        before: {after: 0 for after in OUTCOMES} for before in OUTCOMES}
    by_arm = {arm: Counter({outcome: 0 for outcome in OUTCOMES})
        for arm in ARMS}
    seeds: set[int] = set()
    task_directions = Counter({"negative": 0, "positive": 0, "tie": 0})
    pair_correct_deltas: list[int] = []
    for pair in pairs:
        if not isinstance(pair, Mapping):
            raise ValueError("series_summary_pair_invalid")
        seed = pair.get("task_generation_seed")
        probe_count = pair.get("probe_count")
        matrix = pair.get("outcome_transitions")
        arms = pair.get("by_arm")
        if (type(seed) is not int or seed in seeds
                or type(probe_count) is not int or probe_count <= 0
                or not isinstance(matrix, Mapping)
                or set(matrix) != set(OUTCOMES)
                or not isinstance(arms, Mapping)
                or set(arms) != set(ARMS)):
            raise ValueError("series_summary_pair_binding_invalid")
        seeds.add(seed)
        pair_rows = 0
        for before in OUTCOMES:
            row = matrix[before]
            if not isinstance(row, Mapping) or set(row) != set(OUTCOMES):
                raise ValueError("series_summary_transition_row_invalid")
            for after in OUTCOMES:
                count = row[after]
                if type(count) is not int or count < 0:
                    raise ValueError("series_summary_transition_count_invalid")
                transition[before][after] += count
                by_arm[ARMS[0]][before] += count
                by_arm[ARMS[1]][after] += count
                pair_rows += count
        if pair_rows != probe_count:
            raise ValueError("series_summary_pair_probe_count_mismatch")
        for arm in ARMS:
            counts = arms[arm].get("outcome_counts")
            if (not isinstance(counts, Mapping) or set(counts) != set(OUTCOMES)
                    or any(type(counts[outcome]) is not int
                        or counts[outcome] < 0 for outcome in OUTCOMES)
                    or sum(counts.values()) != probe_count):
                raise ValueError("series_summary_pair_arm_counts_invalid")
            if arm == ARMS[0]:
                mismatch = any(counts[outcome] != sum(
                    matrix[outcome][after] for after in OUTCOMES)
                    for outcome in OUTCOMES)
            else:
                mismatch = any(counts[outcome] != sum(
                    matrix[before][outcome] for before in OUTCOMES)
                    for outcome in OUTCOMES)
            if mismatch:
                raise ValueError("series_summary_pair_transition_mismatch")
        delta = (arms[ARMS[1]]["outcome_counts"]["correct"]
            - arms[ARMS[0]]["outcome_counts"]["correct"])
        if (pair.get("present_minus_omitted_correct_count") != delta
                or pair.get("verified_held_out_probe_overlap") is not True):
            raise ValueError("series_summary_pair_difference_invalid")
        task_directions["positive" if delta > 0 else
            "negative" if delta < 0 else "tie"] += 1
        pair_correct_deltas.append(delta)

    total_probes = sum(pair["probe_count"] for pair in pairs)
    if (summary.get("valid_pair_count") != len(pairs)
            or summary.get("valid_probe_count_per_arm") != total_probes
            or summary.get("task_level_difference_counts") != dict(task_directions)
            or summary.get("present_minus_omitted_correct_count") != (
                by_arm[ARMS[1]]["correct"] - by_arm[ARMS[0]]["correct"])):
        raise ValueError("series_summary_top_level_reconciliation_failed")
    for arm in ARMS:
        counts = aggregate[arm]
        if not isinstance(counts, Mapping):
            raise ValueError("series_summary_arm_aggregate_invalid")
        for outcome in OUTCOMES:
            expected = counts.get(outcome + "_count")
            if type(expected) is not int or expected != by_arm[arm][outcome]:
                raise ValueError("series_summary_aggregate_transition_mismatch")
        answered = counts.get("answered_count")
        abstained = counts.get("abstained_count")
        if (type(answered) is not int or type(abstained) is not int
                or answered + abstained != total_probes
                or answered != by_arm[arm]["correct"] + by_arm[arm]["incorrect"]):
            raise ValueError("series_summary_response_coverage_mismatch")

    total_correct_delta = by_arm[ARMS[1]]["correct"] - by_arm[ARMS[0]]["correct"]
    largest_positive_pair_delta = max(
        (delta for delta in pair_correct_deltas if delta > 0), default=None)
    semantic_report = {
        "schema_version": "sentientos.correct_subset_application_transition_analysis:v2",
        "summary_digest": summary["summary_digest"],
        "valid_pair_count": len(pairs),
        "planned_valid_pair_target": planned_target,
        "remaining_valid_pair_count": planned_target - len(pairs),
        "valid_probe_count_per_arm": total_probes,
        "omitted_to_present_outcome_transitions": transition,
        "outcomes_by_arm": {
            arm: {outcome: by_arm[arm][outcome] for outcome in OUTCOMES}
            for arm in ARMS
        },
        "response_coverage_by_arm": {
            arm: {
                "answered": by_arm[arm]["correct"] + by_arm[arm]["incorrect"],
                "abstained": by_arm[arm]["abstained"],
            } for arm in ARMS
        },
        "present_minus_omitted_correct_count": total_correct_delta,
        "post_hoc_task_level_sensitivity": {
            "pair_correct_count_delta_count": len(pair_correct_deltas),
            "positive_pair_count": task_directions["positive"],
            "zero_pair_count": task_directions["tie"],
            "negative_pair_count": task_directions["negative"],
            "largest_positive_pair_delta": largest_positive_pair_delta,
            "aggregate_delta_after_removing_largest_positive_pair": (
                total_correct_delta - largest_positive_pair_delta
                if largest_positive_pair_delta is not None
                else total_correct_delta),
            "selection_posture": "post_hoc_descriptive_only",
            "inferential_claim": False,
        },
        "answer_values_excluded": True,
        "raw_prompts_and_model_outputs_excluded": True,
        "inference_performed": False,
        "learning_established": False,
        "causal_effect_established": False,
        "authority": False,
    }
    return {**semantic_report, "analysis_digest": digest(semantic_report)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--output", type=Path,
        help="optional answer-free report path; existing files are never replaced")
    parser.add_argument("--verify-existing", action="store_true",
        help="verify an existing output exactly matches the reconstructed report")
    args = parser.parse_args()
    if args.verify_existing and args.output is None:
        parser.error("--verify-existing requires --output")
    report = analyze(_read_summary(args.summary))
    if args.output is not None:
        if args.verify_existing:
            if args.output.is_symlink() or not args.output.is_file():
                raise SystemExit("series_analysis_existing_output_not_regular")
            try:
                existing = json.loads(args.output.read_text(encoding="utf-8"),
                    object_pairs_hook=_unique_object,
                    parse_constant=lambda item: (_ for _ in ()).throw(
                        ValueError("series_analysis_nonstandard_json:" + item)))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise SystemExit("series_analysis_existing_output_unreadable") from exc
            if existing != report:
                raise SystemExit("series_analysis_existing_output_mismatch")
        else:
            if args.output.is_symlink() or args.output.exists():
                raise SystemExit("series_analysis_output_already_exists_or_is_symlink")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            try:
                with args.output.open("x", encoding="utf-8", newline="\n") as handle:
                    json.dump(report, handle, indent=2, sort_keys=True,
                        ensure_ascii=False, allow_nan=False)
                    handle.write("\n")
            except FileExistsError as exc:
                raise SystemExit("series_analysis_output_already_exists") from exc
    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False,
        allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
