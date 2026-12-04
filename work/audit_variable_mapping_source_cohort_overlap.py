#!/usr/bin/env python3
"""Compare two frozen source cohorts without retaining task answers."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _read_private_plan,
    load_verified_source_cohort_plan,
)
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


OVERLAP_SCHEMA = "private_variable_mapping_source_cohort_overlap_audit:v1"
AUDIT_SCHEMAS = {
    "sentientos.variable_mapping_history_candidate_audit:v3",
    "sentientos.variable_mapping_history_candidate_audit:v4",
}


def _verified_candidate_audit(path: Path, *, cohort: dict[str, Any]) -> dict[str, Any]:
    value = _read_private_plan(path)
    body = {key: item for key, item in value.items() if key != "audit_digest"}
    source_slot_count = cohort["source_slot_count"]
    expected_schema = ("sentientos.variable_mapping_history_candidate_audit:v4"
        if source_slot_count == 54 else
        "sentientos.variable_mapping_history_candidate_audit:v3")
    if (value.get("schema_version") not in AUDIT_SCHEMAS
            or value.get("schema_version") != expected_schema
            or value.get("audit_digest") != digest(body)
            or value.get("cohort_plan_digest") != cohort["cohort_plan_digest"]
            or value.get("roster_digest") != cohort["roster_digest"]
            or value.get("pair_count") != 18
            or value.get("source_task_count") != source_slot_count
            or value.get("authority") is not False
            or value.get("learning_established") is not False
            or value.get("inference_performed") is not False
            or value.get("relation_values_probe_values_and_answers_retained")
                is not False):
        raise ValueError("variable_mapping_overlap_candidate_audit_invalid")
    if (type(value.get("candidate_available_count")) is not int
            or not 0 <= value["candidate_available_count"] <= 18
            or not isinstance(value.get("status_counts"), dict)):
        raise ValueError("variable_mapping_overlap_candidate_summary_invalid")
    return value


def build(*, cohort_plan_paths: tuple[Path, Path],
        roster_paths: tuple[Path, Path], key_paths: tuple[Path, Path],
        candidate_audit_paths: tuple[Path, Path]) -> dict[str, Any]:
    cohorts = [load_verified_source_cohort_plan(
        cohort_plan_path=plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
        for plan_path, roster_path, key_path in zip(
            cohort_plan_paths, roster_paths, key_paths, strict=True)]
    audits = [_verified_candidate_audit(path, cohort=cohort)
        for path, cohort in zip(candidate_audit_paths, cohorts, strict=True)]
    if (cohorts[0]["roster_digest"] != cohorts[1]["roster_digest"]
            or cohorts[0]["source_slot_count"] != cohorts[1]["source_slot_count"]
            or audits[0]["audit_digest"] == audits[1]["audit_digest"]
            or audits[0]["cohort_plan_digest"] == audits[1]["cohort_plan_digest"]):
        raise ValueError("variable_mapping_overlap_cohort_pair_invalid")

    slot_maps = [{(slot["pair_id"], slot["source_run_index"]): slot
        for slot in cohort["source_slots"]} for cohort in cohorts]
    expected_count = cohorts[0]["source_slot_count"]
    if (len(slot_maps[0]) != expected_count or len(slot_maps[1]) != expected_count
            or set(slot_maps[0]) != set(slot_maps[1])):
        raise ValueError("variable_mapping_overlap_slot_sets_invalid")
    task_digest_equal_count = sum(
        slot_maps[0][slot]["task_digest"] == slot_maps[1][slot]["task_digest"]
        for slot in slot_maps[0])
    plan_digest_equal_count = sum(
        slot_maps[0][slot]["plan_digest"] == slot_maps[1][slot]["plan_digest"]
        for slot in slot_maps[0])
    body = {
        "schema_version": OVERLAP_SCHEMA,
        "roster_digest": cohorts[0]["roster_digest"],
        "slot_count": expected_count,
        "task_digest_equal_count": task_digest_equal_count,
        "plan_digest_equal_count": plan_digest_equal_count,
        "cohorts": [{
            "cohort_plan_digest": cohort["cohort_plan_digest"],
            "candidate_audit_digest": audit["audit_digest"],
        } for cohort, audit in zip(cohorts, audits, strict=True)],
        "candidate_availability_counts": [
            audit["candidate_available_count"] for audit in audits],
        "candidate_status_counts": [audit["status_counts"] for audit in audits],
        "independent_new_task_evidence": False,
        "source_answer_or_relation_values_retained": False,
        "learning_established": False,
        "authority": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plans", type=Path, nargs=2, required=True)
    parser.add_argument("--rosters", type=Path, nargs=2, required=True)
    parser.add_argument("--roster-keys", type=Path, nargs=2, required=True)
    parser.add_argument("--candidate-audits", type=Path, nargs=2, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    inputs = [*args.cohort_plans, *args.rosters, *args.roster_keys,
        *args.candidate_audits]
    roots = [path.resolve(strict=True) if path.is_dir()
        else path.resolve(strict=True).parent for path in inputs]
    _require_output_outside(args.output, roots)
    report = build(cohort_plan_paths=tuple(args.cohort_plans),
        roster_paths=tuple(args.rosters), key_paths=tuple(args.roster_keys),
        candidate_audit_paths=tuple(args.candidate_audits))
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
