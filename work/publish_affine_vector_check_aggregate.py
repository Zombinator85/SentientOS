"""Build answer-free public aggregates from private vector-check summaries."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


OUTCOMES = ("correct", "repeated_rejected_error", "other_error", "abstained")


def read_json(path: Path) -> tuple[dict, str]:
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def arm_counts(arm: dict) -> dict[str, int]:
    counts = {key: int(arm.get(key, 0)) for key in OUTCOMES}
    counts["answered"] = int(arm.get("answered", 0))
    if counts["answered"] != sum(counts[key] for key in OUTCOMES if key != "abstained"):
        raise ValueError("arm answered count does not reconcile")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--five-pair", type=Path, required=True)
    parser.add_argument("--six-pair", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    five, five_sha = read_json(args.five_pair)
    six, six_sha = read_json(args.six_pair)
    if five.get("schema_version") != "sentientos.affine_vector_check_five_pair_descriptive_summary:v1":
        raise ValueError("unexpected five-pair summary schema")
    if six.get("schema_version") != "sentientos.affine_vector_check_followup_cohort_summary:v1":
        raise ValueError("unexpected six-pair summary schema")
    if five.get("pair_count") != 5 or six.get("pair_count") != 6:
        raise ValueError("unexpected scored pair count")

    five_arms = {"check_omitted": arm_counts(five["arms"]["check_omitted"]),
                 "check_present": arm_counts(five["arms"]["check_present"])}
    six_arms = {"check_omitted": arm_counts(six["arms"]["vector_check_omitted"]),
                "check_present": arm_counts(six["arms"]["vector_check_present"])}
    if any(sum(row[key] for key in OUTCOMES) != 60 for row in five_arms.values()):
        raise ValueError("five-pair arm totals do not reconcile to 60 probes")
    if any(sum(row[key] for key in OUTCOMES) != 72 for row in six_arms.values()):
        raise ValueError("six-pair arm totals do not reconcile to 72 probes")
    if five.get("total_probe_slots_per_arm") != 60 or six.get("total_probe_slots_per_arm") != 72:
        raise ValueError("declared probe totals mismatch")
    if five.get("history_record_set_digest") != six.get("history_record_set_digest"):
        raise ValueError("cohorts do not share the stated history set")

    six_scores = six["pair_scores"]
    if len(six_scores) != 6:
        raise ValueError("six-pair per-pair ledger is incomplete")
    if any(not {"score_digest", "analysis_plan_digest", "owner_pair_preview_digest"} <= row.keys()
           for row in six_scores):
        raise ValueError("six-pair source binding is incomplete")
    attrition = six.get("attrition", [])
    attrition_counts = {
        "inference_attempted_unscorable": sum(
            row.get("status") == "incomplete_unscorable" and row.get("inference_performed") is True
            for row in attrition),
        "excluded_before_inference": sum(row.get("status") == "excluded_before_inference" for row in attrition),
    }
    if attrition_counts != {"inference_attempted_unscorable": 2, "excluded_before_inference": 1}:
        raise ValueError("six-pair attrition does not match its frozen report")
    if six.get("control_rejected_rule_opportunity_pair_count") != sum(
            int(row.get("control_repeated_rejected_error_count", 0)) > 0 for row in six_scores):
        raise ValueError("six-pair rejected-rule opportunity count does not reconcile")
    transitions = six.get("paired_outcome_transition_counts")
    if set(transitions or {}) != set(OUTCOMES) or any(
            set(transitions[before]) != set(OUTCOMES) for before in OUTCOMES):
        raise ValueError("six-pair outcome transition table is incomplete")
    if any(sum(transitions[before].values()) != six_arms["check_omitted"][before]
           for before in OUTCOMES):
        raise ValueError("six-pair transition rows do not reconcile to control outcomes")
    if any(sum(transitions[before][after] for before in OUTCOMES) != six_arms["check_present"][after]
           for after in OUTCOMES):
        raise ValueError("six-pair transition columns do not reconcile to check-present outcomes")

    report = {
        "schema_version": "sentientos.affine_vector_check_answer_free_cohort_aggregate:v1",
        "analysis_is_descriptive": True,
        "learning_established": False,
        "inference_performed": False,
        "cohorts": [
            {
                "cohort": "initial_five_pair_v1",
                "source_summary_sha256": five_sha,
                "scored_pairs": 5,
                "probes_per_arm": 60,
                "arms": five_arms,
                "check_present_minus_omitted_correct_count": 0,
                "interpretation": "No correct answers or abstentions; check-present repeated the rejected rule more often.",
            },
            {
                "cohort": "independent_key_six_pair_v1",
                "source_summary_sha256": six_sha,
                "scored_pairs": 6,
                "probes_per_arm": 72,
                "arms": six_arms,
                "check_present_minus_omitted_correct_count": (
                    six_arms["check_present"]["correct"] - six_arms["check_omitted"]["correct"]),
                "control_pairs_with_rejected_rule_repetition": int(
                    six.get("control_rejected_rule_opportunity_pair_count", 0)),
                "paired_outcome_transitions_check_omitted_to_check_present": transitions,
                "attrition": attrition_counts,
                "interpretation": "No control repeated the rejected rule, so prevention was not assessed in this cohort.",
            },
        ],
        "provenance": {
            "source_summaries_are_private": True,
            "source_summary_sha256": [five_sha, six_sha],
            "history_record_set_digest": five["history_record_set_digest"],
            "six_pair_source_bound_score_records": len(six_scores),
            "six_pair_source_bound_analysis_plans": len(six_scores),
            "six_pair_source_bound_prompt_previews": len(six_scores),
        },
        "limits": [
            "cohorts_are_separate_and_must_not_be_pooled",
            "small_descriptive_cohorts_only",
            "does_not_establish_learning_or_a_general_treatment_effect",
            "aggregate_is_answer_free_and_does_not_publish_prompts_or_receipts",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
