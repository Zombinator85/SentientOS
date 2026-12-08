"""Prepare a private multi-run source packet from archived variable mappings.

This adapter reads source-stage runs only. It packages history-present probe
outcomes from independent scores; archive reopening is a separate required
verification step before method-packet preparation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from sentientos.developmental_model_replacement_experiment import (  # noqa: E402
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from sentientos.resident_developmental_cognition import (  # noqa: E402
    audit_task_family_history_projection,
)
from sentientos.resident_developmental_writeback import (  # noqa: E402
    DevelopmentalHistoryStore,
    DevelopmentalRecord,
    WritebackReceipt,
)
from scripts.prepare_variable_mapping_source_task import (  # noqa: E402
    _require_private_directory,
)
from work.contrastive_candidate_induction import (  # noqa: E402
    build_variable_mapping_source_contrastive_candidate_induction_packet,
    project_verified_history_example,
)
from work.negative_guidance_intervention import digest  # noqa: E402
from work.rootless_history_boundary_campaign import (  # noqa: E402
    _require_output_outside,
)

_CYCLE_RE = re.compile(r"rootless-cognition-cycle-[0-9a-f]{20,64}\Z")
_RUN_RE = re.compile(r"devexp-run-[0-9a-f]{24}\Z")
_CONDITIONS = ("history_present", "history_withheld", "history_restored")


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("variable_mapping_experience_input_missing")
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_experience_input_invalid")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _source_row(*, archive_root: Path, cycle_name: str,
        score: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if _CYCLE_RE.fullmatch(cycle_name) is None:
        raise ValueError("variable_mapping_experience_cycle_name_invalid")
    cycle = archive_root / cycle_name
    if cycle.is_symlink() or not cycle.is_dir():
        raise ValueError("variable_mapping_experience_cycle_invalid")
    _require_private_directory(cycle)
    if (score.get("schema_version") !=
            "sentientos.variable_mapping_source_task_score:v1"
            or score.get("source_history_score_binding") !=
                "verified_exact_source_run_score_to_history_binding"
            or score.get("source_history_projection_eligibility", {}).get(
                "eligible") is not True
            or score.get("probe_or_answer_values_retained") is not False
            or score.get("authority") is not False
            or score.get("learning_established") is not False
            or score.get("score_digest") != digest({
                key: value for key, value in score.items()
                if key != "score_digest"})):
        raise ValueError("variable_mapping_experience_source_score_invalid")
    run_id = score.get("objective_run_id")
    if not isinstance(run_id, str) or _RUN_RE.fullmatch(run_id) is None:
        raise ValueError("variable_mapping_experience_run_id_invalid")
    run_path = cycle / "resident-cognition" / "state" \
        / "developmental_experiments" / "runs" / (run_id + ".json")
    run = _read(run_path)
    protocol = run.get("protocol")
    if not isinstance(protocol, dict):
        raise ValueError("variable_mapping_experience_protocol_missing")
    task = protocol.get("objective_task_descriptor")
    if (not isinstance(task, dict)
            or task.get("task_family_id") !=
                VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or task.get("task_digest") != score.get("task_digest")
            or run.get("run_id") != run_id
            or run.get("run_digest") != score.get("objective_run_digest")):
        raise ValueError("variable_mapping_experience_run_binding_invalid")
    if (score.get("model_identity_digest") is None
            or score.get("model_manifest_digest") is None
            or score.get("probe_count") != task.get("probe_count")):
        raise ValueError("variable_mapping_experience_model_or_probe_binding_invalid")
    score_rows = {row.get("condition_id"): row
        for row in run.get("objective_scores", []) if isinstance(row, dict)}
    if set(score_rows) != set(_CONDITIONS):
        raise ValueError("variable_mapping_experience_condition_set_invalid")
    history = score_rows["history_present"].get("score")
    if (not isinstance(history, dict)
            or history.get("score_digest") !=
                score.get("history_present_score_digest")
            or history.get("probe_count") != score.get("probe_count")):
        raise ValueError("variable_mapping_experience_score_projection_invalid")

    record_id = score.get("source_history_record_id")
    record_digest = score.get("source_history_record_digest")
    if (not isinstance(record_id, str) or not record_id.startswith("devrec-")
            or not isinstance(record_digest, str)
            or not record_digest.startswith("sha256:")):
        raise ValueError("variable_mapping_experience_history_record_binding_invalid")
    record_path = cycle / "resident-cognition" / "history" / "records" \
        / (record_id + ".json")
    record = _read(record_path)
    try:
        developmental_record = DevelopmentalRecord(**record)
        DevelopmentalHistoryStore._verify_record(developmental_record)
    except (TypeError, ValueError):
        raise ValueError("variable_mapping_experience_history_record_invalid") from None
    if (record.get("record_id") != record_id
            or record.get("record_digest") != record_digest):
        raise ValueError("variable_mapping_experience_history_record_digest_mismatch")
    history_audit = audit_task_family_history_projection(
        developmental_record.candidate,
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        target_model_identity=None, source_run_id=run_id)
    source_projection = history_audit.get("source_run_score_projection")
    expected_projection = {
        "source_run_id": run_id,
        "projectable_experience_count": 1,
        "example_count": score.get("probe_count"),
        "correct_example_count": score.get("correct_example_count"),
        "incorrect_example_count": score.get("incorrect_example_count"),
        "abstained_example_count": score.get("abstained_example_count"),
        "outcome_unknown_count": 0,
        "source_score_digests": [score.get("history_present_score_digest")],
    }
    if (not isinstance(source_projection, dict)
            or any(source_projection.get(key) != value
                for key, value in expected_projection.items())):
        raise ValueError(
            "variable_mapping_experience_history_score_projection_mismatch")
    receipt_id = score.get("writeback_receipt_id")
    receipt_path = cycle / "resident-cognition" / "history" / "receipts" \
        / (str(receipt_id) + ".json")
    writeback_receipt = _read(receipt_path)
    try:
        DevelopmentalHistoryStore._verify_receipt(
            WritebackReceipt(**writeback_receipt))
    except (TypeError, ValueError):
        raise ValueError("variable_mapping_experience_writeback_receipt_invalid") from None
    if (writeback_receipt.get("record_id") != record_id
            or writeback_receipt.get("record_digest") != record_digest
            or writeback_receipt.get("receipt_digest") !=
                score.get("writeback_receipt_digest")):
        raise ValueError("variable_mapping_experience_writeback_binding_invalid")

    probe_results = history.get("probe_results", [])
    if not isinstance(probe_results, list):
        raise ValueError("variable_mapping_experience_probe_result_invalid")
    cases: list[dict[str, Any]] = []
    for result in probe_results:
        if not isinstance(result, dict):
            raise ValueError("variable_mapping_experience_probe_result_invalid")
        # The archived score schema uses null correctness for abstentions:
        # their correctness is not independently classified. Preserve the
        # answered, Boolean-labeled cases for contrastive induction and leave
        # abstention accounting in the source score counts.
        if result.get("observed_answer") is None and result.get("correct") is None:
            if type(result.get("probe_input")) is not int:
                raise ValueError("variable_mapping_experience_probe_result_invalid")
            continue
        cases.append(project_verified_history_example(
            task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
            record_id=run_id + ":history_present",
            record_digest="sha256:" + _sha256(run_path),
            source_task_digest=task["task_digest"],
            source_score_digest=history["score_digest"],
            source_condition_id="history_present",
            example={
                "probe_input": result.get("probe_input"),
                "observed_answer": result.get("observed_answer"),
                "evaluator_correct": result.get("correct"),
                "abstained": result.get("abstained") is True,
            }))
    if len(probe_results) != score.get("probe_count"):
        raise ValueError("variable_mapping_experience_probe_count_mismatch")

    protocol_id = protocol.get("protocol_id")
    protocol_path = cycle / "resident-cognition" / "state" \
        / "developmental_experiments" / "protocols" / (str(protocol_id) + ".json")
    plan_path = cycle / "resident-cognition" / "state" \
        / "developmental_experiments" / "protocols" \
        / ("objective-task-plan-" + str(protocol_id) + ".json")
    plan = _read(plan_path)
    receipt_rows = score.get("source_receipts")
    if not isinstance(receipt_rows, list) or len(receipt_rows) != 3:
        raise ValueError("variable_mapping_experience_receipts_invalid")
    receipts = []
    for ref in receipt_rows:
        if not isinstance(ref, dict) or ref.get("condition_id") not in _CONDITIONS:
            raise ValueError("variable_mapping_experience_receipt_reference_invalid")
        receipt_path = cycle / "inference-custody" / "receipts" \
            / (str(ref.get("inference_receipt_id")) + ".json")
        receipts.append({
            "condition_id": ref["condition_id"],
            "receipt_file_sha256": _sha256(receipt_path),
            "receipt_digest": ref.get("inference_receipt_digest"),
        })
    selected = ("history_present", "history_withheld")
    counts = {condition: {
        key: score_rows[condition]["score"].get(key)
        for key in ("probe_count", "correct_count", "answered_count",
            "abstained_count")}
        for condition in selected}
    source = {
        "source_cycle_directory": cycle_name,
        "source_run_id": run_id,
        "source_run_file_sha256": _sha256(run_path),
        "source_record_digest": "sha256:" + _sha256(run_path),
        "source_run_digest": run.get("run_digest"),
        "source_task_digest": task.get("task_digest"),
        "task_family_history_required": task.get(
            "requires_task_family_history"),
        "protocol_id": protocol_id,
        "protocol_digest": protocol.get("protocol_digest"),
        "protocol_file_sha256": _sha256(protocol_path),
        "task_plan_file_sha256": _sha256(plan_path),
        "task_plan_digest": plan.get("plan_digest"),
        "condition_score_digests": {condition:
            score_rows[condition]["score"]["score_digest"]
            for condition in selected},
        "condition_counts": counts,
        "inference_receipts": receipts,
    }
    return source, cases


def prepare(*, archive_root: Path, cycle_names: list[str],
        output_directory: Path) -> dict[str, Any]:
    archive_root = archive_root.resolve(strict=True)
    if len(cycle_names) < 2 or len(set(cycle_names)) != len(cycle_names):
        raise ValueError("variable_mapping_experience_multiple_cycles_required")
    source_rows: list[dict[str, Any]] = []
    all_cases: list[dict[str, Any]] = []
    model_bindings: set[tuple[Any, Any]] = set()
    for cycle_name in cycle_names:
        cycle = archive_root / cycle_name
        score = _read(cycle / "variable-mapping-source-task-score.json")
        source, rows = _source_row(archive_root=archive_root,
            cycle_name=cycle_name, score=score)
        source_rows.append(source)
        all_cases.extend(rows)
        model_bindings.add((score.get("model_identity_digest"),
            score.get("model_manifest_digest")))
    if len(model_bindings) != 1:
        raise ValueError("variable_mapping_experience_source_model_mismatch")
    task_digests = {row["source_task_digest"] for row in all_cases}
    if len(task_digests) != len(source_rows):
        raise ValueError("variable_mapping_experience_source_tasks_not_distinct")
    cases: list[dict[str, Any]] = []
    selection_rows = []
    for source in source_rows:
        run_id = source["source_run_id"]
        source_cases = [row for row in all_cases
            if row["record_id"] == run_id + ":history_present"]
        by_outcome: dict[str, list[dict[str, Any]]] = {
            "correct": [], "wrong": []}
        for row in source_cases:
            if row["outcome"] in by_outcome:
                by_outcome[row["outcome"]].append(row)
        for values in by_outcome.values():
            values.sort(key=lambda row: json.loads(
                row["context_summary"])["probe_input"])
        selected = by_outcome["correct"][:1] + by_outcome["wrong"][:1]
        cases.extend(selected)
        selection_rows.append({
            "source_run_id": run_id,
            "selected_correct_count": min(1, len(by_outcome["correct"])),
            "selected_wrong_count": min(1, len(by_outcome["wrong"])),
            "omitted_probe_count": source["condition_counts"][
                "history_present"]["probe_count"] - len(selected),
            "selection_order": "ascending_probe_input_within_score_class",
        })
    packet = build_variable_mapping_source_contrastive_candidate_induction_packet(
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        verified_score_bound_cases=cases)
    intake_body = {
        "schema_version": "sentientos.contrastive_source_intake:v3",
        "packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "source_case_evidence_digests": [
            row["evidence_digest"] for row in packet["source_cases"]],
        "source_case_count": len(packet["source_cases"]),
        "source_probe_count": len({(row["source_task_digest"],
            json.loads(row["context_summary"])["probe_input"])
            for row in packet["source_cases"]}),
        "source_record_count": len(source_rows),
        "source_task_digest_count": len(task_digests),
        "source_case_selection_posture":
            "one_correct_and_one_wrong_per_source_task",
        "source_case_selection": selection_rows,
        "success_case_count": packet["success_case_count"],
        "failure_case_count": packet["failure_case_count"],
        "future_target_probe_values_included": False,
        "model_inference_performed": False,
        "source_provenance": source_rows,
    }
    intake = {**intake_body, "intake_digest": digest(intake_body)}
    if output_directory.exists():
        raise ValueError("variable_mapping_experience_output_already_exists")
    _require_output_outside(output_directory, [archive_root])
    output_directory.mkdir(parents=True, mode=0o700)
    os.chmod(output_directory, 0o700)
    _require_private_directory(output_directory)
    artifacts = {
        "source-packet.json": packet,
        "source-context.json": packet["experience_context"],
        "source-intake.json": intake,
    }
    for filename, value in artifacts.items():
        target = output_directory / filename
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False)
            stream.write("\n")
        os.chmod(target, 0o600)
    return {
        "status": "private_multi_source_packet_prepared",
        "source_cycle_count": len(source_rows),
        "source_task_digest_count": len(task_digests),
        "source_case_selection": selection_rows,
        "source_case_count": len(packet["source_cases"]),
        "success_case_count": packet["success_case_count"],
        "failure_case_count": packet["failure_case_count"],
        "packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "intake_digest": intake["intake_digest"],
        "answer_values_retained_privately": True,
        "future_target_values_included": False,
        "model_inference_performed": False,
        "candidate_authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--source-cycle", action="append", required=True)
    parser.add_argument("--output-directory", type=Path, required=True)
    args = parser.parse_args()
    report = prepare(archive_root=args.archive_root,
        cycle_names=args.source_cycle, output_directory=args.output_directory)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
