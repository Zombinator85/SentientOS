"""Derive and audit a provisional target rule from positive support evidence.

This developmental analysis stage reads the answer-free target request and
completed model receipts only. It does not open the held-out scoring key and
does not grant candidate or resident authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("target_rule_input_invalid")
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("target_rule_json_invalid")
    return value


def _semantic_digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("target_rule_private_directory_invalid")
    path = path.resolve(strict=True)
    if not path.is_dir() or path.stat().st_mode & (
            stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("target_rule_private_directory_invalid")
    return path


def verify(*, heldout_root: Path, run_root: Path) -> dict[str, Any]:
    heldout_root = _private(heldout_root)
    run_root = _private(run_root)
    request_root = _private(heldout_root / "target-request")
    request_path = request_root / "target-request.json"
    request = _read(request_path)
    request_body = {k: v for k, v in request.items() if k != "request_digest"}
    request_digest = "sha256:" + _semantic_digest(request_body)
    descriptor = request.get("task_descriptor")
    support = request.get("target_support_examples")
    if (not isinstance(descriptor, dict) or not isinstance(support, list)
            or len(support) != 2
            or descriptor.get("task_family_id") != "integer_affine_prediction"
            or descriptor.get("task_digest") is None
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False):
        raise ValueError("target_rule_support_contract_invalid")
    points = []
    for row in support:
        if (not isinstance(row, dict)
                or set(row) != {"probe_input", "observed_answer", "evaluator_correct"}
                or type(row["probe_input"]) is not int
                or type(row["observed_answer"]) is not int
                or row["evaluator_correct"] is not True):
            raise ValueError("target_rule_support_row_invalid")
        points.append((row["probe_input"], row["observed_answer"]))
    (x1, y1), (x2, y2) = points
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 or dy % dx:
        raise ValueError("target_rule_integer_affine_not_identified")
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    if any(multiplier * x + offset != y for x, y in points):
        raise ValueError("target_rule_support_verification_failed")
    rule_body = {"task_digest": descriptor["task_digest"],
        "task_family_id": descriptor.get("task_family_id"),
        "hypothesis_class": "integer_affine", "multiplier": multiplier,
        "offset": offset,
        "support_digest": "sha256:" + _semantic_digest(support)}
    rule_digest = "sha256:" + _semantic_digest(rule_body)

    receipt_path = run_root / "run-receipt.json"
    receipt = _read(receipt_path)
    receipt_body = dict(receipt)
    recorded_run_digest = receipt_body.pop("run_digest", None)
    from sentientos.local_runtime_provisioning import semantic_digest
    if (recorded_run_digest != semantic_digest(receipt_body)
            or receipt.get("status") not in {
                "all_nine_target_calls_completed", "all_ten_target_calls_completed",
                "all_three_feedback_revision_calls_completed"}
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False
            or receipt.get("target_request_digest") != request_digest
            or receipt.get("target_task_digest") != descriptor.get("task_digest")):
        raise ValueError("target_rule_run_binding_invalid")
    response_audit_path = (run_root / "target-response-contract-audit.json"
        if (run_root / "target-response-contract-audit.json").is_file()
        else run_root / "response-audit.json")
    response_audit = _read(response_audit_path)
    audit_body = dict(response_audit)
    recorded_audit_digest = audit_body.pop("audit_digest", None)
    from work.negative_guidance_intervention import digest as audit_digest
    if (recorded_audit_digest != audit_digest(audit_body)
            or response_audit.get("run_digest") != recorded_run_digest
            or response_audit.get("answer_key_read") is not False
            or {row.get("arm") for row in response_audit.get("arms", [])}
                != set(receipt.get("arms", []))
            or not all(row.get("contract_valid") is True
                for row in response_audit.get("arms", []))):
        raise ValueError("target_rule_response_audit_binding_invalid")
    probes = descriptor.get("probe_inputs")
    if (not isinstance(probes, list) or len(probes) != descriptor.get("probe_count")
            or any(type(x) is not int for x in probes)
            or len(set(probes)) != len(probes)
            or set(probes).intersection({x1, x2})):
        raise ValueError("target_rule_probe_contract_invalid")
    calls = {row.get("arm"): row for row in receipt.get("calls", [])
        if isinstance(row, dict)}
    if set(calls) != set(receipt.get("arms", [])):
        raise ValueError("target_rule_call_roster_invalid")
    if (len(run_root.parents) < 3
            or run_root.parents[0].name != "rootless-experimental"
            or run_root.parents[1].name != "sentientos-data"):
        raise ValueError("target_rule_workspace_custody_invalid")
    workspace = run_root.parents[2]
    if workspace / "sentientos-data" / "rootless-experimental" != run_root.parents[0]:
        raise ValueError("target_rule_workspace_custody_invalid")
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )
    report_arms = []
    for arm in receipt["arms"]:
        call_row = calls[arm]
        call_path = run_root / f"{call_row['sequence']:02d}-{arm}-call.json"
        call = _read(call_path, maximum=524_288)
        saved = call.get("receipt", {})
        if (call.get("arm") != arm
                or call.get("receipt_id") != call_row.get("receipt_id")
                or call.get("receipt_digest") != call_row.get("receipt_digest")
                or saved.get("output_digest") != call_row.get("output_digest")):
            raise ValueError("target_rule_call_receipt_binding_invalid")
        historical = verify_rootless_historical_invocation_receipt(
            cycle_root=run_root, receipt_id=call_row["receipt_id"],
            receipt_digest=call_row["receipt_digest"],
            expected_request_id=call_row["request_id"],
            expected_request_digest=call_row["request_digest"],
            expected_active_model_identity=receipt["model_identity"])
        history_request = historical.get("request", {})
        linkage = history_request.get("linkage", {})
        if (historical.get("output_digest") != call_row.get("output_digest")
                or linkage.get("experiment_run_id") != receipt.get("run_id")
                or linkage.get("arm") != arm
                or linkage.get("prompt_digest") != call_row.get("prompt_digest")
                or linkage.get("target_request_digest") != request_digest
                or linkage.get("target_task_digest") != descriptor.get("task_digest")
                or linkage.get("answer_keys_included") is not False):
            raise ValueError("target_rule_historical_receipt_binding_invalid")
        output_text = historical.get("output_text")
        if not isinstance(output_text, str):
            raise ValueError("target_rule_model_output_missing")
        from sentientos.strict_json import strict_json_loads
        output = strict_json_loads(output_text)
        answers = output.get("answers") if isinstance(output, dict) else None
        if (not isinstance(answers, list) or len(answers) != len(probes)
                or any(value is not None and type(value) is not int
                    for value in answers)):
            raise ValueError("target_rule_answer_contract_invalid")
        prediction = [multiplier * x + offset for x in probes]
        answered = [(x, y, p) for x, y, p in zip(probes, answers, prediction)
            if y is not None]
        matches = sum(y == p for _, y, p in answered)
        copied = sum(y == x for x, y, _ in answered)
        extrapolations = sum(not min(x1, x2) <= x <= max(x1, x2)
            for x in probes)
        report_arms.append({"arm": arm,
            "answered_count": len(answered),
            "abstained_count": len(probes) - len(answered),
            "answers_matching_support_derived_rule": matches,
            "answers_rejected_by_support_derived_rule": len(answered) - matches,
            "input_copy_count": copied,
            "support_range_extrapolation_probe_count": extrapolations,
            "proposed_answer_vector_digest": "sha256:" +
                _semantic_digest(answers)})
    body = {"schema_version": "sentientos.experience_induction_target_rule_audit:v1",
        "status": "support_rule_derived_and_model_answers_audited",
        "target_request_digest": request_digest,
        "target_task_digest": descriptor["task_digest"],
        "run_digest": recorded_run_digest,
        "response_audit_digest": recorded_audit_digest,
        "rule_digest": rule_digest,
        "rule_hypothesis_class": "integer_affine",
        "support_example_count": len(points),
        "support_rule_verified_on_all_support_rows": True,
        "probe_count": len(probes), "arms": report_arms,
        "rule_extrapolation_is_independently_verified": False,
        "probe_values_included": False, "support_values_included": False,
        "answer_vectors_included": False, "answer_key_read": False,
        "candidate_authority": False, "resident_integration": False}
    report = {**body, "audit_digest": semantic_digest(body)}
    destination = run_root / "target-support-rule-audit.json"
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != raw:
            raise ValueError("target_rule_existing_audit_mismatch")
    else:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    return {"status": body["status"], "audit_digest": report["audit_digest"],
        "arm_count": len(report_arms), "output_path": str(destination),
        "answer_key_read": False, "candidate_authority": False,
        "resident_integration": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(heldout_root=args.heldout_root,
        run_root=args.run_root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
