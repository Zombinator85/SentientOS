"""Independent held-out scorer for the four-arm binary-policy baseline.

This scorer accepts a frozen task roster and answer-free runner predictions.
It imports the reference interpreter only; it does not import acquisition,
query-selection, or candidate-execution code. It has no authority to sign or
publish receipts. A custodian must still run it behind the OS boundary and
bind its output to authenticated runner packets.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    TEXT_CANDIDATE_GRAMMAR,
    audit_text_candidate_minimum_depth,
    boolean_procedure_task_digest,
    score_boolean_procedure_cycle_task,
)


SCHEMA = "sentientos.binary_policy_history_baseline_score:v1"
ARMS = ("no-history", "static-relevant", "cumulative-relevant",
    "irrelevant-history")
GENERATIONS = 3
TASKS_PER_GENERATION = 6
REQUIRED_DEPTHS = (1, 2, 3)
DEPTHS_PER_GENERATION = 2
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")


class BaselineScoreError(ValueError):
    """The private roster or runner responses violate the scoring contract."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _check_inputs(*, cohort: Mapping[str, Any],
        responses_by_arm: Mapping[str, Sequence[Mapping[str, Any]]]
        ) -> tuple[list[dict[str, Any]], dict[str, list[Mapping[str, Any]]]]:
    expected_cohort = {"schema_version", "cohort_id", "protocol_digest",
        "tasks"}
    expected_responses = set(ARMS)
    if (not isinstance(cohort, Mapping) or set(cohort) != expected_cohort
            or cohort.get("schema_version")
                != "sentientos.binary_policy_history_baseline_cohort:v1"
            or not isinstance(cohort.get("cohort_id"), str)
            or not cohort["cohort_id"]
            or not isinstance(cohort.get("protocol_digest"), str)
            or _DIGEST.fullmatch(cohort["protocol_digest"]) is None
            or not isinstance(cohort.get("tasks"), list)
            or len(cohort["tasks"]) != GENERATIONS * TASKS_PER_GENERATION
            or not isinstance(responses_by_arm, Mapping)
            or set(responses_by_arm) != expected_responses):
        raise BaselineScoreError("baseline_score_input_invalid")

    tasks: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_contexts: set[str] = set()
    seen_inputs: set[str] = set()
    depth_counts = {generation: {depth: 0 for depth in REQUIRED_DEPTHS}
        for generation in range(GENERATIONS)}
    for index, raw_task in enumerate(cohort["tasks"]):
        if not isinstance(raw_task, Mapping):
            raise BaselineScoreError("baseline_score_task_invalid")
        task = dict(raw_task)
        generation = index // TASKS_PER_GENERATION
        task_id = task.get("task_id")
        context_id = task.get("recurrence_context_id")
        try:
            boolean_procedure_task_digest(task=task)
            depth = audit_text_candidate_minimum_depth(task=task)
        except (TypeError, ValueError) as exc:
            raise BaselineScoreError("baseline_score_task_invalid") from exc
        if (not isinstance(task_id, str) or task_id in seen_ids
                or not isinstance(context_id, str)
                or context_id in seen_contexts
                or depth.get("minimum_depth_verified") is not True
                or depth.get("grammar_id") != TEXT_CANDIDATE_GRAMMAR
                or task.get("input_type") != "text"
                or len(task.get("program", [])) not in REQUIRED_DEPTHS):
            raise BaselineScoreError("baseline_score_task_depth_or_identity_invalid")
        actual_depth = len(task["program"])
        if actual_depth not in depth_counts[generation]:
            raise BaselineScoreError("baseline_score_task_depth_invalid")
        depth_counts[generation][actual_depth] += 1
        seen_ids.add(task_id)
        seen_contexts.add(context_id)
        for row in task["probe_rows"]:
            input_digest = _digest({"input_type": task["input_type"],
                "input": row["input"]})
            if input_digest in seen_inputs:
                raise BaselineScoreError("baseline_score_cross_task_input_overlap")
            seen_inputs.add(input_digest)
        tasks.append(task)

    expected_depth_counts = {depth: DEPTHS_PER_GENERATION
        for depth in REQUIRED_DEPTHS}
    if any(counts != expected_depth_counts
            for counts in depth_counts.values()):
        raise BaselineScoreError("baseline_score_depth_balance_invalid")

    responses: dict[str, list[Mapping[str, Any]]] = {}
    for arm in ARMS:
        values = responses_by_arm[arm]
        if (not isinstance(values, Sequence)
                or isinstance(values, (str, bytes, bytearray))
                or len(values) != len(tasks)
                or any(not isinstance(value, Mapping) for value in values)):
            raise BaselineScoreError("baseline_score_response_roster_invalid")
        responses[arm] = list(values)
    return tasks, responses


def score_baseline(*, cohort: Mapping[str, Any],
        responses_by_arm: Mapping[str, Sequence[Mapping[str, Any]]]
        ) -> dict[str, Any]:
    """Score all four arms against the same held-out task roster.

    The input cohort contains answer-bearing task programs and must remain in
    the oracle custody domain. Responses contain predictions only. The result
    returns aggregate outcomes and commitments, never reference answer values.
    """
    tasks, responses = _check_inputs(cohort=cohort,
        responses_by_arm=responses_by_arm)
    scores: dict[str, list[dict[str, Any]]] = {}
    task_digests = [boolean_procedure_task_digest(task=task) for task in tasks]
    for arm in ARMS:
        arm_scores = []
        for task, response in zip(tasks, responses[arm], strict=True):
            try:
                score = score_boolean_procedure_cycle_task(task=task,
                    response=response)
            except (TypeError, ValueError) as exc:
                raise BaselineScoreError("baseline_score_response_invalid") from exc
            arm_scores.append(score)
        scores[arm] = arm_scores

    rows: list[dict[str, Any]] = []
    for arm in ARMS:
        for index, score in enumerate(scores[arm]):
            generation = index // TASKS_PER_GENERATION
            rows.append({"arm": arm, "generation": generation,
                "task_digest": task_digests[index],
                "response_digest": score["response_digest"],
                "score_digest": score["score_digest"],
                "heldout_probe_count": score["heldout_probe_count"],
                "heldout_outcomes": score["outcomes_by_role"]["heldout"],
                "qualification_outcomes": score["outcomes_by_role"][
                    "qualification"]})

    semantic = {
        "schema_version": SCHEMA,
        "cohort_id": cohort["cohort_id"],
        "protocol_digest": cohort["protocol_digest"],
        "arm_ids": list(ARMS),
        "generation_count": GENERATIONS,
        "task_count_per_generation": TASKS_PER_GENERATION,
        "task_roster_digest": _digest(task_digests),
        "depths_per_generation": {str(generation): {
            str(depth): DEPTHS_PER_GENERATION for depth in REQUIRED_DEPTHS}
            for generation in range(GENERATIONS)},
        "task_scores": rows,
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}
