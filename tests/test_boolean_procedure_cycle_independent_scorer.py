from __future__ import annotations

import pytest
import tools.score_boolean_procedure_cycle_independent as cycle_scorer
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    execute_experimental_procedure,
)

from tools.score_boolean_procedure_cycle_independent import (
    BooleanProcedureScoreError,
    CYCLE_CONDITIONS,
    PROGRAM_RESPONSE_SCHEMA,
    audit_boolean_procedure_cycle_roster,
    audit_text_length_modulo_minimum_depth,
    boolean_procedure_task_digest,
    close_boolean_procedure_cycle_generation,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    release_boolean_procedure_scoring_probes,
    score_boolean_procedure_cycle_task,
    score_boolean_procedure_cycle_program,
    score_boolean_procedure_cycle_qualification,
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


def _sequence_task(program: list[dict], *, source_digests: list[str] | None = None
        ) -> dict:
    source_digests = source_digests or ["sha256:" + "c" * 64]
    return {
        "schema_version": cycle_scorer.TASK_SCHEMA_V2,
        "task_id": "sequence-qualified-task-v2",
        "task_family_id": "sequence-text-composition-v2",
        "input_type": "sequence_text",
        "program": program,
        "source_procedure_archive_digest": "sha256:" + "d" * 64,
        "source_skill_digests": source_digests,
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition", "input": ["aa"]},
            {"probe_id": "q1", "role": "qualification", "input": ["bb"]},
            {"probe_id": "h1", "role": "heldout", "input": ["cc"]},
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


def test_sequence_map_candidate_is_bound_and_independently_executed():
    source_digest = "sha256:" + "c" * 64
    text_program = [{"op": "text_prefix", "value": "x"}]
    mapped = {
        "op": "sequence_map_text",
        "source_skill_id": "qualified-prefix-v1",
        "source_skill_digest": source_digest,
        "source_program_digest": cycle_scorer._digest(text_program),
        "program": text_program,
    }
    task = _sequence_task([mapped,
        {"op": "sequence_contains_literal", "value": "xbb"}],
        source_digests=[source_digest])
    task_digest = boolean_procedure_task_digest(task=task)
    response = {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest,
        "status": "candidate",
        "candidate_program": [mapped,
            {"op": "sequence_contains_literal", "value": "xbb"}],
    }
    score = score_boolean_procedure_cycle_program(task=task, response=response)
    assert score["candidate_qualified"] is True
    assert score["outcomes_by_role"]["heldout"]["correct"] == 1
    assert score["answer_values_revealed"] is False


@pytest.mark.parametrize("operation", [
    {"op": "sequence_join_whitespace"},
    {"op": "sequence_reverse"},
    {"op": "sequence_rotate_left", "amount": 1},
])
def test_sequence_transform_reference_operations(operation: dict):
    terminal = ({"op": "text_ends_with_literal", "value": "b a"}
        if operation["op"] == "sequence_join_whitespace" else
        {"op": "sequence_contains_literal", "value": "b"})
    task = _sequence_task([operation, terminal])
    response = {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": boolean_procedure_task_digest(task=task),
        "status": "candidate",
        "candidate_program": [operation, terminal],
    }
    score = score_boolean_procedure_cycle_program(task=task, response=response)
    assert score["candidate_qualified"] is True


def test_sequence_map_source_must_be_bound_to_v2_archive_allowlist():
    source_digest = "sha256:" + "c" * 64
    text_program = [{"op": "text_suffix", "value": "!"}]
    mapped = {
        "op": "sequence_map_text",
        "source_skill_id": "qualified-suffix-v1",
        "source_skill_digest": source_digest,
        "source_program_digest": cycle_scorer._digest(text_program),
        "program": text_program,
    }
    with pytest.raises(BooleanProcedureScoreError,
            match="operation_source_unbound"):
        boolean_procedure_task_digest(task=_sequence_task([mapped],
            source_digests=["sha256:" + "e" * 64]))
    task = _sequence_task([mapped], source_digests=[source_digest])
    task["schema_version"] = cycle_scorer.TASK_SCHEMA
    task.pop("source_procedure_archive_digest")
    task.pop("source_skill_digests")
    with pytest.raises(BooleanProcedureScoreError,
            match="operation_source_unbound"):
        boolean_procedure_task_digest(task=task)


def test_sequence_map_candidate_cannot_import_unlisted_source_skill():
    source_digest = "sha256:" + "c" * 64
    other_digest = "sha256:" + "e" * 64
    text_program = [{"op": "text_suffix", "value": "!"}]
    mapped = {
        "op": "sequence_map_text",
        "source_skill_id": "qualified-suffix-v1",
        "source_skill_digest": source_digest,
        "source_program_digest": cycle_scorer._digest(text_program),
        "program": text_program,
    }
    task = _sequence_task([
        {"op": "sequence_contains_literal", "value": "!"}],
        source_digests=[other_digest])
    response = {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": boolean_procedure_task_digest(task=task),
        "status": "candidate",
        "candidate_program": [mapped,
            {"op": "sequence_contains_literal", "value": "!"}],
    }
    score = score_boolean_procedure_cycle_program(task=task, response=response)
    assert score["candidate_qualified"] is False
    assert score["outcomes_by_role"]["acquisition"]["invalid"] == 1


def test_sequence_roster_depth_counts_embedded_map_operations():
    source_one = [{"op": "text_reverse"}]
    source_two = [{"op": "text_prefix", "value": "m"},
        {"op": "text_suffix", "value": "n"}]
    first_digest = "sha256:" + "c" * 64
    second_digest = "sha256:" + "d" * 64
    tasks = [
        {"schema_version": cycle_scorer.TASK_SCHEMA_V2,
            "task_id": "recursive-depth-g0", "task_family_id": "sequence-depth-family",
            "input_type": "sequence_text",
            "program": [{"op": "sequence_join_whitespace"},
                {"op": "text_contains_literal", "value": "g0"}],
            "source_procedure_archive_digest": "sha256:" + "e" * 64,
            "source_skill_digests": [],
            "recurrence_context_id": "ctx_" + "a" * 64},
        {"schema_version": cycle_scorer.TASK_SCHEMA_V2,
            "task_id": "recursive-depth-g1", "task_family_id": "sequence-depth-family",
            "input_type": "sequence_text",
            "program": [{"op": "sequence_map_text",
                "source_skill_id": "source-reverse",
                "source_skill_digest": first_digest,
                "source_program_digest": cycle_scorer._digest(source_one),
                "program": source_one},
                {"op": "sequence_contains_literal", "value": "1g"}],
            "source_procedure_archive_digest": "sha256:" + "e" * 64,
            "source_skill_digests": [first_digest],
            "recurrence_context_id": "ctx_" + "b" * 64},
        {"schema_version": cycle_scorer.TASK_SCHEMA_V2,
            "task_id": "recursive-depth-g2", "task_family_id": "sequence-depth-family",
            "input_type": "sequence_text",
            "program": [{"op": "sequence_map_text",
                "source_skill_id": "source-prefix-suffix",
                "source_skill_digest": second_digest,
                "source_program_digest": cycle_scorer._digest(source_two),
                "program": source_two},
                {"op": "sequence_contains_literal", "value": "m"}],
            "source_procedure_archive_digest": "sha256:" + "e" * 64,
            "source_skill_digests": [second_digest],
            "recurrence_context_id": "ctx_" + "c" * 64},
    ]
    for index, task in enumerate(tasks):
        task["recurrence_context_status"] = "stable"
        task["custody_nonce"] = "f" * 64
        task["probe_rows"] = [
            {"probe_id": f"a{index}", "role": "acquisition", "input": [f"g{index}"]},
            {"probe_id": f"q{index}", "role": "qualification", "input": [f"q{index}"]},
            {"probe_id": f"h{index}", "role": "heldout", "input": [f"h{index}"]},
        ]
    cohort = {"schema_version": cycle_scorer.ROSTER_SCHEMA,
        "cohort_id": "recursive-depth-cohort",
        "cycle_design_digest": "sha256:" + "9" * 64,
        "target_tasks_per_generation": 1,
        "conditions": list(CYCLE_CONDITIONS),
        "generations": [
            {"generation_index": index, "generation_id": f"g{index}",
                "tasks_by_condition": {condition: [task]
                    for condition in CYCLE_CONDITIONS}}
            for index, task in enumerate(tasks)]}
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    assert [row["minimum_program_depth"] for row in audit[
        "generation_rows"]] == [2, 3, 4]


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
    ("text", [{"op": "text_length_modulo", "modulus": 3,
        "residue": 1}], "four", "abcde", "abcd", True),
    ("text", [{"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "needle"}],
        "eldeen", "nope", "xeldeeny", True),
    ("text", [{"op": "text_prefix", "value": "tag:"},
        {"op": "text_contains_literal", "value": "tag:"}],
        "source", "qualification", "heldout", True),
    ("text", [{"op": "text_replace_literal", "target": "old",
        "replacement": "new"}, {"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "wen"}],
        "old", "other", "old again", True),
    ("text", [{"op": "text_replace_after_token",
        "preceding_token": "src", "target_token": "old",
        "replacement": "new"}, {"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "wen"}],
        "src old", "src other", "src old tail", True),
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
    ("integer", [
        {"op": "integer_affine", "multiplier": 2, "offset": 1},
        {"op": "integer_affine", "multiplier": 3, "offset": 2},
        {"op": "integer_greater_than", "value": 10}],
        0, 2, 3, True),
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
    runtime_procedure = build_experimental_procedure(
        skill_id="independent-scorer-runtime-parity",
        task_family_id="scorer-runtime-parity-fixture",
        input_type=input_type, output_type="boolean", program=program,
        source_bindings=[{"source_id": "fixture-source",
            "source_digest": "sha256:" + "c" * 64}],
        recurrence_context_id="ctx_" + "d" * 64)
    assert execute_experimental_procedure(runtime_procedure,
        heldout_input) is expected_heldout


def test_text_modulo_depth_certificate_checks_only_shorter_visible_candidates():
    task = _task()
    task.update(task_id="modulo-depth-task-v1", task_family_id="text-modulo-v1",
        input_type="text", program=[
            {"op": "text_replace_literal", "target": "a",
                "replacement": "bb"},
            {"op": "text_length_modulo", "modulus": 3, "residue": 2}],
        probe_rows=[
            {"probe_id": "a1", "role": "acquisition", "input": "a"},
            {"probe_id": "a2", "role": "acquisition", "input": "x"},
            {"probe_id": "q1", "role": "qualification", "input": "za"},
            {"probe_id": "q2", "role": "qualification", "input": "zz"},
            {"probe_id": "h1", "role": "heldout", "input": "private"}])

    certificate = audit_text_length_modulo_minimum_depth(task=task,
        literal_vocabulary=("a", "z", "bb", "x"))
    assert certificate["minimum_depth_verified"] is True
    assert certificate["minimum_candidate_depth"] == 2
    assert certificate["heldout_answers_accessed"] is False
    assert certificate["answer_values_recorded"] is False


def test_independent_scorer_rejects_ambiguous_modulo_parameters():
    for operation in (
            {"op": "text_length_modulo", "modulus": True, "residue": 0},
            {"op": "text_length_modulo", "modulus": 1, "residue": 0},
            {"op": "text_length_modulo", "modulus": 3, "residue": 3},
            {"op": "text_length_modulo", "modulus": 17, "residue": 0},
            {"op": "text_length_modulo", "modulus": 3, "residue": False},
    ):
        task = _task()
        task.update(task_id="invalid-modulo-task-v1",
            task_family_id="text-modulo-v1", input_type="text",
            program=[operation], probe_rows=[
                {"probe_id": "a1", "role": "acquisition", "input": "a"},
                {"probe_id": "q1", "role": "qualification", "input": "b"},
                {"probe_id": "h1", "role": "heldout", "input": "c"}])
        with pytest.raises(BooleanProcedureScoreError,
                match="boolean_cycle_operation_invalid"):
            boolean_procedure_task_digest(task=task)


def test_text_modulo_depth_certificate_fails_closed_at_candidate_bound():
    task = _task()
    task.update(task_id="modulo-bound-task-v1", task_family_id="text-modulo-v1",
        input_type="text", program=[
            {"op": "text_replace_literal", "target": "a",
                "replacement": "bb"},
            {"op": "text_length_modulo", "modulus": 3, "residue": 2}],
        probe_rows=[
            {"probe_id": "a1", "role": "acquisition", "input": "a"},
            {"probe_id": "a2", "role": "acquisition", "input": "x"},
            {"probe_id": "q1", "role": "qualification", "input": "za"},
            {"probe_id": "h1", "role": "heldout", "input": "private"}])

    certificate = audit_text_length_modulo_minimum_depth(task=task,
        literal_vocabulary=("a", "z", "bb", "x"), max_candidates=2)
    assert certificate["search_status"] == "candidate_count_bound_exceeded"
    assert certificate["minimum_depth_verified"] is False


def test_text_modulo_witness_vectors_differ_from_preserved_text_families():
    marker = "sentientos-family-witness"
    witness_inputs = tuple(value for length in range(25)
        for value in ({"x" * length, marker + "x" * length}))
    prior_programs = [
        [{"op": "text_contains_literal", "value": marker}],
        [{"op": "text_starts_with_literal", "value": marker}],
        [{"op": "text_ends_with_literal", "value": marker}],
        [{"op": "text_length_parity", "parity": 0}],
        [{"op": "text_length_parity", "parity": 1}],
    ]
    prior_vectors = {tuple(cycle_scorer._reference_answer(
        {"program": program}, value) for value in witness_inputs)
        for program in prior_programs}

    for modulus in (3, 4, 5):
        for residue in range(modulus):
            program = [{"op": "text_length_modulo", "modulus": modulus,
                "residue": residue}]
            vector = tuple(cycle_scorer._reference_answer(
                {"program": program}, value) for value in witness_inputs)
            assert vector not in prior_vectors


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
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_score_invalid"):
        create_boolean_procedure_score_attestation(
            protocol_digest=protocol_digest,
            scorer_software_digest=software_digest,
            signing_key_id="fixture-scorer-v1",
            score={**score, "hidden_program": task["program"]},
            signer=signer.sign)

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


def test_program_score_independently_qualifies_candidate_and_keeps_holdout_separate():
    task = _task()
    response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": boolean_procedure_task_digest(task=task),
        "status": "candidate", "candidate_program": task["program"]}
    score = score_boolean_procedure_cycle_program(task=task,
        response=response)
    assert score["candidate_qualified"] is True
    assert score["candidate_program_digest"] is not None
    assert score["outcomes_by_role"] == {
        role: {"correct": count, "wrong": 0, "abstained": 0,
            "invalid": 0}
        for role, count in (("acquisition", 2), ("qualification", 2),
            ("heldout", 4))}
    assert score["heldout_accuracy_numerator"] == 4
    assert score["heldout_accuracy_denominator"] == 4
    assert "candidate_program" not in score
    assert repr(task["program"]) not in str(score)
    assert "expected_output" not in str(score)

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


def test_program_score_separates_wrong_invalid_and_abstained_candidates():
    task = _task()
    digest = boolean_procedure_task_digest(task=task)
    wrong = score_boolean_procedure_cycle_program(task=task, response={
        "schema_version": PROGRAM_RESPONSE_SCHEMA, "task_digest": digest,
        "status": "candidate", "candidate_program": [
            {"op": "integer_greater_than", "value": 3}]})
    assert wrong["candidate_qualified"] is False
    assert wrong["outcomes_by_role"]["acquisition"]["wrong"] == 2

    invalid = score_boolean_procedure_cycle_program(task=task, response={
        "schema_version": PROGRAM_RESPONSE_SCHEMA, "task_digest": digest,
        "status": "candidate", "candidate_program": [{"op": "unknown"}]})
    assert invalid["candidate_qualified"] is False
    assert invalid["candidate_program_digest"] is None
    assert invalid["outcomes_by_role"]["heldout"]["invalid"] == 4

    abstained = score_boolean_procedure_cycle_program(task=task, response={
        "schema_version": PROGRAM_RESPONSE_SCHEMA, "task_digest": digest,
        "status": "abstained", "candidate_program": None})
    assert abstained["candidate_qualified"] is False
    assert abstained["outcomes_by_role"]["heldout"]["abstained"] == 4

    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_program_response_invalid"):
        score_boolean_procedure_cycle_program(task=task, response={
            "schema_version": PROGRAM_RESPONSE_SCHEMA, "task_digest": digest,
            "status": [], "candidate_program": None})


def test_qualification_feedback_never_evaluates_or_returns_heldout(
        monkeypatch: pytest.MonkeyPatch):
    task = _task()
    digest = boolean_procedure_task_digest(task=task)
    response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": digest, "status": "candidate",
        "candidate_program": task["program"]}
    reference_answer = cycle_scorer._reference_answer
    heldout_inputs = {-2, 99, 0, 2}

    def guarded_reference(task_value, value):
        if value in heldout_inputs:
            raise AssertionError("heldout_reference_was_evaluated")
        return reference_answer(task_value, value)

    monkeypatch.setattr(cycle_scorer, "_reference_answer",
        guarded_reference)
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    assert score["candidate_qualified"] is True
    assert score["outcomes_by_role"]["qualification"]["correct"] == 2
    assert score["heldout_evaluated"] is False
    assert score["heldout_answers_accessed"] is False
    assert "heldout" not in score["outcomes_by_role"]
    assert "heldout_accuracy_numerator" not in score


def test_qualification_feedback_can_be_attested_without_heldout_fields():
    task = _task()
    response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": boolean_procedure_task_digest(task=task),
        "status": "candidate", "candidate_program": task["program"]}
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    signer = Ed25519PrivateKey.generate()
    public_key = signer.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol_digest = "sha256:" + "1" * 64
    software_digest = "sha256:" + "2" * 64
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="qualification-scorer-v1", score=score,
        signer=signer.sign)
    assert verify_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="qualification-scorer-v1", public_key=public_key,
        score=score, attestation=attestation) is True
    assert verify_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=software_digest,
        signing_key_id="qualification-scorer-v1", public_key=public_key,
        score={**score, "candidate_qualified": False},
        attestation=attestation) is False


def _cycle_task(generation: int, depth: int) -> dict:
    task = _task()
    task["task_id"] = f"cycle-task-g{generation}"
    task["task_family_id"] = "typed-text-boolean-composition-v1"
    task["input_type"] = "text"
    task["custody_nonce"] = f"{generation + 1:064x}"
    task["recurrence_context_id"] = "ctx_" + f"{generation + 1:064x}"
    if depth == 1:
        marker = f"needle-g{generation}"
        task["program"] = [
            {"op": "text_contains_literal", "value": marker}]
        inputs = (f"source {marker}",
            f"source-without-mark-g{generation}", f"q {marker}",
            f"h{generation}-absent", marker)
    elif depth == 2:
        marker = f"M{generation}x"
        task["program"] = [
            {"op": "text_reverse"},
            {"op": "text_contains_literal", "value": marker}]
        reversed_marker = marker[::-1]
        inputs = (f"source {reversed_marker}", f"source {marker}",
            f"q {reversed_marker}", f"h{generation}-absent",
            f"prefix_{reversed_marker}_suffix")
    elif depth == 3:
        preceding = f"src{generation}"
        target = f"old{generation}"
        replacement = f"new{generation}"
        task["program"] = [
            {"op": "text_replace_after_token",
                "preceding_token": preceding, "target_token": target,
                "replacement": replacement},
            {"op": "text_reverse"},
            {"op": "text_contains_literal", "value": replacement[::-1]}]
        inputs = (f"{preceding} {target}", f"{preceding} other",
            f"q {preceding} {target} x", f"h{generation}-absent",
            f"{preceding} {target} tail")
    else:
        raise ValueError("fixture_cycle_depth_invalid")
    task["probe_rows"] = [
        {"probe_id": f"a{generation}x", "role": "acquisition",
            "input": inputs[0]},
        {"probe_id": f"a{generation}y", "role": "acquisition",
            "input": inputs[1]},
        {"probe_id": f"q{generation}x", "role": "qualification",
            "input": inputs[2]},
        {"probe_id": f"h{generation}x", "role": "heldout",
            "input": inputs[3]},
        {"probe_id": f"h{generation}y", "role": "heldout",
            "input": inputs[4]},
    ]
    return task


def _cohort(depths: tuple[int, int, int] = (1, 2, 3)) -> dict:
    conditions = list(CYCLE_CONDITIONS)
    generations = []
    for index, depth in enumerate(depths):
        task = _cycle_task(index, depth)
        generations.append({
            "generation_index": index,
            "generation_id": f"generation-{index}",
            "tasks_by_condition": {
                condition: [task] for condition in conditions},
        })
    return {
        "schema_version": "sentientos.boolean_procedure_cycle_roster:v2",
        "cohort_id": "fixture-cycle-cohort-v1",
        "cycle_design_digest": "sha256:" + "9" * 64,
        "target_tasks_per_generation": 1,
        "conditions": conditions,
        "generations": generations,
    }


def test_roster_audit_requires_matched_conditions_novel_inputs_and_increasing_depth():
    cohort = _cohort()
    audit = audit_boolean_procedure_cycle_roster(cohort=cohort)
    assert audit["matched_task_rosters_verified"] is True
    assert audit["cycle_design_digest"] == "sha256:" + "9" * 64
    assert "protocol_digest" not in audit
    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 3
    assert audit["cross_task_input_overlap_count"] == 0
    assert audit["cross_generation_program_reuse_count"] == 0
    assert audit["reference_answers_evaluated"] is False
    assert "integer_equals" not in str(audit)
    assert "probe_rows" not in str(audit)


def _accepted_generation_responses(cohort: dict, generation_index: int
        ) -> dict:
    result = {}
    generation = cohort["generations"][generation_index]
    for condition in cohort["conditions"]:
        result[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            result[condition][task_digest] = {
                "schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest,
                "status": "candidate",
                "candidate_program": task["program"],
            }
    return result


def test_generation_close_requires_all_qualification_before_heldout_scoring(
        monkeypatch):
    cohort = _cohort()
    responses = _accepted_generation_responses(cohort, 0)
    original_final_scorer = cycle_scorer.score_boolean_procedure_cycle_program
    final_calls = []

    def counted_final_scorer(**kwargs):
        final_calls.append(kwargs["task"])
        return original_final_scorer(**kwargs)

    monkeypatch.setattr(cycle_scorer,
        "score_boolean_procedure_cycle_program", counted_final_scorer)
    closed = close_boolean_procedure_cycle_generation(cohort=cohort,
        generation_index=0, accepted_responses=responses)
    assert len(final_calls) == len(cohort["conditions"])
    assert closed["all_candidates_qualified_before_heldout_scoring"] is True
    assert closed["heldout_scoring_complete"] is True
    assert closed["condition_task_counts"] == {
        condition: 1 for condition in cohort["conditions"]}
    assert all(row["heldout_accuracy_numerator"]
        == row["heldout_accuracy_denominator"]
        for rows in closed["condition_scores"].values() for row in rows)
    assert closed["answer_values_recorded"] is False
    assert closed["answer_values_revealed"] is False
    semantic = {key: value for key, value in closed.items()
        if key != "close_digest"}
    assert closed["close_digest"] == cycle_scorer._digest(semantic)


def test_generation_close_never_opens_heldout_if_any_candidate_fails(
        monkeypatch):
    cohort = _cohort()
    responses = _accepted_generation_responses(cohort, 0)
    condition = cohort["conditions"][-1]
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    task_digest = boolean_procedure_task_digest(task=task)
    responses[condition][task_digest]["candidate_program"] = [
        {"op": "text_contains_literal", "value": "not-in-this-roster"}]
    final_calls = []
    monkeypatch.setattr(cycle_scorer,
        "score_boolean_procedure_cycle_program",
        lambda **kwargs: final_calls.append(kwargs) or {})
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_generation_qualification_incomplete"):
        close_boolean_procedure_cycle_generation(cohort=cohort,
            generation_index=0, accepted_responses=responses)
    assert final_calls == []


def test_roster_audit_rejects_control_roster_mismatch_overlap_and_depth_regression():
    mismatched = _cohort()
    mismatched["generations"][1]["tasks_by_condition"][
        "library-cumulative-history"] = [
        _cycle_task(1, 2) | {"task_id": "different-task"}]
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_condition_rosters_mismatch"):
        audit_boolean_procedure_cycle_roster(cohort=mismatched)

    missing_arm = _cohort()
    missing_arm["conditions"].pop()
    missing_arm["generations"][0]["tasks_by_condition"].pop(
        "ordinary-exposure")
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_invalid"):
        audit_boolean_procedure_cycle_roster(cohort=missing_arm)

    overlapping = _cohort()
    overlapping_task = _cycle_task(1, 2)
    overlapping_task["probe_rows"][0]["input"] = "source needle-g0"
    overlapping["generations"][1]["tasks_by_condition"] = {
        condition: [overlapping_task]
        for condition in overlapping["conditions"]}
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_cross_task_input_overlap"):
        audit_boolean_procedure_cycle_roster(cohort=overlapping)

    regressed = _cohort((1, 1, 2))
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_difficulty_not_increasing"):
        audit_boolean_procedure_cycle_roster(cohort=regressed)

    reused_context = _cohort()
    prior_context = reused_context["generations"][0][
        "tasks_by_condition"]["no-library-cumulative-history"][0][
            "recurrence_context_id"]
    for condition in reused_context["conditions"]:
        reused_context["generations"][1]["tasks_by_condition"][condition][0][
            "recurrence_context_id"] = prior_context
    with pytest.raises(BooleanProcedureScoreError,
            match="boolean_cycle_roster_context_reused"):
        audit_boolean_procedure_cycle_roster(cohort=reused_context)
