from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    compose_experimental_procedures,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
)
from work.binary_policy_history_adaptive_acquisition import (
    acquire_binary_policy_history_task_from_verified_history,
)


def _digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _proof(*, evidence_ref: Mapping[str, Any],
        expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": dict(expected_bindings)}


def _candidates() -> list[dict[str, Any]]:
    suffix = build_experimental_procedure(
        skill_id="suffix", task_family_id="binary-policy-fixture",
        input_type="text", output_type="text",
        program=[{"op": "text_suffix", "value": "!"}],
        source_bindings=[{"source_id": "suffix-source",
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id="ctx_" + "a" * 64)
    prefixes = [build_experimental_procedure(
        skill_id=f"prefix-{letter}", task_family_id="binary-policy-fixture",
        input_type="text", output_type="text",
        program=[{"op": "text_prefix", "value": f"{letter}:"}],
        source_bindings=[{"source_id": f"prefix-{letter}-source",
            "source_digest": "sha256:" + "2" * 64}],
        recurrence_context_id="ctx_" + "a" * 64)
        for letter in ("A", "B", "C")]
    return [compose_experimental_procedures(first=prefix, second=suffix,
        candidate_id=f"candidate-{index}")
        for index, prefix in enumerate(prefixes)]


def _inputs() -> dict[str, Any]:
    candidates = _candidates()
    profile = _digest({"profile": "source-family"})
    archive = binary_policy_procedure_archive_digest(candidates)
    revisions = {policy: _digest({"policy": policy}) for policy in (
        QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)}

    def outcome(policy: str, record_id: str, work: int) -> dict[str, Any]:
        return build_acquisition_strategy_outcome_record(
            record_id=record_id, strategy_id=policy,
            strategy_revision_digest=revisions[policy],
            source_task_digest=_digest({"task": record_id}),
            task_profile_digest=profile,
            procedure_archive_digest=archive,
            termination_status="qualified", pair_evaluations=0,
            candidate_example_evaluations=work, feedback_label_count=2,
            selection_work_units=1, elapsed_ns=work * 100,
            peak_memory_bytes=work * 8,
            evidence_ref={"evidence_id": "score-" + record_id,
                "evidence_digest": _digest({"score": record_id}),
                "evidence_type": "independently_scored_strategy_outcome"},
            evidence_verifier=_proof)

    return {
        "task_digest": _digest({"target_task": 1}),
        "task_family_id": "binary-policy-fixture",
        "candidates": candidates,
        "acquisition_probe_pool": [
            {"probe_id": "short", "input": "x"},
            {"probe_id": "long", "input": "x y z"}],
        "task_profile_digest": _digest({"profile": "target-family"}),
        "strategy_revision_digests": revisions,
        "history_records": [
            outcome(QUERY_POLICY_MAX_ENTROPY, "entropy-a", 80),
            outcome(QUERY_POLICY_MAX_ENTROPY, "entropy-b", 90),
            outcome(QUERY_POLICY_FIRST_SPLIT, "split-a", 40),
            outcome(QUERY_POLICY_FIRST_SPLIT, "split-b", 50)],
        "history_task_profile_digests": [profile],
        "history_inventory_evidence_ref": {
            "evidence_id": "inventory-1",
            "evidence_digest": _digest({"inventory": 1}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "history_inventory_verifier": _proof,
        "outcome_evidence_verifier": _proof,
        "default_strategy_id": QUERY_POLICY_MAX_ENTROPY,
    }


def test_verified_history_policy_drives_task_acquisition_and_cost_receipt() -> None:
    inputs = _inputs()
    task_digest = inputs["task_digest"]
    feedback_index = 0

    def feedback_provider(request: Mapping[str, Any]) -> dict[str, Any]:
        nonlocal feedback_index
        target_output = "A:" + request["selected_probe"]["input"] + "!"
        matches = (_digest(target_output)
            == request["query"]["predicted_output_digest"])
        evidence_id = f"feedback-{feedback_index}"
        bindings = {
            "task_digest": task_digest,
            "task_family_id": request["task_family_id"],
            "policy_selection_receipt_digest": request[
                "policy_selection_receipt_digest"],
            "procedure_archive_digest": request["procedure_archive_digest"],
            "sequence_index": feedback_index,
            "query_digest": request["query"]["query_digest"],
            "candidate_digest_set_digest": request["query"][
                "candidate_digest_set_digest"],
            "probe_pool_digest": request["query"]["probe_pool_digest"],
            "selected_probe_id": request["query"]["selected_probe_id"],
            "selected_probe_input_digest": request["query"][
                "selected_probe_input_digest"],
            "target_output_matches_prediction": matches,
            "binary_feedback_label_count": 1,
            "target_output_value_accessed": False,
            "authority": False,
        }
        feedback_index += 1
        return {"target_output_matches_prediction": matches,
            "evidence_ref": {"evidence_id": evidence_id,
                "evidence_digest": _digest(bindings),
                "evidence_type": "binary_output_match_feedback_ledger"}}

    result = acquire_binary_policy_history_task_from_verified_history(
        **inputs, feedback_provider=feedback_provider,
        feedback_evidence_verifier=_proof)

    selection = result["selection_receipt"]
    acquisition = result["acquisition_receipt"]
    lifecycle = result["lifecycle_receipt"]
    assert selection["selected_strategy_id"] == QUERY_POLICY_FIRST_SPLIT
    assert acquisition["selected_query_policy_id"] == (
        selection["selected_strategy_id"])
    assert acquisition["policy_selection_receipt_digest"] == (
        selection["selection_receipt_digest"])
    assert lifecycle["selection_candidate_probe_evaluations"] == (
        selection["candidate_probe_evaluations"])
    assert lifecycle["acquisition_query_selection_program_probe_evaluations"] == (
        acquisition["query_selection_program_probe_evaluations"])
    assert lifecycle["total_program_probe_evaluations"] == (
        selection["candidate_probe_evaluations"]
        + acquisition["query_selection_program_probe_evaluations"])
    assert lifecycle["feedback_label_count"] == acquisition[
        "feedback_label_count"]
    assert result["response"]["status"] == "candidate"
    assert result["response"]["candidate_program"] == inputs[
        "candidates"][0]["program"]
    assert lifecycle["heldout_answers_accessed"] is False
    assert lifecycle["target_output_values_accessed"] is False
    assert lifecycle["qualification_performed"] is False
    assert lifecycle["lifecycle_digest"] == _digest({
        key: value for key, value in lifecycle.items()
        if key != "lifecycle_digest"})
