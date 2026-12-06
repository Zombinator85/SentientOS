"""Verify v8 source-score provenance and report answer-free failure patterns.

The audit reads private task plans, scores, and invocation receipts. It emits
only aggregate counts and digests; it never emits probes, observed answers,
coefficients, answer vectors, prompts, or receipt payloads.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    _digest as _experiment_digest,
    _verify_objective_score,
)
from sentientos.developmental_history_intervention_experiment import (
    _digest as _history_experiment_digest,
)
from sentientos.governed_local_model_invocation import validate_receipt
from work.contrastive_candidate_induction import digest


FAMILY = "rootless_integer_affine_transfer_novel_range_v8"
CONDITIONS = {"history_present", "history_withheld", "history_restored"}


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("novel_range_audit_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("novel_range_audit_json_invalid")
    return value


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _perfect_integer_affine(rows: list[dict[str, Any]]) -> bool:
    points = [(row.get("probe_input"), row.get("observed_answer"))
        for row in rows if type(row.get("probe_input")) is int
        and type(row.get("observed_answer")) is int]
    if len(points) < 2:
        return False
    x0, y0 = points[0]
    for x1, y1 in points[1:]:
        if x1 == x0:
            continue
        numerator = y1 - y0
        denominator = x1 - x0
        if numerator % denominator:
            continue
        multiplier = numerator // denominator
        offset = y0 - multiplier * x0
        if all(y == multiplier * x + offset for x, y in points):
            return True
    return False


def audit(archive_root: Path) -> dict[str, Any]:
    if archive_root.is_symlink() or not archive_root.is_dir():
        raise ValueError("novel_range_audit_archive_invalid")
    custody = archive_root.resolve(strict=True)
    if custody.name != "rootless-experimental" or custody.stat().st_mode & (
            stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("novel_range_audit_custody_invalid")
    cycles_root = custody / "developmental-cognition-cycles"
    if cycles_root.is_symlink() or not cycles_root.is_dir():
        raise ValueError("novel_range_audit_cycles_root_invalid")

    task_count = output_count = wrong_count = copy_count = affine_count = 0
    probe_answer_pair_count = 0
    identical_triplet_count = truncation_count = 0
    source_plan_digests: list[str] = []
    cycle_dirs = sorted(cycles_root.glob("rootless-cognition-cycle-*"))
    for cycle in cycle_dirs:
        if cycle.is_symlink() or not cycle.is_dir():
            raise ValueError("novel_range_audit_cycle_invalid")
        plans_root = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "protocols"
        if not plans_root.exists():
            continue
        if plans_root.is_symlink() or not plans_root.is_dir():
            raise ValueError("novel_range_audit_plan_root_invalid")
        for plan_path in sorted(plans_root.glob("objective-task-plan-*.json")):
            plan = _read(plan_path)
            task = plan.get("task")
            descriptor = plan.get("task_descriptor")
            if not isinstance(task, dict) or not isinstance(descriptor, dict):
                raise ValueError("novel_range_audit_plan_shape_invalid")
            if task.get("task_family_id") != FAMILY:
                continue
            semantic = {key: value for key, value in plan.items()
                if key != "plan_digest"}
            public = {key: value for key, value in semantic.items()
                if key not in {"task", "task_commitment_nonce"}}
            if (plan.get("plan_digest") != _experiment_digest(public)
                    or descriptor.get("task_family_id") != FAMILY
                    or plan.get("authority") is not False):
                raise ValueError("novel_range_audit_plan_binding_invalid")

            prefix = "objective-score-" + str(plan.get("protocol_id")) + "-"
            score_paths = sorted(plans_root.glob(prefix + "*.json"))
            records: dict[str, dict[str, Any]] = {}
            vectors: dict[str, tuple[tuple[int, int | None], ...]] = {}
            for score_path in score_paths:
                record = _read(score_path)
                condition = record.get("condition_id")
                if condition not in CONDITIONS:
                    continue
                if condition in records:
                    raise ValueError("novel_range_audit_duplicate_condition")
                score_semantic = {key: value for key, value in record.items()
                    if key not in {"score_record_id", "score_record_digest"}}
                score_record_digest = record.get("score_record_digest")
                if (record.get("plan_digest") != plan.get("plan_digest")
                        or record.get("protocol_id") != plan.get("protocol_id")
                        or record.get("protocol_digest") != plan.get("protocol_digest")
                        or record.get("schema_version") !=
                            "sentientos.objective_condition_score:v1"
                        or score_record_digest !=
                            _history_experiment_digest(score_semantic)
                        or record.get("score_record_id") !=
                            "devscore-" + score_record_digest[7:31]
                        or record.get("output_digest") != record.get("score", {}).get(
                            "output_digest")):
                    raise ValueError("novel_range_audit_score_record_binding_invalid")
                score = _verify_objective_score(plan, record.get("score"),
                    record.get("output_digest"),
                    output_truncated=record.get("output_truncated", False))

                receipt_id = record.get("inference_receipt_id")
                receipt_digest = record.get("inference_receipt_digest")
                receipt_path = cycle / "inference-custody" / "receipts" \
                    / (str(receipt_id) + ".json")
                receipt = _read(receipt_path)
                valid, reasons = validate_receipt(receipt)
                request = receipt.get("request")
                if (not valid or reasons or receipt.get("receipt_id") != receipt_id
                        or receipt.get("receipt_digest") != receipt_digest
                        or receipt.get("status") != "admitted_completed"
                        or receipt.get("output_digest") != record.get("output_digest")
                        or receipt.get("output_truncated") is not
                            record.get("output_truncated")
                        or receipt.get("fallback_occurred") is not False
                        or not isinstance(request, dict)
                        or request.get("request_id") != record.get("request_id")
                        or request.get("request_digest") != record.get("request_digest")):
                    raise ValueError("novel_range_audit_receipt_binding_invalid")

                rows = score.get("probe_results")
                if not isinstance(rows, list) or len(rows) != score.get("probe_count"):
                    raise ValueError("novel_range_audit_probe_results_invalid")
                task_probes = task.get("probe_inputs")
                if (not isinstance(task_probes, list)
                        or [row.get("probe_input") for row in rows
                            if isinstance(row, dict)] != task_probes):
                    raise ValueError("novel_range_audit_probe_order_invalid")
                vector: list[tuple[int, int | None]] = []
                for row in rows:
                    if (not isinstance(row, dict)
                            or type(row.get("probe_input")) is not int
                            or (row.get("observed_answer") is not None
                                and type(row.get("observed_answer")) is not int)):
                        raise ValueError("novel_range_audit_answer_shape_invalid")
                    observed = row["observed_answer"]
                    vector.append((row["probe_input"], observed))
                    if observed == row["probe_input"]:
                        copy_count += 1
                output_count += 1
                probe_answer_pair_count += len(rows)
                wrong_count += int(score.get("correct_count") == 0)
                affine_count += int(_perfect_integer_affine(rows))
                truncation_count += int(record.get("output_truncated") is True)
                vectors[condition] = tuple(vector)
                records[condition] = record

            if set(records) != CONDITIONS:
                raise ValueError("novel_range_audit_condition_set_invalid")
            identical_triplet_count += int(len(set(vectors.values())) == 1)
            task_count += 1
            source_plan_digests.append(plan["plan_digest"])

    if task_count != 2 or output_count != 6 or probe_answer_pair_count != 18:
        raise ValueError("novel_range_audit_unexpected_source_cohort")
    body = {
        "schema_version": "sentientos.novel_range_failure_pattern_audit:v1",
        "task_family_id": FAMILY,
        "source_task_count": task_count,
        "source_plan_digest_set_digest": digest(sorted(source_plan_digests)),
        "condition_output_count": output_count,
        "incorrect_condition_output_count": wrong_count,
        "probe_answer_pair_count": probe_answer_pair_count,
        "input_copy_pair_count": copy_count,
        "perfect_integer_affine_vector_count": affine_count,
        "tasks_with_identical_three_condition_vectors": identical_triplet_count,
        "truncated_output_count": truncation_count,
        "receipt_and_score_bindings_verified": True,
        "answers_or_probes_reported": False,
        "inference_performed": False,
        "authority": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True,
        help="private rootless-experimental archive root")
    args = parser.parse_args()
    print(json.dumps(audit(args.archive_root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
