"""Answer-free per-task acquisition loop for binary-policy history pilots.

The caller must validate the history-selected query policy before invoking
this kernel. Feedback is limited to whether the target output matched one
candidate's prediction; this module never receives a target output value.
Oracle qualification and held-out scoring remain separate operations.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    apply_binary_output_match_feedback,
    select_binary_output_match_query,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}\Z")
_POLICY_IDS = {QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT}
_ACQUISITION_SCHEMA = (
    "sentientos.binary_policy_history_task_acquisition:v1")
_SESSION_SCHEMA = (
    "sentientos.binary_policy_history_task_acquisition_session:v1")
_FEEDBACK_EVIDENCE_TYPE = "binary_output_match_feedback_ledger"


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _feedback_proof(*, evidence_ref: Mapping[str, Any],
        expected_bindings: Mapping[str, Any], verifier: Any) -> None:
    if (not isinstance(evidence_ref, Mapping)
            or set(evidence_ref) != {"evidence_id", "evidence_digest",
                "evidence_type"}
            or not isinstance(evidence_ref.get("evidence_id"), str)
            or not evidence_ref["evidence_id"]
            or not _valid_digest(evidence_ref.get("evidence_digest"))
            or evidence_ref.get("evidence_type") != _FEEDBACK_EVIDENCE_TYPE
            or not callable(verifier)):
        raise ValueError("binary_policy_acquisition_feedback_ref_invalid")
    proof = verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=dict(expected_bindings))
    if (not isinstance(proof, Mapping)
            or set(proof) != {"evidence_id", "evidence_digest", "verified",
                "bindings"}
            or proof.get("evidence_id") != evidence_ref["evidence_id"]
            or proof.get("evidence_digest") != evidence_ref["evidence_digest"]
            or proof.get("verified") is not True
            or proof.get("bindings") != dict(expected_bindings)):
        raise ValueError("binary_policy_acquisition_feedback_unverified")


def _session_digest(value: Mapping[str, Any]) -> str:
    return _digest_response({key: item for key, item in value.items()
        if key != "session_digest"})


def _seal_session(value: Mapping[str, Any]) -> dict[str, Any]:
    semantic = {key: item for key, item in value.items()
        if key != "session_digest"}
    return {**semantic, "session_digest": _digest_response(semantic)}


def _validated_session(*, session: Mapping[str, Any]) -> dict[str, Any]:
    fields = {"schema_version", "task_digest", "task_family_id",
        "procedure_archive_digest", "policy_selection_receipt_digest",
        "selected_query_policy_id", "initial_candidate_count",
        "current_candidates", "remaining_probe_pool", "feedback_records",
        "seen_evidence_ids", "query_selection_program_probe_evaluations",
        "feedback_filter_program_evaluations", "feedback_label_limit",
        "status", "pending_query", "response", "session_digest"}
    if (not isinstance(session, Mapping) or set(session) != fields
            or session.get("schema_version") != _SESSION_SCHEMA
            or any(not _valid_digest(session.get(key)) for key in (
                "task_digest", "procedure_archive_digest",
                "policy_selection_receipt_digest", "session_digest"))
            or not isinstance(session.get("task_family_id"), str)
            or not session["task_family_id"]
            or session.get("selected_query_policy_id") not in _POLICY_IDS
            or type(session.get("initial_candidate_count")) is not int
            or session["initial_candidate_count"] < 1
            or not isinstance(session.get("current_candidates"), list)
            or not session["current_candidates"]
            or any(not isinstance(row, Mapping)
                or row.get("task_family_id") != session["task_family_id"]
                for row in session["current_candidates"])
            or not isinstance(session.get("remaining_probe_pool"), list)
            or any(not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"}
                for row in session["remaining_probe_pool"])
            or not isinstance(session.get("feedback_records"), list)
            or not isinstance(session.get("seen_evidence_ids"), list)
            or any(not isinstance(value, str) or not value
                for value in session["seen_evidence_ids"])
            or len(set(session["seen_evidence_ids"]))
                != len(session["seen_evidence_ids"])
            or type(session.get("query_selection_program_probe_evaluations"))
                is not int
            or session["query_selection_program_probe_evaluations"] < 0
            or type(session.get("feedback_filter_program_evaluations"))
                is not int
            or session["feedback_filter_program_evaluations"] < 0
            or type(session.get("feedback_label_limit")) is not int
            or session["feedback_label_limit"] < 0
            or session.get("status") not in {
                "ready", "awaiting_feedback", "candidate", "abstained"}
            or session.get("session_digest") != _session_digest(session)):
        raise ValueError("binary_policy_acquisition_session_invalid")
    pending = session["pending_query"]
    if ((session["status"] == "awaiting_feedback") != (pending is not None)
            or (pending is not None and (not isinstance(pending, Mapping)
                or set(pending) != {"query", "selected_probe"}
                or not isinstance(pending.get("query"), Mapping)
                or not isinstance(pending.get("selected_probe"), Mapping)
                or set(pending["selected_probe"]) != {"probe_id", "input"}))):
        raise ValueError("binary_policy_acquisition_session_phase_invalid")
    response = session["response"]
    if ((session["status"] in {"candidate", "abstained"})
            != (response is not None)):
        raise ValueError("binary_policy_acquisition_session_phase_invalid")
    return dict(session)


def begin_binary_policy_history_acquisition_session(*, task_digest: str,
        task_family_id: str,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        selected_query_policy_id: str,
        policy_selection_receipt_digest: str,
        max_feedback_labels: int | None = None) -> dict[str, Any]:
    """Create JSON-safe, restartable state for one answer-free acquisition.

    A supervisor may persist this state between isolated runner invocations.
    It contains only candidates, authorized acquisition probes, and binary
    feedback evidence. The outer custodian still owns the oracle and must
    independently verify the final acquisition receipt and score the result.
    """
    if (not _valid_digest(task_digest)
            or not isinstance(task_family_id, str) or not task_family_id
            or not _valid_digest(policy_selection_receipt_digest)
            or not isinstance(selected_query_policy_id, str)
            or selected_query_policy_id not in _POLICY_IDS
            or (max_feedback_labels is not None
                and (type(max_feedback_labels) is not int
                    or max_feedback_labels < 0))):
        raise ValueError("binary_policy_acquisition_input_invalid")
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes, bytearray))
            or not candidates
            or any(not isinstance(candidate, Mapping)
                or candidate.get("task_family_id") != task_family_id
                for candidate in candidates)):
        raise ValueError("binary_policy_acquisition_candidates_invalid")
    archive_digest = binary_policy_procedure_archive_digest(candidates)
    if (not isinstance(acquisition_probe_pool, Sequence)
            or isinstance(acquisition_probe_pool, (str, bytes, bytearray))
            or not acquisition_probe_pool
            or any(not isinstance(row, Mapping)
                or set(row) != {"probe_id", "input"}
                for row in acquisition_probe_pool)):
        raise ValueError("binary_policy_acquisition_probe_pool_invalid")
    probes = [dict(row) for row in acquisition_probe_pool]
    probe_ids = [row["probe_id"] for row in probes]
    probe_inputs = [_digest_response(row["input"]) for row in probes]
    if (any(not isinstance(probe_id, str)
            or _IDENTIFIER.fullmatch(probe_id) is None for probe_id in probe_ids)
            or len(set(probe_ids)) != len(probe_ids)
            or len(set(probe_inputs)) != len(probe_inputs)):
        raise ValueError("binary_policy_acquisition_probe_pool_invalid")
    state = {
        "schema_version": _SESSION_SCHEMA,
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "procedure_archive_digest": archive_digest,
        "policy_selection_receipt_digest": policy_selection_receipt_digest,
        "selected_query_policy_id": selected_query_policy_id,
        "initial_candidate_count": len(candidates),
        "current_candidates": [dict(candidate) for candidate in candidates],
        "remaining_probe_pool": probes,
        "feedback_records": [],
        "seen_evidence_ids": [],
        "query_selection_program_probe_evaluations": 0,
        "feedback_filter_program_evaluations": 0,
        "feedback_label_limit": (len(probes) if max_feedback_labels is None
            else min(max_feedback_labels, len(probes))),
        "status": "ready",
        "pending_query": None,
        "response": None,
    }
    return _seal_session(state)


def advance_binary_policy_history_acquisition_session(*,
        session: Mapping[str, Any],
        feedback: Mapping[str, Any] | None = None,
        feedback_evidence_verifier: Callable[..., Mapping[str, Any]] | None = None
        ) -> dict[str, Any]:
    """Advance one isolated acquisition step and return a signed-bit request.

    Call once without feedback to obtain the next oracle request. After the
    oracle returns its one-bit receipt, call again with that receipt and a
    local verifier. The serialized session can be saved and reloaded between
    calls; no callable or target output value is part of the state.
    """
    state = _validated_session(session=session)
    if state["status"] in {"candidate", "abstained"}:
        if feedback is not None:
            raise ValueError("binary_policy_acquisition_session_terminal")
        return _session_step_result(state=state)
    pending = state["pending_query"]
    if pending is None:
        if feedback is not None:
            raise ValueError("binary_policy_acquisition_feedback_unexpected")
        unique_programs = {_digest_response(candidate["program"])
            for candidate in state["current_candidates"]}
        if len(unique_programs) == 1:
            state["status"] = "candidate"
            state["response"] = _session_response(state=state)
            state = _seal_session(state)
            return _session_step_result(state=state)
        if (not state["remaining_probe_pool"]
                or len(state["feedback_records"])
                    >= state["feedback_label_limit"]):
            state["status"] = "abstained"
            state["response"] = _session_response(state=state)
            state = _seal_session(state)
            return _session_step_result(state=state)
        query = select_binary_output_match_query(
            candidates=state["current_candidates"],
            probe_pool=state["remaining_probe_pool"],
            query_policy_id=state["selected_query_policy_id"])
        state["query_selection_program_probe_evaluations"] += (
            query["program_probe_evaluations"])
        if query["status"] == "candidate_unique":
            state["status"] = "candidate"
            state["response"] = _session_response(state=state)
            state = _seal_session(state)
            return _session_step_result(state=state)
        if query["status"] != "query_selected":
            state["status"] = "abstained"
            state["response"] = _session_response(state=state)
            state = _seal_session(state)
            return _session_step_result(state=state)
        selected_probe = next(row for row in state["remaining_probe_pool"]
            if row["probe_id"] == query["selected_probe_id"])
        state["pending_query"] = {"query": query,
            "selected_probe": dict(selected_probe)}
        state["status"] = "awaiting_feedback"
        state = _seal_session(state)
        return _session_step_result(state=state)

    if feedback is None:
        return _session_step_result(state=state)
    if (not isinstance(feedback, Mapping)
            or set(feedback) != {"target_output_matches_prediction",
                "evidence_ref"}
            or type(feedback.get("target_output_matches_prediction")) is not bool
            or not callable(feedback_evidence_verifier)):
        raise ValueError("binary_policy_acquisition_feedback_invalid")
    query = pending["query"]
    selected_probe = pending["selected_probe"]
    evidence_ref = feedback["evidence_ref"]
    if not isinstance(evidence_ref, Mapping):
        raise ValueError("binary_policy_acquisition_feedback_ref_invalid")
    evidence_id = evidence_ref.get("evidence_id")
    if evidence_id in state["seen_evidence_ids"]:
        raise ValueError("binary_policy_acquisition_feedback_reused")
    bindings = {
        "task_digest": state["task_digest"],
        "task_family_id": state["task_family_id"],
        "policy_selection_receipt_digest":
            state["policy_selection_receipt_digest"],
        "procedure_archive_digest": state["procedure_archive_digest"],
        "sequence_index": len(state["feedback_records"]),
        "query_digest": query["query_digest"],
        "candidate_digest_set_digest": query[
            "candidate_digest_set_digest"],
        "probe_pool_digest": query["probe_pool_digest"],
        "selected_probe_id": query["selected_probe_id"],
        "selected_probe_input_digest": query[
            "selected_probe_input_digest"],
        "target_output_matches_prediction":
            feedback["target_output_matches_prediction"],
        "binary_feedback_label_count": 1,
        "target_output_value_accessed": False,
        "authority": False,
    }
    _feedback_proof(evidence_ref=evidence_ref, expected_bindings=bindings,
        verifier=feedback_evidence_verifier)
    update = apply_binary_output_match_feedback(query=query,
        candidates=state["current_candidates"],
        probe_pool=state["remaining_probe_pool"],
        target_output_matches_prediction=(
            feedback["target_output_matches_prediction"]))
    survivors = set(update["survivor_candidate_digests"])
    current = [candidate for candidate in state["current_candidates"]
        if candidate["candidate_digest"] in survivors]
    if not current:
        raise ValueError("binary_policy_acquisition_feedback_eliminated_all")
    state["current_candidates"] = current
    state["remaining_probe_pool"] = [row
        for row in state["remaining_probe_pool"]
        if row["probe_id"] != query["selected_probe_id"]]
    state["feedback_records"].append({
        "query_digest": query["query_digest"],
        "update_digest": update["update_digest"],
        "evidence_ref": dict(evidence_ref),
        "candidate_count_after": len(current),
        "distinct_program_count_after": update[
            "distinct_program_count_after"],
    })
    state["seen_evidence_ids"].append(evidence_id)
    state["feedback_filter_program_evaluations"] += (
        update["feedback_filter_program_evaluations"])
    state["pending_query"] = None
    state["status"] = "ready"
    state = _seal_session(state)
    return advance_binary_policy_history_acquisition_session(session=state)


def _session_response(*, state: Mapping[str, Any]) -> dict[str, Any]:
    unique_programs = {_digest_response(candidate["program"])
        for candidate in state["current_candidates"]}
    if len(unique_programs) == 1:
        representative = min(state["current_candidates"],
            key=lambda candidate: candidate["candidate_digest"])
        candidate_program = [dict(operation)
            for operation in representative["program"]]
        status = "candidate"
    else:
        candidate_program = None
        status = "abstained"
    return {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": state["task_digest"], "status": status,
        "candidate_program": candidate_program}


def _session_step_result(*, state: Mapping[str, Any]) -> dict[str, Any]:
    request = None
    if state["pending_query"] is not None:
        pending = state["pending_query"]
        query = pending["query"]
        request = {
            "schema_version":
                "sentientos.binary_policy_history_feedback_request:v1",
            "task_digest": state["task_digest"],
            "task_family_id": state["task_family_id"],
            "policy_selection_receipt_digest":
                state["policy_selection_receipt_digest"],
            "procedure_archive_digest": state["procedure_archive_digest"],
            "candidate_digest_set_digest": query[
                "candidate_digest_set_digest"],
            "probe_pool_digest": query["probe_pool_digest"],
            "query": query,
            "selected_probe": dict(pending["selected_probe"]),
            "answer_values_recorded": False,
            "authority": False,
        }
    response = state["response"]
    receipt = None
    if response is not None:
        receipt_semantic = {
            "schema_version": _ACQUISITION_SCHEMA,
            "task_digest": state["task_digest"],
            "task_family_id": state["task_family_id"],
            "procedure_archive_digest": state["procedure_archive_digest"],
            "policy_selection_receipt_digest":
                state["policy_selection_receipt_digest"],
            "selected_query_policy_id": state["selected_query_policy_id"],
            "initial_candidate_count": state["initial_candidate_count"],
            "final_candidate_count": len(state["current_candidates"]),
            "feedback_label_count": len(state["feedback_records"]),
            "query_selection_program_probe_evaluations": state[
                "query_selection_program_probe_evaluations"],
            "feedback_filter_program_evaluations": state[
                "feedback_filter_program_evaluations"],
            "remaining_probe_count": len(state["remaining_probe_pool"]),
            "feedback_records": state["feedback_records"],
            "response_digest": _digest_response(response),
            "candidate_program_digest": (
                _digest_response(response["candidate_program"])
                if response["candidate_program"] is not None else None),
            "qualification_performed": False,
            "heldout_answers_accessed": False,
            "target_output_values_accessed": False,
            "persistent_write_performed": False,
            "authority": False,
        }
        receipt = {**receipt_semantic,
            "acquisition_digest": _digest_response(receipt_semantic)}
    return {"session": dict(state), "feedback_request": request,
        "response": dict(response) if response is not None else None,
        "acquisition_receipt": receipt}


def acquire_binary_policy_history_task(*, task_digest: str,
        task_family_id: str,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        selected_query_policy_id: str,
        policy_selection_receipt_digest: str,
        feedback_provider: Callable[[Mapping[str, Any]], Mapping[str, Any]],
        feedback_evidence_verifier: Callable[..., Mapping[str, Any]],
        max_feedback_labels: int | None = None
        ) -> dict[str, Any]:
    """Acquire one procedure from one-bit oracle feedback.

    ``feedback_provider`` receives the selected probe and candidate-output
    query. It may return only the match Boolean and an evidence reference; raw
    target outputs or answer labels are rejected. The verifier must check the
    evidence against every binding supplied by this function.

    The candidate list must already be restricted to the task's family and
    bound to the fixed shared archive by the caller. The returned response is
    suitable for the independent program scorer. This function performs no
    qualification, held-out scoring, signing, persistence, or OS isolation.
    """
    if (not callable(feedback_provider)
            or not callable(feedback_evidence_verifier)):
        raise ValueError("binary_policy_acquisition_input_invalid")
    step = advance_binary_policy_history_acquisition_session(
        session=begin_binary_policy_history_acquisition_session(
            task_digest=task_digest, task_family_id=task_family_id,
            candidates=candidates, acquisition_probe_pool=acquisition_probe_pool,
            selected_query_policy_id=selected_query_policy_id,
            policy_selection_receipt_digest=(
                policy_selection_receipt_digest),
            max_feedback_labels=max_feedback_labels))
    while step["feedback_request"] is not None:
        feedback = feedback_provider(step["feedback_request"])
        step = advance_binary_policy_history_acquisition_session(
            session=step["session"], feedback=feedback,
            feedback_evidence_verifier=feedback_evidence_verifier)
    if step["response"] is None or step["acquisition_receipt"] is None:
        raise ValueError("binary_policy_acquisition_session_incomplete")
    return {"response": step["response"],
        "acquisition_receipt": step["acquisition_receipt"]}


def _digest_response(value: Any) -> str:
    import hashlib
    import json

    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()
