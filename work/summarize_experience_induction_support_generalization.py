"""Aggregate the verified support-rule results from the frozen feedback cohort.

This answer-free CPU audit reopens only aggregate reports, run/score/support
receipts, and their implementation receipts. It does not read scoring keys,
model prompts, or answer vectors and performs no inference.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from work.audit_experience_induction_support_rule_generalization import (
    _IMPLEMENTATION_FILES as _SUPPORT_AUDIT_IMPLEMENTATION_FILES,
    _digest as _audit_digest,
    _implementation_digest as _support_audit_implementation_digest,
)

_COHORT = {
    "experience-induction-feedback-revision-05b6a7b48ac9423a":
        "sha256:5795bab43bd415e99c954bd65be4f9a65581565233eb72168da5b90881e55ea3",
    "experience-induction-feedback-revision-79e0f33cd32e41b3":
        "sha256:308ba27f06c24bdbcf0cb8762c244c0c9b3b926eddb66d3f529b5168f9cf527b",
    "experience-induction-feedback-revision-fd67a7cb711945dc":
        "sha256:7c8412cc1290048bd0df57b9bbeea1f14bb3e7d5f72bd7a8efc803b7fa4c8bb4",
}
_ARMS = ("initial_proposal", "self_review", "verifier_feedback")
_IMPLEMENTATION_FILES = (
    "work/summarize_experience_induction_support_generalization.py",
    "work/audit_experience_induction_support_rule_generalization.py",
    "work/run_experience_induction_feedback_revision.py",
    "work/experience_induction_target_evaluation.py",
    "work/verify_experience_induction_target_rule.py",
    "sentientos/local_runtime_provisioning.py",
)


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _read_object(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if (path.is_symlink() or not path.is_file()
            or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or path.stat().st_size > maximum):
        raise ValueError("support_cohort_input_invalid")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("support_cohort_duplicate_json_key")
            result[key] = item
        return result

    value = json.loads(path.read_text(encoding="utf-8"),
        object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("support_cohort_json_constant:" + item)))
    if not isinstance(value, dict):
        raise ValueError("support_cohort_object_required")
    return value


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("support_cohort_directory_invalid")
    path = path.resolve(strict=True)
    if (not path.is_dir()
            or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("support_cohort_directory_invalid")
    return path


def _source_digest(repository_root: Path) -> str:
    digestor = hashlib.sha256()
    for relative in _IMPLEMENTATION_FILES:
        path = repository_root / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("support_cohort_implementation_source_missing")
        digestor.update(relative.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update(path.read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def summarize(*, experiment_root: Path, output_root: Path) -> dict[str, Any]:
    experiment_root = _private_directory(experiment_root)

    from sentientos.local_runtime_provisioning import semantic_digest

    audit_implementation_digest = _support_audit_implementation_digest()
    implementation_tag = audit_implementation_digest.split(":", 1)[1][:16]
    rows = []
    for run_name, expected_task_digest in _COHORT.items():
        run_root = _private_directory(experiment_root / run_name)
        run_path = run_root / "run-receipt.json"
        score_path = run_root / "score.json"
        support_path = run_root / "target-support-rule-audit.json"
        audit_path = run_root / "support-rule-generalization-audit.json"
        provenance_path = run_root / (
            "support-rule-generalization-implementation-receipt-"
            + implementation_tag + ".json")
        run = _read_object(run_path)
        score = _read_object(score_path)
        support_audit = _read_object(support_path)
        audit = _read_object(audit_path)
        provenance = _read_object(provenance_path)

        run_body = dict(run)
        run_digest = run_body.pop("run_digest", None)
        score_body = dict(score)
        score_digest = score_body.pop("score_digest", None)
        support_body = dict(support_audit)
        support_digest = support_body.pop("audit_digest", None)
        audit_body = dict(audit)
        audit_digest = audit_body.pop("audit_digest", None)
        provenance_body = dict(provenance)
        provenance_digest = provenance_body.pop("receipt_digest", None)
        model_identity = run.get("model_identity")
        if not isinstance(model_identity, dict) or not model_identity:
            raise ValueError("support_cohort_model_identity_missing")
        model_identity_digest = _digest(model_identity)

        expected_arm_counts = [{"arm": arm, "correct_count": 0}
            for arm in _ARMS]
        actual_arm_counts = [{"arm": row.get("arm"),
            "correct_count": row.get("correct_count")}
            for row in score.get("arms", [])]
        if (run_digest != semantic_digest(run_body)
                or run.get("status")
                    != "all_three_feedback_revision_calls_completed"
                or run.get("target_task_digest") != expected_task_digest
                or run.get("answer_key_read") is not False
                or run.get("scoring_performed") is not False
                or run.get("candidate_authority") is not False
                or run.get("resident_integration") is not False
                or score_digest != semantic_digest(score_body)
                or score.get("status")
                    != "three_stage_feedback_revision_scored_after_receipt_verification"
                or score.get("run_digest") != run_digest
                or score.get("target_task_digest") != expected_task_digest
                or score.get("answer_key_opened_after_receipt_verification") is not True
                or score.get("candidate_authority") is not False
                or score.get("resident_integration") is not False
                or actual_arm_counts != expected_arm_counts
                or support_digest != semantic_digest(support_body)
                or support_audit.get("run_digest") != run_digest
                or support_audit.get("target_task_digest") != expected_task_digest
                or support_audit.get("answer_key_read") is not False
                or support_audit.get("support_rule_verified_on_all_support_rows") is not True
                or audit_digest != _audit_digest(audit_body)
                or audit.get("status")
                    != "support_derived_rule_scored_on_consumed_heldout_block"
                or audit.get("target_task_digest") != expected_task_digest
                or audit.get("run_digest") != run_digest
                or audit.get("score_digest") != score_digest
                or audit.get("support_rule_audit_digest") != support_digest
                or audit.get("support_derived_rule_correct_count") != 12
                or audit.get("heldout_probe_count") != 12
                or audit.get("support_derived_rule_matches_scoring_function") is not True
                or audit.get("answer_values_included") is not False
                or audit.get("answer_vectors_included") is not False
                or provenance_digest != _audit_digest(provenance_body)
                or provenance.get("schema_version")
                    != "sentientos.support_rule_generalization_implementation_receipt:v1"
                or provenance.get("status")
                    != "historical_support_rule_audit_reverified_with_current_implementation"
                or provenance.get("current_audit_implementation_files")
                    != list(_SUPPORT_AUDIT_IMPLEMENTATION_FILES)
                or provenance.get("historical_audit_file_sha256")
                    != hashlib.sha256(audit_path.read_bytes()).hexdigest()
                or provenance.get("historical_audit_digest") != audit_digest
                or provenance.get("current_audit_implementation_digest")
                    != audit_implementation_digest
                or provenance.get("target_task_digest") != expected_task_digest
                or provenance.get("run_digest") != run_digest
                or provenance.get("score_digest") != score_digest
                or provenance.get("rescore_digest") != score_digest
                or provenance.get("support_rule_audit_digest") != support_digest
                or provenance.get("support_derived_rule_correct_count") != 12
                or provenance.get("heldout_probe_count") != 12
                or provenance.get("model_answered_correct_counts")
                    != audit.get("model_answered_correct_counts")
                or audit.get("model_answered_correct_counts") != actual_arm_counts
                or provenance.get("answer_values_included") is not False
                or provenance.get("answer_vectors_included") is not False
                or provenance.get("candidate_authority") is not False
                or provenance.get("resident_integration") is not False):
            raise ValueError("support_cohort_evidence_binding_invalid")

        if len({run_digest, score_digest, support_digest, audit_digest}) != 4:
            raise ValueError("support_cohort_receipt_digest_reuse")
        rows.append({
            "target_task_digest": expected_task_digest,
            "model_identity_digest": model_identity_digest,
            "run_digest": run_digest,
            "score_digest": score_digest,
            "support_rule_audit_digest": support_digest,
            "historical_audit_digest": audit_digest,
            "historical_audit_file_sha256": provenance[
                "historical_audit_file_sha256"],
            "implementation_receipt_digest": provenance["receipt_digest"],
            "support_rule_correct_count": 12,
            "heldout_probe_count": 12,
            "model_answered_correct_counts": actual_arm_counts,
        })

    identity_groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        identity_groups.setdefault(row["model_identity_digest"], []).append(row)
    model_identity_groups = [{
        "model_identity_digest": identity_digest,
        "run_count": len(group_rows),
        "arm_correct_count_totals": [
            {"arm": arm, "correct_count": sum(
                next(cell["correct_count"] for cell in row[
                    "model_answered_correct_counts"] if cell["arm"] == arm)
                for row in group_rows)} for arm in _ARMS],
    } for identity_digest, group_rows in sorted(identity_groups.items())]
    body = {
        "schema_version": "sentientos.experience_induction_support_generalization_cohort:v2",
        "status": "three_task_support_rule_generalization_reverified",
        "blocks": rows,
        "block_count": len(rows),
        "distinct_task_count": len({row["target_task_digest"] for row in rows}),
        "model_identity_group_count": len(model_identity_groups),
        "support_rule_correct_count_total": sum(
            row["support_rule_correct_count"] for row in rows),
        "heldout_probe_count_total": sum(
            row["heldout_probe_count"] for row in rows),
        "model_identity_groups": model_identity_groups,
        "support_audit_implementation_digest": audit_implementation_digest,
        "summary_implementation_files": list(_IMPLEMENTATION_FILES),
        "summary_implementation_digest": _source_digest(
            Path(__file__).resolve().parents[1]),
        "answer_values_included": False,
        "answer_vectors_included": False,
        "scoring_keys_opened_by_summary": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    if len({row["target_task_digest"] for row in rows}) != len(_COHORT):
        raise ValueError("support_cohort_task_digest_not_unique")
    report = {**body, "summary_digest": _digest(body)}
    if output_root.exists() or output_root.is_symlink():
        output_root = _private_directory(output_root)
        if any(output_root.iterdir()):
            raise ValueError("support_cohort_output_root_not_empty")
    else:
        parent = _private_directory(output_root.parent)
        os.mkdir(parent / output_root.name, 0o700)
        output_root = _private_directory(parent / output_root.name)
    destination = output_root / "support-rule-generalization-cohort-summary.json"
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": body["status"], "summary_digest": report[
            "summary_digest"],
        "block_count": body["block_count"],
        "support_rule_correct_count_total": body[
            "support_rule_correct_count_total"],
        "heldout_probe_count_total": body["heldout_probe_count_total"],
        "model_identity_group_count": body["model_identity_group_count"],
        "model_identity_groups": model_identity_groups,
        "output_path": str(destination), "answer_values_included": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(summarize(experiment_root=args.experiment_root,
        output_root=args.output_root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
