"""Freeze matched rule-only and receipt-bound copy-error feedback prompts."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work import experience_induction_target_evaluation as target
from work.audit_affine_support_owner_receipts import verify_cohort
from work.negative_guidance_intervention import digest
from work.verified_history_support_evidence import HistorySupportEvidenceOwner
from work.verified_guideline_applicability import (
    project_history_rule_to_guideline,
    verify_history_rule_guideline_projection,
)

WORKSPACE = Path("/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl")
ERROR_SOURCE_RUN = WORKSPACE / "sentientos-data/rootless-experimental/modular-guideline-answers-15ca7ece631f4a82"
SOURCE_CYCLE = WORKSPACE / "sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642"
HISTORY_ROOT = SOURCE_CYCLE / "resident-cognition/history"
CYCLE_INDEX = WORKSPACE / "sentientos-data/rootless-experimental/developmental-cognition-cycles"
SOURCE_FAMILY = "rootless_integer_affine_transfer_wide_range_v7"
SOURCE_RECORDS = ("devrec-4e8634d2f2fe49b340bc16a7",
                  "devrec-b1f3474c80cb4787350c1881")


def read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("history_transfer_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("history_transfer_json_invalid")
    return value


def write(path: Path, value: Any) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def private(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_transfer_output_invalid")
    path.mkdir(mode=0o700, parents=True)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("history_transfer_output_not_private")
    return path.resolve(strict=True)


def prepare(*, cohort: Path, answer_root: Path, arm: str,
        tokenizer_url: str = "http://127.0.0.1:11436/tokenize",
        tokenizer_pid: int = 1684472) -> dict[str, Any]:
    if arm not in {"rule_only", "copy_error_feedback"}:
        raise ValueError("copy_feedback_arm_invalid")
    cohort = cohort.resolve(strict=True)
    audit = verify_cohort(cohort)
    manifest = read(cohort / "cohort-manifest.json")
    summary = read(cohort / "applicability-summary.json")
    packet = read(cohort / "owner-evidence/source-evidence-bundle.json")
    candidate = read(cohort / "owner-evidence/source-rule-candidate.json")
    bindings = read(cohort / "owner-evidence/source-owner-bindings.json")
    if (manifest.get("candidate_digest") != candidate.get("candidate_digest")
            or summary.get("source_candidate_digest") != candidate.get("candidate_digest")
            or bindings.get("candidate_digest") != candidate.get("candidate_digest")
            or bindings.get("record_bindings") is None
            or tuple(row.get("record_id") for row in bindings["record_bindings"])
                != SOURCE_RECORDS
            or packet.get("task_family_id") != SOURCE_FAMILY
            or candidate.get("candidate_digest")
                != "sha256:ae61c8dfbd675c543dfd56ebf24b59b91752dc7bb1c23a5799f3a18c7e4bc4db"):
        raise ValueError("history_transfer_source_binding_invalid")
    if (summary.get("selected_count") != 3 or summary.get("withheld_count") != 6
            or len(manifest.get("tasks", [])) != 9):
        raise ValueError("history_transfer_applicability_roster_invalid")

    from sentientos.local_runtime_provisioning import semantic_digest
    source_run = read(ERROR_SOURCE_RUN / "run-receipt.json")
    run_body = dict(source_run)
    recorded_run_digest = run_body.pop("run_digest", None)
    source_score = read(ERROR_SOURCE_RUN / "answer-score.json")
    score_body = dict(source_score)
    recorded_score_digest = score_body.pop("score_digest", None)
    source_audit = read(ERROR_SOURCE_RUN / "answer-receipt-audit.json")
    audit_body = dict(source_audit)
    recorded_audit_digest = audit_body.pop("audit_digest", None)
    source_error_count = source_score.get("positive_contexts", {}).get(
        "treatment", {}).get("incorrect_input_copy_count")
    source_error_tasks = [row for row in source_score.get("tasks", [])
        if row.get("context_role") == "positive_target"
        and row.get("conditions", {}).get("selected_guidelines", {}).get(
            "incorrect_input_copy_count", 0) > 0]
    if (recorded_run_digest != semantic_digest(run_body)
            or source_run.get("status") != "all_planned_calls_completed"
            or source_run.get("answer_keys_read") is not False
            or source_run.get("answer_scoring_performed") is not False
            or recorded_score_digest != semantic_digest(score_body)
            or source_score.get("status") != "answer_scored_after_complete_historical_receipt_verification"
            or source_score.get("answer_run_digest") != recorded_run_digest
            or source_score.get("answer_keys_opened_after_receipt_verification") is not True
            or recorded_audit_digest != digest(audit_body)
            or source_audit.get("status") != "all_answer_receipts_verified_before_key_access"
            or source_audit.get("answer_run_digest") != recorded_run_digest
            or source_audit.get("score_digest") != recorded_score_digest
            or source_audit.get("verified_receipt_count") != 12
            or source_error_count != 24 or len(source_error_tasks) != 2):
        raise ValueError("copy_error_feedback_source_evidence_invalid")
    feedback_evidence = {
        "schema_version": "sentientos.scored_rule_copy_error_feedback:v1",
        "status": "receipt_verified_owner_scored_prior_error",
        "source_run_digest": recorded_run_digest,
        "source_score_digest": recorded_score_digest,
        "source_receipt_audit_digest": recorded_audit_digest,
        "source_positive_probe_count": 36,
        "prior_incorrect_input_copy_count": source_error_count,
        "source_tasks_with_copy_error": len(source_error_tasks),
        "candidate_digest": candidate["candidate_digest"],
        "rule": candidate["source_rule"],
        "candidate_authority": False,
        "resident_integration": False,
    }
    feedback_evidence["feedback_evidence_digest"] = digest(feedback_evidence)

    owner = HistorySupportEvidenceOwner(history_root=HISTORY_ROOT,
        cycle_index=CYCLE_INDEX)
    out = private(answer_root)
    prompt_dir = private(out / "prompts")
    temp = private(out / "tokenizer-tmp")
    if arm == "copy_error_feedback":
        write(out / "scored-copy-error-feedback-evidence.json", feedback_evidence)
    calls: list[dict[str, Any]] = []
    aliases: list[dict[str, str]] = []
    condition_records = []
    tasks = sorted(manifest["tasks"], key=lambda row: row["pair_index"])
    for task in tasks:
        idx = task["pair_index"]
        taskroot = cohort / "contexts" / f"context-pair-{idx:02d}" / f"magnitude-pair-{idx:02d}-high"
        request = read(taskroot / "target-request/target-request.json")
        cert = read(cohort / "applicability" / f"{idx:02d}-applicability.json")
        projected = project_history_rule_to_guideline(certificate=cert,
            target_request=request, target_cohort=cohort,
            history_owner=owner, source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=SOURCE_FAMILY)
        verify_history_rule_guideline_projection(projected,
            certificate=cert, target_request=request, target_cohort=cohort,
            history_owner=owner, source_packet=packet,
            source_rule_candidate=candidate,
            source_task_family_id=SOURCE_FAMILY)
        selected = task["role"] == "positive_target"
        if (selected != (projected.get("guideline") is not None)
                or selected != (cert.get("selected") is True)):
            raise ValueError("history_transfer_projection_selection_mismatch")
        descriptor = request["task_descriptor"]
        # The full recovered rule bank is presented in both arms only as needed
        # to test applicability by the visible task digest. The selected policy
        # is represented later as aliases: use it only on independently verified
        # positive target contexts.
        output_format = (
            "Return exactly one JSON object of the form {\"answers\":[...]}. "
            "The answers value must contain exactly 12 entries, each an integer "
            "or null, in the same order as the probe inputs.")
        no_payload = {
            "experiment": "Solve each fresh integer affine prediction task.",
            "task_family": descriptor["task_family_id"],
            "probe_inputs": descriptor["probe_inputs"],
            "instruction": "Infer the task's rule and calculate each probe output. Use null only when you cannot infer an answer.",
            "output_format": output_format,
        }
        selected_payload = dict(no_payload)
        selected_payload["retrieved_history_guideline"] = {
            "applicability_status": (
                "An independent evidence owner verified that this history-derived rule applies to the current task, and the runtime selector chose this guideline for this task."),
            "scope": "This task only; do not generalize it to other tasks.",
            "rule_in_plain_language": (
                f"For each probe input x, calculate {candidate['source_rule']['multiplier']} * x "
                f"+ {candidate['source_rule']['offset']} and return that integer."),
            "use_note": "Check the arithmetic for every probe.",
            "authority": "non-authoritative developmental guidance",
        }
        feedback_payload = dict(selected_payload)
        feedback_payload["retrieved_scored_error_feedback"] = {
            "prior_error": (
                "In a previous independently scored attempt using this selected rule, the model sometimes copied probe input x into its answer; those copied values were wrong."),
            "correction_check": (
                "For every probe, calculate 2*x+1. Before returning, compare the proposed answer with x. If it is just a copy of x, recompute it from the rule."),
            "authority": "non-authoritative feedback from a receipt-verified, owner-scored prior mistake",
        }
        raws = {"no_guidelines": json.dumps(no_payload, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False).encode()}
        if selected:
            raws["selected_guidelines"] = json.dumps(selected_payload,
                sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
            raws["selected_guidelines_with_copy_check"] = json.dumps(
                feedback_payload, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False).encode()
            matched, counts = target._equalize(raws,
                tokenizer=Path("/unused-tokenizer"), model=Path("/unused-model"),
                temp=temp, tokenizer_url=tokenizer_url)
            matched_token_count = max(counts.values())
            if matched_token_count + 2048 > 8192:
                raise ValueError("history_transfer_prompt_context_budget_failed")
            measured_counts = {arm: target._token_count(raw,
                tokenizer=Path("/unused-tokenizer"), model=Path("/unused-model"),
                temp=temp, tokenizer_url=tokenizer_url)
                for arm, raw in matched.items()}
            if set(measured_counts.values()) != {matched_token_count}:
                raise ValueError("history_transfer_prompt_token_match_failed")
            conditions_digest = digest({
                arm: hashlib.sha256(matched[arm]).hexdigest() for arm in matched})
            selected_prompt_arm = ("selected_guidelines" if arm == "rule_only"
                else "selected_guidelines_with_copy_check")
            condition_names = ("no_guidelines", "selected_guidelines")
        else:
            matched = raws
            matched_token_count = target._token_count(matched["no_guidelines"],
                tokenizer=Path("/unused-tokenizer"), model=Path("/unused-model"),
                temp=temp, tokenizer_url=tokenizer_url)
            if matched_token_count + 2048 > 8192:
                raise ValueError("history_transfer_prompt_context_budget_failed")
            conditions_digest = digest({"no_guidelines": hashlib.sha256(
                matched["no_guidelines"]).hexdigest(),
                "selected_policy": "owner_verified_applicability_withheld"})
            condition_names = ("no_guidelines",)
        selector_id = f"history-transfer-{idx:02d}"
        for condition in condition_names:
            prompt_arm = ("no_guidelines" if condition == "no_guidelines"
                else selected_prompt_arm)
            filename = f"{idx:02d}-{condition}.txt"
            (prompt_dir / filename).write_bytes(matched[prompt_arm])
            os.chmod(prompt_dir / filename, 0o600)
            prompt_sha = hashlib.sha256(matched[prompt_arm]).hexdigest()
            calls.append({"sequence": len(calls) + 1,
                "selector_call_id": selector_id,
                "task_digest": task["task_digest"], "condition": condition,
                "prompt_file": filename, "prompt_sha256": prompt_sha,
                "prompt_tokens": matched_token_count,
                "conditions_digest": conditions_digest,
                "request_digest": digest({"task_digest": task["task_digest"],
                    "condition": condition, "prompt_sha256": prompt_sha,
                    "cohort_manifest_digest": manifest["manifest_digest"]}),
                "answer_key_included": False})
        if not selected:
            aliases.append({"selector_call_id": selector_id,
                "condition": "selected_guidelines", "equivalent_to": "no_guidelines",
                "basis": "owner_verified_applicability_withheld"})
        condition_records.append({"selector_call_id": selector_id,
            "task_digest": task["task_digest"], "role": task["role"],
            "certificate_digest": cert["certificate_digest"],
            "projection_digest": projected["projection_digest"],
            "selected": selected})

    if len(calls) != 12 or len(aliases) != 6:
        raise ValueError("history_transfer_frozen_call_roster_invalid")
    source_files = [Path(__file__), Path(target.__file__),
        Path(__file__).with_name("audit_affine_support_owner_receipts.py"),
        Path(__file__).with_name("verified_guideline_applicability.py"),
        Path(__file__).with_name("verified_history_support_evidence.py"),
        Path(__file__).with_name("run_modular_guideline_answer_comparison.py"),
        Path(__file__).with_name("negative_guidance_intervention.py"),
        Path(__file__).parents[1] / "sentientos/rootless_experimental_ollama_epistemic_session.py",
        Path(__file__).parents[1] / "sentientos/governed_local_model_invocation.py",
        Path(__file__).parents[1] / "sentientos/local_model_authority.py",
        Path(__file__).parents[1] / "sentientos/local_runtime_provisioning.py"]
    repo = Path(__file__).resolve().parents[1]
    source_hashes = {path.resolve().relative_to(repo).as_posix():
        hashlib.sha256(path.read_bytes()).hexdigest() for path in source_files}
    body = {
        "schema_version": "sentientos.modular_guideline_answer_protocol:v1",
        "status": "fresh_answer_prompts_frozen_after_support_owner_receipts_verified",
        "experiment_profile": "exploratory_matched_rule_only_vs_receipt_bound_copy_error_feedback",
        "cohort_manifest_digest": manifest["manifest_digest"],
        "support_owner_audit_digest": audit["audit_digest"],
        "source_candidate_digest": candidate["candidate_digest"],
        "source_evidence_digest": packet["evidence_digest"],
        "source_sha256": source_hashes,
        "conditions": ["no_guidelines", "selected_guidelines"],
        "intervention_arm": arm,
        "prior_error_feedback_evidence_digest": feedback_evidence["feedback_evidence_digest"],
        "prior_error_feedback_source_score_digest": recorded_score_digest,
        "prior_error_feedback_source_receipt_audit_digest": recorded_audit_digest,
        "planned_model_call_count": len(calls),
        "task_count": len(tasks), "calls": calls,
        "selected_condition_aliases": aliases,
        "selected_policy": "rule injected only for three positive targets after independent owner verification; exact no-guidelines control on six negatives; feedback arm additionally carries receipt-bound copied-input error",
        "applicability_projection_bindings": condition_records,
        "tokenizer_identity": {"endpoint": tokenizer_url,
            "pid": tokenizer_pid, "n_gpu_layers": 0, "threads": 1},
        "model_manifest_digest": target._MANIFEST_DIGEST,
        "template_digest": target._TEMPLATE_DIGEST,
        "model_context_tokens": 8192, "max_new_tokens": 2048,
        "answer_keys_read": False, "target_outcomes_read": False,
        "candidate_authority": False, "resident_integration": False,
    }
    body["preregistration_digest"] = digest(body)
    write(out / "answer-preregistration.json", body)
    return {"status": body["status"], "answer_root": str(out),
        "intervention_arm": arm,
        "call_count": len(calls), "task_count": len(tasks),
        "selected_alias_count": len(aliases),
        "matched_token_count_per_task": sorted({row["prompt_tokens"] for row in calls}),
        "support_owner_audit_digest": audit["audit_digest"],
        "cohort_manifest_digest": manifest["manifest_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "answer_keys_read": False, "target_outcomes_read": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--answer-root", type=Path, required=True)
    parser.add_argument("--arm", choices=("rule_only", "copy_error_feedback"), required=True)
    parser.add_argument("--tokenizer-url", default="http://127.0.0.1:11436/tokenize")
    parser.add_argument("--tokenizer-pid", type=int, default=1684472)
    args = parser.parse_args()
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(WORKSPACE)
    print(json.dumps(prepare(cohort=args.cohort, answer_root=args.answer_root,
        arm=args.arm,
        tokenizer_url=args.tokenizer_url, tokenizer_pid=args.tokenizer_pid),
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
