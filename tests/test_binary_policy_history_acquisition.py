from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

import pytest

from sentientos.experimental_procedural_skill import (
    build_experimental_program_candidate,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
)
from work.binary_policy_history_acquisition import (
    acquire_binary_policy_history_task,
    advance_binary_policy_history_acquisition_session,
    begin_binary_policy_history_acquisition_session,
)


pytestmark = pytest.mark.no_legacy_skip


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _candidates() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    family = "baseline-target-contains-v1"
    context = "ctx_" + "a" * 64
    programs = [
        [{"op": "text_contains_literal", "value": "amber"}],
        [{"op": "text_contains_literal", "value": "cobalt"}],
        [{"op": "text_starts_with_literal", "value": "amber"}],
    ]
    candidates = [build_experimental_program_candidate(
        candidate_id=f"candidate-{index}", task_family_id=family,
        input_type="text", output_type="boolean", program=program,
        recurrence_context_id=context)
        for index, program in enumerate(programs)]
    probes = [{"probe_id": f"acq-{index}", "input": value}
        for index, value in enumerate(("amber", "prefix amber", "cobalt"))]
    return candidates, probes


def test_task_acquisition_returns_candidate_from_verified_binary_feedback() -> None:
    candidates, probes = _candidates()
    task_digest = "sha256:" + "1" * 64
    policy_digest = "sha256:" + "2" * 64
    feedback_count = 0

    def provider(request: Mapping[str, Any]) -> dict[str, Any]:
        nonlocal feedback_count
        query = request["query"]
        value = request["selected_probe"]["input"]
        target = "amber" in value
        matches = _digest(target) == query["predicted_output_digest"]
        bindings = {
            "task_digest": task_digest,
            "task_family_id": request["task_family_id"],
            "policy_selection_receipt_digest": policy_digest,
            "procedure_archive_digest": request["procedure_archive_digest"],
            "sequence_index": feedback_count,
            "query_digest": query["query_digest"],
            "candidate_digest_set_digest": query[
                "candidate_digest_set_digest"],
            "probe_pool_digest": query["probe_pool_digest"],
            "selected_probe_id": query["selected_probe_id"],
            "selected_probe_input_digest": query[
                "selected_probe_input_digest"],
            "target_output_matches_prediction": matches,
            "binary_feedback_label_count": 1,
            "target_output_value_accessed": False,
            "authority": False,
        }
        feedback_count += 1
        return {"target_output_matches_prediction": matches,
            "evidence_ref": {"evidence_id": f"feedback-{feedback_count}",
                "evidence_digest": _digest(bindings),
                "evidence_type": "binary_output_match_feedback_ledger"}}

    def verify(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": evidence_ref["evidence_digest"] == _digest(
                expected_bindings),
            "bindings": dict(expected_bindings)}

    result = acquire_binary_policy_history_task(task_digest=task_digest,
        task_family_id="baseline-target-contains-v1", candidates=candidates,
        acquisition_probe_pool=probes,
        selected_query_policy_id="maximum_entropy:v1",
        policy_selection_receipt_digest=policy_digest,
        feedback_provider=provider, feedback_evidence_verifier=verify)

    assert result["response"] == {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest,
        "status": "candidate",
        "candidate_program": candidates[0]["program"],
    }
    receipt = result["acquisition_receipt"]
    assert receipt["feedback_label_count"] == feedback_count
    assert receipt["feedback_label_count"] <= len(probes)
    assert receipt["qualification_performed"] is False
    assert receipt["heldout_answers_accessed"] is False
    assert receipt["target_output_values_accessed"] is False
    assert '"target_output":' not in json.dumps(result)
    assert receipt["acquisition_digest"] == _digest({
        key: value for key, value in receipt.items()
        if key != "acquisition_digest"})


def test_task_acquisition_rejects_feedback_that_contains_target_output() -> None:
    candidates, probes = _candidates()

    def provider(_: Mapping[str, Any]) -> dict[str, Any]:
        return {"target_output_matches_prediction": True,
            "target_output": True,
            "evidence_ref": {"evidence_id": "feedback-1",
                "evidence_digest": "sha256:" + "3" * 64,
                "evidence_type": "binary_output_match_feedback_ledger"}}

    with pytest.raises(ValueError,
            match="binary_policy_acquisition_feedback_invalid"):
        acquire_binary_policy_history_task(
            task_digest="sha256:" + "1" * 64,
            task_family_id="baseline-target-contains-v1",
            candidates=candidates, acquisition_probe_pool=probes,
            selected_query_policy_id="maximum_entropy:v1",
            policy_selection_receipt_digest="sha256:" + "2" * 64,
            feedback_provider=provider,
            feedback_evidence_verifier=lambda **_: {})


def test_task_acquisition_rejects_unverified_feedback_evidence() -> None:
    candidates, probes = _candidates()

    def provider(_: Mapping[str, Any]) -> dict[str, Any]:
        return {"target_output_matches_prediction": True,
            "evidence_ref": {"evidence_id": "feedback-1",
                "evidence_digest": "sha256:" + "3" * 64,
                "evidence_type": "binary_output_match_feedback_ledger"}}

    with pytest.raises(ValueError,
            match="binary_policy_acquisition_feedback_unverified"):
        acquire_binary_policy_history_task(
            task_digest="sha256:" + "1" * 64,
            task_family_id="baseline-target-contains-v1",
            candidates=candidates, acquisition_probe_pool=probes,
            selected_query_policy_id="maximum_entropy:v1",
            policy_selection_receipt_digest="sha256:" + "2" * 64,
            feedback_provider=provider,
            feedback_evidence_verifier=lambda **_: {
                "evidence_id": "feedback-1",
                "evidence_digest": "sha256:" + "3" * 64,
                "verified": False,
                "bindings": {},
            })


def test_acquisition_session_survives_restart_between_feedback_steps() -> None:
    candidates, probes = _candidates()
    task_digest = "sha256:" + "1" * 64
    policy_digest = "sha256:" + "2" * 64
    label_index = 0
    state = begin_binary_policy_history_acquisition_session(
        task_digest=task_digest,
        task_family_id="baseline-target-contains-v1",
        candidates=candidates, acquisition_probe_pool=probes,
        selected_query_policy_id="maximum_entropy:v1",
        policy_selection_receipt_digest=policy_digest)

    def verify(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": evidence_ref["evidence_digest"] == _digest(
                expected_bindings), "bindings": dict(expected_bindings)}

    step = advance_binary_policy_history_acquisition_session(session=state)
    assert step["feedback_request"] is not None
    assert step["response"] is None
    assert '"target_output":' not in json.dumps(step)

    while step["feedback_request"] is not None:
        request = step["feedback_request"]
        value = request["selected_probe"]["input"]
        target_output = "amber" in value
        matches = _digest(target_output) == request["query"][
            "predicted_output_digest"]
        bindings = {
            "task_digest": task_digest,
            "task_family_id": request["task_family_id"],
            "policy_selection_receipt_digest": policy_digest,
            "procedure_archive_digest": request[
                "procedure_archive_digest"],
            "sequence_index": label_index,
            "query_digest": request["query"]["query_digest"],
            "candidate_digest_set_digest": request[
                "candidate_digest_set_digest"],
            "probe_pool_digest": request["probe_pool_digest"],
            "selected_probe_id": request["query"]["selected_probe_id"],
            "selected_probe_input_digest": request["query"][
                "selected_probe_input_digest"],
            "target_output_matches_prediction": matches,
            "binary_feedback_label_count": 1,
            "target_output_value_accessed": False,
            "authority": False,
        }
        feedback = {"target_output_matches_prediction": matches,
            "evidence_ref": {"evidence_id": f"feedback-{label_index}",
                "evidence_digest": _digest(bindings),
                "evidence_type": "binary_output_match_feedback_ledger"}}
        label_index += 1
        # JSON round-tripping matches the boundary between isolated process
        # invocations and rejects accidental callable or object state.
        saved = json.loads(json.dumps(step["session"]))
        step = advance_binary_policy_history_acquisition_session(
            session=saved, feedback=feedback,
            feedback_evidence_verifier=verify)
        assert '"target_output":' not in json.dumps(step)

    assert step["response"] == {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest,
        "status": "candidate",
        "candidate_program": candidates[0]["program"],
    }
    assert step["acquisition_receipt"]["feedback_label_count"] == label_index
    assert step["acquisition_receipt"]["acquisition_digest"] == _digest({
        key: value for key, value in step["acquisition_receipt"].items()
        if key != "acquisition_digest"})


def test_acquisition_session_rejects_tampered_restart_state() -> None:
    candidates, probes = _candidates()
    state = begin_binary_policy_history_acquisition_session(
        task_digest="sha256:" + "1" * 64,
        task_family_id="baseline-target-contains-v1",
        candidates=candidates, acquisition_probe_pool=probes,
        selected_query_policy_id="maximum_entropy:v1",
        policy_selection_receipt_digest="sha256:" + "2" * 64)
    state["selected_query_policy_id"] = "first_discriminating_split:v1"
    with pytest.raises(ValueError,
            match="binary_policy_acquisition_session_invalid"):
        advance_binary_policy_history_acquisition_session(session=state)
