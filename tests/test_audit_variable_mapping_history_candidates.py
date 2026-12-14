from __future__ import annotations

import pytest

from work.audit_variable_mapping_history_candidates import (
    _fit_candidate,
    _verified_feedback_pairs,
)
from work.negative_guidance_intervention import digest

pytestmark = pytest.mark.no_legacy_skip


def _bound_feedback():
    rows = [
        {"probe_input": 2, "model_prediction": 999,
            "model_evaluator_correct": False, "model_abstained": False,
            "source_feedback_answer": 7},
        {"probe_input": 5, "model_prediction": None,
            "model_evaluator_correct": None, "model_abstained": True,
            "source_feedback_answer": 16},
        {"probe_input": 8, "model_prediction": -1,
            "model_evaluator_correct": False, "model_abstained": False,
            "source_feedback_answer": 25},
    ]
    feedback = {
        "schema_version": "sentientos.objective_source_evaluator_feedback:v1",
        "task_digest": "sha256:" + "a" * 64,
        "source_score_digest": "sha256:" + "b" * 64,
        "feedback_observation_count": len(rows),
        "rows": rows,
    }
    feedback["feedback_digest"] = digest(feedback)
    retained = [{"probe_input": row["probe_input"],
        "source_feedback_answer": row["source_feedback_answer"],
        "source_feedback_digest": feedback["feedback_digest"]} for row in rows]
    experience = {
        "source_feedback_policy":
            "deterministic_source_evaluator_feedback_after_attempt:v1",
        "source_feedback_digest": feedback["feedback_digest"],
        "source_feedback_observation_count": len(rows),
        "source_feedback_examples": retained,
    }
    score_examples = [{"probe_input": row["probe_input"],
        "observed_answer": row["model_prediction"],
        "evaluator_correct": row["model_evaluator_correct"]} for row in rows]
    return feedback, experience, score_examples


def test_feedback_candidate_evidence_survives_entirely_wrong_or_abstained_outputs():
    feedback, experience, score_examples = _bound_feedback()
    pairs = _verified_feedback_pairs(feedback=feedback,
        experience=experience, score_examples=score_examples,
        task_digest=feedback["task_digest"],
        score_digest=feedback["source_score_digest"])
    assert pairs == [(2, 7), (5, 16), (8, 25)]
    assert all(row["evaluator_correct"] is not True for row in score_examples)
    assert _fit_candidate(pairs) == ((3, 1), "consistent_candidate", 3, 3)


@pytest.mark.parametrize("tamper", ["answer", "digest", "score_binding"])
def test_feedback_candidate_evidence_rejects_tampered_or_unbound_rows(tamper):
    feedback, experience, score_examples = _bound_feedback()
    if tamper == "answer":
        experience["source_feedback_examples"][0]["source_feedback_answer"] += 1
    elif tamper == "digest":
        feedback["rows"][0]["source_feedback_answer"] += 1
    else:
        feedback["source_score_digest"] = "sha256:" + "c" * 64
    with pytest.raises(ValueError, match="variable_mapping_candidate_source_feedback"):
        _verified_feedback_pairs(feedback=feedback,
            experience=experience, score_examples=score_examples,
            task_digest="sha256:" + "a" * 64,
            score_digest="sha256:" + "b" * 64)
