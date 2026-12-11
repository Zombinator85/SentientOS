"""Write a private, receipt-bound aggregate behavior summary.

The report contains only per-arm counts and digests. It never writes target
probe inputs or proposed answer vectors.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from sentientos.strict_json import strict_json_loads

_IMPLEMENTATION_FILES = (
    "work/summarize_experience_induction_target_behavior.py",
    "work/experience_induction_target_evaluation.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/rootless_experimental_epistemic_session.py",
    "sentientos/rootless_experimental_local_model.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model_authority.py",
    "sentientos/resident_developmental_cognition.py",
    "sentientos/local_runtime_provisioning.py",
    "sentientos/strict_json.py",
)


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("target_behavior_input_invalid")
    result = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError("target_behavior_json_invalid")
    return result


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _implementation_digest() -> str:
    repository_root = Path(__file__).resolve().parents[1]
    digestor = hashlib.sha256()
    for relative_path in _IMPLEMENTATION_FILES:
        path = repository_root / relative_path
        if path.is_symlink() or not path.is_file():
            raise ValueError("target_behavior_implementation_missing")
        digestor.update(relative_path.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update(path.read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("target_behavior_directory_not_private")
    path = path.resolve(strict=True)
    if not path.is_dir() or path.stat().st_mode & (
            stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("target_behavior_directory_not_private")
    return path


def _affine_consistency(probes: list[int], answers: list[int | None]) -> int:
    rows = [(x, y) for x, y in zip(probes, answers) if type(y) is int]
    best = 0
    for index, (x1, y1) in enumerate(rows):
        for x2, y2 in rows[index + 1:]:
            dx, dy = x2 - x1, y2 - y1
            if dx and dy % dx == 0:
                multiplier = dy // dx
                offset = y1 - multiplier * x1
                best = max(best, sum(
                    y == multiplier * x + offset for x, y in rows))
    return best


def summarize(*, heldout_root: Path, run_root: Path,
        workspace: Path) -> dict[str, Any]:
    heldout_root = _private_directory(heldout_root)
    run_root = _private_directory(run_root)
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError("target_behavior_workspace_invalid")
    request = _read(heldout_root / "target-request" / "target-request.json")
    receipt = _read(run_root / "run-receipt.json")
    score_path = (run_root / "target-score.json"
        if (run_root / "target-score.json").is_file() else run_root / "score.json")
    score = _read(score_path)
    response_audit_path = (run_root / "target-response-contract-audit.json"
        if (run_root / "target-response-contract-audit.json").is_file()
        else run_root / "response-audit.json")
    response_audit = _read(response_audit_path)
    probes = request.get("task_descriptor", {}).get("probe_inputs")
    request_body = {key: value for key, value in request.items()
        if key != "request_digest"}
    target_request_digest = "sha256:" + hashlib.sha256(json.dumps(
        request_body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()
    task_digest = request.get("task_descriptor", {}).get("task_digest")
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import digest_payload
    receipt_body = {key: value for key, value in receipt.items()
        if key != "run_digest"}
    score_body = {key: value for key, value in score.items()
        if key != "score_digest"}
    response_audit_body = {key: value for key, value in response_audit.items()
        if key != "audit_digest"}
    arms = receipt.get("arms")
    call_rows = receipt.get("calls")
    score_rows = score.get("arms")
    audit_rows = response_audit.get("arms")
    if (not isinstance(probes, list) or len(probes) != 12
            or any(type(value) is not int for value in probes)
            or not isinstance(arms, list) or not arms
            or any(not isinstance(arm, str) or not arm for arm in arms)
            or len(set(arms)) != len(arms)
            or not isinstance(call_rows, list) or len(call_rows) != len(arms)
            or any(not isinstance(row, dict) or row.get("arm") != arm
                or row.get("sequence") != index
                for index, (arm, row) in enumerate(zip(arms, call_rows), 1))
            or receipt.get("run_digest") != semantic_digest(receipt_body)
            or receipt.get("status") not in {
                "all_nine_target_calls_completed", "all_ten_target_calls_completed",
                "all_three_feedback_revision_calls_completed"}
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("resident_integration") is not False
            or receipt.get("target_task_digest") != task_digest
            or score.get("score_digest") != semantic_digest(score_body)
            or receipt.get("run_digest") != score.get("run_digest")
            or receipt.get("target_request_digest") != target_request_digest
            or score.get("schema_version") not in {
                "sentientos.experience_induction_target_score:v4",
                "sentientos.experience_induction_target_score:v5"}
            or score.get("target_task_digest") != receipt.get("target_task_digest")
            or response_audit.get("run_digest") != receipt.get("run_digest")
            or response_audit.get("audit_digest") != _digest(response_audit_body)
            or response_audit.get("answer_key_read") is not False
            or response_audit.get("scoring_performed") is not False
            or not isinstance(audit_rows, list) or len(audit_rows) != len(arms)
            or any(not isinstance(row, dict) or row.get("arm") != arm
                or row.get("contract_valid") is not True
                for arm, row in zip(arms, audit_rows))
            or not isinstance(score_rows, list) or len(score_rows) != len(arms)
            or any(not isinstance(row, dict) or row.get("arm") != arm
                for arm, row in zip(arms, score_rows))
            or score.get("answer_key_opened_after_receipt_verification") is not True
            or score.get("candidate_authority") is not False
            or score.get("resident_integration") is not False):
        raise ValueError("target_behavior_run_bindings_invalid")
    active_model_identity = receipt.get("model_identity")
    if not isinstance(active_model_identity, dict) or not active_model_identity:
        raise ValueError("target_behavior_model_identity_missing")
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )
    calls = dict(zip(arms, call_rows))
    scores = dict(zip(arms, score_rows))
    vectors: dict[str, list[int | None]] = {}
    verified_invocation_bindings = []
    rows = []
    for arm in receipt["arms"]:
        call_row = calls[arm]
        call_path = run_root / f"{call_row['sequence']:02d}-{arm}-call.json"
        call = _read(call_path)
        saved = call.get("receipt", {})
        if (call.get("sequence") != call_row.get("sequence")
                or call.get("arm") != arm
                or call.get("prompt_digest") != call_row.get("prompt_digest")
                or call.get("request_id") != call_row.get("request_id")
                or call.get("request_digest") != call_row.get("request_digest")
                or call.get("receipt_id") != call_row.get("receipt_id")
                or call.get("receipt_digest") != call_row.get("receipt_digest")
                or call.get("output_digest") != call_row.get("output_digest")
                or saved.get("output_digest") != call_row.get("output_digest")):
            raise ValueError("target_behavior_call_receipt_binding_invalid")
        output_text = saved.get("output_text")
        if (not isinstance(output_text, str)
                or digest_payload({"output": output_text})
                    != saved.get("output_digest")
                or saved.get("output_size_bytes")
                    != len(output_text.encode("utf-8"))):
            raise ValueError("target_behavior_output_missing")
        historical = verify_rootless_historical_invocation_receipt(
            cycle_root=run_root, receipt_id=call_row.get("receipt_id"),
            receipt_digest=call_row.get("receipt_digest"),
            expected_request_id=call_row.get("request_id"),
            expected_request_digest=call_row.get("request_digest"),
            expected_active_model_identity=active_model_identity,
            workspace_root=workspace)
        historical_request = historical.get("request", {})
        linkage = historical_request.get("linkage", {})
        if (historical.get("output_digest") != call_row.get("output_digest")
                or historical.get("output_text") != output_text
                or historical.get("output_truncated") is not False
                or historical.get("fallback_occurred") is not False
                or linkage.get("experiment_run_id") != receipt.get("run_id")
                or linkage.get("sequence") != call_row.get("sequence")
                or linkage.get("arm") != arm
                or linkage.get("target_task_digest") != task_digest
                or linkage.get("target_request_digest") != target_request_digest
                or linkage.get("prompt_digest") != call_row.get("prompt_digest")
                or linkage.get("answer_keys_included") is not False
                or linkage.get("candidate_authority") is not False
                or linkage.get("resident_integration") is not False):
            raise ValueError("target_behavior_invocation_receipt_binding_invalid")
        verified_invocation_bindings.append({
            "receipt_id": call_row["receipt_id"],
            "receipt_digest": call_row["receipt_digest"],
        })
        output = strict_json_loads(output_text)
        answers = output.get("answers") if isinstance(output, dict) else None
        if (not isinstance(output, dict) or set(output) != {"answers"}
                or not isinstance(answers, list) or len(answers) != len(probes)
                or any(value is not None and type(value) is not int
                    for value in answers)):
            raise ValueError("target_behavior_answer_contract_invalid")
        vectors[arm] = answers
        answered = sum(value is not None for value in answers)
        input_copies = sum(value is not None and value == probe
            for probe, value in zip(probes, answers))
        reported_probe_count = scores[arm].get("probe_count",
            scores[arm].get("answered_count", 0)
            + scores[arm].get("abstained_count", 0))
        if (type(scores[arm].get("answered_count")) is not int
                or type(scores[arm].get("abstained_count")) is not int
                or scores[arm].get("answered_count") != answered
                or scores[arm].get("abstained_count") != len(probes) - answered
                or reported_probe_count != len(probes)):
            raise ValueError("target_behavior_score_count_mismatch")
        correct_count = scores[arm].get("correct_count")
        if (type(correct_count) is not int
                or correct_count < 0 or correct_count > answered):
            raise ValueError("target_behavior_score_correct_count_invalid")
        wrong_input_copy_count = None
        correct_input_copy_count = None
        if score.get("schema_version") == "sentientos.experience_induction_target_score:v5":
            scored_input_copies = scores[arm].get("input_copy_count")
            wrong_input_copy_count = scores[arm].get(
                "wrong_input_copy_count")
            correct_input_copy_count = scores[arm].get(
                "correct_input_copy_count")
            if (type(scored_input_copies) is not int
                    or type(wrong_input_copy_count) is not int
                    or type(correct_input_copy_count) is not int
                    or scored_input_copies != input_copies
                    or not 0 <= wrong_input_copy_count <= input_copies
                    or wrong_input_copy_count + correct_input_copy_count
                        != input_copies):
                raise ValueError("target_behavior_input_copy_score_mismatch")
        rows.append({"arm": arm, "answered_count": answered,
            "abstained_count": len(probes) - answered,
            "input_copy_count": input_copies,
            "wrong_input_copy_count": wrong_input_copy_count,
            "correct_input_copy_count": correct_input_copy_count,
            "best_single_integer_affine_consistency_count":
                _affine_consistency(probes, answers),
            "correct_count": correct_count,
            "answer_vector_digest": _digest(answers)})
    selected = [name for name in (
        "reflexion", "reflexion_check_allow_abstain",
        "reflexion_answer_check", "reflexion_formula_check_allow_abstain",
        "initial_proposal", "self_review", "verifier_feedback")
        if name in vectors]
    if (len({item["receipt_id"] for item in verified_invocation_bindings})
            != len(verified_invocation_bindings)
            or len({item["receipt_digest"]
                for item in verified_invocation_bindings})
                != len(verified_invocation_bindings)):
        raise ValueError("target_behavior_invocation_receipt_reuse")
    pairwise = [{"left_arm": left, "right_arm": right,
        "vectors_identical": vectors[left] == vectors[right]}
        for index, left in enumerate(selected) for right in selected[index + 1:]]
    executable_candidate = score.get("executable_candidate")
    if executable_candidate is not None:
        if (not isinstance(executable_candidate, dict)
                or executable_candidate.get("status")
                    != "preinference_candidate_scored_after_model_receipt_verification"
                or executable_candidate.get("run_digest")
                    != receipt.get("run_digest")
                or executable_candidate.get("target_task_digest")
                    != receipt.get("target_task_digest")
                or type(executable_candidate.get("correct_count")) is not int
                or type(executable_candidate.get("probe_count")) is not int
                or executable_candidate.get("probe_count") != len(probes)
                or executable_candidate.get("answer_values_included") is not False
                or executable_candidate.get("answer_vectors_included") is not False
                or executable_candidate.get("candidate_authority") is not False
                or executable_candidate.get("resident_integration") is not False):
            raise ValueError("target_behavior_executable_candidate_score_invalid")
        executable_candidate = {
            "correct_count":executable_candidate["correct_count"],
            "probe_count":executable_candidate["probe_count"],
            "candidate_digest":executable_candidate.get("candidate_digest"),
            "score_digest":executable_candidate.get("score_digest"),
        }
    body = {"schema_version": "sentientos.experience_induction_target_behavior_summary:v3",
        "status": "receipt_bound_aggregate_behavior_summary",
        "target_request_digest": target_request_digest,
        "target_task_digest": receipt.get("target_task_digest"),
        "run_digest": receipt.get("run_digest"),
        "score_digest": score.get("score_digest"),
        "response_audit_digest": response_audit.get("audit_digest"),
        "implementation_files": list(_IMPLEMENTATION_FILES),
        "implementation_digest": _implementation_digest(),
        "invocation_receipt_count": len(verified_invocation_bindings),
        "invocation_receipt_set_digest": _digest(
            verified_invocation_bindings),
        "invocation_receipt_verification_posture": (
            "all_persisted_call_receipts_independently_verified"),
        "model_score_verification_posture": (
            "self_digest_and_run_binding_validated_not_recomputed_by_summary"),
        "arm_count": len(rows), "arms": rows,
        "selected_pairwise_vector_comparisons": pairwise,
        "probe_values_included": False, "answer_vectors_included": False,
        "answer_key_read": False, "candidate_authority": False,
        "resident_integration": False}
    if executable_candidate is not None:
        body["executable_candidate"] = executable_candidate
    report = {**body, "summary_digest": _digest(body)}
    destination = run_root / "target-behavior-summary-v5.json"
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != raw:
            raise ValueError("target_behavior_existing_summary_mismatch")
    else:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    return {"status": body["status"], "summary_digest": report["summary_digest"],
        "arm_count": len(rows), "output_path": str(destination),
        "executable_candidate": executable_candidate,
        "probe_values_included": False, "answer_vectors_included": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(summarize(heldout_root=args.heldout_root,
        run_root=args.run_root, workspace=args.workspace), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
