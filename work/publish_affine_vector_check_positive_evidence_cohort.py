"""Build an answer-free aggregate for the frozen positive-evidence cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


OUTCOMES = ("correct", "repeated_rejected_error", "other_error", "abstained")
EXPECTED_SCHEMA = "sentientos.affine_vector_check_preflight_cohort:v2"
EXPECTED_VARIANT = "positive_evidence_rederive_v1"
EXPECTED_INTERVENTION = "remove_only_positive_evidence_rederivation_check"
EXPECTED_SCORE_SCHEMA = "sentientos.affine_vector_check_pair_score:v3"


def read_json(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("cohort source must be a JSON object")
    return value, hashlib.sha256(raw).hexdigest()


def _counts(arm: dict, probe_count: int) -> dict[str, int]:
    if (not isinstance(arm, dict)
            or not isinstance(arm.get("receipt_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}", arm["receipt_digest"]) is None
            or not isinstance(arm.get("request_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}", arm["request_digest"]) is None
            or not isinstance(arm.get("objective_score_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                arm["objective_score_digest"]) is None):
        raise ValueError("cohort score arm lacks valid invocation bindings")
    raw = arm.get("outcome_counts")
    if not isinstance(raw, dict) or set(raw) != set(OUTCOMES):
        raise ValueError("cohort score outcome counts are incomplete")
    counts = {}
    for outcome in OUTCOMES:
        value = raw[outcome]
        if type(value) is not int or value < 0:
            raise ValueError("cohort score outcome count is invalid")
        counts[outcome] = value
    if sum(counts.values()) != probe_count:
        raise ValueError("cohort score outcomes do not match probe count")
    answered = arm.get("answered_count")
    if type(answered) is not int or answered != sum(counts[k] for k in OUTCOMES[:-1]):
        raise ValueError("cohort score answered count does not reconcile")
    matches = arm.get("answered_matches_to_rejected_prediction")
    if (type(matches) is not int
            or not 0 <= matches <= answered
            or arm.get("complete_vector_repeats_rejected_prediction") is not (matches == probe_count)):
        raise ValueError("cohort score rejected-rule summary is invalid")
    return counts


def aggregate(cohort: dict, cohort_sha: str, score_sources: list[tuple[dict, str]]) -> dict:
    trials = cohort.get("trials")
    if (cohort.get("schema_version") != EXPECTED_SCHEMA
            or cohort.get("instruction_variant") != EXPECTED_VARIANT
            or cohort.get("intervention") != EXPECTED_INTERVENTION
            or cohort.get("pair_count") != 6
            or cohort.get("total_unique_probe_count") != 72
            or cohort.get("inference_performed") is not False
            or not isinstance(trials, list) or len(trials) != 6
            or cohort.get("all_pairs_have_fresh_nonoverlapping_probes") is not True
            or cohort.get("exact_prompt_pair_reconstruction_performed") is not True
            or cohort.get("model_output_dependent_selection") is not False
            or cohort.get("authority") is not False
            or cohort.get("learning_established") is not False):
        raise ValueError("positive-evidence preflight cohort is not the frozen six-pair cohort")
    cohort_semantic = {key: value for key, value in cohort.items() if key != "cohort_digest"}
    if cohort.get("cohort_digest") != digest(cohort_semantic):
        raise ValueError("positive-evidence preflight cohort digest is invalid")
    trial_by_plan = {}
    trial_seeds = set()
    trial_task_digests = set()
    trial_preview_digests = set()
    trial_probe_set_digests = set()
    for trial in trials:
        if (not isinstance(trial, dict)
                or not isinstance(trial.get("analysis_plan_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", trial["analysis_plan_digest"]) is None
                or trial["analysis_plan_digest"] in trial_by_plan
                or type(trial.get("probe_count")) is not int
                or trial["probe_count"] != 12
                or type(trial.get("task_generation_seed")) is not int
                or trial["task_generation_seed"] in trial_seeds
                or any(not isinstance(trial.get(key), str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", trial[key]) is None
                    for key in ("task_digest", "pair_preview_digest",
                        "analysis_plan_digest", "probe_binding_set_digest"))
                or any(not isinstance(trial.get(key), str)
                    or re.fullmatch(r"[0-9a-f]{64}", trial[key]) is None
                    for key in ("preview_file_sha256", "analysis_plan_file_sha256"))
                or trial["task_digest"] in trial_task_digests
                or trial["pair_preview_digest"] in trial_preview_digests
                or trial["probe_binding_set_digest"] in trial_probe_set_digests):
            raise ValueError("positive-evidence cohort trial ledger is invalid")
        trial_by_plan[trial["analysis_plan_digest"]] = trial
        trial_seeds.add(trial["task_generation_seed"])
        trial_task_digests.add(trial["task_digest"])
        trial_preview_digests.add(trial["pair_preview_digest"])
        trial_probe_set_digests.add(trial["probe_binding_set_digest"])

    if len(score_sources) != 6:
        raise ValueError("exactly six private pair scores are required")
    scores_by_plan = {}
    score_file_hashes = []
    seen_receipt_digests: set[str] = set()
    seen_request_digests: set[str] = set()
    for score, score_file_sha in score_sources:
        claimed_digest = score.get("score_digest")
        semantic = {key: value for key, value in score.items() if key != "score_digest"}
        if (score.get("schema_version") != EXPECTED_SCORE_SCHEMA
                or score.get("inference_performed") is not True
                or score.get("check_instruction_variant") != EXPECTED_VARIANT
                or score.get("learning_established") is not False
                or not isinstance(claimed_digest, str)
                or claimed_digest != digest(semantic)
                or not isinstance(score.get("analysis_plan_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    score["analysis_plan_digest"]) is None
                or score["analysis_plan_digest"] not in trial_by_plan
                or score["analysis_plan_digest"] in scores_by_plan
                or type(score.get("probe_count")) is not int
                or not isinstance(score.get("run_id"), str)
                or score["run_id"] != "rootless-cognition-cycle-" +
                    score["analysis_plan_digest"][7:27]
                or type(score.get("task_generation_seed")) is not int
                or not isinstance(score.get("preregistration_digest"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    score["preregistration_digest"]) is None
                or not isinstance(score.get("by_arm"), dict)
                or set(score["by_arm"]) != {"vector_check_omitted", "vector_check_present"}):
            raise ValueError("pair score does not bind one valid frozen cohort trial")
        trial = trial_by_plan[score["analysis_plan_digest"]]
        if (score.get("task_digest") != trial["task_digest"]
                or score.get("task_generation_seed") !=
                    trial["task_generation_seed"]
                or score.get("pair_preview_digest") !=
                    trial["pair_preview_digest"]
                or score.get("probe_binding_set_digest") !=
                    trial["probe_binding_set_digest"]
                or score["probe_count"] != trial["probe_count"]):
            raise ValueError("pair score does not match its frozen trial bindings")
        arms = {
            "vector_check_omitted": _counts(score["by_arm"]["vector_check_omitted"], 12),
            "vector_check_present": _counts(score["by_arm"]["vector_check_present"], 12),
        }
        receipt_digests = {score["by_arm"][arm]["receipt_digest"]
            for arm in ("vector_check_omitted", "vector_check_present")}
        request_digests = {score["by_arm"][arm]["request_digest"]
            for arm in ("vector_check_omitted", "vector_check_present")}
        if (len(receipt_digests) != 2 or len(request_digests) != 2
                or receipt_digests & seen_receipt_digests
                or request_digests & seen_request_digests):
            raise ValueError("cohort pair scores reuse invocation bindings")
        seen_receipt_digests.update(receipt_digests)
        seen_request_digests.update(request_digests)
        transitions = score.get("control_to_treatment_outcome_counts")
        if (not isinstance(transitions, dict) or set(transitions) != set(OUTCOMES)
                or any(not isinstance(transitions.get(before), dict)
                    or set(transitions[before]) != set(OUTCOMES)
                    or any(type(value) is not int or value < 0
                        for value in transitions[before].values()) for before in OUTCOMES)):
            raise ValueError("pair score transition table is incomplete")
        for before in OUTCOMES:
            if sum(transitions[before].values()) != arms["vector_check_omitted"][before]:
                raise ValueError("pair score transition rows do not reconcile")
        for after in OUTCOMES:
            if sum(transitions[before][after] for before in OUTCOMES) != arms["vector_check_present"][after]:
                raise ValueError("pair score transition columns do not reconcile")
        interpretation = score.get("interpretability")
        if (not isinstance(interpretation, dict)
                or interpretation.get("learning_established") is not False
                or interpretation.get("answerability_gate") not in {"met", "not_met"}
                or interpretation.get("rejected_rule_opportunity_gate") not in {"met", "not_met"}):
            raise ValueError("pair score interpretability gates are missing")
        control = arms["vector_check_omitted"]
        answerability_met = control["answered_count"] >= 1
        rejected_rule_opportunity_met = control["repeated_rejected_error"] >= 1
        if (type(interpretation.get("control_answered_count")) is not int
                or interpretation.get("control_answered_count") != control["answered_count"]
                or type(interpretation.get(
                    "control_repeated_rejected_error_count")) is not int
                or interpretation.get("control_repeated_rejected_error_count")
                    != control["repeated_rejected_error"]
                or interpretation.get("answerability_gate") != (
                    "met" if answerability_met else "not_met")
                or interpretation.get("rejected_rule_opportunity_gate") != (
                    "met" if rejected_rule_opportunity_met else "not_met")
                or interpretation.get("effect_on_answering_interpretable")
                    is not answerability_met
                or interpretation.get("rejected_rule_repetition_prevention_interpretable")
                    is not rejected_rule_opportunity_met):
            raise ValueError("pair score interpretability gates do not match control outcomes")
        scores_by_plan[score["analysis_plan_digest"]] = {
            "score": score, "score_file_sha256": score_file_sha,
            "arms": arms, "transitions": transitions,
        }
        score_file_hashes.append(score_file_sha)

    if set(scores_by_plan) != set(trial_by_plan):
        raise ValueError("pair score roster differs from frozen preflight cohort")
    if len({row["score"]["run_id"] for row in scores_by_plan.values()}) != 6:
        raise ValueError("pair score run IDs are not unique")

    totals = {arm: Counter() for arm in ("vector_check_omitted", "vector_check_present")}
    transitions = {before: Counter() for before in OUTCOMES}
    pair_rows = []
    for plan_digest in sorted(scores_by_plan):
        row = scores_by_plan[plan_digest]
        for arm in totals:
            totals[arm].update(row["arms"][arm])
        for before in OUTCOMES:
            transitions[before].update(row["transitions"][before])
        control = row["arms"]["vector_check_omitted"]
        treatment = row["arms"]["vector_check_present"]
        pair_rows.append({
            "analysis_plan_digest": plan_digest,
            "score_digest": row["score"]["score_digest"],
            "score_file_sha256": row["score_file_sha256"],
            "run_id": row["score"]["run_id"],
            "check_omitted": dict(control),
            "check_present": dict(treatment),
            "correct_count_difference_check_present_minus_omitted": (
                treatment["correct"] - control["correct"]),
            "control_repeated_rejected_rule_opportunity": (
                control["repeated_rejected_error"] > 0),
            "answerability_gate": row["score"]["interpretability"]["answerability_gate"],
            "rejected_rule_opportunity_gate": row["score"]["interpretability"]["rejected_rule_opportunity_gate"],
        })

    transition_table = {before: {after: transitions[before][after] for after in OUTCOMES}
        for before in OUTCOMES}
    return {
        "schema_version": "sentientos.affine_vector_check_positive_evidence_answer_free_cohort:v1",
        "cohort_id": cohort.get("cohort_id"),
        "instruction_variant": EXPECTED_VARIANT,
        "intervention": EXPECTED_INTERVENTION,
        "analysis_is_descriptive": True,
        "inference_performed": True,
        "learning_established": False,
        "pair_count": 6,
        "probe_count_per_pair_per_arm": 12,
        "total_probe_slots_per_arm": 72,
        "by_arm": {
            "vector_check_omitted": {key: totals["vector_check_omitted"][key] for key in OUTCOMES},
            "vector_check_present": {key: totals["vector_check_present"][key] for key in OUTCOMES},
        },
        "check_present_minus_omitted_correct_count": (
            totals["vector_check_present"]["correct"] - totals["vector_check_omitted"]["correct"]),
        "control_pairs_with_rejected_rule_opportunity": sum(
            row["control_repeated_rejected_rule_opportunity"]
            for row in pair_rows),
        "paired_outcome_transitions_check_omitted_to_check_present": transition_table,
        "pairs": pair_rows,
        "provenance": {
            "preflight_cohort_sha256": cohort_sha,
            "private_pair_score_file_sha256": sorted(score_file_hashes),
            "source_pair_scores_are_private": True,
            "answer_values_prompts_and_receipts_included": False,
        },
        "interpretation_limits": [
            "small_descriptive_cohort_only",
            "requires_control_answerability_and_rejected_rule_opportunity_for_interpretation",
            "does_not_establish_learning_or_a_general_treatment_effect",
            "does_not_change_the_live_prompt_default",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-report", type=Path, required=True)
    parser.add_argument("--score", type=Path, nargs="+", required=True,
        help="six private, answer-free pair score artifacts")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    private_score_roots = {path.parent for path in args.score}
    _require_output_outside(args.output,
        [args.cohort_report, *private_score_roots])
    cohort, cohort_sha = read_json(args.cohort_report)
    scores = [read_json(path) for path in args.score]
    report = aggregate(cohort, cohort_sha, scores)
    print(_persist_or_verify(report, args.output, verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
