from __future__ import annotations

import pytest

from sentientos.cognition_retrieval import (
    cognition_numeric_literals,
    cognition_tokens,
    derive_ordinary_chat_integer_affine_hypothesis,
    derive_ordinary_chat_integer_affine_hypothesis_from_correct_rows,
    derive_ordinary_chat_integer_affine_negative_control,
    derive_ordinary_chat_integer_affine_negative_control_from_correct_rows,
    render_ordinary_chat_integer_examples,
)
from sentientos.canonical_memory import (
    _memory_retrieval_overlap,
    _memory_retrieval_terms,
)


pytestmark = pytest.mark.no_legacy_skip

TASK_FAMILY = "rootless_integer_affine_transfer_source_near_v9"


def test_memory_retrieval_preserves_short_numeric_and_version_anchors() -> None:
    text = "room 7, build v2"
    assert cognition_tokens(text) == ("room", "build")
    assert cognition_tokens(text, retain_short_numeric_tokens=True) == (
        "room", "7", "build", "v2")
    assert {"num:7", "v2"} <= _memory_retrieval_terms(text)


def test_ambiguous_numeric_dates_keep_only_their_written_locale_form() -> None:
    month_first = set(cognition_numeric_literals("1/2/2026"))
    day_first = set(cognition_numeric_literals("2/1/2026"))

    assert month_first == {"date-literal:1/2/2026"}
    assert day_first == {"date-literal:2/1/2026"}
    assert not _memory_retrieval_overlap(
        _memory_retrieval_terms("1/2/2026"),
        _memory_retrieval_terms("2/1/2026"))


def test_timestamp_anchors_normalize_equivalent_offsets_and_reject_conflicts() -> None:
    eastern = _memory_retrieval_terms("2026-12-15T12:34:56.123-05:00")
    utc_same_instant = _memory_retrieval_terms("2026-12-15T17:34:56.123Z")
    eastern_different_offset = _memory_retrieval_terms(
        "2026-12-15T12:34:56.123-04:00")

    assert any(term.startswith("timestamp:") for term in
        _memory_retrieval_overlap(eastern, utc_same_instant))
    assert "15t12" not in eastern
    conflicting = _memory_retrieval_overlap(eastern, eastern_different_offset)
    assert not any(term.startswith(("date:", "time:", "timestamp:"))
        for term in conflicting)


def test_timestamp_overlap_respects_query_precision() -> None:
    minute_query = _memory_retrieval_terms("12:34")
    seconds_record = _memory_retrieval_terms("12:34:56")
    exact_seconds = _memory_retrieval_terms("12:34:56.123")
    different_fraction = _memory_retrieval_terms("12:34:56.124")

    assert "time:12:34" in _memory_retrieval_overlap(
        minute_query, seconds_record)
    assert not _memory_retrieval_overlap(exact_seconds, different_fraction)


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


def test_correct_row_negative_control_tries_alternate_safe_offset() -> None:
    examples = [*_examples(),
        {"probe_input": 13, "observed_answer": 28,
            "evaluator_correct": False, "abstained": False}]

    control = derive_ordinary_chat_integer_affine_negative_control_from_correct_rows(
        TASK_FAMILY, examples)
    assert control == {
        "multiplier": 2, "offset": 0,
        "support_input_range": [10, 12]}
    assert all(control["multiplier"] * row["probe_input"]
        + control["offset"] != row["observed_answer"] for row in examples)


def test_correct_row_negative_control_rejects_when_both_offsets_match_answers() -> None:
    examples = [*_examples(),
        {"probe_input": 13, "observed_answer": 28,
            "evaluator_correct": False, "abstained": False},
        {"probe_input": 14, "observed_answer": 28,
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
