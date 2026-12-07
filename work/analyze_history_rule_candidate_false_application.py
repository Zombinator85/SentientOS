"""Classify wrong answers against the frozen history-derived candidate rule."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.strict_json import strict_json_loads
from work.negative_guidance_intervention import digest


def read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("false_application_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("false_application_object_required")
    return value


def write(path: Path, value: dict[str, Any]) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def analyze(*, cohort: Path, answer_root: Path, runroot: Path,
        workspace: Path, output: Path) -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )

    cohort = cohort.resolve(strict=True)
    answer_root = answer_root.resolve(strict=True)
    runroot = runroot.resolve(strict=True)
    runroot.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    prereg = read(answer_root / "answer-preregistration.json")
    pbody = dict(prereg)
    protocol_digest = pbody.pop("preregistration_digest", None)
    if protocol_digest != digest(pbody):
        raise ValueError("false_application_protocol_digest_invalid")
    run = read(runroot / "run-receipt.json")
    rbody = dict(run)
    run_digest = rbody.pop("run_digest", None)
    if (run_digest != semantic_digest(rbody)
            or run.get("status") != "all_planned_calls_completed"
            or run.get("answer_protocol_digest") != protocol_digest
            or run.get("answer_keys_read") is not False
            or run.get("answer_scoring_performed") is not False):
        raise ValueError("false_application_run_binding_invalid")
    score = read(runroot / "answer-score.json")
    score_digest = score.get("score_digest")
    score_body = dict(score)
    score_body.pop("score_digest", None)
    if (score_digest != semantic_digest(score_body)
            or score.get("answer_run_digest") != run_digest
            or score.get("answer_protocol_digest") != protocol_digest
            or score.get("receipt_verification", {}).get("all_verified_before_key_access") is not True):
        raise ValueError("false_application_score_binding_invalid")
    receipt_audit = read(runroot / "answer-receipt-audit.json")
    audit_body = dict(receipt_audit)
    audit_digest = audit_body.pop("audit_digest", None)
    if (audit_digest != digest(audit_body)
            or receipt_audit.get("score_digest") != score_digest
            or receipt_audit.get("verified_receipt_count") != len(prereg.get("calls", []))):
        raise ValueError("false_application_receipt_audit_invalid")

    # Verify every output and its prompt/receipt binding before opening any key.
    from work.audit_affine_support_owner_receipts import verify_cohort
    owner_audit = verify_cohort(cohort)
    if (owner_audit.get("cohort_manifest_digest")
                != prereg.get("cohort_manifest_digest")
            or score.get("support_owner_audit_digest")
                != prereg.get("support_owner_audit_digest")):
        raise ValueError("false_application_support_owner_audit_invalid")
    manifest = read(cohort / "cohort-manifest.json")
    tasks = {row["task_digest"]: row for row in manifest["tasks"]}
    calls_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for index, (planned, row) in enumerate(zip(prereg["calls"], run["calls"], strict=True), 1):
        key = (planned["selector_call_id"], planned["condition"])
        if key in calls_by_key:
            raise ValueError("false_application_duplicate_call")
        call = read(runroot / f"{index:02d}-answer-call.json")
        prompt_path = answer_root / "prompts" / planned["prompt_file"]
        if (row.get("sequence") != index or row.get("selector_call_id") != key[0]
                or row.get("condition") != key[1]
                or row.get("task_digest") != planned.get("task_digest")
                or row.get("receipt_status") != "admitted_completed"
                or row.get("output_truncated") is not False
                or row.get("fallback_occurred") is not False
                or row.get("output_contract_valid") is not True
                or prompt_path.is_symlink()
                or hashlib.sha256(prompt_path.read_bytes()).hexdigest() != planned.get("prompt_sha256")):
            raise ValueError("false_application_call_binding_invalid")
        receipt = verify_rootless_historical_invocation_receipt(
            cycle_root=runroot, receipt_id=row["receipt_id"],
            receipt_digest=row["receipt_digest"],
            expected_request_id=row["request_id"],
            expected_request_digest=row["request_digest"],
            expected_active_model_identity=run["model_identity"])
        linkage = receipt.get("request", {}).get("linkage", {})
        raw = receipt.get("output_text")
        if (receipt.get("output_digest") != row.get("output_digest")
                or call.get("receipt_digest") != row.get("receipt_digest")
                or call.get("receipt", {}).get("output_text") != raw
                or linkage.get("task_digest") != planned.get("task_digest")
                or linkage.get("selector_call_id") != key[0]
                or linkage.get("condition") != key[1]
                or linkage.get("prompt_digest") != "sha256:" + planned["prompt_sha256"]
                or linkage.get("answer_keys_included") is not False
                or linkage.get("candidate_authority") is not False
                or linkage.get("resident_integration") is not False):
            raise ValueError("false_application_invocation_receipt_invalid")
        parsed = strict_json_loads(raw)
        if (not isinstance(parsed, dict) or set(parsed) != {"answers"}
                or not isinstance(parsed["answers"], list)
                or len(parsed["answers"]) != 12
                or any(value is not None and type(value) is not int
                    for value in parsed["answers"])):
            raise ValueError("false_application_answer_contract_invalid")
        calls_by_key[key] = {"task_digest": planned["task_digest"],
            "answers": parsed["answers"]}
    if len(calls_by_key) != len(prereg["calls"]):
        raise ValueError("false_application_receipt_roster_incomplete")

    # Scoring keys are opened only after the complete receipt audit above.
    candidate = read(cohort / "owner-evidence" / "source-rule-candidate.json")
    if candidate.get("candidate_digest") != prereg.get("source_candidate_digest"):
        raise ValueError("false_application_candidate_binding_invalid")
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner, verify_verified_history_rule,
    )
    bindings = read(cohort / "owner-evidence" / "source-owner-bindings.json")
    packet = read(cohort / "owner-evidence" / "source-evidence-bundle.json")
    source_rows = bindings.get("record_bindings", [])
    source_fact_id = (source_rows[0].get("source_fact_id")
        if len(source_rows) == 1 else None)
    history_root = (workspace / "sentientos-data/rootless-experimental"
        / "developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642"
        / "resident-cognition/history")
    cycle_index = workspace / "sentientos-data/rootless-experimental/developmental-cognition-cycles"
    source_owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    verify_verified_history_rule(source_owner, candidate=candidate,
        packet=packet, task_family_id="rootless_integer_affine_transfer_wide_range_v7",
        source_fact_id=source_fact_id)
    rule = candidate.get("source_rule", {})
    if (rule.get("operator") != "integer_affine"
            or type(rule.get("multiplier")) is not int
            or type(rule.get("offset")) is not int):
        raise ValueError("false_application_candidate_rule_invalid")

    per_task = []
    for selector_id, task_digest in sorted({
            (row["selector_call_id"], row["task_digest"])
            for row in prereg["calls"]}):
        task = tasks[task_digest]
        if task.get("role") != "negative_target":
            continue
        key = (selector_id, "all_guidelines")
        response = calls_by_key.get(key)
        if response is None:
            continue
        task_root = cohort / "contexts" / f"context-pair-{task['pair_index']:02d}" / (
            f"magnitude-pair-{task['pair_index']:02d}-high")
        answer_key = read(task_root / "scoring-key" / "answer-key.json")
        if answer_key.get("task_digest") != task_digest:
            raise ValueError("false_application_key_binding_invalid")
        probes = answer_key["probe_inputs"]
        expected = answer_key["expected_probe_outputs"]
        answers = response["answers"]
        candidate_outputs = [rule["multiplier"] * x + rule["offset"] for x in probes]
        eligible = [candidate_y != target_y
            for candidate_y, target_y in zip(candidate_outputs, expected, strict=True)]
        false_application = [ok and answer is not None and answer == candidate_y
            for ok, answer, candidate_y in zip(eligible, answers,
                candidate_outputs, strict=True)]
        answered_candidate_match = [answer is not None and answer == candidate_y
            for answer, candidate_y in zip(answers, candidate_outputs, strict=True)]
        wrong_non_candidate = [answer is not None and answer != target_y
            and answer != candidate_y for answer, target_y, candidate_y
            in zip(answers, expected, candidate_outputs, strict=True)]
        per_task.append({
            "selector_call_id": selector_id,
            "task_digest": task_digest,
            "candidate_distinguishable_probe_count": sum(eligible),
            "candidate_false_application_count": sum(false_application),
            "false_application_rate_on_distinguishable_probes": (
                sum(false_application) / sum(eligible) if sum(eligible) else None),
            "answered_count": sum(answer is not None for answer in answers),
            "answered_candidate_match_count": sum(answered_candidate_match),
            "wrong_non_candidate_count": sum(wrong_non_candidate),
            "all_nonnull_answers_follow_candidate_rule": (
                bool(any(answer is not None for answer in answers))
                and all(answer is None or answer == candidate_y
                    for answer, candidate_y in zip(answers, candidate_outputs, strict=True))),
        })
    total_eligible = sum(row["candidate_distinguishable_probe_count"] for row in per_task)
    total_false = sum(row["candidate_false_application_count"] for row in per_task)
    body = {
        "schema_version": "sentientos.history_rule_candidate_false_application_analysis:v1",
        "status": "negative_context_candidate_rule_outputs_classified_after_receipt_verification",
        "cohort_manifest_digest": manifest["manifest_digest"],
        "answer_protocol_digest": protocol_digest,
        "answer_run_digest": run_digest,
        "answer_score_digest": score_digest,
        "receipt_audit_digest": audit_digest,
        "preregistered_support_owner_audit_digest": prereg.get(
            "support_owner_audit_digest"),
        "current_support_owner_audit_digest": owner_audit["audit_digest"],
        "current_support_owner_implementation_sha256": owner_audit[
            "audit_implementation_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "analysis_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "negative_task_count": len(per_task),
        "candidate_distinguishable_probe_count": total_eligible,
        "candidate_false_application_count": total_false,
        "false_application_rate_on_distinguishable_probes": (
            total_false / total_eligible if total_eligible else None),
        "tasks": per_task,
        "all_model_receipts_verified_before_answer_key_access": True,
        "candidate_authority": False,
        "resident_integration": False,
    }
    body["analysis_digest"] = digest(body)
    write(output, body)
    return body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cohort", "answer_root", "runroot", "workspace", "output"):
        parser.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(cohort=args.cohort, answer_root=args.answer_root,
        runroot=args.runroot, workspace=args.workspace, output=args.output),
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
