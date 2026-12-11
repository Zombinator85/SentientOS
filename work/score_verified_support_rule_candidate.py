"""Score a precomputed support-rule candidate after receipt verification.

The candidate must have been bound by the run preregistration before model
calls. This scorer validates the run and candidate chain before reading the
private answer key, then emits only aggregate correctness and digests.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from work.verified_support_rule_application import (
    _canonical, _digest, _load_bound_request, _private_directory, _read,
    verify_candidate,
)


def _raw_digest(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def score(*, heldout_root: Path, run_root: Path,
        workspace: Path) -> dict[str, Any]:
    heldout_root = _private_directory(heldout_root)
    run_root = _private_directory(run_root)
    plan, request = _load_bound_request(heldout_root)
    request_path = heldout_root / "target-request" / "target-request.json"
    request_digest = _digest({k: v for k, v in request.items()
        if k != "request_digest"})
    receipt = _read(run_root / "run-receipt.json")
    receipt_body = dict(receipt)
    run_digest = receipt_body.pop("run_digest", None)
    prereg = _read(run_root / "preregistration.json")
    prereg_body = dict(prereg)
    prereg_digest = prereg_body.pop("preregistration_digest", None)
    protocol = prereg.get("revision_protocol")
    score_record = _read(run_root / "score.json")
    score_body = dict(score_record)
    score_digest = score_body.pop("score_digest", None)
    response_audit = _read(run_root / "response-audit.json")
    response_body = dict(response_audit)
    response_digest = response_body.pop("audit_digest", None)
    support_audit = _read(run_root / "target-support-rule-audit.json")
    support_body = dict(support_audit)
    support_digest = support_body.pop("audit_digest", None)
    candidate = _read(heldout_root / "support-rule-application-candidate.json")

    if (request_digest != receipt.get("target_request_digest")
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or run_digest != _raw_digest(receipt_body)
            or receipt.get("status") != "all_three_feedback_revision_calls_completed"
            or receipt.get("answer_key_read") is not False
            or receipt.get("scoring_performed") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("resident_integration") is not False
            or prereg_digest != _raw_digest(prereg_body)
            or prereg_digest != receipt.get("preregistration_digest")
            or prereg.get("target_task_digest") != plan.get("task_digest")
            or not isinstance(protocol, dict)
            or protocol.get("review_treatment")
                != "same_initial_proposal_with_support_derived_rule_parameters"
            or protocol.get("support_rule_application_candidate_digest")
                != candidate.get("candidate_digest")
            or prereg.get("revision_protocol_digest") != _digest(protocol)
            or score_digest != _raw_digest(score_body)
            or score_record.get("run_digest") != run_digest
            or score_record.get("target_task_digest") != plan.get("task_digest")
            or score_record.get("status")
                != "three_stage_feedback_revision_scored_after_receipt_verification"
            or score_record.get("answer_key_opened_after_receipt_verification") is not True
            or response_digest != _digest(response_body)
            or response_audit.get("run_digest") != run_digest
            or response_audit.get("answer_key_read") is not False
            or len(response_audit.get("arms", [])) != 3
            or not all(row.get("contract_valid") is True
                for row in response_audit.get("arms", []))
            or support_digest != _raw_digest(support_body)
            or support_audit.get("run_digest") != run_digest
            or support_audit.get("target_task_digest") != plan.get("task_digest")
            or support_audit.get("answer_key_read") is not False
            or support_audit.get("support_rule_verified_on_all_support_rows") is not True):
        raise ValueError("support_rule_candidate_score_binding_invalid")

    candidate_verification = verify_candidate(candidate, request)
    if (candidate_verification.get("candidate_digest")
            != protocol.get("support_rule_application_candidate_digest")
            or candidate.get("target_task_digest") != plan.get("task_digest")):
        raise ValueError("support_rule_candidate_not_bound_before_calls")

    # Self-digested run and score records establish bindings, not invocation
    # authenticity. Reuse the canonical scorer to reverify persisted model
    # receipts and reproduce the score before this scorer reads the key.
    from work.run_experience_induction_feedback_revision import (
        score as rescore_feedback_revision,
    )
    verified_score = rescore_feedback_revision(heldout_root=heldout_root,
        run_root=run_root, workspace=workspace)
    if verified_score.get("score_digest") != score_digest:
        raise ValueError("support_rule_candidate_score_reverification_mismatch")

    key_path = heldout_root / "scoring-key" / "answer-key.json"
    if key_path.is_symlink() or not key_path.is_file():
        raise ValueError("support_rule_candidate_key_path_invalid")
    if hashlib.sha256(key_path.read_bytes()).hexdigest() != plan.get(
            "private_key_file_sha256"):
        raise ValueError("support_rule_candidate_key_digest_invalid")
    key = _read(key_path)
    if (set(key) != {"schema_version", "task_digest", "commitment_nonce",
                "multiplier", "offset", "probe_inputs",
                "expected_probe_outputs", "oracle_scope"}
            or key.get("schema_version")
                != "sentientos.experience_induction_heldout_key:v1"
            or key.get("task_digest") != plan.get("task_digest")
            or not isinstance(key.get("commitment_nonce"), str)
            or len(key["commitment_nonce"]) != 64
            or any(char not in "0123456789abcdef"
                for char in key["commitment_nonce"])
            or key.get("oracle_scope")
                != "deterministic_fixture_not_physical_measurement"
            or type(key.get("multiplier")) is not int
            or type(key.get("offset")) is not int
            or not isinstance(key.get("probe_inputs"), list)
            or any(type(probe) is not int for probe in key["probe_inputs"])
            or not isinstance(key.get("expected_probe_outputs"), list)
            or any(type(answer) is not int
                for answer in key["expected_probe_outputs"])
            or key.get("probe_inputs")
                != request.get("task_descriptor", {}).get("probe_inputs")
            or key.get("expected_probe_outputs") != [
                key.get("multiplier") * probe + key.get("offset")
                for probe in key.get("probe_inputs", [])]):
        raise ValueError("support_rule_candidate_private_task_binding_invalid")
    support_examples = request.get("target_support_examples")
    if (not isinstance(support_examples, list)
            or any(row["observed_answer"] !=
                key["multiplier"] * row["probe_input"] + key["offset"]
                for row in support_examples)):
        raise ValueError("support_rule_candidate_support_oracle_mismatch")

    predictions = candidate["computed_answers"]
    expected = key["expected_probe_outputs"]
    body = {
        "schema_version": "sentientos.verified_support_rule_candidate_score:v1",
        "status": "preinference_support_rule_candidate_scored_after_receipt_verification",
        "target_request_digest": request_digest,
        "target_task_digest": plan["task_digest"],
        "run_digest": run_digest,
        "preregistration_digest": prereg_digest,
        "candidate_digest": candidate["candidate_digest"],
        "computed_answer_digest": candidate["computed_answer_digest"],
        "support_rule_audit_digest": support_digest,
        "correct_count": sum(predicted == answer
            for predicted, answer in zip(predictions, expected)),
        "probe_count": len(expected),
        "candidate_authority": False,
        "resident_integration": False,
        "answer_values_included": False,
        "answer_vectors_included": False,
    }
    report = {**body, "score_digest": _raw_digest(body)}
    destination = run_root / "support-rule-candidate-score.json"
    raw = _canonical(report) + b"\n"
    if destination.exists():
        if destination.is_symlink() or destination.read_bytes() != raw:
            raise ValueError("support_rule_candidate_existing_score_mismatch")
    else:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    if destination.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        destination.unlink(missing_ok=True)
        raise ValueError("support_rule_candidate_score_not_private")
    return {"status": body["status"], "score_digest": report["score_digest"],
        "candidate_digest": body["candidate_digest"],
        "correct_count": body["correct_count"], "probe_count": body["probe_count"],
        "answer_values_included": False,
        "candidate_authority": False, "resident_integration": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(heldout_root=args.heldout_root,
        run_root=args.run_root, workspace=args.workspace), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
