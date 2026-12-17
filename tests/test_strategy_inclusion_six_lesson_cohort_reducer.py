from __future__ import annotations

import pytest

from tools import reduce_strategy_inclusion_six_lesson_cohort as reducer

pytestmark = pytest.mark.no_legacy_skip


def _hex_digest(value: int) -> str:
    return f"{value:064x}"


def _plan(monkeypatch: pytest.MonkeyPatch | None, *, pin_digest: bool) -> dict:
    pairs = [{
        "lesson_id": f"lesson-{index}",
        "protocol_digest": "sha256:" + _hex_digest(100 + index),
        "private_task_plan_digest": "sha256:" + _hex_digest(200 + index),
        "task_digest": "sha256:" + _hex_digest(300 + index),
        "answer_key_commitment": "sha256:" + _hex_digest(400 + index),
        "candidate_strategy_digest": "sha256:" + _hex_digest(500 + index),
        "preflight_report_file_sha256": _hex_digest(600 + index),
        "preflight_verification_file_sha256": _hex_digest(700 + index),
    } for index in range(6)]
    body = {
        "schema_version": reducer.PLAN_SCHEMA,
        "status": "frozen_before_inference",
        "cohort_id": "source-feedback-strategy-inclusion-20261214-v1",
        "model_invoked": False,
        "model_loaded": False,
        "authority": False,
        "learning_established": False,
        "pair_count": 6,
        "probe_count_per_pair_per_condition": 12,
        "analysis": {
            "primary_unit": (
                "candidate lesson / heldout task pair; six pair-level units "
                "receive equal weight"),
            "primary_outcome": (
                "within-pair correct-count difference: strategy-included "
                "minus strategy-omitted"),
            "inferential_posture": (
                "descriptive only; do not treat 72 probes as independent or "
                "claim a population treatment effect"),
        },
        "pairs": pairs,
    }
    body["analysis_plan_digest"] = reducer._digest(body)
    if pin_digest:
        monkeypatch.setattr(reducer, "FROZEN_ANALYSIS_PLAN_DIGEST",
            body["analysis_plan_digest"])
    return body


def _score(pair: dict, *, source_sha: str = "a" * 64) -> dict:
    bindings = ["sha256:" + _hex_digest(1000 + index) for index in range(12)]
    included = ["correct", "correct", "correct", "incorrect", "incorrect",
        "incorrect", "abstained", "abstained", "abstained", "abstained",
        "abstained", "abstained"]
    omitted = ["correct", "correct", "incorrect", "incorrect", "incorrect",
        "incorrect", "abstained", "abstained", "abstained", "abstained",
        "abstained", "abstained"]
    outcomes = {"strategy_included": included, "strategy_omitted": omitted}
    summary = {}
    for arm, rows in outcomes.items():
        summary[arm] = {
            "correct": rows.count("correct"),
            "answered": sum(value != "abstained" for value in rows),
            "abstained": rows.count("abstained"),
            "probe_outcomes": [{
                "probe_binding_digest": binding,
                "outcome": outcome,
            } for binding, outcome in zip(bindings, rows, strict=True)],
        }
    score = {
        "schema_version": reducer.SCORE_SCHEMA,
        "protocol_digest": pair["protocol_digest"],
        "private_task_plan_digest": pair["private_task_plan_digest"],
        "inference_performed": True,
        "learning_established": False,
        "authority": False,
        "scorer_source_sha256": source_sha,
        "outcome_summary": summary,
        "paired_probe_outcomes": [{
            "probe_binding_digest": binding,
            "strategy_included": included_outcome,
            "strategy_omitted": omitted_outcome,
        } for binding, included_outcome, omitted_outcome in zip(
            bindings, included, omitted, strict=True)],
    }
    score["independent_score_digest"] = reducer._digest(score)
    return score


def _six_scores(plan: dict) -> list[dict]:
    return [_score(pair) for pair in plan["pairs"]]


def test_reducer_keeps_equal_weight_pair_level_summary(monkeypatch) -> None:
    plan = _plan(monkeypatch, pin_digest=True)
    report = reducer.reduce(plan, _six_scores(plan),
        score_file_sha256=[_hex_digest(index + 1) for index in range(6)])

    assert report["status"] == "complete_cohort"
    assert report["pair_level_correct_count_differences"] == [1] * 6
    assert report["mean_pair_level_difference"] == {
        "numerator": 1, "denominator": 1}
    assert report["median_pair_level_difference"] == {
        "numerator": 1, "denominator": 1}
    assert report["pair_counts_by_direction"] == {
        "favor_inclusion": 6, "tie": 0, "favor_omission": 0}
    assert report["scored_pair_count"] == 6
    assert report["missing_lesson_ids"] == []
    assert report["pair_results"][0]["outcomes_by_arm"] == {
        "strategy_included": {"correct": 3, "incorrect": 3,
            "abstained": 6, "answered": 6},
        "strategy_omitted": {"correct": 2, "incorrect": 4,
            "abstained": 6, "answered": 6},
    }


def test_reducer_reports_incomplete_cohort_without_replacement(monkeypatch) -> None:
    plan = _plan(monkeypatch, pin_digest=True)
    report = reducer.reduce(plan, _six_scores(plan)[:-1],
        score_file_sha256=[_hex_digest(index + 1) for index in range(5)])

    assert report["status"] == "incomplete_cohort"
    assert report["expected_pair_count"] == 6
    assert report["scored_pair_count"] == 5
    assert report["missing_lesson_ids"] == ["lesson-5"]
    assert report["pair_level_correct_count_differences"] == [1] * 5


def test_reducer_rejects_self_consistent_plan_with_wrong_frozen_digest() -> None:
    plan = _plan(monkeypatch=None, pin_digest=False)

    with pytest.raises(reducer.CohortReductionError,
            match="frozen_six_lesson_analysis_plan_invalid"):
        reducer._validate_plan(plan)


def test_score_validator_rejects_boolean_count_even_when_digest_is_valid(
        monkeypatch) -> None:
    plan = _plan(monkeypatch, pin_digest=True)
    pair = plan["pairs"][0]
    score = _score(pair)
    score["outcome_summary"]["strategy_included"]["correct"] = True
    semantic = {key: value for key, value in score.items()
        if key != "independent_score_digest"}
    score["independent_score_digest"] = reducer._digest(semantic)

    with pytest.raises(reducer.CohortReductionError,
            match="independent_pair_arm_count_mismatch"):
        reducer._validate_score(score, pair=pair, expected_probe_count=12)


def test_reducer_rejects_score_bound_to_another_task(monkeypatch) -> None:
    plan = _plan(monkeypatch, pin_digest=True)
    scores = _six_scores(plan)
    scores[0]["private_task_plan_digest"] = "sha256:" + _hex_digest(9999)
    semantic = {key: value for key, value in scores[0].items()
        if key != "independent_score_digest"}
    scores[0]["independent_score_digest"] = reducer._digest(semantic)

    with pytest.raises(reducer.CohortReductionError,
            match="score_not_in_frozen_cohort"):
        reducer.reduce(plan, scores,
            score_file_sha256=[_hex_digest(index + 1) for index in range(6)])
