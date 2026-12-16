from __future__ import annotations

from pathlib import Path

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


pytestmark = pytest.mark.no_legacy_skip

TASK_FAMILY = "rootless_integer_affine_transfer_source_near_v9"


def test_cognition_tokens_preserve_short_numeric_anchors() -> None:
    assert cognition_tokens("room 7, build v2") == ("room", "7", "build", "v2")


def test_cognition_numeric_literals_preserve_signed_decimal_and_slash_values() -> None:
    anchors = set(cognition_numeric_literals("−٤٢, +3.50 and 8 / 12."))

    assert "num:-42" in anchors
    assert "num:3.50" in anchors
    assert "slash:8/12" in anchors
    assert "num:42" not in anchors
    assert "num:3" not in anchors
    assert "num:8" not in anchors
    assert "num:12" not in anchors


def test_cognition_numeric_literals_normalize_written_and_numeric_dates() -> None:
    written = set(cognition_numeric_literals("February 29th, 2024"))
    iso = set(cognition_numeric_literals("2024-02-29T08:30:00Z"))
    ambiguous = set(cognition_numeric_literals("03/04/2024"))
    swapped_ambiguous = set(cognition_numeric_literals("04/03/2024"))
    unambiguous = set(cognition_numeric_literals("13/04/2024"))
    invalid = set(cognition_numeric_literals("February 30th, 2024"))

    assert "date:2024-02-29" in written
    assert "date:2024-02-29" in iso
    assert "time:08:30" in iso
    assert "time:08:30:00" in iso
    assert "num:30" not in iso
    assert "num:2024" not in iso
    assert ambiguous == {"date-literal:03/04/2024"}
    assert swapped_ambiguous == {"date-literal:04/03/2024"}
    assert not ambiguous & swapped_ambiguous
    assert "date:2024-04-13" in unambiguous
    assert not any(anchor.startswith("date:") for anchor in invalid)


def test_cognition_numeric_literals_normalize_clock_times() -> None:
    afternoon = set(cognition_numeric_literals("8:30 p.m."))
    twenty_four_hour = set(cognition_numeric_literals("20:30"))
    invalid = set(cognition_numeric_literals("25:61"))

    assert "time:20:30" in afternoon
    assert "time:20:30" in twenty_four_hour
    assert not any(anchor.startswith("time:") for anchor in invalid)


def test_memory_retrieval_uses_exact_literals_and_versions_policy() -> None:
    from sentientos.canonical_memory import (
        CANONICAL_MEMORY_RETRIEVAL_POLICY_ID,
        LEGACY_CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS,
        _memory_retrieval_terms,
    )

    terms = _memory_retrieval_terms(
        "Remember −42.5 at 8:30 p.m. on February 29, 2024.")

    assert "num:-42.5" in terms
    assert "time:20:30" in terms
    assert "date:2024-02-29" in terms
    assert "num:30" not in terms
    version_terms = _memory_retrieval_terms("Use build v2 for this policy.")
    assert "v2" in version_terms
    assert "num:2" not in version_terms
    assert "num:2" in _memory_retrieval_terms("Use build 2 for this policy.")
    assert CANONICAL_MEMORY_RETRIEVAL_POLICY_ID.endswith(
        "complete_numeric_date_time_anchors_ambiguous_date_locale_isolation:v52")
    assert any(policy.endswith("complete_numeric_date_time_anchors:v51")
        for policy in LEGACY_CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS)
    assert any(policy.endswith("_anchors_and_token_preflight:v50")
        for policy in LEGACY_CANONICAL_MEMORY_RETRIEVAL_POLICY_IDS)


def test_canonical_memory_retrieval_distinguishes_short_versions(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from sentientos.canonical_memory import CanonicalMemoryStore

    store = CanonicalMemoryStore(tmp_path / "unused-memory")
    records = [
        {"id": "memory-v2", "text": "Build v2 is ready.",
            "timestamp": "2026-01-01T00:00:00Z"},
        {"id": "memory-v3", "text": "Build v3 is ready.",
            "timestamp": "2026-01-02T00:00:00Z"},
    ]
    monkeypatch.setattr(store, "_records", lambda: (records, "complete"))

    assert [record["id"] for record in store.retrieve("v2")["memories"]] == [
        "memory-v2"]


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
