"""Bind the frozen history-rule prompt packet to its verified support cohort.

This creates only the answer-free preregistration expected by the governed
Hermes answer runner. It verifies the support-owner receipts, prompt digests,
token counts, and tokenizer process identity; it never opens scoring keys.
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

from work.audit_token_matched_representation_prompts import (
    _render_pinned_hermes_prompt,
)
from work.experience_induction_target_evaluation import _token_count
from work.negative_guidance_intervention import digest
from work.run_modular_rule_application_cohort import _tokenizer_identity
from work.audit_affine_support_owner_receipts import verify_cohort


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("history_answer_prereg_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("history_answer_prereg_json_invalid")
    return value


def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _write_new(path: Path, value: dict[str, Any]) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def prepare(*, answer_root: Path, cohort: Path, repository: Path,
        tokenizer_url: str, tokenizer_pid: int) -> dict[str, Any]:
    answer_root = answer_root.resolve(strict=True)
    cohort = cohort.resolve(strict=True)
    repository = repository.resolve(strict=True)
    freeze = _read(answer_root / "prompt-freeze.json")
    body = dict(freeze)
    recorded_freeze = body.pop("prompt_freeze_digest", None)
    if (recorded_freeze != digest(body)
            or freeze.get("schema_version")
                != "sentientos.history_rule_response_prompt_freeze:v2"
            or freeze.get("status")
                != "owner_bound_response_conditions_token_matched_frozen_before_inference"
            or freeze.get("planned_unique_model_calls") != 14
            or freeze.get("token_counts_measured") is not True
            or freeze.get("answer_keys_read") is not False
            or freeze.get("target_outputs_read") is not False
            or freeze.get("model_inference_performed") is not False
            or freeze.get("candidate_authority") is not False
            or freeze.get("resident_integration") is not False):
        raise ValueError("history_answer_prompt_freeze_invalid")
    if (answer_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or (answer_root / "prompts").stat().st_mode
                & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_answer_prompt_root_not_private")

    owner_audit = verify_cohort(cohort)
    if (owner_audit.get("cohort_manifest_digest")
            != freeze.get("cohort_manifest_digest")
            or owner_audit.get("status")
                != "all_support_owner_receipts_verified"
            or owner_audit.get("probe_scoring_keys_opened") is not False
            or owner_audit.get("heldout_probe_outputs_read") is not False):
        raise ValueError("history_answer_support_owner_binding_invalid")

    tokenizer = freeze.get("tokenizer", {})
    identity = _tokenizer_identity(tokenizer_url, tokenizer_pid)
    if (identity.get("model_sha256") != tokenizer.get("model_blob_sha256")
            or identity.get("gpu_layers") != 0
            or identity.get("cpu_threads") != 1):
        raise ValueError("history_answer_tokenizer_identity_mismatch")

    calls = freeze.get("calls")
    if (not isinstance(calls, list) or len(calls) != 14
            or [row.get("sequence") for row in calls]
                != list(range(1, 15))):
        raise ValueError("history_answer_call_roster_invalid")
    runner_calls = []
    prompt_root = answer_root / "prompts"
    for row in calls:
        path = prompt_root / row["prompt_file"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("history_answer_prompt_path_invalid")
        raw = path.read_bytes()
        if (_sha(path) != row.get("prompt_sha256")
                or row.get("answer_key_included") is not False):
            raise ValueError("history_answer_prompt_binding_invalid")
        rendered = _render_pinned_hermes_prompt(
            template_digest=tokenizer.get("template_digest"),
            system_content=b"", user_content=raw)
        if hashlib.sha256(rendered).hexdigest() != row.get(
                "rendered_prompt_sha256", "").removeprefix("sha256:"):
            raise ValueError("history_answer_rendered_prompt_binding_invalid")
        count = _token_count(raw,
            tokenizer=repository.parent / "unused-tokenizer.exe",
            model=repository.parent / "unused-model.gguf",
            temp=prompt_root, tokenizer_url=tokenizer_url)
        if (count != row.get("prompt_tokens")
                or count + freeze["generation_reserve_tokens"]
                    > freeze["model_context_tokens"]):
            raise ValueError("history_answer_prompt_token_count_mismatch")
        runner_row = dict(row)
        runner_row["prompt_sha256"] = row["prompt_sha256"].removeprefix(
            "sha256:")
        runner_calls.append(runner_row)
    if _tokenizer_identity(tokenizer_url, tokenizer_pid) != identity:
        raise ValueError("history_answer_tokenizer_process_changed")

    source_files = (
        "work/prepare_history_rule_response_inference.py",
        "work/token_match_history_rule_response_prompts.py",
        "work/run_modular_guideline_answer_comparison.py",
        "work/score_modular_guideline_answer_comparison.py",
        "work/experience_induction_target_evaluation.py",
        "work/audit_affine_support_owner_receipts.py",
        "work/negative_guidance_intervention.py",
        "work/run_modular_rule_application_cohort.py",
        "sentientos/rootless_experimental_ollama_epistemic_session.py",
        "sentientos/governed_local_model_invocation.py",
        "sentientos/local_model_authority.py",
        "sentientos/local_runtime_provisioning.py",
        "sentientos/developmental_model_replacement_experiment.py",
    )
    source_hashes = {name: hashlib.sha256(
        (repository / name).read_bytes()).hexdigest()
        for name in source_files}
    prereg = {
        "schema_version": "sentientos.modular_guideline_answer_preregistration:v1",
        "status": "fresh_answer_prompts_frozen_after_support_owner_receipts_verified",
        "prompt_freeze_digest": recorded_freeze,
        "cohort_manifest_digest": owner_audit["cohort_manifest_digest"],
        "support_owner_audit_digest": owner_audit["audit_digest"],
        "applicability_reference_digest": freeze[
            "applicability_reference_digest"],
        "candidate_digest": freeze["candidate_digest"],
        "conditions": ["no_guidelines", "all_guidelines"],
        "selected_condition_aliases": freeze["selected_condition_aliases"],
        "planned_model_call_count": len(calls),
        "calls": runner_calls,
        "tokenizer_identity": identity,
        "source_sha256": source_hashes,
        "answer_keys_read": False,
        "target_outcomes_read": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    prereg["preregistration_digest"] = digest(prereg)
    _write_new(answer_root / "answer-preregistration.json", prereg)
    return {
        "status": prereg["status"],
        "preregistration_digest": prereg["preregistration_digest"],
        "support_owner_audit_digest": owner_audit["audit_digest"],
        "call_count": len(calls),
        "answer_keys_read": False,
        "model_inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer-root", type=Path, required=True)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--tokenizer-url", required=True)
    parser.add_argument("--tokenizer-pid", type=int, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(answer_root=args.answer_root, cohort=args.cohort,
        repository=args.repository, tokenizer_url=args.tokenizer_url,
        tokenizer_pid=args.tokenizer_pid), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
