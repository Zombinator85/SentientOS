from __future__ import annotations

import pytest

from sentientos.durable_learning_cost_ledger import (
    build_durable_learning_lifecycle_cost_ledger,
    verify_durable_learning_lifecycle_cost_ledger,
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
            "candidate_example_executions", "wall_clock_runner_seconds"],
        "retained-heldout": ["heldout_validation_examples"],
        "baseline-source": ["feedback_records",
            "candidate_example_executions"],
        "baseline-qualification": ["qualification_examples"],
        "baseline-target": ["feedback_records",
            "candidate_example_executions", "wall_clock_runner_seconds"],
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
    assert ledger["different_units_combined"] is False
    assert ledger["learning_established"] is False
    assert ledger["authority"] is False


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

    observations = _observations()
    observations.append(_observation("retained", "unknown-stage",
        "feedback_records", 1, "7"))
    with pytest.raises(ValueError,
            match="durable_learning_cost_ledger_observation_invalid"):
        _build(observations)
