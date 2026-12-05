"""Create a sanitized, digest-bound summary from a verified history campaign.

The report keeps per-condition correctness and answerability counts while
omitting prompts, model responses, and raw answer values. It is an offline
measurement projection; it cannot establish learning or causal attribution.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Mapping

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from work.rootless_history_boundary_campaign import _load_plan
from sentientos.local_model_authority import digest_payload


_CONDITIONS = ("history_present", "history_withheld", "history_restored")


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("campaign_summary_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("campaign_summary_input_invalid")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _counts_by_condition(
        rows: Any, field: str) -> dict[str, int | None]:
    if not isinstance(rows, list):
        return {condition: None for condition in _CONDITIONS}
    result: dict[str, int | None] = {}
    for condition in _CONDITIONS:
        if any(not isinstance(row, Mapping)
                or not isinstance(row.get(field), Mapping) for row in rows):
            result[condition] = None
            continue
        values = [row[field].get(condition) for row in rows]
        if any(type(value) is not bool
                for value in values):
            result[condition] = None
        else:
            result[condition] = sum(value is True for value in values)
    return result


def _transition_counts(rows: Any, field: str) -> dict[str, int] | None:
    if not isinstance(rows, list):
        return None
    values = [row.get(field) for row in rows if isinstance(row, Mapping)]
    if len(values) != len(rows) or any(not isinstance(value, str)
            for value in values):
        return None
    return dict(sorted(Counter(values).items()))


def _summarize_cycle(root: Path, expected_cycle_id: str) -> dict[str, Any]:
    result_path = root / "cycle-result.json"
    result = _read_json(result_path)
    if (result.get("run_id") != expected_cycle_id
            or result.get("status") != "completed"
            or result.get("source_provenance_fingerprint_complete") is not True
            or result.get("source_provenance_stable_for_run") is not True):
        raise ValueError("campaign_summary_cycle_binding_invalid")
    acquisition = result.get("objective_task_family_acquisition")
    if not isinstance(acquisition, Mapping):
        raise ValueError("campaign_summary_acquisition_missing")
    task_outcome = acquisition.get("task_outcome")
    if not isinstance(task_outcome, Mapping):
        raise ValueError("campaign_summary_acquisition_outcome_missing")
    condition_counts = task_outcome.get("condition_correct_counts")
    probe_count = task_outcome.get("probe_count")
    if (not isinstance(condition_counts, list)
            or len(condition_counts) != len(_CONDITIONS)
            or type(probe_count) is not int or probe_count < 1
            or any(type(value) is not int or not 0 <= value <= probe_count
                for value in condition_counts)):
        raise ValueError("campaign_summary_acquisition_counts_invalid")
    probe_summary = task_outcome.get("probe_level_outcomes")
    probe_rows = (probe_summary.get("probe_outcomes")
        if isinstance(probe_summary, Mapping) else None)
    if probe_rows is not None and not isinstance(probe_rows, list):
        raise ValueError("campaign_summary_probe_rows_invalid")
    transfer = result.get("objective_task_family_transfer")
    if not isinstance(transfer, Mapping):
        raise ValueError("campaign_summary_transfer_missing")
    attribution = transfer.get("history_source_attribution")
    if not isinstance(attribution, Mapping):
        attribution = {}
    return {
        "cycle_id": expected_cycle_id,
        "cycle_result_sha256": _sha256(result_path),
        "source_provenance_fingerprint_complete": True,
        "source_provenance_stable_for_run": True,
        "acquisition": {
            "status": acquisition.get("status"),
            "score_status": acquisition.get("score_status"),
            "probe_count": task_outcome.get("probe_count"),
            "baseline_competence_threshold": (
                task_outcome.get("baseline_competence_threshold")),
            "condition_correct_counts": {
                condition: condition_counts[index]
                for index, condition in enumerate(_CONDITIONS)},
            "condition_answerable_probe_counts": _counts_by_condition(
                probe_rows, "answerability_by_condition"),
            "condition_abstention_probe_counts": _counts_by_condition(
                probe_rows, "abstention_by_condition"),
            "history_present_vs_withheld_correct_delta": (
                task_outcome.get("history_present_minus_withheld_correct_count")),
            "history_present_vs_withheld_answerability_transitions": (
                _transition_counts(probe_rows,
                    "history_present_vs_withheld_answerability")),
            "restoration_vs_present_correct_delta": (
                task_outcome.get("restored_minus_present_correct_count")),
            "restoration_answerability_transitions": _transition_counts(
                probe_rows, "restoration_answerability_vs_present"),
            "retained_accurate_example_count": (
                task_outcome.get("retained_accurate_example_count")),
            "retained_inaccurate_example_count": (
                task_outcome.get("retained_inaccurate_example_count")),
            "retained_abstained_example_count": (
                task_outcome.get("retained_abstained_example_count")),
        },
        "transfer": {
            "status": transfer.get("status"),
            "condition_correct_counts": transfer.get("condition_correct_counts"),
            "history_correct_probe_delta": transfer.get(
                "history_correct_probe_delta"),
            "restoration_correct_probe_delta": transfer.get(
                "restoration_correct_probe_delta"),
            "history_source_attribution_status": attribution.get("status"),
            "record_level_ablation_performed": attribution.get(
                "record_level_ablation_performed"),
        },
        "learning_established": False,
        "authority": False,
    }


def create_summary(*, plan_path: Path, audit_path: Path,
        cycle_roots: list[Path]) -> dict[str, Any]:
    plan = _load_plan(plan_path)
    audit = _read_json(audit_path)
    audit_semantic = {key: value for key, value in audit.items()
        if key != "audit_digest"}
    if (audit.get("audit_digest") != digest_payload(audit_semantic)
            or audit.get("plan_digest") != plan.get("plan_digest")
            or audit.get("campaign_id") != plan.get("campaign_id")
            or audit.get("all_planned_cycles_completed") is not True
            or audit.get("completed_cycle_count") != len(plan.get(
                "ordered_cycle_ids", []))):
        raise ValueError("campaign_summary_audit_binding_invalid")
    cycle_ids = plan.get("ordered_cycle_ids")
    if (not isinstance(cycle_ids, list) or len(cycle_roots) != len(cycle_ids)
            or len({str(root.resolve()) for root in cycle_roots}) != len(cycle_roots)):
        raise ValueError("campaign_summary_cycle_roots_invalid")
    cycles = [_summarize_cycle(root, cycle_id)
        for root, cycle_id in zip(cycle_roots, cycle_ids, strict=True)]
    for root in cycle_roots:
        audit_resolved = audit_path.resolve()
        if audit_resolved.is_relative_to(root.resolve()):
            raise ValueError("campaign_summary_audit_inside_cycle_root")
    return {
        "schema_version": "sentientos.rootless_history_campaign_outcome_summary:v2",
        "campaign_id": plan["campaign_id"],
        "plan_digest": plan["plan_digest"],
        "plan_file_sha256": _sha256(plan_path),
        "campaign_audit_digest": audit["audit_digest"],
        "campaign_audit_file_sha256": _sha256(audit_path),
        "analysis_tool_sha256": _sha256(Path(__file__).resolve()),
        "campaign_audit_schema": audit.get("schema_version"),
        "all_planned_cycles_completed": audit.get(
            "all_planned_cycles_completed"),
        "append_only_history_chain_verified": audit.get(
            "append_only_history_chain_verified"),
        "seed_boundary_chain_verified": audit.get(
            "seed_boundary_chain_verified"),
        "runtime_admission_chain_verified": audit.get(
            "runtime_admission_chain_verified"),
        "cognition_recovery_state_chain_verified": audit.get(
            "cognition_recovery_state_chain_verified"),
        "history_transfer_precondition_snapshot_chain_verified": audit.get(
            "history_transfer_precondition_snapshot_chain_verified"),
        "preregistration_timing_independently_attested": audit.get(
            "preregistration_timing_independently_attested"),
        "cycles": cycles,
        "raw_prompts_or_answer_values_included": False,
        "learning_established": False,
        "authority": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--cycle-root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    summary = create_summary(plan_path=args.plan, audit_path=args.audit,
        cycle_roots=args.cycle_root)
    output_resolved = args.output.resolve()
    if any(output_resolved.is_relative_to(root.resolve())
            for root in args.cycle_root):
        raise SystemExit("campaign_summary_output_inside_cycle_root")
    encoded = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    if args.verify_existing:
        if not args.output.is_file() or args.output.is_symlink():
            raise SystemExit("campaign_summary_existing_artifact_invalid")
        if args.output.read_text(encoding="utf-8") != encoded:
            raise SystemExit("campaign_summary_existing_artifact_mismatch")
        operation = "verified"
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(encoded)
        except FileExistsError as exc:
            raise SystemExit("campaign_summary_output_exists") from exc
        operation = "created"
    print(json.dumps({"operation": operation,
        "schema_version": summary["schema_version"],
        "campaign_id": summary["campaign_id"],
        "cycle_count": len(summary["cycles"]),
        "raw_prompts_or_answer_values_included": False,
        "learning_established": False,
        "authority": False}))


if __name__ == "__main__":
    main()
