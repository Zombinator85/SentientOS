"""Run one receipt-bound strategy-history condition in frozen task order.

This workbench adapter reopens the durable protocol store for each task and
loads the exact preceding task prefix before an available-history attempt.
It does not score targets, create evidence verifiers, or establish learning.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from sentientos.durable_learning_cost_ledger import (
    strategy_attempt_cost_observations_from_receipt_bundle,
)


_CONDITIONS = frozenset({
    "relevant_experience_available",
    "relevant_experience_withheld",
})
_ATTEMPT_FIELDS = frozenset({
    "search_inputs",
    "history_selection_inputs",
    "qualification_context",
    "qualification_evaluator",
    "qualification_evidence_verifier",
    "record_id",
    "feedback_trace_evidence_ref",
    "execution_evidence_ref",
})
_MISSING_RECEIPT = "durable_learning_procedural_strategy_receipt_missing"


def _digest_payload(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _expected_envelope_id(*, protocol_id: str, condition: str,
        task_digest: str) -> str:
    return "devexp-durable-learning-procedural-strategy-" + _digest_payload({
        "protocol_id": protocol_id,
        "condition": condition,
        "task_digest": task_digest,
    })[7:31]


def _validate_attempt_specs(*, protocol: Mapping[str, Any],
        condition: str, attempt_specs: Sequence[Mapping[str, Any]]) -> list[str]:
    task_digests = protocol.get("acquisition_task_digests")
    if (condition not in _CONDITIONS
            or not isinstance(task_digests, list)
            or not task_digests
            or not isinstance(attempt_specs, Sequence)
            or isinstance(attempt_specs, (str, bytes, bytearray))
            or len(attempt_specs) != len(task_digests)):
        raise ValueError("cumulative_strategy_history_cycle_input_invalid")
    condition_contract = protocol.get("condition_contract")
    if (not isinstance(condition_contract, Mapping)
            or condition not in condition_contract.get("acquisition", [])):
        raise ValueError("cumulative_strategy_history_cycle_condition_invalid")
    if any(not isinstance(task_digest, str) for task_digest in task_digests):
        raise ValueError("cumulative_strategy_history_cycle_task_order_invalid")
    if len(set(task_digests)) != len(task_digests):
        raise ValueError("cumulative_strategy_history_cycle_task_order_invalid")

    record_ids: set[str] = set()
    for task_digest, spec in zip(task_digests, attempt_specs):
        if (not isinstance(spec, Mapping)
                or set(spec) != _ATTEMPT_FIELDS
                or not isinstance(spec.get("search_inputs"), Mapping)
                or not isinstance(spec.get("history_selection_inputs"), Mapping)
                or not isinstance(spec.get("qualification_context"), Mapping)
                or spec["qualification_context"].get("target_task_digest")
                    != task_digest
                or not callable(spec.get("qualification_evaluator"))
                or not callable(spec.get("qualification_evidence_verifier"))
                or not isinstance(spec.get("record_id"), str)
                or not spec["record_id"]
                or spec["record_id"] in record_ids
                or not isinstance(spec.get("feedback_trace_evidence_ref"), Mapping)
                or not isinstance(spec.get("execution_evidence_ref"), Mapping)):
            raise ValueError("cumulative_strategy_history_cycle_attempt_invalid")
        record_ids.add(spec["record_id"])
        history_inputs = spec["history_selection_inputs"]
        if condition == "relevant_experience_available":
            if "history_records" in history_inputs:
                raise ValueError(
                    "cumulative_strategy_history_cycle_caller_history_invalid")
        elif history_inputs.get("history_records") != []:
            raise ValueError(
                "cumulative_strategy_history_cycle_withheld_history_invalid")
    return list(task_digests)


def run_cumulative_strategy_history_condition(*, protocol: Mapping[str, Any],
        condition: str, attempt_specs: Sequence[Mapping[str, Any]],
        store_factory: Callable[[], Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any) -> dict[str, Any]:
    """Run or resume one condition across the protocol's exact task sequence.

    The durable store is freshly instantiated for each task. Existing receipts
    must form a contiguous prefix; each is reverified before it can influence
    a later selection. The available-history arm receives only the exact
    preceding task prefix loaded by the store. The withheld arm requires an
    empty history list in every attempt specification.

    This function verifies object-level store reloading and receipt order. A
    caller that requires an operating-system process boundary must invoke one
    stage per process; this helper does not claim that stronger property.
    """
    if (not isinstance(protocol, Mapping) or not callable(store_factory)
            or not callable(feedback_trace_evidence_verifier)
            or not callable(execution_evidence_verifier)
            or not callable(outcome_evidence_verifier)):
        raise ValueError("cumulative_strategy_history_cycle_input_invalid")
    task_digests = _validate_attempt_specs(protocol=protocol,
        condition=condition, attempt_specs=attempt_specs)
    protocol_id = protocol.get("protocol_id")
    if not isinstance(protocol_id, str) or not protocol_id:
        raise ValueError("cumulative_strategy_history_cycle_protocol_invalid")

    def open_store() -> Any:
        store = store_factory()
        if (store is None
                or not callable(getattr(store,
                    "load_procedural_strategy_outcome_receipt_bundle", None))
                or not callable(getattr(store,
                    "run_and_persist_procedural_strategy_attempt", None))
                or not callable(getattr(store,
                    "run_and_persist_procedural_strategy_attempt_from_stored_history",
                    None))):
            raise ValueError("cumulative_strategy_history_cycle_store_invalid")
        return store

    # Reject holes before writing anything. This makes an interrupted run
    # resumable only from its verified sequential prefix.
    preflight_store = open_store()
    store_root = getattr(getattr(preflight_store, "_store", None), "root", None)
    if store_root is None:
        raise ValueError("cumulative_strategy_history_cycle_store_root_missing")
    existing: list[dict[str, Any] | None] = []
    missing_seen = False
    for task_digest in task_digests:
        envelope_id = _expected_envelope_id(protocol_id=protocol_id,
            condition=condition, task_digest=task_digest)
        try:
            envelope = preflight_store.load_procedural_strategy_outcome_receipt_bundle(
                protocol=protocol, envelope_id=envelope_id,
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier)
        except ValueError as exc:
            if str(exc) != _MISSING_RECEIPT:
                raise
            missing_seen = True
            existing.append(None)
        else:
            if missing_seen:
                raise ValueError(
                    "cumulative_strategy_history_cycle_receipt_gap")
            if (envelope.get("condition") != condition
                    or envelope.get("task_digest") != task_digest
                    or envelope.get("envelope_id") != envelope_id
                    or not isinstance(envelope.get("envelope_digest"), str)):
                raise ValueError(
                    "cumulative_strategy_history_cycle_receipt_binding_invalid")
            existing.append(dict(envelope))

    stage_receipts: list[dict[str, Any]] = []
    opened_stores = [preflight_store]
    store_instance_ids: set[int] = {id(preflight_store)}
    for index, (task_digest, spec, previous) in enumerate(zip(
            task_digests, attempt_specs, existing)):
        store = open_store()
        if id(store) in store_instance_ids:
            raise ValueError(
                "cumulative_strategy_history_cycle_store_instance_reused")
        store_instance_ids.add(id(store))
        opened_stores.append(store)
        current_root = getattr(getattr(store, "_store", None), "root", None)
        if current_root is None or current_root != store_root:
            raise ValueError(
                "cumulative_strategy_history_cycle_store_root_changed")
        if previous is not None:
            envelope = store.load_procedural_strategy_outcome_receipt_bundle(
                protocol=protocol, envelope_id=previous["envelope_id"],
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier)
            action = "reloaded_verified_receipt"
        elif condition == "relevant_experience_available":
            envelope = store.run_and_persist_procedural_strategy_attempt_from_stored_history(
                protocol=protocol, condition=condition,
                history_task_digests=task_digests[:index],
                search_inputs=spec["search_inputs"],
                history_selection_inputs=spec["history_selection_inputs"],
                qualification_context=spec["qualification_context"],
                qualification_evaluator=spec["qualification_evaluator"],
                qualification_evidence_verifier=(
                    spec["qualification_evidence_verifier"]),
                record_id=spec["record_id"],
                feedback_trace_evidence_ref=(
                    spec["feedback_trace_evidence_ref"]),
                execution_evidence_ref=spec["execution_evidence_ref"],
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier)
            action = "ran_with_store_loaded_prefix"
        else:
            envelope = store.run_and_persist_procedural_strategy_attempt(
                protocol=protocol, condition=condition,
                search_inputs=spec["search_inputs"],
                history_selection_inputs=spec["history_selection_inputs"],
                qualification_context=spec["qualification_context"],
                qualification_evaluator=spec["qualification_evaluator"],
                qualification_evidence_verifier=(
                    spec["qualification_evidence_verifier"]),
                record_id=spec["record_id"],
                feedback_trace_evidence_ref=(
                    spec["feedback_trace_evidence_ref"]),
                execution_evidence_ref=spec["execution_evidence_ref"],
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier)
            action = "ran_with_history_withheld"
        if (not isinstance(envelope, Mapping)
                or envelope.get("condition") != condition
                or envelope.get("task_digest") != task_digest
                or envelope.get("envelope_id") != _expected_envelope_id(
                    protocol_id=protocol_id, condition=condition,
                    task_digest=task_digest)
                or not isinstance(envelope.get("envelope_digest"), str)):
            raise ValueError(
                "cumulative_strategy_history_cycle_result_binding_invalid")
        receipt_bundle = envelope.get("strategy_receipt_bundle")
        cost_observations = strategy_attempt_cost_observations_from_receipt_bundle(
            condition_id=condition,
            stage_id=task_digest,
            receipt_bundle=receipt_bundle,
            feedback_trace_evidence_verifier=(
                feedback_trace_evidence_verifier),
            execution_evidence_verifier=execution_evidence_verifier,
            outcome_evidence_verifier=outcome_evidence_verifier)
        stage_receipts.append({
            "task_digest": task_digest,
            "envelope_id": envelope["envelope_id"],
            "envelope_digest": envelope["envelope_digest"],
            "history_prefix_task_count": (index
                if condition == "relevant_experience_available" else 0),
            "action": action,
            "cost_observations": cost_observations,
        })

    semantic = {
        "schema_version": "sentientos.cumulative_strategy_history_condition_run:v1",
        "protocol_id": protocol_id,
        "protocol_digest": protocol.get("protocol_digest"),
        "condition": condition,
        "task_digests": task_digests,
        "stage_receipts": stage_receipts,
        "fresh_store_instances": len(store_instance_ids),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "cycle_digest": _digest_payload(semantic)}
