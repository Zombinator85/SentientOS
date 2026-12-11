"""Verify an answer-free arm-role plan against frozen evidence.

This audit checks exact method-packet and token-audit bindings, evaluator
source, arm order, prompt freeze, and optional run-receipt bindings. It reads
the induction source packets and token-audit metadata, but never opens target
prompts, model outputs, target probes, or scoring keys.

Run it in the POSIX custody environment; each input must be a mode-0600 file
inside a mode-0700 directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.strict_json import strict_json_loads
from work.negative_guidance_intervention import digest
from sentientos.local_runtime_provisioning import semantic_digest


_ROLES = {
    "no_history": "primary_baseline",
    "raw_experience": "primary_baseline",
    "reflexion": "primary_method",
    "reflexion_check_allow_abstain": "exploratory_reflexion_control",
    "reflexion_answer_check": "exploratory_reflexion_control",
    "reflexion_formula_check_allow_abstain": "exploratory_reflexion_control",
    "expel_insight": "primary_method",
    "autoguide": "primary_method",
    "plugmem_typed": "primary_method",
    "reasoningbank": "primary_method",
}
_EXPECTED_PLAN_DIGEST = (
    "sha256:8b764dd36c3b42b90c62ff9676cd3ac381777d9e37a4613e0e523f8069f5acb9")
_EXPECTED_SOURCE_PACKET_DIGEST = (
    "sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024")
_PRIMARY = [arm for arm, role in _ROLES.items()
    if role in {"primary_baseline", "primary_method"}]
_EXPLORATORY = [arm for arm, role in _ROLES.items()
    if role == "exploratory_reflexion_control"]


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("experience_arm_roles_input_invalid")
    if (os.name == "nt"
            or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or path.parent.is_symlink()
            or path.parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("experience_arm_roles_input_not_private")
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("experience_arm_roles_json_invalid")
    return value


def _verify_plan(plan: dict[str, Any], evaluator: Path) -> list[str]:
    body = dict(plan)
    recorded = body.pop("arm_role_plan_digest", None)
    entries = plan.get("arms")
    expected_entries = [{"arm": arm, "role": role}
        for arm, role in _ROLES.items()]
    if (recorded != digest(body)
            or recorded != _EXPECTED_PLAN_DIGEST
            or plan.get("source_packet_digest")
                != _EXPECTED_SOURCE_PACKET_DIGEST
            or plan.get("schema_version")
                != "sentientos.experience_induction_arm_role_plan:v2"
            or plan.get("target_score_schema_version")
                != "sentientos.experience_induction_target_score:v5"
            or plan.get("target_behavior_summary_schema_version")
                != "sentientos.experience_induction_target_behavior_summary:v3"
            or plan.get("supersedes_arm_role_plan_digest")
                != "sha256:f81c59e552e2b55640a613c7ef7e30fa09db7061f5cc8d8cce7962ebece5920a"
            or plan.get("status") != "answer_free_arm_roles_frozen"
            or entries != expected_entries
            or plan.get("primary_arms") != _PRIMARY
            or plan.get("exploratory_arms") != _EXPLORATORY
            or plan.get("answer_keys_included") is not False
            or plan.get("target_probes_included") is not False
            or plan.get("inference_performed") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("candidate_authority") is not False
            or plan.get("resident_integration") is not False
            or not evaluator.is_file()
            or evaluator.is_symlink()
            or "sha256:" + hashlib.sha256(evaluator.read_bytes()).hexdigest()
                != plan.get("target_evaluator_sha256")):
        raise ValueError("experience_arm_role_plan_invalid")
    return [entry["arm"] for entry in entries]


def _verify_method_bindings(plan: dict[str, Any], packet_dir: Path,
        prompt_audit_path: Path) -> tuple[str, str]:
    """Bind the frozen plan to the exact packets and their token audit."""
    from work.audit_token_matched_experience_induction_packets import (
        _read_method_packets, _verify_packet,
    )
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )

    packets = _read_method_packets(packet_dir)
    actual_packet_digests: dict[str, str] = {}
    packet_prompts: dict[str, bytes] = {}
    source_digests: set[str] = set()
    source_case_digests: set[str] = set()
    source_audit_digests: set[str] = set()
    for method, packet in packets.items():
        source, encoded_request = _verify_packet(packet, method=method)
        actual_packet_digests[method] = packet["method_packet_digest"]
        packet_prompts[method] = encoded_request
        source_digests.add(source["source_packet_digest"])
        source_case_digests.add(source["source_cases_digest"])
        source_audit_digests.add(packet["source_verification_audit_digest"])
    if (len(source_digests) != 1
            or len(source_case_digests) != 1
            or len(source_audit_digests) != 1
            or actual_packet_digests != plan.get("method_packet_digests")
            or next(iter(source_digests)) != plan.get("source_packet_digest")):
        raise ValueError("experience_arm_role_method_packet_binding_invalid")

    prompt_audit = _read(prompt_audit_path)
    body = dict(prompt_audit)
    audit_digest = body.pop("audit_digest", None)
    rows = prompt_audit.get("methods")
    template_digest = prompt_audit.get("template_digest")
    expected_prompt_digests: dict[str, str] = {}
    expected_prompt_bytes: dict[str, int] = {}
    if isinstance(template_digest, str):
        for method, encoded_request in packet_prompts.items():
            rendered = _render_pinned_hermes_prompt(
                template_digest=template_digest, system_content=b"",
                user_content=encoded_request)
            expected_prompt_bytes[method] = len(rendered)
            expected_prompt_digests[method] = "sha256:" + hashlib.sha256(
                rendered).hexdigest()
    row_methods = ([row.get("method") for row in rows
        if isinstance(row, dict)] if isinstance(rows, list) else [])
    model_context_tokens = prompt_audit.get("model_context_tokens")
    generation_reserve_tokens = prompt_audit.get(
        "generation_reserve_tokens")
    common_input_token_count = prompt_audit.get("common_input_token_count")
    if (audit_digest != digest(body)
            or audit_digest != plan.get("prompt_audit_digest")
            or prompt_audit.get("status")
                != "same_source_and_pinned_prompt_token_parity_verified"
            or prompt_audit.get("schema_version")
                != "sentientos.experience_induction_prompt_audit:v1"
            or prompt_audit.get("renderer") != "ollama_hermes_single_user_v1"
            or prompt_audit.get("source_packet_digest")
                != plan.get("source_packet_digest")
            or prompt_audit.get("source_cases_digest")
                != next(iter(source_case_digests))
            or prompt_audit.get("source_verification_audit_digest")
                != next(iter(source_audit_digests))
            or prompt_audit.get("target_probes_included") is not False
            or prompt_audit.get("answer_keys_included") is not False
            or prompt_audit.get("inference_performed") is not False
            or prompt_audit.get("authority") is not False
            or prompt_audit.get("resident_integration") is not False
            or type(common_input_token_count) is not int
            or common_input_token_count < 0
            or type(model_context_tokens) is not int
            or type(generation_reserve_tokens) is not int
            or generation_reserve_tokens <= 0
            or common_input_token_count + generation_reserve_tokens
                > model_context_tokens
            or not isinstance(rows, list)
            or prompt_audit.get("method_count") != len(packets)
            or any(not isinstance(method, str) for method in row_methods)
            or set(row_methods) != set(packets)
            or len(set(row_methods)) != len(packets)
            or len(rows) != len(packets)
            or any(set(row) != {"method", "prompt_digest",
                    "prompt_utf8_bytes", "token_count"}
                or type(row.get("prompt_utf8_bytes")) is not int
                or row["prompt_utf8_bytes"] != expected_prompt_bytes.get(
                    row.get("method"))
                or type(row.get("token_count")) is not int
                or row["token_count"] != common_input_token_count
                or not isinstance(row.get("prompt_digest"), str)
                or row["prompt_digest"] != expected_prompt_digests.get(
                    row.get("method"))
                for row in rows if isinstance(row, dict))
            or any(not isinstance(row, dict) for row in rows)):
        raise ValueError("experience_arm_role_prompt_audit_binding_invalid")
    return audit_digest, digest(actual_packet_digests)


def audit(*, plan_path: Path, evaluator_path: Path,
        method_packet_dir: Path,
        prompt_audit_path: Path,
        freeze_path: Path | None = None,
        run_receipt_path: Path | None = None,
        score_report_path: Path | None = None,
        behavior_summary_path: Path | None = None) -> dict[str, Any]:
    plan = _read(plan_path)
    arm_order = _verify_plan(plan, evaluator_path)
    prompt_audit_digest, method_packet_set_digest = _verify_method_bindings(
        plan, method_packet_dir, prompt_audit_path)
    freeze_digest = None
    run_digest = None
    role_results: dict[str, list[dict[str, Any]]] | None = None
    score = None
    if freeze_path is not None:
        freeze = _read(freeze_path)
        body = dict(freeze)
        freeze_digest = body.pop("freeze_digest", None)
        prompt_digests = freeze.get("rendered_prompt_digests")
        if (freeze_digest != digest(body)
                or freeze.get("schema_version")
                    != "sentientos.experience_induction_target_freeze:v4"
                or freeze.get("status")
                    != "ten_arm_target_prompts_frozen_answer_key_unread"
                or freeze.get("arms") != arm_order
                or freeze.get("arm_order") != arm_order
                or freeze.get("source_packet_digest")
                    != _EXPECTED_SOURCE_PACKET_DIGEST
                or not isinstance(prompt_digests, dict)
                or set(prompt_digests) != set(arm_order)
                or any(not isinstance(value, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None
                    for value in prompt_digests.values())
                or freeze.get("answer_key_read") is not False
                or freeze.get("inference_performed") is not False
                or freeze.get("candidate_authority") is not False
                or freeze.get("resident_integration") is not False):
            raise ValueError("experience_arm_role_freeze_binding_invalid")
    if run_receipt_path is not None:
        if freeze_digest is None:
            raise ValueError("experience_arm_role_run_requires_freeze")
        receipt = _read(run_receipt_path)
        body = dict(receipt)
        run_digest = body.pop("run_digest", None)
        if (run_digest != semantic_digest(body)
                or receipt.get("status") != "all_ten_target_calls_completed"
                or receipt.get("freeze_digest") != freeze_digest
                or receipt.get("source_packet_digest")
                    != _EXPECTED_SOURCE_PACKET_DIGEST
                or receipt.get("arms") != arm_order
                or receipt.get("planned_call_count") != len(arm_order)
                or receipt.get("answer_key_read") is not False
                or receipt.get("scoring_performed") is not False
                or receipt.get("candidate_authority") is not False
                or receipt.get("resident_integration") is not False):
            raise ValueError("experience_arm_role_run_binding_invalid")
    if score_report_path is not None:
        if run_digest is None:
            raise ValueError("experience_arm_role_score_requires_run_receipt")
        score = _read(score_report_path)
        body = dict(score)
        score_digest = body.pop("score_digest", None)
        rows = score.get("arms")
        if (score_digest != semantic_digest(body)
                or score.get("schema_version")
                    != "sentientos.experience_induction_target_score:v5"
                or score.get("status")
                    != "ten_arm_target_scored_after_receipt_verification"
                or score.get("run_digest") != run_digest
                or score.get("target_task_digest")
                    != receipt.get("target_task_digest")
                or score.get("answer_key_opened_after_receipt_verification") is not True
                or score.get("heldout_block_consumed") is not True
                or score.get("candidate_authority") is not False
                or score.get("resident_integration") is not False
                or not isinstance(rows, list)
                or [row.get("arm") if isinstance(row, dict) else None
                    for row in rows] != arm_order):
            raise ValueError("experience_arm_role_score_binding_invalid")
        role_results = {"primary": [], "exploratory": []}
        for row in rows:
            arm = row["arm"]
            correct = row.get("correct_count")
            answered = row.get("answered_count")
            abstained = row.get("abstained_count")
            probes = row.get("probe_count")
            input_copy_count = row.get("input_copy_count")
            wrong_input_copy_count = row.get("wrong_input_copy_count")
            correct_input_copy_count = row.get("correct_input_copy_count")
            score_row_digest = row.get("score_digest")
            if (type(correct) is not int or type(answered) is not int
                    or type(abstained) is not int or type(probes) is not int
                    or probes != 12 or not 0 <= correct <= answered <= probes
                    or answered + abstained != probes
                    or type(input_copy_count) is not int
                    or type(wrong_input_copy_count) is not int
                    or type(correct_input_copy_count) is not int
                    or not 0 <= wrong_input_copy_count <= input_copy_count <= answered
                    or wrong_input_copy_count + correct_input_copy_count
                        != input_copy_count
                    or not isinstance(score_row_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}",
                        score_row_digest) is None
                    or not isinstance(row.get("status"), str)):
                raise ValueError("experience_arm_role_score_row_invalid")
            role_results["exploratory" if arm in _EXPLORATORY
                else "primary"].append({
                    "arm": arm,
                    "role": _ROLES[arm],
                    "status": row.get("status"),
                    "correct_count": correct,
                    "answered_count": answered,
                    "abstained_count": abstained,
                    "probe_count": probes,
                    "input_copy_count": input_copy_count,
                    "wrong_input_copy_count": wrong_input_copy_count,
                    "correct_input_copy_count": correct_input_copy_count,
                    "score_digest": score_row_digest,
                })
    if behavior_summary_path is not None:
        if score is None or role_results is None:
            raise ValueError("experience_arm_role_behavior_requires_score_report")
        behavior = _read(behavior_summary_path)
        body = dict(behavior)
        behavior_digest = body.pop("summary_digest", None)
        rows = behavior.get("arms")
        if (behavior_digest != digest(body)
                or behavior.get("schema_version")
                    != "sentientos.experience_induction_target_behavior_summary:v3"
                or behavior.get("status") != "receipt_bound_aggregate_behavior_summary"
                or behavior.get("run_digest") != run_digest
                or behavior.get("score_digest") != score.get("score_digest")
                or behavior.get("probe_values_included") is not False
                or behavior.get("answer_vectors_included") is not False
                or behavior.get("answer_key_read") is not False
                or behavior.get("candidate_authority") is not False
                or behavior.get("resident_integration") is not False
                or behavior.get("invocation_receipt_verification_posture")
                    != "all_persisted_call_receipts_independently_verified"
                or behavior.get("arm_count") != len(arm_order)
                or not isinstance(rows, list)
                or [row.get("arm") if isinstance(row, dict) else None
                    for row in rows] != arm_order):
            raise ValueError("experience_arm_role_behavior_binding_invalid")
        behavior_by_arm = {row["arm"]: row for row in rows}
        for role in ("primary", "exploratory"):
            for row in role_results[role]:
                evidence = behavior_by_arm[row["arm"]]
                input_copy_count = evidence.get("input_copy_count")
                wrong_input_copy_count = evidence.get("wrong_input_copy_count")
                correct_input_copy_count = evidence.get(
                    "correct_input_copy_count")
                consistency_count = evidence.get(
                    "best_single_integer_affine_consistency_count")
                if (type(input_copy_count) is not int
                        or type(wrong_input_copy_count) is not int
                        or type(correct_input_copy_count) is not int
                        or type(consistency_count) is not int
                        or not 0 <= input_copy_count <= row["answered_count"]
                        or not 0 <= wrong_input_copy_count <= input_copy_count
                        or wrong_input_copy_count + correct_input_copy_count
                            != input_copy_count
                        or not 0 <= consistency_count <= row["answered_count"]
                        or evidence.get("correct_count") != row["correct_count"]
                        or evidence.get("answered_count") != row["answered_count"]
                        or evidence.get("abstained_count") != row["abstained_count"]
                        or input_copy_count != row["input_copy_count"]
                        or wrong_input_copy_count != row["wrong_input_copy_count"]
                        or correct_input_copy_count != row[
                            "correct_input_copy_count"]
                        or not isinstance(evidence.get("answer_vector_digest"), str)
                        or re.fullmatch(r"sha256:[0-9a-f]{64}",
                            evidence["answer_vector_digest"]) is None):
                    raise ValueError("experience_arm_role_behavior_row_invalid")
                row["input_copy_count"] = input_copy_count
                row["wrong_input_copy_count"] = wrong_input_copy_count
                row["correct_input_copy_count"] = correct_input_copy_count
                row["best_single_integer_affine_consistency_count"] = (
                    consistency_count)
                row["answer_vector_digest"] = evidence["answer_vector_digest"]
    return {
        "status": "experience_induction_arm_roles_verified",
        "arm_role_plan_digest": plan["arm_role_plan_digest"],
        "source_packet_digest": plan["source_packet_digest"],
        "prompt_audit_digest": prompt_audit_digest,
        "method_packet_set_digest": method_packet_set_digest,
        "primary_arm_count": len(_PRIMARY),
        "exploratory_arm_count": len(_EXPLORATORY),
        "primary_arms": _PRIMARY,
        "exploratory_arms": _EXPLORATORY,
        "freeze_digest": freeze_digest,
        "run_digest": run_digest,
        "scored_results_by_role": role_results,
        "behavior_summary_digest": (behavior_digest
            if behavior_summary_path is not None else None),
        "scoring_key_file_read_by_audit": False,
        "scoring_already_completed_upstream": score_report_path is not None,
        "target_probes_read": False,
        "model_outputs_read": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm-role-plan", type=Path, required=True)
    parser.add_argument("--target-evaluator", type=Path, required=True)
    parser.add_argument("--method-packet-dir", type=Path, required=True)
    parser.add_argument("--prompt-audit", type=Path, required=True)
    parser.add_argument("--freeze", type=Path)
    parser.add_argument("--run-receipt", type=Path)
    parser.add_argument("--score-report", type=Path)
    parser.add_argument("--behavior-summary", type=Path)
    args = parser.parse_args()
    try:
        result = audit(plan_path=args.arm_role_plan,
            evaluator_path=args.target_evaluator,
            method_packet_dir=args.method_packet_dir,
            prompt_audit_path=args.prompt_audit,
            freeze_path=args.freeze, run_receipt_path=args.run_receipt,
            score_report_path=args.score_report,
            behavior_summary_path=args.behavior_summary)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"status": "invalid", "reason": str(exc)},
            sort_keys=True, separators=(",", ":")))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
