"""Audit candidate availability and match rate across all frozen mappings.

CPU-only, answer-free companion analysis for the 18-pair variable-mapping
cohort. It consumes the two frozen source-task slots for each mapping before
the held-out candidate-match admission gate. Source runs and score rows are
reloaded through the canonical run owner, and selected history is reloaded
through the writeback owner with its admission receipt. Private task answers
and relation values are never written to the report.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict
from collections import Counter
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    load_verified_source_task_plan,
    load_verified_source_cohort_plan,
    _require_private_directory,
)
from scripts.preflight_resident_historical_examples_pair import (
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
)
from sentientos.developmental_model_replacement_experiment import (
    _objective_expected_answers,
    verify_variable_mapping_application_roster,
)
from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from sentientos.resident_developmental_writeback import (
    DevelopmentalHistoryStore,
)
from sentientos.rootless_experimental_ollama_epistemic_session import (
    verify_rootless_historical_invocation_receipt,
)
from sentientos.resident_developmental_cognition import (
    _task_family_history_examples,
    _task_family_model_applicability,
    audit_task_family_history_projection,
)
from work.negative_guidance_intervention import digest
from work.score_history_derived_relation_candidate import (
    classify_positive_support,
)
from work.rootless_history_boundary_campaign import (
    _persist_or_verify,
    _require_output_outside,
)


PAIR_COUNT = 18
STATUS_NAMES = (
    "unscorable_source_record_unavailable",
    "insufficient_positive_support",
    "non_integer_affine_support",
    "conflicting_positive_support",
    "candidate_matches_task",
    "candidate_differs_from_task",
)


def _read_json(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("variable_mapping_candidate_input_too_large")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("variable_mapping_candidate_duplicate_json_key")
            result[key] = value
        return result

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                ValueError("variable_mapping_candidate_json_constant:" + item)))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_candidate_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("variable_mapping_candidate_object_required")
    return value


def _verified_feedback_pairs(*, feedback: Mapping[str, Any],
        experience: Mapping[str, Any], score_examples: list[Any],
        task_digest: str, score_digest: str,
        expected_source_context: Mapping[str, Any] | None = None,
        expected_source_feedback_pairs: tuple[tuple[int, int], ...] | None = None
        ) -> list[tuple[int, int]]:
    """Reconcile retained feedback with the canonical source score projection."""
    semantic = {key: value for key, value in feedback.items()
        if key != "feedback_digest"}
    rows = feedback.get("rows")
    retained = experience.get("source_feedback_examples")
    feedback_digest = feedback.get("feedback_digest")
    schema_version = feedback.get("schema_version")
    invalid_response = (schema_version ==
        "sentientos.objective_source_evaluator_feedback:v2"
        and feedback.get("model_response_status") == "invalid_answer")
    if (schema_version not in {
            "sentientos.objective_source_evaluator_feedback:v1",
            "sentientos.objective_source_evaluator_feedback:v2"}
            or feedback.get("task_digest") != task_digest
            or feedback.get("source_score_digest") != score_digest
            or feedback.get("feedback_digest") != digest(semantic)
            or experience.get("source_feedback_policy") !=
                "deterministic_source_evaluator_feedback_after_attempt:v1"
            or experience.get("source_feedback_digest") != feedback_digest
            or not isinstance(feedback_digest, str)
            or not isinstance(rows, list) or not rows
            or not isinstance(retained, list) or len(retained) != len(rows)
            or (invalid_response and (score_examples
                or not isinstance(expected_source_feedback_pairs, tuple)
                or not expected_source_feedback_pairs
                or len(rows) != len(expected_source_feedback_pairs)))
            or (not invalid_response and len(rows) != len(score_examples))
            or (schema_version ==
                "sentientos.objective_source_evaluator_feedback:v2"
                and (not isinstance(expected_source_feedback_pairs, tuple)
                    or len(rows) != len(expected_source_feedback_pairs)))):
        raise ValueError("variable_mapping_candidate_source_feedback_binding_invalid")
    if schema_version == "sentientos.objective_source_evaluator_feedback:v2":
        expected_v2_fields = {
            "schema_version", "model_response_status", "task_role",
            "task_family_id", "task_digest", "source_plan_digest",
            "source_score_digest", "evaluator", "disclosure_rule",
            "feedback_observation_count", "additional_model_calls",
            "labels_are_source_only", "authority", "rows",
            "feedback_digest", "source_protocol_id",
            "source_protocol_digest", "source_condition_id",
            "source_observation_id", "source_observation_digest",
            "source_inference_receipt_id", "source_inference_receipt_digest",
            "source_current_projection_id", "source_current_projection_digest",
            "source_run_binding_posture",
        }
        if (set(feedback) != expected_v2_fields
                or not isinstance(expected_source_context, Mapping)
                or any(value is None
                    for value in expected_source_context.values())
                or not isinstance(feedback.get("source_plan_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    feedback["source_plan_digest"]) is None
                or any(feedback.get(key) != value
                    for key, value in expected_source_context.items())):
            raise ValueError(
                "variable_mapping_candidate_source_feedback_context_invalid")
    pairs: list[tuple[int, int]] = []
    scored_rows: list[Any] = ([None] * len(rows) if invalid_response
        else score_examples)
    for index, (row, retained_row, scored) in enumerate(zip(
            rows, retained, scored_rows, strict=True)):
        if invalid_response:
            expected_pair = (expected_source_feedback_pairs[index]
                if expected_source_feedback_pairs is not None else None)
            outcome_matches = (isinstance(row, Mapping)
                and expected_pair is not None
                and (row.get("probe_input"),
                    row.get("source_feedback_answer")) == expected_pair
                and row.get("model_prediction") is None
                and row.get("model_evaluator_correct") is None
                and row.get("model_abstained") is False)
            feedback_row_shape_matches = (isinstance(row, Mapping)
                and set(row) == {"probe_input", "model_prediction",
                    "model_evaluator_correct", "model_abstained",
                    "source_feedback_answer"})
        else:
            outcome_matches = (isinstance(row, Mapping)
                and isinstance(scored, Mapping)
                and row.get("probe_input") == scored.get("probe_input")
                and row.get("model_prediction") == scored.get("observed_answer")
                and row.get("model_evaluator_correct")
                    is scored.get("evaluator_correct")
                and (schema_version !=
                    "sentientos.objective_source_evaluator_feedback:v2"
                    or (expected_source_feedback_pairs is not None
                        and (row.get("probe_input"),
                            row.get("source_feedback_answer"))
                            == expected_source_feedback_pairs[index]))
                and (schema_version !=
                    "sentientos.objective_source_evaluator_feedback:v2"
                    or (set(row) == {"probe_input", "model_prediction",
                        "model_evaluator_correct", "model_abstained",
                        "source_feedback_answer"}
                        and type(row.get("model_abstained")) is bool
                        and row.get("model_abstained") is (
                            scored.get("observed_answer") is None))))
            feedback_row_shape_matches = True
        if (not isinstance(row, Mapping)
                or not isinstance(retained_row, Mapping)
                or not feedback_row_shape_matches
                or not outcome_matches
                or type(row.get("probe_input")) is not int
                or type(row.get("source_feedback_answer")) is not int
                or retained_row != {
                    "probe_input": row["probe_input"],
                    "source_feedback_answer": row["source_feedback_answer"],
                    "source_feedback_digest": feedback_digest}):
            raise ValueError(
                "variable_mapping_candidate_source_feedback_rows_mismatch")
        pairs.append((row["probe_input"], row["source_feedback_answer"]))
    if (experience.get("source_feedback_observation_count") != len(pairs)
            or len({probe for probe, _ in pairs}) != len(pairs)):
        raise ValueError("variable_mapping_candidate_source_feedback_count_invalid")
    return pairs


def _verify_score(score: Mapping[str, Any], *, plan: Mapping[str, Any],
        task: Any, run_root: Path) -> tuple[dict[str, Any],
            list[tuple[int, int]], list[tuple[int, int]]]:
    run_root = _require_private_directory(run_root)
    score_body = {key: value for key, value in score.items()
        if key != "score_digest"}
    unusable_owner_score = (
        score.get("source_history_score_binding")
            == "not_projected_unusable_owner_score"
        and score.get("score_status") == "invalid_answer")
    if (score.get("schema_version") !=
            "sentientos.variable_mapping_source_task_score:v1"
            or score.get("score_digest") != digest(score_body)
            or score.get("plan_digest") != plan.get("plan_digest")
            or score.get("cohort_plan_digest") is None
            or score.get("roster_digest") != plan.get("roster_digest")
            or score.get("pair_id") != plan.get("pair_id")
            or score.get("source_run_index") != plan.get("source_run_index")
            or score.get("task_digest") != task.public_descriptor().get(
                "task_digest")
            or score.get("request_digest") != plan.get("request", {}).get(
                "request_digest")
            or not isinstance(score.get("objective_run_id"), str)
            or re.fullmatch(r"devexp-run-[0-9a-f]{24}",
                score["objective_run_id"]) is None
            or not isinstance(score.get("objective_run_digest"), str)
            or not score["objective_run_digest"].startswith("sha256:")
            or (score.get("source_history_score_binding") !=
                    "verified_exact_source_run_score_to_history_binding"
                and not unusable_owner_score)
            or score.get("probe_or_answer_values_retained") is not False
            or score.get("learning_established") is not False
            or score.get("authority") is not False):
        raise ValueError("variable_mapping_candidate_source_score_binding_invalid")

    source_run = _read_json(run_root / "variable-mapping-source-task-run.json")
    run_body = {key: value for key, value in source_run.items()
        if key != "run_report_digest"}
    source_provenance = source_run.get("source_provenance_at_completion")
    source_revision = (source_provenance.get("repository_revision")
        if isinstance(source_provenance, Mapping) else None)
    source_content_digest = (source_provenance.get("worktree_content_digest")
        if isinstance(source_provenance, Mapping) else None)
    source_status_digest = (source_provenance.get("worktree_status_digest")
        if isinstance(source_provenance, Mapping) else None)
    if (not isinstance(source_provenance, Mapping)
            or source_provenance.get("schema_version") !=
                "sentientos.source_revision_provenance:v2"
            or source_provenance.get("observation_status") != "observed"
            or not isinstance(source_revision, str)
            or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}",
                source_revision) is None
            or source_provenance.get("worktree_content_status") != "complete"
            or not isinstance(source_content_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}",
                source_content_digest) is None
            or not isinstance(source_status_digest, str)
            or re.fullmatch(r"[0-9a-f]{64}",
                source_status_digest) is None
            or type(source_provenance.get("worktree_clean")) is not bool
            or type(source_provenance.get("worktree_status_entry_count")) is not int
            or source_provenance["worktree_status_entry_count"] < 0
            or not isinstance(source_provenance.get(
                "worktree_content_digest_algorithm"), str)
            or source_provenance.get("worktree_paths_retained") is not False):
        raise ValueError("variable_mapping_candidate_source_provenance_invalid")
    source_provenance_digest = digest(dict(source_provenance))
    if (source_run.get("schema_version") !=
            "sentientos.variable_mapping_source_task_run:v1"
            or source_run.get("status") != "completed_scored_source_task"
            or source_run.get("run_id") != plan.get("run_id")
            or source_run.get("plan_digest") != plan.get("plan_digest")
            or source_run.get("cohort_plan_digest") != score.get(
                "cohort_plan_digest")
            or source_run.get("score_digest") != score.get("score_digest")
            or source_run.get("source_history_record_id") != score.get(
                "source_history_record_id")
            or source_run.get("source_history_record_digest") != score.get(
                "source_history_record_digest")
            or source_run.get("run_report_digest") != digest(run_body)
            or source_run.get("source_provenance_stable_for_run") is not True
            or source_run.get("authority") is not False):
        raise ValueError("variable_mapping_candidate_source_run_binding_invalid")

    receipt_rows = score.get("source_receipts")
    expected_conditions = {
        "history_present", "history_withheld", "history_restored"}
    if (not isinstance(receipt_rows, list) or len(receipt_rows) != 3
            or any(not isinstance(row, Mapping) for row in receipt_rows)
            or {row.get("condition_id") for row in receipt_rows}
                != expected_conditions):
        raise ValueError("variable_mapping_candidate_receipt_summary_invalid")
    receipt_root = run_root / "inference-custody" / "receipts"
    if receipt_root.is_symlink() or not receipt_root.is_dir():
        raise ValueError("variable_mapping_candidate_receipt_root_invalid")
    receipt_ids: set[str] = set()
    for summary in receipt_rows:
        receipt_id = summary.get("inference_receipt_id")
        if (not isinstance(receipt_id, str) or not receipt_id
                or re.fullmatch(r"lmrec-[0-9a-f]{24}", receipt_id) is None
                or receipt_id in receipt_ids
                or summary.get("output_text_retained_privately") is not True):
            raise ValueError("variable_mapping_candidate_receipt_id_invalid")
        receipt_ids.add(receipt_id)
        receipt_path = receipt_root / (receipt_id + ".json")
        if receipt_path.is_symlink() or not receipt_path.is_file():
            raise ValueError("variable_mapping_candidate_receipt_missing")
        receipt = _read_json(receipt_path)
        valid, reasons = validate_receipt(receipt)
        request = receipt.get("request")
        if (not valid or receipt_path.stem != receipt.get("receipt_id")
                or receipt.get("receipt_digest") != summary.get(
                    "inference_receipt_digest")
                or receipt.get("output_digest") != summary.get("output_digest")
                or not isinstance(receipt.get("output_text"), str)
                or not isinstance(request, Mapping)
                or request.get("request_digest") != summary.get("request_digest")):
            raise ValueError("variable_mapping_candidate_receipt_binding_invalid")

    def verify_objective_invocation(observation: Mapping[str, Any]
            ) -> Mapping[str, Any]:
        return verify_rootless_historical_invocation_receipt(
            cycle_root=run_root,
            receipt_id=observation["inference_receipt_id"],
            receipt_digest=observation["inference_receipt_digest"],
            expected_request_id=observation["request_id"],
            expected_request_digest=observation["request_digest"],
            expected_active_model_identity=observation[
                "active_model_identity"],
        )

    objective_store = DevelopmentalExperimentStore(
        run_root / "resident-cognition" / "state",
        invocation_verifier=verify_objective_invocation)
    objective_run = objective_store.load_run(score["objective_run_id"])
    objective_protocol = objective_run.get("protocol")
    identity = (objective_protocol.get("active_model_identity")
        if isinstance(objective_protocol, Mapping) else None)
    identity_digest = (digest({"identity": identity})
        if isinstance(identity, Mapping) else None)
    descriptor = (objective_protocol.get("objective_task_descriptor")
        if isinstance(objective_protocol, Mapping) else None)
    if (objective_run.get("run_id") != score.get("objective_run_id")
            or objective_run.get("run_digest")
                != score.get("objective_run_digest")
            or not isinstance(descriptor, Mapping)
            or descriptor.get("task_digest") != score.get("task_digest")
            or not isinstance(identity, Mapping) or not identity
            or score.get("model_identity_digest") !=
                identity_digest.removeprefix("sha256:")):
        raise ValueError("variable_mapping_candidate_source_identity_invalid")
    if unusable_owner_score:
        if any(score.get(field) is not None for field in (
                "source_history_record_id", "source_history_record_digest",
                "writeback_receipt_id", "writeback_receipt_digest")):
            raise ValueError(
                "variable_mapping_candidate_unusable_score_has_history_binding")
        condition_rows = objective_run.get("objective_scores")
        expected_conditions = (
            "history_present", "history_withheld", "history_restored")
        if (not isinstance(condition_rows, list)
                or len(condition_rows) != len(expected_conditions)
                or any(not isinstance(row, Mapping) for row in condition_rows)
                or tuple(row.get("condition_id") for row in condition_rows)
                    != expected_conditions):
            raise ValueError(
                "variable_mapping_candidate_unusable_condition_scores_invalid")
        condition_scores = [row.get("score") for row in condition_rows]
        expected_score_digests = score.get("condition_score_digests")
        if (not isinstance(expected_score_digests, list)
                or len(expected_score_digests) != len(expected_conditions)
                or [item.get("score_digest") if isinstance(item, Mapping)
                    else None for item in condition_scores]
                    != expected_score_digests
                or not isinstance(condition_scores[0], Mapping)
                or condition_scores[0].get("score_digest")
                    != score.get("history_present_score_digest")
                or condition_scores[0].get("status") != "invalid_answer"
                or condition_scores[0].get("probe_results") != []
                or condition_scores[0].get("correct_count") != 0):
            raise ValueError(
                "variable_mapping_candidate_unusable_score_binding_invalid")
        return {
            "record_digest": None,
            "score_digest": score["score_digest"],
            "task_digest": score["task_digest"],
            "source_run_index": score["source_run_index"],
            "source_provenance_digest": source_provenance_digest,
            "source_repository_revision": source_revision,
            "history_projection_posture": "owner_score_unusable",
        }, [], []

    score_support = objective_store.load_verified_task_family_score_support(
        run_id=score["objective_run_id"],
        expected_run_digest=score["objective_run_digest"],
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        expected_task_digest=score["task_digest"])
    if score_support.get("active_model_identity_digest") != digest(
            dict(identity)):
        raise ValueError("variable_mapping_candidate_verified_identity_mismatch")
    source_condition_scores = {row["condition_id"]: row
        for row in score_support["condition_scores"]}
    source_history_score = source_condition_scores.get("history_present")
    if (not isinstance(source_history_score, Mapping)
            or source_history_score.get("score_digest") != score.get(
                "history_present_score_digest")):
        raise ValueError("variable_mapping_candidate_verified_score_mismatch")

    record_id = score.get("source_history_record_id")
    record_digest = score.get("source_history_record_digest")
    if (not isinstance(record_id, str) or not record_id.startswith("devrec-")
            or not isinstance(record_digest, str)
            or not record_digest.startswith("sha256:")):
        raise ValueError("variable_mapping_candidate_source_record_binding_invalid")
    history_store = DevelopmentalHistoryStore(
        run_root / "resident-cognition" / "history")
    admitted = history_store.load_verified_admitted_records(
        record_digests={record_id: record_digest})
    if len(admitted) != 1:
        raise ValueError("variable_mapping_candidate_admitted_record_missing")
    admitted_record, admission_receipt = admitted[0]
    record = asdict(admitted_record)
    if (record.get("record_id") != record_id
            or record.get("record_digest") != record_digest
            or not isinstance(record.get("candidate"), Mapping)
            or admission_receipt.receipt_id != score.get("writeback_receipt_id")
            or admission_receipt.receipt_digest != score.get(
                "writeback_receipt_digest")):
        raise ValueError("variable_mapping_candidate_source_record_digest_mismatch")

    audit = audit_task_family_history_projection(record["candidate"],
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        target_model_identity=identity,
        source_run_id=score.get("objective_run_id"))
    projection = audit.get("source_run_score_projection")
    expected_counts = {
        "example_count": score.get("probe_count"),
        "correct_example_count": score.get("correct_example_count"),
        "incorrect_example_count": score.get("incorrect_example_count"),
        "abstained_example_count": score.get("abstained_example_count"),
        "outcome_unknown_count": 0,
    }
    actual_counts = ({key: projection.get(key) for key in expected_counts}
        if isinstance(projection, Mapping) else {})
    source_score_digest = score.get("history_present_score_digest")
    if (not isinstance(projection, Mapping)
            or projection.get("projectable_experience_count") != 1
            or actual_counts != expected_counts
            or projection.get("source_score_digests") != [source_score_digest]
            or audit.get("history_quarantined") is not False):
        raise ValueError("variable_mapping_candidate_source_projection_mismatch")

    experiences = _task_family_history_examples(record["candidate"],
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY)
    matching = [item for item in experiences
        if isinstance(item, Mapping)
        and item.get("source_run_id") == score.get("objective_run_id")]
    if len(matching) != 1:
        raise ValueError("variable_mapping_candidate_source_experience_count_invalid")
    experience = matching[0]
    applicability = _task_family_model_applicability(experience,
        target_model_identity=identity)
    examples = experience.get("examples")
    if (applicability.get("model_identity_relation") !=
            "same_active_model_identity"
            or experience.get("source_task_digest") != score.get("task_digest")
            or experience.get("source_score_digest") != source_score_digest
            or not isinstance(examples, list)):
        raise ValueError("variable_mapping_candidate_source_evidence_invalid")
    score_examples = source_history_score.get("examples")
    # The history projection intentionally returns only observable example
    # fields; source score and condition bindings live on the parent
    # experience and are independently checked above. Requiring those binding
    # fields on each projected example incorrectly rejects valid projections.
    required_example_fields = {"probe_input", "observed_answer",
        "evaluator_correct"}
    if not isinstance(score_examples, list) or len(examples) != len(score_examples):
        raise ValueError("variable_mapping_candidate_record_score_row_count_mismatch")
    row_mismatch_fields: set[str] = set()
    for example, scored in zip(examples, score_examples, strict=True):
        if not isinstance(example, Mapping) or not isinstance(scored, Mapping):
            row_mismatch_fields.add("row_shape")
            continue
        row_mismatch_fields.update(required_example_fields.difference(example))
        row_mismatch_fields.update(set(example).difference(
            required_example_fields | {"abstained"}))
        row_mismatch_fields.update(field for field in required_example_fields
            if example.get(field) != scored.get(field))
        if ("abstained" in example
                and (source_history_score.get("score_schema_version") not in {
                        "sentientos.objective_task_score:v4",
                        "sentientos.objective_task_score:v5",
                        "sentientos.objective_task_score:v6"}
                    or type(example.get("abstained")) is not bool
                    or example["abstained"] is not (
                        scored.get("observed_answer") is None
                        and scored.get("evaluator_correct") is None))):
            row_mismatch_fields.add("abstained")
    if row_mismatch_fields:
        raise ValueError("variable_mapping_candidate_record_score_rows_mismatch:"
            + ",".join(sorted(row_mismatch_fields)))
    positive_pairs: list[tuple[int, int]] = []
    for example in examples:
        if not isinstance(example, Mapping):
            raise ValueError("variable_mapping_candidate_source_example_invalid")
        if example.get("evaluator_correct") is True:
            probe, answer = example.get("probe_input"), example.get(
                "observed_answer")
            if type(probe) is not int or type(answer) is not int:
                raise ValueError("variable_mapping_candidate_positive_example_invalid")
            positive_pairs.append((probe, answer))
        elif example.get("evaluator_correct") not in {False, None}:
            raise ValueError("variable_mapping_candidate_source_outcome_invalid")
    objective_scores = objective_run.get("objective_scores")
    history_wrapper = (next((row for row in objective_scores
        if isinstance(row, Mapping)
        and row.get("condition_id") == "history_present"), None)
        if isinstance(objective_scores, list) else None)
    canonical_feedback = (history_wrapper.get(
        "objective_source_evaluator_feedback")
        if isinstance(history_wrapper, Mapping) else None)
    feedback_context: dict[str, Any] | None = None
    expected_source_feedback_pairs: tuple[tuple[int, int], ...] | None = None
    if (isinstance(canonical_feedback, Mapping)
            and canonical_feedback.get("schema_version") ==
                "sentientos.objective_source_evaluator_feedback:v2"):
        source_protocol = objective_run.get("protocol")
        source_conditions = objective_run.get("conditions")
        source_condition = (next((row for row in source_conditions
            if isinstance(row, Mapping)
            and row.get("condition_id") == "history_present"), None)
            if isinstance(source_conditions, list) else None)
        source_task = plan.get("task")
        source_probes = (source_task.get("probe_inputs")
            if isinstance(source_task, Mapping) else None)
        source_answers = (_objective_expected_answers(source_task)
            if isinstance(source_task, Mapping) else None)
        if (not isinstance(source_probes, list)
                or not isinstance(source_answers, list)
                or len(source_probes) != len(source_answers)
                or any(type(probe) is not int for probe in source_probes)
                or any(type(answer) is not int for answer in source_answers)):
            raise ValueError(
                "variable_mapping_candidate_source_feedback_oracle_invalid")
        expected_source_feedback_pairs = tuple(zip(
            source_probes, source_answers, strict=True))
        feedback_context = {
            "model_response_status": (history_wrapper.get("score", {}).get(
                "status") if isinstance(history_wrapper.get("score"), Mapping)
                else None),
            "task_role": "source_task_not_history_required",
            "task_family_id": (source_task.get("task_family_id")
                if isinstance(source_task, Mapping) else None),
            "evaluator": source_history_score.get("evaluator"),
            "disclosure_rule":
                "deterministic_source_evaluator_after_attempt:v1",
            "feedback_observation_count": len(expected_source_feedback_pairs),
            "additional_model_calls": 0,
            "labels_are_source_only": True,
            "authority": False,
            "source_protocol_id": (source_protocol.get("protocol_id")
                if isinstance(source_protocol, Mapping) else None),
            "source_protocol_digest": (source_protocol.get("protocol_digest")
                if isinstance(source_protocol, Mapping) else None),
            "source_condition_id": (source_condition.get("condition_id")
                if isinstance(source_condition, Mapping) else None),
            "source_observation_id": (source_condition.get("observation_id")
                if isinstance(source_condition, Mapping) else None),
            "source_observation_digest": (source_condition.get(
                "observation_digest") if isinstance(source_condition, Mapping)
                else None),
            "source_inference_receipt_id": (source_condition.get(
                "inference_receipt_id") if isinstance(source_condition, Mapping)
                else None),
            "source_inference_receipt_digest": (source_condition.get(
                "inference_receipt_digest") if isinstance(source_condition, Mapping)
                else None),
            "source_current_projection_id": (source_condition.get(
                "current_projection_id") if isinstance(source_condition, Mapping)
                else None),
            "source_current_projection_digest": (source_condition.get(
                "current_projection_digest") if isinstance(source_condition, Mapping)
                else None),
            "source_run_binding_posture":
                "enclosing_canonical_run_digest_binds_feedback_record:v1",
        }
    feedback_pairs = (_verified_feedback_pairs(
        feedback=canonical_feedback, experience=experience,
        score_examples=score_examples, task_digest=score["task_digest"],
        score_digest=source_history_score["score_digest"],
        expected_source_context=feedback_context,
        expected_source_feedback_pairs=expected_source_feedback_pairs)
        if isinstance(canonical_feedback, Mapping) else [])
    return {"record_digest": record_digest,
        "writeback_receipt_id": admission_receipt.receipt_id,
        "writeback_receipt_digest": admission_receipt.receipt_digest,
        "score_digest": score["score_digest"],
        "objective_run_digest": score_support["source_run_digest"],
        "active_model_identity_digest": score_support[
            "active_model_identity_digest"],
        "history_present_score_digest": source_history_score["score_digest"],
        "task_digest": score["task_digest"],
        "source_run_index": score["source_run_index"],
        "source_provenance_digest": source_provenance_digest,
        "source_repository_revision": source_revision,
        "source_worktree_content_digest": source_content_digest}, positive_pairs, feedback_pairs


def _fit_candidate(positive_pairs: list[tuple[int, int]]) -> tuple[
        tuple[int, int] | None, str, int, int]:
    candidate, status, positive_count, distinct_count = (
        classify_positive_support(positive_pairs))
    normalized_status = {
        "not_projected_positive_support_insufficient":
            "insufficient_positive_support",
        "not_projected_non_integer_affine_support":
            "non_integer_affine_support",
        "not_projected_conflicting_positive_support":
            "conflicting_positive_support",
        "projected_shadow_only": "consistent_candidate",
    }.get(status)
    if normalized_status is None:
        raise ValueError("variable_mapping_candidate_fit_status_invalid")
    return candidate, normalized_status, positive_count, distinct_count


def audit(*, roster_path: Path, key_path: Path, roster_seed: int,
        cohort_plan_path: Path,
        plan_paths: list[Path], score_paths: list[Path],
        run_roots: list[Path],
        evidence_regime: str = "score_bound_correct_model_predictions",
        focused_pair_id: str | None = None) -> dict[str, Any]:
    if evidence_regime not in {"score_bound_correct_model_predictions",
            "verified_source_evaluator_feedback"}:
        raise ValueError("variable_mapping_candidate_evidence_regime_invalid")
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    checked = verify_variable_mapping_application_roster(key,
        roster_seed=roster_seed, roster=roster)
    pairs = roster.get("pairs")
    if (checked.get("pair_count") != PAIR_COUNT
            or checked.get("roster_digest") != roster.get("roster_digest")
            or not isinstance(pairs, list) or len(pairs) != PAIR_COUNT):
        raise ValueError("variable_mapping_candidate_roster_invalid")
    roster_by_id = {item.get("pair_id"): item for item in pairs
        if isinstance(item, Mapping)}
    if len(roster_by_id) != PAIR_COUNT:
        raise ValueError("variable_mapping_candidate_roster_pair_ids_invalid")
    if focused_pair_id is not None and focused_pair_id not in roster_by_id:
        raise ValueError("variable_mapping_candidate_focus_pair_invalid")
    analysed_pair_ids = ({focused_pair_id} if focused_pair_id is not None
        else set(roster_by_id))
    source_runs_per_pair = len(pairs[0].get("support_inputs_by_run", []))
    source_slot_count = len(analysed_pair_ids) * source_runs_per_pair
    if (source_runs_per_pair < 2
            or len(plan_paths) != source_slot_count
            or len(score_paths) != source_slot_count
            or len(run_roots) != source_slot_count):
        raise ValueError("variable_mapping_candidate_source_slot_count_invalid")
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    expected_plan_paths = {
        (cohort_plan_path.parent / slot["plan_path"]).resolve(strict=True)
        for slot in cohort["source_slots"]
        if focused_pair_id is None or slot.get("pair_id") == focused_pair_id}
    if expected_plan_paths != {path.resolve(strict=True) for path in plan_paths}:
        raise ValueError("variable_mapping_candidate_plan_set_mismatch")
    observations: dict[str, list[tuple[int, int]]] = {
        pair_id: [] for pair_id in roster_by_id}
    feedback_observations: dict[str, list[tuple[int, int]]] = {
        pair_id: [] for pair_id in roster_by_id}
    slot_digests: dict[str, list[dict[str, Any]]] = {
        pair_id: [] for pair_id in roster_by_id}
    seen_slots: set[tuple[str, int]] = set()
    cohort_plan_digests: set[str] = set()
    source_provenance_digests: set[str] = set()
    source_revisions: set[str] = set()
    for plan_path, score_path, run_root in zip(
            plan_paths, score_paths, run_roots, strict=True):
        resolved_run_root = run_root.resolve(strict=True)
        expected_score_path = (resolved_run_root
            / "variable-mapping-source-task-score.json")
        if (not resolved_run_root.is_dir()
                or score_path.resolve(strict=True) != expected_score_path):
            raise ValueError("variable_mapping_candidate_score_path_not_bound_to_run")
        plan, task = load_verified_source_task_plan(plan_path=plan_path,
            roster_path=roster_path, key_path=key_path)
        score = _read_json(score_path)
        evidence, examples, feedback_examples = _verify_score(score, plan=plan, task=task,
            run_root=run_root)
        if (evidence_regime == "verified_source_evaluator_feedback"
                and not feedback_examples):
            raise ValueError(
                "variable_mapping_candidate_source_feedback_missing")
        if score.get("cohort_plan_digest") != cohort.get("cohort_plan_digest"):
            raise ValueError("variable_mapping_candidate_cohort_digest_mismatch")
        pair_id = plan["pair_id"]
        run_index = plan["source_run_index"]
        slot = (pair_id, run_index)
        if slot in seen_slots or pair_id not in observations:
            raise ValueError("variable_mapping_candidate_source_slot_reused")
        seen_slots.add(slot)
        cohort_plan_digests.add(score["cohort_plan_digest"])
        source_provenance_digests.add(evidence["source_provenance_digest"])
        source_revisions.add(evidence["source_repository_revision"])
        observations[pair_id].extend(examples)
        feedback_observations[pair_id].extend(feedback_examples)
        slot_digests[pair_id].append(evidence)
    if (len(seen_slots) != source_slot_count
            or len(cohort_plan_digests) != 1):
        raise ValueError("variable_mapping_candidate_source_cohort_incomplete")
    if (len(source_provenance_digests) != 1
            or len(source_revisions) != 1):
        raise ValueError("variable_mapping_candidate_source_provenance_mixed")

    pair_reports: list[dict[str, Any]] = []
    statuses: Counter[str] = Counter()
    available = correct = 0
    unscorable_pairs = {
        pair_id for pair_id, rows in slot_digests.items()
        if any(row.get("history_projection_posture")
            == "owner_score_unusable" for row in rows)}
    for pair_id in sorted(analysed_pair_ids):
        mapping = roster_by_id[pair_id]
        if pair_id in unscorable_pairs:
            candidate = None
            status = "unscorable_source_record_unavailable"
            positive_count = 0
            distinct_count = 0
        else:
            support = (feedback_observations[pair_id]
                if evidence_regime == "verified_source_evaluator_feedback"
                else observations[pair_id])
            candidate, status, positive_count, distinct_count = _fit_candidate(support)
            if candidate is not None:
                available += 1
                status = ("candidate_matches_task" if candidate == (
                    mapping.get("multiplier"), mapping.get("offset"))
                    else "candidate_differs_from_task")
                if status == "candidate_matches_task":
                    correct += 1
        statuses[status] += 1
        pair_reports.append({
            "pair_id": pair_id,
            "candidate_status": status,
            "candidate_available": candidate is not None,
            "candidate_matches_private_task": status == "candidate_matches_task",
            ("verified_source_feedback_example_count" if evidence_regime ==
                "verified_source_evaluator_feedback" else
                "verified_positive_example_count"): positive_count,
            ("verified_source_feedback_distinct_input_count" if evidence_regime ==
                "verified_source_evaluator_feedback" else
                "verified_positive_distinct_input_count"): distinct_count,
            "source_run_count": len(slot_digests[pair_id]),
            "source_score_digests": sorted(row["score_digest"]
                for row in slot_digests[pair_id]),
            "source_objective_run_digests": sorted(row[
                "objective_run_digest"] for row in slot_digests[pair_id]
                if isinstance(row.get("objective_run_digest"), str)),
            "source_writeback_receipt_digests": sorted(row[
                "writeback_receipt_digest"] for row in slot_digests[pair_id]
                if isinstance(row.get("writeback_receipt_digest"), str)),
            "source_record_digests": sorted(row["record_digest"]
                for row in slot_digests[pair_id]
                if isinstance(row.get("record_digest"), str)),
            "unusable_source_score_count": sum(
                row.get("history_projection_posture") == "owner_score_unusable"
                for row in slot_digests[pair_id]),
            "private_mapping_retained": False,
        })
    body = {
        "schema_version": ("sentientos.variable_mapping_history_candidate_audit:v7"
            if focused_pair_id is not None else
            "sentientos.variable_mapping_history_candidate_audit:v6"
            if evidence_regime == "verified_source_evaluator_feedback" else
            "sentientos.variable_mapping_history_candidate_audit:v5"),
        **({"evidence_regime": evidence_regime}
            if evidence_regime == "verified_source_evaluator_feedback" else {}),
        **({"focused_pair_id": focused_pair_id,
            "cohort_pair_count": PAIR_COUNT,
            "analysis_scope": "preselected_pair_source_feedback_only:v1"}
            if focused_pair_id is not None else {}),
        "cohort_plan_digest": next(iter(cohort_plan_digests)),
        "source_provenance_digest": next(iter(source_provenance_digests)),
        "source_repository_revision": next(iter(source_revisions)),
        "roster_digest": roster["roster_digest"],
        "roster_key_file_sha256": key_file_sha256,
        "pair_count": len(analysed_pair_ids),
        "source_task_count": source_slot_count,
        "source_runs_per_pair": source_runs_per_pair,
        "unusable_source_score_count": sum(
            row.get("history_projection_posture") == "owner_score_unusable"
            for rows in slot_digests.values() for row in rows),
        "candidate_available_count": available,
        "candidate_unavailable_count": len(analysed_pair_ids) - available,
        "unscorable_pair_count": len(unscorable_pairs),
        "candidate_match_count": correct,
        "candidate_mismatch_count": available - correct,
        "candidate_availability_over_all_pairs": (
            available / len(analysed_pair_ids)),
        "candidate_match_fraction_over_all_pairs": (
            correct / len(analysed_pair_ids)),
        "candidate_accuracy_among_available": (
            correct / available if available else None),
        "status_counts": {name: statuses[name] for name in STATUS_NAMES},
        "pairs": pair_reports,
        "relation_values_probe_values_and_answers_retained": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
        "application_cohort_gate_changed": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--roster-key", type=Path, required=True)
    parser.add_argument("--roster-seed", type=int, required=True)
    parser.add_argument("--cohort-plan", type=Path, required=True)
    parser.add_argument("--source-plans", type=Path, nargs="+",
        required=True)
    parser.add_argument("--source-scores", type=Path, nargs="+",
        required=True)
    parser.add_argument("--source-run-roots", type=Path,
        nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    parser.add_argument("--evidence-regime", choices=(
        "score_bound_correct_model_predictions",
        "verified_source_evaluator_feedback"),
        default="score_bound_correct_model_predictions")
    parser.add_argument("--focused-pair-id",
        help="audit exactly one preselected mapping's complete source-run set")
    args = parser.parse_args()
    inputs = [args.roster, args.roster_key, args.cohort_plan,
        *args.source_plans,
        *args.source_scores, *args.source_run_roots]
    _require_output_outside(args.output,
        [path.resolve(strict=True) if path.is_dir()
            else path.resolve(strict=True).parent for path in inputs])
    _require_private_directory(args.output.parent.resolve(strict=True))
    report = audit(roster_path=args.roster.resolve(strict=True),
        key_path=args.roster_key.resolve(strict=True),
        roster_seed=args.roster_seed,
        cohort_plan_path=args.cohort_plan.resolve(strict=True),
        plan_paths=[path.resolve(strict=True) for path in args.source_plans],
        score_paths=[path.resolve(strict=True) for path in args.source_scores],
        run_roots=[path.resolve(strict=True) for path in args.source_run_roots],
        evidence_regime=args.evidence_regime,
        focused_pair_id=args.focused_pair_id)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
