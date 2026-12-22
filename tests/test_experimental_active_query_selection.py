from __future__ import annotations

import pytest

pytestmark = pytest.mark.no_legacy_skip

from sentientos.experimental_active_query_selection import (
    reverify_discriminating_probe,
    select_discriminating_probe,
    select_longest_text_probe,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    compose_experimental_procedures,
)


def _skill(skill_id: str, input_type: str, output_type: str,
        program: list[dict], context: str):
    return build_experimental_procedure(
        skill_id=skill_id,
        task_family_id="active_query_fixture",
        input_type=input_type,
        output_type=output_type,
        program=program,
        source_bindings=[{"source_id": skill_id,
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id=context,
    )


def test_selector_chooses_probe_that_splits_distinct_programs():
    context = "ctx_" + "2" * 64
    tokenizer = _skill("tokenizer", "text", "sequence_text",
        [{"op": "text_split_whitespace"}], context)
    rotate_zero = _skill("rotate-zero", "sequence_text", "sequence_text",
        [{"op": "sequence_rotate_left", "amount": 0}], context)
    rotate_one = _skill("rotate-one", "sequence_text", "sequence_text",
        [{"op": "sequence_rotate_left", "amount": 1}], context)
    duplicate_zero = _skill("duplicate-zero", "sequence_text", "sequence_text",
        [{"op": "sequence_rotate_left", "amount": 0}], context)
    candidates = [
        compose_experimental_procedures(first=tokenizer, second=rotate_zero,
            candidate_id="candidate-zero"),
        compose_experimental_procedures(first=tokenizer, second=rotate_one,
            candidate_id="candidate-one"),
        compose_experimental_procedures(first=tokenizer, second=duplicate_zero,
            candidate_id="candidate-zero-duplicate"),
    ]
    probes = [
        {"probe_id": "single-token", "input": "one"},
        {"probe_id": "three-token", "input": "one two three"},
    ]

    receipt = select_discriminating_probe(candidates=candidates,
        probe_pool=probes)

    assert receipt["selected_probe_id"] == "three-token"
    assert receipt["candidate_count"] == 3
    assert receipt["distinct_program_count"] == 2
    assert receipt["output_partition_count"] == 2
    assert receipt["output_partition_sizes"] == [1, 1]
    assert receipt["program_probe_evaluations"] == 4
    assert reverify_discriminating_probe(receipt=receipt,
        candidates=candidates, probe_pool=probes)["selection_replayed"] is True


def test_selector_rejects_labels_and_repeated_probe_inputs():
    context = "ctx_" + "3" * 64
    tokenizer = _skill("tokenizer", "text", "sequence_text",
        [{"op": "text_split_whitespace"}], context)
    candidates = [
        compose_experimental_procedures(first=tokenizer,
            second=_skill("rotate-zero", "sequence_text", "sequence_text",
                [{"op": "sequence_rotate_left", "amount": 0}], context),
            candidate_id="candidate-zero"),
        compose_experimental_procedures(first=tokenizer,
            second=_skill("rotate-one", "sequence_text", "sequence_text",
                [{"op": "sequence_rotate_left", "amount": 1}], context),
            candidate_id="candidate-one"),
    ]

    with pytest.raises(ValueError, match="active_query_probe_pool_invalid"):
        select_discriminating_probe(candidates=candidates,
            probe_pool=[{"probe_id": "leaky", "input": "one",
                "expected_output": ["one"]}])
    with pytest.raises(ValueError, match="active_query_probe_input_repeated"):
        select_discriminating_probe(candidates=candidates, probe_pool=[
            {"probe_id": "a", "input": "one"},
            {"probe_id": "b", "input": "one"},
        ])


def test_longest_probe_heuristic_is_candidate_independent_and_cost_free():
    receipt = select_longest_text_probe(probe_pool=[
        {"probe_id": "short", "input": "one two"},
        {"probe_id": "long", "input": "one two three four"},
        {"probe_id": "longer-id", "input": "five six seven eight"},
    ])

    assert receipt["selected_probe_id"] == "long"
    assert receipt["selection_policy"] == (
        "maximum_whitespace_token_count_then_lexical_probe_id")
    assert receipt["candidate_independent"] is True
    assert receipt["program_probe_evaluations"] == 0
    assert receipt["target_label_accessed"] is False


def test_longest_probe_heuristic_rejects_label_bearing_rows():
    with pytest.raises(ValueError, match="active_query_probe_pool_invalid"):
        select_longest_text_probe(probe_pool=[{
            "probe_id": "leaky", "input": "one two",
            "expected_output": "answer"}])
