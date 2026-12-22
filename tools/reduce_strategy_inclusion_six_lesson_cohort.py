#!/usr/bin/env python3
"""Reduce independent pair scores for the frozen six-lesson study.

This CPU-only reducer reads the frozen analysis plan and answer-free reports
from ``score_strategy_inclusion_pair_independent``. It never reads task plans,
answer keys, prompts, or inference receipts. The primary unit remains the
candidate-lesson / held-out-task pair; probe-level outcomes are only summarized
within each pair and in descriptive transition tables.
"""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

from sentientos.private_file_custody import (
    open_private_directory, publish_immutable_bytes, read_private_file_at,
)


PLAN_SCHEMA = "sentientos.strategy_inclusion_six_lesson_analysis_plan:v1"
SCORE_SCHEMA = "sentientos.strategy_inclusion_intervention_independent_score:v3"
OUTPUT_SCHEMA = "sentientos.strategy_inclusion_six_lesson_cohort_summary:v1"
FROZEN_ANALYSIS_PLAN_DIGEST = (
    "sha256:1ee143edb94ae56192aa94805e57d0900ede2751d3ea07cbd99b97ffcfa9c807")
FROZEN_ANALYSIS_PLAN_FILE_SHA256 = (
    "f411edbeb48936875d29b55c368fcabf962b3af86a187f4925fe92c62e95232b")
ARMS = ("strategy_included", "strategy_omitted")
OUTCOMES = ("correct", "incorrect", "abstained")
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_OUTPUT_BYTES = 4 * 1024 * 1024
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


class CohortReductionError(ValueError):
    """A frozen plan or pair-score binding is invalid."""


def _canonical(value: Any) -> bytes:
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True, allow_nan=False).encode("ascii")
    except (TypeError, ValueError, UnicodeError):
        raise CohortReductionError("cohort_json_not_canonical") from None


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CohortReductionError("duplicate_json_key:" + key)
        result[key] = value
    return result


def _read_private_json(path: Path) -> tuple[dict[str, Any], bytes]:
    if os.name != "posix" or path.is_symlink():
        raise CohortReductionError("private_score_io_requires_posix_custody")
    directory_fd: int | None = None
    try:
        directory_fd = open_private_directory(path.parent, create=False)
        raw = read_private_file_at(directory_fd, path.name,
            max_bytes=MAX_INPUT_BYTES, require_private_mode=True)
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError):
        raise CohortReductionError("cohort_input_json_invalid:" + path.name) from None
    except OSError:
        raise CohortReductionError("cohort_input_missing_or_unsafe:" + path.name) from None
    finally:
        if directory_fd is not None:
            os.close(directory_fd)
    if not isinstance(value, dict):
        raise CohortReductionError("cohort_input_object_required:" + path.name)
    return value, raw


def _fraction(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def _validate_plan(plan: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    plan_digest = plan.get("analysis_plan_digest")
    body = {key: value for key, value in plan.items()
        if key != "analysis_plan_digest"}
    analysis = plan.get("analysis")
    pairs = plan.get("pairs")
    if (plan.get("schema_version") != PLAN_SCHEMA
            or plan.get("status") != "frozen_before_inference"
            or plan.get("cohort_id") != "source-feedback-strategy-inclusion-20261214-v1"
            or plan.get("model_invoked") is not False
            or plan.get("model_loaded") is not False
            or plan.get("authority") is not False
            or plan.get("learning_established") is not False
            or type(plan.get("pair_count")) is not int
            or plan.get("pair_count") != 6
            or not isinstance(analysis, dict)
            or analysis.get("primary_unit")
                != "candidate lesson / heldout task pair; six pair-level units receive equal weight"
            or analysis.get("primary_outcome")
                != "within-pair correct-count difference: strategy-included minus strategy-omitted"
            or analysis.get("inferential_posture")
                != "descriptive only; do not treat 72 probes as independent or claim a population treatment effect"
            or not isinstance(pairs, list) or len(pairs) != 6
            or not isinstance(plan_digest, str) or _SHA256.fullmatch(plan_digest) is None
            or plan_digest != FROZEN_ANALYSIS_PLAN_DIGEST
            or _digest(body) != plan_digest):
        raise CohortReductionError("frozen_six_lesson_analysis_plan_invalid")
    normalized: list[dict[str, Any]] = []
    keys: set[tuple[str, str]] = set()
    lessons: set[str] = set()
    for pair in pairs:
        if (not isinstance(pair, dict)
                or not isinstance(pair.get("lesson_id"), str)
                or not isinstance(pair.get("protocol_digest"), str)
                or _SHA256.fullmatch(pair["protocol_digest"]) is None
                or not isinstance(pair.get("private_task_plan_digest"), str)
                or _SHA256.fullmatch(pair["private_task_plan_digest"]) is None
                or not isinstance(pair.get("task_digest"), str)
                or _SHA256.fullmatch(pair["task_digest"]) is None
                or not isinstance(pair.get("answer_key_commitment"), str)
                or _SHA256.fullmatch(pair["answer_key_commitment"]) is None
                or not isinstance(pair.get("candidate_strategy_digest"), str)
                or _SHA256.fullmatch(pair["candidate_strategy_digest"]) is None
                or type(pair.get("preflight_report_file_sha256")) is not str
                or re.fullmatch(r"[0-9a-f]{64}",
                    pair["preflight_report_file_sha256"]) is None
                or type(pair.get("preflight_verification_file_sha256")) is not str
                or re.fullmatch(r"[0-9a-f]{64}",
                    pair["preflight_verification_file_sha256"]) is None):
            raise CohortReductionError("analysis_plan_pair_binding_invalid")
        key = (pair["protocol_digest"], pair["private_task_plan_digest"])
        if key in keys or pair["lesson_id"] in lessons:
            raise CohortReductionError("analysis_plan_pair_identity_duplicate")
        keys.add(key)
        lessons.add(pair["lesson_id"])
        normalized.append(pair)
    return normalized, plan_digest


def _validate_score(score: dict[str, Any], *, pair: dict[str, Any],
        expected_probe_count: int) -> dict[str, Any]:
    semantic = {key: value for key, value in score.items()
        if key != "independent_score_digest"}
    recorded_digest = score.get("independent_score_digest")
    if (score.get("schema_version") != SCORE_SCHEMA
            or recorded_digest != _digest(semantic)
            or score.get("protocol_digest") != pair["protocol_digest"]
            or score.get("private_task_plan_digest")
                != pair["private_task_plan_digest"]
            or score.get("inference_performed") is not True
            or score.get("learning_established") is not False
            or score.get("authority") is not False
            or not isinstance(score.get("scorer_source_sha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                score["scorer_source_sha256"]) is None):
        raise CohortReductionError("independent_pair_score_binding_invalid")
    summaries = score.get("outcome_summary")
    paired = score.get("paired_probe_outcomes")
    if (not isinstance(summaries, dict) or set(summaries) != set(ARMS)
            or not isinstance(paired, list) or len(paired) != expected_probe_count):
        raise CohortReductionError("independent_pair_score_shape_invalid")
    arm_rows: dict[str, list[str]] = {}
    seen_bindings: set[str] = set()
    for arm in ARMS:
        summary = summaries[arm]
        rows = summary.get("probe_outcomes") if isinstance(summary, dict) else None
        if (not isinstance(rows, list) or len(rows) != expected_probe_count
                or any(not isinstance(row, dict)
                    or row.get("outcome") not in OUTCOMES
                    or not isinstance(row.get("probe_binding_digest"), str)
                    or _SHA256.fullmatch(row["probe_binding_digest"]) is None
                    for row in rows)):
            raise CohortReductionError("independent_pair_arm_outcomes_invalid")
        bindings = [row["probe_binding_digest"] for row in rows]
        if len(set(bindings)) != expected_probe_count:
            raise CohortReductionError("independent_pair_probe_bindings_duplicate")
        if seen_bindings and set(bindings) != seen_bindings:
            raise CohortReductionError("independent_pair_probe_binding_mismatch")
        seen_bindings = set(bindings)
        counts = Counter(row["outcome"] for row in rows)
        answered = counts["correct"] + counts["incorrect"]
        if (type(summary.get("correct")) is not int
                or type(summary.get("answered")) is not int
                or type(summary.get("abstained")) is not int
                or summary.get("correct") != counts["correct"]
                or summary.get("answered") != answered
                or summary.get("abstained") != counts["abstained"]):
            raise CohortReductionError("independent_pair_arm_count_mismatch")
        arm_rows[arm] = [row["outcome"] for row in rows]
    paired_seen: set[str] = set()
    for index, row in enumerate(paired):
        if (not isinstance(row, dict)
                or row.get("probe_binding_digest") not in seen_bindings
                or row["probe_binding_digest"] in paired_seen
                or row.get("strategy_included") != arm_rows["strategy_included"][index]
                or row.get("strategy_omitted") != arm_rows["strategy_omitted"][index]):
            raise CohortReductionError("independent_pair_transition_binding_invalid")
        paired_seen.add(row["probe_binding_digest"])
    if paired_seen != seen_bindings:
        raise CohortReductionError("independent_pair_transition_set_mismatch")
    return {"score": score, "arm_rows": arm_rows,
        "scorer_source_sha256": score["scorer_source_sha256"]}


def reduce(plan: dict[str, Any], score_rows: list[dict[str, Any]], *,
        score_file_sha256: list[str]) -> dict[str, Any]:
    pairs, plan_digest = _validate_plan(plan)
    if (not isinstance(score_rows, list) or not score_rows
            or len(score_rows) > len(pairs)
            or len(score_file_sha256) != len(score_rows)):
        raise CohortReductionError("cohort_score_count_invalid")
    pair_by_key = {(row["protocol_digest"], row["private_task_plan_digest"]): row
        for row in pairs}
    reduced_by_lesson: dict[str, dict[str, Any]] = {}
    scorer_sources: set[str] = set()
    plan_probe_count = plan.get("probe_count_per_pair_per_condition")
    if type(plan_probe_count) is not int or plan_probe_count != 12:
        raise CohortReductionError("analysis_plan_probe_count_invalid")
    for score, file_sha in zip(score_rows, score_file_sha256, strict=True):
        if not isinstance(file_sha, str) or re.fullmatch(r"[0-9a-f]{64}", file_sha) is None:
            raise CohortReductionError("score_file_sha256_invalid")
        key = (score.get("protocol_digest"),
            score.get("private_task_plan_digest"))
        pair = pair_by_key.get(key)
        if pair is None:
            raise CohortReductionError("score_not_in_frozen_cohort")
        lesson_id = pair["lesson_id"]
        if lesson_id in reduced_by_lesson:
            raise CohortReductionError("duplicate_score_for_frozen_pair")
        validated = _validate_score(score, pair=pair,
            expected_probe_count=plan_probe_count)
        scorer_sources.add(validated["scorer_source_sha256"])
        score_data = validated["score"]
        summaries = score_data["outcome_summary"]
        included = summaries["strategy_included"]
        omitted = summaries["strategy_omitted"]
        included_correct = included["correct"]
        omitted_correct = omitted["correct"]
        included_answered = included["answered"]
        omitted_answered = omitted["answered"]
        included_selective = (Fraction(included_correct, included_answered)
            if included_answered else None)
        omitted_selective = (Fraction(omitted_correct, omitted_answered)
            if omitted_answered else None)
        selective_difference = (included_selective - omitted_selective
            if included_selective is not None and omitted_selective is not None
            else None)
        transitions = Counter((row["strategy_included"], row["strategy_omitted"])
            for row in score_data["paired_probe_outcomes"])
        reduced_by_lesson[lesson_id] = {
            "lesson_id": lesson_id,
            "candidate_strategy_digest": pair["candidate_strategy_digest"],
            "protocol_digest": pair["protocol_digest"],
            "task_digest": pair["task_digest"],
            "private_task_plan_digest": pair["private_task_plan_digest"],
            "answer_key_commitment": pair["answer_key_commitment"],
            "independent_score_digest": score_data["independent_score_digest"],
            "score_file_sha256": file_sha,
            "scorer_source_sha256": score_data["scorer_source_sha256"],
            "correct_count_difference_included_minus_omitted": (
                included_correct - omitted_correct),
            "outcomes_by_arm": {arm: {
                "correct": summaries[arm]["correct"],
                "incorrect": (summaries[arm]["answered"]
                    - summaries[arm]["correct"]),
                "abstained": summaries[arm]["abstained"],
                "answered": summaries[arm]["answered"],
            } for arm in ARMS},
            "answered_count_difference_included_minus_omitted": (
                included_answered - omitted_answered),
            "selective_accuracy_by_arm": {
                "strategy_included": (_fraction(included_selective)
                    if included_selective is not None else None),
                "strategy_omitted": (_fraction(omitted_selective)
                    if omitted_selective is not None else None),
            },
            "selective_accuracy_difference_included_minus_omitted": (
                _fraction(selective_difference)
                if selective_difference is not None else None),
            "matched_probe_transitions": {
                f"included_{left}_omitted_{right}": transitions[(left, right)]
                for left in OUTCOMES for right in OUTCOMES},
            "confidence_brier_squared_error_sums": score_data.get(
                "confidence_brier_squared_error_sums"),
            "confidence_scored_counts": score_data.get(
                "confidence_scored_counts"),
            "confidence_output_status_by_arm": score_data.get(
                "confidence_output_status_by_arm"),
            "owner_score_exact_match": score_data.get("owner_score_exact_match"),
        }
    if len(scorer_sources) != 1:
        raise CohortReductionError("mixed_independent_scorer_sources")
    ordered = [reduced_by_lesson[pair["lesson_id"]]
        for pair in pairs if pair["lesson_id"] in reduced_by_lesson]
    differences = [row["correct_count_difference_included_minus_omitted"]
        for row in ordered]
    sorted_differences = sorted(differences)
    median = (Fraction(sorted_differences[(len(sorted_differences) - 1) // 2]
            + sorted_differences[len(sorted_differences) // 2], 2)
        if sorted_differences else None)
    transitions_all = Counter()
    for row in ordered:
        for transition, count in row["matched_probe_transitions"].items():
            transitions_all[transition] += count
    expected_ids = [row["lesson_id"] for row in pairs]
    scored_ids = [row["lesson_id"] for row in ordered]
    missing_ids = [lesson_id for lesson_id in expected_ids
        if lesson_id not in reduced_by_lesson]
    body: dict[str, Any] = {
        "schema_version": OUTPUT_SCHEMA,
        "status": "complete_cohort" if not missing_ids else "incomplete_cohort",
        "cohort_id": plan["cohort_id"],
        "analysis_plan_digest": plan_digest,
        "analysis_plan_file_sha256": FROZEN_ANALYSIS_PLAN_FILE_SHA256,
        "expected_pair_count": len(pairs),
        "scored_pair_count": len(ordered),
        "scored_lesson_ids": scored_ids,
        "missing_lesson_ids": missing_ids,
        "primary_unit": "candidate lesson / heldout task pair; equal weight",
        "primary_outcome": "correct-count difference: strategy-included minus strategy-omitted",
        "pair_level_correct_count_differences": differences,
        "mean_pair_level_difference": _fraction(Fraction(sum(differences),
            len(differences))) if differences else None,
        "median_pair_level_difference": _fraction(median) if median is not None else None,
        "pair_counts_by_direction": {
            "favor_inclusion": sum(value > 0 for value in differences),
            "tie": sum(value == 0 for value in differences),
            "favor_omission": sum(value < 0 for value in differences),
        },
        "matched_probe_transitions_across_available_pairs": dict(
            sorted(transitions_all.items())),
        "pair_results": ordered,
        "independent_scorer_source_sha256": next(iter(scorer_sources)),
        "reviewer_partial_unblinding_disclosure": {
            "occurred_before_inference": True,
            "scope": "A reviewer inspected aggregate key-structure fields from the six held-out task plans before inference.",
            "raw_answer_values_exposed": False,
            "model_exposure_established": False,
            "analysis_limit": "Do not select, tune, or replace tasks based on the inspected structure; disclose this limitation with any interpretation.",
        },
        "inferential_posture": "descriptive only; pair is the unit; no population effect claim",
        "learning_established": False,
        "authority": False,
    }
    body["cohort_summary_digest"] = _digest(body)
    return body


def _write_private(path: Path, value: dict[str, Any]) -> None:
    if os.name != "posix" or path.is_symlink():
        raise CohortReductionError("private_score_io_requires_posix_custody")
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii") + b"\n"
    if len(encoded) > MAX_OUTPUT_BYTES:
        raise CohortReductionError("cohort_summary_size_limit_exceeded")
    directory_fd: int | None = None
    try:
        directory_fd = open_private_directory(path.parent, create=False)
        publish_immutable_bytes(path, encoded, max_bytes=MAX_OUTPUT_BYTES,
            collision_code="cohort_summary_output_conflict")
    except OSError:
        raise CohortReductionError("cohort_summary_output_unavailable") from None
    finally:
        if directory_fd is not None:
            os.close(directory_fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-plan", type=Path, required=True)
    parser.add_argument("--score", type=Path, action="append", required=True,
        help="answer-free independent pair-score report; repeat for available pairs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        plan, plan_raw = _read_private_json(args.analysis_plan)
        if hashlib.sha256(plan_raw).hexdigest() != FROZEN_ANALYSIS_PLAN_FILE_SHA256:
            raise CohortReductionError("frozen_analysis_plan_file_sha256_mismatch")
        score_rows: list[dict[str, Any]] = []
        score_file_sha256: list[str] = []
        for path in args.score:
            score, raw = _read_private_json(path)
            score_rows.append(score)
            score_file_sha256.append(hashlib.sha256(raw).hexdigest())
        report = reduce(plan, score_rows, score_file_sha256=score_file_sha256)
        _write_private(args.output, report)
    except (CohortReductionError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps({"status": report["status"],
        "scored_pair_count": report["scored_pair_count"],
        "missing_lesson_ids": report["missing_lesson_ids"],
        "cohort_summary_digest": report["cohort_summary_digest"]},
        sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
