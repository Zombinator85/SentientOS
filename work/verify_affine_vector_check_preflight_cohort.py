"""Verify and summarize a CPU-only affine vector-check preview cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)
from work.score_affine_vector_check_pair import prepare


VARIANT = "positive_evidence_rederive_v1"
INTERVENTION = "remove_only_positive_evidence_rederivation_check"


def file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_cohort(*, previews: list[Path], plans: list[Path],
        source: Path, journal: Path, task_commitment_key: Path,
        history_record_allowlists: list[Path] | None = None,
        exclusions: list[Path] | None = None,
        exclusion_logs: list[Path] | None = None,
        probe_reuse_candidates: list[tuple[Path, Path]] | None = None) -> dict:
    if len(previews) < 2 or len(previews) != len(plans):
        raise ValueError("vector_check_preflight_cohort_roster_invalid")
    rows: list[dict] = []
    exclusions = exclusions or []
    exclusion_logs = exclusion_logs or []
    probe_reuse_candidates = probe_reuse_candidates or []
    if history_record_allowlists is not None and len(history_record_allowlists) != len(previews):
        raise ValueError("vector_check_preflight_history_allowlist_roster_invalid")
    allowlists = history_record_allowlists or [None] * len(previews)
    if len(exclusions) != len(exclusion_logs):
        raise ValueError("vector_check_preflight_exclusion_log_roster_invalid")
    shared: dict | None = None
    task_digests: set[str] = set()
    seeds: set[int] = set()
    arm_order_seeds: set[str] = set()
    probe_values: set[int] = set()
    probe_bindings: set[str] = set()
    selected_probe_values: dict[int, set[int]] = {}
    for preview_path, plan_path, allowlist_path in zip(
            previews, plans, allowlists, strict=True):
        prepared = prepare(preview_path, source, journal,
            history_record_allowlist_path=allowlist_path,
            task_commitment_key_file=task_commitment_key)
        expected_plan, preview, task, _, _ = prepared
        saved_plan = json.loads(plan_path.read_text(encoding="utf-8"))
        if saved_plan != expected_plan:
            raise ValueError("vector_check_preflight_analysis_plan_mismatch")
        ablation = preview.get("affine_vector_check_ablation")
        audit = preview.get("held_out_probe_overlap_audit")
        if (preview.get("schema_version") !=
                "sentientos.resident_vector_check_prompt_preview:v2"
                or preview.get("cycle_root_id") != source.name
                or preview.get("model_loaded") is not False
                or preview.get("model_invoked") is not False
                or preview.get("inference_performed") is not False
                or preview.get("runtime_condition_created") is not False
                or preview.get("learning_established") is not False
                or preview.get("authority") is not False
                or not isinstance(ablation, dict)
                or ablation.get("intervention") != INTERVENTION
                or ablation.get("check_instruction_variant") != VARIANT
                or ablation.get("changed_context_fields") != ["instruction"]
                or not isinstance(audit, dict)
                or audit.get("measurement_complete") is not True
                or audit.get("no_exact_overlap_detected") is not True
                or audit.get("overlapping_probe_input_count") != 0):
            raise ValueError("vector_check_preflight_preview_invariant_failed")
        task_digest = preview.get("task_digest")
        seed = preview.get("task_generation_seed")
        arm_order_seed = preview.get("arm_order_seed")
        values = task.public_descriptor().get("probe_inputs")
        bindings = preview.get("probe_binding_digests")
        if (not isinstance(task_digest, str) or task_digest in task_digests
                or type(seed) is not int or seed in seeds
                or not isinstance(arm_order_seed, str)
                or arm_order_seed in arm_order_seeds
                or not isinstance(values, (list, tuple))
                or not values or any(type(value) is not int for value in values)
                or len(values) != len(set(values))
                or not isinstance(bindings, list) or len(bindings) != len(values)
                or any(not isinstance(value, str) for value in bindings)
                or len(bindings) != len(set(bindings))
                or set(values) & probe_values
                or set(bindings) & probe_bindings):
            raise ValueError("vector_check_preflight_task_or_probe_reuse")
        source_binding = {key: preview.get(key) for key in (
            "cycle_root_id", "source_receipt_digest",
            "source_model_identity_digest", "task_family_id",
            "generation_config_digest", "owner_prompt_char_budget",
            "source_max_input_chars", "task_commitment_key_file_sha256")}
        source_binding["selected_record_set_digest"] = ablation.get(
            "selected_record_set_digest")
        if shared is None:
            shared = source_binding
        elif source_binding != shared:
            raise ValueError("vector_check_preflight_shared_binding_mismatch")
        if (type(preview.get("owner_prompt_char_budget")) is not int
                or ablation.get("baseline_prompt_chars", 0) >
                    preview["owner_prompt_char_budget"]
                or ablation.get("ablated_prompt_chars", 0) >
                    preview["owner_prompt_char_budget"]):
            raise ValueError("vector_check_preflight_prompt_budget_exceeded")
        task_digests.add(task_digest)
        seeds.add(seed)
        arm_order_seeds.add(arm_order_seed)
        probe_values.update(values)
        probe_bindings.update(bindings)
        selected_probe_values[seed] = set(values)
        rows.append({
            "task_generation_seed": seed,
            "task_digest": task_digest,
            "preview_file_sha256": file_sha256(preview_path),
            "analysis_plan_file_sha256": file_sha256(plan_path),
            "pair_preview_digest": preview.get("pair_preview_digest"),
            "analysis_plan_digest": expected_plan["analysis_plan_digest"],
            "probe_count": len(values),
            "probe_binding_set_digest": digest(sorted(bindings)),
            "arm_order_seed_digest": digest(arm_order_seed),
        })
    exclusion_rows = []
    exclusion_seeds: set[int] = set()
    for exclusion_path, log_path in zip(exclusions, exclusion_logs, strict=True):
        exclusion = json.loads(exclusion_path.read_text(encoding="utf-8"))
        seed = exclusion.get("task_generation_seed")
        log_text = log_path.read_text(encoding="utf-8").strip()
        if (exclusion.get("schema_version") !=
                "sentientos.affine_vector_check_preflight_exclusion:v1"
                or exclusion.get("status") != "excluded_before_inference"
                or exclusion.get("failure_code") !=
                    "historical_examples_held_out_probe_overlap_detected"
                or exclusion.get("inference_performed") is not False
                or type(seed) is not int or seed in seeds
                or seed in exclusion_seeds
                or not isinstance(exclusion.get("source_failure_log_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    exclusion["source_failure_log_sha256"]) is None
                or exclusion["source_failure_log_sha256"] != file_sha256(log_path)
                or log_text != "preflight failed: historical_examples_held_out_probe_overlap_detected"):
            raise ValueError("vector_check_preflight_exclusion_invalid")
        exclusion_seeds.add(seed)
        exclusion_rows.append({
            "task_generation_seed": seed,
            "status": "excluded_before_inference",
            "failure_code": exclusion["failure_code"],
            "exclusion_record_sha256": file_sha256(exclusion_path),
            "source_failure_log_sha256": exclusion["source_failure_log_sha256"],
        })
    rows.sort(key=lambda row: row["task_generation_seed"])
    exclusion_rows.sort(key=lambda row: row["task_generation_seed"])
    probe_reuse_rows = []
    rejected_candidate_seeds: set[int] = set()
    for preview_path, plan_path in probe_reuse_candidates:
        prepared = prepare(preview_path, source, journal,
            task_commitment_key_file=task_commitment_key)
        expected_plan, preview, task, _, _ = prepared
        if json.loads(plan_path.read_text(encoding="utf-8")) != expected_plan:
            raise ValueError("vector_check_reuse_candidate_analysis_plan_mismatch")
        ablation = preview.get("affine_vector_check_ablation")
        audit = preview.get("held_out_probe_overlap_audit")
        seed = preview.get("task_generation_seed")
        values = task.public_descriptor().get("probe_inputs")
        candidate_task_digest = preview.get("task_digest")
        if (preview.get("schema_version") !=
                "sentientos.resident_vector_check_prompt_preview:v2"
                or (preview.get("model_loaded") is not None
                    and preview.get("model_loaded") is not False)
                or preview.get("model_invoked") is not False
                or preview.get("inference_performed") is not False
                or preview.get("runtime_condition_created") is not False
                or preview.get("learning_established") is not False
                or preview.get("authority") is not False
                or preview.get("cycle_root_id") != source.name
                or preview.get("source_receipt_digest")
                    != shared["source_receipt_digest"]
                or preview.get("source_model_identity_digest")
                    != shared["source_model_identity_digest"]
                or preview.get("generation_config_digest")
                    != shared["generation_config_digest"]
                or preview.get("task_family_id") != shared["task_family_id"]
                or preview.get("task_commitment_key_file_sha256")
                    != shared["task_commitment_key_file_sha256"]
                or candidate_task_digest in task_digests
                or not isinstance(ablation, dict)
                or ablation.get("intervention") != INTERVENTION
                or ablation.get("check_instruction_variant") != VARIANT
                or ablation.get("selected_record_set_digest")
                    != shared["selected_record_set_digest"]
                or not isinstance(audit, dict)
                or audit.get("measurement_complete") is not True
                or audit.get("no_exact_overlap_detected") is not True
                or audit.get("overlapping_probe_input_count") != 0
                or not isinstance(values, (list, tuple))
                or not values or any(type(value) is not int for value in values)
                or len(values) != len(set(values))
                or type(seed) is not int or seed in seeds
                or seed in exclusion_seeds or seed in rejected_candidate_seeds):
            raise ValueError("vector_check_probe_reuse_candidate_invalid")
        overlap_seeds = sorted(prior_seed for prior_seed, prior_values
            in selected_probe_values.items() if set(values) & prior_values)
        reused_count = len(set(values) & probe_values)
        if not reused_count:
            raise ValueError("vector_check_probe_reuse_candidate_has_no_reuse")
        rejected_candidate_seeds.add(seed)
        probe_reuse_rows.append({
            "task_generation_seed": seed,
            "status": "not_admitted_to_cohort_before_inference",
            "failure_code": "probe_input_reused_across_task_instances",
            "reused_probe_input_count": reused_count,
            "overlapping_included_task_seeds": overlap_seeds,
            "preview_file_sha256": file_sha256(preview_path),
            "analysis_plan_file_sha256": file_sha256(plan_path),
            "pair_preview_digest": preview.get("pair_preview_digest"),
            "analysis_plan_digest": expected_plan["analysis_plan_digest"],
        })
    probe_reuse_rows.sort(key=lambda row: row["task_generation_seed"])
    semantic = {
        "schema_version": "sentientos.affine_vector_check_preflight_cohort:v2",
        "cohort_id": f"positive_evidence_rederive_v1_{len(rows)}_pair_cpu_preflight_20261202",
        "analysis_is_descriptive": True,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
        "instruction_variant": VARIANT,
        "intervention": INTERVENTION,
        "cohort_construction_rule": (
            "admit_only_after_checkpoint_overlap_and_cross_task_probe_uniqueness_gates"),
        "model_output_dependent_selection": False,
        "shared_boundary": shared,
        "pair_count": len(rows),
        "total_unique_probe_count": len(probe_values),
        "preflight_attrition": {
            "excluded_before_inference_count": len(exclusion_rows),
            "exclusions": exclusion_rows,
        },
        "cohort_probe_reuse_exclusions": {
            "not_admitted_before_inference_count": len(probe_reuse_rows),
            "candidates": probe_reuse_rows,
        },
        "all_pairs_have_fresh_nonoverlapping_probes": True,
        "exact_prompt_pair_reconstruction_performed": True,
        "interpretation_limits": [
            "CPU_preflight_only_no_model_was_loaded_or_invoked",
            "no_answerability_or_rejected_rule_opportunity_observed",
            "no_effect_or_learning_claim",
            "private_prompts_answers_and_receipts_are_not_included",
        ],
        "trials": rows,
    }
    return {**semantic, "cohort_digest": digest(semantic)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, nargs="+", required=True)
    parser.add_argument("--analysis-plan", type=Path, nargs="+", required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--shared-task-commitment-key-file", type=Path, required=True)
    parser.add_argument("--history-record-allowlist", type=Path, nargs="+",
        help="task-bound history allowlists, one per --preview in the same order")
    parser.add_argument("--excluded-before-inference", type=Path, nargs="*", default=[])
    parser.add_argument("--exclusion-log", type=Path, nargs="*", default=[])
    parser.add_argument("--cohort-probe-reuse-candidate", type=Path,
        nargs=2, action="append", metavar=("PREVIEW", "ANALYSIS_PLAN"),
        default=[])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    evidence_roots = [args.source_cycle, args.journal_root,
        args.shared_task_commitment_key_file.parent,
        *(path.parent for path in args.preview),
        *(path.parent for path in args.analysis_plan),
        *(path.parent for path in (args.history_record_allowlist or [])),
        *(path.parent for path in args.excluded_before_inference),
        *(path.parent for path in args.exclusion_log),
        *(path.parent for row in args.cohort_probe_reuse_candidate
            for path in row)]
    _require_output_outside(args.output, evidence_roots)
    report = verify_cohort(previews=args.preview, plans=args.analysis_plan,
        source=args.source_cycle, journal=args.journal_root,
        task_commitment_key=args.shared_task_commitment_key_file,
        history_record_allowlists=args.history_record_allowlist,
        exclusions=args.excluded_before_inference,
        exclusion_logs=args.exclusion_log,
        probe_reuse_candidates=[tuple(row)
            for row in args.cohort_probe_reuse_candidate])
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
