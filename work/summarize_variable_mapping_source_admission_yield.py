"""Summarize answer-free admission yield across variable-mapping source audits.

This CPU-only reducer binds private candidate audits and a private task-overlap
audit, then publishes only aggregate support-availability counts and digests.
It does not read or copy prompts, mapping coefficients, answers, or private
paths into the output.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
STATUS_NAMES = (
    "unscorable_source_record_unavailable",
    "insufficient_positive_support",
    "non_integer_affine_support",
    "conflicting_positive_support",
    "candidate_matches_task",
    "candidate_differs_from_task",
)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("variable_mapping_source_yield_input_not_regular")
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("variable_mapping_source_yield_input_too_large")
    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("variable_mapping_source_yield_json_constant:" + item)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_source_yield_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_source_yield_object_required")
    return value


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("variable_mapping_source_yield_duplicate_key")
        result[key] = value
    return result


def _candidate_summary(value: dict[str, Any]) -> dict[str, Any]:
    body = {key: item for key, item in value.items() if key != "audit_digest"}
    pairs = value.get("pairs")
    source_task_count = value.get("source_task_count")
    if (type(source_task_count) is not int or source_task_count % PAIR_COUNT
            or source_task_count < 2 * PAIR_COUNT):
        raise ValueError("variable_mapping_source_yield_candidate_audit_invalid")
    source_runs_per_pair = source_task_count // PAIR_COUNT
    expected_schema = ("sentientos.variable_mapping_history_candidate_audit:v4"
        if source_runs_per_pair == 3 else
        "sentientos.variable_mapping_history_candidate_audit:v3")
    if (value.get("schema_version") !=
            expected_schema
            or value.get("audit_digest") != digest(body)
            or value.get("pair_count") != PAIR_COUNT
            or (value.get("source_runs_per_pair") is not None
                and value.get("source_runs_per_pair") != source_runs_per_pair)
            or value.get("inference_performed") is not False
            or value.get("learning_established") is not False
            or value.get("authority") is not False
            or value.get("relation_values_probe_values_and_answers_retained") is not False
            or value.get("application_cohort_gate_changed") is not False
            or not isinstance(value.get("roster_digest"), str)
            or not isinstance(value.get("cohort_plan_digest"), str)
            or not isinstance(pairs, list) or len(pairs) != PAIR_COUNT):
        raise ValueError("variable_mapping_source_yield_candidate_audit_invalid")

    status_counts: Counter[str] = Counter()
    positive_histogram: Counter[int] = Counter()
    available = matches = 0
    for row in pairs:
        if (not isinstance(row, dict)
                or row.get("private_mapping_retained") is not False
                or type(row.get("candidate_available")) is not bool
                or type(row.get("candidate_matches_private_task")) is not bool
                or row.get("candidate_status") not in STATUS_NAMES
                or type(row.get("verified_positive_example_count")) is not int
                or row["verified_positive_example_count"] < 0):
            raise ValueError("variable_mapping_source_yield_pair_row_invalid")
        status = row["candidate_status"]
        status_counts[status] += 1
        positive_histogram[row["verified_positive_example_count"]] += 1
        available += row["candidate_available"]
        matches += row["candidate_matches_private_task"]
        if (row["candidate_available"] != (status in {
                    "candidate_matches_task", "candidate_differs_from_task"})
                or row["candidate_matches_private_task"] !=
                    (status == "candidate_matches_task")):
            raise ValueError("variable_mapping_source_yield_pair_status_mismatch")

    expected_status_counts = {name: status_counts[name] for name in STATUS_NAMES}
    if (value.get("status_counts") != expected_status_counts
            or value.get("candidate_available_count") != available
            or value.get("candidate_unavailable_count") != PAIR_COUNT - available
            or value.get("candidate_match_count") != matches
            or value.get("candidate_mismatch_count") != available - matches):
        raise ValueError("variable_mapping_source_yield_candidate_totals_invalid")
    return {
        "cohort_plan_digest": value["cohort_plan_digest"],
        "roster_digest": value["roster_digest"],
        "source_provenance_digest": value.get("source_provenance_digest"),
        "source_repository_revision": value.get("source_repository_revision"),
        "candidate_audit_digest": value["audit_digest"],
        "pair_count": PAIR_COUNT,
        "source_task_count": source_task_count,
        "source_runs_per_pair": source_runs_per_pair,
        "candidate_available_count": available,
        "candidate_match_count": matches,
        "candidate_mismatch_count": available - matches,
        "candidate_unavailable_count": PAIR_COUNT - available,
        "candidate_status_counts": expected_status_counts,
        "verified_positive_example_count_total": sum(
            count * rows for count, rows in positive_histogram.items()),
        "positive_example_count_histogram": {
            str(count): positive_histogram[count]
            for count in sorted(positive_histogram)},
    }


def build(*, same_roster_audit_paths: list[Path], distinct_roster_audit_path: Path,
        overlap_audit_path: Path) -> dict[str, Any]:
    if len(same_roster_audit_paths) != 2:
        raise ValueError("variable_mapping_source_yield_same_roster_audit_count_invalid")
    same = [_candidate_summary(_read(path)) for path in same_roster_audit_paths]
    distinct = _candidate_summary(_read(distinct_roster_audit_path))
    source_task_count = same[0]["source_task_count"]
    if (same[1]["source_task_count"] != source_task_count
            or distinct["source_task_count"] != source_task_count):
        raise ValueError("variable_mapping_source_yield_source_count_mismatch")
    overlap = _read(overlap_audit_path)
    overlap_body = {key: value for key, value in overlap.items()
        if key != "audit_digest"}
    overlap_cohorts = overlap.get("cohorts")
    expected_cohort_bindings = {
        (row["cohort_plan_digest"], row["candidate_audit_digest"])
        for row in same}
    observed_cohort_bindings = {
        (row.get("cohort_plan_digest"), row.get("candidate_audit_digest"))
        for row in overlap_cohorts if isinstance(row, dict)
    } if isinstance(overlap_cohorts, list) else set()
    if (overlap.get("schema_version") !=
            "private_variable_mapping_source_cohort_overlap_audit:v1"
            or overlap.get("audit_digest") != digest(overlap_body)
            or overlap.get("authority") is not False
            or overlap.get("learning_established") is not False
            or overlap.get("source_answer_or_relation_values_retained") is not False
            or overlap.get("independent_new_task_evidence") is not False
            or overlap.get("slot_count") != source_task_count
            or overlap.get("task_digest_equal_count") != source_task_count
            or overlap.get("plan_digest_equal_count") != 0
            or overlap.get("roster_digest") != same[0]["roster_digest"]
            or same[0]["roster_digest"] != same[1]["roster_digest"]
            or same[0]["roster_digest"] == distinct["roster_digest"]
            or same[0]["source_provenance_digest"]
                != same[1]["source_provenance_digest"]
            or same[0]["source_repository_revision"]
                != same[1]["source_repository_revision"]
            or same[0]["cohort_plan_digest"] == same[1]["cohort_plan_digest"]
            or observed_cohort_bindings != expected_cohort_bindings
            or overlap.get("candidate_availability_counts") != [
                same[0]["candidate_available_count"],
                same[1]["candidate_available_count"]]
            or overlap.get("candidate_status_counts") != [
                same[0]["candidate_status_counts"],
                same[1]["candidate_status_counts"]]):
        raise ValueError("variable_mapping_source_yield_overlap_binding_invalid")

    semantic = {
        "schema_version": ("sentientos.variable_mapping_source_admission_yield_summary:v2"
            if same[0]["source_runs_per_pair"] == 3 else
            "sentientos.variable_mapping_source_admission_yield_summary:v1"),
        "same_roster_source_attempts": same,
        "same_roster_overlap_audit_digest": overlap["audit_digest"],
        "same_roster_task_digest_equal_count": source_task_count,
        "same_roster_plan_digest_equal_count": 0,
        "same_roster_independent_new_task_evidence": False,
        "distinct_roster_source_attempt": distinct,
        "source_attempts_not_pooled": True,
        "held_out_application_gate": "closed_insufficient_score_verified_support",
        "held_out_application_plan_created": False,
        "held_out_application_inference_performed": False,
        "inference_performed_during_summary": False,
        "learning_established": False,
        "authority": False,
        "private_paths_retained": False,
        "mapping_coefficients_probe_values_and_answers_retained": False,
    }
    return {**semantic, "summary_digest": digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--same-roster-audits", type=Path, nargs=2, required=True)
    parser.add_argument("--distinct-roster-audit", type=Path, required=True)
    parser.add_argument("--overlap-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    inputs = [*args.same_roster_audits, args.distinct_roster_audit,
        args.overlap_audit]
    for path in inputs:
        if path.is_symlink() or not path.is_file():
            parser.error("audit inputs must be regular files")
    _require_output_outside(args.output,
        [path.resolve(strict=True).parent for path in inputs])
    report = build(
        same_roster_audit_paths=[path.resolve(strict=True)
            for path in args.same_roster_audits],
        distinct_roster_audit_path=args.distinct_roster_audit.resolve(strict=True),
        overlap_audit_path=args.overlap_audit.resolve(strict=True))
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
