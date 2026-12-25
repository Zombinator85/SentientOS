from __future__ import annotations

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools.score_boolean_procedure_cycle_independent import (
    BooleanProcedureScoreError,
    boolean_procedure_task_digest,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    release_boolean_procedure_scoring_probes,
    score_boolean_procedure_cycle_task,
    verify_boolean_procedure_score_attestation,
)

pytestmark = pytest.mark.no_legacy_skip


def _task() -> dict:
    return {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "integer-boundary-task-v1",
        "task_family_id": "integer-boolean-composition-v1",
        "input_type": "integer",
        "program": [
            {"op": "integer_greater_than", "value": 3},
            {"op": "boolean_not"},
        ],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition", "input": 1},
            {"probe_id": "a2", "role": "acquisition", "input": 5},
            {"probe_id": "q1", "role": "qualification", "input": 3},
            {"probe_id": "q2", "role": "qualification", "input": 4},
            {"probe_id": "h1", "role": "heldout", "input": -2},
            {"probe_id": "h2", "role": "heldout", "input": 99},
            {"probe_id": "h3", "role": "heldout", "input": 0},
            {"probe_id": "h4", "role": "heldout", "input": 2},
        ],
    }


def test_releases_source_labels_and_scores_qualification_and_holdout_only():
    task = _task()
    task_digest = boolean_procedure_task_digest(task=task)
    release = release_boolean_procedure_acquisition_examples(task=task)
    assert [row["probe_id"] for row in release["examples"]] == ["a1", "a2"]
    assert [row["expected_output"] for row in release["examples"]] == [
        True, False]
    assert release["qualification_answers_released"] is False
    assert release["heldout_answers_released"] is False

    scoring_probes = release_boolean_procedure_scoring_probes(task=task)
    assert [row["probe_id"] for row in scoring_probes["probes"]] == [
        "q1", "q2", "h1", "h2", "h3", "h4"]
    assert all(set(row) == {"probe_id", "role", "input"}
        for row in scoring_probes["probes"])
    assert scoring_probes["answer_values_released"] is False

    response = {
        "schema_version": "sentientos.boolean_procedure_cycle_response:v1",
        "task_digest": task_digest,
        "predictions": [
            {"probe_id": "q1", "status": "answered", "value": True},
            {"probe_id": "q2", "status": "answered", "value": False},
            {"probe_id": "h1", "status": "answered", "value": True},
            {"probe_id": "h2", "status": "answered", "value": True},
            {"probe_id": "h3", "status": "abstained"},
            # Python bool typing is strict: 0 cannot pass as False.
            {"probe_id": "h4", "status": "answered", "value": 0},
        ],
    }
    score = score_boolean_procedure_cycle_task(task=task, response=response)
    assert score["outcomes_by_role"] == {
        "qualification": {"correct": 2, "wrong": 0,
            "abstained": 0, "invalid": 0},
        "heldout": {"correct": 1, "wrong": 1,
            "abstained": 1, "invalid": 1},
    }
    assert score["answer_values_recorded"] is False
    assert score["answer_values_revealed"] is False
    assert score["reference_answers_evaluated"] is True
    assert "expected_output" not in str(score)
    assert "program" not in score


@pytest.mark.parametrize(("input_type", "program", "source_input",
        "qualification_input", "heldout_input", "expected_heldout"), [
    ("text", [{"op": "text_contains_literal", "value": "xy"}],
        "zz", "xxy", "xy", True),
    ("text", [{"op": "text_starts_with_literal", "value": "pre"}],
        "pre-source", "prefix", "xpre", False),
    ("text", [{"op": "text_ends_with_literal", "value": "end"}],
        "source-end", "prefix-end", "end-x", False),
    ("text", [{"op": "text_length_parity", "parity": 1}],
        "even", "odd", "abc", True),
    ("sequence_text", [{"op": "sequence_contains_literal",
        "value": "needle"}], ["hay"], ["needle"], ["hay", "needle"], True),
    ("sequence_text", [{"op": "sequence_first_contains_literal",
        "value": "x"}], ["tail"], ["x-ray", "tail"], ["xyz"], True),
    ("sequence_text", [{"op": "sequence_last_contains_literal",
        "value": "x"}], ["x"], ["tail", "abc"], [], False),
    ("sequence_text", [{"op": "sequence_length_parity", "parity": 1}],
        ["source"], ["one", "two"], ["a", "b", "c"], True),
    ("integer", [{"op": "integer_equals", "value": 5}],
        4, 5, -5, False),
    ("integer", [{"op": "integer_greater_than", "value": 5}],
        0, 6, 5, False),
    ("integer", [{"op": "integer_multiple_of", "divisor": 3}],
        1, -6, 9, True),
    ("integer", [{"op": "integer_in_closed_range", "minimum": -2,
        "maximum": 2}], -3, 2, 1, True),
])
def test_reference_scorer_supports_each_input_type_and_operator_family(
        input_type: str, program: list[dict], source_input: object,
        qualification_input: object, heldout_input: object,
        expected_heldout: bool):
    task = _task()
    task["task_id"] = "family-task-v1"
    task["input_type"] = input_type
    task["program"] = program
    task["probe_rows"] = [
        {"probe_id": "a1", "role": "acquisition", "input": source_input},
        {"probe_id": "q1", "role": "qualification",
            "input": qualification_input},
        {"probe_id": "h1", "role": "heldout", "input": heldout_input},
    ]
    response = {
        "schema_version": "sentientos.boolean_procedure_cycle_response:v1",
        "task_digest": boolean_procedure_task_digest(task=task),
        "predictions": [
            {"probe_id": "q1", "status": "abstained"},
            {"probe_id": "h1", "status": "answered",
                "value": expected_heldout},
        ],
    }
    score = score_boolean_procedure_cycle_task(task=task, response=response)
    assert score["outcomes_by_role"]["heldout"]["correct"] == 1


def test_task_commitment_and_exact_boolean_types_fail_closed():
    task = _task()
    task["custody_nonce"] = "c" * 64
    task_digest = boolean_procedure_task_digest(task=task)
    task["program"][0]["value"] = 4
    response = {"schema_version":
            "sentientos.boolean_procedure_cycle_response:v1",
        "task_digest": task_digest, "predictions": []}
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_response_invalid"):
        score_boolean_procedure_cycle_task(task=task, response=response)

    malformed = _task()
    malformed["program"] = [{"op": "integer_multiple_of", "divisor": True}]
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_operation_invalid"):
        boolean_procedure_task_digest(task=malformed)


def test_missing_predictions_are_invalid_and_answer_values_stay_private():
    task = _task()
    response = {"schema_version":
            "sentientos.boolean_procedure_cycle_response:v1",
        "task_digest": boolean_procedure_task_digest(task=task),
        "predictions": []}
    score = score_boolean_procedure_cycle_task(task=task, response=response)
    assert score["outcomes_by_role"]["qualification"]["invalid"] == 2
    assert score["outcomes_by_role"]["heldout"]["invalid"] == 4
    assert all(set(row) == {"probe_commitment", "role", "outcome"}
        for row in score["probe_outcomes"])


def test_duplicate_probe_inputs_and_malformed_types_are_rejected():
    task = _task()
    task["probe_rows"][-1]["input"] = task["probe_rows"][0]["input"]
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_probe_overlap_invalid"):
        boolean_procedure_task_digest(task=task)

    task = _task()
    task["input_type"] = []
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_task_invalid"):
        boolean_procedure_task_digest(task=task)

    task = _task()
    task["probe_rows"][0]["role"] = []
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_probe_row_invalid"):
        boolean_procedure_task_digest(task=task)


def test_score_attestation_binds_protocol_software_response_and_score():
    task = _task()
    response = {"schema_version":
            "sentientos.boolean_procedure_cycle_response:v1",
        "task_digest": boolean_procedure_task_digest(task=task),
        "predictions": [
            {"probe_id": "q1", "status": "answered", "value": True},
            {"probe_id": "q2", "status": "answered", "value": False},
            {"probe_id": "h1", "status": "answered", "value": True},
            {"probe_id": "h2", "status": "answered", "value": False},
            {"probe_id": "h3", "status": "abstained"},
            {"probe_id": "h4", "status": "invalid"},
        ]}
    score = score_boolean_procedure_cycle_task(task=task, response=response)
    signer = Ed25519PrivateKey.generate()
    public_key = signer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol_digest = "sha256:" + "c" * 64
    software_digest = "sha256:" + "d" * 64
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="fixture-scorer-v1", score=score, signer=signer.sign)

    assert verify_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="fixture-scorer-v1", public_key=public_key,
        score=score, attestation=attestation) is True
    assert verify_boolean_procedure_score_attestation(
        protocol_digest="sha256:" + "e" * 64,
        scorer_software_digest=software_digest,
        signing_key_id="fixture-scorer-v1", public_key=public_key,
        score=score, attestation=attestation) is False
    assert verify_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="fixture-scorer-v1", public_key=public_key,
        score={**score, "response_digest": "sha256:" + "f" * 64},
        attestation=attestation) is False
