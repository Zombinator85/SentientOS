"""Write an answer-free pattern diagnostic for a completed negative-guidance pair."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import DevelopmentalExperimentStore
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import (
    ARMS,
    NegativeGuidancePairJournal,
    digest,
    verify_negative_guidance_arm_receipt,
)
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside
from work.summarize_rootless_history_campaign_calibration import _read_json


def _integer_affine_fit(probes: list[int], answers: list[int | None]) -> str:
    points = [(x, y) for x, y in zip(probes, answers, strict=True)
        if type(y) is int]
    if len(points) < 3 or len({x for x, _ in points}) < 3:
        return "insufficient_answered_inputs"
    ordered = sorted(points)
    (x1, y1), (x2, y2) = next((left, right)
        for left in ordered for right in ordered if left[0] != right[0])
    dx, dy = x2 - x1, y2 - y1
    if dy % dx:
        return "no_single_integer_affine_fit"
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    return ("single_integer_affine_fit" if all(
        y == multiplier * x + offset for x, y in ordered)
        else "no_single_integer_affine_fit")


def diagnose(*, preview: dict, verification: dict, analysis_plan: dict,
        run_root: Path, journal_root: Path, shadow_score: dict) -> dict:
    if (verification.get("pair_preview_digest") != preview.get("pair_preview_digest")
            or verification.get("preflight_report_digest") != digest(preview)):
        raise ValueError("negative-guidance preflight verification binding mismatch")
    semantic_plan = {key: value for key, value in analysis_plan.items()
        if key != "analysis_plan_digest"}
    planned_preview_digest = analysis_plan.get("pair_preview_digest",
        analysis_plan.get("owner_pair_preview_digest"))
    if (analysis_plan.get("analysis_plan_digest") != digest(semantic_plan)
            or analysis_plan.get("protocol_digest") != preview.get(
                "negative_guidance_execution_protocol", {}).get("protocol_digest")
            or planned_preview_digest != preview.get("pair_preview_digest")):
        raise ValueError("negative-guidance analysis plan binding mismatch")
    slot = _read_json(run_root / "negative_guidance_pair_slot_result.json")
    if (slot.get("status") != "completed"
            or slot.get("run_id") != run_root.name
            or slot.get("preflight_protocol_digest") != analysis_plan[
                "protocol_digest"]
            or slot.get("score_digest") != shadow_score.get(
                "owner_score_digest")
            or shadow_score.get("owner_score_recomputed_match") is not True):
        raise ValueError("negative-guidance run and shadow score are not bound")
    runtime_digest = slot.get("runtime_protocol_digest")
    store = DevelopmentalExperimentStore(journal_root)
    protocol = NegativeGuidancePairJournal(store=store).load_protocol(runtime_digest)
    task = HistoricalExamplesPairJournal(store=store).load_private_task_plan(
        task_digest=protocol["task_digest"],
        task_plan_digest=protocol["private_task_plan_digest"])
    response_schema_version = task.public_descriptor().get(
        "response_schema_version")
    probes = task.specification().get("probe_inputs")
    planned_conditions = analysis_plan.get("conditions")
    if (not isinstance(probes, list) or len(probes) != analysis_plan["probe_count"]
            or not isinstance(planned_conditions, list)
            or len(planned_conditions) != len(ARMS)
            or set(planned_conditions) != set(ARMS)
            or protocol.get("conditions") != planned_conditions
            or protocol.get("base_preflight_protocol_digest") !=
                analysis_plan["protocol_digest"]):
        raise ValueError("negative-guidance task or runtime protocol mismatch")
    arm_by_prompt = {value.removeprefix("sha256:"): arm
        for arm, value in protocol["invocation_prompt_digests"].items()}
    answers: dict[str, list[int | None]] = {}
    receipt_digests: dict[str, str] = {}
    for path in sorted((run_root / "inference-custody/receipts").glob("*.json")):
        receipt = _read_json(path)
        request = receipt.get("request", {})
        session = (request.get("linkage", {}).get(
            "rootless_experimental_session", {}))
        arm = arm_by_prompt.get(request.get("prompt_digest"))
        if session.get("run_id") != run_root.name or arm is None:
            continue
        if arm in answers:
            raise ValueError("duplicate negative-guidance arm receipt")
        verify_negative_guidance_arm_receipt(
            protocol=protocol, arm=arm, receipt=receipt)
        decoded = json.loads(receipt["output_text"])
        vector = decoded.get("answers") if isinstance(decoded, dict) else None
        if (not isinstance(vector, list) or len(vector) != len(probes)
                or any(value is not None and type(value) is not int
                    for value in vector)):
            raise ValueError("negative-guidance output vector invalid")
        answers[arm] = vector
        receipt_digests[arm] = receipt["receipt_digest"]
    if set(answers) != set(ARMS):
        raise ValueError("negative-guidance run lacks exactly two frozen arms")
    by_arm = {}
    for arm in ARMS:
        integer_values = [value for value in answers[arm] if type(value) is int]
        confidence_sum = shadow_score.get(
            "confidence_brier_squared_error_sums", {}).get(arm)
        confidence_count = shadow_score.get(
            "confidence_scored_counts", {}).get(arm)
        correct_count = shadow_score.get("correct_counts", {}).get(arm)
        if (type(confidence_sum) is not int or confidence_sum < 0
                or type(confidence_count) is not int
                or confidence_count != len(integer_values)
                or type(correct_count) is not int
                or correct_count < 0 or correct_count > confidence_count):
            raise ValueError("negative-guidance calibration summary invalid")
        max_confidence_count = (
            confidence_count if correct_count == 0
                and confidence_sum == confidence_count * 100_000_000
            else None)
        by_arm[arm] = {
            "answered_count": len(integer_values),
            "distinct_integer_answer_count": len(set(integer_values)),
            "input_copy_match_count": sum(
                x == value for x, value in zip(probes, answers[arm], strict=True)
                if type(value) is int),
            "integer_affine_fit_status": _integer_affine_fit(
                probes, answers[arm]),
            "answered_incorrect_count": confidence_count - correct_count,
            "confidence_brier_squared_error_sum_basis_points_squared":
                confidence_sum,
            "mean_brier_score_millionths": (
                (confidence_sum + confidence_count * 50)
                // (confidence_count * 100) if confidence_count else None),
            "max_confidence_answer_count_derived_from_maximal_brier_sum":
                max_confidence_count,
            "receipt_digest": receipt_digests[arm],
        }
    present = answers["negative_guidance_present"]
    omitted = answers["negative_guidance_omitted"]
    both_answered = [(left, right) for left, right in zip(
        present, omitted, strict=True) if type(left) is int and type(right) is int]
    ablation = preview.get("historical_negative_guidance_ablation", {})
    if (not isinstance(ablation, dict)
            or ablation.get("per_record_strategies_unchanged") is not True
            or ablation.get("accumulated_strategy_unchanged") is not True
            or type(ablation.get("removed_example_count")) is not int
            or type(ablation.get("retained_per_record_strategy_count")) is not int
            or not isinstance(preview.get("history_record_ids"), list)):
        raise ValueError("negative-guidance evidence exposure binding invalid")
    maximum_brier_every_arm = all(
        row["max_confidence_answer_count_derived_from_maximal_brier_sum"]
            == row["answered_count"]
        for row in by_arm.values())
    report = {
        "schema_version": "sentientos.negative_guidance_answer_pattern_diagnostic:v1",
        "run_id": run_root.name,
        "preflight_protocol_digest": slot["preflight_protocol_digest"],
        "runtime_protocol_digest": runtime_digest,
        "analysis_plan_digest": analysis_plan["analysis_plan_digest"],
        "owner_score_digest": shadow_score["owner_score_digest"],
        "probe_count": len(probes),
        **({"response_schema_version": response_schema_version}
            if response_schema_version is not None else {}),
        "evidence_exposure": {
            "selected_history_record_count": len(preview["history_record_ids"]),
            "retained_per_record_candidate_strategy_count": ablation[
                "retained_per_record_strategy_count"],
            "removed_score_bound_incorrect_example_count": ablation[
                "removed_example_count"],
            "candidate_strategies_unchanged_between_arms": True,
            "source": "verified compact-context preflight preview",
        },
        "by_arm": by_arm,
        "paired_answer_patterns": {
            "both_arms_answered_same_probe_count": len(both_answered),
            "same_answer_on_both_answered_count": sum(
                left == right for left, right in both_answered),
            "different_answer_on_both_answered_count": sum(
                left != right for left, right in both_answered),
        },
        "calibration_interpretation": (
            "Every answered response was incorrect. Each arm's Brier sum equals "
            "the maximum possible error for its scored-answer count, which "
            "mathematically implies every answered confidence was 10000 basis "
            "points."
            if maximum_brier_every_arm else
            "The Brier sums do not establish that every answered confidence was "
            "10000 basis points."),
        "privacy_posture": "No prompts or answer values are retained.",
    }
    model_rule_diagnostics = shadow_score.get(
        "model_reported_rule_diagnostics")
    if model_rule_diagnostics is not None:
        if (not isinstance(model_rule_diagnostics, dict)
                or set(model_rule_diagnostics) != set(ARMS)
                or any(not isinstance(row, dict)
                    or row.get("diagnostic_category") not in {
                        "relation_not_reported",
                        "reported_relation_disagrees_with_task_oracle",
                        "reported_relation_matches_oracle_no_answers_to_check",
                        "reported_relation_matches_oracle_some_answers_disagree",
                        "reported_relation_matches_oracle_all_answers_agree"}
                    or row.get("relation_values_retained") is not False
                    or row.get("private_reasoning_established") is not False
                    for row in model_rule_diagnostics.values())):
            raise ValueError("negative-guidance reported-rule diagnostic invalid")
        report["model_reported_rule_diagnostics"] = model_rule_diagnostics
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "verification", "analysis-plan", "run-root",
            "journal-root", "shadow-score", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    _require_output_outside(args.output,
        [args.run_root, args.journal_root])
    report = diagnose(preview=_read_json(args.preview),
        verification=_read_json(args.verification),
        analysis_plan=_read_json(args.analysis_plan),
        run_root=args.run_root, journal_root=args.journal_root,
        shadow_score=_read_json(args.shadow_score))
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
