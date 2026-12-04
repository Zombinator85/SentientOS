"""Freeze an answer-free analysis plan for all variable-mapping task pairs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_historical_examples_pair import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from sentientos.developmental_model_replacement_experiment import (
    verify_variable_mapping_application_roster,
)
from work.negative_guidance_intervention import digest
from work.prepare_correct_subset_application_analysis import prepare as prepare_pair
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
PAIR_PROBE_COUNT = 12
PAIR_ARM_NAMES = {
    "application_instruction_present",
    "application_instruction_omitted",
}
_SCOPED_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_RECORD_ID = re.compile(r"devrec-[0-9a-f]{24}\Z")
_RECORD_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{64}\Z")


def _reject_constant(value: str) -> None:
    raise ValueError("variable_mapping_analysis_json_constant_invalid:" + value)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("variable_mapping_analysis_json_duplicate_key")
        result[key] = value
    return result


def _read_object(path: Path) -> tuple[dict[str, Any], str]:
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("variable_mapping_analysis_input_too_large")
    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_analysis_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_analysis_object_required")
    return value, hashlib.sha256(raw).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _SCOPED_DIGEST.fullmatch(value) is not None


def _build_plan(*, audit_path: Path, report_paths: list[Path],
        verification_paths: list[Path], roster_path: Path, key_path: Path,
        roster_seed: int) -> dict[str, Any]:
    if (len(report_paths) != PAIR_COUNT
            or len(verification_paths) != PAIR_COUNT
            or type(roster_seed) is not int
            or not 0 < roster_seed <= 2**32 - 1):
        raise ValueError("variable_mapping_analysis_cohort_input_count_invalid")

    audit, audit_file_sha256 = _read_object(audit_path)
    audit_semantic = {key: value for key, value in audit.items()
        if key != "cohort_digest"}
    if (audit.get("schema_version") !=
            "sentientos.variable_mapping_preflight_cohort_audit:v1"
            or audit.get("cohort_digest") != digest(audit_semantic)
            or audit.get("trial_count") != PAIR_COUNT
            or audit.get("source_receipts_ready") is not True
            or audit.get("inference_performed") is not False
            or audit.get("learning_established") is not False
            or audit.get("authority") is not False
            or not _valid_digest(audit.get("roster_digest"))
            or not isinstance(audit.get("trials"), list)
            or len(audit["trials"]) != PAIR_COUNT
            or not isinstance(audit.get("shared_configuration"), dict)):
        raise ValueError("variable_mapping_analysis_preflight_cohort_invalid")
    shared = audit["shared_configuration"]
    if (shared.get("task_family_id") != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or not _valid_digest(shared.get("source_model_identity_digest"))
            or not _valid_digest(shared.get("generation_config_digest"))
            or type(shared.get("source_max_input_chars")) is not int
            or not 1024 <= shared["source_max_input_chars"] <= 48_000
            or (shared.get("owner_prompt_char_budget") is not None
                and (type(shared["owner_prompt_char_budget"]) is not int
                    or not 1024 <= shared["owner_prompt_char_budget"]
                        <= shared["source_max_input_chars"]))):
        raise ValueError("variable_mapping_analysis_shared_configuration_invalid")

    master_key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    roster_check = verify_variable_mapping_application_roster(master_key,
        roster_seed=roster_seed, roster=roster)
    if (roster_check.get("inference_performed") is not False
            or roster_check.get("authority") is not False
            or roster_check.get("pair_count") != PAIR_COUNT
            or roster_check.get("roster_digest") != audit["roster_digest"]
            or audit["shared_configuration"].get(
                "task_commitment_key_file_sha256") != key_file_sha256):
        raise ValueError("variable_mapping_analysis_private_roster_binding_invalid")

    roster_pairs = roster.get("pairs")
    audit_trials = audit["trials"]
    if (not isinstance(roster_pairs, list) or len(roster_pairs) != PAIR_COUNT
            or any(not isinstance(row, dict) for row in audit_trials)):
        raise ValueError("variable_mapping_analysis_roster_or_trial_shape_invalid")
    expected_pair_ids = {row.get("pair_id") for row in roster_pairs}
    if (len(expected_pair_ids) != PAIR_COUNT
            or {row.get("pair_id") for row in audit_trials} != expected_pair_ids):
        raise ValueError("variable_mapping_analysis_pair_roster_coverage_invalid")

    roster_by_id = {row["pair_id"]: row for row in roster_pairs}
    trial_by_id = {row["pair_id"]: row for row in audit_trials}
    seen_task_digests: set[str] = set()
    seen_plan_digests: set[str] = set()
    seen_preview_digests: set[str] = set()
    seen_probe_sets: set[str] = set()
    seen_history_records: set[str] = set()
    seen_seeds: set[int] = set()
    seen_protocol_digests: set[str] = set()
    arm_order_counts: Counter[str] = Counter()
    pair_rows: list[dict[str, Any]] = []
    for report_path, verification_path in zip(
            report_paths, verification_paths, strict=True):
        preview, preview_file_sha256 = _read_object(report_path)
        verification, verification_file_sha256 = _read_object(
            verification_path)
        pair_id = preview.get("variable_mapping_pair_id")
        trial = trial_by_id.get(pair_id)
        if (not isinstance(pair_id, str) or trial is None
                or any(not _valid_digest(trial.get(field)) for field in (
                    "report_digest", "verification_digest", "pair_preview_digest",
                    "task_digest", "protocol_digest"))
                or type(trial.get("task_generation_seed")) is not int
                or not 0 < trial["task_generation_seed"] <= 2**32 - 1
                or trial["task_generation_seed"] in seen_seeds
                or trial["protocol_digest"] in seen_protocol_digests):
            raise ValueError("variable_mapping_analysis_pair_id_unbound")

        base_plan = prepare_pair(report_path, verification_path)
        ablation = preview.get("correct_subset_application_instruction_ablation")
        if (preview.get("schema_version") !=
                "sentientos.resident_correct_subset_application_prompt_preview:v1"
                or verification.get("schema_version") !=
                    "sentientos.correct_subset_application_prompt_preview_verification:v1"
                or verification.get("preflight_report_digest") !=
                    trial.get("report_digest")
                or digest(verification) != trial.get("verification_digest")
                or preview.get("pair_preview_digest") !=
                    trial.get("pair_preview_digest")
                or preview.get("task_digest") != trial.get("task_digest")
                or preview.get("task_generation_seed") !=
                    trial.get("task_generation_seed")
                or preview.get("variable_mapping_roster_digest") !=
                    audit.get("roster_digest")
                or preview.get("task_family_id") !=
                    audit["shared_configuration"].get("task_family_id")
                or preview.get("candidate_relation_matches_task") is not True
                or preview.get("score_bound_support_examples_match_roster") is not True
                or not isinstance(ablation, dict)
                or base_plan.get("task_digest") != trial.get("task_digest")
                or base_plan.get("probe_count") != PAIR_PROBE_COUNT
                or not _valid_digest(base_plan.get("analysis_plan_digest"))):
            raise ValueError("variable_mapping_analysis_pair_binding_invalid")

        probes = preview.get("probe_binding_digests")
        if (not isinstance(probes, list) or len(probes) != PAIR_PROBE_COUNT
                or any(not _valid_digest(value) for value in probes)
                or len(set(probes)) != PAIR_PROBE_COUNT):
            raise ValueError("variable_mapping_analysis_probe_bindings_invalid")
        probe_set_digest = digest(sorted(probes))
        if probe_set_digest != trial.get("probe_binding_set_digest"):
            raise ValueError("variable_mapping_analysis_probe_set_mismatch")

        selected_ids = ablation.get("selected_record_ids")
        selected_digests = ablation.get("selected_record_digests")
        expected_support_record_count = len(
            roster_by_id[pair_id].get("support_inputs_by_run", []))
        if (not isinstance(selected_ids, list)
                or len(selected_ids) != expected_support_record_count
                or any(not isinstance(value, str)
                    or _RECORD_ID.fullmatch(value) is None
                    for value in selected_ids)
                or len(set(selected_ids)) != expected_support_record_count
                or not isinstance(selected_digests, list)
                or len(selected_digests) != expected_support_record_count
                or any(not isinstance(value, str)
                    or _RECORD_DIGEST.fullmatch(value) is None
                    for value in selected_digests)
                or ablation.get("selected_record_set_digest") != digest({
                    "record_ids": selected_ids,
                    "record_digests": selected_digests})
                or base_plan.get("history_record_set_digest") !=
                    ablation.get("selected_record_set_digest")):
            raise ValueError("variable_mapping_analysis_pair_history_binding_invalid")
        if seen_history_records.intersection(selected_ids):
            raise ValueError("variable_mapping_analysis_pair_history_reused")

        arms = base_plan.get("arm_order")
        if (not isinstance(arms, list) or len(arms) != 2
                or set(arms) != PAIR_ARM_NAMES):
            raise ValueError("variable_mapping_analysis_arm_order_invalid")
        arm_order_counts[arms[0]] += 1

        mapping = roster_by_id[pair_id]
        multiplier = mapping.get("multiplier")
        offset_stratum = mapping.get("offset_stratum")
        if (type(multiplier) is not int or multiplier == 0
                or type(offset_stratum) is not int
                or offset_stratum not in {0, 1, 2}):
            raise ValueError("variable_mapping_analysis_roster_stratum_invalid")
        slope_sign_stratum = "negative" if multiplier < 0 else "positive"
        offset_stratum_name = ("low", "middle", "high")[offset_stratum]

        shared = audit["shared_configuration"]
        for field in ("source_model_identity_digest", "generation_config_digest",
                "task_family_id", "owner_prompt_char_budget", "source_max_input_chars"):
            if preview.get(field) != shared.get(field):
                raise ValueError(
                    "variable_mapping_analysis_shared_configuration_mismatch")

        for value, seen in (
                (trial["task_digest"], seen_task_digests),
                (base_plan["analysis_plan_digest"], seen_plan_digests),
                (trial["pair_preview_digest"], seen_preview_digests),
                (probe_set_digest, seen_probe_sets)):
            if value in seen:
                raise ValueError("variable_mapping_analysis_pair_binding_reused")
            seen.add(value)
        seen_seeds.add(trial["task_generation_seed"])
        seen_protocol_digests.add(trial["protocol_digest"])
        seen_history_records.update(selected_ids)
        pair_rows.append({
            "pair_id": pair_id,
            "task_generation_seed": trial["task_generation_seed"],
            "task_digest": trial["task_digest"],
            "protocol_digest": trial["protocol_digest"],
            "preflight_report_digest": trial["report_digest"],
            "preflight_verification_digest": trial["verification_digest"],
            "pair_preview_digest": trial["pair_preview_digest"],
            "probe_binding_set_digest": probe_set_digest,
            "base_analysis_plan_digest": base_plan["analysis_plan_digest"],
            "history_record_set_digest": ablation[
                "selected_record_set_digest"],
            "history_record_count": len(selected_ids),
            "slope_sign_stratum": slope_sign_stratum,
            "offset_stratum": offset_stratum_name,
            "application_arm_order": list(arms),
            "preview_file_sha256": preview_file_sha256,
            "verification_file_sha256": verification_file_sha256,
        })

    if arm_order_counts != Counter({
            "application_instruction_present": PAIR_COUNT // 2,
            "application_instruction_omitted": PAIR_COUNT // 2}):
        raise ValueError("variable_mapping_analysis_arm_order_balance_invalid")
    pair_rows.sort(key=lambda row: row["pair_id"])
    semantic = {
        "schema_version":
            "sentientos.variable_mapping_application_cohort_analysis_plan:v2",
        "preflight_cohort_digest": audit["cohort_digest"],
        "preflight_cohort_file_sha256": audit_file_sha256,
        "roster_digest": audit["roster_digest"],
        "roster_key_file_sha256": key_file_sha256,
        "task_family_id": shared["task_family_id"],
        "source_model_identity_digest": shared["source_model_identity_digest"],
        "generation_config_digest": shared["generation_config_digest"],
        "owner_prompt_char_budget": (
            shared["source_max_input_chars"]
            if shared.get("owner_prompt_char_budget") is None
            else shared["owner_prompt_char_budget"]),
        "source_max_input_chars": shared["source_max_input_chars"],
        "pair_count": PAIR_COUNT,
        "probe_count_per_pair": PAIR_PROBE_COUNT,
        "total_probe_slots_per_arm": PAIR_COUNT * PAIR_PROBE_COUNT,
        "application_instruction_variant": "correct_subset_application_instruction",
        "intervention": "add_only_candidate_relation_application_instruction",
        "primary_endpoint": (
            "application_instruction_present_minus_omitted_correct_count_per_pair"),
        "outcomes": ["correct", "incorrect", "abstained"],
        "analysis_unit": "task_pair;probes_are_repeated_outcomes_within_pair",
        "required_reporting": [
            "per_pair_correct_count_difference_and_distribution",
            "aggregate_correct_incorrect_abstained_counts_by_arm",
            "paired_probe_outcome_transition_table",
            "coefficient_slope_sign_and_offset_stratum_summaries",
            "answerability_by_arm_and_pair",
            "response_contract_failures_without_replacement",
            "identity_copy_answers_and_wrong_identity_copy_counts_by_arm",
        ],
        "stratum_allocations": {
            "slope_sign": {"negative": 9, "positive": 9},
            "offset": {"low": 6, "middle": 6, "high": 6},
        },
        "inferential_significance_test": False,
        "post_inference_replacement": False,
        "answer_values_prompts_coefficients_and_record_ids_included": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
        "pairs": pair_rows,
    }
    cohort_plan_digest = digest(semantic)
    pair_plans = []
    for row in pair_rows:
        pair_semantic = {
            "schema_version":
                "sentientos.variable_mapping_application_pair_analysis_plan:v2",
            "cohort_plan_digest": cohort_plan_digest,
            "pair_id": row["pair_id"],
            "roster_digest": audit["roster_digest"],
            "base_analysis_plan_digest": row["base_analysis_plan_digest"],
            "preflight_report_digest": row["preflight_report_digest"],
            "pair_preview_digest": row["pair_preview_digest"],
            "task_digest": row["task_digest"],
            "probe_binding_set_digest": row["probe_binding_set_digest"],
            "history_record_set_digest": row["history_record_set_digest"],
            "slope_sign_stratum": row["slope_sign_stratum"],
            "offset_stratum": row["offset_stratum"],
            "task_generation_seed": row["task_generation_seed"],
            "arm_order": row["application_arm_order"],
            "inference_performed": False,
            "learning_established": False,
            "authority": False,
        }
        pair_plans.append({**pair_semantic,
            "pair_analysis_plan_digest": digest(pair_semantic)})
    return {**semantic, "cohort_plan_digest": cohort_plan_digest,
        "pair_analysis_plans": pair_plans}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight-cohort", type=Path, required=True)
    parser.add_argument("--pair-reports", type=Path, nargs=PAIR_COUNT, required=True)
    parser.add_argument("--verifications", type=Path, nargs=PAIR_COUNT, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--roster-key", type=Path, required=True)
    parser.add_argument("--roster-seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    inputs = [args.preflight_cohort, args.roster, args.roster_key,
        *args.pair_reports, *args.verifications]
    protected_roots = {path.resolve(strict=True).parent for path in inputs}
    _require_output_outside(args.output, list(protected_roots))
    plan = _build_plan(audit_path=args.preflight_cohort.resolve(strict=True),
        report_paths=[path.resolve(strict=True) for path in args.pair_reports],
        verification_paths=[path.resolve(strict=True)
            for path in args.verifications],
        roster_path=args.roster.resolve(strict=True),
        key_path=args.roster_key.resolve(strict=True),
        roster_seed=args.roster_seed)
    print(_persist_or_verify(plan, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
