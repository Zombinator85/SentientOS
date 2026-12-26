"""Experimental adapter joining verified method history to binary queries.

The adapter uses the existing evidence-bound strategy selector and the
existing deterministic binary-query executor. Strategy IDs are the executor's
versioned query-policy IDs themselves; this module adds no registry,
qualification authority, persistence, or answer access.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    select_binary_output_match_query,
)
from work.acquisition_strategy_history_ablation import (
    select_experiment_acquisition_strategy,
)

_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_POLICY_IDS = {QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT}
_SCHEMA = "sentientos.binary_policy_history_selected_query:v1"


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def binary_policy_procedure_archive_digest(
        candidates: Sequence[Mapping[str, Any]]) -> str:
    """Return the binary executor's exact candidate-set archive digest."""
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes, bytearray))
            or not candidates
            or any(not isinstance(candidate, Mapping)
                or not isinstance(candidate.get("candidate_digest"), str)
                or _DIGEST.fullmatch(candidate["candidate_digest"]) is None
                for candidate in candidates)):
        raise ValueError("binary_policy_history_candidate_archive_invalid")
    candidate_digests = [candidate["candidate_digest"]
        for candidate in candidates]
    if len(set(candidate_digests)) != len(candidate_digests):
        raise ValueError("binary_policy_history_candidate_archive_invalid")
    return _digest(sorted(candidate_digests))


def select_binary_query_policy_from_verified_history(*,
        candidates: Sequence[Mapping[str, Any]],
        probe_pool: Sequence[Mapping[str, Any]],
        task_profile_digest: str,
        strategy_revision_digests: Mapping[str, str],
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        history_task_profile_digests: Sequence[str] | None = None,
        history_procedure_archive_digests: Sequence[str] | None = None,
        default_strategy_id: str = QUERY_POLICY_MAX_ENTROPY,
        minimum_observations_per_strategy: int = 2,
        max_program_evaluations: int = 65_536,
        event_observer: Any = None) -> dict[str, Any]:
    """Select and execute one query policy under an exact verified history.

    ``strategy_revision_digests`` must bind exactly the two policy IDs
    supported by the executor. Every selected ID is passed unchanged to the
    executor. The procedure archive digest is computed from the candidate
    digest set and checked against the executor's query receipt. Empty history
    is supported and yields the declared fixed fallback after the inventory
    verifier attests the empty roster.

    The return value is an answer-free query-selection receipt. It performs
    neither evaluator feedback, qualification, held-out scoring, nor
    persistence; callers must account for the query's candidate/probe
    evaluations and retain independent evidence for later outcomes.
    """
    if (not isinstance(strategy_revision_digests, Mapping)
            or set(strategy_revision_digests) != _POLICY_IDS
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in strategy_revision_digests.values())
            or not isinstance(default_strategy_id, str)
            or default_strategy_id not in _POLICY_IDS
            or not isinstance(task_profile_digest, str)
            or _DIGEST.fullmatch(task_profile_digest) is None
            or (history_task_profile_digests is not None
                and (not isinstance(history_task_profile_digests, Sequence)
                    or isinstance(history_task_profile_digests,
                        (str, bytes, bytearray))
                    or not history_task_profile_digests
                    or len(set(history_task_profile_digests))
                        != len(history_task_profile_digests)
                    or any(not isinstance(value, str)
                        or _DIGEST.fullmatch(value) is None
                        for value in history_task_profile_digests)))
            or (history_procedure_archive_digests is not None
                and (not isinstance(history_procedure_archive_digests, Sequence)
                    or isinstance(history_procedure_archive_digests,
                        (str, bytes, bytearray))
                    or not history_procedure_archive_digests
                    or any(not isinstance(value, str)
                        or _DIGEST.fullmatch(value) is None
                        for value in history_procedure_archive_digests)
                    or len(set(history_procedure_archive_digests))
                        != len(history_procedure_archive_digests)))
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes, bytearray))
            or not isinstance(probe_pool, Sequence)
            or isinstance(probe_pool, (str, bytes, bytearray))
            or not isinstance(history_records, Sequence)
            or isinstance(history_records, (str, bytes, bytearray))
            or type(minimum_observations_per_strategy) is not int
            or minimum_observations_per_strategy < 2
            or type(max_program_evaluations) is not int
            or max_program_evaluations < 1
            or (event_observer is not None and not callable(event_observer))):
        raise ValueError("binary_policy_history_selection_input_invalid")

    procedure_archive_digest = binary_policy_procedure_archive_digest(
        candidates)
    selection = select_experiment_acquisition_strategy(
        strategy_revision_digests=dict(strategy_revision_digests),
        default_strategy_id=default_strategy_id,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        history_task_profile_digests=(
            list(history_task_profile_digests)
            if history_task_profile_digests is not None else None),
        history_procedure_archive_digests=(
            list(history_procedure_archive_digests)
            if history_procedure_archive_digests is not None else None),
        minimum_observations_per_strategy=minimum_observations_per_strategy,
        event_observer=event_observer)
    selected_id = selection["selected_strategy_id"]
    if selected_id not in _POLICY_IDS:
        raise ValueError("binary_policy_history_selection_policy_invalid")
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probe_pool,
        max_program_evaluations=max_program_evaluations,
        query_policy_id=selected_id)
    if query["candidate_digest_set_digest"] != procedure_archive_digest:
        raise ValueError("binary_policy_history_candidate_archive_mismatch")
    semantic = {
        "schema_version": _SCHEMA,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "strategy_revision_digests": dict(strategy_revision_digests),
        "selected_strategy_id": selected_id,
        "selected_strategy_revision_digest": strategy_revision_digests[
            selected_id],
        "history_selection_record": selection,
        "query": query,
        "selection_work_units": selection["selection_work_units"],
        "history_records_scanned": selection["history_records_scanned"],
        "outcome_receipt_rechecks": selection["outcome_receipt_rechecks"],
        "history_inventory_receipt_rechecks": selection[
            "history_inventory_receipt_rechecks"],
        "candidate_probe_evaluations": query[
            "program_probe_evaluations"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "feedback_applied": False,
        "qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    if history_procedure_archive_digests is not None:
        semantic["history_procedure_archive_digests"] = sorted(
            history_procedure_archive_digests)
    return {**semantic, "selection_receipt_digest": _digest(semantic)}


def verify_binary_query_policy_history_selection(*,
        selection_receipt: Mapping[str, Any],
        **selection_inputs: Any) -> dict[str, Any]:
    """Re-run history checks and query selection against one saved receipt."""
    if (not isinstance(selection_receipt, Mapping)
            or not isinstance(selection_inputs, Mapping)):
        raise ValueError("binary_policy_history_selection_receipt_invalid")
    expected = select_binary_query_policy_from_verified_history(
        **selection_inputs)
    if dict(selection_receipt) != expected:
        raise ValueError("binary_policy_history_selection_replay_mismatch")
    return {
        "schema_version":
            "sentientos.binary_policy_history_selection_verification:v1",
        "selection_receipt_digest": expected["selection_receipt_digest"],
        "history_selection_replayed": True,
        "query_policy_binding_replayed": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
