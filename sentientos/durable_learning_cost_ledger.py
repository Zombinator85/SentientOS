"""Receipt-bound, unit-preserving lifecycle cost ledgers for cognition studies."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any


_COST_UNITS = {
    "feedback_records": "record",
    "feedback_labels": "label",
    "source_feedback_labels": "label",
    "qualification_examples": "example",
    "heldout_validation_examples": "example",
    "candidate_example_executions": "execution",
    "primitive_rule_executions": "execution",
    "pair_evaluations": "evaluation",
    "candidate_example_evaluations": "evaluation",
    "selection_work_units": "work_unit",
    "source_candidate_records_scanned": "record",
    "history_records_scanned": "record",
    "history_permission_inventory_verifications": "verification",
    "evidence_receipt_rechecks": "verification",
    "history_retrieval_ns": "nanosecond",
    "model_invocations": "invocation",
    "prompt_tokens": "token",
    "completion_tokens": "token",
    "backend_duration_ns": "nanosecond",
    "runner_duration_ns": "nanosecond",
    "cpu_time_ns": "nanosecond",
    "wall_clock_runner_ns": "nanosecond",
    "gpu_time_ns": "nanosecond",
    "wall_clock_runner_seconds": "second",
    "archive_bytes_written": "byte",
    "archive_bytes_restored": "byte",
    "correction_projection_scans": "projection_scan",
    "correction_dependency_edges_checked": "dependency_edge_check",
    "correction_projections_rebuilt": "projection_rebuild",
    "peak_memory_bytes": "byte",
}
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_BOOLEAN_SCORE_SCHEMA = "sentientos.boolean_procedure_cycle_score:v1"
_HELDOUT_SCORE_EVIDENCE_TYPE = (
    "independently_scored_boolean_cycle_outcome")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_id(value: Any, *, maximum: int) -> bool:
    return (isinstance(value, str) and 1 <= len(value) <= maximum
        and value.strip() == value and "\x00" not in value)


def build_durable_learning_lifecycle_cost_ledger(*, experiment_id: str,
        protocol_digest: str, freeze_digest: str,
        stage_ids_by_condition: Mapping[str, Sequence[str]],
        required_dimensions_by_stage: Mapping[str, Sequence[str]],
        observations: Sequence[Mapping[str, Any]],
        evidence_verifier: Callable[[Mapping[str, Any]], bool]) -> dict[str, Any]:
    """Build an immutable cost vector and expose missing lifecycle evidence.

    Each observation aggregates exactly one condition, stage, and cost unit.
    The caller freezes the required stage inventory and dimensions before the
    cohort runs. ``evidence_verifier`` must verify the referenced receipt or
    audit artifact; merely supplying a digest does not make an observation
    verified. Even a verified receipt must declare complete coverage for its
    stage and dimension before it contributes to a complete lifecycle total.
    Missing, partial, or unverified cells leave that total incomplete, and
    different units are never added together.
    """
    if (not _valid_id(experiment_id, maximum=160)
            or not isinstance(protocol_digest, str)
            or _SHA256.fullmatch(protocol_digest) is None
            or not isinstance(freeze_digest, str)
            or _SHA256.fullmatch(freeze_digest) is None
            or not isinstance(stage_ids_by_condition, Mapping)
            or not stage_ids_by_condition
            or not isinstance(required_dimensions_by_stage, Mapping)
            or not callable(evidence_verifier)
            or not isinstance(observations, Sequence)
            or isinstance(observations, (str, bytes))):
        raise ValueError("durable_learning_cost_ledger_input_invalid")

    stages_by_condition: dict[str, list[str]] = {}
    all_stages: set[str] = set()
    for condition_id, raw_stage_ids in stage_ids_by_condition.items():
        if (not _valid_id(condition_id, maximum=64)
                or not isinstance(raw_stage_ids, Sequence)
                or isinstance(raw_stage_ids, (str, bytes))
                or not raw_stage_ids
                or any(not _valid_id(stage_id, maximum=128)
                    for stage_id in raw_stage_ids)
                or len(set(raw_stage_ids)) != len(raw_stage_ids)):
            raise ValueError("durable_learning_cost_ledger_stage_inventory_invalid")
        stage_ids = list(raw_stage_ids)
        stages_by_condition[condition_id] = stage_ids
        all_stages.update(stage_ids)

    if set(required_dimensions_by_stage) != all_stages:
        raise ValueError("durable_learning_cost_ledger_stage_dimensions_invalid")
    dimensions_by_stage: dict[str, list[str]] = {}
    for stage_id, raw_dimensions in required_dimensions_by_stage.items():
        if (not isinstance(raw_dimensions, Sequence)
                or isinstance(raw_dimensions, (str, bytes))
                or not raw_dimensions
                or any(not isinstance(dimension, str)
                    or dimension not in _COST_UNITS
                    for dimension in raw_dimensions)
                or len(set(raw_dimensions)) != len(raw_dimensions)):
            raise ValueError("durable_learning_cost_ledger_dimensions_invalid")
        dimensions_by_stage[stage_id] = list(raw_dimensions)

    expected_cells = {
        (condition_id, stage_id, dimension)
        for condition_id, stage_ids in stages_by_condition.items()
        for stage_id in stage_ids
        for dimension in dimensions_by_stage[stage_id]
    }
    verified_observations: dict[tuple[str, str, str], dict[str, Any]] = {}
    for raw_observation in observations:
        fields = {"condition_id", "stage_id", "dimension", "amount",
            "evidence_digest", "coverage"}
        if not isinstance(raw_observation, Mapping) or set(raw_observation) != fields:
            raise ValueError("durable_learning_cost_ledger_observation_invalid")
        observation_condition_id = raw_observation.get("condition_id")
        observation_stage_id = raw_observation.get("stage_id")
        dimension = raw_observation.get("dimension")
        amount = raw_observation.get("amount")
        evidence_digest = raw_observation.get("evidence_digest")
        coverage = raw_observation.get("coverage")
        if (not isinstance(observation_condition_id, str)
                or not _valid_id(observation_condition_id, maximum=64)
                or not isinstance(observation_stage_id, str)
                or not _valid_id(observation_stage_id, maximum=128)
                or not isinstance(dimension, str)
                or dimension not in _COST_UNITS):
            raise ValueError("durable_learning_cost_ledger_observation_invalid")
        condition_id = observation_condition_id
        stage_id = observation_stage_id
        cell = (condition_id, stage_id, dimension)
        if (cell not in expected_cells
                or type(amount) is not int or amount < 0
                or not isinstance(evidence_digest, str)
                or _SHA256.fullmatch(evidence_digest) is None
                or not isinstance(coverage, str)
                or coverage not in {"complete", "partial"}
                or cell in verified_observations):
            raise ValueError("durable_learning_cost_ledger_observation_invalid")
        verified = evidence_verifier(dict(raw_observation)) is True
        verified_observations[cell] = {
            **dict(raw_observation),
            "unit": _COST_UNITS[dimension],
            "evidence_verified": verified,
        }

    conditions: dict[str, dict[str, Any]] = {}
    required_cell_count = 0
    verified_cell_count = 0
    complete_cell_count = 0
    for condition_id in sorted(stages_by_condition):
        stage_ids = stages_by_condition[condition_id]
        by_dimension: dict[str, list[str]] = {}
        for stage_id in stage_ids:
            for dimension in dimensions_by_stage[stage_id]:
                by_dimension.setdefault(dimension, []).append(stage_id)
        dimension_totals: dict[str, dict[str, Any]] = {}
        missing_cells: list[dict[str, str]] = []
        unverified_cells: list[dict[str, str]] = []
        partial_cells: list[dict[str, str]] = []
        for dimension, required_stage_ids in sorted(by_dimension.items()):
            observed_total = 0
            verified_stage_ids = []
            complete_stage_ids = []
            partial_stage_ids = []
            dimension_missing = []
            dimension_unverified = []
            dimension_partial = []
            for stage_id in required_stage_ids:
                cell = (condition_id, stage_id, dimension)
                observation = verified_observations.get(cell)
                if observation is None:
                    dimension_missing.append(stage_id)
                    missing_cells.append({"stage_id": stage_id,
                        "dimension": dimension})
                elif observation["evidence_verified"] is not True:
                    dimension_unverified.append(stage_id)
                    unverified_cells.append({"stage_id": stage_id,
                        "dimension": dimension})
                else:
                    observed_total += observation["amount"]
                    verified_stage_ids.append(stage_id)
                    if observation["coverage"] == "complete":
                        complete_stage_ids.append(stage_id)
                    else:
                        dimension_partial.append(stage_id)
                        partial_stage_ids.append(stage_id)
                        partial_cells.append({"stage_id": stage_id,
                            "dimension": dimension})
            required_cell_count += len(required_stage_ids)
            verified_cell_count += len(verified_stage_ids)
            complete_cell_count += len(complete_stage_ids)
            complete = (not dimension_missing and not dimension_unverified
                and not dimension_partial)
            dimension_totals[dimension] = {
                "unit": _COST_UNITS[dimension],
                "status": "complete" if complete else "incomplete",
                "total": observed_total if complete else None,
                "observed_total": observed_total,
                "required_stage_ids": list(required_stage_ids),
                "verified_stage_ids": verified_stage_ids,
                "complete_stage_ids": complete_stage_ids,
                "partial_stage_ids": partial_stage_ids,
                "missing_stage_ids": dimension_missing,
                "unverified_stage_ids": dimension_unverified,
                "partial_coverage_stage_ids": dimension_partial,
            }
        complete = not missing_cells and not unverified_cells and not partial_cells
        conditions[condition_id] = {
            "status": "complete" if complete else "incomplete",
            "stage_ids": list(stage_ids),
            "cost_by_dimension": dimension_totals,
            "missing_cells": missing_cells,
            "unverified_cells": unverified_cells,
            "partial_cells": partial_cells,
        }

    semantic = {
        "schema_version": "sentientos.durable_learning_lifecycle_cost_ledger:v1",
        "experiment_id": experiment_id,
        "protocol_digest": protocol_digest,
        "freeze_digest": freeze_digest,
        "conditions": conditions,
        "observations": [verified_observations[key] for key in sorted(
            verified_observations)],
        "required_cell_count": required_cell_count,
        "verified_cell_count": verified_cell_count,
        "complete_cell_count": complete_cell_count,
        "incomplete_cell_count": required_cell_count - complete_cell_count,
        "different_units_combined": False,
        "learning_established": False,
        "authority": False,
    }
    ledger_digest = _digest(semantic)
    return {**semantic,
        "ledger_id": "devexp-durable-learning-cost-ledger-"
            + ledger_digest.removeprefix("sha256:")[:24],
        "ledger_digest": ledger_digest}


def strategy_attempt_cost_observations_from_receipt_bundle(*,
        condition_id: str, stage_id: str,
        receipt_bundle: Mapping[str, Any],
        feedback_trace_evidence_verifier: Callable[..., Any],
        execution_evidence_verifier: Callable[..., Any],
        outcome_evidence_verifier: Callable[..., Any]) -> list[dict[str, Any]]:
    """Project one verified procedural attempt into lifecycle cost cells.

    This covers only the procedural-attempt stage. Source acquisition,
    qualification setup, archive persistence/reload, correction, and held-out
    scoring must be represented by their own observations in the full ledger.
    """
    if (not _valid_id(condition_id, maximum=64)
            or not _valid_id(stage_id, maximum=128)
            or not isinstance(receipt_bundle, Mapping)):
        raise ValueError("strategy_attempt_cost_observation_input_invalid")
    from work.strategy_feedback_trace_contract import (
        verify_strategy_outcome_receipt_bundle,
    )
    checked = verify_strategy_outcome_receipt_bundle(
        bundle=receipt_bundle,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier,
        execution_evidence_verifier=execution_evidence_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier)
    captured = checked.get("event_capture_payload")
    if not isinstance(captured, Mapping):
        raise ValueError("strategy_attempt_cost_event_capture_required")
    outcome = checked["outcome_record"]
    execution = checked["execution_receipt"]
    event_records = captured["event_records"]
    history_records_scanned = sum(
        record["details"].get("work_kind") == "verified_history_outcome"
        for record in event_records
        if record["event_kind"] == "selection_work_unit")
    permission_checks = sum(
        record["details"].get("work_kind")
            == "verified_permission_inventory"
        for record in event_records
        if record["event_kind"] == "selection_work_unit")
    prefix_rechecks = [record["details"] for record in event_records
        if record["event_kind"] == "history_prefix_recheck"]
    if len(prefix_rechecks) > 1:
        raise ValueError(
            "strategy_attempt_cost_history_recheck_event_ambiguous")
    amounts = {
        "feedback_labels": outcome["feedback_label_count"],
        "pair_evaluations": outcome["pair_evaluations"],
        "candidate_example_evaluations": outcome[
            "candidate_example_evaluations"],
        "selection_work_units": outcome["selection_work_units"],
        "history_records_scanned": history_records_scanned,
        "history_permission_inventory_verifications": permission_checks,
        "runner_duration_ns": execution["elapsed_ns"],
        "peak_memory_bytes": execution["peak_memory_bytes"],
    }
    if prefix_rechecks:
        amounts["evidence_receipt_rechecks"] = prefix_rechecks[0][
            "bundle_count"]
        amounts["history_retrieval_ns"] = prefix_rechecks[0]["elapsed_ns"]
    # The score receipt independently binds probe count and correct/wrong/
    # abstained totals, including failed qualification attempts.
    score_receipt = checked.get("qualification_score_receipt")
    if isinstance(score_receipt, Mapping):
        amounts["qualification_examples"] = score_receipt[
            "qualification_probe_count"]
    evidence_digest = _digest(checked)
    return [{"condition_id": condition_id, "stage_id": stage_id,
        "dimension": dimension, "amount": amount,
        "evidence_digest": evidence_digest, "coverage": "complete"}
        for dimension, amount in sorted(amounts.items())]


def heldout_score_cost_observations_from_receipts(*, condition_id: str,
        stage_id: str, expected_task_digest: str,
        score_receipt: Mapping[str, Any],
        score_evidence_ref: Mapping[str, Any],
        score_evidence_verifier: Callable[..., Any]
        ) -> list[dict[str, Any]]:
    """Derive held-out scoring costs from independent score receipts.

    The receipt schema matches the independent Boolean-cycle scorer. Its
    evidence verifier must recheck the score and its attestation; the caller
    supplies neither the held-out count nor a trusted score total. Scorer
    This projection counts held-out examples only. It makes no claim about
    the scorer's runtime or memory because the scorer has no such receipt.
    """
    expected_fields = {"schema_version", "task_digest", "response_digest",
        "task_family_id", "qualification_probe_count", "heldout_probe_count",
        "outcomes_by_role", "probe_outcomes", "reference_answers_evaluated",
        "answer_values_recorded", "answer_values_revealed", "authority",
        "score_digest"}
    if (not _valid_id(condition_id, maximum=64)
            or not _valid_id(stage_id, maximum=128)
            or not isinstance(expected_task_digest, str)
            or _SHA256.fullmatch(expected_task_digest) is None
            or not isinstance(score_receipt, Mapping)
            or set(score_receipt) != expected_fields
            or score_receipt.get("schema_version") != _BOOLEAN_SCORE_SCHEMA
            or not isinstance(score_receipt.get("task_digest"), str)
            or _SHA256.fullmatch(score_receipt["task_digest"]) is None
            or not isinstance(score_receipt.get("response_digest"), str)
            or _SHA256.fullmatch(score_receipt["response_digest"]) is None
            or not isinstance(score_receipt.get("score_digest"), str)
            or _SHA256.fullmatch(score_receipt["score_digest"]) is None
            or not _valid_id(score_receipt.get("task_family_id"), maximum=128)
            or type(score_receipt.get("qualification_probe_count")) is not int
            or score_receipt["qualification_probe_count"] < 0
            or type(score_receipt.get("heldout_probe_count")) is not int
            or score_receipt["heldout_probe_count"] <= 0
            or not isinstance(score_receipt.get("probe_outcomes"), list)
            or len(score_receipt["probe_outcomes"])
                != score_receipt["qualification_probe_count"]
                    + score_receipt["heldout_probe_count"]
            or score_receipt.get("reference_answers_evaluated") is not True
            or score_receipt.get("answer_values_recorded") is not False
            or score_receipt.get("answer_values_revealed") is not False
            or score_receipt.get("authority") is not False
            or not isinstance(score_evidence_ref, Mapping)
            or set(score_evidence_ref) != {"evidence_id", "evidence_digest",
                "evidence_type"}
            or not _valid_id(score_evidence_ref.get("evidence_id"), maximum=128)
            or not isinstance(score_evidence_ref.get("evidence_digest"), str)
            or _SHA256.fullmatch(score_evidence_ref["evidence_digest"]) is None
            or score_evidence_ref.get("evidence_type")
                != _HELDOUT_SCORE_EVIDENCE_TYPE
            or not callable(score_evidence_verifier)
            ):
        raise ValueError("heldout_score_cost_input_invalid")
    if score_receipt["task_digest"] != expected_task_digest:
        raise ValueError("heldout_score_task_binding_mismatch")
    semantic = {key: value for key, value in score_receipt.items()
        if key != "score_digest"}
    if score_receipt["score_digest"] != _digest(semantic):
        raise ValueError("heldout_score_receipt_digest_mismatch")
    bindings = {
        "task_digest": expected_task_digest,
        "response_digest": score_receipt["response_digest"],
        "score_digest": score_receipt["score_digest"],
        "task_family_id": score_receipt["task_family_id"],
        "qualification_probe_count": score_receipt[
            "qualification_probe_count"],
        "heldout_probe_count": score_receipt["heldout_probe_count"],
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    proof = score_evidence_verifier(evidence_ref=dict(score_evidence_ref),
        expected_bindings=bindings)
    if (not isinstance(proof, Mapping)
            or set(proof) != {"evidence_id", "evidence_digest", "verified",
                "bindings"}
            or proof.get("evidence_id") != score_evidence_ref["evidence_id"]
            or proof.get("evidence_digest")
                != score_evidence_ref["evidence_digest"]
            or proof.get("verified") is not True
            or proof.get("bindings") != bindings):
        raise ValueError("heldout_score_receipt_unverified")

    evidence_digest = _digest({
        "score_receipt": dict(score_receipt),
        "score_evidence_ref": dict(score_evidence_ref)})
    amounts = {
        "heldout_validation_examples": score_receipt["heldout_probe_count"],
    }
    return [{"condition_id": condition_id, "stage_id": stage_id,
        "dimension": dimension, "amount": amount,
        "evidence_digest": evidence_digest, "coverage": "complete"}
        for dimension, amount in sorted(amounts.items())]


_GENERATION_COST_DIMENSIONS = {
    "candidate_example_executions": "candidate_example_executions",
    "evidence_receipt_rechecks": "evidence_receipt_rechecks",
    "history_permission_inventory_verifications":
        "history_permission_inventory_verifications",
    "history_records_scanned": "history_records_scanned",
    "history_selection_work_units": "selection_work_units",
    "pair_evaluations": "pair_evaluations",
    "primitive_rule_executions": "primitive_rule_executions",
    "qualification_examples": "qualification_examples",
    "source_candidate_records_scanned": "source_candidate_records_scanned",
    "target_feedback_labels": "source_feedback_labels",
}


def cumulative_procedure_generation_stage_cost_observations(*,
        condition_id: str, stage_id: str,
        stage_record: Mapping[str, Any],
        evidence_verifier: Callable[[Mapping[str, Any]], bool]
        ) -> list[dict[str, Any]]:
    """Project one reverified generation stage into unit-preserving costs.

    The verifier must recheck the stage's embedded qualification, source,
    history, and checkpoint evidence. Fixture callbacks test the projection
    contract only and are not study evidence.
    """
    if (not _valid_id(condition_id, maximum=64)
            or not _valid_id(stage_id, maximum=128)
            or not isinstance(stage_record, Mapping)
            or not callable(evidence_verifier)):
        raise ValueError("cumulative_generation_cost_input_invalid")
    stage_digest = stage_record.get("stage_digest")
    stage_body = {key: value for key, value in stage_record.items()
        if key != "stage_digest"}
    generation_record = stage_record.get("generation_record")
    generation_costs = stage_record.get("generation_cost_observations")
    generation_digest = (generation_record.get("generation_digest")
        if isinstance(generation_record, Mapping) else None)
    generation_body = ({key: value for key, value in generation_record.items()
        if key != "generation_digest"}
        if isinstance(generation_record, Mapping) else {})
    expected_fields = set(_GENERATION_COST_DIMENSIONS)
    base_fields = expected_fields - {"history_records_scanned",
        "history_selection_work_units",
        "history_permission_inventory_verifications"}
    if (not isinstance(generation_costs, Mapping)
            or frozenset(generation_costs) not in {frozenset(base_fields),
                frozenset(expected_fields)}):
        raise ValueError("cumulative_generation_cost_record_invalid")
    if (not isinstance(stage_digest, str)
            or _SHA256.fullmatch(stage_digest) is None
            or _digest(stage_body) != stage_digest
            or not isinstance(generation_record, Mapping)
            or not isinstance(generation_digest, str)
            or _SHA256.fullmatch(generation_digest) is None
            or _digest(generation_body) != generation_digest
            or stage_record.get("generation_digest") != generation_digest
            or stage_record.get("generation_cost_observations")
                != generation_record.get("cost_observations")
            or stage_record.get("checkpoint_reload_verified") is not True
            or stage_record.get("fresh_process_deserialization_verified")
                is not True
            or stage_record.get("external_receipts_reverified_after_restart")
                is not True):
        raise ValueError("cumulative_generation_cost_record_invalid")
    written = stage_record.get("checkpoint_bytes_written")
    restored = stage_record.get("archive_bytes_restored")
    already_present = stage_record.get("persisted_already_present")
    if (type(written) is not int or written < 0
            or type(restored) is not int or restored <= 0
            or type(already_present) is not bool
            or (already_present and written != 0)
            or (not already_present and written <= 0)
            or any(type(amount) is not int or amount < 0
                for amount in generation_costs.values())):
        raise ValueError("cumulative_generation_cost_record_invalid")
    if evidence_verifier(dict(stage_record)) is not True:
        raise ValueError("cumulative_generation_cost_evidence_unverified")
    amounts = {dimension: generation_costs[source_dimension]
        for source_dimension, dimension in _GENERATION_COST_DIMENSIONS.items()
        if source_dimension in generation_costs}
    amounts["archive_bytes_written"] = written
    amounts["archive_bytes_restored"] = restored
    return [{"condition_id": condition_id, "stage_id": stage_id,
        "dimension": dimension, "amount": amount,
        "evidence_digest": stage_digest, "coverage": "complete"}
        for dimension, amount in sorted(amounts.items())]


def cumulative_procedure_generation_chain_cost_observations(*,
        condition_id: str, chain_record: Mapping[str, Any],
        initial_archive: Mapping[str, Any],
        evidence_verifier: Callable[[Mapping[str, Any]], bool]
        ) -> list[dict[str, Any]]:
    """Project the seed archive and every reverified generation stage.

    The seed's source-acquisition feedback is measured from its archive rows.
    Every stage is content-digest checked and passed to ``evidence_verifier``;
    that callback must verify its external source, qualification, history, and
    checkpoint receipts. Fixture callbacks do not establish study evidence.
    """
    if (not _valid_id(condition_id, maximum=64)
            or not isinstance(chain_record, Mapping)
            or not isinstance(initial_archive, Mapping)
            or not callable(evidence_verifier)):
        raise ValueError("cumulative_generation_chain_cost_input_invalid")
    chain_digest = chain_record.get("chain_digest")
    chain_body = {key: value for key, value in chain_record.items()
        if key != "chain_digest"}
    stages = chain_record.get("stages")
    entries = initial_archive.get("entries")
    if (chain_record.get("schema_version")
            != "sentientos.cumulative_procedure_generation_chain:v10"
            or not isinstance(chain_digest, str)
            or _SHA256.fullmatch(chain_digest) is None
            or _digest(chain_body) != chain_digest
            or not isinstance(stages, list)
            or type(chain_record.get("generation_count")) is not int
            or not 1 <= chain_record["generation_count"] <= 100
            or len(stages) != chain_record["generation_count"]
            or chain_record.get("initial_archive_digest")
                != initial_archive.get("archive_digest")
            or not isinstance(initial_archive.get("archive_digest"), str)
            or _SHA256.fullmatch(initial_archive["archive_digest"]) is None
            or not isinstance(entries, list)):
        raise ValueError("cumulative_generation_chain_cost_record_invalid")
    source_feedback_labels = 0
    for entry in entries:
        if (not isinstance(entry, Mapping)
                or type(entry.get("source_acquisition_feedback_count"))
                    is not int
                or entry["source_acquisition_feedback_count"] < 0):
            raise ValueError("cumulative_generation_chain_cost_archive_invalid")
        source_feedback_labels += entry[
            "source_acquisition_feedback_count"]
    if (source_feedback_labels != chain_record.get(
            "starting_archive_acquisition_feedback_labels")
            or evidence_verifier(dict(initial_archive)) is not True):
        raise ValueError("cumulative_generation_chain_cost_archive_unverified")
    observations = [{"condition_id": condition_id,
        "stage_id": "starting_archive",
        "dimension": "source_feedback_labels",
        "amount": source_feedback_labels,
        "evidence_digest": initial_archive["archive_digest"],
        "coverage": "complete"}]
    for index, stage in enumerate(stages, start=1):
        observations.extend(
            cumulative_procedure_generation_stage_cost_observations(
                condition_id=condition_id,
                stage_id=f"generation-{index}",
                stage_record=stage,
                evidence_verifier=evidence_verifier))
    return observations


def procedure_archive_correction_cost_observations(*,
        condition_id: str, stage_id: str,
        correction_receipt: Mapping[str, Any],
        evidence_verifier: Callable[[Mapping[str, Any]], bool]
        ) -> list[dict[str, Any]]:
    """Project digest-bound correction operation counts into lifecycle costs.

    The verifier must bind the receipt to its prior archive, corrected archive,
    replacement projection, and correction protocol. Counts are deterministic
    operations performed by the correction algorithm, not elapsed time or a
    claim that the replacement was correct or qualified.
    """
    if (not _valid_id(condition_id, maximum=64)
            or not _valid_id(stage_id, maximum=128)
            or not isinstance(correction_receipt, Mapping)
            or not callable(evidence_verifier)):
        raise ValueError("procedure_archive_correction_cost_input_invalid")
    digest = correction_receipt.get("correction_digest")
    body = {key: value for key, value in correction_receipt.items()
        if key != "correction_digest"}
    dimensions = ("correction_projection_scans",
        "correction_dependency_edges_checked",
        "correction_projections_rebuilt")
    if (correction_receipt.get("schema_version")
            != "sentientos.experimental_learner_procedure_archive_correction:v2"
            or not isinstance(digest, str)
            or _SHA256.fullmatch(digest) is None
            or _digest(body) != digest
            or any(type(correction_receipt.get(dimension)) is not int
                or correction_receipt[dimension] < 0
                for dimension in dimensions)
            or correction_receipt.get("qualification_claim") is not False
            or correction_receipt.get("applicability_established") is not False
            or correction_receipt.get("persistent_write_performed") is not False):
        raise ValueError("procedure_archive_correction_cost_record_invalid")
    if evidence_verifier(dict(correction_receipt)) is not True:
        raise ValueError("procedure_archive_correction_cost_evidence_unverified")
    return [{"condition_id": condition_id, "stage_id": stage_id,
        "dimension": dimension,
        "amount": correction_receipt[dimension],
        "evidence_digest": digest, "coverage": "complete"}
        for dimension in dimensions]


def verify_durable_learning_lifecycle_cost_ledger(
        ledger: Mapping[str, Any]) -> dict[str, Any]:
    """Verify ledger integrity without re-opening its cited evidence sources."""
    fields = {
        "schema_version", "experiment_id", "protocol_digest", "freeze_digest",
        "conditions", "observations", "required_cell_count",
        "verified_cell_count", "complete_cell_count",
        "incomplete_cell_count",
        "different_units_combined", "learning_established", "authority",
        "ledger_id", "ledger_digest",
    }
    if (not isinstance(ledger, Mapping) or set(ledger) != fields
            or ledger.get("schema_version") !=
                "sentientos.durable_learning_lifecycle_cost_ledger:v1"
            or ledger.get("different_units_combined") is not False
            or ledger.get("learning_established") is not False
            or ledger.get("authority") is not False):
        raise ValueError("durable_learning_cost_ledger_integrity_invalid")
    semantic = {key: ledger[key] for key in fields
        if key not in {"ledger_id", "ledger_digest"}}
    expected_digest = _digest(semantic)
    expected_id = "devexp-durable-learning-cost-ledger-" + (
        expected_digest.removeprefix("sha256:")[:24])
    if (ledger.get("ledger_digest") != expected_digest
            or ledger.get("ledger_id") != expected_id):
        raise ValueError("durable_learning_cost_ledger_digest_mismatch")
    return {
        "schema_version":
            "sentientos.durable_learning_lifecycle_cost_ledger_verification:v1",
        "ledger_id": expected_id,
        "ledger_digest": expected_digest,
        "ledger_integrity_verified": True,
        "external_evidence_reverified": False,
        "learning_established": False,
        "authority": False,
    }


def compare_durable_learning_lifecycle_cost_conditions(*,
        ledger: Mapping[str, Any], treatment_condition_id: str,
        control_condition_id: str,
        matched_stage_pairs: Sequence[Sequence[str]]) -> dict[str, Any]:
    """Compare two complete condition vectors without combining units.

    The comparison validates the ledger's content digest and requires both
    conditions to have complete totals for the exact same dimensions. It does
    not reopen external evidence, compare performance, or establish learning.
    """
    if (not _valid_id(treatment_condition_id, maximum=64)
            or not _valid_id(control_condition_id, maximum=64)
            or treatment_condition_id == control_condition_id
            or not isinstance(matched_stage_pairs, Sequence)
            or isinstance(matched_stage_pairs, (str, bytes, bytearray))
            or not matched_stage_pairs):
        raise ValueError("durable_learning_cost_comparison_input_invalid")
    verification = verify_durable_learning_lifecycle_cost_ledger(ledger)
    conditions = ledger.get("conditions")
    if (not isinstance(conditions, Mapping)
            or treatment_condition_id not in conditions
            or control_condition_id not in conditions):
        raise ValueError("durable_learning_cost_comparison_condition_missing")
    treatment = conditions[treatment_condition_id]
    control = conditions[control_condition_id]
    if (not isinstance(treatment, Mapping)
            or not isinstance(control, Mapping)
            or treatment.get("status") != "complete"
            or control.get("status") != "complete"):
        raise ValueError("durable_learning_cost_comparison_incomplete")
    treatment_stages = treatment.get("stage_ids")
    control_stages = control.get("stage_ids")
    if (not isinstance(treatment_stages, list)
            or not isinstance(control_stages, list)):
        raise ValueError("durable_learning_cost_comparison_stage_inventory_invalid")
    stage_pairs: list[tuple[str, str]] = []
    for pair in matched_stage_pairs:
        if (not isinstance(pair, Sequence)
                or isinstance(pair, (str, bytes, bytearray))
                or len(pair) != 2
                or not all(_valid_id(stage_id, maximum=128)
                    for stage_id in pair)):
            raise ValueError("durable_learning_cost_comparison_stage_pair_invalid")
        stage_pairs.append((pair[0], pair[1]))
    if ([pair[0] for pair in stage_pairs] != treatment_stages
            or [pair[1] for pair in stage_pairs] != control_stages):
        raise ValueError("durable_learning_cost_comparison_stage_roster_mismatch")
    treatment_costs = treatment.get("cost_by_dimension")
    control_costs = control.get("cost_by_dimension")
    if (not isinstance(treatment_costs, Mapping)
            or not isinstance(control_costs, Mapping)
            or set(treatment_costs) != set(control_costs)):
        raise ValueError("durable_learning_cost_comparison_dimensions_mismatch")

    differences: dict[str, dict[str, Any]] = {}
    observations = ledger.get("observations")
    if not isinstance(observations, list):
        raise ValueError("durable_learning_cost_comparison_observations_invalid")
    by_condition_stage: dict[tuple[str, str], dict[str, int]] = {}
    for observation in observations:
        if not isinstance(observation, Mapping):
            raise ValueError("durable_learning_cost_comparison_observations_invalid")
        condition_id = observation.get("condition_id")
        stage_id = observation.get("stage_id")
        dimension = observation.get("dimension")
        amount = observation.get("amount")
        if (not isinstance(condition_id, str)
                or not isinstance(stage_id, str)
                or not isinstance(dimension, str)
                or dimension not in _COST_UNITS
                or type(amount) is not int):
            raise ValueError("durable_learning_cost_comparison_observations_invalid")
        key = (condition_id, stage_id)
        by_condition_stage.setdefault(key, {})[dimension] = amount
    paired_stage_differences: list[dict[str, Any]] = []
    for treatment_stage_id, control_stage_id in stage_pairs:
        treatment_stage = by_condition_stage.get(
            (treatment_condition_id, treatment_stage_id), {})
        control_stage = by_condition_stage.get(
            (control_condition_id, control_stage_id), {})
        if set(treatment_stage) != set(control_stage):
            raise ValueError(
                "durable_learning_cost_comparison_stage_dimensions_mismatch")
        paired_stage_differences.append({
            "treatment_stage_id": treatment_stage_id,
            "control_stage_id": control_stage_id,
            "dimensions": {dimension: {
                "unit": _COST_UNITS[dimension],
                "treatment_total": treatment_stage[dimension],
                "control_total": control_stage[dimension],
                "treatment_minus_control": treatment_stage[dimension]
                    - control_stage[dimension],
            } for dimension in sorted(treatment_stage)},
        })
    for dimension in sorted(treatment_costs):
        treatment_cell = treatment_costs[dimension]
        control_cell = control_costs[dimension]
        if (not isinstance(treatment_cell, Mapping)
                or not isinstance(control_cell, Mapping)
                or treatment_cell.get("status") != "complete"
                or control_cell.get("status") != "complete"
                or treatment_cell.get("unit") != control_cell.get("unit")
                or type(treatment_cell.get("total")) is not int
                or type(control_cell.get("total")) is not int):
            raise ValueError(
                "durable_learning_cost_comparison_dimension_invalid")
        delta = treatment_cell["total"] - control_cell["total"]
        differences[dimension] = {
            "unit": treatment_cell["unit"],
            "treatment_total": treatment_cell["total"],
            "control_total": control_cell["total"],
            "treatment_minus_control": delta,
            "direction": ("treatment_higher" if delta > 0 else
                "treatment_lower" if delta < 0 else "equal"),
        }

    semantic = {
        "schema_version":
            "sentientos.durable_learning_lifecycle_cost_comparison:v1",
        "ledger_id": verification["ledger_id"],
        "ledger_digest": verification["ledger_digest"],
        "treatment_condition_id": treatment_condition_id,
        "control_condition_id": control_condition_id,
        "matched_stage_pairs": [list(pair) for pair in stage_pairs],
        "paired_stage_differences": paired_stage_differences,
        "dimension_differences": differences,
        "different_units_combined": False,
        "external_evidence_reverified": False,
        "performance_compared": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "comparison_digest": _digest(semantic)}
