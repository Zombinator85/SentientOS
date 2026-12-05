#!/usr/bin/env python3
"""Create an answer-free, receipt-verified confidence/abstention report.

The report summarizes calibrated objective scores already persisted by a
rootless history campaign. It never emits prompts, probe values, or answers.
Confidence error is computed only over answered probes; coverage and abstention
counts are reported separately so abstentions are not treated as calibrated
answers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    CONDITION_ORDER, DevelopmentalExperimentStore,
)
from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.local_model_authority import digest_payload
from work.rootless_history_boundary_campaign import _load_plan


MAX_JSON_BYTES = 16 * 1024 * 1024
_SCORE_SCHEMA = "sentientos.objective_task_score:v6"


def _read_bytes(path: Path, *, max_bytes: int = MAX_JSON_BYTES) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ValueError("calibration_input_not_regular_file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        before = os.fstat(descriptor)
        if (not stat.S_ISREG(before.st_mode) or before.st_size > max_bytes
                or before.st_nlink != 1):
            raise ValueError("calibration_input_not_bounded_regular_file")
        chunks: list[bytes] = []
        remaining = max_bytes + 1
        while remaining:
            chunk = os.read(descriptor, min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        after = os.fstat(descriptor)
        if (len(raw) != before.st_size or len(raw) > max_bytes
                or after.st_ino != before.st_ino
                or after.st_dev != before.st_dev
                or after.st_size != before.st_size
                or after.st_mtime_ns != before.st_mtime_ns):
            raise ValueError("calibration_input_changed_during_read")
    finally:
        os.close(descriptor)
    return raw


def _read_json(path: Path, *, max_bytes: int = MAX_JSON_BYTES) -> dict[str, Any]:
    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("calibration_input_duplicate_json_key")
            value[key] = item
        return value

    def reject_constant(_constant: str) -> Any:
        raise ValueError("calibration_input_nonfinite_json_number")

    try:
        value = json.loads(
            _read_bytes(path, max_bytes=max_bytes).decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("calibration_input_invalid_json") from exc
    if not isinstance(value, dict):
        raise ValueError("calibration_input_not_object")
    return value


def _verify_receipt(cycle_root: Path, observation: Mapping[str, Any]
        ) -> Mapping[str, Any]:
    receipt_id = observation.get("inference_receipt_id")
    if not isinstance(receipt_id, str) or not receipt_id.startswith("lmrec-"):
        raise ValueError("calibration_score_receipt_id_invalid")
    receipt_path = (cycle_root / "inference-custody" / "receipts"
        / f"{receipt_id}.json")
    receipt = _read_json(receipt_path)
    valid, reasons = validate_receipt(receipt)
    request = receipt.get("request")
    if (not valid or receipt.get("receipt_id") != receipt_id
            or receipt.get("receipt_digest") != observation.get(
                "inference_receipt_digest")
            or not isinstance(request, Mapping)
            or request.get("request_id") != observation.get("request_id")
            or request.get("request_digest") != observation.get(
                "request_digest")
            or receipt.get("output_digest") != observation.get("output_digest")
            or type(receipt.get("output_truncated")) is not bool):
        raise ValueError("calibration_score_receipt_binding_invalid:" +
            ",".join(reasons))
    return receipt


def _score_report(score: Mapping[str, Any]) -> dict[str, Any]:
    if (score.get("schema_version") != _SCORE_SCHEMA
            or not isinstance(score.get("score_digest"), str)):
        raise ValueError("calibration_score_schema_invalid")
    probes = score.get("probe_results")
    if not isinstance(probes, list) or not probes:
        raise ValueError("calibration_score_probe_results_missing")
    correct = answered = abstained = confidence_count = brier_sum = 0
    confidence_sum = overconfident_wrong = 0
    for row in probes:
        if not isinstance(row, Mapping):
            raise ValueError("calibration_score_probe_row_invalid")
        answer = row.get("observed_answer")
        confidence = row.get("confidence_basis_points")
        outcome = row.get("correct")
        if type(answer) is int:
            if (type(outcome) is not bool or type(confidence) is not int
                    or not 0 <= confidence <= 10_000):
                raise ValueError("calibration_answered_probe_binding_invalid")
            answered += 1
            correct += int(outcome)
            confidence_count += 1
            confidence_sum += confidence
            brier_sum += (confidence - (10_000 if outcome else 0)) ** 2
            overconfident_wrong += int(not outcome and confidence >= 9_000)
        elif answer is None:
            if confidence is not None or outcome is not None:
                raise ValueError("calibration_abstention_confidence_invalid")
            abstained += 1
        else:
            raise ValueError("calibration_probe_answer_type_invalid")

    probe_count = len(probes)
    if (score.get("probe_count") != probe_count
            or score.get("correct_count") != correct
            or score.get("answered_count") != answered
            or score.get("abstained_count") != abstained
            or score.get("brier_scored_answer_count") != confidence_count
            or score.get("brier_squared_error_sum_basis_points_squared") !=
                brier_sum):
        raise ValueError("calibration_score_aggregate_mismatch")

    def _rate(numerator: int, denominator: int) -> int | None:
        return (int((Decimal(numerator) * Decimal(10_000)
            / Decimal(denominator)).quantize(Decimal("1"),
                rounding=ROUND_HALF_UP)) if denominator else None)

    def _mean(numerator: int, denominator: int) -> int | None:
        return (int((Decimal(numerator) / Decimal(denominator)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP)) if denominator else None)

    brier_mean = (format((Decimal(brier_sum) /
        (Decimal(confidence_count) * Decimal(100_000_000))).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP), "f")
        if confidence_count else None)

    return {
        "score_digest": score["score_digest"],
        "score_status": score.get("status"),
        "probe_count": probe_count,
        "correct_count": correct,
        "answered_count": answered,
        "abstained_count": abstained,
        "coverage_basis_points": _rate(answered, probe_count),
        "selective_accuracy_basis_points": _rate(correct, answered),
        "answered_mean_confidence_basis_points": _mean(
            confidence_sum, confidence_count),
        "answered_brier_sum_basis_points_squared": brier_sum,
        "answered_brier_sample_count": confidence_count,
        "answered_brier_mean_0_to_1": brier_mean,
        "overconfident_wrong_answer_count_at_least_9000bp":
            overconfident_wrong,
        "abstention_confidence_count": 0,
        "brier_scope": "answered_probes_only; abstentions_reported_separately",
    }


def _condition_scores(*, cycle_root: Path, condition_digests: object
        ) -> dict[str, dict[str, Any]]:
    if (not isinstance(condition_digests, list)
            or len(condition_digests) != len(CONDITION_ORDER)
            or any(not isinstance(value, str) for value in condition_digests)):
        raise ValueError("calibration_condition_score_digest_list_invalid")
    protocol_root = (cycle_root / "resident-cognition" / "state"
        / "developmental_experiments" / "protocols")
    if protocol_root.is_symlink() or not protocol_root.is_dir():
        raise ValueError("calibration_protocol_root_invalid")

    indexed: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
    score_paths = sorted(protocol_root.glob("objective-score-*.json"))
    if len(score_paths) > 512:
        raise ValueError("calibration_score_inventory_limit_exceeded")
    for score_path in score_paths:
        wrapper = _read_json(score_path)
        inner = wrapper.get("score")
        score_digest = inner.get("score_digest") if isinstance(inner, Mapping) else None
        if isinstance(score_digest, str):
            indexed.setdefault(score_digest, []).append((score_path, wrapper))

    store = DevelopmentalExperimentStore(
        cycle_root / "resident-cognition" / "state",
        invocation_verifier=lambda observation: _verify_receipt(
            cycle_root, observation))
    reports: dict[str, dict[str, Any]] = {}
    for condition, expected_digest in zip(CONDITION_ORDER, condition_digests):
        candidates = [(path, wrapper) for path, wrapper in
            indexed.get(expected_digest, [])
            if wrapper.get("condition_id") == condition]
        if len(candidates) != 1:
            raise ValueError("calibration_score_digest_not_unique")
        score_path, wrapper = candidates[0]
        protocol_id = wrapper.get("protocol_id")
        if not isinstance(protocol_id, str):
            raise ValueError("calibration_protocol_id_invalid")
        protocol = store.load_protocol(protocol_id)
        verified = store.load_objective_condition_score(protocol,
            condition_id=condition, observation=wrapper)
        score = verified.get("score")
        if not isinstance(score, Mapping):
            raise ValueError("calibration_score_missing")
        reports[condition] = {
            **_score_report(score),
            "score_record_digest": verified.get("score_record_digest"),
            "protocol_digest": protocol.protocol_digest,
            "receipt_verified": True,
        }
    return reports


def create_report(*, plan_path: Path, audit_path: Path,
        campaign_summary_path: Path, cycle_roots: list[Path]) -> dict[str, Any]:
    plan = _load_plan(plan_path)
    audit = _read_json(audit_path)
    campaign_summary = _read_json(campaign_summary_path)
    from work.summarize_rootless_history_campaign_outcomes import (
        create_summary as _create_campaign_summary,
    )
    reconstructed_summary = _create_campaign_summary(plan_path=plan_path,
        audit_path=audit_path, cycle_roots=cycle_roots)
    audit_semantic = {key: value for key, value in audit.items()
        if key != "audit_digest"}
    if (audit.get("audit_digest") != digest_payload(audit_semantic)
            or audit.get("plan_digest") != plan.get("plan_digest")
            or audit.get("campaign_id") != plan.get("campaign_id")
            or audit.get("all_planned_cycles_completed") is not True
            or audit.get("append_only_history_chain_verified") is not True
            or audit.get("seed_boundary_chain_verified") is not True
            or audit.get("runtime_admission_chain_verified") is not True
            or audit.get("cognition_recovery_state_chain_verified") is not True
            or campaign_summary != reconstructed_summary
            or len(cycle_roots) != len(plan.get("ordered_cycle_ids", []))):
        raise ValueError("calibration_campaign_audit_binding_invalid")
    audit_cycles = {row.get("cycle_id"): row
        for row in audit.get("cycle_boundaries", [])
        if isinstance(row, Mapping)}
    summary_cycles = {row.get("cycle_id"): row
        for row in campaign_summary.get("cycles", [])
        if isinstance(row, Mapping)}
    campaign_cycles: list[dict[str, Any]] = []
    for index, cycle_root in enumerate(cycle_roots):
        if cycle_root.is_symlink() or not cycle_root.is_dir():
            raise ValueError("calibration_cycle_root_invalid")
        cycle_id = plan["ordered_cycle_ids"][index]
        if cycle_root.name != cycle_id:
            raise ValueError("calibration_cycle_order_invalid")
        result_path = cycle_root / "cycle-result.json"
        result = _read_json(result_path)
        audit_row = audit_cycles.get(cycle_id)
        summary_row = summary_cycles.get(cycle_id)
        if (not isinstance(audit_row, Mapping)
                or not isinstance(summary_row, Mapping)
                or result.get("run_id") != cycle_id
                or summary_row.get("cycle_result_sha256") != hashlib.sha256(
                    _read_bytes(result_path)).hexdigest()
                or audit_row.get("terminal_status") != "completed"
                or audit_row.get("campaign_binding_verified") is not True
                or audit_row.get("source_run_binding_verified") is not True
                or audit_row.get("run_parameters_verified") is not True
                or audit_row.get("history_seed_boundary_verified") is not True
                or summary_row.get("source_provenance_stable_for_run") is not True
                or summary_row.get("learning_established") is not False
                or summary_row.get("authority") is not False):
            raise ValueError("calibration_cycle_audit_binding_invalid")

        acquisition = result.get("objective_task_family_acquisition")
        acquisition_outcome = (acquisition.get("task_outcome")
            if isinstance(acquisition, Mapping) else None)
        if not isinstance(acquisition_outcome, Mapping):
            raise ValueError("calibration_acquisition_outcome_missing")
        acquisition_scores = _condition_scores(cycle_root=cycle_root,
            condition_digests=acquisition_outcome.get(
                "condition_score_digests"))

        transfer = result.get("objective_task_family_transfer")
        transfer_status = transfer.get("status") if isinstance(transfer, Mapping) else None
        if transfer_status == "completed_scored_intervention":
            transfer_outcome = (transfer.get("probe_level_outcomes")
                if isinstance(transfer, Mapping) else None)
            if not isinstance(transfer_outcome, Mapping):
                raise ValueError("calibration_transfer_outcome_missing")
            transfer_score_map = transfer_outcome.get(
                "condition_score_digests")
            if not isinstance(transfer_score_map, Mapping):
                raise ValueError("calibration_transfer_score_digests_missing")
            transfer_scores = _condition_scores(cycle_root=cycle_root,
                condition_digests=[transfer_score_map.get(condition)
                    for condition in CONDITION_ORDER])
        elif isinstance(transfer_status, str) and transfer_status.startswith("skipped_"):
            transfer_scores = None
        else:
            raise ValueError("calibration_transfer_status_invalid")

        campaign_cycles.append({
            "cycle_id": cycle_id,
            "cycle_result_sha256": summary_row["cycle_result_sha256"],
            "acquisition": acquisition_scores,
            "transfer_status": transfer_status,
            "transfer": transfer_scores,
            "source_provenance_stable_for_run": audit_row.get(
                "source_provenance_stable_for_run"),
            "learning_established": False,
            "authority": False,
        })

    semantic = {
        "schema_version": "sentientos.rootless_history_campaign_calibration_summary:v1",
        "analysis_tool_sha256": hashlib.sha256(
            _read_bytes(Path(__file__))).hexdigest(),
        "campaign_id": plan["campaign_id"],
        "plan_digest": plan["plan_digest"],
        "campaign_audit_digest": audit["audit_digest"],
        "cycles": campaign_cycles,
        "calibration_interpretation": (
            "per-condition descriptive confidence error and selective coverage; "
            "answered-only Brier scores do not measure abstained-probe correctness"),
        "raw_prompts_probe_values_or_answer_values_included": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "summary_digest": digest_payload(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--campaign-summary", type=Path, required=True)
    parser.add_argument("--cycle-root", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    report = create_report(plan_path=args.plan, audit_path=args.audit,
        campaign_summary_path=args.campaign_summary,
        cycle_roots=args.cycle_root)
    encoded = json.dumps(report, sort_keys=True, indent=2) + "\n"
    if args.verify_existing:
        if args.output.is_symlink() or not args.output.is_file():
            raise SystemExit("calibration_summary_existing_artifact_invalid")
        if args.output.read_text(encoding="utf-8") != encoded:
            raise SystemExit("calibration_summary_existing_artifact_mismatch")
        operation = "verified"
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        try:
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(encoded)
        except FileExistsError as exc:
            raise SystemExit("calibration_summary_output_exists") from exc
        operation = "created"
    print(json.dumps({"operation": operation,
        "campaign_id": report["campaign_id"],
        "cycle_count": len(report["cycles"]),
        "summary_digest": report["summary_digest"],
        "raw_prompts_probe_values_or_answer_values_included": False,
        "learning_established": False,
        "authority": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
