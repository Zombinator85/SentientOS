"""Score a support-derived rule on one consumed held-out block.

This private audit opens the scoring key only after validating the completed
run receipt, score record, held-out plan, and prior answer-free rule audit.
Only aggregate correctness and semantic bindings are written; no target values
or answer vectors are emitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

_IMPLEMENTATION_FILES = (
    "work/audit_experience_induction_support_rule_generalization.py",
    "work/run_experience_induction_feedback_revision.py",
    "work/experience_induction_target_evaluation.py",
    "work/verify_experience_induction_target_rule.py",
    "work/prepare_experience_induction_heldout_block.py",
    "work/negative_guidance_intervention.py",
    "sentientos/local_runtime_provisioning.py",
    "sentientos/rootless_experimental_local_model.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/developmental_model_replacement_experiment.py",
)


def _read(path: Path, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("support_generalization_input_invalid")
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("support_generalization_json_invalid")
    return value


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("support_generalization_directory_invalid")
    path = path.resolve(strict=True)
    if not path.is_dir() or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("support_generalization_directory_invalid")
    return path


def _implementation_digest() -> str:
    repository_root = Path(__file__).resolve().parents[1]
    digestor = hashlib.sha256()
    for relative_path in _IMPLEMENTATION_FILES:
        path = repository_root / relative_path
        if path.is_symlink() or not path.is_file():
            raise ValueError("support_generalization_implementation_missing")
        digestor.update(relative_path.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update(path.read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def audit(*, heldout_root: Path, run_root: Path,
        workspace: Path) -> dict[str, Any]:
    heldout_root, run_root = _private(heldout_root), _private(run_root)
    workspace = workspace.resolve(strict=True)
    plan = _read(heldout_root / "heldout-plan.json")
    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    if plan_digest != _digest(plan_body):
        raise ValueError("support_generalization_plan_digest_invalid")

    request_root = _private(heldout_root / "target-request")
    scoring_key_root = _private(heldout_root / "scoring-key")
    request_path = request_root / "target-request.json"
    request = _read(request_path)
    request_digest = _digest({k: v for k, v in request.items()
        if k != "request_digest"})
    receipt = _read(run_root / "run-receipt.json")
    receipt_body = dict(receipt)
    run_digest = receipt_body.pop("run_digest", None)
    score = _read(run_root / "score.json")
    score_body = dict(score)
    score_digest = score_body.pop("score_digest", None)
    support_audit = _read(run_root / "target-support-rule-audit.json")
    support_body = dict(support_audit)
    support_audit_digest = support_body.pop("audit_digest", None)

    key_path = scoring_key_root / "answer-key.json"
    if (run_digest != _digest(receipt_body).removeprefix("sha256:")
            or receipt.get("status") != "all_three_feedback_revision_calls_completed"
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("resident_integration") is not False
            or receipt.get("target_request_digest") != request_digest
            or receipt.get("target_task_digest") != plan.get("task_digest")
            or score_digest != _digest(score_body).removeprefix("sha256:")
            or score.get("run_digest") != run_digest
            or score.get("target_task_digest") != plan.get("task_digest")
            or score.get("answer_key_opened_after_receipt_verification") is not True
            or score.get("candidate_authority") is not False
            or score.get("resident_integration") is not False
            or plan.get("task_digest") != request.get("task_descriptor", {}).get("task_digest")
            or plan.get("target_public_request_file_sha256")
                != hashlib.sha256(request_path.read_bytes()).hexdigest()
            or support_audit_digest
                != _digest(support_body).removeprefix("sha256:")
            or support_audit.get("run_digest") != run_digest
            or support_audit.get("target_task_digest") != plan.get("task_digest")
            or support_audit.get("answer_key_read") is not False
            or support_audit.get("support_rule_verified_on_all_support_rows") is not True):
        raise ValueError("support_generalization_evidence_binding_invalid")

    if key_path.is_symlink() or not key_path.is_file():
        raise ValueError("support_generalization_key_path_invalid")
    key_hash = hashlib.sha256(key_path.read_bytes()).hexdigest()
    if plan.get("private_key_file_sha256") != key_hash:
        raise ValueError("support_generalization_key_digest_invalid")

    # Re-run the receipt-aware independent scorer. It reopens the score from
    # verified model receipts and the bound key, then requires byte-semantic
    # agreement with the existing score artifact before this audit uses it.
    from work.run_experience_induction_feedback_revision import (
        score as rescore_feedback_revision,
    )
    verified_score = rescore_feedback_revision(heldout_root=heldout_root,
        run_root=run_root, workspace=workspace)
    if verified_score.get("score_digest") != score_digest:
        raise ValueError("support_generalization_score_reverification_mismatch")

    # The key is first interpreted only after all frozen-run and receipt
    # bindings above pass. Keep its contents private and emit aggregates only.
    key = _read(key_path)
    descriptor = request.get("task_descriptor", {})
    probes = descriptor.get("probe_inputs")
    support = request.get("target_support_examples")
    if (key.get("task_digest") != plan.get("task_digest")
            or key.get("probe_inputs") != probes
            or not isinstance(probes, list) or len(probes) != 12
            or not isinstance(support, list) or len(support) != 2
            or key.get("expected_probe_outputs") != [
                key.get("multiplier") * x + key.get("offset") for x in probes]):
        raise ValueError("support_generalization_private_task_binding_invalid")

    (left, right) = support
    dx = right["probe_input"] - left["probe_input"]
    dy = right["observed_answer"] - left["observed_answer"]
    if dx == 0 or dy % dx:
        raise ValueError("support_generalization_rule_not_identified")
    multiplier = dy // dx
    offset = left["observed_answer"] - multiplier * left["probe_input"]
    predictions = [multiplier * x + offset for x in probes]
    expected = key["expected_probe_outputs"]
    if predictions != expected:
        raise ValueError("support_generalization_prediction_binding_invalid")

    body = {
        "schema_version": "sentientos.experience_induction_support_rule_generalization:v1",
        "status": "support_derived_rule_scored_on_consumed_heldout_block",
        "target_task_digest": plan["task_digest"],
        "target_request_digest": request_digest,
        "run_digest": run_digest,
        "score_digest": score_digest,
        "support_rule_audit_digest": support_audit_digest,
        "audit_implementation_files": list(_IMPLEMENTATION_FILES),
        "audit_implementation_digest": _implementation_digest(),
        "support_example_count": 2,
        "heldout_probe_count": len(probes),
        "support_derived_rule_correct_count": sum(
            predicted == actual for predicted, actual in zip(predictions, expected)),
        "support_derived_rule_matches_scoring_function": (
            multiplier == key["multiplier"] and offset == key["offset"]),
        "model_answered_correct_counts": [
            {"arm": row["arm"], "correct_count": row["correct_count"]}
            for row in score.get("arms", [])],
        "answer_values_included": False,
        "answer_vectors_included": False,
        "candidate_authority": False,
        "resident_integration": False,
        "heldout_block_consumed": True,
    }
    report = {**body, "audit_digest": _digest(body)}
    destination = run_root / "support-rule-generalization-audit.json"
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    provenance_path = None
    if destination.exists():
        existing = _read(destination)
        existing_body = dict(existing)
        existing_digest = existing_body.pop("audit_digest", None)
        legacy_body = {key: value for key, value in body.items()
            if key not in {"audit_implementation_files",
                "audit_implementation_digest"}}
        if (destination.is_symlink()
                or destination.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
                or existing_digest != _digest(existing_body)
                or existing_body != legacy_body):
            raise ValueError("support_generalization_existing_audit_mismatch")
        implementation_tag = body["audit_implementation_digest"].split(":", 1)[1][:16]
        provenance_path = run_root / (
            "support-rule-generalization-implementation-receipt-"
            + implementation_tag + ".json")
        provenance_body = {
            "schema_version": "sentientos.support_rule_generalization_implementation_receipt:v1",
            "status": "historical_support_rule_audit_reverified_with_current_implementation",
            "historical_audit_file_sha256": hashlib.sha256(
                destination.read_bytes()).hexdigest(),
            "historical_audit_digest": existing_digest,
            "current_recomputed_audit_digest": report["audit_digest"],
            "current_audit_implementation_files": list(_IMPLEMENTATION_FILES),
            "current_audit_implementation_digest": body[
                "audit_implementation_digest"],
            "target_task_digest": body["target_task_digest"],
            "run_digest": body["run_digest"],
            "score_digest": body["score_digest"],
            "rescore_digest": verified_score["score_digest"],
            "support_rule_audit_digest": body["support_rule_audit_digest"],
            "support_derived_rule_correct_count": body[
                "support_derived_rule_correct_count"],
            "heldout_probe_count": body["heldout_probe_count"],
            "model_answered_correct_counts": body[
                "model_answered_correct_counts"],
            "answer_values_included": False,
            "answer_vectors_included": False,
            "candidate_authority": False,
            "resident_integration": False,
        }
        provenance = {**provenance_body,
            "receipt_digest": _digest(provenance_body)}
        provenance_raw = (json.dumps(provenance, ensure_ascii=False,
            sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")
        if provenance_path.exists():
            if (provenance_path.is_symlink()
                    or provenance_path.stat().st_mode
                        & (stat.S_IRWXG | stat.S_IRWXO)
                    or provenance_path.read_bytes() != provenance_raw):
                raise ValueError(
                    "support_generalization_existing_implementation_receipt_mismatch")
        else:
            fd = os.open(provenance_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(provenance_raw)
                stream.flush()
                os.fsync(stream.fileno())
    else:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    return {"status": ("historical_audit_reverified_with_current_implementation"
            if provenance_path is not None else body["status"]),
        "audit_digest": (existing_digest if provenance_path is not None
            else report["audit_digest"]),
        "current_recomputed_audit_digest": report["audit_digest"],
        "support_derived_rule_correct_count": body["support_derived_rule_correct_count"],
        "probe_count": body["heldout_probe_count"],
        "output_path": str(destination),
        "implementation_receipt_path": (str(provenance_path)
            if provenance_path is not None else None),
        "answer_values_included": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(heldout_root=args.heldout_root,
        run_root=args.run_root, workspace=args.workspace), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
