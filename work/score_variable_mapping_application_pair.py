"""Score one receipt-complete variable-mapping application pair."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_historical_examples_pair import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
)
from sentientos.developmental_model_replacement_experiment import (
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    verify_variable_mapping_application_roster_v2,
)
from work.negative_guidance_intervention import digest
from work.prepare_correct_subset_application_analysis import prepare as prepare_pair
from work.prepare_variable_mapping_application_cohort import (
    PAIR_COUNT, _valid_digest,
)
from work.rootless_history_boundary_campaign import (
    _persist_or_verify, _require_output_outside,
)
from work.score_correct_subset_application_pair import (
    prepare as prepare_scoring,
    score_run,
)
from work.summarize_variable_mapping_application_cohort import (
    _pair_plan_semantic, _read,
)


def score(*, cohort_plan_path: Path, pair_id: str, preview_path: Path,
        verification_path: Path, analysis_path: Path, source_cycle: Path,
        journal_root: Path, roster_path: Path, roster_key_path: Path,
        roster_seed: int, run_root: Path) -> dict[str, Any]:
    cohort = _read(cohort_plan_path)
    semantic = {key: value for key, value in cohort.items()
        if key not in {"cohort_plan_digest", "pair_analysis_plans"}}
    cohort_digest = cohort.get("cohort_plan_digest")
    rows = cohort.get("pairs")
    if (cohort.get("schema_version") !=
            "sentientos.variable_mapping_application_cohort_analysis_plan:v2"
            or cohort_digest != digest(semantic)
            or not isinstance(rows, list) or len(rows) != PAIR_COUNT
            or cohort.get("pair_count") != PAIR_COUNT
            or cohort.get("inference_performed") is not False
            or cohort.get("authority") is not False):
        raise ValueError("variable_mapping_pair_cohort_plan_invalid")
    row_matches = [row for row in rows if isinstance(row, dict)
        and row.get("pair_id") == pair_id]
    if len(row_matches) != 1:
        raise ValueError("variable_mapping_pair_id_not_in_cohort")
    row = row_matches[0]
    expected_pair_plan = _pair_plan_semantic(row, cohort_digest,
        cohort["roster_digest"])
    pair_plans = cohort.get("pair_analysis_plans")
    expected_pair_plans = [_pair_plan_semantic(item, cohort_digest,
        cohort["roster_digest"]) for item in sorted(rows,
            key=lambda value: value["pair_id"])]
    if (not isinstance(pair_plans, list)
            or pair_plans != expected_pair_plans
            or pair_plans.count(expected_pair_plan) != 1):
        raise ValueError("variable_mapping_pair_analysis_plan_invalid")

    preview = _read(preview_path)
    verification = _read(verification_path)
    base_plan = prepare_pair(preview_path, verification_path)
    saved_analysis = _read(analysis_path)
    if (saved_analysis != base_plan
            or preview.get("variable_mapping_pair_id") != pair_id
            or preview.get("variable_mapping_roster_digest")
                != cohort.get("roster_digest")
            or preview.get("task_generation_seed") != row.get("task_generation_seed")
            or preview.get("task_digest") != row.get("task_digest")
            or preview.get("pair_preview_digest") != row.get("pair_preview_digest")
            or verification.get("preflight_report_digest")
                != row.get("preflight_report_digest")
            or digest(verification) != row.get("preflight_verification_digest")
            or base_plan.get("analysis_plan_digest")
                != row.get("base_analysis_plan_digest")
            or base_plan.get("owner_pair_preview_digest")
                != row.get("pair_preview_digest")
            or base_plan.get("task_family_id")
                != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or preview.get("arm_order") != row.get("application_arm_order")
            or preview.get("source_model_identity_digest")
                != cohort.get("source_model_identity_digest")
            or preview.get("generation_config_digest")
                != cohort.get("generation_config_digest")
            or not isinstance(preview.get("probe_binding_digests"), list)
            or len(preview["probe_binding_digests"]) != 12
            or any(not _valid_digest(value)
                for value in preview["probe_binding_digests"])
            or digest(sorted(preview["probe_binding_digests"]))
                != row.get("probe_binding_set_digest")
            or base_plan.get("history_record_set_digest")
                != row.get("history_record_set_digest")):
        raise ValueError("variable_mapping_pair_frozen_plan_binding_invalid")

    master_key, key_file_sha256 = _read_private_variable_mapping_key(roster_key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    roster_check = verify_variable_mapping_application_roster_v2(master_key,
        roster_seed=roster_seed, roster=roster)
    roster_pair = next((item for item in roster.get("pairs", [])
        if isinstance(item, dict) and item.get("pair_id") == pair_id), None)
    if (roster_pair is None
            or roster.get("roster_digest") != cohort.get("roster_digest")
            or roster_check.get("inference_performed") is not False
            or roster_check.get("authority") is not False
            or cohort.get("roster_key_file_sha256") != key_file_sha256):
        raise ValueError("variable_mapping_pair_private_roster_binding_invalid")

    prepared = prepare_scoring(preview_path, verification_path, source_cycle,
        journal_root, analysis_path)
    _, scored_preview, task, probes, expected_answers = prepared
    specification = task.specification()
    expected_probes = roster_pair.get("probe_inputs")
    expected_private_answers = roster_pair.get("expected_probe_outputs")
    if (scored_preview != preview
            or probes != expected_probes
            or expected_answers != expected_private_answers
            or specification.get("multiplier") != roster_pair.get("multiplier")
            or specification.get("offset") != roster_pair.get("offset")
            or task.public_descriptor().get("probe_inputs") != expected_probes):
        raise ValueError("variable_mapping_pair_task_oracle_binding_invalid")

    base_score = score_run(prepared, run_root.resolve(strict=True),
        allow_unscorable_response=True,
        include_identity_copy_diagnostic=True)
    report = {key: value for key, value in base_score.items()
        if key != "score_digest"}
    unscorable = base_score.get("schema_version") == (
        "sentientos.correct_subset_application_pair_unscorable:v1")
    if not unscorable:
        for arm in report["by_arm"].values():
            arm["response_contract_failure_count"] = 0
    else:
        report["by_arm"] = {arm: {
            "receipt_digest": report["by_arm"][arm]["receipt_digest"],
            "objective_score_digest": report["by_arm"][arm]["objective_score_digest"],
            "response_contract_failure_count": report["by_arm"][arm][
                "response_contract_failure_count"],
            "identity_copy_answer_diagnostic": report["by_arm"][arm][
                "identity_copy_answer_diagnostic"],
        } for arm in ("application_instruction_omitted",
            "application_instruction_present")}
    report.update({
        "schema_version": "sentientos.variable_mapping_application_pair_score:v2",
        "pair_status": ("unscorable_response_contract_failure" if unscorable
            else "scored"),
        "cohort_plan_digest": cohort_digest,
        "pair_analysis_plan_digest": expected_pair_plan[
            "pair_analysis_plan_digest"],
        "base_analysis_plan_digest": row["base_analysis_plan_digest"],
        "pair_id": pair_id,
        "task_generation_seed": row["task_generation_seed"],
        "task_digest": row["task_digest"],
        "preflight_report_digest": row["preflight_report_digest"],
        "pair_preview_digest": row["pair_preview_digest"],
        "arm_order": row["application_arm_order"],
        "slope_sign_stratum": row["slope_sign_stratum"],
        "offset_stratum": row["offset_stratum"],
        "inference_performed": True,
        "learning_established": False,
        "authority": False,
    })
    if unscorable:
        report["response_contract_failure_status_by_arm"] = base_score[
            "response_contract_failure_status_by_arm"]
    return {**report, "score_digest": digest(report)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--pair-id", required=True)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--analysis-plan", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--roster-key", type=Path, required=True)
    parser.add_argument("--roster-seed", type=int, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    inputs = [args.cohort_plan, args.preview, args.verification,
        args.analysis_plan, args.source_cycle, args.journal_root,
        args.roster, args.roster_key, args.run_root]
    protected = [path.resolve(strict=True) for path in inputs]
    protected.extend([args.roster.resolve(strict=True).parent,
        args.roster_key.resolve(strict=True).parent])
    _require_output_outside(args.output, protected)
    report = score(cohort_plan_path=args.cohort_plan.resolve(strict=True),
        pair_id=args.pair_id, preview_path=args.preview.resolve(strict=True),
        verification_path=args.verification.resolve(strict=True),
        analysis_path=args.analysis_plan.resolve(strict=True),
        source_cycle=args.source_cycle.resolve(strict=True),
        journal_root=args.journal_root.resolve(strict=True),
        roster_path=args.roster.resolve(strict=True),
        roster_key_path=args.roster_key.resolve(strict=True),
        roster_seed=args.roster_seed,
        run_root=args.run_root.resolve(strict=True))
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
