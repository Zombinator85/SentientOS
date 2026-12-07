"""Score frozen certificate-gated DSL outputs against private affine keys."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.negative_guidance_intervention import digest
from work.audit_affine_support_owner_receipts import verify_cohort
from sentientos.local_runtime_provisioning import semantic_digest


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("transfer_score_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("transfer_score_json_invalid")
    return value


def _write(path: Path, value: dict[str, Any]) -> None:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def score(*, cohort: Path, execution_root: Path,
        model_run_root: Path, output_root: Path) -> dict[str, Any]:
    cohort = cohort.resolve(strict=True)
    manifest = _read(cohort / "cohort-manifest.json")
    support_owner_audit = verify_cohort(cohort)
    manifest_body = dict(manifest)
    manifest_digest = manifest_body.pop("manifest_digest", None)
    if manifest_digest != digest(manifest_body):
        raise ValueError("transfer_score_manifest_invalid")
    result = _read(execution_root.resolve(strict=True)
        / "transfer-execution.json")
    result_body = dict(result)
    result_digest = result_body.pop("result_digest", None)
    if (result_digest != digest(result_body)
            or result.get("cohort_manifest_digest") != manifest_digest
            or result.get("support_owner_audit_digest") != support_owner_audit["audit_digest"]
            or result.get("status") != "target_candidates_reinduced_and_executed_only_after_verified_source_match"
            or result.get("answer_keys_read") is not False
            or result.get("target_outcomes_read") is not False
            or result.get("candidate_authority") is not False
            or result.get("execution_authority") is not False
            or result.get("resident_integration") is not False):
        raise ValueError("transfer_score_frozen_execution_invalid")
    model_run_root = model_run_root.resolve(strict=True)
    model_score = _read(model_run_root / "answer-score.json")
    score_body = dict(model_score)
    model_score_digest = score_body.pop("score_digest", None)
    run_receipt = _read(model_run_root / "run-receipt.json")
    run_body = dict(run_receipt)
    run_digest = run_body.pop("run_digest", None)
    receipt_audit = _read(model_run_root / "answer-receipt-audit.json")
    receipt_body = dict(receipt_audit)
    receipt_audit_digest = receipt_body.pop("audit_digest", None)
    if (model_score_digest != semantic_digest(score_body)
            or run_digest != semantic_digest(run_body)
            or model_score.get("answer_run_digest") != run_digest
            or model_score.get("receipt_verification", {}).get("all_verified_before_key_access") is not True
            or receipt_audit_digest != digest(receipt_body)
            or receipt_audit.get("status") != "all_answer_receipts_verified_before_key_access"
            or receipt_audit.get("answer_keys_opened_after_receipts") is not True
            or receipt_audit.get("verified_receipt_count") != len(run_receipt.get("calls", []))):
        raise ValueError("transfer_score_model_receipts_invalid")
    if (run_receipt.get("status") != "all_planned_calls_completed"
            or run_receipt.get("answer_keys_read") is not False
            or run_receipt.get("answer_scoring_performed") is not False
            or len(run_receipt.get("calls", [])) != receipt_audit.get("verified_receipt_count")):
        raise ValueError("transfer_score_model_run_receipt_invalid")
    if output_root.exists() or output_root.is_symlink():
        raise ValueError("transfer_score_output_root_exists")
    contexts = {row["selector_call_id"]: row
        for row in manifest.get("contexts", [])}
    tasks = {row["task_digest"]: row for row in manifest.get("tasks", [])}
    outputs = result.get("targets")
    if (not isinstance(outputs, list)
            or len(outputs) != len(contexts)
            or {row.get("selector_call_id") for row in outputs} != set(contexts)):
        raise ValueError("transfer_score_target_roster_invalid")
    groups = {"positive_target": {"task_count": 0, "probe_count": 0,
            "executed_count": 0, "correct_count": 0, "wrong_count": 0,
            "withheld_count": 0},
        "negative_target": {"task_count": 0, "probe_count": 0,
            "executed_count": 0, "correct_count": 0, "wrong_count": 0,
            "withheld_count": 0}}
    per_task = []
    prepared = []
    for row in outputs:
        context = contexts[row["selector_call_id"]]
        task = tasks.get(row["target_task_digest"])
        if (not task or task.get("role") != context.get("role")
                or row.get("target_support_digest") != task.get("support_digest")
                or row.get("certificate_digest") != context.get("certificate_digest")):
            raise ValueError("transfer_score_task_binding_invalid")
        role = context["role"]
        if role not in groups:
            raise ValueError("transfer_score_context_role_invalid")
        task_root = cohort / "contexts" / f"context-pair-{task['pair_index']:02d}" / f"magnitude-pair-{task['pair_index']:02d}-{task['scale']}"
        public = _read(task_root / "target-request" / "target-request.json")
        probes = public["task_descriptor"]["probe_inputs"]
        group = groups[role]
        group["task_count"] += 1
        group["probe_count"] += len(probes)
        answers = row.get("answers")
        if role == "negative_target":
            if answers is not None or row.get("decision") != "withheld_no_matching_source_candidate":
                raise ValueError("transfer_score_negative_execution_not_withheld")
        elif (not isinstance(answers, list) or len(answers) != len(probes)
                or any(type(value) is not int for value in answers)
                or row.get("decision") != "executed_reinduced_target_candidate_after_exact_source_match"
                or digest(answers) != row.get("answer_digest")):
            raise ValueError("transfer_score_positive_execution_invalid")
        prepared.append({"row": row, "role": role, "task_root": task_root,
            "probes": probes, "answers": answers})
    # Only after every frozen execution row has passed its public-data checks do
    # we open any target keys.
    for item in prepared:
        row, role = item["row"], item["role"]
        probes, answers = item["probes"], item["answers"]
        key = _read(item["task_root"] / "scoring-key" / "answer-key.json")
        expected = key.get("expected_probe_outputs")
        if (key.get("task_digest") != row["target_task_digest"]
                or key.get("probe_inputs") != probes
                or not isinstance(expected, list) or len(expected) != len(probes)):
            raise ValueError("transfer_score_answer_key_binding_invalid")
        group = groups[role]
        if role == "negative_target":
            group["withheld_count"] += len(probes)
            per_task.append({"task_digest": row["target_task_digest"],
                "role": role, "probe_count": len(probes), "executed": False,
                "correct_count": 0, "answer_digest": None})
            continue
        correct = sum(actual == truth for actual, truth in zip(answers, expected))
        group["executed_count"] += len(probes)
        group["correct_count"] += correct
        group["wrong_count"] += len(probes) - correct
        per_task.append({"task_digest": row["target_task_digest"],
            "role": role, "probe_count": len(probes), "executed": True,
            "correct_count": correct, "answer_digest": digest(answers)})
    output_root.mkdir(mode=0o700, parents=True)
    os.chmod(output_root, 0o700)
    body = {"schema_version": "sentientos.certified_rule_transfer_score:v1",
        "status": "frozen_certified_execution_scored_after_model_receipts_completed",
        "cohort_manifest_digest": manifest_digest,
        "transfer_execution_digest": result_digest,
        "support_owner_audit_digest": support_owner_audit["audit_digest"],
        "positive_targets": groups["positive_target"],
        "negative_targets": groups["negative_target"],
        "per_task": per_task, "answer_keys_opened_after_output_freeze": True,
        "model_receipt_validation_preceded_key_access": True,
        "false_negative_execution_count": 0,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False}
    body["score_digest"] = digest(body)
    _write(output_root / "transfer-score.json", body)
    return {"status": body["status"],
        "positive_correct": groups["positive_target"]["correct_count"],
        "positive_probe_count": groups["positive_target"]["probe_count"],
        "negative_withheld": groups["negative_target"]["withheld_count"],
        "negative_probe_count": groups["negative_target"]["probe_count"],
        "score_digest": body["score_digest"],
        "answer_keys_opened_after_output_freeze": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--execution-root", type=Path, required=True)
    parser.add_argument("--model-run-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(cohort=args.cohort,
        execution_root=args.execution_root,
        model_run_root=args.model_run_root,
        output_root=args.output_root), sort_keys=True))
