"""Prepare and score one bounded executable developmental candidate.

The preparation action reads only the bound public request. Scoring verifies
the plan, request, candidate, and preparation receipt before opening the
private key. It supports the registered affine and modular-residue fixtures
and grants no resident or execution authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    MODULAR_RESIDUE_TASK_FAMILY,
    ModularResiduePredictionTask,
    ObjectivePredictionTask,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from work.executable_developmental_candidate import (
    _canonical, _digest, applicability, execute, induce, verify,
)
from work.verified_support_rule_application import _read


def _existing_private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("executable_candidate_private_directory_invalid")
    path = path.resolve(strict=True)
    if (not path.is_dir()
            or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("executable_candidate_private_directory_invalid")
    return path


def _write_private(path: Path, value: dict[str, Any]) -> str:
    raw = _canonical(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def _bound_inputs(root: Path) -> tuple[dict[str, Any], dict[str, Any], Path]:
    _existing_private(root / "target-request")
    plan = _read(root / "heldout-plan.json")
    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    request_path = root / "target-request" / "target-request.json"
    request = _read(request_path)
    if (plan_digest != _digest(plan_body)
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or request.get("task_descriptor", {}).get("task_digest")
                != plan.get("task_digest")
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("inference_performed") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("task_family_id",
                request.get("task_descriptor", {}).get("task_family_id"))
                != request.get("task_descriptor", {}).get("task_family_id")
            or plan.get("target_probe_count")
                != len(request.get("task_descriptor", {}).get("probe_inputs", []))
            or plan.get("source_target_probe_overlap_count") != 0
            or plan.get("support_target_probe_overlap_count") != 0
            or plan.get("target_support_example_count")
                != len(request.get("target_support_examples", []))
            or plan.get("target_support_example_digest")
                != _digest(request.get("target_support_examples"))):
        raise ValueError("executable_candidate_target_binding_invalid")
    return plan, request, request_path


def prepare(*, heldout_root: Path) -> dict[str, Any]:
    root = _existing_private(heldout_root)
    plan, request, request_path = _bound_inputs(root)
    family = request["task_descriptor"].get("task_family_id")
    if family not in {MODULAR_RESIDUE_TASK_FAMILY,
            VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY}:
        raise ValueError("executable_candidate_score_family_invalid")
    result = induce(request)
    if result.get("status") != "unique_bounded_candidate_induced":
        return {"status": result.get("status"),
            "compatible_rule_count": result.get("compatible_rule_count"),
            "answer_values_included": False, "answer_key_read": False,
            "candidate_authority": False, "resident_integration": False}
    candidate = result["candidate"]
    verification = verify(candidate, request)
    descriptor = request["task_descriptor"]
    decision = applicability(candidate, request=request,
        task_family_id=descriptor["task_family_id"],
        task_digest=descriptor["task_digest"],
        probe_inputs=descriptor["probe_inputs"])
    if decision.get("decision") != "PASS":
        raise ValueError("executable_candidate_exact_task_gate_failed")
    candidate_path = root / "executable-developmental-candidate.json"
    candidate_file_digest = _write_private(candidate_path, candidate)
    plan_digest = plan["plan_digest"]
    receipt_body = {
        "schema_version": "sentientos.executable_candidate_preparation_receipt:v1",
        "status": "bounded_candidate_prepared_before_key_access",
        "plan_digest": plan_digest,
        "target_request_digest": _digest({k: v for k, v in request.items()
            if k != "request_digest"}),
        "target_request_file_sha256": hashlib.sha256(
            request_path.read_bytes()).hexdigest(),
        "candidate_digest": candidate["candidate_digest"],
        "candidate_file_sha256": candidate_file_digest,
        "candidate_semantic_status": verification["status"],
        "applicability_decision": decision["decision"],
        "answer_key_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    receipt = {**receipt_body, "receipt_digest": _digest(receipt_body)}
    receipt_path = root / "executable-candidate-preparation.json"
    _write_private(receipt_path, receipt)
    return {"status": receipt_body["status"],
        "candidate_digest": candidate["candidate_digest"],
        "receipt_digest": receipt["receipt_digest"],
        "compatible_rule_count": 1,
        "answer_values_included": False, "answer_key_read": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False}


def score(*, heldout_root: Path) -> dict[str, Any]:
    root = _existing_private(heldout_root)
    plan, request, request_path = _bound_inputs(root)
    candidate_path = root / "executable-developmental-candidate.json"
    receipt_path = root / "executable-candidate-preparation.json"
    candidate = _read(candidate_path)
    receipt = _read(receipt_path)
    receipt_body = dict(receipt)
    receipt_digest = receipt_body.pop("receipt_digest", None)
    if (receipt_digest != _digest(receipt_body)
            or receipt.get("status") !=
                "bounded_candidate_prepared_before_key_access"
            or receipt.get("plan_digest") != plan.get("plan_digest")
            or receipt.get("target_request_file_sha256")
                != hashlib.sha256(request_path.read_bytes()).hexdigest()
            or receipt.get("candidate_digest") != candidate.get(
                "candidate_digest")
            or receipt.get("candidate_file_sha256")
                != hashlib.sha256(candidate_path.read_bytes()).hexdigest()
            or receipt.get("answer_key_read") is not False
            or receipt.get("model_inference_performed") is not False
            or candidate.get("candidate_authority") is not False
            or candidate.get("execution_authority") is not False
            or candidate.get("resident_integration") is not False):
        raise ValueError("executable_candidate_preparation_receipt_invalid")
    verify(candidate, request)
    descriptor = request["task_descriptor"]
    family = descriptor.get("task_family_id")
    if family not in {MODULAR_RESIDUE_TASK_FAMILY,
            VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY}:
        raise ValueError("executable_candidate_score_family_invalid")
    key_path = root / "scoring-key" / "answer-key.json"
    _existing_private(key_path.parent)
    if (key_path.is_symlink() or not key_path.is_file()
            or hashlib.sha256(key_path.read_bytes()).hexdigest()
                != plan.get("private_key_file_sha256")):
        raise ValueError("executable_candidate_private_key_binding_invalid")

    # Open the key only after all plan, request, candidate, and receipt checks.
    key = _read(key_path)
    if family == MODULAR_RESIDUE_TASK_FAMILY:
        support = tuple((row["probe_input"], row["observed_answer"])
            for row in request["target_support_examples"])
        oracle = ModularResiduePredictionTask(modulus=key["modulus"],
            training_examples=support,
            probe_inputs=tuple(key["probe_inputs"]),
            commitment_nonce=key["commitment_nonce"])
        expected_outputs = [value % key["modulus"]
            for value in key.get("probe_inputs", [])]
    else:
        probe_inputs = key.get("probe_inputs")
        if not isinstance(probe_inputs, list) or not probe_inputs:
            raise ValueError("executable_candidate_private_task_binding_invalid")
        oracle = ObjectivePredictionTask(
            multiplier=key["multiplier"], offset=key["offset"],
            probe_input=probe_inputs[0],
            additional_probe_inputs=tuple(probe_inputs[1:]),
            task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
            requires_task_family_history=True,
            family_contract_version=plan.get("family_contract_version", 4),
            commitment_nonce=key["commitment_nonce"])
        expected_outputs = [key["multiplier"] * value + key["offset"]
            for value in probe_inputs]
    if (key.get("task_digest") != plan.get("task_digest")
            or oracle.public_descriptor() != descriptor
            or key.get("expected_probe_outputs") != expected_outputs):
        raise ValueError("executable_candidate_private_task_binding_invalid")
    result = execute(candidate, request=request,
        task_family_id=descriptor["task_family_id"],
        task_digest=descriptor["task_digest"],
        probe_inputs=descriptor["probe_inputs"])
    expected = key["expected_probe_outputs"]
    answers = result.get("answers")
    if (result.get("status") != "candidate_executed_for_bound_task"
            or result.get("applicability") != "PASS"
            or not isinstance(answers, list) or len(answers) != len(expected)):
        raise ValueError("executable_candidate_execution_invalid")
    report_body = {
        "schema_version": "sentientos.executable_candidate_score:v1",
        "status": "bounded_candidate_scored_after_binding_checks",
        "task_digest": plan["task_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "preparation_receipt_digest": receipt_digest,
        "answer_digest": result["answer_digest"],
        "correct_count": sum(left == right
            for left, right in zip(answers, expected)),
        "probe_count": len(expected),
        "applicability_decision": "PASS",
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
        "answer_values_included": False,
        "answer_vectors_included": False,
    }
    report = {**report_body, "score_digest": _digest(report_body)}
    destination = root / "executable-candidate-score.json"
    if destination.exists() or destination.is_symlink():
        if (destination.is_symlink()
                or destination.read_bytes() != _canonical(report) + b"\n"):
            raise ValueError("executable_candidate_existing_score_mismatch")
    else:
        _write_private(destination, report)
    return {"status": report_body["status"],
        "correct_count": report_body["correct_count"],
        "probe_count": report_body["probe_count"],
        "candidate_digest": report_body["candidate_digest"],
        "score_digest": report["score_digest"],
        "model_inference_performed": False,
        "candidate_authority": False, "resident_integration": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--heldout-root", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--heldout-root", type=Path, required=True)
    args = parser.parse_args()
    result = prepare(heldout_root=args.heldout_root) if args.action == "prepare" \
        else score(heldout_root=args.heldout_root)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
