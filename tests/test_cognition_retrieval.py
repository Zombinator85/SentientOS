from __future__ import annotations

import pytest

from sentientos.cognition_retrieval import (
    cognition_tokens,
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows,
    derive_ordinary_chat_integer_affine_negative_control,
    derive_ordinary_chat_integer_affine_negative_control_from_correct_rows,
    render_ordinary_chat_integer_examples,
)


pytestmark = pytest.mark.no_legacy_skip

TASK_FAMILY = "rootless_integer_affine_transfer_source_near_v9"


def test_cognition_tokens_preserve_short_numeric_anchors() -> None:
    assert cognition_tokens("room 7, build v2") == ("room", "7", "build", "v2")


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


def test_registered_family_allowlist_rejects_prefix_lookalikes() -> None:
    examples = _examples()

    assert derive_ordinary_chat_integer_affine_hypothesis(
        TASK_FAMILY + "_unregistered", examples) is None
    assert render_ordinary_chat_integer_examples(
        TASK_FAMILY + "_unregistered", examples) is None
    assert derive_ordinary_chat_integer_affine_hypothesis(
        "rootless_integer_affine_transfer_low_range_v5", examples) is None


def test_correct_row_fit_ignores_wrong_answers_but_rejects_malformed_rows() -> None:
    examples = [*_examples(),
        {"probe_input": 13, "observed_answer": 999,
            "evaluator_correct": False, "abstained": False},
        {"probe_input": 14, "observed_answer": None,
            "evaluator_correct": None, "abstained": True}]

    assert derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
        TASK_FAMILY, examples) == {
            "multiplier": 2, "offset": 1,
            "support_input_range": [10, 12]}
    assert derive_ordinary_chat_integer_affine_negative_control_from_correct_rows(
        TASK_FAMILY, examples) == {
            "multiplier": 2, "offset": 2,
            "support_input_range": [10, 12]}
    assert derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows(
        TASK_FAMILY, [*examples, {"probe_input": True,
            "observed_answer": 30, "evaluator_correct": False,
            "abstained": False}]) is None


def test_correct_row_negative_control_cannot_match_any_scored_answer() -> None:
    examples = [*_examples(),
        {"probe_input": 13, "observed_answer": 28,
            "evaluator_correct": False, "abstained": False}]

    assert derive_ordinary_chat_integer_affine_negative_control_from_correct_rows(
        TASK_FAMILY, examples) is None


def test_integer_examples_keep_scored_outcome_and_reject_malformed_rows() -> None:
    examples = [
        {"probe_input": 10, "observed_answer": 21,
            "evaluator_correct": True, "abstained": False},
        {"probe_input": 11, "observed_answer": 99,
            "evaluator_correct": False, "abstained": False},
        {"probe_input": 12, "observed_answer": None,
            "evaluator_correct": None, "abstained": True},
    ]

    assert render_ordinary_chat_integer_examples(TASK_FAMILY, examples) == (
        "10 -> 21 (correct); 11 -> 99 (incorrect); "
        "12 -> no answer (abstained)")
    assert render_ordinary_chat_integer_examples(TASK_FAMILY, [
        *examples[:2], {**examples[2], "probe_input": True}]) is None
    assert render_ordinary_chat_integer_examples(
        "unrelated_task_family", examples) is None
