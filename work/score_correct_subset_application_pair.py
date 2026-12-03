"""Reconstruct and descriptively score a frozen application-instruction pair."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.developmental_model_replacement_experiment import _objective_score
from sentientos.governed_local_model_invocation import validate_receipt
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import digest
from work.prepare_correct_subset_application_analysis import prepare as prepare_plan
from work.rootless_history_boundary_campaign import (
    _persist_or_verify, _require_output_outside,
)
from work.summarize_rootless_history_campaign_calibration import _read_json


PRESENT = "application_instruction_present"
OMITTED = "application_instruction_omitted"
OUTCOMES = ("correct", "incorrect", "abstained")


def prepare(preview_path: Path, verification_path: Path, source_cycle: Path,
        journal_root: Path, analysis_path: Path) -> tuple[dict[str, Any], ...]:
    plan = prepare_plan(preview_path, verification_path)
    preview = _read_json(preview_path)
    saved_plan = _read_json(analysis_path)
    if saved_plan != plan:
        raise ValueError("correct_subset_application_analysis_plan_reconstruction_mismatch")
    task = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(journal_root)).load_private_task_plan(
            task_digest=preview["task_digest"],
            task_plan_digest=preview["private_task_plan_digest"])
    descriptor = task.public_descriptor()
    specification = task.specification()
    probes = descriptor["probe_inputs"]
    answers = [specification["multiplier"] * probe + specification["offset"]
        for probe in probes]
    return plan, preview, task, probes, answers


def _reported_rule_summary(output_text: str, expected_answers: list[int],
        probes: list[int], task: Any) -> dict[str, Any]:
    try:
        decoded = json.loads(output_text, parse_constant=lambda value:
            (_ for _ in ()).throw(ValueError(value)))
    except (TypeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError("correct_subset_application_response_json_invalid") from exc
    if not isinstance(decoded, dict) or "inferred_relation" not in decoded:
        raise ValueError("correct_subset_application_response_relation_missing")
    relation = decoded["inferred_relation"]
    if relation is not None and (not isinstance(relation, dict)
            or set(relation) != {"multiplier", "offset"}
            or type(relation.get("multiplier")) is not int
            or type(relation.get("offset")) is not int
            or abs(relation["multiplier"]) > 1_000_000
            or abs(relation["offset"]) > 1_000_000):
        raise ValueError("correct_subset_application_response_relation_invalid")
    answers = decoded.get("answers")
    if not isinstance(answers, list) or len(answers) != len(probes):
        raise ValueError("correct_subset_application_response_answers_invalid")
    relation_matches = (None if relation is None else
        relation["multiplier"] == task.specification()["multiplier"]
        and relation["offset"] == task.specification()["offset"])
    consistent_count = (None if relation is None else sum(
        answer == relation["multiplier"] * probe + relation["offset"]
        for probe, answer in zip(probes, answers, strict=True)
        if type(answer) is int))
    return {
        "reported_relation_present": relation is not None,
        "reported_relation_matches_task_oracle": relation_matches,
        "answered_count": sum(type(answer) is int for answer in answers),
        "answers_consistent_with_reported_relation_count": consistent_count,
        "relation_values_retained": False,
        "private_reasoning_established": False,
    }


def score_run(prepared: tuple[dict[str, Any], ...], run_root: Path, *,
        allow_unscorable_response: bool = False,
        include_identity_copy_diagnostic: bool = False) -> dict[str, Any]:
    plan, preview, task, probes, expected = prepared
    registration = _read_json(run_root / "preregistration.json")
    registration_digest = registration.get("preregistration_digest")
    if (registration.get("schema_version") !=
            "sentientos.rootless_hermes_cycle_preregistration:v1"
            or run_root.name != "rootless-cognition-cycle-"
                + plan["analysis_plan_digest"][7:27]
            or registration.get("run_id") != run_root.name
            or digest(registration["model_identity"])
                != preview["source_model_identity_digest"]
            or registration.get("external_protocol_digest")
                != plan["analysis_plan_digest"].removeprefix("sha256:")
            or digest({key: value for key, value in registration.items()
                if key != "preregistration_digest"})
                != "sha256:" + str(registration_digest)):
        raise ValueError("correct_subset_application_run_preregistration_mismatch")
    prompts = {value.removeprefix("sha256:"): arm for arm, value in
        preview["invocation_prompt_digests"].items()}
    summaries: dict[str, dict[str, Any]] = {}
    outcome_rows: dict[str, list[str]] = {}
    answer_rows: dict[str, list[int | None]] = {}
    observed_at: dict[str, datetime] = {}
    response_failures: dict[str, str] = {}
    receipt_dir = run_root / "inference-custody/receipts"
    ablation = preview["correct_subset_application_instruction_ablation"]
    for path in sorted(receipt_dir.glob("*.json")):
        receipt = _read_json(path)
        request = receipt.get("request")
        linkage = request.get("linkage", {}) if isinstance(request, Mapping) else {}
        session = linkage.get("rootless_experimental_session", {})
        arm = prompts.get(request.get("prompt_digest")) if isinstance(
            request, Mapping) else None
        if session.get("run_id") != run_root.name:
            if arm is not None:
                raise ValueError("correct_subset_application_receipt_bound_to_wrong_run")
            continue
        if arm is None or arm in summaries:
            raise ValueError("correct_subset_application_unexpected_or_repeated_receipt")
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise ValueError("correct_subset_application_invalid_receipt:" + ",".join(reasons))
        binding = preview["owner_protocol_bindings"][arm]
        upstream = request.get("upstream_evidence", {})
        projection = upstream.get("task_family_history_prompt_projection", {})
        target_ablation = projection.get("correct_subset_application_instruction_ablation")
        if (receipt.get("receipt_id") != path.stem
                or receipt.get("status") != "admitted_completed"
                or receipt.get("fallback_occurred") is not False
                or (receipt.get("output_truncated") is not False
                    and not (allow_unscorable_response
                        and receipt.get("output_truncated") is True))
                or receipt.get("effects", {}).get("local_model_inference") is not True
                or receipt.get("purpose") !=
                    "resident_developmental_history_intervention_experiment"
                or session.get("preregistration_digest") != registration_digest
                or session.get("production_authority") is not False
                or request.get("active_model_identity") != registration["model_identity"]
                or digest(receipt.get("generation_config"))
                    != preview["generation_config_digest"]
                or upstream.get("objective_task_digest") != preview["task_digest"]
                or upstream.get("objective_task_plan_digest")
                    != binding["objective_task_plan_digest"]
                or upstream.get("snapshot_digest") != preview["snapshot_digest"]
                or linkage.get("condition_group") != binding["execution_tick_id"]
                    + ":retrieval-comparison"
                or linkage.get("condition_id") != "history_present"
                or linkage.get("history_present") is not True
                or projection.get("governed_request_prompt_digest")
                    != request.get("prompt_digest")
                or (arm == OMITTED and target_ablation != ablation)
                or (arm == PRESENT and target_ablation is not None)):
            raise ValueError("correct_subset_application_receipt_pair_binding_mismatch:" + arm)
        objective_plan = {"task": task.specification(),
            "task_descriptor": task.public_descriptor(),
            "plan_digest": upstream["objective_task_plan_digest"]}
        score = _objective_score(objective_plan, receipt.get("output_text"),
            receipt.get("output_digest"),
            output_truncated=receipt.get("output_truncated") is True)
        observed_at[arm] = datetime.fromisoformat(receipt["observed_at"])
        if score.get("status") in {
                "invalid_answer", "output_unavailable", "output_truncated"}:
            if not allow_unscorable_response:
                raise ValueError("correct_subset_application_response_contract_failure:" + arm)
            response_failures[arm] = score["status"]
            summaries[arm] = {
                "receipt_digest": receipt["receipt_digest"],
                "objective_score_digest": score["score_digest"],
            }
            if include_identity_copy_diagnostic:
                summaries[arm]["identity_copy_answer_diagnostic"] = {
                    "status": "response_contract_failure",
                    "failure_status": score["status"],
                    "answers_equal_to_probe_count": None,
                    "incorrect_answers_equal_to_probe_count": None,
                    "answered_probe_count": None,
                    "probe_count": len(probes),
                    "answer_values_retained": False,
                }
            continue
        labels = []
        for row, probe, answer in zip(score["probe_results"], probes, expected,
                strict=True):
            observed = row.get("observed_answer")
            if (row.get("probe_input") != probe
                    or (observed is not None and type(observed) is not int)
                    or row.get("correct") != (observed == answer
                        if type(observed) is int else None)):
                raise ValueError("correct_subset_application_score_oracle_disagreement")
            labels.append("abstained" if observed is None else
                "correct" if observed == answer else "incorrect")
        counts = Counter(labels)
        summary = {
            "outcome_counts": {outcome: counts[outcome] for outcome in OUTCOMES},
            "answered_count": len(labels) - counts["abstained"],
            "correct_count": counts["correct"],
            "answered_confidence_brier_squared_error_sum": score[
                "brier_squared_error_sum_basis_points_squared"],
            "brier_scored_answer_count": score["brier_scored_answer_count"],
            "receipt_digest": receipt["receipt_digest"],
            "objective_score_digest": score["score_digest"],
        }
        if include_identity_copy_diagnostic:
            observed_answers = [row["observed_answer"]
                for row in score["probe_results"]]
            summary["identity_copy_answer_diagnostic"] = {
                "status": "scored",
                "failure_status": None,
                "answers_equal_to_probe_count": sum(
                    type(answer) is int and answer == probe
                    for probe, answer in zip(probes, observed_answers,
                        strict=True)),
                "incorrect_answers_equal_to_probe_count": sum(
                    type(answer) is int and answer == probe
                        and answer != expected_answer
                    for probe, answer, expected_answer in zip(probes,
                        observed_answers, expected, strict=True)),
                "answered_probe_count": sum(
                    type(answer) is int for answer in observed_answers),
                "probe_count": len(probes),
                "answer_values_retained": False,
            }
        if getattr(task, "response_contract_version", 1) == 2:
            summary["response_v2_relation_diagnostic"] = _reported_rule_summary(
                receipt["output_text"], expected, probes, task)
        summaries[arm] = summary
        outcome_rows[arm] = labels
        answer_rows[arm] = [row["observed_answer"]
            for row in score["probe_results"]]
    if (set(summaries) != {PRESENT, OMITTED}
            or any(stamp.utcoffset() is None for stamp in observed_at.values())
            or observed_at[preview["arm_order"][0]] >= observed_at[
                preview["arm_order"][1]]):
        raise ValueError("correct_subset_application_receipt_pair_incomplete_or_out_of_order")
    if response_failures:
        semantic = {
            "schema_version": "sentientos.correct_subset_application_pair_unscorable:v1",
            "run_id": run_root.name,
            "analysis_plan_digest": plan["analysis_plan_digest"],
            "preflight_report_digest": plan["preflight_report_digest"],
            "owner_pair_preview_digest": preview["pair_preview_digest"],
            "probe_count": len(probes),
            "response_contract_failure_status_by_arm": {
                arm: response_failures.get(arm) for arm in (PRESENT, OMITTED)},
            "by_arm": {arm: {
                "receipt_digest": summaries[arm]["receipt_digest"],
                "objective_score_digest": summaries[arm]["objective_score_digest"],
                "response_contract_failure_count": int(arm in response_failures),
            } for arm in (PRESENT, OMITTED)},
            "analysis_is_descriptive_single_pair": True,
            "learning_established": False,
            "authority": False,
        }
        return {**semantic, "score_digest": digest(semantic)}
    transitions = Counter(zip(outcome_rows[OMITTED], outcome_rows[PRESENT],
        strict=True))
    same_wrong_answer_count = changed_wrong_answer_count = 0
    for before, after, expected_answer in zip(
            answer_rows[OMITTED], answer_rows[PRESENT], expected, strict=True):
        if (type(before) is int and type(after) is int
                and before != expected_answer and after != expected_answer):
            if before == after:
                same_wrong_answer_count += 1
            else:
                changed_wrong_answer_count += 1
    if (same_wrong_answer_count + changed_wrong_answer_count
            != transitions["incorrect", "incorrect"]):
        raise ValueError("correct_subset_application_answer_dynamics_mismatch")
    report = {
        "schema_version": "sentientos.correct_subset_application_pair_score:v2",
        "run_id": run_root.name,
        "analysis_plan_digest": plan["analysis_plan_digest"],
        "preflight_report_digest": plan["preflight_report_digest"],
        "owner_pair_preview_digest": preview["pair_preview_digest"],
        "probe_count": len(probes),
        "by_arm": summaries,
        "application_instruction_present_minus_omitted_correct_count": (
            summaries[PRESENT]["correct_count"] - summaries[OMITTED]["correct_count"]),
        "omitted_to_present_outcome_transitions": {
            before: {after: transitions[before, after] for after in OUTCOMES}
            for before in OUTCOMES},
        "incorrect_to_incorrect_answer_comparison": {
            "paired_incorrect_count": (same_wrong_answer_count
                + changed_wrong_answer_count),
            "same_wrong_answer_count": same_wrong_answer_count,
            "changed_wrong_answer_count": changed_wrong_answer_count,
            "answer_values_retained": False,
        },
        "analysis_is_descriptive_single_pair": True,
        "learning_established": False,
        "authority": False,
    }
    return {**report, "score_digest": digest(report)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, required=True)
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--analysis-plan", type=Path, required=True)
    parser.add_argument("--source-cycle", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--run-root", type=Path)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    roots = [args.source_cycle, args.journal_root] + (
        [args.run_root] if args.run_root else [])
    _require_output_outside(args.output, roots)
    prepared = prepare(args.preview, args.verification, args.source_cycle,
        args.journal_root, args.analysis_plan)
    report = (score_run(prepared, args.run_root.resolve(strict=True))
        if args.run_root else prepared[0])
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
