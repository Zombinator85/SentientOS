"""Score synthetic or governed outputs for the independent transfer plan."""
from __future__ import annotations

import json
import re
from typing import Any, Mapping

from work.build_ordinary_chat_independent_transfer_plan import (
    ARMS, SESSIONS, TIERS, _canonical_digest, build_plan,
)
from sentientos.local_model_authority import digest_payload


_HEX_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{64}")
_FIXTURE_RUN_SCHEMA = "sentientos.ordinary_chat_independent_transfer_run_fixture:v1"
_EXECUTION_RUN_SCHEMA = "sentientos.ordinary_chat_independent_transfer_run:v1"


def _trial_key(row: Mapping[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("task_id")), str(row.get("session")),
        str(row.get("arm")))


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate_json_key")
        value[key] = item
    return value


def _reject_json_constant(value: str) -> None:
    raise ValueError("nonfinite_json_number")


def _parse_answers(raw: Any, expected_count: int) -> tuple[bool, list[int | None] | None]:
    if not isinstance(raw, str):
        return False, None
    try:
        payload = json.loads(raw, object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, TypeError, ValueError, RecursionError):
        return False, None
    if (not isinstance(payload, dict) or set(payload) != {"answers"}
            or not isinstance(payload["answers"], list)
            or len(payload["answers"]) != expected_count
            or any(answer is not None and type(answer) is not int
                for answer in payload["answers"])):
        return False, None
    return True, payload["answers"]


def _outcome_counts(outcomes: list[str]) -> dict[str, int]:
    return {name: outcomes.count(name) for name in (
        "correct", "wrong", "abstained", "invalid_output", "missing")}


def _paired_difference(left: Mapping[str, Any], right: Mapping[str, Any],
        field: str) -> int | None:
    if left.get("status") != "completed" or right.get("status") != "completed":
        return None
    return int(left[field]) - int(right[field])


def score_run(plan: Mapping[str, Any], scoring_key: Mapping[str, Any],
        run: Mapping[str, Any]) -> dict[str, Any]:
    """Score a complete or interrupted run without conflating answer classes.

    This checks plan/key lineage and the trial schedule. The future inference
    runner must separately validate model identity, prompt digests, history
    selection, and governed invocation receipts before passing a run here.
    """
    is_v3_plan = (isinstance(plan, Mapping) and plan.get("schema") ==
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3")
    expected_plan_schema = (
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v3"
        if is_v3_plan else
        "sentientos.ordinary_chat_independent_transfer_plan_draft:v2")
    expected_key_schema = (
        "sentientos.ordinary_chat_independent_transfer_scoring_key:v2"
        if is_v3_plan else
        "sentientos.ordinary_chat_independent_transfer_scoring_key:v1")
    if (not isinstance(plan, Mapping) or not isinstance(scoring_key, Mapping)
            or not isinstance(run, Mapping)
            or plan.get("schema") != expected_plan_schema
            or plan.get("status") != "cpu_design_only_not_frozen"
            or scoring_key.get("schema") != expected_key_schema
            or run.get("schema") not in {_FIXTURE_RUN_SCHEMA, _EXECUTION_RUN_SCHEMA}
            or run.get("plan_digest") != _canonical_digest(plan)
            or plan.get("private_scoring_key_digest") != _canonical_digest(scoring_key)):
        raise ValueError("plan, scoring key, or run identity is invalid")
    if is_v3_plan:
        source_precommit = plan.get("source_precommit")
        if (not isinstance(source_precommit, Mapping)
                or scoring_key.get("source_precommit_digest")
                    != source_precommit.get("receipt_digest")
                or plan.get("source_precommit_verified_before_target_generation")
                    is not True
                or run.get("source_precommit_digest")
                    != source_precommit.get("receipt_digest")):
            raise ValueError("plan, scoring key, and run source precommit differ")
    if run.get("schema") == _EXECUTION_RUN_SCHEMA:
        if (run.get("inference_performed") is not True
                or any(not isinstance(run.get(name), str)
                    or _HEX_DIGEST.fullmatch(run[name]) is None
                    for name in ("owner_preflight_digest",
                        "invocation_receipt_validation_digest"))):
            raise ValueError("execution run lacks preflight and receipt-validation bindings")
        execution_trials = run.get("trials")
        if not isinstance(execution_trials, list):
            raise ValueError("execution run trial receipt bindings are invalid")
        receipt_bindings = []
        for trial in execution_trials:
            if (not isinstance(trial, Mapping)
                    or not isinstance(trial.get("receipt_id"), str)
                    or not trial["receipt_id"]
                    or not isinstance(trial.get("receipt_digest"), str)
                    or _HEX_DIGEST.fullmatch(trial["receipt_digest"]) is None
                    or not isinstance(trial.get("receipt_output_digest"), str)
                    or _HEX_DIGEST.fullmatch(trial["receipt_output_digest"]) is None
                    or not isinstance(trial.get("raw_output"), str)
                    or trial["receipt_output_digest"]
                        != digest_payload({"output": trial["raw_output"]})):
                raise ValueError("execution run trial receipt bindings are invalid")
            receipt_bindings.append({"receipt_id": trial["receipt_id"],
                "receipt_digest": trial["receipt_digest"],
                "receipt_output_digest": trial["receipt_output_digest"]})
        if len({item["receipt_id"] for item in receipt_bindings}) != len(receipt_bindings):
            raise ValueError("execution run reuses a trial receipt ID")
        if (run["invocation_receipt_validation_digest"]
                != _canonical_digest(receipt_bindings)):
            raise ValueError("execution receipt digest does not bind scored trial receipts and outputs")

    seed = scoring_key.get("seed")
    if type(seed) is not int:
        raise ValueError("scoring key seed is invalid")
    support_status = plan.get("support_evidence_status")
    if support_status == "synthetic_fixture_only_not_score_bound":
        source_supports = None
    elif support_status == "source_claims_supplied_not_authenticated":
        source_supports = []
        for task in plan.get("tasks", []):
            binding = task.get("support_record_binding")
            if not isinstance(binding, Mapping):
                raise ValueError("source-bound plan lacks its task record binding")
            source_supports.append({**dict(binding),
                "examples": task.get("support_examples")})
    else:
        raise ValueError("plan support-evidence status is invalid")
    exposure_status = plan.get("prior_exposure_inventory_status")
    exposure_inputs = (plan.get("prior_exposure_inputs")
        if exposure_status != "not_supplied" else None)
    rebuilt_plan, rebuilt_key = build_plan(seed, source_supports=source_supports,
        prior_exposure_inputs=exposure_inputs,
        prior_exposure_source_manifest=plan.get(
            "prior_exposure_source_manifest"))
    if is_v3_plan:
        rebuilt_key = dict(rebuilt_key)
        rebuilt_key["schema"] = expected_key_schema
        rebuilt_key["source_precommit_digest"] = plan[
            "source_precommit"]["receipt_digest"]
        rebuilt_plan = dict(rebuilt_plan)
        rebuilt_plan["schema"] = expected_plan_schema
        rebuilt_plan["source_precommit"] = dict(plan["source_precommit"])
        rebuilt_plan["source_precommit_verified_before_target_generation"] = True
        rebuilt_plan["private_scoring_key_digest"] = _canonical_digest(rebuilt_key)
    if dict(plan) != rebuilt_plan or dict(scoring_key) != rebuilt_key:
        raise ValueError("plan or scoring key differs from deterministic construction")

    expected_order = [(_trial_key(item)) for item in plan["trial_order"]]
    task_ids = [row["task_id"] for row in plan["tasks"]]
    private_by_id = {row["task_id"]: row for row in scoring_key["tasks"]}
    raw_trials = run.get("trials")
    if not isinstance(raw_trials, list) or len(raw_trials) > len(expected_order):
        raise ValueError("run trial collection is invalid")
    actual_order = []
    by_key: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    for trial in raw_trials:
        if not isinstance(trial, Mapping):
            raise ValueError("run trial row is invalid")
        key = _trial_key(trial)
        if key not in expected_order or key in by_key:
            raise ValueError("run contains an unexpected or duplicate trial")
        by_key[key] = trial
        actual_order.append(key)
    expected_subsequence = [key for key in expected_order if key in by_key]
    if actual_order != expected_subsequence:
        raise ValueError("run trial order differs from the frozen schedule")

    per_trial: dict[tuple[str, str, str], dict[str, Any]] = {}
    per_probe: dict[tuple[str, str, str], dict[str, list[dict[str, Any]]]] = {}
    total_outcomes: list[str] = []
    for task_id in task_ids:
        private_task = private_by_id[task_id]
        expected_by_session = private_task["expected_outputs"]
        task_plan = next(row for row in plan["tasks"] if row["task_id"] == task_id)
        for session in SESSIONS:
            for arm in ARMS:
                key = (task_id, session, arm)
                trial = by_key.get(key)
                raw = trial.get("raw_output") if trial is not None else None
                expected_flat = [answer for tier in TIERS
                    for answer in expected_by_session[session][tier]]
                valid, answers = _parse_answers(raw, len(expected_flat))
                probe_outcomes = []
                index = 0
                for tier in TIERS:
                    probes = task_plan["probe_inputs"][session][tier]
                    tier_rows = []
                    for probe in probes:
                        if trial is None:
                            outcome, answer = "missing", None
                        elif not valid or answers is None:
                            outcome, answer = "invalid_output", None
                        else:
                            answer = answers[index]
                            outcome = ("abstained" if answer is None else
                                "correct" if answer == expected_flat[index] else "wrong")
                        tier_rows.append({"probe_input": probe, "answer": answer,
                            "outcome": outcome})
                        probe_outcomes.append(tier_rows[-1])
                        total_outcomes.append(outcome)
                        index += 1
                    per_probe.setdefault(key, {})[tier] = tier_rows
                counts = _outcome_counts([row["outcome"] for row in probe_outcomes])
                per_trial[key] = {
                    "task_id": task_id, "session": session, "arm": arm,
                    "status": ("missing" if trial is None else
                        "completed" if valid else "invalid_output"),
                    "strict_json_valid": bool(valid),
                    "denominator": len(probe_outcomes),
                    "scoreable_probe_count": len(probe_outcomes) if valid else 0,
                    "answered_count": counts["correct"] + counts["wrong"],
                    "coverage": ((counts["correct"] + counts["wrong"])
                        / len(probe_outcomes) if valid else None),
                    "selective_accuracy": (counts["correct"]
                        / (counts["correct"] + counts["wrong"])
                        if counts["correct"] + counts["wrong"] else None),
                    **counts,
                    "probe_outcomes": probe_outcomes,
                }

    task_session_contrasts = []
    for task_id in task_ids:
        for session in SESSIONS:
            rows = {arm: per_trial[(task_id, session, arm)] for arm in ARMS}
            task_session_contrasts.append({
                "task_id": task_id,
                "session": session,
                "derived_minus_sham_correct": _paired_difference(
                    rows["derived_rule"], rows["sham_rule"], "correct"),
                "derived_minus_raw_correct": _paired_difference(
                    rows["derived_rule"], rows["raw_history"], "correct"),
                "derived_minus_empty_correct": _paired_difference(
                    rows["derived_rule"], rows["empty_history"], "correct"),
                "derived_minus_sham_answered": _paired_difference(
                    rows["derived_rule"], rows["sham_rule"], "answered_count"),
                "all_arms_present": all(rows[arm]["status"] != "missing" for arm in ARMS),
                "all_arms_scoreable": all(rows[arm]["status"] == "completed"
                    for arm in ARMS),
            })

    replication_by_session = []
    for session in SESSIONS:
        paired = [row for row in task_session_contrasts if row["session"] == session]
        scoreable_pairs = [row for row in paired
            if row["derived_minus_sham_correct"] is not None]
        positive_tasks = [row["task_id"] for row in scoreable_pairs
            if row["derived_minus_sham_correct"] > 0]
        complete = len(scoreable_pairs) == len(task_ids)
        replication_by_session.append({
            "session": session,
            "scoreable_task_pair_count": len(scoreable_pairs),
            "positive_derived_minus_sham_task_ids": positive_tasks,
            "status": "evaluated" if complete else "incomplete",
            "two_of_three_task_criterion_met": complete and len(positive_tasks) >= 2,
        })
    replication_complete = all(row["status"] == "evaluated"
        for row in replication_by_session)

    tier_summaries = []
    for task_id in task_ids:
        for session in SESSIONS:
            for arm in ARMS:
                key = (task_id, session, arm)
                for tier in TIERS:
                    rows = per_probe[key][tier]
                    counts = _outcome_counts([row["outcome"] for row in rows])
                    tier_summaries.append({"task_id": task_id, "session": session,
                        "arm": arm, "tier": tier, "denominator": len(rows), **counts})

    return {
        "schema": "sentientos.ordinary_chat_independent_transfer_score:v1",
        "run_input_schema": run["schema"],
        "plan_digest": _canonical_digest(plan),
        "scoring_key_digest": _canonical_digest(scoring_key),
        "planned_call_count": len(expected_order),
        "completed_call_count": len(by_key),
        "missing_call_count": len(expected_order) - len(by_key),
        "outcome_counts": _outcome_counts(total_outcomes),
        "trial_summaries": [per_trial[key] for key in expected_order],
        "tier_summaries": tier_summaries,
        "task_session_contrasts": task_session_contrasts,
        "replication_assessment": {
            "schema": "sentientos.ordinary_chat_transfer_descriptive_replication:v1",
            "session_assessments": replication_by_session,
            "status": "evaluated" if replication_complete else "incomplete",
            "two_of_three_tasks_in_both_sessions_criterion_met": (
                replication_complete and all(row["two_of_three_task_criterion_met"]
                    for row in replication_by_session)),
            "statistical_significance_claimed": False,
        },
        "learning_established": False,
        "execution_evidence_posture": (
            "synthetic_cpu_scoring_fixture_only" if run["schema"] == _FIXTURE_RUN_SCHEMA
            else "trial_receipt_and_output_digests_bound_to_validation_digest_but_receipts_not_authenticated_by_scorer"),
    }
