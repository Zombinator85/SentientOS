"""Issue and verify non-authoritative target-scoped DSL execution receipts.

This module is a CPU-only workbench contract for a future, separately frozen
study. Both plan issuance and execution re-open source evidence and target
context ownership through the existing owner gates. Execution reads only the
owner inputs needed for that re-verification, never target answer keys or
held-out outputs, and applies the rule in memory through the bounded
reference interpreter. It cannot write resident memory or grant execution
authority.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from work import executable_developmental_candidate as interpreter
from work.context_bound_history_v8_owner_gate import (
    decide_v8_context_retrieval,
    verify_source_owner_proof,
    verify_target_owner_receipt,
)
from work.executable_developmental_candidate import (
    AFFINE_FAMILY,
    DSL,
    REFERENCE_VERIFIER_ID,
    REFERENCE_VERIFIER_VERSION,
    evaluate,
)
from work.context_bound_history_v8_scoring import summarize_task_results
from work.freeze_context_bound_history_v8_precommit import (
    _object as _strict_json_object,
    _private_read as _read_v8_private_file,
)
from work.negative_guidance_intervention import digest
from work.verified_history_support_evidence import RULE_CANDIDATE_SCHEMA


PLAN_SCHEMA = "sentientos.context_bound_experimental_execution_plan:v1"
RECEIPT_SCHEMA = "sentientos.context_bound_experimental_execution_receipt:v1"
RESULT_SCHEMA = "sentientos.integer_probe_output_vector:v1"
SCOPE = "experimental_target_task_only"
PROBE_COUNT = 12
MAX_RESULT_BYTES = 4096
V8_PRECOMMIT_DIGEST = (
    "sha256:fec0ec1c81fdfc50a4b7cfee990d1d52"
    "1ef1a93fb781f484a4c5836d999838f2")
V8_EXECUTION_PLAN_DIGEST = (
    "sha256:30125a08383bda723f7749082f01c04f"
    "81fcb677ededd5c025b032fffbce3f48")
# This exact raw-file SHA-256 comes from the completed, receipt-validated r9
# score. It must remain source-pinned in the successor precommit before any
# successor target is generated.
V8_SCORE_RECEIPT_FILE_SHA256 = (
    "94bcc3e753f619e5d3d9f29fb5459b1e"
    "4784a71b838f4487e1b0ca15203111c2")
_CANDIDATE_STATUS = "unique_bounded_affine_rule_induced"
_V8_SCORE_FIELDS = frozenset({
    "schema_version", "status", "execution_plan_digest",
    "response_contract_version", "response_schema_digest",
    "execution_receipt_digests", "precommit_digest",
    "prompt_pair_manifest_digest", "fit_receipt_digest",
    "validated_call_count", "validated_calls",
    "recurring_scoring_key_count", "answer_key_sha256", "task_summary",
    "aggregate_arm_counts", "per_task_metrics", "control_tasks_inferred",
    "target_scoring_keys_read", "target_outputs_read",
    "model_inference_performed", "candidate_authority",
    "resident_integration", "cross_memory_generalization_claimed",
    "score_receipt_digest",
})
_V8_PRIOR_SCORE_FIELDS = frozenset({
    "schema_version", "status", "score_receipt_digest",
    "score_receipt_file_sha256", "precommit_digest",
    "execution_plan_digest", "execution_receipt_digests",
    "prompt_pair_manifest_digest", "fit_receipt_digest",
    "validated_call_count", "recurring_scoring_key_count",
})
_V8_SCORE_CALL_FIELDS = frozenset({
    "sequence", "session_shard_index", "session_sequence",
    "task_digest", "arm", "call_record_sha256",
    "invocation_receipt_digest", "model_handle_sha256",
})
_V8_SCORE_KEY_FIELDS = frozenset({"task_digest", "answer_key_sha256"})
_V8_TASK_SCORE_FIELDS = frozenset({
    "task_digest", "current_only_correct_count",
    "history_enabled_correct_count", "metrics",
})
_V8_TASK_METRIC_FIELDS = frozenset({
    "per_arm", "history_minus_current_only", "raw_answers_included",
    "target_outputs_included",
})
_V8_TASK_DELTA_FIELDS = frozenset({
    "answered_count", "abstention_count", "correct_count", "wrong_count",
    "input_copy_count", "input_copy_wrong_count",
})
_V8_ARM_METRIC_FIELDS = frozenset({
    "probe_count", "answered_count", "abstention_count", "correct_count",
    "wrong_count", "accuracy_all_probes", "accuracy_answered_probes",
    "input_copy_count", "input_copy_wrong_count",
    "mean_confidence_basis_points_answered", "inferred_relation_present",
    "inferred_relation_correct",
    "inferred_relation_answer_consistency_count",
})
_V8_AGGREGATE_FIELDS = frozenset({
    "probe_count", "answered_count", "abstention_count", "correct_count",
    "wrong_count", "input_copy_count", "input_copy_wrong_count",
})
_ISSUE_PLAN_REQUIRED_INPUTS = frozenset({
    "v8_score_receipt_path",
    "target_request", "target_request_file_bytes", "target_owner_receipt",
    "target_row", "target_context_roster_path", "target_context_key_path",
    "target_workspace", "target_precommit_digest",
    "expected_target_roster_file_sha256",
    "expected_target_key_file_sha256",
    "expected_target_builder_source_sha256", "history_owner",
    "source_packet", "source_candidate", "source_task_family_id",
    "source_cohort_plan_path", "source_roster_path", "source_key_path",
})


def _source_sha256(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("experimental_execution_source_missing")
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _require_digest(value: Any, label: str) -> str:
    if (not isinstance(value, str) or len(value) != 71
            or not value.startswith("sha256:")
            or any(character not in "0123456789abcdef"
                for character in value[7:])):
        raise ValueError(label)
    return value


def _require_sha256_hex(value: Any, label: str) -> str:
    """Validate scorer fields encoded as bare 64-character SHA-256 hex."""
    if (not isinstance(value, str) or len(value) != 64
            or any(character not in "0123456789abcdef" for character in value)):
        raise ValueError(label)
    return value


def _candidate_body(candidate: Mapping[str, Any]) -> dict[str, Any]:
    if (not isinstance(candidate, Mapping)
            or candidate.get("schema_version") != RULE_CANDIDATE_SCHEMA
            or candidate.get("status") != _CANDIDATE_STATUS
            or candidate.get("source_task_family_id") != AFFINE_FAMILY
            or candidate.get("candidate_authority") is not False
            or candidate.get("execution_authority") is not False
            or candidate.get("resident_integration") is not False):
        raise ValueError("experimental_execution_candidate_invalid")
    body = {key: value for key, value in candidate.items()
        if key != "candidate_digest"}
    candidate_digest = _require_digest(candidate.get("candidate_digest"),
        "experimental_execution_candidate_digest_invalid")
    if digest(body) != candidate_digest:
        raise ValueError("experimental_execution_candidate_digest_mismatch")
    rule = candidate.get("source_rule")
    if (not isinstance(rule, Mapping)
            or rule.get("dsl") != DSL
            or rule.get("operator") != "integer_affine"
            or set(rule) != {"dsl", "operator", "multiplier", "offset"}):
        raise ValueError("experimental_execution_candidate_rule_invalid")
    return body


def _verify_v8_score_receipt(path: Path) -> dict[str, Any]:
    raw = _read_v8_private_file(path, maximum=8_000_000)
    if (not isinstance(V8_SCORE_RECEIPT_FILE_SHA256, str)
            or len(V8_SCORE_RECEIPT_FILE_SHA256) != 64
            or any(character not in "0123456789abcdef"
                for character in V8_SCORE_RECEIPT_FILE_SHA256)):
        raise ValueError("experimental_execution_v8_score_receipt_unanchored")
    score_receipt_file_sha256 = hashlib.sha256(raw).hexdigest()
    if score_receipt_file_sha256 != V8_SCORE_RECEIPT_FILE_SHA256:
        raise ValueError("experimental_execution_v8_score_receipt_file_digest_mismatch")
    receipt = _strict_json_object(raw, "experimental_execution_v8_score_invalid")
    body = {key: value for key, value in receipt.items()
        if key != "score_receipt_digest"}
    if (set(receipt) != _V8_SCORE_FIELDS
            or receipt.get("schema_version")
            != "sentientos.context_bound_history_v8_score_receipt:v3"
            or receipt.get("response_contract_version") != 3
            or receipt.get("status")
                != "64_task_cohort_scored_after_all_four_sessions_and_128_receipts_validated"
            or receipt.get("score_receipt_digest") != digest(body)
            or receipt.get("precommit_digest") != V8_PRECOMMIT_DIGEST
            or receipt.get("execution_plan_digest")
                != V8_EXECUTION_PLAN_DIGEST
            or receipt.get("validated_call_count") != 128
            or receipt.get("recurring_scoring_key_count") != 64
            or receipt.get("control_tasks_inferred") is not False
            or receipt.get("target_scoring_keys_read") is not True
            or receipt.get("target_outputs_read") is not True
            or receipt.get("model_inference_performed") is not True
            or receipt.get("candidate_authority") is not False
            or receipt.get("resident_integration") is not False
            or receipt.get("cross_memory_generalization_claimed") is not False):
        raise ValueError("experimental_execution_v8_score_receipt_invalid")
    from work.context_bound_history_v8_scoring import output_schema_digest_for
    if receipt.get("response_schema_digest") != output_schema_digest_for(3):
        raise ValueError("experimental_execution_v8_score_response_schema_invalid")
    execution_shards = receipt.get("execution_receipt_digests")
    if (not isinstance(execution_shards, list) or len(execution_shards) != 4
            or any(not isinstance(row, Mapping)
                or set(row) != {"session_shard_index", "execution_receipt_digest"}
                or type(row.get("session_shard_index")) is not int
                or not 0 <= row["session_shard_index"] < 4
                for row in execution_shards)
            or {row["session_shard_index"] for row in execution_shards}
                != set(range(4))):
        raise ValueError("experimental_execution_v8_score_shards_invalid")
    for row in execution_shards:
        _require_sha256_hex(row.get("execution_receipt_digest"),
            "experimental_execution_v8_score_binding_digest_invalid")
    for field in ("prompt_pair_manifest_digest",
            "fit_receipt_digest"):
        _require_digest(receipt.get(field),
            "experimental_execution_v8_score_binding_digest_invalid")
    calls = receipt.get("validated_calls")
    if not isinstance(calls, list) or len(calls) != 128:
        raise ValueError("experimental_execution_v8_score_call_roster_invalid")
    by_task: dict[str, set[str]] = {}
    identities: set[tuple[int, str, str]] = set()
    sequences: set[int] = set()
    model_handles: set[str] = set()
    for row in calls:
        if (not isinstance(row, Mapping)
                or set(row) != _V8_SCORE_CALL_FIELDS):
            raise ValueError("experimental_execution_v8_score_call_roster_invalid")
        sequence, task_digest, arm = (row.get("sequence"),
            row.get("task_digest"), row.get("arm"))
        shard_index, session_sequence = (row.get("session_shard_index"),
            row.get("session_sequence"))
        if (type(sequence) is not int or not 1 <= sequence <= 128
                or type(shard_index) is not int
                or shard_index != (sequence - 1) // 32
                or type(session_sequence) is not int
                or session_sequence != (sequence - 1) % 32 + 1):
            raise ValueError("experimental_execution_v8_score_call_roster_invalid")
        _require_digest(task_digest,
            "experimental_execution_v8_score_task_digest_invalid")
        if (sequence in sequences or not isinstance(arm, str)
                or arm not in {"current_only", "history_enabled"}
                or (sequence, task_digest, arm) in identities):
            raise ValueError("experimental_execution_v8_score_call_roster_invalid")
        call_record_digest = row.get("call_record_sha256")
        if (not isinstance(call_record_digest, str)
                or len(call_record_digest) != 64
                or any(character not in "0123456789abcdef"
                    for character in call_record_digest)):
            raise ValueError("experimental_execution_v8_score_call_digest_invalid")
        _require_sha256_hex(row.get("invocation_receipt_digest"),
            "experimental_execution_v8_score_invocation_digest_invalid")
        _require_sha256_hex(row.get("model_handle_sha256"),
            "experimental_execution_v8_score_model_handle_digest_invalid")
        model_handles.add(row["model_handle_sha256"])
        sequences.add(sequence)
        identities.add((sequence, task_digest, arm))
        by_task.setdefault(task_digest, set()).add(arm)
    if (len(identities) != 128 or sequences != set(range(1, 129))
            or len(by_task) != 64
            or len(model_handles) != 1
            or any(arms != {"current_only", "history_enabled"}
                for arms in by_task.values())):
        raise ValueError("experimental_execution_v8_score_call_roster_invalid")
    scored_rows = receipt.get("per_task_metrics")
    if (not isinstance(scored_rows, list) or len(scored_rows) != 64
            or any(not isinstance(row, Mapping)
                or set(row) != _V8_TASK_SCORE_FIELDS
                or not isinstance(row.get("task_digest"), str)
                or row.get("task_digest") not in by_task
                for row in scored_rows)):
        raise ValueError("experimental_execution_v8_score_task_results_invalid")
    for row in scored_rows:
        metrics = row.get("metrics")
        per_arm = metrics.get("per_arm") if isinstance(metrics, Mapping) else None
        if (not isinstance(metrics, Mapping)
                or set(metrics) != _V8_TASK_METRIC_FIELDS
                or metrics.get("raw_answers_included") is not False
                or metrics.get("target_outputs_included") is not False
                or not isinstance(per_arm, Mapping)
                or set(per_arm) != {"current_only", "history_enabled"}):
            raise ValueError("experimental_execution_v8_score_metrics_invalid")
        deltas = metrics.get("history_minus_current_only")
        if (not isinstance(deltas, Mapping)
                or set(deltas) != _V8_TASK_DELTA_FIELDS):
            raise ValueError("experimental_execution_v8_score_deltas_invalid")
        for arm in ("current_only", "history_enabled"):
            counts = per_arm[arm]
            answered = counts.get("answered_count") if isinstance(
                counts, Mapping) else None
            correct = counts.get("correct_count") if isinstance(
                counts, Mapping) else None
            confidence_accuracy = counts.get("accuracy_all_probes") if isinstance(
                counts, Mapping) else None
            answered_accuracy = counts.get("accuracy_answered_probes") if isinstance(
                counts, Mapping) else None
            mean_confidence = counts.get(
                "mean_confidence_basis_points_answered") if isinstance(
                    counts, Mapping) else None
            relation_present = counts.get("inferred_relation_present") if isinstance(
                counts, Mapping) else None
            relation_correct = counts.get("inferred_relation_correct") if isinstance(
                counts, Mapping) else None
            relation_consistency = counts.get(
                "inferred_relation_answer_consistency_count") if isinstance(
                    counts, Mapping) else None
            if (not isinstance(counts, Mapping)
                    or set(counts) != _V8_ARM_METRIC_FIELDS
                    or type(counts.get("probe_count")) is not int
                    or counts["probe_count"] != 12
                    or any(type(counts.get(field)) is not int
                        for field in ("answered_count", "abstention_count",
                            "correct_count", "wrong_count", "input_copy_count",
                            "input_copy_wrong_count"))
                    or any(not 0 <= counts[field] <= 12 for field in (
                        "answered_count", "abstention_count", "correct_count",
                        "wrong_count", "input_copy_count",
                        "input_copy_wrong_count"))
                    or counts["answered_count"] + counts["abstention_count"] != 12
                    or counts["correct_count"] + counts["wrong_count"]
                        != counts["answered_count"]
                    or counts["input_copy_count"] > counts["answered_count"]
                    or not 0 <= counts["input_copy_wrong_count"]
                        <= counts["input_copy_count"]
                    or counts["input_copy_wrong_count"] > counts["wrong_count"]
                    or row[f"{arm}_correct_count"]
                        != counts["correct_count"]
                    or type(confidence_accuracy) not in (int, float)
                    or confidence_accuracy != correct / 12
                    or (answered and (type(answered_accuracy) not in (int, float)
                        or answered_accuracy != correct / answered))
                    or (not answered and answered_accuracy is not None)
                    or (answered > 0 and mean_confidence is None)
                    or (answered == 0 and mean_confidence is not None)
                    or (mean_confidence is not None
                        and (type(mean_confidence) not in (int, float)
                            or not 0 <= mean_confidence <= 10_000))
                    or type(relation_present) is not bool
                    or (relation_present and (
                        type(relation_correct) is not bool
                        or type(relation_consistency) is not int
                        or not 0 <= relation_consistency <= 12))
                    or (not relation_present and (
                        relation_correct is not None
                        or relation_consistency is not None))):
                raise ValueError(
                    "experimental_execution_v8_score_metric_counts_invalid")
        if any(type(deltas[field]) is not int for field in _V8_TASK_DELTA_FIELDS):
            raise ValueError("experimental_execution_v8_score_deltas_invalid")
        if deltas != {
                field: per_arm["history_enabled"][field]
                    - per_arm["current_only"][field]
                for field in _V8_TASK_DELTA_FIELDS}:
            raise ValueError("experimental_execution_v8_score_delta_mismatch")
    scored_task_digests = [row["task_digest"] for row in scored_rows]
    key_rows = receipt.get("answer_key_sha256")
    if (len(scored_task_digests) != len(set(scored_task_digests))
            or set(scored_task_digests) != set(by_task)
            or not isinstance(key_rows, list) or len(key_rows) != 64
            or any(not isinstance(row, Mapping)
                or set(row) != _V8_SCORE_KEY_FIELDS
                or not isinstance(row.get("task_digest"), str)
                or row.get("task_digest") not in by_task
                or not isinstance(row.get("answer_key_sha256"), str)
                or len(row["answer_key_sha256"]) != 64
                or any(character not in "0123456789abcdef"
                    for character in row["answer_key_sha256"])
                for row in key_rows)
            or {row["task_digest"] for row in key_rows} != set(by_task)):
        raise ValueError("experimental_execution_v8_score_task_binding_invalid")
    expected_task_summary = summarize_task_results(scored_rows)
    if receipt.get("task_summary") != expected_task_summary:
        raise ValueError("experimental_execution_v8_score_summary_mismatch")
    aggregate = receipt.get("aggregate_arm_counts")
    if (not isinstance(aggregate, Mapping)
            or set(aggregate) != {"current_only", "history_enabled"}):
        raise ValueError("experimental_execution_v8_score_aggregate_invalid")
    for arm in ("current_only", "history_enabled"):
        counts = aggregate[arm]
        if (not isinstance(counts, Mapping)
                or set(counts) != _V8_AGGREGATE_FIELDS
                or any(type(counts.get(field)) is not int
                    for field in _V8_AGGREGATE_FIELDS)
                or counts != {
                    field: sum(row["metrics"]["per_arm"][arm][field]
                        for row in scored_rows)
                    for field in _V8_AGGREGATE_FIELDS
                }):
            raise ValueError("experimental_execution_v8_score_aggregate_mismatch")
    return {
        "schema_version": receipt["schema_version"],
        "status": receipt["status"],
        "score_receipt_digest": receipt["score_receipt_digest"],
        "score_receipt_file_sha256": "sha256:" + score_receipt_file_sha256,
        "precommit_digest": V8_PRECOMMIT_DIGEST,
        "execution_plan_digest": V8_EXECUTION_PLAN_DIGEST,
        "execution_receipt_digests": receipt["execution_receipt_digests"],
        "prompt_pair_manifest_digest": receipt[
            "prompt_pair_manifest_digest"],
        "fit_receipt_digest": receipt["fit_receipt_digest"],
        "validated_call_count": 128,
        "recurring_scoring_key_count": 64,
    }


def _probe_vector(value: Any, *, label: str) -> list[int]:
    if (not isinstance(value, Sequence)
            or isinstance(value, (str, bytes))
            or len(value) != PROBE_COUNT
            or any(type(item) is not int for item in value)
            or len(set(value)) != PROBE_COUNT):
        raise ValueError(label)
    return list(value)


def _plan_body(plan: Mapping[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in plan.items() if key != "plan_digest"}


def _validate_plan(*, plan: Mapping[str, Any],
        candidate: Mapping[str, Any], target_request: Mapping[str, Any],
        executor_source_sha256: str,
        interpreter_source_sha256: str) -> tuple[dict[str, Any], list[int]]:
    if (not isinstance(plan, Mapping)
            or plan.get("schema_version") != PLAN_SCHEMA
            or plan.get("status")
                != "owner_reverified_target_execution_plan_issued"
            or plan.get("scope") != SCOPE
            or plan.get("candidate_authority") is not False
            or plan.get("resident_integration") is not False
            or plan.get("production_execution_authority") is not False
            or plan.get("target_scoring_keys_read") is not False
            or plan.get("target_heldout_outputs_read") is not False
            or plan.get("model_inference_performed") is not False):
        raise ValueError("experimental_execution_plan_invalid")
    body = _plan_body(plan)
    plan_digest = _require_digest(plan.get("plan_digest"),
        "experimental_execution_plan_digest_invalid")
    if digest(body) != plan_digest:
        raise ValueError("experimental_execution_plan_digest_mismatch")

    prior_v8 = plan.get("prior_v8_score_receipt")
    prior_score_digest = _require_digest(
        prior_v8.get("score_receipt_digest")
            if isinstance(prior_v8, Mapping) else None,
        "experimental_execution_v8_score_digest_invalid")
    prior_score_file_digest = _require_digest(
        prior_v8.get("score_receipt_file_sha256")
            if isinstance(prior_v8, Mapping) else None,
        "experimental_execution_v8_score_file_digest_invalid")
    for field in ("prompt_pair_manifest_digest",
            "fit_receipt_digest"):
        _require_digest(prior_v8.get(field)
            if isinstance(prior_v8, Mapping) else None,
            "experimental_execution_v8_prior_binding_digest_invalid")
    prior_shards = (prior_v8.get("execution_receipt_digests")
        if isinstance(prior_v8, Mapping) else None)
    if (not isinstance(prior_shards, list) or len(prior_shards) != 4
            or any(not isinstance(row, Mapping)
                or set(row) != {"session_shard_index", "execution_receipt_digest"}
                or type(row.get("session_shard_index")) is not int
                or not 0 <= row["session_shard_index"] < 4
                for row in prior_shards)
            or {row["session_shard_index"] for row in prior_shards}
                != set(range(4))):
        raise ValueError("experimental_execution_v8_prior_shards_invalid")
    for row in prior_shards:
        _require_digest(row.get("execution_receipt_digest"),
            "experimental_execution_v8_prior_shards_invalid")
    if (not isinstance(prior_v8, Mapping)
            or set(prior_v8) != _V8_PRIOR_SCORE_FIELDS
            or prior_v8.get("schema_version")
                != "sentientos.context_bound_history_v8_score_receipt:v3"
            or prior_v8.get("status")
                != "64_task_cohort_scored_after_all_four_sessions_and_128_receipts_validated"
            or prior_v8.get("precommit_digest") != V8_PRECOMMIT_DIGEST
            or prior_v8.get("execution_plan_digest")
                != V8_EXECUTION_PLAN_DIGEST
            or prior_v8.get("validated_call_count") != 128
            or prior_v8.get("recurring_scoring_key_count") != 64
            or prior_v8.get("score_receipt_digest") != prior_score_digest
            or prior_v8.get("score_receipt_file_sha256")
                != prior_score_file_digest):
        raise ValueError("experimental_execution_v8_prerequisite_missing")

    candidate_body = _candidate_body(candidate)
    candidate_digest = candidate["candidate_digest"]
    source_proof = plan.get("source_owner_proof")
    target_proof = plan.get("target_owner_proof")
    decision = plan.get("retrieval_decision")
    if (not isinstance(source_proof, Mapping)
            or not isinstance(target_proof, Mapping)
            or not isinstance(decision, Mapping)):
        raise ValueError("experimental_execution_owner_proofs_missing")
    recomputed_decision = decide_v8_context_retrieval(
        target_owner_proof=target_proof, source_owner_proof=source_proof)
    if (dict(recomputed_decision) != dict(decision)
            or recomputed_decision.get("selected") is not True
            or plan.get("retrieval_decision_digest")
                != recomputed_decision.get("decision_digest")):
        raise ValueError("experimental_execution_retrieval_not_selected")

    rule = candidate_body.get("source_rule")
    rule_digest = digest(dict(rule))
    source_packets_digest = _require_digest(
        candidate_body.get("source_evidence_digest"),
        "experimental_execution_source_evidence_digest_invalid")
    if (source_proof.get("source_candidate_digest") != candidate_digest
            or plan.get("source_owner_proof_digest")
                != source_proof.get("proof_digest")
            or plan.get("target_owner_proof_digest")
                != target_proof.get("proof_digest")
            or source_proof.get("source_rule_digest") != rule_digest
            or source_proof.get("source_task_family_id") != AFFINE_FAMILY
            or source_proof.get("task_family_id") != AFFINE_FAMILY
            or plan.get("source_candidate_digest") != candidate_digest
            or plan.get("source_evidence_digest") != source_packets_digest
            or plan.get("source_rule_digest") != rule_digest
            or plan.get("source_task_family_id") != AFFINE_FAMILY):
        raise ValueError("experimental_execution_source_binding_invalid")

    descriptor = target_request.get("task_descriptor")
    if not isinstance(descriptor, Mapping):
        raise ValueError("experimental_execution_target_descriptor_invalid")
    probes = _probe_vector(descriptor.get("probe_inputs"),
        label="experimental_execution_target_probes_invalid")
    proof_probes = _probe_vector(target_proof.get("probe_inputs"),
        label="experimental_execution_target_proof_probes_invalid")
    probe_set_digest = digest(sorted(probes))
    if (probes != proof_probes
            or descriptor.get("task_digest") != plan.get("target_task_digest")
            or target_proof.get("task_digest") != plan.get("target_task_digest")
            or digest(dict(target_request)) != plan.get("target_request_digest")
            or target_proof.get("target_request_digest")
                != plan.get("target_request_digest")
            or descriptor.get("task_family_id") != AFFINE_FAMILY
            or descriptor.get("recurrence_context_id")
                != plan.get("target_context_id")
            or descriptor.get("recurrence_context_status") != "stable"
            or target_proof.get("recurrence_context_status") != "stable"
            or plan.get("target_probe_inputs") != probes
            or plan.get("target_probe_set_digest") != probe_set_digest
            or plan.get("target_owner_receipt_digest")
                != target_proof.get("owner_receipt_digest")):
        raise ValueError("experimental_execution_target_binding_invalid")

    if (plan.get("executor_source_sha256") != executor_source_sha256
            or plan.get("reference_interpreter_source_sha256")
                != interpreter_source_sha256
            or plan.get("reference_interpreter") != {
                "identity": REFERENCE_VERIFIER_ID,
                "version": REFERENCE_VERIFIER_VERSION,
                "dsl": DSL,
            }
            or plan.get("output_contract") != {
                "schema_version": RESULT_SCHEMA,
                "item_count": PROBE_COUNT,
                "maximum_serialized_bytes": MAX_RESULT_BYTES,
            }):
        raise ValueError("experimental_execution_implementation_binding_invalid")

    for probe in probes:
        evaluate(rule, probe)
    return dict(plan), probes


def _reissue_plan_inputs(value: Mapping[str, Any]
        ) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise ValueError("experimental_execution_owner_inputs_invalid")
    inputs = dict(value)
    allowed = _ISSUE_PLAN_REQUIRED_INPUTS | {"source_fact_id"}
    if (not _ISSUE_PLAN_REQUIRED_INPUTS.issubset(inputs)
            or not set(inputs).issubset(allowed)):
        raise ValueError("experimental_execution_owner_inputs_invalid")
    for field in ("target_request", "target_owner_receipt", "target_row",
            "source_packet", "source_candidate"):
        inputs[field] = deepcopy(inputs[field])
    return inputs


def issue_plan(*, v8_score_receipt_path: Path,
        target_request: Mapping[str, Any],
        target_request_file_bytes: bytes,
        target_owner_receipt: Mapping[str, Any],
        target_row: Mapping[str, Any],
        target_context_roster_path: Path,
        target_context_key_path: Path,
        target_workspace: Path,
        target_precommit_digest: str,
        expected_target_roster_file_sha256: str,
        expected_target_key_file_sha256: str,
        expected_target_builder_source_sha256: str,
        history_owner: Any,
        source_packet: Mapping[str, Any],
        source_candidate: Mapping[str, Any],
        source_task_family_id: str,
        source_cohort_plan_path: Path,
        source_roster_path: Path,
        source_key_path: Path,
        source_fact_id: str | None = None) -> dict[str, Any]:
    """Independently reverify both owners, then issue one selected-task plan."""
    prior_v8_score = _verify_v8_score_receipt(v8_score_receipt_path)
    candidate_body = _candidate_body(source_candidate)
    target_proof = verify_target_owner_receipt(
        receipt=target_owner_receipt, request=target_request,
        request_file_bytes=target_request_file_bytes,
        target_row=target_row, roster_path=target_context_roster_path,
        key_path=target_context_key_path, workspace=target_workspace,
        precommit_digest=target_precommit_digest,
        expected_roster_file_sha256=expected_target_roster_file_sha256,
        expected_key_file_sha256=expected_target_key_file_sha256,
        expected_builder_source_sha256=expected_target_builder_source_sha256)
    source_proof = verify_source_owner_proof(owner=history_owner,
        source_packet=source_packet, source_rule_candidate=source_candidate,
        source_task_family_id=source_task_family_id,
        source_cohort_plan_path=source_cohort_plan_path,
        source_roster_path=source_roster_path, source_key_path=source_key_path,
        source_fact_id=source_fact_id)
    decision = decide_v8_context_retrieval(
        target_owner_proof=target_proof, source_owner_proof=source_proof)
    if decision.get("selected") is not True:
        raise ValueError("experimental_execution_context_not_applicable")

    candidate_digest = source_candidate["candidate_digest"]
    rule = candidate_body["source_rule"]
    rule_digest = digest(dict(rule))
    if (source_proof.get("source_candidate_digest") != candidate_digest
            or source_proof.get("source_rule_digest") != rule_digest):
        raise ValueError("experimental_execution_owner_candidate_mismatch")
    descriptor = target_request.get("task_descriptor")
    if not isinstance(descriptor, Mapping):
        raise ValueError("experimental_execution_target_descriptor_invalid")
    probes = _probe_vector(descriptor.get("probe_inputs"),
        label="experimental_execution_target_probes_invalid")
    if probes != target_proof.get("probe_inputs"):
        raise ValueError("experimental_execution_target_probe_mismatch")

    body = {
        "schema_version": PLAN_SCHEMA,
        "status": "owner_reverified_target_execution_plan_issued",
        "scope": SCOPE,
        "prior_v8_score_receipt": prior_v8_score,
        "source_candidate_digest": candidate_digest,
        "source_evidence_digest": candidate_body["source_evidence_digest"],
        "source_task_family_id": source_task_family_id,
        "source_rule_digest": rule_digest,
        "dsl": DSL,
        "reference_interpreter": {
            "identity": REFERENCE_VERIFIER_ID,
            "version": REFERENCE_VERIFIER_VERSION,
            "dsl": DSL,
        },
        "reference_interpreter_source_sha256": _source_sha256(
            Path(interpreter.__file__).resolve(strict=True)),
        "executor_source_sha256": _source_sha256(Path(__file__).resolve(
            strict=True)),
        "source_owner_proof": source_proof,
        "source_owner_proof_digest": source_proof["proof_digest"],
        "target_owner_proof": target_proof,
        "target_owner_proof_digest": target_proof["proof_digest"],
        "retrieval_decision": decision,
        "retrieval_decision_digest": decision["decision_digest"],
        "target_request_digest": digest(dict(target_request)),
        "target_task_digest": descriptor["task_digest"],
        "target_probe_inputs": probes,
        "target_probe_set_digest": digest(sorted(probes)),
        "target_context_id": descriptor.get("recurrence_context_id"),
        "target_context_status": descriptor.get(
            "recurrence_context_status"),
        "target_owner_receipt_digest": target_proof["owner_receipt_digest"],
        "output_contract": {
            "schema_version": RESULT_SCHEMA,
            "item_count": PROBE_COUNT,
            "maximum_serialized_bytes": MAX_RESULT_BYTES,
        },
        "execution_posture": {
            "owner_reverification": "source_and_target_owner_inputs",
            "rule_application_filesystem_access": False,
            "rule_application_network_access": False,
            "target_scoring_keys_read": False,
            "target_heldout_outputs_read": False,
            "model_inference_performed": False,
            "resident_memory_write": False,
        },
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "production_execution_authority": False,
    }
    plan = {**body, "plan_digest": digest(body)}
    _validate_plan(plan=plan, candidate=source_candidate,
        target_request=target_request,
        executor_source_sha256=plan["executor_source_sha256"],
        interpreter_source_sha256=plan[
            "reference_interpreter_source_sha256"])
    return plan


def execute_plan(*, plan: Mapping[str, Any],
        owner_inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Reverify both owners, then pass only the reissued plan to the executor."""
    inputs = _reissue_plan_inputs(owner_inputs)
    checked_plan = issue_plan(**inputs)
    if not isinstance(plan, Mapping) or dict(plan) != checked_plan:
        raise ValueError("experimental_execution_plan_not_owner_reissued")
    core_receipt = _execute_reissued_plan(plan=checked_plan,
        source_candidate=inputs["source_candidate"],
        target_request=inputs["target_request"])
    body = {key: value for key, value in core_receipt.items()
        if key != "receipt_digest"}
    body["owner_proofs_reverified_by_execution_coordinator"] = True
    body["owner_input_filesystem_access"] = (
        "source_and_target_owner_gates_only")
    encoded = (json.dumps(body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_RESULT_BYTES:
        raise ValueError("experimental_execution_result_limit_exceeded")
    return {**body, "receipt_digest": digest(body)}


def _execute_reissued_plan(*, plan: Mapping[str, Any],
        source_candidate: Mapping[str, Any],
        target_request: Mapping[str, Any]) -> dict[str, Any]:
    """Pure bounded interpreter core for an already reissued owner plan."""
    executor_source_sha256 = plan["executor_source_sha256"]
    interpreter_source_sha256 = plan[
        "reference_interpreter_source_sha256"]
    checked_plan, probes = _validate_plan(plan=plan,
        candidate=source_candidate, target_request=target_request,
        executor_source_sha256=executor_source_sha256,
        interpreter_source_sha256=interpreter_source_sha256)
    rule = source_candidate["source_rule"]
    outputs = [evaluate(rule, probe) for probe in probes]
    body = {
        "schema_version": RECEIPT_SCHEMA,
        "status": "bounded_rule_applied_to_one_owner_verified_target",
        "plan_digest": checked_plan["plan_digest"],
        "source_candidate_digest": checked_plan["source_candidate_digest"],
        "source_rule_digest": checked_plan["source_rule_digest"],
        "target_task_digest": checked_plan["target_task_digest"],
        "target_probe_set_digest": checked_plan[
            "target_probe_set_digest"],
        "executor_source_sha256": executor_source_sha256,
        "reference_interpreter_source_sha256": (
            interpreter_source_sha256),
        "output_contract": checked_plan["output_contract"],
        "output_vector": outputs,
        "output_vector_digest": digest(outputs),
        "rule_application_filesystem_access": False,
        "rule_application_network_access": False,
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "resident_memory_write": False,
        "candidate_authority": False,
        "resident_integration": False,
        "production_execution_authority": False,
    }
    encoded = (json.dumps(body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if len(encoded) > MAX_RESULT_BYTES:
        raise ValueError("experimental_execution_result_limit_exceeded")
    return {**body, "receipt_digest": digest(body)}


def verify_execution_receipt(*, receipt: Mapping[str, Any],
        plan: Mapping[str, Any], owner_inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Reverify both owners, recompute, and reject receipt substitution."""
    expected = execute_plan(plan=plan, owner_inputs=owner_inputs)
    if not isinstance(receipt, Mapping) or dict(receipt) != expected:
        raise ValueError("experimental_execution_receipt_invalid")
    return {
        "status": "bounded_execution_receipt_reverified",
        "receipt_digest": expected["receipt_digest"],
        "output_vector_digest": expected["output_vector_digest"],
        "owner_proofs_reverified": True,
        "rule_application_filesystem_access": False,
        "rule_application_network_access": False,
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "resident_integration": False,
        "production_execution_authority": False,
    }
