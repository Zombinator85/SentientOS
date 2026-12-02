from __future__ import annotations

import pytest

from sentientos.cognition_retrieval import (
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_negative_control,
    render_ordinary_chat_integer_examples,
)


pytestmark = pytest.mark.no_legacy_skip

TASK_FAMILY = "rootless_integer_affine_transfer_source_near_v9"


def _examples() -> list[dict[str, object]]:
    return [
        {"probe_input": 10, "observed_answer": 21,
            "evaluator_correct": True, "abstained": False},
        {"probe_input": 11, "observed_answer": 23,
            "evaluator_correct": True, "abstained": False},
        {"probe_input": 12, "observed_answer": 25,
            "evaluator_correct": True, "abstained": False},
    ]


def test_affine_candidate_fits_only_complete_correct_support_rows() -> None:
    examples = _examples()

    assert derive_ordinary_chat_integer_affine_hypothesis(
        TASK_FAMILY, examples) == {
            "multiplier": 2,
            "offset": 1,
            "support_input_range": [10, 12],
        }
    assert derive_ordinary_chat_integer_affine_hypothesis(
        TASK_FAMILY, examples[:2]) is None
    assert derive_ordinary_chat_integer_affine_hypothesis(
        TASK_FAMILY, [*examples[:2], {**examples[2],
            "evaluator_correct": False}]) is None
    assert derive_ordinary_chat_integer_affine_hypothesis(
        TASK_FAMILY, [*examples[:2], {**examples[2],
            "observed_answer": 26}]) is None
    assert derive_ordinary_chat_integer_affine_hypothesis(
        "unrelated_task_family", examples) is None


def test_affine_sham_is_same_width_and_misses_all_support_answers() -> None:
    examples = _examples()

    assert derive_ordinary_chat_integer_affine_negative_control(
        TASK_FAMILY, examples) == {
            "multiplier": 2,
            "offset": 2,
            "support_input_range": [10, 12],
        }
    assert derive_ordinary_chat_integer_affine_negative_control(
        TASK_FAMILY, [*examples[:2], {**examples[2],
            "observed_answer": 26}]) is None


def test_integer_examples_keep_scored_outcome_and_reject_malformed_rows() -> None:
    examples = [
        {"probe_input": 10, "observed_answer": 21,
            "evaluator_correct": True, "abstained": False},
        {"probe_input": 11, "observed_answer": 99,
            "evaluator_correct": False, "abstained": False},
        {"probe_input": 12, "observed_answer": None,
            "evaluator_correct": False, "abstained": True},
    ]

    assert render_ordinary_chat_integer_examples(TASK_FAMILY, examples) == (
        "10 -> 21 (correct); 11 -> 99 (incorrect); "
        "12 -> no answer (abstained)")
    assert render_ordinary_chat_integer_examples(TASK_FAMILY, [
        *examples[:2], {**examples[2], "probe_input": True}]) is None
    assert render_ordinary_chat_integer_examples(
        "unrelated_task_family", examples) is None
