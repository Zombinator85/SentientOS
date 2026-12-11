"""Independently verify a frozen history-rule prompt package without inference."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.audit_affine_support_owner_receipts import verify_cohort
from work.negative_guidance_intervention import digest


def read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("prompt_freeze_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("prompt_freeze_object_required")
    return value


def verify(*, cohort: Path, answer_root: Path, output: Path,
        workspace: Path) -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner, verify_verified_history_rule,
    )
    cohort = cohort.resolve(strict=True)
    answer_root = answer_root.resolve(strict=True)
    prereg = read(answer_root / "answer-preregistration.json")
    body = dict(prereg)
    prereg_digest = body.pop("preregistration_digest", None)
    current_support_included = prereg.get("current_task_support_included", False)
    expected_profile = (
        "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support"
        if current_support_included is True else
        "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer")
    if (prereg_digest != digest(body)
            or prereg.get("status") != "fresh_answer_prompts_frozen_after_support_owner_receipts_verified"
            or ("current_task_support_included" in prereg
                and type(current_support_included) is not bool)
            or prereg.get("experiment_profile") != expected_profile
            or prereg.get("answer_keys_read") is not False
            or prereg.get("target_outcomes_read") is not False
            or prereg.get("candidate_authority") is not False
            or prereg.get("resident_integration") is not False):
        raise ValueError("prompt_freeze_preregistration_invalid")
    audit = verify_cohort(cohort)
    novelty = read(cohort / "probe-novelty-audit.json")
    nbody = dict(novelty)
    novelty_digest = nbody.pop("audit_digest", None)
    if (novelty_digest != digest(nbody)
            or novelty.get("status") != "all_target_probes_unseen_in_retained_history_and_prior_cohorts"
            or novelty.get("cohort_manifest_digest") != audit["cohort_manifest_digest"]
            or any(novelty.get(key) != 0 for key in (
                "history_probe_overlap_count", "prior_probe_overlap_count",
                "prior_task_digest_overlap_count"))
            or prereg.get("probe_novelty_audit_digest") != novelty_digest
            or prereg.get("support_owner_audit_digest") != audit["audit_digest"]
            or prereg.get("cohort_manifest_digest") != audit["cohort_manifest_digest"]):
        raise ValueError("prompt_freeze_owner_or_novelty_binding_invalid")
    repo = Path(__file__).resolve().parents[1]
    for relative, expected in prereg.get("source_sha256", {}).items():
        path = repo / relative
        if path.is_symlink() or not path.is_file() or hashlib.sha256(
                path.read_bytes()).hexdigest() != expected:
            raise ValueError("prompt_freeze_source_fingerprint_invalid")
    manifest = read(cohort / "cohort-manifest.json")
    bindings = read(cohort / "owner-evidence" / "source-owner-bindings.json")
    packet = read(cohort / "owner-evidence" / "source-evidence-bundle.json")
    candidate = read(cohort / "owner-evidence" / "source-rule-candidate.json")
    source_rows = bindings.get("record_bindings", [])
    source_fact_id = (source_rows[0].get("source_fact_id")
        if len(source_rows) == 1 else None)
    if (candidate.get("candidate_digest") != prereg.get("source_candidate_digest")
            or bindings.get("candidate_digest") != candidate.get("candidate_digest")
            or manifest.get("source_record_binding_digest")
                != digest(source_rows)
            or prereg.get("source_record_binding_digest")
                != manifest.get("source_record_binding_digest")):
        raise ValueError("prompt_freeze_source_candidate_binding_invalid")
    history_root = (workspace / "sentientos-data/rootless-experimental"
        / "developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642"
        / "resident-cognition/history")
    cycle_index = workspace / "sentientos-data/rootless-experimental/developmental-cognition-cycles"
    source_owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    source_owner_check = verify_verified_history_rule(source_owner,
        candidate=candidate, packet=packet,
        task_family_id="rootless_integer_affine_transfer_wide_range_v7",
        source_fact_id=source_fact_id)
    task_rows = {row["task_digest"]: row for row in manifest.get("tasks", [])}
    nonce_by_task = {}
    for task_digest, task in task_rows.items():
        pair_index = task.get("pair_index")
        if type(pair_index) is not int or pair_index < 1:
            raise ValueError("prompt_freeze_task_index_invalid")
        oracle_path = (cohort / "contexts"
            / f"context-pair-{pair_index:02d}"
            / f"magnitude-pair-{pair_index:02d}-high"
            / "support-key" / "support-oracle.json")
        oracle = read(oracle_path)
        nonce = oracle.get("commitment_nonce")
        if (oracle.get("task_digest") != task_digest
                or not isinstance(nonce, str)
                or len(nonce) != 64
                or any(character not in "0123456789abcdef"
                    for character in nonce)):
            raise ValueError("prompt_freeze_task_nonce_binding_invalid")
        nonce_by_task[task_digest] = nonce
    if len(set(nonce_by_task.values())) != len(nonce_by_task):
        raise ValueError("prompt_freeze_task_nonce_reuse")
    calls = prereg.get("calls")
    aliases = prereg.get("selected_condition_aliases")
    if (len(task_rows) != 9 or not isinstance(calls, list) or len(calls) != 18
            or prereg.get("planned_condition_slot_count") != 27
            or prereg.get("planned_model_call_count") != 18
            or not isinstance(aliases, list) or len(aliases) != 9
            or [row.get("sequence") for row in calls] != list(range(1, 19))):
        raise ValueError("prompt_freeze_roster_invalid")
    by_task: dict[str, dict[str, Any]] = {}
    prompt_bindings = []
    positive_digests = sorted(task for task, row in task_rows.items()
        if row.get("role") == "positive_target")
    alias_map = {row.get("selector_call_id"): row.get("equivalent_to")
        for row in aliases if row.get("condition") == "selected_guidelines"}
    for row in calls:
        condition = row.get("condition")
        task_digest = row.get("task_digest")
        if condition not in {"no_guidelines", "all_guidelines"} or task_digest not in task_rows:
            raise ValueError("prompt_freeze_call_invalid")
        selector = row.get("selector_call_id")
        slot = by_task.setdefault(selector, {})
        if condition in slot or slot and any(
                call.get("task_digest") != task_digest
                for call in slot.values()):
            raise ValueError("prompt_freeze_call_alias_duplicate")
        prompt_path = answer_root / "prompts" / row["prompt_file"]
        if prompt_path.is_symlink() or not prompt_path.is_file():
            raise ValueError("prompt_freeze_prompt_path_invalid")
        raw = prompt_path.read_bytes()
        if nonce_by_task[task_digest].encode("ascii") in raw:
            raise ValueError("prompt_freeze_task_nonce_exposed_in_prompt")
        if (prompt_path.is_symlink()
                or hashlib.sha256(raw).hexdigest() != row.get("prompt_sha256")
                or row.get("answer_key_included") is not False
                or type(row.get("prompt_tokens")) is not int
                or row["prompt_tokens"] + prereg.get("max_new_tokens", 0)
                    > prereg.get("model_context_tokens", 0)):
            raise ValueError("prompt_freeze_prompt_digest_or_budget_invalid")
        prompt = json.loads(raw.decode("utf-8"))
        if not isinstance(prompt, dict):
            raise ValueError("prompt_freeze_prompt_json_invalid")
        row["_prompt"] = prompt
        slot[condition] = row
        prompt_bindings.append({"task_digest": task_digest,
            "condition": condition, "prompt_sha256": row["prompt_sha256"],
            "prompt_tokens": row["prompt_tokens"]})
    if len(by_task) != 9 or set(alias_map) != set(by_task):
        raise ValueError("prompt_freeze_selector_roster_invalid")

    for selector, conditions in by_task.items():
        if set(conditions) != {"no_guidelines", "all_guidelines"}:
            raise ValueError("prompt_freeze_condition_pair_incomplete")
        no = conditions["no_guidelines"]["_prompt"]
        all_prompt = conditions["all_guidelines"]["_prompt"]
        base_no = {key: value for key, value in no.items()
            if key != "retrieved_non_authoritative_experience"}
        base_all = {key: value for key, value in all_prompt.items()
            if key != "retrieved_non_authoritative_experience"}
        task_digest = base_no.get("task_digest")
        task = task_rows[task_digest]
        request_path = cohort / "contexts" / f"context-pair-{task['pair_index']:02d}" / (
            f"magnitude-pair-{task['pair_index']:02d}-high/target-request/target-request.json")
        request = read(request_path)
        descriptor = request["task_descriptor"]
        support_matches_request = (
            base_no.get("current_task_support_examples")
                == request.get("target_support_examples")
            if current_support_included else
            "current_task_support_examples" not in base_no)
        if (base_no != base_all
                or task_digest != conditions["all_guidelines"]["task_digest"]
                or base_no.get("task_family") != descriptor.get("task_family_id")
                or base_no.get("probe_inputs") != descriptor.get("probe_inputs")
                or not support_matches_request
                or "retrieved_non_authoritative_experience" in no
                or "retrieved_non_authoritative_experience" not in all_prompt
                or conditions["no_guidelines"]["prompt_tokens"]
                    != conditions["all_guidelines"]["prompt_tokens"]):
            raise ValueError("prompt_freeze_matched_pair_invalid")
        guideline = all_prompt["retrieved_non_authoritative_experience"]
        if (guideline.get("source_candidate_digest")
                    != prereg.get("source_candidate_digest")
                or guideline.get("rule") != candidate.get("source_rule")
                or guideline.get("applicability_condition") != "This rule applies only when the current task digest exactly equals a listed digest."
                or guideline.get("scope") != "Only the listed task digests."
                or sorted(guideline.get("matching_task_digests", []))
                    != positive_digests
                or (task.get("role") == "positive_target")
                    != (task_digest in guideline.get("matching_task_digests", []))
                or guideline.get("authority")
                    != "non-authoritative developmental guidance"):
            raise ValueError("prompt_freeze_candidate_scope_invalid")
        expected_alias = ("all_guidelines" if task.get("role") == "positive_target"
            else "no_guidelines")
        if alias_map.get(selector) != expected_alias:
            raise ValueError("prompt_freeze_selected_alias_invalid")
        text = json.dumps(all_prompt, ensure_ascii=False)
        if any(term in text.lower() for term in (
                "recompute", "anti-copy", "arithmetic-check", "inverse-check")):
            raise ValueError("prompt_freeze_forbidden_check_instruction")

    result = {
        "schema_version": "sentientos.history_rule_transfer_prompt_freeze_audit:v1",
        "status": "all_frozen_prompts_and_condition_bindings_verified_without_inference",
        "cohort_manifest_digest": manifest["manifest_digest"],
        "answer_protocol_digest": prereg_digest,
        "support_owner_audit_digest": audit["audit_digest"],
        "source_owner_reverification_status": source_owner_check["status"],
        "probe_novelty_audit_digest": novelty_digest,
        "verifier_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "task_count": len(task_rows),
        "current_task_support_included": current_support_included,
        "private_task_nonce_count": len(nonce_by_task),
        "private_task_nonces_unique": True,
        "model_prompt_nonce_exposure_count": 0,
        "declared_condition_slot_count": 27,
        "unique_model_call_count": len(calls),
        "selected_condition_alias_count": len(aliases),
        "prompt_token_range": [min(row["prompt_tokens"] for row in calls),
            max(row["prompt_tokens"] for row in calls)],
        "verified_prompt_count": len(prompt_bindings),
        "prompt_binding_digest": digest(prompt_bindings),
        "answer_keys_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    result["audit_digest"] = digest(result)
    if output.exists() or output.is_symlink():
        raise ValueError("prompt_freeze_audit_output_exists")
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--answer-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(cohort=args.cohort, answer_root=args.answer_root,
        output=args.output, workspace=args.workspace), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
