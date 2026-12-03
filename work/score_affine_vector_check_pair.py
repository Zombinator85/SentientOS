"""Freeze the paired vector-check endpoints, or score a completed rootless run on CPU."""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_historical_examples_pair import verify_preflight_report
from scripts.verify_negative_guidance_pair_shadow_score import _answer_key
from sentientos.developmental_history_intervention_experiment import DevelopmentalExperimentStore
from sentientos.developmental_model_replacement_experiment import _objective_score
from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.resident_developmental_cognition import _history_context_packet
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside
from work.summarize_rootless_history_campaign_calibration import _read_json


CONTROL = "vector_check_omitted"
TREATMENT = "vector_check_present"
OUTCOMES = ("correct", "repeated_rejected_error", "other_error", "abstained")


def prepare(preview_path: Path, source: Path, journal: Path,
        history_record_allowlist_path: Path | None = None,
        task_commitment_key_file: Path | None = None):
    preview = _read_json(preview_path)
    if (preview.get("schema_version") not in {
            "sentientos.resident_vector_check_prompt_preview:v1",
            "sentientos.resident_vector_check_prompt_preview:v2"}
            or preview["cycle_root_id"] != source.name):
        raise ValueError("vector check source checkpoint mismatch")
    task_commitment_nonces = None
    task_commitment_key_file_sha256 = None
    if task_commitment_key_file is not None:
        from scripts.preflight_resident_historical_examples_pair import (
            _read_private_task_commitment_key,
        )
        master_key, task_commitment_key_file_sha256 = (
            _read_private_task_commitment_key(task_commitment_key_file))
        from sentientos.developmental_model_replacement_experiment import (
            derive_rootless_task_commitment_nonces,
        )
        task_commitment_nonces = derive_rootless_task_commitment_nonces(
            master_key, seed=preview["task_generation_seed"],
            task_family_id=preview["task_family_id"])
    verification = verify_preflight_report(cycle_root=source, journal_root=journal,
        report_path=preview_path, seed=preview["task_generation_seed"],
        task_family_id=preview["task_family_id"],
        history_record_allowlist_file=history_record_allowlist_path,
        task_commitment_nonces=task_commitment_nonces,
        task_commitment_key_file_sha256=task_commitment_key_file_sha256,
        owner_prompt_char_budget=preview.get("owner_prompt_char_budget"))
    task = HistoricalExamplesPairJournal(store=DevelopmentalExperimentStore(journal)).load_private_task_plan(
        task_digest=preview["task_digest"], task_plan_digest=preview["private_task_plan_digest"])
    probes, key = _answer_key(task, preview)
    identity = _read_json(source / "cycle-result.json")["active_model_identity"]
    if digest(identity) != preview["source_model_identity_digest"]:
        raise ValueError("vector check source identity mismatch")
    ablation = preview["affine_vector_check_ablation"]
    guesses = []
    for rid, record_digest in zip(ablation["selected_record_ids"],
            ablation["selected_record_digests"], strict=True):
        if not re.fullmatch(r"devrec-[0-9a-f]{24}", rid):
            raise ValueError("vector check history ID invalid")
        record = _read_json(source / "resident-cognition/history/records" / (rid + ".json"))
        if record["record_id"] != rid or record["record_digest"] != record_digest:
            raise ValueError("vector check history record mismatch")
        packet = _history_context_packet(record, task_family_id=preview["task_family_id"],
            target_model_identity=identity, compact_for_input_budget=True)
        for item in packet.get("task_relevant_experience", ()):
            guess = (item.get("prior_incorrect_examples") or {}).get("rejected_affine_guess")
            if guess:
                guesses.append({"record_id": rid, "record_digest": record_digest, "rejected_affine_guess": guess})
    if (len(guesses) != 1 or ablation["rejected_guess_count"] != 1
            or digest(guesses) != ablation["rejected_guess_digest"]):
        raise ValueError("this analysis requires one exact score-bound rejected guess")
    rejected = guesses[0]["rejected_affine_guess"]
    match = re.fullmatch(r"output = (-?\d+) \* input ([+-]) (\d+)", rejected["rejected_relation"])
    if not match:
        raise ValueError("unrecognized historical affine relation")
    multiplier, sign, magnitude = match.groups()
    offset = int(magnitude) if sign == "+" else -int(magnitude)
    rejected_answers = [int(multiplier) * value + offset for value in probes]
    expected = [key[binding] for binding in preview["probe_binding_digests"]]
    plan = {
        "schema_version": ("sentientos.affine_vector_check_analysis_plan:v2"
            if preview.get("schema_version") ==
                "sentientos.resident_vector_check_prompt_preview:v2" else
            "sentientos.affine_vector_check_analysis_plan:v1"),
        "preflight_report_digest": verification["preflight_report_digest"],
        "owner_pair_preview_digest": preview["pair_preview_digest"],
        "arm_order": preview["arm_order"], "probe_count": len(probes),
        "answer_key_digest": preview["answer_key_digest"], "source_guess_digest": rejected["guess_digest"],
        "rejected_prediction_vector_digest": digest(rejected_answers),
        "coincident_correct_and_rejected_prediction_count": sum(
            a == b for a, b in zip(expected, rejected_answers, strict=True)),
        "primary_endpoint": "treatment_minus_control_correct_count_on_all_probes",
        "secondary_endpoints": ["control_to_treatment_outcome_counts", "answered_count_by_arm",
            "answered_matches_to_rejected_prediction", "complete_vector_repeats_rejected_prediction",
            "answered_confidence_brier_sum_and_count"],
        "outcomes_in_precedence_order": list(OUTCOMES),
        "coincident_prediction_policy": "score_correct_and_count_match",
        "missing_or_invalid_arm_policy": "pair_unscorable_no_imputation_or_arm_substitution",
        "analysis_unit": "one_paired_task_with_multiple_probes_in_each_response",
        "inferential_significance_test": False, "inference_performed": False,
    }
    if plan["schema_version"] == "sentientos.affine_vector_check_analysis_plan:v2":
        plan["interpretability_gates"] = {
            "schema_version": "sentientos.affine_vector_check_interpretability_gates:v1",
            "minimum_control_answered_count": 1,
            "minimum_control_repeated_rejected_error_count": 1,
            "answerability_failure_interpretation": (
                "do_not_interpret_zero_effect_as_evidence_against_feedback"),
            "rejected_rule_opportunity_failure_interpretation": (
                "prevention_of_rejected_rule_repetition_not_assessed"),
        }
    instruction_variant = ablation.get("check_instruction_variant")
    if instruction_variant is not None:
        if instruction_variant != "positive_evidence_rederive_v1":
            raise ValueError("vector check instruction variant is not recognized")
        plan["check_instruction_variant"] = instruction_variant
    return {**plan, "analysis_plan_digest": digest(plan)}, preview, task, expected, rejected_answers


def classify(score: dict, expected: list[int], rejected: list[int], probes: list[int]):
    if score["status"] not in {"correct", "incorrect", "selective"}:
        # The rootless runner persists only token-shaped failure codes. Keep
        # this diagnostic specific without ever including response content.
        raise ValueError("vector_check_answer_vector_malformed_or_missing")
    labels = []
    matches = 0
    for row, value, wrong, probe in zip(score["probe_results"], expected, rejected, probes, strict=True):
        answer = row["observed_answer"]
        correct = answer == value if type(answer) is int else None
        if (row["probe_input"] != probe or row["correct"] is not correct
                or (answer is not None and type(answer) is not int)):
            raise ValueError("private answer key disagrees with objective scorer")
        if answer is None:
            labels.append("abstained")
        elif correct:
            labels.append("correct")
        elif answer == wrong:
            labels.append("repeated_rejected_error")
        else:
            labels.append("other_error")
        matches += answer == wrong
    counts = Counter(labels)
    answered = len(labels) - counts["abstained"]
    if score["correct_count"] != counts["correct"] or score["answered_count"] != answered:
        raise ValueError("vector check aggregate disagrees with objective scorer")
    return labels, {
        "outcome_counts": {label: counts[label] for label in OUTCOMES}, "answered_count": answered,
        "answered_matches_to_rejected_prediction": matches,
        "complete_vector_repeats_rejected_prediction": matches == len(labels),
        "answered_confidence_brier_squared_error_sum": score["brier_squared_error_sum_basis_points_squared"],
        "brier_scored_answer_count": score["brier_scored_answer_count"],
    }


def paired_outcomes(control: list[str], treatment: list[str]) -> dict:
    transitions = Counter(zip(control, treatment, strict=True))
    return {before: {after: transitions[before, after] for after in OUTCOMES} for before in OUTCOMES}


def score_run(prepared, run: Path, *, simulation: bool = False) -> dict:
    plan, preview, task, expected, rejected = prepared
    registration = _read_json(run / "preregistration.json")
    registration_digest = registration["preregistration_digest"]
    if (registration.get("schema_version") != "sentientos.rootless_hermes_cycle_preregistration:v1"
            or run.name != "rootless-cognition-cycle-" + plan["analysis_plan_digest"][7:27]
            or registration["run_id"] != run.name
            or digest(registration["model_identity"]) != preview["source_model_identity_digest"]
            or registration["external_protocol_digest"] !=
            plan["analysis_plan_digest"].removeprefix("sha256:")
            or digest({k: v for k, v in registration.items() if k != "preregistration_digest"})
                != "sha256:" + registration_digest):
        raise ValueError("run preregistration does not bind the frozen analysis")
    arms_by_digest = {value.removeprefix("sha256:"): arm for arm, value in preview["invocation_prompt_digests"].items()}
    arm_labels, summaries, times = {}, {}, {}
    directory = run / "inference-custody/receipts"
    ablation = preview["affine_vector_check_ablation"]
    for path in sorted(directory.glob("*.json")):
        receipt = _read_json(path)
        request = receipt["request"]
        linkage = request.get("linkage") or {}
        session = linkage.get("rootless_experimental_session") or {}
        arm = arms_by_digest.get(request.get("prompt_digest"))
        if session.get("run_id") != run.name:
            if arm is not None:
                raise ValueError(
                    "frozen vector check prompt receipt is bound to another run")
            continue  # A seeded checkpoint can contain other runs' receipts.
        upstream = request.get("upstream_evidence") or {}
        if arm is None or arm in summaries:
            raise ValueError("unexpected or repeated attempt on the frozen task")
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise ValueError("invalid vector check receipt: " + ",".join(reasons))
        binding = preview["owner_protocol_bindings"][arm]
        projection = upstream.get("task_family_history_prompt_projection") or {}
        records = projection.get("records", [])
        expected_ablation = ablation if arm == CONTROL else None
        if (receipt["receipt_id"] != path.stem or receipt["status"] != "admitted_completed"
                or (simulation and receipt["reason_codes"] != ["cpu_fixture"])
                or receipt["fallback_occurred"] is not False or receipt["output_truncated"] is not False
                or receipt["effects"]["local_model_inference"] is not (not simulation)
                or receipt["purpose"] != "resident_developmental_history_intervention_experiment"
                or session.get("preregistration_digest") != registration_digest
                or session.get("session_id") != registration["session_id"]
                or session.get("production_authority") is not False
                or session.get("model_manifest_digest") != registration["model_manifest_digest"]
                or session.get("runtime_bundle_digest") != registration["runtime_bundle_digest"]
                or session.get("active_model_identity_digest") != digest(
                    {"identity": registration["model_identity"]}).removeprefix("sha256:")
                or digest(request["active_model_identity"]) != preview["source_model_identity_digest"]
                or digest(receipt["generation_config"]) != preview["generation_config_digest"]
                or upstream.get("objective_task_digest") != preview["task_digest"]
                or upstream.get("objective_task_plan_digest") != binding["objective_task_plan_digest"]
                or upstream.get("snapshot_digest") != preview["snapshot_digest"]
                or linkage.get("condition_group") != binding["execution_tick_id"] + ":retrieval-comparison"
                or linkage.get("condition_id") != "history_present" or linkage.get("history_present") is not True
                or projection.get("governed_request_prompt_digest") != request["prompt_digest"]
                or projection.get("affine_vector_check_ablation") != expected_ablation
                or [row["record_id"] for row in records] != ablation["selected_record_ids"]
                or [row["record_digest"] for row in records] != ablation["selected_record_digests"]
                or any(row.get("prompt_packet_serialization_present") is not True for row in records)):
            raise ValueError("vector check receipt does not match the frozen arm: " + arm)
        objective_plan = {"task": task.specification(), "task_descriptor": task.public_descriptor(),
            "plan_digest": upstream["objective_task_plan_digest"]}
        score = _objective_score(objective_plan, receipt["output_text"], receipt["output_digest"])
        arm_labels[arm], summary = classify(score, expected, rejected, objective_plan["task"]["probe_inputs"])
        summaries[arm] = {**summary, "receipt_digest": receipt["receipt_digest"],
            "request_digest": request["request_digest"], "objective_score_digest": score["score_digest"]}
        times[arm] = datetime.fromisoformat(receipt["observed_at"])
    if (set(summaries) != {CONTROL, TREATMENT} or any(t.utcoffset() is None for t in times.values())
            or times[plan["arm_order"][0]] >= times[plan["arm_order"][1]]):
        raise ValueError("receipt pair incomplete or outside frozen order")
    score_plan_v2 = plan.get("schema_version") == "sentientos.affine_vector_check_analysis_plan:v2"
    positive_evidence_score = (
        plan.get("check_instruction_variant") == "positive_evidence_rederive_v1")
    if positive_evidence_score and not score_plan_v2:
        raise ValueError("positive_evidence_pair_score_requires_plan_v2")
    report = {"schema_version": (
        "sentientos.affine_vector_check_simulation_score:v3"
            if simulation and positive_evidence_score else
        "sentientos.affine_vector_check_pair_score:v3"
            if positive_evidence_score else
        "sentientos.affine_vector_check_simulation_score:v2" if simulation and score_plan_v2 else
        "sentientos.affine_vector_check_pair_score:v2" if score_plan_v2 else
        "sentientos.affine_vector_check_simulation_score:v1" if simulation else
        "sentientos.affine_vector_check_pair_score:v1"), "inference_performed": not simulation,
        "run_id": run.name,
        "analysis_plan_digest": plan["analysis_plan_digest"], "preregistration_digest": registration_digest,
        "probe_count": len(expected), "by_arm": summaries,
        "treatment_minus_control_correct_count": arm_labels[TREATMENT].count("correct") - arm_labels[CONTROL].count("correct"),
        "control_to_treatment_outcome_counts": paired_outcomes(arm_labels[CONTROL], arm_labels[TREATMENT]),
        "learning_established": False}
    if positive_evidence_score:
        report.update({
            "task_digest": preview["task_digest"],
            "task_generation_seed": preview["task_generation_seed"],
            "pair_preview_digest": preview["pair_preview_digest"],
            "probe_binding_set_digest": digest(sorted(
                preview["probe_binding_digests"])),
        })
    if "check_instruction_variant" in plan:
        report["check_instruction_variant"] = plan["check_instruction_variant"]
    if plan.get("schema_version") == "sentientos.affine_vector_check_analysis_plan:v2":
        gates = plan.get("interpretability_gates")
        if (not isinstance(gates, dict)
                or gates.get("schema_version") !=
                    "sentientos.affine_vector_check_interpretability_gates:v1"
                or gates.get("minimum_control_answered_count") != 1
                or gates.get("minimum_control_repeated_rejected_error_count") != 1):
            raise ValueError("vector_check_interpretability_gates_invalid")
        control_counts = summaries[CONTROL]["outcome_counts"]
        control_answered = sum(control_counts[key]
            for key in ("correct", "repeated_rejected_error", "other_error"))
        control_rejected_errors = control_counts["repeated_rejected_error"]
        answerability_met = control_answered >= gates[
            "minimum_control_answered_count"]
        rejected_error_opportunity_met = control_rejected_errors >= gates[
            "minimum_control_repeated_rejected_error_count"]
        report["interpretability"] = {
            "answerability_gate": "met" if answerability_met else "not_met",
            "control_answered_count": control_answered,
            "rejected_rule_opportunity_gate": (
                "met" if rejected_error_opportunity_met else "not_met"),
            "control_repeated_rejected_error_count": control_rejected_errors,
            "effect_on_answering_interpretable": answerability_met,
            "rejected_rule_repetition_prevention_interpretable": (
                rejected_error_opportunity_met),
            "learning_established": False,
        }
    return {**report, "score_digest": digest(report)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "source-cycle", "journal-root", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--run-root", type=Path, help="completed paired run to score")
    parser.add_argument("--frozen-plan", type=Path, help="analysis plan registered before execution")
    parser.add_argument("--history-record-allowlist-file", type=Path,
        help="exact history set used to freeze the preview")
    parser.add_argument("--shared-task-commitment-key-file", type=Path,
        help="private key used to derive the preview's task commitments")
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    if bool(args.run_root) != bool(args.frozen_plan):
        parser.error("--run-root and --frozen-plan must be used together")
    roots = [args.source_cycle, args.journal_root] + ([args.run_root] if args.run_root else [])
    _require_output_outside(args.output, roots)
    prepared = prepare(args.preview, args.source_cycle, args.journal_root,
        args.history_record_allowlist_file,
        args.shared_task_commitment_key_file)
    report = prepared[0]
    if args.run_root:
        if _read_json(args.frozen_plan) != report:
            raise ValueError("frozen analysis plan reconstruction mismatch")
        report = score_run(prepared, args.run_root)
    print(_persist_or_verify(report, args.output, verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
