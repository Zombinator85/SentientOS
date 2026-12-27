from __future__ import annotations

import pytest

pytestmark = pytest.mark.no_legacy_skip

from sentientos.experimental_procedural_skill import (
    ExperimentalProcedureError,
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    compose_experimental_procedures,
    execute_experimental_candidate,
    execute_experimental_procedure,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
    search_experimental_procedure_compositions,
    select_experimental_procedure_skills,
)


def _skill(*, skill_id: str, input_type: str, program: list[dict],
        examples: list[tuple[object, bool]]):
    context = "ctx_" + "a" * 64
    skill = build_experimental_procedure(
        skill_id=skill_id,
        task_family_id="bounded-boolean-predicate",
        input_type=input_type,
        output_type="boolean",
        program=program,
        source_bindings=[{
            "source_id": "operator-test",
            "source_digest": "sha256:" + "1" * 64,
        }],
        recurrence_context_id=context,
    )
    receipt = validate_experimental_procedure(
        skill=skill,
        acquisition_examples=[{
            "input": examples[0][0], "expected_output": examples[0][1],
            "recurrence_context_id": context,
        }],
        validation_examples=[{
            "input": value, "expected_output": result,
            "recurrence_context_id": context,
        } for value, result in examples[1:]],
    )
    return build_target_validated_procedure_from_skill(
        skill=skill, validation_receipt=receipt,
        skill_id=skill_id + "-qualified")


def test_text_predicates_return_strict_boolean_and_can_be_qualified():
    contains = _skill(skill_id="contains-x", input_type="text",
        program=[{"op": "text_contains_literal", "value": "X"}],
        examples=[("Xabc", True), ("abc", False), ("abX", True)])
    assert contains["qualification_status"] == "target_validated"
    assert contains["output_type"] == "boolean"
    assert execute_experimental_procedure(contains, "aXb") is True
    assert execute_experimental_procedure(contains, "abc") is False
    archive = build_experimental_procedure_archive(
        archive_id="boolean-output-archive", procedures=[contains],
        source_protocol_digest="sha256:" + "7" * 64)
    selected, _ = select_experimental_procedure_skills(
        archive=archive, task_family_id="bounded-boolean-predicate",
        input_type="text", output_type="boolean")
    assert [row["skill_id"] for row in selected] == ["contains-x-qualified"]
    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=archive, input_type="text", output_type="boolean")
    assert candidates == []
    assert search_receipt["filter"]["output_type"] == "boolean"

    starts = build_experimental_procedure(
        skill_id="starts-x", task_family_id="bounded-boolean-predicate",
        input_type="text", output_type="boolean",
        program=[{"op": "text_starts_with_literal", "value": "X"}],
        source_bindings=[{"source_id": "operator-test",
            "source_digest": "sha256:" + "3" * 64}],
        recurrence_context_id="ctx_" + "c" * 64)
    assert execute_experimental_procedure(starts, "Xabc") is True
    assert execute_experimental_procedure(starts, "aXbc") is False

    with pytest.raises(ExperimentalProcedureError,
            match="procedure_input_type_mismatch"):
        execute_experimental_procedure(contains, 1)

    # Composition is same-context unless a separately verified transfer
    # protocol authorizes crossing contexts.
    context = "ctx_" + "a" * 64
    identity = build_experimental_procedure(
        skill_id="candidate-text-identity",
        task_family_id="bounded-boolean-predicate",
        input_type="text", output_type="text",
        program=[{"op": "text_replace_literal", "target": "__absent__",
            "replacement": "__same__"}],
        source_bindings=[{"source_id": "operator-test",
            "source_digest": "sha256:" + "5" * 64}],
        recurrence_context_id=context)
    composed = compose_experimental_procedures(
        first=identity, second=contains, candidate_id="contains-x-candidate")
    assert execute_experimental_candidate(composed, "aXb") is True
    assert execute_experimental_candidate(composed, "abc") is False

    inverted = _skill(skill_id="not-contains-x", input_type="text",
        program=[{"op": "text_contains_literal", "value": "X"},
            {"op": "boolean_not"}],
        examples=[("abc", True), ("Xabc", False), ("abX", False)])
    assert execute_experimental_procedure(inverted, "abc") is True
    assert execute_experimental_procedure(inverted, "aXb") is False

    with pytest.raises(ExperimentalProcedureError,
            match="procedure_program_invalid"):
        build_experimental_procedure(
            skill_id="boolean-input-is-not-supported",
            task_family_id="bounded-boolean-predicate",
            input_type="boolean", output_type="boolean",
            program=[{"op": "boolean_not"}],
            source_bindings=[{"source_id": "operator-test",
                "source_digest": "sha256:" + "6" * 64}],
            recurrence_context_id=context)


def test_sequence_predicates_handle_empty_and_bounded_sequences():
    first = _skill(skill_id="first-has-x", input_type="sequence_text",
        program=[{"op": "sequence_first_contains_literal", "value": "X"}],
        examples=[(["X", "a"], True), (["a", "X"], False), ([], False)])
    last = _skill(skill_id="last-has-x", input_type="sequence_text",
        program=[{"op": "sequence_last_contains_literal", "value": "X"}],
        examples=[(["a", "X"], True), (["X", "a"], False), ([], False)])
    assert execute_experimental_procedure(first, ["X", "tail"]) is True
    assert execute_experimental_procedure(last, ["head", "X"]) is True
    assert execute_experimental_procedure(first, []) is False
    assert execute_experimental_procedure(last, []) is False


def test_text_and_sequence_parity_and_membership_predicates():
    odd_text = _skill(skill_id="odd-text", input_type="text",
        program=[{"op": "text_length_parity", "parity": 1}],
        examples=[("x", True), ("xx", False), ("xxx", True)])
    ends = _skill(skill_id="ends-x", input_type="text",
        program=[{"op": "text_ends_with_literal", "value": "X"}],
        examples=[("aX", True), ("Xa", False), ("XX", True)])
    any_sequence = _skill(skill_id="any-has-x", input_type="sequence_text",
        program=[{"op": "sequence_contains_literal", "value": "X"}],
        examples=[(["a", "X"], True), (["a", "b"], False), ([], False)])
    odd_sequence = _skill(skill_id="odd-sequence", input_type="sequence_text",
        program=[{"op": "sequence_length_parity", "parity": 1}],
        examples=[(["a"], True), ([], False), (["a", "b", "c"], True)])
    modulo = _skill(skill_id="text-length-modulo-three",
        input_type="text", program=[{"op": "text_length_modulo",
            "modulus": 3, "residue": 1}],
        examples=[("a", True), ("ab", False), ("abcd", True)])

    assert execute_experimental_procedure(odd_text, "xyz") is True
    assert execute_experimental_procedure(ends, "aX") is True
    assert execute_experimental_procedure(any_sequence, ["a", "X"]) is True
    assert execute_experimental_procedure(odd_sequence, ["a", "b"]) is False
    assert execute_experimental_procedure(modulo, "abcd") is True
    assert execute_experimental_procedure(modulo, "abc") is False


def test_integer_predicates_qualify_and_compose_with_boolean_output():
    equals = _skill(skill_id="integer-equals-five", input_type="integer",
        program=[{"op": "integer_equals", "value": 5}],
        examples=[(5, True), (6, False), (-5, False)])
    greater = _skill(skill_id="integer-greater-than-five",
        input_type="integer",
        program=[{"op": "integer_greater_than", "value": 5}],
        examples=[(6, True), (5, False), (9, True)])
    multiple = _skill(skill_id="integer-multiple-of-three",
        input_type="integer",
        program=[{"op": "integer_multiple_of", "divisor": 3}],
        examples=[(-6, True), (0, True), (4, False)])
    bounded = _skill(skill_id="integer-in-closed-range",
        input_type="integer",
        program=[{"op": "integer_in_closed_range", "minimum": -2,
            "maximum": 2}],
        examples=[(-2, True), (2, True), (-3, False), (3, False)])
    limit = _skill(skill_id="integer-equals-limit", input_type="integer",
        program=[{"op": "integer_equals", "value": 1_000_000}],
        examples=[(1_000_000, True), (999_999, False), (1_000_001, False)])

    assert all(skill["qualification_status"] == "target_validated"
        for skill in (equals, greater, multiple, bounded, limit))
    assert execute_experimental_procedure(equals, 5) is True
    assert execute_experimental_procedure(greater, 5) is False
    assert execute_experimental_procedure(multiple, -9) is True
    assert execute_experimental_procedure(bounded, 3) is False
    assert execute_experimental_procedure(limit, 1_000_000) is True

    inverted = _skill(skill_id="not-greater-than-five",
        input_type="integer", program=[
            {"op": "integer_greater_than", "value": 5},
            {"op": "boolean_not"}],
        examples=[(5, True), (6, False), (-8, True)])
    assert execute_experimental_procedure(inverted, 5) is True
    assert execute_experimental_procedure(inverted, 6) is False

    archive = build_experimental_procedure_archive(
        archive_id="integer-boolean-archive",
        procedures=[equals, greater, multiple, bounded],
        source_protocol_digest="sha256:" + "8" * 64)
    selected, _ = select_experimental_procedure_skills(
        archive=archive, task_family_id="bounded-boolean-predicate",
        input_type="integer", output_type="boolean")
    assert {row["skill_id"] for row in selected} == {
        "integer-equals-five-qualified", "integer-greater-than-five-qualified",
        "integer-multiple-of-three-qualified", "integer-in-closed-range-qualified"}

    with pytest.raises(ExperimentalProcedureError,
            match="procedure_input_type_mismatch"):
        execute_experimental_procedure(equals, True)


def test_integer_boolean_operator_parameters_are_bounded_and_unambiguous():
    invalid = (
        ({"op": "integer_equals", "value": True}, "integer"),
        ({"op": "integer_greater_than", "value": 1_000_001}, "integer"),
        ({"op": "integer_multiple_of", "divisor": 0}, "integer"),
        ({"op": "integer_multiple_of", "divisor": True}, "integer"),
        ({"op": "integer_in_closed_range", "minimum": 4,
            "maximum": 3}, "integer"),
        ({"op": "integer_in_closed_range", "minimum": -1_000_001,
            "maximum": 1}, "integer"),
    )
    for program, input_type in invalid:
        with pytest.raises(ExperimentalProcedureError,
                match="procedure_integer_boolean_operation_invalid"):
            build_experimental_procedure(
                skill_id="invalid-integer-boolean-operator",
                task_family_id="bounded-boolean-predicate",
                input_type=input_type, output_type="boolean", program=[program],
                source_bindings=[{
                    "source_id": "operator-test",
                    "source_digest": "sha256:" + "9" * 64,
                }],
                recurrence_context_id="ctx_" + "d" * 64,
            )


def test_boolean_operator_parameters_reject_ambiguous_values():
    for program, input_type in (
        ([{"op": "text_length_parity", "parity": True}], "text"),
        ([{"op": "sequence_length_parity", "parity": 2}], "sequence_text"),
        ([{"op": "text_contains_literal", "value": ""}], "text"),
    ):
        with pytest.raises(ExperimentalProcedureError):
            build_experimental_procedure(
                skill_id="invalid-boolean-operator",
                task_family_id="bounded-boolean-predicate",
                input_type=input_type, output_type="boolean", program=program,
                source_bindings=[{
                    "source_id": "operator-test",
                    "source_digest": "sha256:" + "2" * 64,
                }],
                recurrence_context_id="ctx_" + "b" * 64,
            )


def test_text_length_modulo_parameters_are_strictly_bounded():
    for operation in (
            {"op": "text_length_modulo", "modulus": True, "residue": 0},
            {"op": "text_length_modulo", "modulus": 1, "residue": 0},
            {"op": "text_length_modulo", "modulus": 3, "residue": 3},
            {"op": "text_length_modulo", "modulus": 17, "residue": 0},
            {"op": "text_length_modulo", "modulus": 3, "residue": False},
    ):
        with pytest.raises(ExperimentalProcedureError,
                match="procedure_boolean_operation_invalid"):
            build_experimental_procedure(
                skill_id="invalid-text-length-modulo",
                task_family_id="bounded-boolean-predicate",
                input_type="text", output_type="boolean", program=[operation],
                source_bindings=[{"source_id": "operator-test",
                    "source_digest": "sha256:" + "2" * 64}],
                recurrence_context_id="ctx_" + "b" * 64)
