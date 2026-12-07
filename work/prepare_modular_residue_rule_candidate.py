"""Prepare and privately score a second-family support-rule candidate.

This bounded developmental fixture uses the repository's modular-residue
task contract. Preparation publishes only answer-free task evidence and a
non-authoritative candidate. The separate score action opens the private key
only after the candidate and task bindings verify. No model is invoked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    MODULAR_RESIDUE_TASK_FAMILY,
    ModularResiduePredictionTask,
)
from work.verified_support_rule_application import (
    _canonical, _digest, _private_directory, _read, derive_candidate,
    verify_candidate,
)


def _write_private(path: Path, value: dict[str, Any]) -> str:
    raw = _canonical(value) + b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def prepare(*, output_root: Path) -> dict[str, Any]:
    if output_root.exists() or output_root.is_symlink():
        raise ValueError("modular_rule_fixture_output_must_be_new")
    output_root.mkdir(mode=0o700, parents=True)
    os.chmod(output_root, 0o700)
    root = _private_directory(output_root)
    (root / "target-request").mkdir(mode=0o700)
    (root / "scoring-key").mkdir(mode=0o700)

    # Select support rows that identify exactly one modulus in the task's
    # registered range. Candidate induction receives only these rows.
    task: ModularResiduePredictionTask | None = None
    for _ in range(1000):
        modulus = secrets.randbelow(31) + 2
        inputs = secrets.SystemRandom().sample(range(101, 100_000), 5)
        support_inputs, probe_inputs = inputs[:4], inputs[4:]
        matching = [candidate for candidate in range(2, 33)
            if all(value % candidate == value % modulus
                for value in support_inputs)]
        if matching != [modulus]:
            continue
        probes = secrets.SystemRandom().sample(
            [value for value in range(100_001, 1_000_001)
                if value not in support_inputs], 12)
        task = ModularResiduePredictionTask(modulus=modulus,
            training_examples=tuple((value, value % modulus)
                for value in support_inputs),
            probe_inputs=tuple(probes))
        break
    if task is None:
        raise ValueError("modular_rule_fixture_identifying_support_unavailable")

    descriptor = task.public_descriptor()
    specification = task.specification()
    support = [{"probe_input": row["input"],
        "observed_answer": row["output"], "evaluator_correct": True}
        for row in specification["training_examples"]]
    request = {
        "schema_version": "sentientos.modular_residue_rule_fixture_request:v1",
        "task_descriptor": descriptor,
        "target_support_examples": support,
        "target_probes_included": True,
        "answer_keys_included": False,
        "candidate_authority": False,
        "resident_integration": False,
        "model_inference_performed": False,
    }
    request_path = root / "target-request" / "target-request.json"
    request_file_digest = _write_private(request_path, request)
    candidate = derive_candidate(request)
    verify_candidate(candidate, request)
    candidate_path = root / "support-rule-application-candidate.json"
    _write_private(candidate_path, candidate)

    key = {
        "schema_version": "sentientos.modular_residue_rule_fixture_key:v1",
        "task_digest": descriptor["task_digest"],
        "modulus": task.modulus,
        "commitment_nonce": task.commitment_nonce,
        "probe_inputs": list(task.probe_inputs),
        "expected_probe_outputs": [value % task.modulus
            for value in task.probe_inputs],
    }
    key_path = root / "scoring-key" / "answer-key.json"
    key_file_digest = _write_private(key_path, key)
    plan_body = {
        "schema_version": "sentientos.modular_residue_rule_fixture_plan:v1",
        "task_digest": descriptor["task_digest"],
        "task_family_id": MODULAR_RESIDUE_TASK_FAMILY,
        "target_probe_count": len(task.probe_inputs),
        "target_support_example_count": len(support),
        "target_support_example_digest": _digest(support),
        "target_public_request_file_sha256": request_file_digest,
        "private_key_file_sha256": key_file_digest,
        "target_keys_separate_from_request": True,
        "target_request_exposed_to_candidate_induction": False,
        "source_target_probe_overlap_count": 0,
        "support_target_probe_overlap_count": 0,
        "inference_performed": False,
        "heldout_evaluation_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    _write_private(root / "heldout-plan.json", {
        **plan_body, "plan_digest": _digest(plan_body)})
    return {"status": "modular_residue_candidate_prepared_without_model_inference",
        "task_digest": descriptor["task_digest"],
        "support_count": len(support), "probe_count": len(task.probe_inputs),
        "candidate_digest": candidate["candidate_digest"],
        "candidate_answer_digest": candidate["computed_answer_digest"],
        "candidate_path": str(candidate_path),
        "answer_values_included": False, "answer_key_read": False,
        "candidate_authority": False, "resident_integration": False,
        "output_root": str(root)}


def score(*, heldout_root: Path) -> dict[str, Any]:
    root = _private_directory(heldout_root)
    plan = _read(root / "heldout-plan.json")
    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    request_path = root / "target-request" / "target-request.json"
    request = _read(request_path)
    candidate_path = root / "support-rule-application-candidate.json"
    candidate = _read(candidate_path)
    verification = verify_candidate(candidate, request)
    key_path = root / "scoring-key" / "answer-key.json"
    if (plan_digest != _digest(plan_body)
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or request.get("task_descriptor", {}).get("task_digest")
                != plan.get("task_digest")
            or request.get("task_descriptor", {}).get("task_family_id")
                != MODULAR_RESIDUE_TASK_FAMILY
            or plan.get("task_family_id") != MODULAR_RESIDUE_TASK_FAMILY
            or plan.get("target_probe_count")
                != len(request.get("task_descriptor", {}).get("probe_inputs", []))
            or plan.get("target_support_example_count")
                != len(request.get("target_support_examples", []))
            or plan.get("target_support_example_digest")
                != _digest(request.get("target_support_examples"))
            or verification.get("candidate_digest") != candidate.get("candidate_digest")
            or candidate.get("target_task_digest") != plan.get("task_digest")
            or plan.get("inference_performed") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or key_path.is_symlink() or not key_path.is_file()
            or hashlib.sha256(key_path.read_bytes()).hexdigest()
                != plan.get("private_key_file_sha256")):
        raise ValueError("modular_rule_fixture_score_binding_invalid")

    # Only after task, plan, candidate, and file-digest checks do we read the
    # private oracle values.
    key = _read(key_path)
    descriptor = request["task_descriptor"]
    support = tuple((row["probe_input"], row["observed_answer"])
        for row in request["target_support_examples"])
    oracle = ModularResiduePredictionTask(modulus=key["modulus"],
        training_examples=support,
        probe_inputs=tuple(key["probe_inputs"]),
        commitment_nonce=key["commitment_nonce"])
    if (key.get("task_digest") != plan.get("task_digest")
            or key.get("expected_probe_outputs") != [
                value % key["modulus"] for value in key.get("probe_inputs", [])]
            or oracle.public_descriptor() != descriptor):
        raise ValueError("modular_rule_fixture_private_task_binding_invalid")
    predictions = candidate["computed_answers"]
    expected = key["expected_probe_outputs"]
    report_body = {
        "schema_version": "sentientos.modular_residue_rule_candidate_score:v1",
        "status": "modular_support_rule_candidate_scored_after_binding_checks",
        "task_digest": plan["task_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "candidate_answer_digest": candidate["computed_answer_digest"],
        "correct_count": sum(left == right
            for left, right in zip(predictions, expected)),
        "probe_count": len(expected),
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "answer_values_included": False,
        "answer_vectors_included": False,
    }
    report = {**report_body, "score_digest": _digest(report_body)}
    destination = root / "support-rule-candidate-score.json"
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != _canonical(report) + b"\n":
            raise ValueError("modular_rule_fixture_existing_score_mismatch")
    else:
        _write_private(destination, report)
    return {"status": report_body["status"],
        "correct_count": report_body["correct_count"],
        "probe_count": report_body["probe_count"],
        "score_digest": report["score_digest"],
        "model_inference_performed": False,
        "candidate_authority": False, "resident_integration": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--output-root", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--heldout-root", type=Path, required=True)
    args = parser.parse_args()
    result = (prepare(output_root=args.output_root) if args.action == "prepare"
        else score(heldout_root=args.heldout_root))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
