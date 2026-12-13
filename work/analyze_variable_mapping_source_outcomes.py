#!/usr/bin/env python3
"""Build an answer-free diagnostic of a frozen variable-mapping source cohort.

This CPU-only analysis binds the completed score artifacts to their objective
runs, the verified candidate audit, and either its source-admission summary or
the frozen target precommit that anchors the exact audit file. It publishes
counts and digest commitments only; source tasks and outputs stay in private
custody.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


CONDITIONS = ("history_present", "history_withheld", "history_restored")
PAIR_COUNT = 18
MINIMUM_DISTINCT_POSITIVES = 3


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("source_outcome_input_not_regular_file")
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("source_outcome_input_too_large")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("source_outcome_duplicate_json_key")
            result[key] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("source_outcome_json_constant:" + item)))
    if not isinstance(value, dict):
        raise ValueError("source_outcome_object_required")
    return value


def _verify_object_digest(value: Mapping[str, Any], field: str,
        error: str) -> str:
    claimed = value.get(field)
    body = {key: item for key, item in value.items() if key != field}
    if not isinstance(claimed, str) or claimed != digest(body):
        raise ValueError(error)
    return claimed


def _score_paths(root: Path, *, roster_digest: str,
        cohort_plan_digest: str) -> list[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("source_outcome_private_root_invalid")
    selected: list[Path] = []
    for path in root.rglob("variable-mapping-source-task-score.json"):
        if path.is_symlink() or not path.is_file():
            raise ValueError("source_outcome_score_path_invalid")
        score = _read_json(path)
        if (score.get("roster_digest") == roster_digest
                and score.get("cohort_plan_digest") == cohort_plan_digest):
            selected.append(path)
    return sorted(selected)


def _analyze(*, source_root: Path, candidate_audit_path: Path,
        source_yield_path: Path | None = None,
        source_precommit_path: Path | None = None) -> dict[str, Any]:
    candidate = _read_json(candidate_audit_path)
    candidate_digest = _verify_object_digest(candidate, "audit_digest",
        "source_outcome_candidate_audit_digest_invalid")
    roster_digest = candidate.get("roster_digest")
    cohort_plan_digest = candidate.get("cohort_plan_digest")
    if not isinstance(roster_digest, str) or not isinstance(cohort_plan_digest, str):
        raise ValueError("source_outcome_candidate_identity_invalid")
    source_yield_digest: str | None = None
    source_precommit_digest: str | None = None
    candidate_audit_file_sha256: str | None = None
    if source_yield_path is not None:
        source_yield = _read_json(source_yield_path)
        source_yield_digest = _verify_object_digest(source_yield, "summary_digest",
            "source_outcome_yield_summary_digest_invalid")
        attempt = source_yield.get("distinct_roster_source_attempt")
        if (not isinstance(attempt, Mapping)
                or attempt.get("roster_digest") != roster_digest
                or attempt.get("cohort_plan_digest") != cohort_plan_digest
                or attempt.get("candidate_audit_digest") != candidate_digest
                or source_yield.get("held_out_application_gate") !=
                    "closed_insufficient_score_verified_support"
                or source_yield.get("held_out_application_inference_performed") is not False):
            raise ValueError("source_outcome_input_binding_invalid")
    else:
        if source_precommit_path is None:
            raise ValueError("source_outcome_direct_precommit_required")
        precommit = _read_json(source_precommit_path)
        source_precommit_digest = _verify_object_digest(precommit,
            "precommit_digest", "source_outcome_precommit_digest_invalid")
        candidate_audit_file_sha256 = hashlib.sha256(
            candidate_audit_path.read_bytes()).hexdigest()
        if (candidate.get("schema_version") !=
                "sentientos.variable_mapping_history_candidate_audit:v5"
                or candidate.get("source_task_count") != PAIR_COUNT * 3
                or candidate.get("inference_performed") is not False
                or candidate.get("learning_established") is not False
                or candidate.get("authority") is not False
                or candidate.get("relation_values_probe_values_and_answers_retained") is not False
                or precommit.get("schema_version") !=
                    "sentientos.context_bound_v7_target_precommit:v1"
                or precommit.get("candidate_audit_path") !=
                    str(candidate_audit_path.resolve())
                or precommit.get("candidate_audit_file_sha256") !=
                    candidate_audit_file_sha256
                or precommit.get("candidate_audit_digest") != candidate_digest
                or precommit.get("source_roster_digest") != roster_digest
                or precommit.get("source_cohort_plan_digest") != cohort_plan_digest):
            raise ValueError("source_outcome_direct_candidate_audit_binding_invalid")

    paths = _score_paths(source_root, roster_digest=roster_digest,
        cohort_plan_digest=cohort_plan_digest)
    runs_per_pair = candidate.get("source_runs_per_pair",
        candidate.get("source_task_count", 0) // PAIR_COUNT)
    if (type(runs_per_pair) is not int or runs_per_pair < 2
            or candidate.get("source_task_count")
                != PAIR_COUNT * runs_per_pair
            or len(paths) != PAIR_COUNT * runs_per_pair):
        raise ValueError("source_outcome_cohort_slot_count_invalid")

    condition_counts = {condition: Counter() for condition in CONDITIONS}
    pair_condition_counts: dict[str, dict[str, Counter[str]]] = {}
    run_statuses: Counter[str] = Counter()
    history_binding_count = 0
    score_digests: list[str] = []
    run_digests: list[str] = []
    seen_slots: set[tuple[str, int]] = set()
    probe_counts: set[int] = set()
    pair_support = candidate.get("pairs")
    if (not isinstance(pair_support, list) or len(pair_support) != PAIR_COUNT
            or candidate.get("pair_count") != PAIR_COUNT
            or candidate.get("source_task_count") != PAIR_COUNT * runs_per_pair):
        raise ValueError("source_outcome_candidate_pair_count_invalid")

    for score_path in paths:
        score = _read_json(score_path)
        score_body = {key: value for key, value in score.items()
            if key != "score_digest"}
        if score.get("score_digest") != digest(score_body):
            raise ValueError("source_outcome_score_digest_invalid")
        pair_id = score.get("pair_id")
        run_index = score.get("source_run_index")
        if (not isinstance(pair_id, str) or type(run_index) is not int
                or not 1 <= run_index <= runs_per_pair
                or (pair_id, run_index) in seen_slots):
            raise ValueError("source_outcome_slot_identity_invalid")
        seen_slots.add((pair_id, run_index))
        pair_counts = pair_condition_counts.setdefault(pair_id, {
            condition: Counter() for condition in CONDITIONS})
        score_digests.append(score["score_digest"])
        run_statuses[str(score.get("score_status"))] += 1
        history_binding_count += score.get("source_history_score_binding") == \
            "verified_exact_source_run_score_to_history_binding"

        probe_count = score.get("probe_count")
        if type(probe_count) is not int or probe_count < 1:
            raise ValueError("source_outcome_probe_count_invalid")
        probe_counts.add(probe_count)
        run_path = (score_path.parent / "resident-cognition" / "state"
            / "developmental_experiments" / "runs"
            / (str(score.get("objective_run_id")) + ".json"))
        run = _read_json(run_path)
        if (run.get("run_id") != score.get("objective_run_id")
                or run.get("run_digest") != score.get("objective_run_digest")):
            raise ValueError("source_outcome_objective_run_binding_invalid")
        run_digests.append(run["run_digest"])
        rows = run.get("objective_scores")
        if not isinstance(rows, list) or len(rows) != len(CONDITIONS):
            raise ValueError("source_outcome_condition_rows_invalid")
        by_condition = {row.get("condition_id"): row.get("score")
            for row in rows if isinstance(row, Mapping)}
        if set(by_condition) != set(CONDITIONS):
            raise ValueError("source_outcome_condition_ids_invalid")
        if (score.get("condition_score_digests") != [
                by_condition[condition].get("score_digest")
                for condition in CONDITIONS]
                or score.get("condition_correct_counts") != [
                    by_condition[condition].get("correct_count")
                    for condition in CONDITIONS]):
            raise ValueError("source_outcome_condition_score_binding_invalid")

        for condition in CONDITIONS:
            condition_score = by_condition[condition]
            probes = condition_score.get("probe_results")
            if (not isinstance(probes, list)
                    or condition_score.get("probe_count") != probe_count):
                raise ValueError("source_outcome_probe_rows_invalid")
            if not probes and condition_score.get("status") == "invalid_answer":
                if condition_score.get("correct_count") != 0:
                    raise ValueError("source_outcome_invalid_answer_count_mismatch")
                condition_counts[condition]["unscorable"] += probe_count
                pair_counts[condition]["unscorable"] += probe_count
                pair_counts[condition]["probe_opportunities"] += probe_count
                continue
            if len(probes) != probe_count:
                raise ValueError("source_outcome_probe_rows_invalid")
            observed_correct = 0
            for probe in probes:
                if not isinstance(probe, Mapping):
                    raise ValueError("source_outcome_probe_row_invalid")
                correct = probe.get("correct")
                answer = probe.get("observed_answer")
                if type(correct) is bool and type(answer) is int:
                    kind = "correct" if correct else "incorrect"
                    observed_correct += correct
                    if not correct and answer == probe.get("probe_input"):
                        condition_counts[condition]["wrong_copied_input"] += 1
                        pair_counts[condition]["wrong_copied_input"] += 1
                elif (correct is None and answer is None
                        and probe.get("abstained") is True):
                    kind = "abstained"
                else:
                    raise ValueError("source_outcome_probe_outcome_invalid")
                condition_counts[condition][kind] += 1
                pair_counts[condition][kind] += 1
                pair_counts[condition]["probe_opportunities"] += 1
            if condition_score.get("correct_count") != observed_correct:
                raise ValueError("source_outcome_correct_count_mismatch")

    expected_slots = {(f"variable-mapping-{index:02d}", run_index)
        for index in range(1, PAIR_COUNT + 1)
        for run_index in range(1, runs_per_pair + 1)}
    if (seen_slots != expected_slots
            or len(probe_counts) != 1
            or set(pair_condition_counts) != {
                f"variable-mapping-{index:02d}"
                for index in range(1, PAIR_COUNT + 1)}):
        raise ValueError("source_outcome_roster_shape_invalid")

    paired_contrasts: dict[str, dict[str, Counter[str]]] = {
        contrast: {metric: Counter() for metric in (
            "correct", "incorrect", "abstained", "unscorable",
            "wrong_copied_input")}
        for contrast in (
            "history_present_vs_withheld", "history_restored_vs_withheld",
            "history_restored_vs_present")}
    pair_level_outcomes = []
    for pair_id in sorted(pair_condition_counts):
        conditions_for_pair = pair_condition_counts[pair_id]
        condition_summary = {
            condition: {metric: conditions_for_pair[condition][metric]
                for metric in ("correct", "incorrect", "abstained",
                    "unscorable", "wrong_copied_input",
                    "probe_opportunities")}
            for condition in CONDITIONS}
        contrasts_for_pair: dict[str, dict[str, int]] = {}
        for contrast, (left, right) in {
                "history_present_vs_withheld": (
                    "history_present", "history_withheld"),
                "history_restored_vs_withheld": (
                    "history_restored", "history_withheld"),
                "history_restored_vs_present": (
                    "history_restored", "history_present")}.items():
            metric_deltas = {}
            for metric in paired_contrasts[contrast]:
                delta = (conditions_for_pair[left][metric]
                    - conditions_for_pair[right][metric])
                metric_deltas[f"{metric}_delta"] = delta
                direction = "greater" if delta > 0 else (
                    "less" if delta < 0 else "equal")
                paired_contrasts[contrast][metric][direction] += 1
            contrasts_for_pair[contrast] = metric_deltas
        pair_level_outcomes.append({
            "pair_id": pair_id,
            "source_runs_aggregated": runs_per_pair,
            "condition_outcome_counts": condition_summary,
            "paired_count_deltas": contrasts_for_pair,
        })
    pair_level_contrast_directions = {
        contrast: {metric: {
            direction: paired_contrasts[contrast][metric][direction]
            for direction in ("greater", "equal", "less")}
            for metric in paired_contrasts[contrast]}
        for contrast in paired_contrasts}
    audited_score_digests: list[str] = []
    for row in pair_support:
        values = row.get("source_score_digests")
        if not isinstance(values, list):
            raise ValueError("source_outcome_audit_score_bindings_invalid")
        audited_score_digests.extend(values)
    if sorted(audited_score_digests) != sorted(score_digests):
        raise ValueError("source_outcome_audit_score_digest_set_mismatch")

    support_histogram = Counter()
    for row in pair_support:
        if not isinstance(row, Mapping):
            raise ValueError("source_outcome_candidate_row_invalid")
        if row.get("candidate_status") == "unscorable_source_record_unavailable":
            continue
        value = row.get("verified_positive_distinct_input_count")
        if type(value) is not int or value < 0:
            raise ValueError("source_outcome_positive_support_count_invalid")
        support_histogram[str(value)] += 1

    body = {
        "schema_version": "sentientos.variable_mapping_source_outcome_diagnostic:v5",
        "roster_digest": roster_digest,
        "cohort_plan_digest": cohort_plan_digest,
        "candidate_audit_digest": candidate_digest,
        "candidate_audit_file_sha256": candidate_audit_file_sha256,
        "source_precommit_digest": source_precommit_digest,
        "source_yield_summary_digest": source_yield_digest,
        "source_score_digest_set_commitment": digest(sorted(score_digests)),
        "objective_run_digest_set_commitment": digest(sorted(run_digests)),
        "pair_count": PAIR_COUNT,
        "source_task_count": len(paths),
        "source_runs_per_pair": runs_per_pair,
        "probes_per_source_task": next(iter(probe_counts)),
        "probe_count_per_condition": sum(probe_counts) * len(paths),
        "source_task_status_counts": dict(sorted(run_statuses.items())),
        "condition_outcome_counts": {
            condition: {key: condition_counts[condition][key]
                for key in ("correct", "incorrect", "abstained", "unscorable")}
            for condition in CONDITIONS},
        "pair_level_outcomes": pair_level_outcomes,
        "pair_level_contrast_direction_counts": pair_level_contrast_directions,
        "pair_level_summary_posture": (
            "descriptive_pair_clustered_no_inferential_claim"),
        "wrong_answer_equal_to_probe_input_counts": {
            condition: condition_counts[condition]["wrong_copied_input"]
            for condition in CONDITIONS},
        "score_bound_history_projection_runs": history_binding_count,
        "positive_distinct_input_count_histogram_scored_pairs":
            dict(sorted(support_histogram.items(), key=lambda item: int(item[0]))),
        "candidate_fit_minimum_distinct_positive_inputs":
            MINIMUM_DISTINCT_POSITIVES,
        "candidate_support_max_opportunities_per_pair":
            runs_per_pair * next(iter(probe_counts)),
        "candidate_available_count": candidate.get("candidate_available_count"),
        "candidate_match_count": candidate.get("candidate_match_count"),
        "candidate_mismatch_count": candidate.get("candidate_mismatch_count"),
        "candidate_insufficient_support_count": candidate.get("status_counts", {}).get(
            "insufficient_positive_support"),
        "candidate_unscorable_pair_count": candidate.get("unscorable_pair_count"),
        "inference_performed_by_analyzer": False,
        "held_out_application_inference_performed": False,
        "mapping_values_answers_and_private_paths_retained": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "report_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True,
        help="private root containing completed source-task cycle directories")
    parser.add_argument("--candidate-audit", type=Path, required=True)
    parser.add_argument("--source-yield-summary", type=Path,
        help="source-admission summary for the legacy diagnostic path")
    parser.add_argument("--source-precommit", type=Path,
        help="required for direct v5 audit analysis; binds the exact audit file")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    if args.source_yield_summary is not None and args.source_precommit is not None:
        parser.error("choose --source-yield-summary or --source-precommit, not both")
    report = _analyze(source_root=args.source_root.expanduser().resolve(strict=True),
        candidate_audit_path=args.candidate_audit.expanduser().resolve(strict=True),
        source_yield_path=(args.source_yield_summary.expanduser().resolve(strict=True)
            if args.source_yield_summary is not None else None),
        source_precommit_path=(args.source_precommit.expanduser().resolve(strict=True)
            if args.source_precommit is not None else None))
    output = args.output.expanduser().resolve()
    if args.verify_existing:
        existing = _read_json(output)
        if existing != report:
            raise ValueError("source_outcome_existing_report_mismatch")
        print("verified " + report["report_digest"])
        return 0
    if output.exists() or output.is_symlink():
        raise ValueError("source_outcome_output_already_exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n",
        encoding="utf-8")
    print("wrote " + report["report_digest"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
