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
    if (not _valid_digest(task_digest)
            or not isinstance(task_family_id, str) or not task_family_id
            or not _valid_digest(policy_selection_receipt_digest)
            or not isinstance(selected_query_policy_id, str)
            or selected_query_policy_id not in _POLICY_IDS
            or not callable(feedback_provider)
            or not callable(feedback_evidence_verifier)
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
    remaining = [dict(row) for row in acquisition_probe_pool]
    probe_ids = [row["probe_id"] for row in remaining]
    probe_inputs = [_digest_response(row["input"]) for row in remaining]
    if (any(not isinstance(probe_id, str)
            or _IDENTIFIER.fullmatch(probe_id) is None
            for probe_id in probe_ids)
            or len(set(probe_ids)) != len(probe_ids)
            or len(set(probe_inputs)) != len(probe_inputs)):
        raise ValueError("binary_policy_acquisition_probe_pool_invalid")
    label_limit = len(remaining) if max_feedback_labels is None else min(
        max_feedback_labels, len(remaining))
    current = [dict(candidate) for candidate in candidates]
    initial_candidate_count = len(current)
    feedback_records: list[dict[str, Any]] = []
    seen_evidence_ids: set[str] = set()
    query_evaluations = 0
    filter_evaluations = 0
    status = "abstained"

    while True:
        if len({json.dumps(candidate["program"], sort_keys=True,
                separators=(",", ":")) for candidate in current}) == 1:
            status = "candidate"
            break
        if not remaining or len(feedback_records) >= label_limit:
            break
        query = select_binary_output_match_query(candidates=current,
            probe_pool=remaining, query_policy_id=selected_query_policy_id)
        query_evaluations += query["program_probe_evaluations"]
        if query["status"] == "candidate_unique":
            status = "candidate"
            break
        if query["status"] != "query_selected":
            break
        selected_probe = next(row for row in remaining
            if row["probe_id"] == query["selected_probe_id"])
        request = {
            "schema_version":
                "sentientos.binary_policy_history_feedback_request:v1",
            "task_digest": task_digest,
            "task_family_id": task_family_id,
            "policy_selection_receipt_digest":
                policy_selection_receipt_digest,
            "procedure_archive_digest": archive_digest,
            "candidate_digest_set_digest": query[
                "candidate_digest_set_digest"],
            "probe_pool_digest": query["probe_pool_digest"],
            "query": query,
            "selected_probe": dict(selected_probe),
            "answer_values_recorded": False,
            "authority": False,
        }
        feedback = feedback_provider(request)
        if (not isinstance(feedback, Mapping)
                or set(feedback) != {"target_output_matches_prediction",
                    "evidence_ref"}
                or type(feedback.get("target_output_matches_prediction"))
                    is not bool):
            raise ValueError("binary_policy_acquisition_feedback_invalid")
        evidence_ref = feedback["evidence_ref"]
        if not isinstance(evidence_ref, Mapping):
            raise ValueError("binary_policy_acquisition_feedback_ref_invalid")
        evidence_id = evidence_ref.get("evidence_id")
        if (isinstance(evidence_id, str)
                and evidence_id in seen_evidence_ids):
            raise ValueError("binary_policy_acquisition_feedback_reused")
        bindings = {
            "task_digest": task_digest,
            "task_family_id": task_family_id,
            "policy_selection_receipt_digest":
                policy_selection_receipt_digest,
            "procedure_archive_digest": archive_digest,
            "sequence_index": len(feedback_records),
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
        _feedback_proof(evidence_ref=evidence_ref,
            expected_bindings=bindings, verifier=feedback_evidence_verifier)
        update = apply_binary_output_match_feedback(query=query,
            candidates=current, probe_pool=remaining,
            target_output_matches_prediction=(
                feedback["target_output_matches_prediction"]))
        survivors = set(update["survivor_candidate_digests"])
        current = [candidate for candidate in current
            if candidate["candidate_digest"] in survivors]
        if not current:
            raise ValueError("binary_policy_acquisition_feedback_eliminated_all")
        feedback_records.append({
            "query_digest": query["query_digest"],
            "update_digest": update["update_digest"],
            "evidence_ref": dict(evidence_ref),
            "candidate_count_after": len(current),
            "distinct_program_count_after": update[
                "distinct_program_count_after"],
        })
        seen_evidence_ids.add(evidence_ref["evidence_id"])
        filter_evaluations += update["feedback_filter_program_evaluations"]
        remaining = [row for row in remaining
            if row["probe_id"] != query["selected_probe_id"]]

    unique_programs = {json.dumps(candidate["program"], sort_keys=True,
        separators=(",", ":")) for candidate in current}
    if len(unique_programs) == 1:
        representative = min(current,
            key=lambda candidate: candidate["candidate_digest"])
        status = "candidate"
        candidate_program = [dict(operation)
            for operation in representative["program"]]
    else:
        status = "abstained"
        candidate_program = None
    response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest, "status": status,
        "candidate_program": candidate_program}
    receipt_semantic = {
        "schema_version": _ACQUISITION_SCHEMA,
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "procedure_archive_digest": archive_digest,
        "policy_selection_receipt_digest":
            policy_selection_receipt_digest,
        "selected_query_policy_id": selected_query_policy_id,
        "initial_candidate_count": initial_candidate_count,
        "final_candidate_count": len(current),
        "feedback_label_count": len(feedback_records),
        "query_selection_program_probe_evaluations": query_evaluations,
        "feedback_filter_program_evaluations": filter_evaluations,
        "remaining_probe_count": len(remaining),
        "feedback_records": feedback_records,
        "response_digest": _digest_response(response),
        "candidate_program_digest": (
            _digest_response(candidate_program)
            if candidate_program is not None else None),
        "qualification_performed": False,
        "heldout_answers_accessed": False,
        "target_output_values_accessed": False,
        "persistent_write_performed": False,
        "authority": False,
    }
    return {"response": response,
        "acquisition_receipt": {**receipt_semantic,
            "acquisition_digest": _digest_response(receipt_semantic)}}


def _digest_response(value: Any) -> str:
    import hashlib
    import json

    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()
