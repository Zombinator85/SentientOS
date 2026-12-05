"""Extend the answer-free original application cohort from receipt replays."""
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

from work.negative_guidance_intervention import digest


ARMS = ("application_instruction_omitted", "application_instruction_present")
OUTCOMES = ("correct", "incorrect", "abstained")
ADDED_SEEDS = (635, 636, 637, 642, 643, 645)
SOURCE_REVISION = "bbd8d15d9a7ada7e729a3f251682aa5380aca152"
SOURCE_CONTENT_DIGEST = "e7551b385981c89584b01913be65d041dd673b7024f2d84c5debbba99359f701"
_SCORE_NAME = re.compile(r"score-replay-bbd8-seed-768250(\d+)\.json\Z")


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("cohort_extension_input_not_regular")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("cohort_extension_input_object_required")
    return value


def _verify_digest(value: dict[str, Any], field: str) -> None:
    if value.get(field) != digest({key: item for key, item in value.items()
            if key != field}):
        raise ValueError("cohort_extension_input_digest_mismatch:" + field)


def build(*, prior_summary_path: Path, prior_transition_path: Path,
        prior_replay_path: Path, readiness_path: Path,
        score_root: Path, cycle_root: Path, failed_run_root: Path
        ) -> dict[str, Any]:
    prior = _read(prior_summary_path)
    prior_transition = _read(prior_transition_path)
    prior_replay = _read(prior_replay_path)
    readiness = _read(readiness_path)
    _verify_digest(prior, "summary_digest")
    _verify_digest(prior_transition, "analysis_digest")
    _verify_digest(prior_replay, "verification_digest")
    _verify_digest(readiness, "report_digest")
    if (prior.get("schema_version") !=
            "sentientos.correct_subset_application_interim_cohort_summary:v11"
            or prior_transition.get("schema_version") !=
                "sentientos.correct_subset_application_transition_analysis:v2"
            or prior_replay.get("schema_version") !=
                "sentientos.correct_subset_application_receipt_replay:v1"
            or readiness.get("schema_version") !=
                "sentientos.correct_subset_application_preinference_readiness:v1"
            or prior_replay.get("completed_pair_count") != 11
            or prior_replay.get("score_mismatch_count") != 0
            or prior_replay.get("expected_summary_reproduced") is not True
            or prior_replay.get("expected_summary_digest") !=
                prior["summary_digest"]
            or prior_transition.get("outcomes_by_arm") != {
                arm: {outcome: prior["by_arm"][arm][outcome]
                    for outcome in OUTCOMES} for arm in ARMS}
            or prior_transition.get("omitted_to_present_outcome_transitions")
                != prior.get("omitted_to_present_outcome_transitions")
            or readiness.get("planned_valid_pair_target") != 18
            or readiness.get("additional_verified_ready_pair_count") != 7):
        raise ValueError("cohort_extension_prior_snapshot_invalid")

    ready_by_seed = {int(str(row["task_generation_seed"]).removeprefix("768250")): row
        for row in readiness.get("verified_ready_pairs", [])
        if isinstance(row, dict) and type(row.get("task_generation_seed")) is int
            and str(row["task_generation_seed"]).startswith("768250")}
    if len(ready_by_seed) != 7 or 634 not in ready_by_seed:
        raise ValueError("cohort_extension_readiness_roster_invalid")

    score_paths = sorted(score_root.glob("score-replay-bbd8-seed-768250*.json"))
    by_seed: dict[int, tuple[dict[str, Any], dict[str, Any]]] = {}
    for path in score_paths:
        match = _SCORE_NAME.fullmatch(path.name)
        if match is None:
            raise ValueError("cohort_extension_score_name_invalid")
        seed = int(match.group(1))
        score = _read(path)
        _verify_digest(score, "score_digest")
        if (seed not in ADDED_SEEDS or seed in by_seed
                or score.get("schema_version") !=
                    "sentientos.correct_subset_application_pair_score:v1"
                or score.get("analysis_is_descriptive_single_pair") is not True
                or score.get("authority") is not False
                or score.get("learning_established") is not False):
            raise ValueError("cohort_extension_pair_score_invalid")
        ready = ready_by_seed.get(seed)
        if (ready is None
                or score.get("analysis_plan_digest") != ready.get("analysis_plan_digest")
                or score.get("owner_pair_preview_digest") !=
                    ready.get("pair_preview_digest")
                or score.get("preflight_report_digest") !=
                    ready.get("preflight_report_digest")):
            raise ValueError("cohort_extension_ready_binding_mismatch")

        run = _read(cycle_root / score["run_id"] /
            "correct-subset-application-run.json")
        saved = _read(cycle_root / score["run_id"] /
            "correct-subset-application-score.json")
        provenance = run.get("source_provenance_at_completion")
        if (run.get("status") != "completed"
                or run.get("score_digest") != score["score_digest"]
                or saved.get("score_digest") != score["score_digest"]
                or saved != score
                or not isinstance(provenance, dict)
                or provenance.get("repository_revision") != SOURCE_REVISION
                or provenance.get("worktree_content_status") != "complete"
                or provenance.get("worktree_content_digest") != SOURCE_CONTENT_DIGEST
                or provenance.get("worktree_clean") is not True
                or provenance.get("worktree_status_entry_count") != 0):
            raise ValueError("cohort_extension_saved_receipt_score_mismatch")
        by_seed[seed] = (score, run)

    if set(by_seed) != set(ADDED_SEEDS):
        raise ValueError("cohort_extension_added_pair_set_mismatch")

    new_outcomes = {arm: Counter({outcome: 0 for outcome in OUTCOMES})
        for arm in ARMS}
    new_transitions = {before: Counter({after: 0 for after in OUTCOMES})
        for before in OUTCOMES}
    new_receipt_digests: list[str] = []
    new_score_digests: list[str] = []
    new_plan_digests: list[str] = []
    new_preview_digests: list[str] = []
    new_deltas: list[int] = []
    for seed in ADDED_SEEDS:
        score, _run = by_seed[seed]
        new_score_digests.append(score["score_digest"])
        new_plan_digests.append(score["analysis_plan_digest"])
        new_preview_digests.append(score["owner_pair_preview_digest"])
        new_deltas.append(score[
            "application_instruction_present_minus_omitted_correct_count"])
        for arm in ARMS:
            new_outcomes[arm].update(score["by_arm"][arm]["outcome_counts"])
            new_receipt_digests.append(score["by_arm"][arm]["receipt_digest"])
        for before, row in score["omitted_to_present_outcome_transitions"].items():
            new_transitions[before].update(row)

    old_outcomes = prior_transition["outcomes_by_arm"]
    old_transitions = prior_transition["omitted_to_present_outcome_transitions"]
    outcomes = {arm: {outcome: old_outcomes[arm][outcome]
            + new_outcomes[arm][outcome] for outcome in OUTCOMES}
        for arm in ARMS}
    transitions = {before: {after: old_transitions[before][after]
            + new_transitions[before][after] for after in OUTCOMES}
        for before in OUTCOMES}
    if (any(sum(transitions[before].values()) != outcomes[ARMS[0]][before]
                for before in OUTCOMES)
            or any(sum(transitions[before][after] for before in OUTCOMES)
                != outcomes[ARMS[1]][after] for after in OUTCOMES)):
        raise ValueError("cohort_extension_transition_margins_invalid")

    prior_deltas = prior.get("completed_pair_present_minus_omitted_correct_deltas")
    if (not isinstance(prior_deltas, list) or len(prior_deltas) != 11
            or any(type(delta) is not int for delta in prior_deltas)):
        raise ValueError("cohort_extension_prior_pair_deltas_invalid")
    all_deltas = prior_deltas + new_deltas
    positives = [delta for delta in all_deltas if delta > 0]
    largest_positive = max(positives, default=None)

    failure_path = failed_run_root / "cycle-failure.json"
    failure = _read(failure_path)
    failed_binding = ready_by_seed[634]
    failure_receipts = failure.get("inference_receipts")
    if not isinstance(failure_receipts, list):
        raise ValueError("cohort_extension_failure_receipts_invalid")
    plan_hex = failed_binding["analysis_plan_digest"].removeprefix("sha256:")
    matching_pair_receipts = sum(1 for row in failure_receipts
        if isinstance(row, dict) and (plan_hex in str(row.get("correlation_id", ""))
            or row.get("run_preregistration_digest") == plan_hex))
    if (failure.get("status") != "incomplete"
            or failure.get("failure_code") !=
                "correct_subset_application_registration_invalid"
            or failure.get("stage") != "correct_subset_application_execution"
            or failure.get("external_preregistration_digest") != plan_hex
            or matching_pair_receipts != 0
            or (failed_run_root / "correct-subset-application-run.json").exists()
            or (failed_run_root / "correct-subset-application-score.json").exists()
            or (failed_run_root / "inference-custody" / "requests").exists()):
        raise ValueError("cohort_extension_failure_slot_binding_invalid")

    failure_record_sha256 = hashlib.sha256(failure_path.read_bytes()).hexdigest()
    total_pairs = 11 + len(by_seed)
    total_probes = total_pairs * 12
    semantic = {
        "schema_version": "sentientos.correct_subset_application_original_cohort_extension:v1",
        "prior_interim_summary_digest": prior["summary_digest"],
        "prior_transition_analysis_digest": prior_transition["analysis_digest"],
        "prior_receipt_replay_verification_digest": prior_replay["verification_digest"],
        "planned_valid_pair_target": 18,
        "completed_pair_count": total_pairs,
        "added_receipt_replayed_pair_count": len(by_seed),
        "failed_pair_count": 1,
        "unresolved_pair_count": 1,
        "verified_ready_unrun_pair_count": 0,
        "cohort_complete": False,
        "valid_probe_count_per_arm": total_probes,
        "outcomes_by_arm": outcomes,
        "answered_counts_by_arm": {arm: outcomes[arm]["correct"]
            + outcomes[arm]["incorrect"] for arm in ARMS},
        "omitted_to_present_outcome_transitions": transitions,
        "present_minus_omitted_correct_count": (
            outcomes[ARMS[1]]["correct"] - outcomes[ARMS[0]]["correct"]),
        "pair_correct_delta_distribution": {
            "pair_count": len(all_deltas),
            "positive_pair_count": len(positives),
            "negative_pair_count": sum(delta < 0 for delta in all_deltas),
            "zero_pair_count": sum(delta == 0 for delta in all_deltas),
            "delta_sum": sum(all_deltas),
            "largest_positive_pair_delta": largest_positive,
            "delta_after_removing_largest_positive_pair": (
                sum(all_deltas) - largest_positive
                if largest_positive is not None else sum(all_deltas)),
            "selection_posture": "post_hoc_descriptive_only",
            "inferential_claim": False,
        },
        "added_score_digest_bundle_digest": digest(sorted(new_score_digests)),
        "added_receipt_digest_bundle_digest": digest(sorted(new_receipt_digests)),
        "added_analysis_plan_digest_bundle_digest": digest(sorted(new_plan_digests)),
        "added_pair_preview_digest_bundle_digest": digest(sorted(new_preview_digests)),
        "added_pair_score_replay_match_count": len(by_seed),
        "added_pair_score_replay_mismatch_count": 0,
        "added_pair_run_source_revision": SOURCE_REVISION,
        "added_pair_run_source_content_digest": SOURCE_CONTENT_DIGEST,
        "failed_slot": {
            "analysis_plan_digest": failed_binding["analysis_plan_digest"],
            "failure_code": failure["failure_code"],
            "failure_stage": failure["stage"],
            "pair_bound_receipt_count": matching_pair_receipts,
            "pair_run_record_present": False,
            "pair_score_present": False,
            "failure_record_sha256": failure_record_sha256,
            "recovery_or_retry_performed": False,
        },
        "inference_performed_during_added_pairs": True,
        "inference_performed_during_receipt_replay": False,
        "gpu_used_during_receipt_replay": False,
        "answer_values_excluded": True,
        "raw_prompts_and_model_outputs_excluded": True,
        "private_paths_retained": False,
        "learning_established": False,
        "causal_effect_established": False,
        "authority": False,
    }
    return {**semantic, "extension_digest": digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior-summary", required=True, type=Path)
    parser.add_argument("--prior-transition", required=True, type=Path)
    parser.add_argument("--prior-replay-verification", required=True, type=Path)
    parser.add_argument("--readiness", required=True, type=Path)
    parser.add_argument("--score-root", required=True, type=Path)
    parser.add_argument("--cycle-root", required=True, type=Path)
    parser.add_argument("--failed-run-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = build(prior_summary_path=args.prior_summary,
        prior_transition_path=args.prior_transition,
        prior_replay_path=args.prior_replay_verification,
        readiness_path=args.readiness, score_root=args.score_root,
        cycle_root=args.cycle_root, failed_run_root=args.failed_run_root)
    if args.output.is_symlink() or args.output.exists():
        raise SystemExit("cohort_extension_output_exists_or_is_symlink")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, ensure_ascii=False,
            allow_nan=False)
        handle.write("\n")
    print(json.dumps({"extension_digest": report["extension_digest"],
        "completed_pair_count": report["completed_pair_count"],
        "present_minus_omitted_correct_count": report[
            "present_minus_omitted_correct_count"],
        "cohort_complete": report["cohort_complete"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
