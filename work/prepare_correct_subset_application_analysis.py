"""Freeze an analysis plan for the correct-subset application instruction pair."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from work.negative_guidance_intervention import digest


def prepare(preview_path: Path, verification_path: Path) -> dict[str, Any]:
    preview = json.loads(preview_path.read_text(encoding="utf-8"))
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    ablation = preview.get("correct_subset_application_instruction_ablation")
    arms = preview.get("arm_order")
    prompt_digests = preview.get("invocation_prompt_digests")
    if (preview.get("schema_version") !=
            "sentientos.resident_correct_subset_application_prompt_preview:v1"
            or verification.get("schema_version") !=
                "sentientos.correct_subset_application_prompt_preview_verification:v1"
            or verification.get("pair_preview_digest") !=
                preview.get("pair_preview_digest")
            or verification.get("owner_prompt_pair_reconstructed") is not True
            or verification.get("held_out_probe_overlap_verified") is not True
            or verification.get("model_invoked") is not False
            or ablation.get("changed_context_fields") != ["instruction"]
            or ablation.get("hypothesis_count") != 1
            or ablation.get("hypothesis_values_retained") is not False
            or arms not in (["application_instruction_present",
                "application_instruction_omitted"], [
                "application_instruction_omitted",
                "application_instruction_present"])
            or not isinstance(prompt_digests, dict)
            or set(prompt_digests) != set(arms)):
        raise ValueError("correct_subset_application_preview_verification_invalid")
    plan = {
        "schema_version": "sentientos.correct_subset_application_analysis_plan:v1",
        "preflight_report_digest": verification["preflight_report_digest"],
        "owner_pair_preview_digest": preview["pair_preview_digest"],
        "task_digest": preview["task_digest"],
        "task_family_id": preview["task_family_id"],
        "answer_key_digest": preview["answer_key_digest"],
        "probe_count": preview["transfer_probe_count"],
        "arm_order": list(arms),
        "invocation_prompt_digests": dict(prompt_digests),
        "history_record_set_digest": ablation["selected_record_set_digest"],
        "history_record_allowlist_policy": (
            "apply_exact_preview_record_ids_to_both_execution_arms"),
        "intervention": ablation["intervention"],
        "primary_endpoint": (
            "application_instruction_present_minus_omitted_correct_answer_count"),
        "secondary_endpoints": [
            "outcome_counts_by_arm_correct_incorrect_abstained",
            "paired_probe_outcome_transition_counts",
            "answered_confidence_brier_score_by_arm",
            "response_contract_failures"],
        "paired_probe_outcomes": ["correct", "incorrect", "abstained"],
        "malformed_or_missing_arm_policy": (
            "pair_unscorable_no_imputation_or_arm_substitution"),
        "interpretation_limits": [
            "single_frozen_task_pair_descriptive_only",
            "no_inferential_significance_test",
            "fixed_task_family_does_not_test_arbitrary_mapping_learning",
            "no_learning_claim_from_one_pair"],
        "answer_values_retained": False,
        "relation_values_retained": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**plan, "analysis_plan_digest": digest(plan)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = prepare(args.preview, args.verification)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({key: report[key] for key in (
        "schema_version", "analysis_plan_digest", "probe_count",
        "primary_endpoint", "inference_performed", "learning_established")},
        sort_keys=True))


if __name__ == "__main__":
    main()
