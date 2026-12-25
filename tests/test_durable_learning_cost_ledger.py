from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from sentientos.durable_learning_cost_ledger import (
    build_durable_learning_lifecycle_cost_ledger,
    compare_durable_learning_lifecycle_cost_conditions,
    heldout_score_cost_observations_from_receipts,
    procedure_archive_correction_cost_observations,
    strategy_attempt_cost_observations_from_receipt_bundle,
    verify_durable_learning_lifecycle_cost_ledger,
)
from work.cumulative_strategy_history_cycle import (
    _expected_envelope_id,
    run_cumulative_strategy_history_condition,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_strategy_execution_receipt,
    build_strategy_feedback_trace_receipt,
    build_strategy_qualification_score_receipt,
    build_strategy_outcome_receipt_bundle,
)

pytestmark = pytest.mark.no_legacy_skip


_PROTOCOL_DIGEST = "sha256:" + "a" * 64
_FREEZE_DIGEST = "sha256:" + "b" * 64


def _plan() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    stages = {
        "retained": ["retained-source", "retained-qualification",
            "retained-target", "retained-heldout"],
        "no-retention": ["baseline-source", "baseline-qualification",
            "baseline-target", "baseline-heldout"],
    }
    dimensions = {
        "retained-source": ["feedback_records",
            "candidate_example_executions"],
        "retained-qualification": ["qualification_examples"],
        "retained-target": ["feedback_records",
            "candidate_example_executions", "wall_clock_runner_seconds",
            "wall_clock_runner_ns"],
        "retained-heldout": ["heldout_validation_examples"],
        "baseline-source": ["feedback_records",
            "candidate_example_executions"],
        "baseline-qualification": ["qualification_examples"],
        "baseline-target": ["feedback_records",
            "candidate_example_executions", "wall_clock_runner_seconds",
            "wall_clock_runner_ns"],
        "baseline-heldout": ["heldout_validation_examples"],
    }
    return stages, dimensions


def _observation(condition: str, stage: str, dimension: str,
        amount: int, marker: str,
        coverage: str = "complete") -> dict[str, object]:
    return {
        "condition_id": condition,
        "stage_id": stage,
        "dimension": dimension,
        "amount": amount,
        "evidence_digest": "sha256:" + marker * 64,
        "coverage": coverage,
    }


def _digest(value: object) -> str:
    import hashlib
    import json
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _strategy_proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _strategy_attempt_receipt_bundle(*, qualified: bool = True,
        source_task_digest: str | None = None,
        record_id: str = "cost-attempt-1"
        ) -> dict[str, object]:
    capture = StrategyFeedbackEventCapture()
    capture("pair_evaluation", {"pair_index": 0,
        "first_skill_digest": _digest("left"),
        "second_skill_digest": _digest("right")})
    capture("candidate_example_evaluation", {
        "candidate_digest": _digest("candidate"), "feedback_index": 0})
    capture("source_feedback_label", {"feedback_index": 0,
        "input_digest": _digest("input"),
        "expected_output_digest": _digest("target"),
        "recurrence_context_id": "ctx_" + "c" * 64})
    capture("selection_work_unit", {"work_kind": "verified_history_outcome",
        "record_digest": _digest("history")})
    capture("selection_work_unit", {
        "work_kind": "verified_permission_inventory",
        "record_digest": _digest("permission")})
    capture("selection_work_unit", {"work_kind": "constructed_strategy_estimate",
        "strategy_revision_digest": _digest("strategy-v1"),
        "observation_count": 2})
    capture("history_prefix_recheck", {
        "prefix_digest": _digest("history-prefix"),
        "bundle_count": 2, "elapsed_ns": 456})
    if qualified:
        capture("qualification", {"program_digest": _digest("program"),
            "target_task_digest": _digest("target-task"),
            "qualification_evidence_digest": _digest("qualification"),
            "qualification_probe_count": 7})
    payload = capture.evidence_payload()
    trace = build_strategy_feedback_trace_receipt(
        record_id=record_id, strategy_id="strategy-a",
        strategy_revision_digest=_digest("strategy-v1"),
        source_task_digest=(source_task_digest or _digest("source-task")),
        task_profile_digest=_digest("profile"),
        procedure_archive_digest=_digest("archive"),
        event_rows=payload["event_rows"],
        evidence_ref={"evidence_id": "cost-trace-1",
            "evidence_digest": payload["payload_digest"],
            "evidence_type": "verified_strategy_feedback_trace"},
        evidence_verifier=_strategy_proof)
    execution = build_strategy_execution_receipt(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=trace["source_task_digest"],
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        event_rows_digest=trace["event_rows_digest"], elapsed_ns=1234,
        peak_memory_bytes=5678,
        evidence_ref={"evidence_id": "cost-execution-1",
            "evidence_digest": _digest("execution"),
            "evidence_type": "verified_strategy_execution_receipt"},
        evidence_verifier=_strategy_proof)
    score = build_strategy_qualification_score_receipt(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=trace["source_task_digest"],
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        candidate_selection_digest=_digest("selection"),
        program_digest=_digest("program"),
        target_task_family_id="predicate-family",
        target_recurrence_context_id="ctx_" + "c" * 64,
        target_recurrence_context_status="stable",
        active_model_identity_digest=_digest("model"),
        qualification_input_commitment_digest=_digest("probe-roster"),
        prior_probe_exposure_inventory_digest=_digest("prior-inputs"),
        qualification_probe_count=7, correct_count=(7 if qualified else 4),
        wrong_count=(0 if qualified else 2),
        abstained_count=(0 if qualified else 1),
        evidence_ref={"evidence_id": "cost-qualification-1",
            "evidence_digest": _digest("qualification-score"),
            "evidence_type": "independent_procedure_qualification"},
        evidence_verifier=_strategy_proof)
    return build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_strategy_proof,
        execution_receipt=execution,
        execution_evidence_verifier=_strategy_proof,
        termination_status="qualified" if qualified else "failed",
        outcome_evidence_ref={"evidence_id": "cost-outcome-1",
            "evidence_digest": _digest("outcome"),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_strategy_proof,
        qualified_procedure_digest=(
            _digest("qualified") if qualified else None),
        candidate_selection_digest=_digest("selection"),
        qualification_score_receipt=score,
        event_capture_payload=payload)


def _heldout_score_receipt(*, task_digest: str | None = None) -> dict:
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_score:v1",
        "task_digest": task_digest or _digest("heldout-task"),
        "response_digest": _digest("heldout-response"),
        "task_family_id": "boolean-fixture",
        "qualification_probe_count": 1,
        "heldout_probe_count": 2,
        "outcomes_by_role": {
            "qualification": {"correct": 1, "wrong": 0,
                "abstained": 0, "invalid": 0},
            "heldout": {"correct": 1, "wrong": 1,
                "abstained": 0, "invalid": 0}},
        "probe_outcomes": [
            {"probe_commitment": _digest("qualification-1"),
                "role": "qualification", "outcome": "correct"},
            {"probe_commitment": _digest("heldout-1"),
                "role": "heldout", "outcome": "correct"},
            {"probe_commitment": _digest("heldout-2"),
                "role": "heldout", "outcome": "wrong"}],
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}


def test_cycle_coordinator_projects_costs_from_real_verified_receipt_bundles():
    condition = "relevant_experience_withheld"
    task_digests = [_digest(f"cycle-task-{index}") for index in range(3)]
    protocol = {
        "protocol_id": "cost-ledger-cycle-integration-v1",
        "protocol_digest": _PROTOCOL_DIGEST,
        "acquisition_task_digests": task_digests,
        "condition_contract": {"acquisition": [condition]},
    }
    backing: dict[str, dict[str, object]] = {}
    for index, task_digest in enumerate(task_digests):
        envelope_id = _expected_envelope_id(protocol_id=protocol["protocol_id"],
            condition=condition, task_digest=task_digest)
        receipt_bundle = _strategy_attempt_receipt_bundle(
            source_task_digest=task_digest, record_id=f"cost-cycle-{index}")
        semantic = {"protocol_id": protocol["protocol_id"],
            "condition": condition, "task_digest": task_digest,
            "strategy_receipt_bundle": receipt_bundle}
        backing[envelope_id] = {**semantic,
            "envelope_id": envelope_id, "envelope_digest": _digest(semantic)}

    class _Store:
        def __init__(self) -> None:
            self._store = SimpleNamespace(root=Path("/tmp/cost-cycle-store"))

        def load_procedural_strategy_outcome_receipt_bundle(self, *,
                envelope_id: str, **_kwargs: object) -> dict[str, object]:
            return dict(backing[envelope_id])

        def run_and_persist_procedural_strategy_attempt(self, **_kwargs: object):
            raise AssertionError("preloaded fixture receipts should be reused")

        def run_and_persist_procedural_strategy_attempt_from_stored_history(
                self, **_kwargs: object):
            raise AssertionError("preloaded fixture receipts should be reused")

    specs = [{
        "search_inputs": {},
        "history_selection_inputs": {"history_records": []},
        "qualification_context": {"target_task_digest": task_digest},
        "qualification_evaluator": lambda **_kwargs: {},
        "qualification_evidence_verifier": lambda **_kwargs: {},
        "record_id": f"cost-cycle-{index}",
        "feedback_trace_evidence_ref": {"evidence_id": f"trace-{index}"},
        "execution_evidence_ref": {"evidence_id": f"execution-{index}"},
    } for index, task_digest in enumerate(task_digests)]

    result = run_cumulative_strategy_history_condition(
        protocol=protocol, condition=condition, attempt_specs=specs,
        store_factory=_Store,
        feedback_trace_evidence_verifier=_strategy_proof,
        execution_evidence_verifier=_strategy_proof,
        outcome_evidence_verifier=_strategy_proof)

    projected = result["stage_receipts"][0]["cost_observations"]
    by_dimension = {row["dimension"]: row["amount"] for row in projected}
    assert by_dimension["feedback_labels"] == 1
    assert by_dimension["pair_evaluations"] == 1
    assert by_dimension["candidate_example_evaluations"] == 1
    assert by_dimension["selection_work_units"] == 3
    assert by_dimension["history_records_scanned"] == 1
    assert by_dimension["history_permission_inventory_verifications"] == 1
    assert by_dimension["runner_duration_ns"] == 1234
    assert by_dimension["peak_memory_bytes"] == 5678
    assert by_dimension["evidence_receipt_rechecks"] == 2
    assert by_dimension["history_retrieval_ns"] == 456
    assert by_dimension["qualification_examples"] == 7

    observations = [row for stage in result["stage_receipts"]
        for row in stage["cost_observations"]]
    dimensions_by_stage = {
        stage["task_digest"]: [row["dimension"]
            for row in stage["cost_observations"]]
        for stage in result["stage_receipts"]
    }
    envelope_ids = {row["task_digest"]: row["envelope_id"]
        for row in result["stage_receipts"]}
    ledger = build_durable_learning_lifecycle_cost_ledger(
        experiment_id="cycle-cost-projector-integration-v1",
        protocol_digest=_PROTOCOL_DIGEST,
        freeze_digest=_FREEZE_DIGEST,
        stage_ids_by_condition={condition: task_digests},
        required_dimensions_by_stage=dimensions_by_stage,
        observations=observations,
        evidence_verifier=lambda observation: observation["evidence_digest"]
            == _digest(backing[envelope_ids[observation["stage_id"]]]
                ["strategy_receipt_bundle"]))
    assert ledger["conditions"][condition]["status"] == "complete"
    assert ledger["learning_established"] is False


def _observations() -> list[dict[str, object]]:
    return [
        _observation("retained", "retained-source", "feedback_records", 3, "c"),
        _observation("retained", "retained-source",
            "candidate_example_executions", 30, "d"),
        _observation("retained", "retained-qualification",
            "qualification_examples", 4, "e"),
        _observation("retained", "retained-target", "feedback_records", 2, "f"),
        _observation("retained", "retained-target",
            "candidate_example_executions", 20, "1"),
        _observation("retained", "retained-target",
            "wall_clock_runner_seconds", 20, "9"),
        _observation("retained", "retained-target",
            "wall_clock_runner_ns", 20_000_000_000, "b"),
        _observation("retained", "retained-heldout",
            "heldout_validation_examples", 20, "7"),
        _observation("no-retention", "baseline-source", "feedback_records", 3, "2"),
        _observation("no-retention", "baseline-source",
            "candidate_example_executions", 30, "3"),
        _observation("no-retention", "baseline-qualification",
            "qualification_examples", 4, "4"),
        _observation("no-retention", "baseline-target", "feedback_records", 3, "5"),
        _observation("no-retention", "baseline-target",
            "candidate_example_executions", 50, "6"),
        _observation("no-retention", "baseline-target",
            "wall_clock_runner_seconds", 30, "a"),
        _observation("no-retention", "baseline-target",
            "wall_clock_runner_ns", 30_000_000_000, "c"),
        _observation("no-retention", "baseline-heldout",
            "heldout_validation_examples", 20, "8"),
    ]


def _build(observations: list[dict[str, object]], *,
        accepted: set[str] | None = None) -> dict[str, object]:
    stages, dimensions = _plan()
    return build_durable_learning_lifecycle_cost_ledger(
        experiment_id="cumulative-cost-test-v1",
        protocol_digest=_PROTOCOL_DIGEST,
        freeze_digest=_FREEZE_DIGEST,
        stage_ids_by_condition=stages,
        required_dimensions_by_stage=dimensions,
        observations=observations,
        evidence_verifier=lambda row: row["evidence_digest"] in
            (accepted if accepted is not None else {
                item["evidence_digest"] for item in observations}),
    )


def test_lifecycle_cost_totals_keep_units_and_conditions_separate() -> None:
    ledger = _build(_observations())

    assert ledger["schema_version"] == (
        "sentientos.durable_learning_lifecycle_cost_ledger:v1")
    assert ledger["conditions"]["retained"]["status"] == "complete"
    assert ledger["conditions"]["no-retention"]["status"] == "complete"
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "feedback_records"]["total"] == 5
    assert ledger["conditions"]["no-retention"]["cost_by_dimension"][
        "feedback_records"]["total"] == 6
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "qualification_examples"]["total"] == 4
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "candidate_example_executions"]["total"] == 50
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "heldout_validation_examples"]["total"] == 20
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "wall_clock_runner_seconds"]["unit"] == "second"
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "wall_clock_runner_seconds"]["total"] == 20
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "wall_clock_runner_ns"]["unit"] == "nanosecond"
    assert ledger["conditions"]["retained"]["cost_by_dimension"][
        "wall_clock_runner_ns"]["total"] == 20_000_000_000
    assert ledger["different_units_combined"] is False
    assert ledger["learning_established"] is False
    assert ledger["authority"] is False


def test_condition_cost_comparison_preserves_dimensions_and_units() -> None:
    ledger = _build(_observations())

    comparison = compare_durable_learning_lifecycle_cost_conditions(
        ledger=ledger, treatment_condition_id="retained",
        control_condition_id="no-retention", matched_stage_pairs=[
            ["retained-source", "baseline-source"],
            ["retained-qualification", "baseline-qualification"],
            ["retained-target", "baseline-target"],
            ["retained-heldout", "baseline-heldout"]])

    assert comparison["dimension_differences"]["feedback_records"] == {
        "unit": "record", "treatment_total": 5, "control_total": 6,
        "treatment_minus_control": -1, "direction": "treatment_lower"}
    assert comparison["dimension_differences"][
        "candidate_example_executions"]["treatment_minus_control"] == -30
    assert comparison["dimension_differences"][
        "wall_clock_runner_seconds"]["unit"] == "second"
    assert comparison["paired_stage_differences"][0]["dimensions"][
        "candidate_example_executions"]["treatment_minus_control"] == 0
    assert comparison["different_units_combined"] is False
    assert comparison["external_evidence_reverified"] is False
    assert comparison["performance_compared"] is False
    assert comparison["learning_established"] is False


def test_condition_cost_comparison_rejects_incomplete_vectors() -> None:
    observations = _observations()
    observations.pop()
    ledger = _build(observations)

    with pytest.raises(ValueError,
            match="durable_learning_cost_comparison_incomplete"):
        compare_durable_learning_lifecycle_cost_conditions(
            ledger=ledger, treatment_condition_id="retained",
            control_condition_id="no-retention", matched_stage_pairs=[
                ["retained-source", "baseline-source"],
                ["retained-qualification", "baseline-qualification"],
                ["retained-target", "baseline-target"],
                ["retained-heldout", "baseline-heldout"]])


def test_condition_cost_comparison_requires_exact_ordered_stage_pairs() -> None:
    ledger = _build(_observations())

    with pytest.raises(ValueError,
            match="durable_learning_cost_comparison_stage_roster_mismatch"):
        compare_durable_learning_lifecycle_cost_conditions(
            ledger=ledger, treatment_condition_id="retained",
            control_condition_id="no-retention", matched_stage_pairs=[
                ["retained-source", "baseline-source"],
                ["retained-target", "baseline-target"],
                ["retained-qualification", "baseline-qualification"],
                ["retained-heldout", "baseline-heldout"]])


def test_strategy_search_and_history_costs_keep_distinct_units() -> None:
    dimensions = ["feedback_labels", "pair_evaluations",
        "candidate_example_evaluations", "selection_work_units",
        "source_candidate_records_scanned", "history_records_scanned",
        "history_permission_inventory_verifications",
        "evidence_receipt_rechecks"]
    observations = [
        _observation("retained", "selection", "feedback_labels", 52, "a"),
        _observation("retained", "selection", "pair_evaluations", 880, "b"),
        _observation("retained", "selection",
            "candidate_example_evaluations", 872, "c"),
        _observation("retained", "selection", "selection_work_units", 36, "d"),
        _observation("retained", "selection",
            "source_candidate_records_scanned", 24, "1"),
        _observation("retained", "selection", "history_records_scanned", 32, "e"),
        _observation("retained", "selection",
            "history_permission_inventory_verifications", 32, "f"),
        _observation("retained", "selection", "evidence_receipt_rechecks",
            64, "0"),
    ]
    ledger = build_durable_learning_lifecycle_cost_ledger(
        experiment_id="strategy-selection-cost-v1",
        protocol_digest=_PROTOCOL_DIGEST,
        freeze_digest=_FREEZE_DIGEST,
        stage_ids_by_condition={"retained": ["selection"]},
        required_dimensions_by_stage={"selection": dimensions},
        observations=observations,
        evidence_verifier=lambda _row: True)

    costs = ledger["conditions"]["retained"]["cost_by_dimension"]
    assert costs["feedback_labels"]["unit"] == "label"
    assert costs["feedback_labels"]["total"] == 52
    assert costs["pair_evaluations"]["unit"] == "evaluation"
    assert costs["candidate_example_evaluations"]["unit"] == "evaluation"
    assert costs["selection_work_units"]["unit"] == "work_unit"
    assert costs["source_candidate_records_scanned"]["unit"] == "record"
    assert costs["history_records_scanned"]["unit"] == "record"
    assert costs["history_permission_inventory_verifications"][
        "unit"] == "verification"
    assert costs["pair_evaluations"]["total"] == 880
    assert costs["candidate_example_evaluations"]["total"] == 872
    assert costs["selection_work_units"]["total"] == 36
    assert costs["history_records_scanned"]["total"] == 32
    assert costs["source_candidate_records_scanned"]["total"] == 24
    assert costs["history_permission_inventory_verifications"][
        "total"] == 32
    assert costs["evidence_receipt_rechecks"]["unit"] == "verification"
    assert costs["evidence_receipt_rechecks"]["total"] == 64
    assert ledger["different_units_combined"] is False
    assert ledger["learning_established"] is False


def test_attempt_receipts_project_to_lifecycle_cost_cells() -> None:
    bundle = _strategy_attempt_receipt_bundle()
    observations = strategy_attempt_cost_observations_from_receipt_bundle(
        condition_id="procedural",
        stage_id="generation-1-attempt",
        receipt_bundle=bundle,
        feedback_trace_evidence_verifier=_strategy_proof,
        execution_evidence_verifier=_strategy_proof,
        outcome_evidence_verifier=_strategy_proof)
    amounts = {row["dimension"]: row["amount"] for row in observations}
    assert amounts == {
        "candidate_example_evaluations": 1,
        "evidence_receipt_rechecks": 2,
        "feedback_labels": 1,
        "history_permission_inventory_verifications": 1,
        "history_retrieval_ns": 456,
        "history_records_scanned": 1,
        "pair_evaluations": 1,
        "peak_memory_bytes": 5678,
        "qualification_examples": 7,
        "runner_duration_ns": 1234,
        "selection_work_units": 3,
    }
    assert all(row["coverage"] == "complete" for row in observations)
    ledger = build_durable_learning_lifecycle_cost_ledger(
        experiment_id="attempt-cost-projection-v1",
        protocol_digest=_PROTOCOL_DIGEST, freeze_digest=_FREEZE_DIGEST,
        stage_ids_by_condition={"procedural": ["generation-1-attempt"]},
        required_dimensions_by_stage={"generation-1-attempt": list(amounts)},
        observations=observations,
        evidence_verifier=lambda row: row["evidence_digest"] ==
            observations[0]["evidence_digest"])
    assert ledger["conditions"]["procedural"]["status"] == "complete"
    assert ledger["conditions"]["procedural"]["cost_by_dimension"][
        "runner_duration_ns"]["total"] == 1234
    failed_bundle = _strategy_attempt_receipt_bundle(qualified=False)
    failed_observations = strategy_attempt_cost_observations_from_receipt_bundle(
        condition_id="procedural", stage_id="generation-1-failed-attempt",
        receipt_bundle=failed_bundle,
        feedback_trace_evidence_verifier=_strategy_proof,
        execution_evidence_verifier=_strategy_proof,
        outcome_evidence_verifier=_strategy_proof)
    failed_amounts = {row["dimension"]: row["amount"]
        for row in failed_observations}
    assert failed_amounts["qualification_examples"] == 7


def test_missing_source_cost_makes_lifecycle_total_incomplete() -> None:
    observations = [item for item in _observations()
        if not (item["condition_id"] == "retained"
            and item["stage_id"] == "retained-qualification")]
    ledger = _build(observations)
    retained = ledger["conditions"]["retained"]

    assert retained["status"] == "incomplete"
    assert retained["cost_by_dimension"]["qualification_examples"][
        "status"] == "incomplete"
    assert retained["cost_by_dimension"]["qualification_examples"][
        "total"] is None
    assert retained["missing_cells"] == [{
        "dimension": "qualification_examples",
        "stage_id": "retained-qualification",
    }]


def test_unverified_cost_receipt_is_not_added_to_total() -> None:
    observations = _observations()
    rejected = observations[0]["evidence_digest"]
    accepted = {item["evidence_digest"] for item in observations} - {rejected}
    ledger = _build(observations, accepted=accepted)
    retained = ledger["conditions"]["retained"]

    assert retained["status"] == "incomplete"
    assert retained["cost_by_dimension"]["feedback_records"]["total"] is None
    assert retained["cost_by_dimension"]["feedback_records"][
        "observed_total"] == 2
    assert retained["unverified_cells"] == [{
        "dimension": "feedback_records",
        "stage_id": "retained-source",
    }]


def test_partial_source_receipt_cannot_complete_lifecycle_total() -> None:
    observations = _observations()
    observations[0] = {**observations[0], "coverage": "partial"}
    ledger = _build(observations)
    retained = ledger["conditions"]["retained"]

    assert retained["status"] == "incomplete"
    assert retained["cost_by_dimension"]["feedback_records"]["total"] is None
    assert retained["cost_by_dimension"]["feedback_records"][
        "observed_total"] == 5
    assert retained["cost_by_dimension"]["feedback_records"][
        "partial_coverage_stage_ids"] == ["retained-source"]
    assert ledger["incomplete_cell_count"] == 1


def test_cost_ledger_digest_is_independent_of_observation_order() -> None:
    observations = _observations()

    forward = _build(observations)
    reverse = _build(list(reversed(observations)))

    assert forward["ledger_digest"] == reverse["ledger_digest"]


def test_ledger_integrity_verifier_detects_tampering_without_claiming_evidence() -> None:
    ledger = _build(_observations())

    verified = verify_durable_learning_lifecycle_cost_ledger(ledger)
    assert verified["ledger_integrity_verified"] is True
    assert verified["external_evidence_reverified"] is False
    assert verified["learning_established"] is False

    tampered = {**ledger, "conditions": dict(ledger["conditions"])}
    tampered["conditions"]["retained"] = dict(
        tampered["conditions"]["retained"])
    tampered["conditions"]["retained"]["stage_ids"] = []
    with pytest.raises(ValueError,
            match="durable_learning_cost_ledger_digest_mismatch"):
        verify_durable_learning_lifecycle_cost_ledger(tampered)


@pytest.mark.parametrize("invalid", [
    {"amount": -1},
    {"amount": True},
    {"dimension": "unknown_cost"},
    {"evidence_digest": "not-a-digest"},
    {"coverage": "unknown"},
])
def test_invalid_cost_observation_is_rejected(invalid: dict[str, object]) -> None:
    observations = _observations()
    observations[0] = {**observations[0], **invalid}

    with pytest.raises(ValueError,
            match="durable_learning_cost_ledger_observation_invalid"):
        _build(observations)


def test_duplicate_or_unplanned_cost_observations_are_rejected() -> None:
    observations = _observations()
    observations.append(dict(observations[0]))
    with pytest.raises(ValueError,
            match="durable_learning_cost_ledger_observation_invalid"):
        _build(observations)


def test_correction_costs_are_projected_from_verified_operation_counts() -> None:
    body = {
        "schema_version": (
            "sentientos.experimental_learner_procedure_archive_correction:v2"),
        "correction_projection_scans": 8,
        "correction_dependency_edges_checked": 3,
        "correction_projections_rebuilt": 2,
        "qualification_claim": False,
        "applicability_established": False,
        "persistent_write_performed": False,
    }
    receipt = {**body, "correction_digest": _digest(body)}

    observations = procedure_archive_correction_cost_observations(
        condition_id="retained", stage_id="correction",
        correction_receipt=receipt,
        evidence_verifier=lambda checked: checked == receipt)

    assert {item["dimension"]: item["amount"] for item in observations} == {
        "correction_projection_scans": 8,
        "correction_dependency_edges_checked": 3,
        "correction_projections_rebuilt": 2,
    }
    assert all(item["evidence_digest"] == receipt["correction_digest"]
        for item in observations)
    with pytest.raises(ValueError,
            match="procedure_archive_correction_cost_evidence_unverified"):
        procedure_archive_correction_cost_observations(
            condition_id="retained", stage_id="correction",
            correction_receipt=receipt, evidence_verifier=lambda _: False)


def test_unplanned_cost_stage_is_rejected() -> None:
    observations = _observations()
    observations.append(_observation("retained", "unknown-stage",
        "feedback_records", 1, "7"))
    with pytest.raises(ValueError,
            match="durable_learning_cost_ledger_observation_invalid"):
        _build(observations)


def test_heldout_cost_is_derived_from_verified_independent_score_receipt():
    task_digest = _digest("heldout-task")
    score = _heldout_score_receipt(task_digest=task_digest)
    evidence_ref = {"evidence_id": "score-evidence-1",
        "evidence_digest": _digest("score-attestation"),
        "evidence_type": "independently_scored_boolean_cycle_outcome"}
    observations = heldout_score_cost_observations_from_receipts(
        condition_id="relevant-history", stage_id="heldout-score",
        expected_task_digest=task_digest, score_receipt=score,
        score_evidence_ref=evidence_ref,
        score_evidence_verifier=_strategy_proof,
    )
    amounts = {row["dimension"]: row["amount"] for row in observations}
    evidence_digest = _digest({"score_receipt": score,
        "score_evidence_ref": evidence_ref})
    assert amounts == {"heldout_validation_examples": 2}
    assert all(row["evidence_digest"] == evidence_digest
        and row["stage_id"] == "heldout-score" for row in observations)
    ledger = build_durable_learning_lifecycle_cost_ledger(
        experiment_id="heldout-score-cost-v1",
        protocol_digest=_PROTOCOL_DIGEST, freeze_digest=_FREEZE_DIGEST,
        stage_ids_by_condition={"relevant-history": ["heldout-score"]},
        required_dimensions_by_stage={"heldout-score": list(amounts)},
        observations=observations,
        evidence_verifier=lambda row: row["evidence_digest"] ==
            evidence_digest)
    assert ledger["conditions"]["relevant-history"][
        "cost_by_dimension"]["heldout_validation_examples"]["total"] == 2
    assert ledger["learning_established"] is False


def test_heldout_cost_rejects_changed_score_and_task_bindings():
    task_digest = _digest("heldout-task")
    score = _heldout_score_receipt(task_digest=task_digest)
    evidence_ref = {"evidence_id": "score-evidence-1",
        "evidence_digest": _digest("score-attestation"),
        "evidence_type": "independently_scored_boolean_cycle_outcome"}
    arguments = {"condition_id": "relevant-history",
        "stage_id": "heldout-score", "expected_task_digest": task_digest,
        "score_receipt": score, "score_evidence_ref": evidence_ref,
        "score_evidence_verifier": _strategy_proof}

    changed_score = {**score, "response_digest": _digest("changed-response")}
    with pytest.raises(ValueError,
            match="heldout_score_receipt_digest_mismatch"):
        heldout_score_cost_observations_from_receipts(
            **{**arguments, "score_receipt": changed_score})
    with pytest.raises(ValueError,
            match="heldout_score_task_binding_mismatch"):
        heldout_score_cost_observations_from_receipts(
            **{**arguments, "expected_task_digest": _digest("other-task")})
