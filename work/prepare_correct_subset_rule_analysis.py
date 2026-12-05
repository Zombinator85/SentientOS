"""Freeze a descriptive scoring plan for the correct-subset rule pair."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.preflight_resident_historical_examples_pair import (
    verify_preflight_report,
)
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import digest


def prepare(preview_path: Path, verification_path: Path, source_cycle: Path,
        journal_root: Path) -> dict[str, Any]:
    preview = json.loads(preview_path.read_text(encoding="utf-8"))
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    if (preview.get("schema_version") !=
            "sentientos.resident_correct_subset_rule_prompt_preview:v1"
            or preview.get("cycle_root_id") != source_cycle.name
            or verification.get("schema_version") !=
                "sentientos.correct_subset_rule_prompt_preview_verification:v1"
            or verification.get("pair_preview_digest") !=
                preview.get("pair_preview_digest")
            or verification.get("owner_prompt_pair_reconstructed") is not True
            or verification.get("held_out_probe_overlap_verified") is not True
            or verification.get("model_invoked") is not False):
        raise ValueError("correct_subset_rule_preview_verification_invalid")
    task = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(journal_root)).load_private_task_plan(
            task_digest=preview["task_digest"],
            task_plan_digest=preview["private_task_plan_digest"])
    descriptor = task.public_descriptor()
    specification = task.specification()
    probes = descriptor.get("probe_inputs")
    ablation = preview.get("correct_subset_affine_rule_ablation")
    arms = preview.get("arm_order")
    prompt_digests = preview.get("invocation_prompt_digests")
    if (descriptor.get("task_digest") != preview.get("task_digest")
            or descriptor.get("task_family_id") != preview.get("task_family_id")
            or not isinstance(probes, list) or len(probes) != 12
            or any(type(value) is not int for value in probes)
            or type(specification.get("multiplier")) is not int
            or type(specification.get("offset")) is not int
            or arms not in (["correct_subset_rule_present",
                "correct_subset_rule_omitted"], [
                "correct_subset_rule_omitted", "correct_subset_rule_present"])
            or not isinstance(prompt_digests, dict)
            or set(prompt_digests) != set(arms)
            or not isinstance(ablation, dict)
            or ablation.get("removed_hypothesis_count") != 1
            or ablation.get("examples_unchanged") is not True
            or ablation.get("accumulated_strategy_unchanged") is not True
            or ablation.get("per_record_strategies_unchanged") is not True
            or ablation.get("hypothesis_values_retained") is not False):
        raise ValueError("correct_subset_rule_analysis_source_invalid")
    plan = {
        "schema_version": "sentientos.correct_subset_rule_analysis_plan:v2",
        "preflight_report_digest": verification["preflight_report_digest"],
        "owner_pair_preview_digest": preview["pair_preview_digest"],
        "task_digest": preview["task_digest"],
        "task_family_id": preview["task_family_id"],
        "answer_key_digest": preview["answer_key_digest"],
        "probe_count": len(probes),
        "arm_order": list(arms),
        "invocation_prompt_digests": dict(prompt_digests),
        "history_record_set_digest": ablation["selected_record_set_digest"],
        "history_record_allowlist_policy": (
            "apply_exact_preview_record_ids_to_both_execution_arms"),
        "removed_hypothesis_count": ablation["removed_hypothesis_count"],
        "primary_endpoint": (
            "correct_subset_rule_present_minus_omitted_correct_answer_count"),
        "secondary_endpoints": [
            "outcome_counts_by_arm_correct_incorrect_abstained",
            "paired_probe_outcome_transition_counts",
            "answered_confidence_brier_score_by_arm",
            "response_v2_reported_relation_oracle_agreement_and_answer_consistency",
        ],
        "paired_probe_outcomes": ["correct", "incorrect", "abstained"],
        "malformed_or_missing_arm_policy": (
            "pair_unscorable_no_imputation_or_arm_substitution"),
        "interpretation_limits": [
            "single_frozen_task_pair_descriptive_only",
            "no_inferential_significance_test",
            "reported_relation_is_not_private_reasoning_evidence",
            "no_learning_claim_from_one_pair",
        ],
        "response_contract_version": getattr(task,
            "response_contract_version", 1),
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
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = prepare(args.preview, args.verification,
        args.source_cycle.resolve(strict=True), args.journal_root.resolve(strict=True))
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
