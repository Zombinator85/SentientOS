"""Independently score the v5 history-derived relation as a shadow proposal.

This CPU-only replay uses the frozen vector-check task, answer-key commitment,
source-cycle records, and verified invocation receipts. It stores no relation,
answer, prompt, or raw history row in its output.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import stat
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    _objective_score,
)
from sentientos.developmental_history_intervention_experiment import DevelopmentalExperimentStore
from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.rootless_experimental_ollama_epistemic_session import (
    verify_rootless_historical_invocation_receipt,
)
from sentientos.resident_developmental_cognition import (
    _task_family_guidance_examples,
    _task_family_history_examples,
    _task_family_model_applicability,
)
from sentientos.resident_developmental_writeback import (
    DevelopmentalHistoryStore,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside
from work.summarize_rootless_history_campaign_calibration import _read_json
from scripts.verify_negative_guidance_pair_shadow_score import _answer_key, _strict_json_loads


OUTCOMES = ("correct", "wrong", "abstained")


def _private_cycle_index(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_candidate_cycle_index_symlink")
    resolved = path.resolve(strict=True)
    if (not resolved.is_dir() or os.name != "posix"
            or resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_candidate_cycle_index_not_private")
    return resolved


def _verify_experience_score_lineage(*, cycle_index: Path,
        experience: Mapping[str, Any], task_family_id: str
        ) -> dict[str, str]:
    run_id = experience.get("source_run_id")
    run_digest = experience.get("source_run_digest")
    task_digest = experience.get("source_task_digest")
    if (not isinstance(run_id, str)
            or re.fullmatch(r"devexp-run-[0-9a-f]{24}", run_id) is None
            or not isinstance(run_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", run_digest) is None
            or not isinstance(task_digest, str)):
        raise ValueError("history_candidate_source_score_identity_missing")
    run_files = list(cycle_index.glob(
        "*/resident-cognition/state/developmental_experiments/runs/"
        + run_id + ".json"))
    if len(run_files) != 1:
        raise ValueError("history_candidate_source_run_not_unique")
    run_file = run_files[0]
    run_cycle = run_file.parents[4]
    if (run_file.is_symlink() or run_cycle.is_symlink()
            or cycle_index not in run_cycle.resolve().parents):
        raise ValueError("history_candidate_source_run_path_invalid")

    def verify_invocation(observation: Mapping[str, Any]) -> Mapping[str, Any]:
        return verify_rootless_historical_invocation_receipt(
            cycle_root=run_cycle,
            receipt_id=observation["inference_receipt_id"],
            receipt_digest=observation["inference_receipt_digest"],
            expected_request_id=observation["request_id"],
            expected_request_digest=observation["request_digest"],
            expected_active_model_identity=observation[
                "active_model_identity"],
        )

    store = DevelopmentalExperimentStore(
        run_cycle / "resident-cognition" / "state",
        invocation_verifier=verify_invocation)
    projection = store.load_verified_task_family_score_support(
        run_id=run_id, expected_run_digest=run_digest,
        task_family_id=task_family_id, expected_task_digest=task_digest)
    scores = {row["condition_id"]: row
        for row in projection["condition_scores"]}
    score = scores.get("history_present")
    if (not isinstance(score, Mapping)
            or score.get("score_digest") != experience.get(
                "source_score_digest")
            or projection.get("active_model_identity_digest") != experience.get(
                "source_active_model_identity_digest")):
        raise ValueError("history_candidate_source_score_binding_mismatch")
    canonical_rows = score.get("examples")
    recorded_rows = experience.get("examples")
    required = {"probe_input", "observed_answer", "evaluator_correct"}
    if (not isinstance(canonical_rows, list)
            or not isinstance(recorded_rows, list)
            or not recorded_rows):
        raise ValueError("history_candidate_source_score_rows_invalid")
    canonical_by_input: dict[int, Mapping[str, Any]] = {}
    for canonical in canonical_rows:
        if (not isinstance(canonical, Mapping)
                or type(canonical.get("probe_input")) is not int
                or canonical["probe_input"] in canonical_by_input):
            raise ValueError("history_candidate_source_score_rows_invalid")
        canonical_by_input[canonical["probe_input"]] = canonical
    recorded_inputs: set[int] = set()
    for index, recorded in enumerate(recorded_rows):
        invalid: list[str] = []
        if not isinstance(recorded, Mapping):
            invalid.append("row_shape")
        else:
            if not required.issubset(recorded):
                invalid.append("required_fields")
            if set(recorded).difference(required | {"abstained"}):
                invalid.append("unexpected_fields")
            if type(recorded.get("probe_input")) is not int:
                invalid.append("probe_input_type")
            elif recorded["probe_input"] in recorded_inputs:
                invalid.append("duplicate_probe_input")
        if invalid:
            raise ValueError("history_candidate_recorded_score_row_invalid:"
                + str(index) + ":" + ",".join(invalid))
        canonical = canonical_by_input.get(recorded["probe_input"])
        if (not isinstance(canonical, Mapping)
                or any(recorded.get(field) != canonical.get(field)
                    for field in ("probe_input", "observed_answer",
                        "evaluator_correct"))
                or ("abstained" in recorded
                    and (score.get("score_schema_version") not in {
                            "sentientos.objective_task_score:v4",
                            "sentientos.objective_task_score:v5",
                            "sentientos.objective_task_score:v6"}
                        or type(recorded["abstained"]) is not bool
                        or recorded["abstained"] is not (
                            canonical.get("observed_answer") is None
                            and canonical.get("evaluator_correct") is None)))):
            raise ValueError("history_candidate_recorded_score_row_mismatch:" + str(index))
        recorded_inputs.add(recorded["probe_input"])
    return {"source_run_id": run_id,
        "source_run_digest": run_digest,
        "source_task_digest": task_digest,
        "source_score_digest": score["score_digest"],
        "source_score_schema_version": str(score["score_schema_version"]),
        "source_model_identity_digest": str(
            projection["active_model_identity_digest"])}


def classify_positive_support(positive_pairs: list[tuple[int, int]]) -> tuple[
        tuple[int, int] | None, str, int, int]:
    """Fit one integer-affine candidate and retain explicit withheld reasons."""
    if (not isinstance(positive_pairs, list)
            or any(not isinstance(pair, (tuple, list)) or len(pair) != 2
                or type(pair[0]) is not int or type(pair[1]) is not int
                for pair in positive_pairs)):
        raise ValueError("history_candidate_positive_support_invalid")
    normalized_pairs = [(pair[0], pair[1]) for pair in positive_pairs]
    distinct_inputs = sorted({probe for probe, _ in normalized_pairs})
    positive_count = len(normalized_pairs)
    if len(distinct_inputs) < 3:
        return (None, "not_projected_positive_support_insufficient",
            positive_count, len(distinct_inputs))
    ordered_pairs = sorted(set(normalized_pairs))
    x1, x2 = distinct_inputs[:2]
    y1 = next(answer for probe, answer in ordered_pairs if probe == x1)
    y2 = next(answer for probe, answer in ordered_pairs if probe == x2)
    dx, dy = x2 - x1, y2 - y1
    if dy % dx:
        return (None, "not_projected_non_integer_affine_support",
            positive_count, len(distinct_inputs))
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    if not all(answer == multiplier * probe + offset
            for probe, answer in normalized_pairs):
        return (None, "not_projected_conflicting_positive_support",
            positive_count, len(distinct_inputs))
    return ((multiplier, offset), "projected_shadow_only", positive_count,
        len(distinct_inputs))


def _history_candidate(*, source: Path, cycle_index: Path,
        preview: Mapping[str, Any],
        identity: Mapping[str, Any], projection_records: list[Mapping[str, Any]]) -> tuple[
            tuple[int, int] | None, str, int, int, list[dict[str, Any]]]:
    ablation = preview.get("affine_vector_check_ablation")
    record_ids = ablation.get("selected_record_ids") if isinstance(ablation, Mapping) else None
    record_digests = ablation.get("selected_record_digests") if isinstance(ablation, Mapping) else None
    if (not isinstance(record_ids, list) or not record_ids
            or not isinstance(record_digests, list)
            or len(record_ids) != len(record_digests)
            or any(not isinstance(record_id, str) for record_id in record_ids)
            or len(set(record_ids)) != len(record_ids)
            or len(projection_records) != len(record_ids)):
        raise ValueError("history_candidate_selection_invalid")

    positive_pairs: list[tuple[int, int]] = []
    selected: list[dict[str, Any]] = []
    history_store = DevelopmentalHistoryStore(
        source / "resident-cognition" / "history")
    admitted_records = history_store.load_verified_admitted_records(
        record_digests=dict(zip(record_ids, record_digests, strict=True)))
    admitted_by_id = {record.record_id: (record, receipt)
        for record, receipt in admitted_records}
    cycle_index = _private_cycle_index(cycle_index)
    task_family_id = preview.get("task_family_id")
    for record_id, record_digest, projected in zip(
            record_ids, record_digests, projection_records, strict=True):
        if (not isinstance(record_id, str) or not isinstance(record_digest, str)
                or not isinstance(projected, Mapping)
                or projected.get("record_id") != record_id
                or projected.get("record_digest") != record_digest):
            raise ValueError("history_candidate_record_binding_invalid")
        admitted = admitted_by_id.get(record_id)
        if not admitted:
            raise ValueError("history_candidate_source_record_digest_mismatch")
        stored_record, admission_receipt = admitted
        record = asdict(stored_record)
        if record.get("record_digest") != record_digest:
            raise ValueError("history_candidate_source_record_digest_mismatch")
        candidate_record = record.get("candidate")
        if not isinstance(candidate_record, Mapping):
            raise ValueError("history_candidate_source_candidate_invalid")
        experiences = _task_family_history_examples(candidate_record,
            task_family_id=task_family_id)
        rows: list[Mapping[str, Any]] = []
        source_score_bindings: list[dict[str, str]] = []
        for experience in experiences:
            if not isinstance(experience, Mapping):
                raise ValueError("history_candidate_projected_experience_invalid")
            source_score_bindings.append(_verify_experience_score_lineage(
                cycle_index=cycle_index, experience=experience,
                task_family_id=task_family_id))
            applicability = _task_family_model_applicability(experience,
                target_model_identity=identity)
            if applicability.get("model_identity_relation") not in {
                    "same_active_model_identity", "different_active_model_identity",
                    "model_identity_unbound"}:
                continue
            examples = experience.get("examples", ())
            if (not isinstance(examples, list)
                    or any(not isinstance(row, Mapping) for row in examples)):
                raise ValueError("history_candidate_projected_examples_invalid")
            effect = experience.get("controlled_task_effect")
            if isinstance(effect, Mapping):
                guidance, _, _, _ = _task_family_guidance_examples(examples,
                    effect=effect,
                    source_fact_id=experience.get("source_fact_id"))
                rows.extend(guidance)
            else:
                rows.extend(examples)
        if (projected.get("prompt_packet_serialization_present") is not True
                or projected.get("example_count") != len(rows)
                or projected.get("examples_digest") != digest(rows)
                or projected.get("evaluator_correct_count") != sum(
                    row.get("evaluator_correct") is True for row in rows)):
            raise ValueError("history_candidate_source_examples_mismatch")
        selected.append({"record_id": record_id,
            "record_digest": record_digest,
            "writeback_receipt_id": admission_receipt.receipt_id,
            "writeback_receipt_digest": admission_receipt.receipt_digest,
            "source_score_binding_digest": digest(sorted(
                source_score_bindings, key=lambda row: row["source_run_id"])),
            "example_count": len(rows), "examples_digest": digest(rows)})
        for row in rows:
            outcome = row.get("evaluator_correct")
            if outcome is True:
                probe, answer = row.get("probe_input"), row.get("observed_answer")
                if type(probe) is not int or type(answer) is not int:
                    raise ValueError("history_candidate_positive_row_invalid")
                positive_pairs.append((probe, answer))
            elif outcome is not False and outcome is not None:
                raise ValueError("history_candidate_evaluator_outcome_invalid")

    candidate, status, positive_count, distinct_count = (
        classify_positive_support(positive_pairs))
    return candidate, status, positive_count, distinct_count, selected


def _verify_digest_object(value: Mapping[str, Any], digest_field: str,
        code: str) -> None:
    claimed = value.get(digest_field)
    body = {key: item for key, item in value.items() if key != digest_field}
    computed = digest(body)
    if not isinstance(claimed, str) or claimed not in {
            computed, computed.removeprefix("sha256:")}:
        raise ValueError(code)


def _load_frozen_inputs(*, preview_path: Path, source: Path,
        run: Path, frozen_plan_path: Path, pair_score_path: Path
        ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any],
            dict[str, tuple[Mapping[str, Any], Mapping[str, Any],
                list[Mapping[str, Any]], Mapping[str, Any]]],
            dict[str, list[Mapping[str, Any]]]]:
    preview = _read_json(preview_path)
    plan = _read_json(frozen_plan_path)
    pair_score = _read_json(pair_score_path)
    if (preview.get("schema_version") != "sentientos.resident_vector_check_prompt_preview:v2"
            or preview.get("cycle_root_id") != source.name
            or preview.get("inference_performed") is not False
            or preview.get("learning_established") is not False):
        raise ValueError("history_candidate_preview_identity_invalid")
    overlap_audit = preview.get("held_out_probe_overlap_audit")
    probe_count = preview.get("transfer_probe_count")
    probe_input_digest = (overlap_audit.get("task_probe_input_digest")
        if isinstance(overlap_audit, Mapping) else None)
    if (type(probe_count) is not int or probe_count <= 0
            or not isinstance(probe_input_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", probe_input_digest) is None
            or overlap_audit.get("task_probe_count") != probe_count):
        raise ValueError("history_candidate_preview_probe_binding_invalid")
    _verify_digest_object(plan, "analysis_plan_digest",
        "history_candidate_analysis_plan_digest_mismatch")
    _verify_digest_object(pair_score, "score_digest",
        "history_candidate_pair_score_digest_mismatch")
    if (plan.get("schema_version") != "sentientos.affine_vector_check_analysis_plan:v2"
            or plan.get("owner_pair_preview_digest") != preview.get("pair_preview_digest")
            or plan.get("answer_key_digest") != preview.get("answer_key_digest")
            or pair_score.get("schema_version") != "sentientos.affine_vector_check_pair_score:v2"
            or pair_score.get("owner_pair_preview_digest") is not None
                and pair_score.get("owner_pair_preview_digest") != preview.get("pair_preview_digest")
            or pair_score.get("analysis_plan_digest") != plan.get("analysis_plan_digest")
            or pair_score.get("run_id") != run.name
            or pair_score.get("probe_count") != preview.get("transfer_probe_count")
            or pair_score.get("inference_performed") is not True):
        raise ValueError("history_candidate_frozen_pair_binding_invalid")

    cycle_result = _read_json(source / "cycle-result.json")
    identity = cycle_result.get("active_model_identity")
    if not isinstance(identity, Mapping) or digest(dict(identity)) != preview.get(
            "source_model_identity_digest"):
        raise ValueError("history_candidate_source_identity_mismatch")

    registration = _read_json(run / "preregistration.json")
    _verify_digest_object(registration, "preregistration_digest",
        "history_candidate_preregistration_digest_mismatch")
    if (run.name != "rootless-cognition-cycle-" + plan["analysis_plan_digest"][7:27]
            or registration.get("schema_version") !=
                "sentientos.rootless_hermes_cycle_preregistration:v1"
            or registration.get("run_id") != run.name
            or registration.get("external_protocol_digest") !=
                plan["analysis_plan_digest"].removeprefix("sha256:")
            or digest(registration.get("model_identity")) != digest(dict(identity))
            or pair_score.get("preregistration_digest") !=
                registration.get("preregistration_digest")):
        raise ValueError("history_candidate_run_preregistration_mismatch")

    receipts_by_arm: dict[str, tuple[Mapping[str, Any], Mapping[str, Any],
        list[Mapping[str, Any]], Mapping[str, Any]]] = {}
    projections: dict[str, list[Mapping[str, Any]]] = {}
    prompt_to_arm = {value.removeprefix("sha256:"): arm
        for arm, value in preview["invocation_prompt_digests"].items()}
    receipt_root = run / "inference-custody" / "receipts"
    for path in sorted(receipt_root.glob("*.json")):
        receipt = _read_json(path)
        request = receipt.get("request")
        prompt_digest = request.get("prompt_digest") if isinstance(request, Mapping) else None
        arm = prompt_to_arm.get(prompt_digest)
        if arm is None:
            continue
        valid, reasons = validate_receipt(receipt)
        if not valid:
            raise ValueError("history_candidate_receipt_invalid:" + ",".join(reasons))
        if arm in receipts_by_arm or receipt.get("receipt_id") != path.stem:
            raise ValueError("history_candidate_duplicate_arm_receipt")
        request = receipt.get("request")
        upstream = request.get("upstream_evidence") if isinstance(request, Mapping) else None
        linkage = request.get("linkage") if isinstance(request, Mapping) else None
        session = linkage.get("rootless_experimental_session") if isinstance(linkage, Mapping) else None
        binding = preview["owner_protocol_bindings"][arm]
        projection = upstream.get("task_family_history_prompt_projection") if isinstance(upstream, Mapping) else None
        records = projection.get("records") if isinstance(projection, Mapping) else None
        projection_semantic = ({key: value for key, value in projection.items()
            if key != "projection_digest"} if isinstance(projection, Mapping) else {})
        if (not isinstance(request, Mapping) or not isinstance(upstream, Mapping)
                or not isinstance(linkage, Mapping)
                or not isinstance(session, Mapping)
                or not isinstance(projection, Mapping) or not isinstance(records, list)
                or projection.get("projection_digest") != digest(projection_semantic)
                or digest(request.get("active_model_identity")) !=
                    preview.get("source_model_identity_digest")
                or digest(receipt.get("generation_config")) !=
                    preview.get("generation_config_digest")
                or upstream.get("objective_task_digest") != preview.get("task_digest")
                or upstream.get("objective_task_plan_digest") !=
                    binding.get("objective_task_plan_digest")
                or upstream.get("snapshot_digest") != preview.get("snapshot_digest")
                or projection.get("task_family_id") != preview.get("task_family_id")
                or projection.get("task_probe_input_count") != probe_count
                or not isinstance(projection.get("task_probe_input_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    projection["task_probe_input_digest"]) is None
                or projection.get("condition_id") != "history_present"
                or projection.get("treatment") != "present"
                or request.get("prompt_digest") !=
                    preview["invocation_prompt_digests"][arm].removeprefix("sha256:")
                or projection.get("governed_request_prompt_digest") !=
                    request.get("prompt_digest")
                or linkage.get("condition_id") != "history_present"
                or linkage.get("history_present") is not True
                or linkage.get("condition_group") !=
                    binding.get("execution_tick_id", "") + ":retrieval-comparison"
                or [row.get("record_id") for row in records
                    if isinstance(row, Mapping)] !=
                    preview["affine_vector_check_ablation"]["selected_record_ids"]
                or [row.get("record_digest") for row in records
                    if isinstance(row, Mapping)] !=
                    preview["affine_vector_check_ablation"]["selected_record_digests"]
                or session.get("run_id") != run.name
                or session.get("preregistration_digest") !=
                    registration.get("preregistration_digest")
                or session.get("session_id") != registration.get("session_id")
                or session.get("production_authority") is not False
                or session.get("model_manifest_digest") !=
                    registration.get("model_manifest_digest")
                or session.get("runtime_bundle_digest") !=
                    registration.get("runtime_bundle_digest")
                or session.get("active_model_identity_digest") != digest(
                    {"identity": dict(identity)}).removeprefix("sha256:")
                or receipt.get("status") != "admitted_completed"
                or receipt.get("output_truncated") is not False
                or receipt.get("fallback_occurred") is not False
                or receipt.get("purpose") !=
                    "resident_developmental_history_intervention_experiment"
                or receipt.get("effects", {}).get("local_model_inference") is not True):
            raise ValueError("history_candidate_receipt_binding_mismatch")
        receipts_by_arm[arm] = (receipt, request, records, binding)
        projections[arm] = records
    if set(receipts_by_arm) != set(prompt_to_arm.values()):
        raise ValueError("history_candidate_pair_incomplete")
    return preview, plan, pair_score, receipts_by_arm, projections


def score(preview_path: Path, source: Path, cycle_index: Path,
        journal: Path, run: Path,
        frozen_plan_path: Path, pair_score_path: Path) -> dict[str, Any]:
    preview, plan, pair_score, receipts_by_arm, projections = _load_frozen_inputs(
        preview_path=preview_path, source=source, run=run,
        frozen_plan_path=frozen_plan_path, pair_score_path=pair_score_path)
    identity = _read_json(source / "cycle-result.json")["active_model_identity"]
    if projections["vector_check_present"] != projections["vector_check_omitted"]:
        raise ValueError("history_candidate_pair_history_projection_mismatch")
    candidate, status, positive_count, distinct_count, selected = _history_candidate(
        source=source, cycle_index=cycle_index, preview=preview, identity=identity,
        projection_records=projections["vector_check_present"])

    # Open the target key only after the complete answer receipt roster and all
    # selected source records, writeback receipts, source runs, score rows, and
    # invocation receipts have been reverified.
    # Defer loading the private task plan and deriving its answer key until all
    # model receipts and all selected source-history lineages have verified.
    task = HistoricalExamplesPairJournal(
        store=DevelopmentalExperimentStore(journal)).load_private_task_plan(
            task_digest=preview["task_digest"],
            task_plan_digest=preview["private_task_plan_digest"])
    descriptor = task.public_descriptor()
    probes = descriptor.get("probe_inputs")
    if (not isinstance(probes, list)
            or len(probes) != preview.get("transfer_probe_count")):
        raise ValueError("history_candidate_private_task_invalid")
    expected_preview_probe_digest = digest(list(probes))
    expected_projection_probe_digest = digest({"probe_inputs": list(probes)})
    if (preview.get("held_out_probe_overlap_audit", {}).get(
            "task_probe_input_digest") != expected_preview_probe_digest):
        raise ValueError("history_candidate_preview_private_task_probe_mismatch")
    if any((request.get("upstream_evidence", {}).get(
                "task_family_history_prompt_projection", {}).get(
                    "task_probe_input_digest") != expected_projection_probe_digest)
            for _receipt, request, _records, _binding
            in receipts_by_arm.values()):
        raise ValueError("history_candidate_private_task_probe_binding_mismatch")
    probes, answer_key = _answer_key(task, preview)
    answers_by_arm: dict[str, list[int | None]] = {}
    for arm, (receipt, request, _records, binding) in receipts_by_arm.items():
        objective_plan = {"task": task.specification(),
            "task_descriptor": task.public_descriptor(),
            "plan_digest": binding["objective_task_plan_digest"]}
        objective_score = _objective_score(objective_plan,
            receipt.get("output_text"), receipt.get("output_digest"))
        probe_results = objective_score.get("probe_results")
        score_summary = pair_score["by_arm"].get(arm)
        if (not isinstance(probe_results, list)
                or len(probe_results) != len(probes)
                or any(not isinstance(row, Mapping) for row in probe_results)):
            raise ValueError("history_candidate_objective_score_invalid")
        expected_correct_count = sum(row.get("correct") is True
            for row in probe_results)
        expected_answered_count = sum(row.get("observed_answer") is not None
            for row in probe_results)
        if (not isinstance(score_summary, Mapping)
                or score_summary.get("receipt_digest") != receipt.get("receipt_digest")
                or score_summary.get("request_digest") != request.get("request_digest")
                or score_summary.get("objective_score_digest")
                    != objective_score.get("score_digest")
                or score_summary.get("answered_count") != expected_answered_count
                or score_summary.get("outcome_counts", {}).get("correct")
                    != expected_correct_count
                or sum(score_summary.get("outcome_counts", {}).values())
                    != len(probes)):
            raise ValueError("history_candidate_pair_score_receipt_mismatch")
        if any(not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or row.get("probe_input") != probes[index]
                or row.get("correct") is not (
                    row.get("observed_answer") == answer_key[
                        preview["probe_binding_digests"][index]]
                    if type(row.get("observed_answer")) is int else None)
                for index, row in enumerate(probe_results)):
            raise ValueError("history_candidate_objective_score_invalid")
        answers_by_arm[arm] = [row.get("observed_answer")
            for row in probe_results]
    mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(preview["task_family_id"])
    if preview["task_family_id"] == VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY:
        mapping_scope = "variable_mapping_task_family"
    elif mapping is not None:
        mapping_scope = "registered_fixed_mapping"
    else:
        mapping_scope = "unregistered_mapping_scope"

    if candidate is None:
        candidate_correct = candidate_wrong = None
        candidate_answers: list[int] | None = None
    else:
        candidate_answers = [candidate[0] * probe + candidate[1] for probe in probes]
        candidate_correct = sum(value == answer_key[binding]
            for value, binding in zip(candidate_answers,
                preview["probe_binding_digests"], strict=True))
        candidate_wrong = len(candidate_answers) - candidate_correct

    by_arm: dict[str, Any] = {}
    for arm, answers in answers_by_arm.items():
        if len(answers) != len(probes):
            raise ValueError("history_candidate_answer_probe_count_mismatch")
        raw_labels: list[str] = []
        candidate_transitions: Counter[tuple[str, str]] = Counter()
        for index, answer in enumerate(answers):
            expected = answer_key[preview["probe_binding_digests"][index]]
            raw = "abstained" if answer is None else "correct" if answer == expected else "wrong"
            raw_labels.append(raw)
            if candidate_answers is not None:
                projected = ("correct" if candidate_answers[index] == expected else "wrong")
                candidate_transitions[(raw, projected)] += 1
        transition_summary = ({
            "outcome_counts": {
                before: {after: candidate_transitions[(before, after)]
                    for after in ("correct", "wrong")}
                for before in OUTCOMES},
            "raw_correct_to_candidate_wrong": candidate_transitions[("correct", "wrong")],
            "raw_wrong_to_candidate_correct": candidate_transitions[("wrong", "correct")],
            "raw_abstention_to_candidate_correct": candidate_transitions[("abstained", "correct")],
        } if candidate_answers is not None else None)
        by_arm[arm] = {
            "raw_outcome_counts": {label: raw_labels.count(label) for label in OUTCOMES},
            "candidate_outcome_transitions": transition_summary,
        }

    body = {
        "schema_version": "sentientos.history_derived_relation_candidate_shadow_score:v3",
        "analysis_plan_digest": plan["analysis_plan_digest"],
        "pair_preview_digest": preview["pair_preview_digest"],
        "task_digest": preview["task_digest"],
        "task_family_id": preview["task_family_id"],
        "task_mapping_scope": mapping_scope,
        "candidate_endpoint_preregistered_in_pair_plan": False,
        "analysis_posture": "exploratory_posthoc_shadow_score",
        "run_id": run.name,
        "pair_score_digest": _read_json(pair_score_path)["score_digest"],
        "candidate_status": status,
        "verified_positive_example_count": positive_count,
        "verified_positive_distinct_input_count": distinct_count,
        "candidate_outcome_counts": ({"correct": candidate_correct, "wrong": candidate_wrong}
            if candidate is not None else None),
        "by_arm": by_arm,
        "selected_history_record_digests": [row["record_digest"] for row in selected],
        "selected_history_admission_receipt_count": len(selected),
        "selected_history_admission_receipt_set_digest": digest([
            {"record_id": row["record_id"],
                "record_digest": row["record_digest"],
                "receipt_id": row["writeback_receipt_id"],
                "receipt_digest": row["writeback_receipt_digest"]}
            for row in selected]),
        "selected_source_score_binding_set_digest": digest([
            {"record_id": row["record_id"],
                "record_digest": row["record_digest"],
                "source_score_binding_digest": row[
                    "source_score_binding_digest"]}
            for row in selected]),
        "selected_history_projection_digest": digest(selected),
        "candidate_relation_retained": False,
        "candidate_answer_values_retained": False,
        "raw_model_answers_retained": False,
        "raw_history_rows_retained": False,
        "inference_performed": False,
        "response_rewritten": False,
        "authority": False,
        "learning_established": False,
    }
    return {**body, "score_digest": digest(body)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "source-cycle", "cycle-index", "journal-root", "run-root", "frozen-plan", "pair-score", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    roots = [args.preview, args.source_cycle, args.cycle_index, args.journal_root,
        args.run_root, args.frozen_plan, args.pair_score]
    _require_output_outside(args.output, roots)
    report = score(args.preview, args.source_cycle, args.cycle_index,
        args.journal_root,
        args.run_root, args.frozen_plan, args.pair_score)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
