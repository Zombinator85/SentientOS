"""Export an answer-free support-yield summary for the source candidate audit.

The private audit remains in owner custody. This projection publishes only
cohort-level status counts and distinct positive-support counts, bound to the
already-published source answer vectors.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = (ROOT / "artifacts" / "experiments").resolve()
DEFAULT_VECTOR_ARTIFACT = ARTIFACTS / (
    "variable_mapping_source_answer_vectors_20261205.json")
DEFAULT_OUTPUT = ARTIFACTS / (
    "variable_mapping_candidate_support_yield_20261205.json")
SUPPORT_THRESHOLD = 3
STATUS_NAMES = (
    "unscorable_source_record_unavailable",
    "insufficient_positive_support",
    "non_integer_affine_support",
    "conflicting_positive_support",
    "candidate_matches_task",
    "candidate_differs_from_task",
)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("support_yield_duplicate_json_key")
        result[key] = value
    return result


def _read_json(path: Path, *, private: bool = False) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("support_yield_input_file_invalid")
    if private and stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError("support_yield_private_audit_permissions_invalid")
    value = json.loads(path.read_text(encoding="utf-8"),
        object_pairs_hook=_unique_object,
        parse_constant=lambda token: (_ for _ in ()).throw(
            ValueError("support_yield_nonfinite_json_number")))
    if not isinstance(value, dict):
        raise ValueError("support_yield_json_object_required")
    return value


def _digest(value: dict[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _verified_body_digest(value: dict[str, Any], field: str) -> None:
    body = {key: item for key, item in value.items() if key != field}
    if value.get(field) != _digest(body):
        raise ValueError("support_yield_source_digest_invalid")


def _source_support_summary(audit: dict[str, Any],
        vectors: dict[str, Any]) -> dict[str, Any]:
    _verified_body_digest(audit, "audit_digest")
    _verified_body_digest(vectors, "artifact_digest")
    source_binding = vectors.get("source_audit")
    source_task_count = audit.get("source_task_count")
    source_runs_per_pair = audit.get("source_runs_per_pair", 2)
    vector_schema = ("sentientos.variable_mapping_source_answer_vectors:v1"
        if source_runs_per_pair == 2 else
        "sentientos.variable_mapping_source_answer_vectors:v2")
    if (not isinstance(source_binding, dict)
            or source_binding.get("saved_digest") != audit["audit_digest"]
            or source_binding.get("reconstruction_relation") not in {
                "saved_audit_exactly_reconstructed",
                "saved_audit_reconstructed_with_current_source_runs_per_pair_field"}
            or audit.get("pair_count") != 18
            or type(source_runs_per_pair) is not int
            or source_runs_per_pair not in {2, 3}
            or source_task_count != 18 * source_runs_per_pair
            or audit.get("schema_version") != (
                "sentientos.variable_mapping_history_candidate_audit:v3"
                if source_runs_per_pair == 2 else
                "sentientos.variable_mapping_history_candidate_audit:v4")
            or vectors.get("schema_version") != vector_schema
            or vectors.get("source_task_count",
                source_binding.get("source_task_count")) != source_task_count
            or vectors.get("source_runs_per_pair",
                source_binding.get("source_runs_per_pair"))
                    != source_runs_per_pair
            or source_binding.get("source_task_count") != source_task_count
            or source_binding.get("source_runs_per_pair") != source_runs_per_pair
            or audit.get("authority") is not False
            or audit.get("inference_performed") is not False
            or audit.get("relation_values_probe_values_and_answers_retained") is not False
            or vectors.get("source_inference_performed") is not True
            or vectors.get("inference_performed_during_export") is not False
            or vectors.get("held_out_tasks_or_answers_included") is not False
            or vectors.get("probe_values_included") is not False
            or vectors.get("mapping_ids_or_parameters_included") is not False
            or vectors.get("pair_linkage_included") is not False
            or vectors.get("prompt_text_or_task_keys_included") is not False
            or vectors.get("authority") is not False):
        raise ValueError("support_yield_source_binding_invalid")
    pairs = audit.get("pairs")
    if not isinstance(pairs, list) or len(pairs) != 18:
        raise ValueError("support_yield_pair_rows_invalid")

    statuses = {name: 0 for name in STATUS_NAMES}
    support_by_status: dict[str, dict[str, int]] = {}
    additional_inputs = 0
    for row in pairs:
        if not isinstance(row, dict) or row.get("private_mapping_retained") is not False:
            raise ValueError("support_yield_private_pair_row_invalid")
        status = row.get("candidate_status")
        count = row.get("verified_positive_distinct_input_count")
        if status not in statuses or type(count) is not int or count < 0:
            raise ValueError("support_yield_pair_summary_invalid")
        statuses[status] += 1
        by_count = support_by_status.setdefault(status, {})
        key = str(count)
        by_count[key] = by_count.get(key, 0) + 1
        if status == "insufficient_positive_support":
            additional_inputs += max(0, SUPPORT_THRESHOLD - count)

    if sum(statuses.values()) != 18:
        raise ValueError("support_yield_status_total_invalid")
    report = {
        "schema_version": ("sentientos.variable_mapping_candidate_support_yield:v1"
            if source_runs_per_pair == 2 else
            "sentientos.variable_mapping_candidate_support_yield:v2"),
        "source_candidate_audit_digest": audit["audit_digest"],
        "source_answer_vectors_artifact_digest": vectors["artifact_digest"],
        "cohort_plan_digest": audit["cohort_plan_digest"],
        "source_repository_revision": audit["source_repository_revision"],
        "mapping_count": audit["pair_count"],
        "source_task_count": audit["source_task_count"],
        "minimum_distinct_positive_inputs_for_candidate": SUPPORT_THRESHOLD,
        "candidate_status_counts": statuses,
        "distinct_positive_input_counts_by_status": support_by_status,
        "minimum_additional_distinct_positive_inputs_for_insufficient_mappings":
            additional_inputs,
        "additional_support_count_is_not_a_candidate_fit_guarantee": True,
        "mapping_ids_or_parameters_included": False,
        "task_ids_or_pair_linkage_included": False,
        "answers_or_probe_values_included": False,
        "held_out_material_included": False,
        "resident_history_input": False,
        "inference_performed": False,
        "authority": False,
        "artifact_digest": "",
    }
    if source_runs_per_pair == 3:
        report["source_runs_per_pair"] = source_runs_per_pair
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-audit", type=Path, required=True,
        help="owner-private candidate-audit JSON")
    parser.add_argument("--source-vectors", type=Path,
        default=DEFAULT_VECTOR_ARTIFACT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    audit_path = args.private_audit.absolute()
    if audit_path.parent.is_symlink() or not audit_path.parent.is_dir():
        parser.error("private audit parent must be a real directory")
    if stat.S_IMODE(audit_path.parent.stat().st_mode) & 0o077:
        parser.error("private audit parent must have owner-only permissions")
    output_arg = args.output.absolute()
    if output_arg.is_symlink():
        parser.error("output must not be a symlink")
    output = output_arg.resolve()
    if output.parent != ARTIFACTS or output.exists():
        parser.error("output must be a new file directly under artifacts/experiments")
    try:
        report = _source_support_summary(
            _read_json(audit_path, private=True),
            _read_json(args.source_vectors))
        report["artifact_digest"] = _digest({
            key: value for key, value in report.items()
            if key != "artifact_digest"})
        descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o644)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(report, sort_keys=True, indent=2,
                ensure_ascii=False, allow_nan=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
    except (OSError, ValueError, KeyError, TypeError,
            json.JSONDecodeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps({"output": str(output),
        "artifact_digest": report["artifact_digest"],
        "candidate_status_counts": report["candidate_status_counts"],
        "distinct_positive_input_counts_by_status":
            report["distinct_positive_input_counts_by_status"],
        "minimum_additional_distinct_positive_inputs":
            report["minimum_additional_distinct_positive_inputs_for_insufficient_mappings"],
        "held_out_material_included": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
