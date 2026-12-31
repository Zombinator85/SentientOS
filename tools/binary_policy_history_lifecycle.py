"""Trusted driver for one sealed binary-policy acquisition task.

The driver coordinates the existing isolated runner and oracle actions. It
never sends a reference program or held-out answer to a runner. Every child
process must return a cost receipt; callers can then bind those receipts to a
source policy or target arm/generation in the lifecycle ledger.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Mapping, Sequence
from typing import Any


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_ORACLE_SCHEMA = "sentientos.binary_policy_history_baseline_oracle_request:v1"
_RUNNER_SCHEMA = "sentientos.binary_policy_history_runner_request:v1"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _coordinator_peak_memory_bytes() -> int | None:
    """Read this isolated coordinator process's high-water resident memory."""
    if os.name != "posix":
        return None
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (ImportError, OSError, AttributeError):
        return None
    if type(value) not in {int, float} or value <= 0:
        return None
    # Linux reports KiB; macOS reports bytes. The lifecycle runs in WSL/Linux.
    return int(value * 1024)


class BinaryHistoryLifecycleError(ValueError):
    """A sealed binary-policy lifecycle step failed a binding check."""


def binary_policy_history_protocol_plan(*, max_feedback_labels: int | None = None
        ) -> dict[str, Any]:
    """Return the answer-free design pinned into a fresh baseline freeze."""
    from sentientos.experimental_binary_feedback_acquisition import (
        QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY,
    )
    from work.binary_policy_history_baseline_scorer import (
        ARMS, DEPTHS_PER_GENERATION, GENERATIONS, REQUIRED_DEPTHS,
        TASKS_PER_GENERATION,
    )
    from work.binary_policy_history_candidate_library import (
        ARCHIVE_SCHEMA, MAX_CANDIDATES,
    )
    from work.binary_policy_history_baseline_scorer import (
        baseline_target_family_definitions, baseline_source_family_definitions,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        TEXT_MODULO_CANDIDATE_GRAMMAR,
    )
    semantic = {"schema_version":
            "sentientos.binary_policy_history_lifecycle_protocol:v6",
        "source_task_count": 14,
        "source_policy_ids": [QUERY_POLICY_MAX_ENTROPY,
            QUERY_POLICY_FIRST_SPLIT],
        "generation_count": GENERATIONS,
        "tasks_per_generation": TASKS_PER_GENERATION,
        "required_minimum_depths": list(REQUIRED_DEPTHS),
        "depths_per_generation": DEPTHS_PER_GENERATION,
        "matched_arms": list(ARMS),
        "candidate_count_upper_bound": MAX_CANDIDATES,
        "candidate_archive_schema": ARCHIVE_SCHEMA,
        "target_family_definitions": baseline_target_family_definitions(),
        "source_family_definitions": baseline_source_family_definitions(),
        "minimum_depth_grammar_id": TEXT_MODULO_CANDIDATE_GRAMMAR,
        "target_candidate_normal_form":
            "two_ordered_cohort_literal_replacements_before_modulo:v2",
        "target_acquisition_probe_policy":
            "balanced_archive_distinguishing_cover_with_minimum_depth:v2",
        "target_acquisition_probe_count": 8,
        "target_signature_unique_among_archive_candidates": True,
        "answer_free_preserved_bundle_overlap_audit_required": True,
        "fresh_program_overlap_policy":
            "exclude-preserved-direct-residues-and-use-fresh-source-literals:v1",
        "feedback": "oracle_signed_binary_output_match:v1",
        "qualification_precedes_heldout_scoring": True,
        "static_history_scope": "source_close_only",
        "cumulative_history_scope": "contiguous_prior_generation_closes",
        "irrelevant_history_isolation": True,
        "generation_selection_replay_required": True,
        "runner_process_cost_receipts_required": True,
        "coordinator_cost_scopes": ["setup_and_lifecycle", "cost_reduction"],
        "coordinator_cpu_clock": "time.process_time_ns:v1",
        "gpu_or_model_inference": False,
        "authority": False}
    if max_feedback_labels is not None:
        if type(max_feedback_labels) is not int or max_feedback_labels < 0:
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_feedback_budget_invalid")
        semantic["schema_version"] = (
            "sentientos.binary_policy_history_lifecycle_protocol:v7")
        semantic["max_feedback_labels_per_task"] = max_feedback_labels
    return {**semantic, "protocol_digest": _digest(semantic)}


def prepare_binary_policy_history_baseline(*, runtime: Any,
        max_feedback_labels: int | None = None
        ) -> dict[str, Any]:
    """Run the disposable boundary preflight and freeze a current baseline.

    Existing sealed bundles are reused only when their protocol, signer, and
    implementation pins match. The custodian action refuses to overwrite a
    conflicting frozen bundle.
    """
    if (runtime is None
            or not callable(getattr(runtime, "run_os_boundary_preflight", None))
            or not callable(getattr(runtime, "oracle_public_identity", None))
            or not callable(getattr(runtime, "custodian_action", None))
            or not callable(getattr(runtime, "load_binary_history_bundle", None))):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_runtime_invalid")
    from tools.score_boolean_procedure_cycle_packets import (
        _valid_binary_history_overlap_audit,
        current_implementation_file_digests, current_scorer_software_digest,
    )
    plan = binary_policy_history_protocol_plan(
        max_feedback_labels=max_feedback_labels)
    implementation_digests = current_implementation_file_digests()
    bundle_version = _digest({"protocol_digest": plan["protocol_digest"],
        "implementation_file_digests": implementation_digests})[7:23]
    bundle_name = f"binary-history-baseline-bundle-{bundle_version}.json"
    preflight = runtime.run_os_boundary_preflight(
        target_tasks_per_generation=6)
    if (not isinstance(preflight, Mapping)
            or preflight.get("status") != "passed"
            or preflight.get("authority") is not False):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_os_preflight_invalid")
    identity, identity_cost = runtime.oracle_public_identity()
    if (not isinstance(identity, Mapping)
            or identity.get("authority") is not False
            or not isinstance(identity.get("signing_key_id"), str)
            or not isinstance(identity.get("oracle_public_key_hex"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                identity["oracle_public_key_hex"]) is None):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_oracle_identity_invalid")
    signing_key_id = identity["signing_key_id"]
    identity_receipt = _require_cost(measurement=identity_cost,
        role="oracle-control", receipt_arm=None, scope_id="setup-identity",
        scope_arm="setup", request_name="ensure-key",
        payload_digest=_digest({}))
    request_name = f"binary-history-baseline-freeze-{bundle_version}.json"
    freeze_payload = {"action": "prepare_binary_history_baseline",
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": signing_key_id, "bundle_name": bundle_name}
    # The request is immutable and its digest is reproduced by the cost audit.
    freeze_envelope, freeze_cost = runtime.custodian_action(
        request_name=request_name, payload=freeze_payload)
    from tools.cognition_cycle_lifecycle_supervisor import _custodian_summary
    freeze_response = _custodian_summary(response=freeze_envelope,
        action="prepare_binary_history_baseline")
    freeze_receipt = _require_cost(measurement=freeze_cost,
        role="custodian", receipt_arm=None, scope_id="setup-freeze",
        scope_arm="setup", request_name=request_name,
        payload_digest=_digest(freeze_payload))
    bundle = runtime.load_binary_history_bundle(bundle_name=bundle_name)
    freeze = bundle.get("freeze") if isinstance(bundle, Mapping) else None
    if (not isinstance(freeze_response, Mapping)
            or freeze_response.get("authority") is not False
            or freeze_response.get("answer_values_recorded") is not False
            or freeze_response.get("protocol_digest") != plan["protocol_digest"]
            or freeze_response.get("bundle_name") != bundle_name
            or not isinstance(freeze, Mapping)
            or freeze.get("protocol_digest") != plan["protocol_digest"]
            or freeze.get("signing_key_id") != signing_key_id
            or freeze.get("implementation_file_digests")
                != current_implementation_file_digests()
            or freeze.get("scorer_software_digest")
                != current_scorer_software_digest()
            or not _valid_binary_history_overlap_audit(
                freeze.get("preserved_bundle_overlap_audit"))
            or freeze.get("preserved_bundle_overlap_audit_digest")
                != freeze["preserved_bundle_overlap_audit"].get(
                    "audit_digest")
            or freeze_response.get("freeze_digest")
                != freeze.get("freeze_digest")):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_current_freeze_invalid")
    return {"protocol_plan": plan, "preflight_receipt": dict(preflight),
        "bundle": bundle, "signing_key_id": signing_key_id,
        "bundle_name": bundle_name,
        "oracle_public_key_hex": identity["oracle_public_key_hex"],
        "process_costs": [{**identity_receipt, "lifecycle_scope": "setup"},
            {**freeze_receipt, "lifecycle_scope": "setup"}],
        "answer_values_revealed": False, "authority": False}


def _require_cost(*, measurement: Any, role: str, receipt_arm: str | None,
        scope_id: str, scope_arm: str, request_name: str,
        payload_digest: str) -> dict[str, Any]:
    if not isinstance(measurement, Mapping):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_cost_receipt_missing")
    required = {"wall_clock_ns", "cpu_time_ns", "peak_memory_bytes",
        "receipt_ref"}
    ref = measurement.get("receipt_ref")
    if (set(measurement) != required
            or type(measurement.get("wall_clock_ns")) is not int
            or measurement["wall_clock_ns"] < 0
            or any(measurement.get(field) is not None
                and (type(measurement[field]) is not int
                    or measurement[field] < 0)
                for field in ("cpu_time_ns", "peak_memory_bytes"))
            or not isinstance(ref, Mapping)
            or not isinstance(payload_digest, str)
            or _DIGEST.fullmatch(payload_digest) is None
            or set(ref) != {"request_digest", "record_digest"}
            or any(not isinstance(ref.get(field), str)
                or _DIGEST.fullmatch(ref[field]) is None
                for field in ("request_digest", "record_digest"))):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_cost_receipt_invalid")
    return {"role": role, "receipt_arm_condition": receipt_arm,
        "scope_id": scope_id, "scope_arm_condition": scope_arm,
        "request_name": request_name, "payload_digest": payload_digest,
        "wall_clock_ns": measurement["wall_clock_ns"],
        "cpu_time_ns": measurement["cpu_time_ns"],
        "peak_memory_bytes": measurement["peak_memory_bytes"],
        "receipt_ref": dict(ref)}


def run_binary_policy_history_task(*, runtime: Any, request_prefix: str,
        arm_condition: str, task_digest: str, task_family_id: str,
        candidates: Sequence[Mapping[str, Any]],
        acquisition_probe_pool: Sequence[Mapping[str, Any]],
        selected_query_policy_id: str,
        policy_selection_receipt_digest: str,
        freeze_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        oracle_public_key_hex: str,
        history_condition: str | None = None,
        source_close_result_name: str | None = None,
        generation_index: int | None = None,
        prior_generation_result_names: list[str] | None = None,
        max_feedback_labels: int | None = None
        ) -> dict[str, Any]:
    """Run a task to completion, binding every isolated child cost receipt.

    ``history_condition=None`` is the empty-history path used by paired source
    acquisition and the no-history target control. Other target arms pass the
    sealed source close and, for cumulative history, the contiguous prefix of
    prior generation results.
    """
    if (runtime is None or not callable(getattr(runtime, "runner_request", None))
            or not callable(getattr(runtime, "oracle_request", None))):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_runtime_invalid")
    if (not isinstance(request_prefix, str)
            or _NAME.fullmatch(request_prefix + ".json") is None
            or not isinstance(arm_condition, str)
            or arm_condition not in {"no-history", "static-relevant",
                "cumulative-relevant", "irrelevant-history"}
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in (task_digest, policy_selection_receipt_digest,
                    freeze_digest, protocol_digest, scorer_software_digest))
            or not isinstance(task_family_id, str)
            or _ID.fullmatch(task_family_id) is None
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or selected_query_policy_id not in {
                "maximum_entropy:v1", "first_discriminating_split:v1"}
            or not isinstance(oracle_public_key_hex, str)
            or re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex) is None):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_binding_invalid")
    has_history = history_condition is not None
    if has_history:
        if (history_condition not in {"static-relevant", "irrelevant-history",
                "cumulative-relevant"}
                or not isinstance(source_close_result_name, str)
                or _NAME.fullmatch(source_close_result_name) is None
                or not source_close_result_name.endswith(".result.json")):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_history_invalid")
        if history_condition == "cumulative-relevant":
            from work.binary_policy_history_baseline_scorer import GENERATIONS

            if (type(generation_index) is not int or generation_index < 0
                    or generation_index >= GENERATIONS
                    or not isinstance(prior_generation_result_names, list)
                    or len(prior_generation_result_names) != generation_index
                    or any(not isinstance(name, str)
                        or _NAME.fullmatch(name) is None
                        or not name.endswith(".result.json")
                        for name in prior_generation_result_names)
                    or len(set(prior_generation_result_names))
                        != len(prior_generation_result_names)):
                raise BinaryHistoryLifecycleError(
                    "binary_history_lifecycle_history_prefix_invalid")
        elif generation_index is not None or prior_generation_result_names is not None:
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_history_prefix_invalid")
    elif (source_close_result_name is not None or generation_index is not None
            or prior_generation_result_names is not None):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_history_invalid")

    # The function is passed only a task commitment and candidate/probe view;
    # equality below prevents a caller from crossing task boundaries.
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes, bytearray)) or not candidates
            or not isinstance(acquisition_probe_pool, Sequence)
            or isinstance(acquisition_probe_pool, (str, bytes, bytearray))
            or not acquisition_probe_pool
            or any(not isinstance(row, Mapping)
                or row.get("task_family_id") != task_family_id
                for row in candidates)):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_candidate_scope_invalid")
    if (max_feedback_labels is not None
            and (type(max_feedback_labels) is not int
                or max_feedback_labels < 0
                or max_feedback_labels > len(acquisition_probe_pool))):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_feedback_budget_invalid")

    common = {"schema_version": _RUNNER_SCHEMA,
        "arm_condition": arm_condition, "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id, "task_digest": task_digest,
        "task_family_id": task_family_id,
        "policy_selection_receipt_digest": policy_selection_receipt_digest,
        "oracle_public_key_hex": oracle_public_key_hex}
    costs: list[dict[str, Any]] = []
    prior_feedback_packets: list[dict[str, Any]] = []
    begin_name = request_prefix + "-begin.json"
    begin_request = {**common, "action": "begin", "candidates": candidates,
        "acquisition_probe_pool": acquisition_probe_pool,
        "selected_query_policy_id": selected_query_policy_id}
    if max_feedback_labels is not None:
        begin_request["max_feedback_labels"] = max_feedback_labels
    packet, measurement = runtime.runner_request(arm_condition=arm_condition,
        request_name=begin_name, payload=begin_request)
    costs.append(_require_cost(measurement=measurement, role="runner",
        receipt_arm=arm_condition, scope_id=request_prefix,
        scope_arm=arm_condition, request_name=begin_name,
        payload_digest=_digest(begin_request)))
    expected_response_name = begin_name[:-5] + ".response.json"

    sequence_index = 0
    while packet.get("status") == "feedback_pending":
        feedback_request = packet.get("feedback_request")
        session = packet.get("session")
        if (not isinstance(feedback_request, Mapping)
                or not isinstance(session, Mapping)
                or not isinstance(session.get("feedback_records"), list)
                or feedback_request.get("task_digest") != task_digest
                or feedback_request.get("task_family_id") != task_family_id
                or feedback_request.get("policy_selection_receipt_digest")
                    != policy_selection_receipt_digest
                or not isinstance(feedback_request.get("query"), Mapping)
                or len(session.get("feedback_records", [])) != sequence_index):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_feedback_request_invalid")
        oracle_request: dict[str, Any] = {
            "schema_version": _ORACLE_SCHEMA,
            "action": "binary_history_feedback",
            "freeze_digest": freeze_digest,
            "task_digest": task_digest,
            "task_family_id": task_family_id,
            "selected_query_policy_id": selected_query_policy_id,
            "policy_selection_receipt_digest": policy_selection_receipt_digest,
            "sequence_index": sequence_index,
            "query": dict(feedback_request["query"]),
        }
        if prior_feedback_packets:
            oracle_request["prior_feedback_packets"] = list(
                prior_feedback_packets)
        if has_history:
            oracle_request.update({"history_condition": history_condition,
                "source_close_result_name": source_close_result_name})
            if history_condition == "cumulative-relevant":
                oracle_request.update({"generation_index": generation_index,
                    "prior_generation_result_names": prior_generation_result_names})
        oracle_name = f"cycle-score-{request_prefix}-feedback-{sequence_index}.json"
        oracle_packet, oracle_measurement = runtime.oracle_request(
            request_name=oracle_name, payload=oracle_request)
        costs.append(_require_cost(measurement=oracle_measurement,
            role="oracle", receipt_arm=None, scope_id=request_prefix,
            scope_arm=arm_condition, request_name=oracle_name,
            payload_digest=_digest(oracle_request)))
        signed_feedback = (oracle_packet.get("feedback_packet")
            if isinstance(oracle_packet, Mapping) else None)
        if (not isinstance(oracle_packet, Mapping)
                or oracle_packet.get("action") != "binary_history_feedback"
                or oracle_packet.get("freeze_digest") != freeze_digest
                or oracle_packet.get("task_digest") != task_digest
                or oracle_packet.get("task_family_id") != task_family_id
                or oracle_packet.get("selected_query_policy_id")
                    != selected_query_policy_id
                or oracle_packet.get("policy_selection_receipt_digest")
                    != policy_selection_receipt_digest
                or oracle_packet.get("sequence_index") != sequence_index
                or not isinstance(signed_feedback, Mapping)
                or signed_feedback.get("raw_target_output_released") is not False
                or signed_feedback.get("authority") is not False):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_feedback_binding_invalid")
        prior_feedback_packets.append(dict(oracle_packet))
        advance_name = f"{request_prefix}-feedback-{sequence_index}.json"
        advance_request = {**common, "action": "advance",
            "session": dict(session), "feedback_packet": dict(signed_feedback)}
        packet, runner_measurement = runtime.runner_request(
            arm_condition=arm_condition, request_name=advance_name,
            payload=advance_request)
        costs.append(_require_cost(measurement=runner_measurement,
            role="runner", receipt_arm=arm_condition,
            scope_id=request_prefix, scope_arm=arm_condition,
            request_name=advance_name,
            payload_digest=_digest(advance_request)))
        expected_response_name = advance_name[:-5] + ".response.json"
        sequence_index += 1

    if (not isinstance(packet, Mapping)
            or packet.get("status") not in {"candidate", "abstained"}
            or not isinstance(packet.get("response"), Mapping)
            or not isinstance(packet.get("acquisition_receipt"), Mapping)
            or packet.get("task_digest") != task_digest
            or packet.get("arm_condition") != arm_condition
            or packet.get("policy_selection_receipt_digest")
                != policy_selection_receipt_digest
            or packet.get("target_output_value_accessed") is not False
            or packet.get("authority") is not False):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_terminal_packet_invalid")
    receipt = packet["acquisition_receipt"]
    if (receipt.get("task_digest") != task_digest
            or receipt.get("task_family_id") != task_family_id
            or receipt.get("selected_query_policy_id") != selected_query_policy_id
            or receipt.get("policy_selection_receipt_digest")
                != policy_selection_receipt_digest
            or type(receipt.get("feedback_label_count")) is not int
            or receipt.get("feedback_label_count") != sequence_index
            or not isinstance(receipt.get("feedback_records"), list)
            or len(receipt["feedback_records"]) != sequence_index
            or receipt.get("acquisition_digest") != _digest({
                key: value for key, value in receipt.items()
                if key != "acquisition_digest"})):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_acquisition_receipt_invalid")
    return {"response_name": expected_response_name,
        "response_packet": dict(packet),
        "selected_query_policy_id": selected_query_policy_id,
        "policy_selection_receipt_digest": policy_selection_receipt_digest,
        "feedback_label_count": sequence_index,
        "feedback_packets": [dict(row) for row in prior_feedback_packets],
        "process_costs": costs}


def _generation_public_score_summary(*, close_packet: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Reduce a verified close packet to counts without probe-level outcomes."""
    from work.binary_policy_history_baseline_scorer import ARMS

    close = close_packet.get("close_receipt")
    scores = close_packet.get("score_packets_by_arm")
    qualified = (close.get("qualified_task_count_by_arm")
        if isinstance(close, Mapping) else None)
    task_digests = (close.get("task_digests_by_arm")
        if isinstance(close, Mapping) else None)
    if (not isinstance(scores, Mapping) or set(scores) != set(ARMS)
            or not isinstance(qualified, Mapping)
            or set(qualified) != set(ARMS)
            or not isinstance(task_digests, Mapping)
            or set(task_digests) != set(ARMS)):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_generation_summary_invalid")
    by_arm = {}
    for arm in ARMS:
        arm_scores = scores[arm]
        arm_tasks = task_digests[arm]
        if (not isinstance(arm_scores, Mapping)
                or not isinstance(arm_tasks, list)
                or set(arm_scores) != set(arm_tasks)
                or type(qualified[arm]) is not int
                or not 0 <= qualified[arm] <= len(arm_tasks)):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_generation_summary_invalid")
        correct = wrong = abstained = invalid = scored = qualified_tasks = 0
        for task_digest in arm_tasks:
            packet = arm_scores[task_digest]
            if not isinstance(packet, Mapping):
                raise BinaryHistoryLifecycleError(
                    "binary_history_lifecycle_generation_summary_invalid")
            if packet.get("candidate_qualified") is not True:
                if packet.get("score") is not None:
                    raise BinaryHistoryLifecycleError(
                        "binary_history_lifecycle_generation_summary_invalid")
                continue
            score = packet.get("score")
            outcomes = (score.get("outcomes_by_role", {}).get("heldout")
                if isinstance(score, Mapping) else None)
            if (not isinstance(outcomes, Mapping)
                    or set(outcomes) != {
                        "correct", "wrong", "abstained", "invalid"}
                    or any(type(value) is not int or value < 0
                        for value in outcomes.values())):
                raise BinaryHistoryLifecycleError(
                    "binary_history_lifecycle_generation_summary_invalid")
            correct += outcomes["correct"]
            wrong += outcomes["wrong"]
            abstained += outcomes["abstained"]
            invalid += outcomes["invalid"]
            scored += sum(outcomes.values())
            qualified_tasks += 1
        if qualified_tasks != qualified[arm]:
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_generation_summary_invalid")
        by_arm[arm] = {"task_count": len(arm_tasks),
            "qualified_task_count": qualified_tasks,
            "unqualified_task_count": len(arm_tasks) - qualified_tasks,
            "heldout_correct_probe_count": correct,
            "heldout_wrong_probe_count": wrong,
            "heldout_abstained_probe_count": abstained,
            "heldout_invalid_probe_count": invalid,
            "heldout_scored_probe_count": scored,
            "heldout_accuracy_numerator": correct,
            "heldout_accuracy_denominator": scored,
            "heldout_accuracy": (correct / scored if scored else None)}
    return {"schema_version":
            "sentientos.binary_policy_history_generation_public_summary:v1",
        "generation_index": close.get("generation_index"),
        "by_arm": by_arm, "answer_values_revealed": False,
        "authority": False}


def run_binary_policy_history_lifecycle(*, runtime: Any,
        bundle: Mapping[str, Any], signing_key_id: str,
        oracle_public_key_hex: str,
        preflight_receipt: Mapping[str, Any],
        max_feedback_labels: int | None = None) -> dict[str, Any]:
    """Execute the frozen source plus three-generation matched baseline.

    The caller must be the trusted WSL supervisor and supply the already
    sealed private bundle. This function never writes or regenerates it. The
    only values sent to runner identities are candidate programs, acquisition
    inputs, selected policy IDs, and signed one-bit feedback.
    """
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PublicKey,
    )
    from sentientos.experimental_binary_feedback_acquisition import (
        QUERY_POLICY_FIRST_SPLIT, QUERY_POLICY_MAX_ENTROPY,
    )
    from tools.score_boolean_procedure_cycle_packets import (
        verify_binary_generation_selector_replay_attestation,
    )
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )
    from work.binary_policy_history_baseline_scorer import (
        ARMS, GENERATIONS, TASKS_PER_GENERATION,
        build_binary_policy_history_empty_history_selection,
        verify_baseline_generation_close,
        verify_binary_policy_history_source_close,
    )
    from work.binary_policy_history_candidate_library import (
        verify_binary_policy_history_candidate_library,
    )

    expected_plan_digest = binary_policy_history_protocol_plan(
        max_feedback_labels=max_feedback_labels)[
        "protocol_digest"]

    if (runtime is None or not isinstance(preflight_receipt, Mapping)
            or preflight_receipt.get("status") != "passed"
            or preflight_receipt.get("authority") is not False
            or not isinstance(bundle, Mapping)
            or set(bundle) != {"schema_version", "freeze", "target_cohort",
                "source_roster", "candidate_archive"}
            or bundle.get("schema_version") !=
                "sentientos.binary_policy_history_baseline_bundle:v1"
            or not isinstance(bundle.get("freeze"), Mapping)
            or not isinstance(bundle.get("target_cohort"), Mapping)
            or not isinstance(bundle.get("source_roster"), Mapping)
            or not isinstance(bundle.get("candidate_archive"), Mapping)
            or not isinstance(signing_key_id, str)
            or not isinstance(oracle_public_key_hex, str)
            or re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex) is None):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_bundle_invalid")
    freeze = bundle["freeze"]
    target = bundle["target_cohort"]
    source = bundle["source_roster"]
    archive = bundle["candidate_archive"]
    freeze_digest = freeze.get("freeze_digest")
    protocol_digest = freeze.get("protocol_digest")
    scorer_digest = freeze.get("scorer_software_digest")
    public_key = bytes.fromhex(oracle_public_key_hex)
    if (freeze.get("signing_key_id") != signing_key_id
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in (freeze_digest, protocol_digest, scorer_digest))
            or freeze_digest != _digest({key: value
                for key, value in freeze.items() if key != "freeze_digest"})
            or protocol_digest != expected_plan_digest
            or target.get("protocol_digest") != protocol_digest
            or len(source.get("tasks", [])) != 14
            or len(target.get("tasks", [])) != 18):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_freeze_binding_invalid")
    lifecycle_run_id = freeze_digest[7:23]
    try:
        verify_binary_policy_history_candidate_library(cohort=target,
            archive=archive, source_tasks=source["tasks"])
    except (KeyError, TypeError, ValueError) as exc:
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_archive_invalid") from exc

    all_costs: list[dict[str, Any]] = []
    source_response_names: dict[str, dict[str, str]] = {
        QUERY_POLICY_MAX_ENTROPY: {}, QUERY_POLICY_FIRST_SPLIT: {}}
    for policy_id in (QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT):
        policy_slug = "max" if policy_id == QUERY_POLICY_MAX_ENTROPY else "split"
        for index, task in enumerate(source["tasks"]):
            task_digest = boolean_procedure_task_digest(task=task)
            candidates = [candidate for candidate in archive["candidates"]
                if candidate.get("task_family_id") == task["task_family_id"]]
            probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                for row in task["probe_rows"]
                if row.get("role") == "acquisition"]
            selection, _, _, _ = build_binary_policy_history_empty_history_selection(
                candidates=candidates, acquisition_probe_pool=probes,
                task=task, freeze_digest=freeze_digest,
                default_strategy_id=policy_id)
            prefix = f"bhr-{lifecycle_run_id}-source-{policy_slug}-t{index:02d}"
            result = run_binary_policy_history_task(runtime=runtime,
                request_prefix=prefix, arm_condition="no-history",
                task_digest=task_digest, task_family_id=task["task_family_id"],
                candidates=candidates, acquisition_probe_pool=probes,
                selected_query_policy_id=policy_id,
                policy_selection_receipt_digest=selection[
                    "selection_receipt_digest"],
                freeze_digest=freeze_digest, protocol_digest=protocol_digest,
                scorer_software_digest=scorer_digest,
                signing_key_id=signing_key_id,
                oracle_public_key_hex=oracle_public_key_hex,
                max_feedback_labels=max_feedback_labels)
            source_response_names[policy_id][task_digest] = result["response_name"]
            task_cost_binding = {
                "task_feedback_label_count": result["feedback_label_count"],
                "task_acquisition_receipt_digest": result["response_packet"][
                    "acquisition_receipt"]["acquisition_digest"]}
            all_costs.extend({**cost, "lifecycle_scope": "source",
                "source_policy_id": policy_id, "task_index": index,
                **task_cost_binding}
                for cost in result["process_costs"])

    source_close_name = (
        f"cycle-score-bhr-{lifecycle_run_id}-source-close.json")
    source_result_name = source_close_name[:-5] + ".result.json"
    source_close_payload = {
            "schema_version": _ORACLE_SCHEMA, "action": "binary_source_close",
            "freeze_digest": freeze_digest,
            "response_names_by_policy": source_response_names}
    source_close, source_close_cost = runtime.oracle_request(
        request_name=source_close_name, payload=source_close_payload)
    all_costs.append({**_require_cost(measurement=source_close_cost,
        role="oracle", receipt_arm=None, scope_id="source-close",
        scope_arm="source", request_name=source_close_name,
        payload_digest=_digest(source_close_payload)),
        "lifecycle_scope": "source-close"})
    try:
        source_close_packet = source_close["close_packet"]
        verify_binary_policy_history_source_close(
            close_packet=source_close_packet, source_roster=source,
            freeze_digest=freeze_digest, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest,
            signing_key_id=signing_key_id, public_key=public_key)
    except (KeyError, TypeError, ValueError) as exc:
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_source_close_invalid") from exc
    source_result_packet_digest = source_close.get("packet_digest")
    if (not isinstance(source_result_packet_digest, str)
            or _DIGEST.fullmatch(source_result_packet_digest) is None):
        raise BinaryHistoryLifecycleError(
            "binary_history_lifecycle_source_close_invalid")

    generation_result_names: list[str] = []
    generation_result_packet_digests: list[str] = []
    generation_score_summaries: list[dict[str, Any]] = []
    selected_policies_by_generation: list[dict[str, dict[str, str]]] = []
    for generation_index in range(GENERATIONS):
        tasks = target["tasks"][generation_index * TASKS_PER_GENERATION:
            (generation_index + 1) * TASKS_PER_GENERATION]
        response_names_by_arm: dict[str, dict[str, str]] = {
            arm: {} for arm in ARMS}
        selection_contexts: dict[str, dict[str, Any]] = {
            "no-history": {"history_condition": "no-history"},
            "static-relevant": {"history_condition": "static-relevant",
                "source_close_result_name": source_result_name},
            "cumulative-relevant": {"history_condition": "cumulative-relevant",
                "source_close_result_name": source_result_name,
                "prior_generation_result_names": list(generation_result_names)},
            "irrelevant-history": {"history_condition": "irrelevant-history",
                "source_close_result_name": source_result_name},
        }
        selected_by_arm: dict[str, dict[str, str]] = {
            arm: {} for arm in ARMS}
        for arm in ARMS:
            for task_index, task in enumerate(tasks):
                task_digest = boolean_procedure_task_digest(task=task)
                candidates = [candidate for candidate in archive["candidates"]
                    if candidate.get("task_family_id") == task["task_family_id"]]
                probes = [{"probe_id": row["probe_id"], "input": row["input"]}
                    for row in task["probe_rows"]
                    if row.get("role") == "acquisition"]
                if arm == "no-history":
                    selection, _, _, _ = (
                        build_binary_policy_history_empty_history_selection(
                            candidates=candidates, acquisition_probe_pool=probes,
                            task=task, freeze_digest=freeze_digest,
                            default_strategy_id=QUERY_POLICY_MAX_ENTROPY))
                    policy_id = selection["selected_strategy_id"]
                else:
                    selection_request: dict[str, Any] = {
                        "schema_version": _ORACLE_SCHEMA,
                        "action": "binary_history_policy_selection",
                        "freeze_digest": freeze_digest,
                        "task_digest": task_digest,
                        "history_condition": arm,
                        "source_close_result_name": source_result_name}
                    if arm == "cumulative-relevant":
                        selection_request.update({
                            "generation_index": generation_index,
                            "prior_generation_result_names": list(
                                generation_result_names)})
                    selection_name = (f"cycle-score-bhr-{lifecycle_run_id}-"
                        f"g{generation_index}-"
                        f"{arm[:4]}-select-t{task_index:02d}.json")
                    selection_packet, selection_cost = runtime.oracle_request(
                        request_name=selection_name, payload=selection_request)
                    all_costs.append({**_require_cost(measurement=selection_cost,
                        role="oracle", receipt_arm=None,
                        scope_id=f"g{generation_index}-{arm}-selection",
                        scope_arm=arm, request_name=selection_name,
                        payload_digest=_digest(selection_request)),
                        "lifecycle_scope": "target-selection",
                        "generation_index": generation_index,
                        "task_index": task_index})
                    selection = selection_packet.get("selection_receipt")
                    if (not isinstance(selection_packet, Mapping)
                            or selection_packet.get("action")
                                != "binary_history_policy_selection"
                            or selection_packet.get("freeze_digest") != freeze_digest
                            or selection_packet.get("task_digest") != task_digest
                            or selection_packet.get("history_condition") != arm
                            or not isinstance(selection, Mapping)):
                        raise BinaryHistoryLifecycleError(
                            "binary_history_lifecycle_selection_invalid")
                    policy_id = selection.get("selected_strategy_id")
                if (not isinstance(selection, Mapping)
                        or policy_id not in {QUERY_POLICY_MAX_ENTROPY,
                            QUERY_POLICY_FIRST_SPLIT}
                        or not isinstance(selection.get(
                            "selection_receipt_digest"), str)
                        or _DIGEST.fullmatch(selection[
                            "selection_receipt_digest"]) is None):
                    raise BinaryHistoryLifecycleError(
                        "binary_history_lifecycle_selection_invalid")
                selected_by_arm[arm][task_digest] = policy_id
                prefix = (f"bhr-{lifecycle_run_id}-g{generation_index}-"
                    f"{arm[:4]}-t{task_index:02d}")
                kwargs: dict[str, Any] = {}
                if arm != "no-history":
                    kwargs = {"history_condition": arm,
                        "source_close_result_name": source_result_name}
                    if arm == "cumulative-relevant":
                        kwargs.update({"generation_index": generation_index,
                            "prior_generation_result_names": list(
                                generation_result_names)})
                result = run_binary_policy_history_task(runtime=runtime,
                    request_prefix=prefix, arm_condition=arm,
                    task_digest=task_digest,
                    task_family_id=task["task_family_id"],
                    candidates=candidates, acquisition_probe_pool=probes,
                    selected_query_policy_id=policy_id,
                    policy_selection_receipt_digest=selection[
                        "selection_receipt_digest"],
                    freeze_digest=freeze_digest,
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_digest,
                    signing_key_id=signing_key_id,
                    oracle_public_key_hex=oracle_public_key_hex,
                    max_feedback_labels=max_feedback_labels, **kwargs)
                response_names_by_arm[arm][task_digest] = result["response_name"]
                task_cost_binding = {
                    "task_feedback_label_count": result[
                        "feedback_label_count"],
                    "task_acquisition_receipt_digest": result[
                        "response_packet"]["acquisition_receipt"][
                            "acquisition_digest"]}
                all_costs.extend({**cost, "lifecycle_scope": "target-task",
                    "generation_index": generation_index,
                    "task_index": task_index, **task_cost_binding}
                    for cost in result["process_costs"])
        generation_name = (
            f"cycle-score-bhr-{lifecycle_run_id}-g{generation_index}-close.json")
        generation_result_name = generation_name[:-5] + ".result.json"
        generation_payload = {
                "schema_version":
                    "sentientos.binary_policy_history_baseline_generation_close_request:v3",
                "action": "binary_generation_close",
                "freeze_digest": freeze_digest,
                "generation_index": generation_index,
                "response_names_by_arm": response_names_by_arm,
                "selection_contexts_by_arm": selection_contexts}
        generation_result, generation_cost = runtime.oracle_request(
            request_name=generation_name, payload=generation_payload)
        all_costs.append({**_require_cost(measurement=generation_cost,
            role="oracle", receipt_arm=None,
            scope_id=f"g{generation_index}-close", scope_arm="all-arms",
            request_name=generation_name,
            payload_digest=_digest(generation_payload)),
            "lifecycle_scope": "generation-close",
            "generation_index": generation_index})
        if (not isinstance(generation_result, Mapping)
                or generation_result.get("action") != "binary_generation_close"
                or generation_result.get("freeze_digest") != freeze_digest
                or generation_result.get("generation_index") != generation_index
                or generation_result.get("selector_history_validated") is not True
                or not isinstance(generation_result.get("close_packet"), Mapping)):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_generation_result_invalid")
        try:
            verify_baseline_generation_close(
                close_packet=generation_result["close_packet"],
                cohort_digest=_digest(target), protocol_digest=protocol_digest,
                scorer_software_digest=scorer_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            verify_binary_generation_selector_replay_attestation(
                attestation=generation_result["selector_replay_attestation"],
                selector_replay_by_arm=generation_result[
                    "selector_replay_by_arm"],
                target_outcome_records_by_arm=generation_result[
                    "target_outcome_records_by_arm"],
                close_packet=generation_result["close_packet"],
                freeze_digest=freeze_digest,
                generation_index=generation_index,
                signing_key_id=signing_key_id, public_key=public_key)
        except (KeyError, TypeError, ValueError) as exc:
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_generation_attestation_invalid") from exc
        result_packet_digest = generation_result.get("packet_digest")
        if (not isinstance(result_packet_digest, str)
                or _DIGEST.fullmatch(result_packet_digest) is None):
            raise BinaryHistoryLifecycleError(
                "binary_history_lifecycle_generation_attestation_invalid")
        generation_result_names.append(generation_result_name)
        generation_result_packet_digests.append(result_packet_digest)
        generation_score_summaries.append(_generation_public_score_summary(
            close_packet=generation_result["close_packet"]))
        selected_policies_by_generation.append(selected_by_arm)

    return {"schema_version":
            "sentientos.binary_policy_history_baseline_lifecycle_result:v1",
        "freeze_digest": freeze_digest,
        "lifecycle_run_id": lifecycle_run_id,
        "source_close_result_name": source_result_name,
        "source_task_count": len(source["tasks"]),
        "source_policy_ids": [QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT],
        "generation_result_names": generation_result_names,
        "generation_score_summaries": generation_score_summaries,
        "verified_close_result_packet_digests": {
            "source": source_result_packet_digest,
            "generations": generation_result_packet_digests},
        "generation_count": len(generation_result_names),
        "task_count_per_generation": TASKS_PER_GENERATION,
        "selected_policies_by_generation": selected_policies_by_generation,
        "process_costs": all_costs,
        "selector_history_validated": True,
        "complete_process_costs_validated": False,
        "answer_values_revealed": False,
        "authority": False}


def run_current_binary_policy_history_lifecycle(*, runtime: Any,
        max_feedback_labels: int | None = None
        ) -> dict[str, Any]:
    """Preflight, freeze or reuse, and run one current pinned CPU lifecycle."""
    lifecycle_wall_start = time.perf_counter_ns()
    lifecycle_cpu_start = time.process_time_ns()
    setup = prepare_binary_policy_history_baseline(runtime=runtime,
        max_feedback_labels=max_feedback_labels)
    result = run_binary_policy_history_lifecycle(runtime=runtime,
        bundle=setup["bundle"], signing_key_id=setup["signing_key_id"],
        oracle_public_key_hex=setup["oracle_public_key_hex"],
        preflight_receipt=setup["preflight_receipt"],
        max_feedback_labels=max_feedback_labels)
    lifecycle_coordinator_cost = {
        "wall_clock_ns": time.perf_counter_ns() - lifecycle_wall_start,
        "cpu_time_ns": time.process_time_ns() - lifecycle_cpu_start,
    }
    cost_audit_wall_start = time.perf_counter_ns()
    cost_audit_cpu_start = time.process_time_ns()
    cost_audit = reduce_binary_policy_history_process_costs(runtime=runtime,
        lifecycle_result={**result,
            "bundle_name": setup["bundle_name"],
            "process_costs": [*setup["process_costs"],
                *result["process_costs"]]})
    cost_reduction_coordinator_cost = {
        "wall_clock_ns": time.perf_counter_ns() - cost_audit_wall_start,
        "cpu_time_ns": time.process_time_ns() - cost_audit_cpu_start,
    }
    coordinator_peak_memory_bytes = _coordinator_peak_memory_bytes()
    coordinator_costs = {"schema_version":
            "sentientos.binary_policy_history_coordinator_costs:v1",
        "setup_and_lifecycle": lifecycle_coordinator_cost,
        "cost_reduction": cost_reduction_coordinator_cost,
        "coordinator_peak_resident_memory_bytes": coordinator_peak_memory_bytes,
        "coordinator_memory_measurement_available":
            coordinator_peak_memory_bytes is not None,
        "authority": False}
    coordinator_costs["cost_digest"] = _digest(coordinator_costs)
    coordinator_costs_complete = (
        all(type(measurement.get(field)) is int and measurement[field] >= 0
            for measurement in (lifecycle_coordinator_cost,
                cost_reduction_coordinator_cost)
            for field in ("wall_clock_ns", "cpu_time_ns"))
        and lifecycle_coordinator_cost["wall_clock_ns"] > 0
        and cost_reduction_coordinator_cost["wall_clock_ns"] > 0
        and type(coordinator_costs[
            "coordinator_peak_resident_memory_bytes"]) is int
        and coordinator_costs[
            "coordinator_peak_resident_memory_bytes"] > 0)
    complete_child_process_costs_validated = (
        cost_audit.get(
            "all_child_process_receipts_reloaded_and_verified") is True
        and cost_audit.get("full_task_scope_coverage_verified") is True
        and cost_audit.get("all_signed_close_results_bound_to_cost_receipts")
            is True)
    complete_process_costs_validated = (coordinator_costs_complete
        and complete_child_process_costs_validated)
    return {**result,
        "process_costs": [*setup["process_costs"], *result["process_costs"]],
        "protocol_digest": setup["protocol_plan"]["protocol_digest"],
        "bundle_name": setup["bundle_name"],
        "process_cost_receipts_recorded": True,
        "child_process_cost_audit": cost_audit,
        "coordinator_costs": coordinator_costs,
        "complete_child_process_costs_validated":
            complete_child_process_costs_validated,
        "complete_process_costs_validated": complete_process_costs_validated}


def reduce_binary_policy_history_process_costs(*, runtime: Any,
        lifecycle_result: Mapping[str, Any]) -> dict[str, Any]:
    """Independently reload, validate, and reduce every isolated cost receipt.

    This reducer covers all child calls made by the coordinator. It keeps the
    oracle's signed score packet flag separate: the current oracle close schema
    does not itself attest process-cost completeness.
    """
    if (runtime is None
            or not callable(getattr(runtime,
                "audit_process_cost_receipt", None))
            or not isinstance(lifecycle_result, Mapping)
            or not isinstance(lifecycle_result.get("freeze_digest"), str)
            or _DIGEST.fullmatch(lifecycle_result["freeze_digest"]) is None
            or not isinstance(lifecycle_result.get("process_costs"), list)):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_input_invalid")
    entries = lifecycle_result["process_costs"]
    freeze_digest = lifecycle_result["freeze_digest"]
    lifecycle_run_id = freeze_digest[7:23]
    bundle_name = lifecycle_result.get("bundle_name")
    if (not isinstance(bundle_name, str)
            or re.fullmatch(
                r"binary-history-baseline-bundle-[0-9a-f]{16}\.json",
                bundle_name) is None):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_bundle_name_invalid")
    bundle_version = bundle_name.removeprefix(
        "binary-history-baseline-bundle-").removesuffix(".json")
    if not entries:
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_empty_inventory")
    refs_seen: set[str] = set()
    verified_entries: list[dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_entry_invalid")
        role = entry.get("role")
        receipt_arm = entry.get("receipt_arm_condition")
        request_name = entry.get("request_name")
        payload_digest = entry.get("payload_digest")
        receipt_ref = entry.get("receipt_ref")
        if (role not in {"oracle-control", "custodian", "oracle", "runner"}
                or (receipt_arm is not None and receipt_arm not in {
                    "no-history", "static-relevant", "cumulative-relevant",
                    "irrelevant-history"})
                or not isinstance(request_name, str)
                or (request_name != "ensure-key"
                    and _NAME.fullmatch(request_name) is None)
                or not isinstance(payload_digest, str)
                or _DIGEST.fullmatch(payload_digest) is None
                or not isinstance(receipt_ref, Mapping)):
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_entry_invalid")
        request_digest = receipt_ref.get("request_digest")
        if (not isinstance(request_digest, str)
                or request_digest in refs_seen):
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_duplicate_or_invalid_receipt")
        refs_seen.add(request_digest)
        audited = runtime.audit_process_cost_receipt(role=role,
            arm_condition=receipt_arm, request_name=request_name,
            payload_digest=payload_digest, receipt_ref=receipt_ref)
        if (not isinstance(audited, Mapping)
                or audited.get("receipt_ref") != dict(receipt_ref)
                or any(audited.get(field) != entry.get(field)
                    for field in ("wall_clock_ns", "cpu_time_ns",
                        "peak_memory_bytes"))):
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_receipt_mismatch")
        verified_entry = dict(entry)
        if (entry.get("lifecycle_scope") in {"source", "target-task"}
                and role == "runner"):
            response_receipt_digest = audited.get(
                "response_acquisition_receipt_digest")
            response_feedback_count = audited.get(
                "response_feedback_label_count")
            if response_receipt_digest is None:
                if response_feedback_count is not None:
                    raise BinaryHistoryLifecycleError(
                        "binary_history_cost_reducer_response_binding_invalid")
            elif (not isinstance(response_receipt_digest, str)
                    or _DIGEST.fullmatch(response_receipt_digest) is None
                    or type(response_feedback_count) is not int
                    or response_feedback_count < 0):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_response_binding_invalid")
            verified_entry["_audited_response_acquisition_receipt_digest"] = (
                response_receipt_digest)
            verified_entry["_audited_response_feedback_label_count"] = (
                response_feedback_count)
        if (entry.get("lifecycle_scope") in {
                "source-close", "generation-close"}
                and role == "oracle"):
            response_packet_digest = audited.get("response_packet_digest")
            if (not isinstance(response_packet_digest, str)
                    or _DIGEST.fullmatch(response_packet_digest) is None):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_close_response_invalid")
            verified_entry["_audited_response_packet_digest"] = (
                response_packet_digest)
        verified_entries.append(verified_entry)

    def rows_for(scope: str) -> list[dict[str, Any]]:
        return [entry for entry in verified_entries
            if entry.get("lifecycle_scope") == scope]

    setup = rows_for("setup")
    source = rows_for("source")
    source_close = rows_for("source-close")
    target_selection = rows_for("target-selection")
    target_task = rows_for("target-task")
    generation_close = rows_for("generation-close")
    if (len(setup) != 2 or len(source) < 28 or len(source_close) != 1
            or len(target_selection) != 54 or len(target_task) < 72
            or len(generation_close) != 3
            or sum(entry.get("lifecycle_scope") not in {
                "setup", "source", "source-close", "target-selection",
                "target-task", "generation-close"}
                for entry in verified_entries) != 0):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_scope_counts_invalid")

    def validate_task_groups(*, rows: list[dict[str, Any]], scope: str,
            group_fields: tuple[str, ...], required_groups: set[tuple[Any, ...]],
            prefix_builder: Any) -> None:
        grouped: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for row in rows:
            key = tuple(row.get(field) for field in group_fields)
            if (row.get("lifecycle_scope") != scope
                    or key not in required_groups):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_task_scope_invalid")
            grouped.setdefault(key, []).append(row)
        if set(grouped) != required_groups:
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_task_scope_incomplete")
        for key, group in grouped.items():
            prefix = prefix_builder(key)
            begin_name = prefix + "-begin.json"
            begins = [row for row in group
                if row.get("role") == "runner"
                and row.get("request_name") == begin_name]
            if (len(begins) != 1 or begins[0].get("receipt_arm_condition")
                    != begins[0].get("scope_arm_condition")):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_begin_missing")
            feedback_counts = [row.get("task_feedback_label_count")
                for row in group]
            acquisition_digests = [row.get(
                "task_acquisition_receipt_digest") for row in group]
            if (any(type(count) is not int or count < 0
                    for count in feedback_counts)
                    or len(set(feedback_counts)) != 1
                    or any(not isinstance(digest, str)
                        or _DIGEST.fullmatch(digest) is None
                        for digest in acquisition_digests)
                    or len(set(acquisition_digests)) != 1):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_acquisition_binding_invalid")
            expected_feedback_count = feedback_counts[0]
            terminal_runner_rows = [row for row in group
                if row.get("role") == "runner"
                and row.get(
                    "_audited_response_acquisition_receipt_digest") is not None]
            if (len(terminal_runner_rows) != 1
                    or terminal_runner_rows[0].get(
                        "_audited_response_acquisition_receipt_digest")
                        != acquisition_digests[0]
                    or terminal_runner_rows[0].get(
                        "_audited_response_feedback_label_count")
                        != expected_feedback_count):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_response_binding_invalid")
            if expected_feedback_count > (len(group) - 1) // 2:
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_feedback_pair_invalid")
            oracle_indices: set[int] = set()
            runner_indices: set[int] = set()
            for row in group:
                if row is begins[0]:
                    continue
                name = row.get("request_name")
                match_oracle = re.fullmatch(
                    rf"cycle-score-{re.escape(prefix)}-feedback-(\d+)\.json",
                    name) if isinstance(name, str) else None
                match_runner = re.fullmatch(
                    rf"{re.escape(prefix)}-feedback-(\d+)\.json",
                    name) if isinstance(name, str) else None
                if (row.get("role") == "oracle" and match_oracle is not None
                        and row.get("receipt_arm_condition") is None):
                    oracle_indices.add(int(match_oracle.group(1)))
                elif (row.get("role") == "runner" and match_runner is not None
                        and row.get("receipt_arm_condition")
                            == row.get("scope_arm_condition")):
                    runner_indices.add(int(match_runner.group(1)))
                else:
                    raise BinaryHistoryLifecycleError(
                        "binary_history_cost_reducer_task_call_invalid")
            expected_indices = set(range(expected_feedback_count))
            if (oracle_indices != runner_indices
                    or oracle_indices != expected_indices):
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_feedback_pair_invalid")

    source_policies = ("maximum_entropy:v1", "first_discriminating_split:v1")
    source_groups = {(policy, index) for policy in source_policies
        for index in range(14)}
    validate_task_groups(rows=source, scope="source",
        group_fields=("source_policy_id", "task_index"),
        required_groups=source_groups,
        prefix_builder=lambda key: (
            f"bhr-{lifecycle_run_id}-source-"
            f"{'max' if key[0] == source_policies[0] else 'split'}-t{key[1]:02d}"))
    target_arms = ("no-history", "static-relevant", "cumulative-relevant",
        "irrelevant-history")
    target_groups = {(generation, arm, task_index)
        for generation in range(3) for arm in target_arms
        for task_index in range(6)}
    validate_task_groups(rows=target_task, scope="target-task",
        group_fields=("generation_index", "scope_arm_condition", "task_index"),
        required_groups=target_groups,
        prefix_builder=lambda key: (
            f"bhr-{lifecycle_run_id}-g{key[0]}-{key[1][:4]}-t{key[2]:02d}"))

    expected_selection = {(generation, arm, task_index)
        for generation in range(3)
        for arm in ("static-relevant", "cumulative-relevant",
            "irrelevant-history") for task_index in range(6)}
    selection_keys = set()
    for row in target_selection:
        key = (row.get("generation_index"), row.get("scope_arm_condition"),
            row.get("task_index"))
        if (key not in expected_selection or key in selection_keys
                or row.get("role") != "oracle"
                or row.get("receipt_arm_condition") is not None
                or row.get("request_name") != (
                    f"cycle-score-bhr-{lifecycle_run_id}-g{key[0]}-"
                    f"{key[1][:4]}-select-t{key[2]:02d}.json")):
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_selection_scope_invalid")
        selection_keys.add(key)
    if selection_keys != expected_selection:
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_selection_scope_incomplete")

    fixed_names = {
        "setup": {"ensure-key",
            f"binary-history-baseline-freeze-{bundle_version}.json"},
        "source-close": {
            f"cycle-score-bhr-{lifecycle_run_id}-source-close.json"},
        "generation-close": {
            f"cycle-score-bhr-{lifecycle_run_id}-g{index}-close.json"
            for index in range(3)},
    }
    for scope, expected_names in fixed_names.items():
        group = rows_for(scope)
        if {row.get("request_name") for row in group} != expected_names:
            raise BinaryHistoryLifecycleError(
                "binary_history_cost_reducer_fixed_scope_invalid")
    if any(row.get("generation_index") != int(
            row["request_name"].split("-g", 1)[1].split("-", 1)[0])
            for row in generation_close):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_generation_close_scope_invalid")
    close_result_bindings = lifecycle_result.get(
        "verified_close_result_packet_digests")
    if (not isinstance(close_result_bindings, Mapping)
            or set(close_result_bindings) != {"source", "generations"}
            or not isinstance(close_result_bindings.get("source"), str)
            or _DIGEST.fullmatch(close_result_bindings["source"]) is None
            or not isinstance(close_result_bindings.get("generations"), list)
            or len(close_result_bindings["generations"]) != 3
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in close_result_bindings["generations"])):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_close_binding_invalid")
    if (source_close[0].get("_audited_response_packet_digest")
            != close_result_bindings["source"]
            or any(row.get("_audited_response_packet_digest")
                != close_result_bindings["generations"][
                    row["generation_index"]] for row in generation_close)):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_close_binding_invalid")
    if (any(row.get("role") != "oracle-control" for row in setup
            if row.get("request_name") == "ensure-key")
            or any(row.get("role") != "custodian" for row in setup
                if row.get("request_name") != "ensure-key")
            or any(row.get("receipt_arm_condition") is not None
                or row.get("scope_arm_condition") != "setup" for row in setup)
            or any(row.get("scope_arm_condition") != "no-history"
                for row in source)
            or any(row.get("role") != "oracle"
                or row.get("receipt_arm_condition") is not None
                or row.get("scope_arm_condition") != "source"
                for row in source_close)
            or any(row.get("role") != "oracle"
                or row.get("receipt_arm_condition") is not None
                or row.get("scope_arm_condition") != "all-arms"
                for row in generation_close)):
        raise BinaryHistoryLifecycleError(
            "binary_history_cost_reducer_fixed_role_invalid")

    def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
        cpu_rows = [row["cpu_time_ns"] for row in rows
            if row.get("cpu_time_ns") is not None]
        memory_rows = [row["peak_memory_bytes"] for row in rows
            if row.get("peak_memory_bytes") is not None]
        task_feedback: dict[str, int] = {}
        for row in rows:
            receipt_digest = row.get("task_acquisition_receipt_digest")
            if receipt_digest is None:
                continue
            count = row.get("task_feedback_label_count")
            prior_count = task_feedback.setdefault(receipt_digest, count)
            if prior_count != count:
                raise BinaryHistoryLifecycleError(
                    "binary_history_cost_reducer_acquisition_binding_invalid")
        return {"process_count": len(rows),
            "wall_clock_ns": sum(row["wall_clock_ns"] for row in rows),
            "cpu_time_ns": sum(cpu_rows),
            "cpu_measurement_count": len(cpu_rows),
            "peak_memory_bytes": max(memory_rows, default=0),
            "peak_memory_measurement_count": len(memory_rows),
            "task_count": len(task_feedback),
            "feedback_label_count": sum(task_feedback.values())}

    by_source_policy = {policy: summarize([row for row in source
        if row.get("source_policy_id") == policy]) for policy in source_policies}
    by_generation_arm: dict[str, dict[str, dict[str, Any]]] = {}
    by_generation_close: dict[str, dict[str, Any]] = {}
    for generation in range(3):
        by_generation_arm[str(generation)] = {}
        for arm in target_arms:
            by_generation_arm[str(generation)][arm] = summarize([
                row for row in [*target_selection, *target_task]
                if row.get("generation_index") == generation
                and row.get("scope_arm_condition") == arm])
        by_generation_close[str(generation)] = summarize([
            row for row in generation_close
            if row.get("generation_index") == generation])
    inventory = sorted(({
        "request_digest": row["receipt_ref"]["request_digest"],
        "record_digest": row["receipt_ref"]["record_digest"],
        "lifecycle_scope": row["lifecycle_scope"],
        "scope_arm_condition": row["scope_arm_condition"],
        "generation_index": row.get("generation_index"),
        "task_feedback_label_count": row.get("task_feedback_label_count"),
        "task_acquisition_receipt_digest": row.get(
            "task_acquisition_receipt_digest"),
        "audited_response_feedback_label_count": row.get(
            "_audited_response_feedback_label_count"),
        "audited_response_acquisition_receipt_digest": row.get(
            "_audited_response_acquisition_receipt_digest"),
        "audited_response_packet_digest": row.get(
            "_audited_response_packet_digest"),
    } for row in verified_entries), key=lambda row: row["request_digest"])
    semantic = {"schema_version":
            "sentientos.binary_policy_history_process_cost_audit:v1",
        "freeze_digest": lifecycle_result["freeze_digest"],
        "receipt_count": len(verified_entries),
        "receipt_inventory_digest": _digest(inventory),
        "setup": summarize(setup),
        "source_close": summarize(source_close),
        "source_by_policy": by_source_policy,
        "generation_by_arm": by_generation_arm,
        "generation_close": by_generation_close,
        "verified_close_result_packet_digests": dict(close_result_bindings),
        "all_receipt_references_unique": True,
        "all_child_process_receipts_reloaded_and_verified": True,
        "full_task_scope_coverage_verified": True,
        "runner_terminal_acquisition_receipts_reloaded_and_verified": True,
        "feedback_label_receipt_coverage_verified": True,
        "all_signed_close_results_bound_to_cost_receipts": True,
        "oracle_close_cost_validation_flag_unchanged": False,
        "authority": False}
    return {**semantic, "audit_digest": _digest(semantic)}
