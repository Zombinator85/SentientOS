"""Summarize selected-guideline and all-guidelines effects after verified scoring."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.local_runtime_provisioning import semantic_digest
from work.negative_guidance_intervention import digest


_SUM_FIELDS = (
    "probe_count", "correct_count", "answered_count", "abstained_count",
    "incorrect_input_copy_count", "incorrect_other_count",
    "incorrect_in_range_count", "incorrect_out_of_range_count",
)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("history_response_summary_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("history_response_summary_json_invalid")
    return value


def _write_new(path: Path, value: dict[str, Any]) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for field in _SUM_FIELDS:
        values = [row.get(field) for row in rows]
        result[field] = (sum(values) if values
            and all(type(value) is int for value in values) else None)
    result["accuracy_per_probe"] = (
        result["correct_count"] / result["probe_count"]
        if result["probe_count"] else None)
    result["accuracy_when_answered"] = (
        result["correct_count"] / result["answered_count"]
        if result["answered_count"] else None)
    return result


def summarize(*, answer_root: Path, run_root: Path) -> dict[str, Any]:
    answer_root = answer_root.resolve(strict=True)
    run_root = run_root.resolve(strict=True)
    prereg = _read(answer_root / "answer-preregistration.json")
    prereg_body = dict(prereg)
    prereg_digest = prereg_body.pop("preregistration_digest", None)
    run = _read(run_root / "run-receipt.json")
    run_body = dict(run)
    run_digest = run_body.pop("run_digest", None)
    score = _read(run_root / "answer-score.json")
    score_body = dict(score)
    score_digest = score_body.pop("score_digest", None)
    audit = _read(run_root / "answer-receipt-audit.json")
    audit_body = dict(audit)
    audit_digest = audit_body.pop("audit_digest", None)
    if (prereg_digest != digest(prereg_body)
            or run_digest != semantic_digest(run_body)
            or run.get("status") != "all_planned_calls_completed"
            or run.get("answer_protocol_digest") != prereg_digest
            or run.get("answer_keys_read") is not False
            or run.get("answer_scoring_performed") is not False
            or score_digest != semantic_digest(score_body)
            or score.get("answer_run_digest") != run_digest
            or score.get("answer_protocol_digest") != prereg_digest
            or audit_digest != digest(audit_body)
            or audit.get("status") != "all_answer_receipts_verified_before_key_access"
            or audit.get("answer_run_digest") != run_digest
            or audit.get("answer_protocol_digest") != prereg_digest
            or audit.get("score_digest") != score_digest
            or audit.get("verified_receipt_count") != 14
            or score.get("answer_keys_opened_after_receipt_verification") is not True
            or score.get("receipt_verification", {}).get(
                "all_verified_before_key_access") is not True):
        raise ValueError("history_response_scoring_provenance_invalid")

    alias_rows = prereg.get("selected_condition_aliases")
    aliases = {row.get("selector_call_id"): row.get("equivalent_to")
        for row in alias_rows if isinstance(row, dict)
        and row.get("condition") == "selected_guidelines"}
    tasks = score.get("tasks")
    if (not isinstance(tasks, list) or len(tasks) != 7
            or set(aliases) != {row.get("selector_call_id") for row in tasks}
            or any(aliases[row["selector_call_id"]]
                not in {"no_guidelines", "all_guidelines"} for row in tasks)):
        raise ValueError("history_response_selected_alias_roster_invalid")

    task_reports = []
    for task in tasks:
        selected_arm = aliases[task["selector_call_id"]]
        conditions = task.get("conditions", {})
        control = conditions.get("no_guidelines")
        all_guidelines = conditions.get("all_guidelines")
        selected = conditions.get(selected_arm)
        if not all(isinstance(row, dict) for row in (
                control, all_guidelines, selected)):
            raise ValueError("history_response_condition_score_missing")
        selected_same = (task["paired_same_answer_count"]
            if selected_arm == "all_guidelines" else 12)
        selected_fixed = (task["treatment_fixed_count"]
            if selected_arm == "all_guidelines" else 0)
        selected_broke = (task["treatment_broke_count"]
            if selected_arm == "all_guidelines" else 0)
        selected_different_wrong = (task["wrong_to_different_wrong_count"]
            if selected_arm == "all_guidelines" else 0)
        task_reports.append({
            "selector_call_id": task["selector_call_id"],
            "task_digest": task["task_digest"],
            "context_role": task["context_role"],
            "selected_guideline_alias": selected_arm,
            "no_guidelines": control,
            "all_guidelines": all_guidelines,
            "selected_guidelines": selected,
            "selected_paired_changes": {
                "same_answer_probes": selected_same,
                "fixed": selected_fixed,
                "broke": selected_broke,
                "wrong_to_different_wrong": selected_different_wrong,
            },
        })

    def comparison(treatment_key: str,
            treatment_selector: str) -> dict[str, Any]:
        rows = []
        for task in task_reports:
            arm = (task["selected_guideline_alias"]
                if treatment_selector == "selected_guidelines"
                else "all_guidelines")
            rows.append({"task": task, "control": task["no_guidelines"],
                "treatment": task[arm]})
        control = _aggregate([row["control"] for row in rows])
        treated = _aggregate([row["treatment"] for row in rows])
        wins = sum(row["treatment"]["correct_count"]
            > row["control"]["correct_count"] for row in rows)
        losses = sum(row["treatment"]["correct_count"]
            < row["control"]["correct_count"] for row in rows)
        positive = [row for row in rows
            if row["task"]["context_role"] == "positive_target"]
        negative = [row for row in rows
            if row["task"]["context_role"] == "negative_target"]
        source_changes = {row["selector_call_id"]: row for row in tasks}
        if treatment_selector == "selected_guidelines":
            changes = [row["task"]["selected_paired_changes"]
                for row in rows]
        else:
            changes = [{
                "same_answer_probes": source_changes[
                    row["task"]["selector_call_id"]][
                        "paired_same_answer_count"],
                "fixed": source_changes[row["task"]["selector_call_id"]][
                    "treatment_fixed_count"],
                "broke": source_changes[row["task"]["selector_call_id"]][
                    "treatment_broke_count"],
                "wrong_to_different_wrong": source_changes[
                    row["task"]["selector_call_id"]][
                        "wrong_to_different_wrong_count"],
            } for row in rows]
        return {
            "treatment_condition": treatment_key,
            "no_guidelines": control,
            "treatment": treated,
            "delta_correct": treated["correct_count"] - control[
                "correct_count"],
            "delta_abstained": treated["abstained_count"] - control[
                "abstained_count"],
            "task_wins_ties_losses": {
                "wins": wins, "ties": len(rows) - wins - losses,
                "losses": losses},
            "positive_contexts": {
                "no_guidelines": _aggregate([r["control"] for r in positive]),
                "treatment": _aggregate([r["treatment"] for r in positive]),
            },
            "negative_contexts": {
                "no_guidelines": _aggregate([r["control"] for r in negative]),
                "treatment": _aggregate([r["treatment"] for r in negative]),
            },
            "paired_changes": {
                field: sum(row[field] for row in changes)
                for field in ("same_answer_probes", "fixed", "broke",
                    "wrong_to_different_wrong")},
        }

    body = {
        "schema_version": "sentientos.history_rule_response_effect_summary:v1",
        "status": "selected_and_all_guideline_effects_derived_after_receipt_verified_score",
        "answer_protocol_digest": prereg_digest,
        "answer_run_digest": run_digest,
        "answer_score_digest": score_digest,
        "receipt_audit_digest": audit_digest,
        "support_owner_audit_digest": score.get("support_owner_audit_digest"),
        "all_guidelines_vs_no_guidelines": comparison(
            "all_guidelines", "all_guidelines"),
        "selected_guidelines_vs_no_guidelines": comparison(
            "selected_guidelines", "selected_guidelines"),
        "tasks": task_reports,
        "score_key_access_posture": {
            "answer_keys_opened_after_all_receipts_verified": True,
            "candidate_authority": False,
            "resident_integration": False,
        },
        "evidence_limitations": [
            "The transfer cohort is synthetic and was assembled post-hoc from a matching mapping.",
            "Target task descriptions expose enough affine support and instructions to derive each answer rule without history.",
            "The seven contexts share one source candidate and are not independent research replications.",
        ],
    }
    body["summary_digest"] = semantic_digest(body)
    _write_new(run_root / "history-rule-response-effect-summary.json", body)
    return {"status": body["status"],
        "summary_digest": body["summary_digest"],
        "all_guidelines": body["all_guidelines_vs_no_guidelines"],
        "selected_guidelines": body["selected_guidelines_vs_no_guidelines"],
        "output": str(run_root / "history-rule-response-effect-summary.json")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(summarize(answer_root=args.answer_root,
        run_root=args.run_root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
