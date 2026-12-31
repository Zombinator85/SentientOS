from __future__ import annotations

import hashlib

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_MAX_ENTROPY,
)
from tools.score_boolean_procedure_cycle_independent import (
    boolean_procedure_task_digest,
    _reference_answer,
)
from work.binary_policy_history_baseline_scorer import (
    create_binary_policy_history_feedback_receipt,
)
from work.binary_policy_history_candidate_library import (
    build_binary_policy_history_candidate_library,
)
from work.prepare_binary_policy_history_baseline_cohort import (
    prepare_binary_policy_history_baseline_cohort,
)
from tools.run_binary_policy_history_acquisition import (
    BinaryPolicyRunnerError,
    run_binary_policy_history_step,
)


pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    import json
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def test_baseline_runner_restarts_between_signed_feedback_steps() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    task = cohort["tasks"][0]
    task_digest = boolean_procedure_task_digest(task=task)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    family_candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    target_program = task["program"]
    target_candidate = next(row for row in family_candidates
        if row["program"] == target_program)
    terminal = target_program[-1]
    alternative_candidate = next(row for row in family_candidates
        if len(row["program"]) == 1
        and row["program"][0]["op"] == terminal["op"]
        and row["program"][0].get("residue") != terminal["residue"])
    candidates = [target_candidate, alternative_candidate]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    protocol_digest = cohort["protocol_digest"]
    scorer_digest = "sha256:" + "d" * 64
    policy_digest = "sha256:" + "e" * 64
    key_id = "runner-test-v1"
    key = Ed25519PrivateKey.generate()
    public_key_hex = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    common = {"schema_version":
            "sentientos.binary_policy_history_runner_request:v1",
        "arm_condition": "no-history", "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_digest,
        "signing_key_id": key_id, "task_digest": task_digest,
        "task_family_id": task["task_family_id"],
        "policy_selection_receipt_digest": policy_digest,
        "oracle_public_key_hex": public_key_hex}
    step = run_binary_policy_history_step(request={**common,
        "action": "begin", "candidates": candidates,
        "acquisition_probe_pool": probes,
        "selected_query_policy_id": QUERY_POLICY_MAX_ENTROPY})
    assert step["status"] == "feedback_pending"
    assert '"target_output":' not in str(step)

    sequence_index = 0
    while step["status"] == "feedback_pending":
        pending = step["feedback_request"]
        query = pending["query"]
        probe = next(row for row in probes
            if row["probe_id"] == query["selected_probe_id"])
        matches = _digest(_reference_answer(task, probe["input"])) == (
            query["predicted_output_digest"])
        bindings = {
            "task_digest": task_digest,
            "task_family_id": task["task_family_id"],
            "policy_selection_receipt_digest": policy_digest,
            "procedure_archive_digest": step["session"][
                "procedure_archive_digest"],
            "sequence_index": sequence_index,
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
        receipt = create_binary_policy_history_feedback_receipt(
            bindings=bindings, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            signer=key.sign)
        feedback_packet = {
            "schema_version":
                "sentientos.binary_policy_history_oracle_feedback:v1",
            "feedback": {"target_output_matches_prediction": matches,
                "evidence_ref": {"evidence_id": receipt["evidence_id"],
                    "evidence_digest": receipt["evidence_digest"],
                    "evidence_type": receipt["evidence_type"]}},
            "receipt": receipt, "raw_target_output_released": False,
            "authority": False}
        request = {**common, "action": "advance",
            "session": step["session"], "feedback_packet": feedback_packet}
        step = run_binary_policy_history_step(request=request)
        sequence_index += 1

    assert step["status"] == "candidate"
    assert step["response"]["status"] == "candidate"
    assert step["response"]["task_digest"] == task_digest
    assert step["acquisition_receipt"]["feedback_label_count"] == sequence_index
    assert step["target_output_value_accessed"] is False
    assert step["authority"] is False


def test_baseline_runner_rejects_cross_arm_request_and_mismatched_receipt() -> None:
    request = {"schema_version":
            "sentientos.binary_policy_history_runner_request:v1",
        "action": "begin", "arm_condition": "no-history",
        "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "runner-test-v1",
        "task_digest": "sha256:" + "c" * 64,
        "task_family_id": "baseline-target-contains-v1",
        "policy_selection_receipt_digest": "sha256:" + "d" * 64,
        "oracle_public_key_hex": "0" * 64,
        "candidates": [{"task_family_id": "baseline-target-contains-v1"}],
        "acquisition_probe_pool": [{"probe_id": "probe-1", "input": "x"}],
        "selected_query_policy_id": QUERY_POLICY_MAX_ENTROPY}
    with pytest.raises(BinaryPolicyRunnerError,
            match="binary_runner_request_invalid"):
        run_binary_policy_history_step(request=request, arm_condition="static-relevant")


def test_baseline_runner_enforces_fixed_feedback_label_ceiling() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "c" * 64)
    task = cohort["tasks"][0]
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    common = {"schema_version":
            "sentientos.binary_policy_history_runner_request:v1",
        "arm_condition": "no-history",
        "protocol_digest": cohort["protocol_digest"],
        "scorer_software_digest": "sha256:" + "d" * 64,
        "signing_key_id": "runner-budget-test-v1",
        "task_digest": boolean_procedure_task_digest(task=task),
        "task_family_id": task["task_family_id"],
        "policy_selection_receipt_digest": "sha256:" + "e" * 64,
        "oracle_public_key_hex": "0" * 64}
    step = run_binary_policy_history_step(request={**common,
        "action": "begin", "candidates": candidates,
        "acquisition_probe_pool": probes,
        "selected_query_policy_id": QUERY_POLICY_MAX_ENTROPY,
        "max_feedback_labels": 0})
    assert step["status"] == "abstained"
    assert step["acquisition_receipt"]["feedback_label_count"] == 0
    assert step["session"]["feedback_label_limit"] == 0

    with pytest.raises(BinaryPolicyRunnerError,
            match="binary_runner_begin_scope_invalid"):
        run_binary_policy_history_step(request={**common,
            "action": "begin", "candidates": candidates,
            "acquisition_probe_pool": probes,
            "selected_query_policy_id": QUERY_POLICY_MAX_ENTROPY,
            "max_feedback_labels": len(probes) + 1})
