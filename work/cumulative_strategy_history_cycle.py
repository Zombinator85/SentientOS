"""Run one receipt-bound strategy-history condition in frozen task order.

This workbench adapter reopens the durable protocol store for each task and
loads the exact preceding task prefix before an available-history attempt.
It does not score targets, create evidence verifiers, or establish learning.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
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
        if not isinstance(receipt_bundle, Mapping):
            raise ValueError(
                "cumulative_strategy_history_cycle_receipt_bundle_invalid")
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


def _run_closed_generation_strategy_history_condition(*,
        protocol: Mapping[str, Any],
        attempt_specs: Sequence[Mapping[str, Any]],
        closed_history_receipt_bundles: Sequence[Mapping[str, Any]],
        closed_history_source_protocol_id: str,
        closed_history_source_protocol_digest: str,
        closed_history_source_generation_id: str,
        closed_history_source_generation_index: int,
        target_generation_index: int,
        closed_history_scorer_revision_digest: str,
        closed_history_closure_evidence_ref: Mapping[str, Any],
        closed_history_closure_verifier: Any,
        history_policy: str = "static_seed",
        closure_recheck_count: int = 1,
        store_factory: Callable[[], Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any) -> dict[str, Any]:
    """Run the available-procedure arm with one fixed, verified seed history.

    ``protocol`` is a distinct arm protocol with the same precommitted target
    order and procedure/archive revision as its matched comparison. The seed
    bundles come from a separately frozen source protocol. They are fully
    reverified before each target attempt; target outcomes are persisted in
    this protocol but never added to the seed history. This keeps the static
    seed arm distinct from the cumulative-prefix arm.

    The helper is a workbench adapter. It does not score targets, construct
    independent evidence verifiers, or establish a process restart or learning.
    """
    condition = "relevant_experience_available"
    if (not isinstance(protocol, Mapping)
            or not callable(store_factory)
            or not callable(feedback_trace_evidence_verifier)
            or not callable(execution_evidence_verifier)
            or not callable(outcome_evidence_verifier)
            or not callable(closed_history_closure_verifier)
            or not isinstance(history_policy, str)
            or history_policy not in {
                "static_seed", "cumulative_closed_generations"}
            or type(closure_recheck_count) is not int
            or closure_recheck_count < 1
            or not isinstance(closed_history_source_protocol_id, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                closed_history_source_protocol_id) is None
            or not isinstance(closed_history_source_generation_id, str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                closed_history_source_generation_id) is None
            or not isinstance(closed_history_source_generation_index, int)
            or isinstance(closed_history_source_generation_index, bool)
            or closed_history_source_generation_index < 0
            or not isinstance(target_generation_index, int)
            or isinstance(target_generation_index, bool)
            or target_generation_index < 1
            or closed_history_source_generation_index >= target_generation_index
            or not isinstance(closed_history_source_protocol_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                closed_history_source_protocol_digest) is None
            or not isinstance(closed_history_scorer_revision_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                closed_history_scorer_revision_digest) is None
            or not isinstance(closed_history_closure_evidence_ref, Mapping)
            or set(closed_history_closure_evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or not isinstance(closed_history_closure_evidence_ref.get(
                "evidence_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                closed_history_closure_evidence_ref["evidence_id"]) is None
            or not isinstance(closed_history_closure_evidence_ref.get(
                "evidence_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                closed_history_closure_evidence_ref["evidence_digest"])
                    is None
            or closed_history_closure_evidence_ref.get("evidence_type")
                != "closed_strategy_history_generation"
            or not isinstance(closed_history_receipt_bundles, Sequence)
            or isinstance(closed_history_receipt_bundles,
                (str, bytes, bytearray))
            or not closed_history_receipt_bundles):
        raise ValueError("closed_generation_strategy_history_input_invalid")
    task_digests = protocol.get("acquisition_task_digests")
    contract = protocol.get("condition_contract")
    protocol_id = protocol.get("protocol_id")
    if (not isinstance(task_digests, list) or not task_digests
            or any(not isinstance(value, str) for value in task_digests)
            or len(set(task_digests)) != len(task_digests)
            or not isinstance(contract, Mapping)
            or condition not in contract.get("acquisition", [])
            or not isinstance(protocol_id, str) or not protocol_id
            or not isinstance(attempt_specs, Sequence)
            or isinstance(attempt_specs, (str, bytes, bytearray))
            or len(attempt_specs) != len(task_digests)):
        raise ValueError("static_seed_strategy_history_protocol_invalid")

    record_ids: set[str] = set()
    for task_digest, spec in zip(task_digests, attempt_specs):
        if (not isinstance(spec, Mapping)
                or set(spec) != _ATTEMPT_FIELDS
                or not isinstance(spec.get("search_inputs"), Mapping)
                or not isinstance(spec.get("history_selection_inputs"), Mapping)
                or "history_records" in spec["history_selection_inputs"]
                or not isinstance(spec.get("qualification_context"), Mapping)
                or spec["qualification_context"].get("target_task_digest")
                    != task_digest
                or not callable(spec.get("qualification_evaluator"))
                or not callable(spec.get("qualification_evidence_verifier"))
                or not isinstance(spec.get("record_id"), str)
                or not spec["record_id"] or spec["record_id"] in record_ids
                or not isinstance(spec.get("feedback_trace_evidence_ref"), Mapping)
                or not isinstance(spec.get("execution_evidence_ref"), Mapping)):
            raise ValueError("static_seed_strategy_history_attempt_invalid")
        record_ids.add(spec["record_id"])

    from work.strategy_feedback_trace_contract import (
        verify_strategy_outcome_receipt_bundle,
    )

    def verify_closed_history() -> tuple[
            list[dict[str, Any]], str, int, list[str]]:
        started_ns = time.perf_counter_ns()
        checked_bundles = [verify_strategy_outcome_receipt_bundle(
            bundle=bundle,
            feedback_trace_evidence_verifier=(
                feedback_trace_evidence_verifier),
            execution_evidence_verifier=execution_evidence_verifier,
            outcome_evidence_verifier=outcome_evidence_verifier)
            for bundle in closed_history_receipt_bundles]
        records = [dict(bundle["outcome_record"]) for bundle in checked_bundles]
        source_tasks = [record.get("source_task_digest") for record in records]
        source_record_ids = [record.get("record_id") for record in records]
        source_record_digests = [record.get("record_digest")
            for record in records]
        stable_keys = [(record.get("record_id"), record.get("record_digest"))
            for record in records]
        if (any(not isinstance(value, str) for value in source_tasks)
                or len(set(source_tasks)) != len(source_tasks)
                or set(source_tasks).intersection(task_digests)
                or any(not isinstance(value, str)
                    for value in source_record_ids + source_record_digests)
                or len(set(source_record_ids)) != len(source_record_ids)
                or len(set(source_record_digests)) != len(source_record_digests)
                or any(not isinstance(record_id, str)
                    or not isinstance(record_digest, str)
                    for record_id, record_digest in stable_keys)
                or len(set(stable_keys)) != len(stable_keys)):
            raise ValueError("static_seed_strategy_history_roster_invalid")
        bundle_digests = [_digest_payload(bundle) for bundle in checked_bundles]
        roster_digest = _digest_payload([
            {"source_task_digest": record["source_task_digest"],
                "record_id": record["record_id"],
                "record_digest": record["record_digest"],
                "receipt_bundle_digest": bundle_digest,
                "closure_evidence_digest": closed_history_closure_evidence_ref[
                    "evidence_digest"]}
            for record, bundle_digest in zip(records, bundle_digests)])
        closure_bindings = {
            "source_protocol_id": closed_history_source_protocol_id,
            "source_protocol_digest": closed_history_source_protocol_digest,
            "source_generation_id": closed_history_source_generation_id,
            "source_generation_index": closed_history_source_generation_index,
            "target_generation_index": target_generation_index,
            "scorer_revision_digest": closed_history_scorer_revision_digest,
            "history_roster_digest": roster_digest,
            "source_task_digests": source_tasks,
            "source_record_ids": source_record_ids,
            "source_record_digests": source_record_digests,
            "source_bundle_digests": bundle_digests,
            "generation_closed": True,
            "independently_scored": True,
            "answer_values_recorded": False,
            "heldout_answers_accessed": False,
        }
        proof = closed_history_closure_verifier(
            evidence_ref=dict(closed_history_closure_evidence_ref),
            expected_bindings=closure_bindings)
        if (not isinstance(proof, Mapping)
                or set(proof) != {"evidence_id", "evidence_digest",
                    "verified", "bindings"}
                or proof.get("evidence_id")
                    != closed_history_closure_evidence_ref["evidence_id"]
                or proof.get("evidence_digest")
                    != closed_history_closure_evidence_ref["evidence_digest"]
                or proof.get("verified") is not True
                or proof.get("bindings") != closure_bindings):
            raise ValueError("static_seed_strategy_history_generation_unclosed")
        elapsed_ns = max(0, time.perf_counter_ns() - started_ns)
        return records, roster_digest, elapsed_ns, bundle_digests

    def open_store() -> Any:
        store = store_factory()
        if (store is None
                or not callable(getattr(store,
                    "load_procedural_strategy_outcome_receipt_bundle", None))
                or not callable(getattr(store,
                    "persist_procedural_strategy_attempt", None))):
            raise ValueError(
                "closed_generation_strategy_history_store_invalid")
        return store

    source_records, source_roster_digest, setup_recheck_ns, source_bundle_digests = (
        verify_closed_history())

    def require_history_binding(envelope: Mapping[str, Any], *,
            task_digest: str, spec: Mapping[str, Any]) -> None:
        bundle = envelope.get("strategy_receipt_bundle")
        outcome = bundle.get("outcome_record") if isinstance(
            bundle, Mapping) else None
        history_inputs = spec.get("history_selection_inputs")
        expected_archive_digest = (history_inputs.get(
            "procedure_archive_digest") if isinstance(history_inputs,
            Mapping) else None)
        if (not isinstance(outcome, Mapping)
                or outcome.get("record_id") != spec.get("record_id")
                or outcome.get("source_task_digest") != task_digest
                or outcome.get("procedure_archive_digest")
                    != expected_archive_digest):
            raise ValueError(
                "static_seed_strategy_history_receipt_attempt_mismatch")
        captured = bundle.get("event_capture_payload") if isinstance(
            bundle, Mapping) else None
        events = captured.get("event_records") if isinstance(captured,
            Mapping) else None
        rechecks = [event for event in events if isinstance(event, Mapping)
            and event.get("event_kind") == "history_prefix_recheck"] \
            if isinstance(events, list) else []
        if (len(rechecks) != 1
                or not isinstance(rechecks[0].get("details"), Mapping)
                or rechecks[0]["details"].get("prefix_digest")
                    != source_roster_digest
                or rechecks[0]["details"].get("bundle_count")
                    != len(closed_history_receipt_bundles)
                        + closure_recheck_count):
            raise ValueError("static_seed_strategy_history_receipt_source_mismatch")

    preflight_store = open_store()
    store_root = getattr(getattr(preflight_store, "_store", None), "root", None)
    if store_root is None:
        raise ValueError("static_seed_strategy_history_store_root_missing")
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
                raise ValueError("static_seed_strategy_history_receipt_gap")
            if (envelope.get("condition") != condition
                    or envelope.get("task_digest") != task_digest
                    or envelope.get("envelope_id") != envelope_id
                    or not isinstance(envelope.get("envelope_digest"), str)):
                raise ValueError(
                    "static_seed_strategy_history_receipt_binding_invalid")
            spec = attempt_specs[len(existing)]
            require_history_binding(envelope, task_digest=task_digest,
                spec=spec)
            existing.append(dict(envelope))

    from work.support_fit_history_selection import (
        run_history_selected_support_fit_attempt,
    )
    stage_receipts: list[dict[str, Any]] = []
    seen_store_ids = {id(preflight_store)}
    for index, (task_digest, spec, previous) in enumerate(zip(
            task_digests, attempt_specs, existing)):
        store = open_store()
        if id(store) in seen_store_ids:
            raise ValueError("static_seed_strategy_history_store_instance_reused")
        seen_store_ids.add(id(store))
        current_root = getattr(getattr(store, "_store", None), "root", None)
        if current_root != store_root:
            raise ValueError("static_seed_strategy_history_store_root_changed")
        if previous is not None:
            envelope = store.load_procedural_strategy_outcome_receipt_bundle(
                protocol=protocol, envelope_id=previous["envelope_id"],
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier)
            require_history_binding(envelope, task_digest=task_digest,
                spec=spec)
            action = "reloaded_verified_receipt"
        else:
            history_records, roster_digest, recheck_ns, _bundle_digests = (
                verify_closed_history())
            if roster_digest != source_roster_digest:
                raise ValueError("static_seed_strategy_history_source_drift")
            selection_inputs = {**dict(spec["history_selection_inputs"]),
                "history_records": history_records}
            attempt_result = run_history_selected_support_fit_attempt(
                search_inputs=spec["search_inputs"],
                history_selection_inputs=selection_inputs,
                qualification_context=spec["qualification_context"],
                qualification_evaluator=spec["qualification_evaluator"],
                qualification_evidence_verifier=(
                    spec["qualification_evidence_verifier"]),
                preselection_history_recheck={
                    "work_kind": "stored_history_prefix_recheck",
                    "prefix_digest": roster_digest,
                    "bundle_count": len(closed_history_receipt_bundles)
                        + closure_recheck_count,
                    "elapsed_ns": recheck_ns,
                })
            envelope = store.persist_procedural_strategy_attempt(
                protocol=protocol, condition=condition,
                attempt_result=attempt_result,
                history_selection_inputs=selection_inputs,
                record_id=spec["record_id"],
                feedback_trace_evidence_ref=(
                    spec["feedback_trace_evidence_ref"]),
                execution_evidence_ref=spec["execution_evidence_ref"],
                feedback_trace_evidence_verifier=(
                    feedback_trace_evidence_verifier),
                execution_evidence_verifier=execution_evidence_verifier,
                outcome_evidence_verifier=outcome_evidence_verifier,
                qualification_evidence_verifier=(
                    spec["qualification_evidence_verifier"]))
            require_history_binding(envelope, task_digest=task_digest,
                spec=spec)
            action = ("ran_with_static_seed_history"
                if history_policy == "static_seed"
                else "ran_with_cumulative_closed_generation_history")
        if (not isinstance(envelope, Mapping)
                or envelope.get("condition") != condition
                or envelope.get("task_digest") != task_digest
                or envelope.get("envelope_id") != _expected_envelope_id(
                    protocol_id=protocol_id, condition=condition,
                    task_digest=task_digest)
                or not isinstance(envelope.get("envelope_digest"), str)):
            raise ValueError("static_seed_strategy_history_result_binding_invalid")
        receipt_bundle = envelope.get("strategy_receipt_bundle")
        if not isinstance(receipt_bundle, Mapping):
            raise ValueError("static_seed_strategy_history_receipt_bundle_invalid")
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
            "history_policy": history_policy,
            "history_record_count": len(closed_history_receipt_bundles),
            "action": action,
            "cost_observations": cost_observations,
        })

    semantic = {
        "schema_version": "sentientos.closed_generation_strategy_history_condition_run:v1",
        "protocol_id": protocol_id,
        "protocol_digest": protocol.get("protocol_digest"),
        "condition": condition,
        "history_policy": history_policy,
        "history_record_digests": [
            record["record_digest"] for record in source_records],
        "history_bundle_digests": source_bundle_digests,
        "history_roster_digest": source_roster_digest,
        "history_source": {
            "protocol_id": closed_history_source_protocol_id,
            "protocol_digest": closed_history_source_protocol_digest,
            "generation_id": closed_history_source_generation_id,
            "generation_index": closed_history_source_generation_index,
            "target_generation_index": target_generation_index,
            "scorer_revision_digest": closed_history_scorer_revision_digest,
            "closure_evidence_digest": closed_history_closure_evidence_ref[
                "evidence_digest"],
        },
        "unscored_workbench_history_preflight": {
            "bundle_count": len(closed_history_receipt_bundles),
            "elapsed_ns": setup_recheck_ns,
        },
        "task_digests": task_digests,
        "stage_receipts": stage_receipts,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "cycle_digest": _digest_payload(semantic)}


def run_static_seed_strategy_history_condition(*,
        protocol: Mapping[str, Any],
        attempt_specs: Sequence[Mapping[str, Any]],
        static_history_receipt_bundles: Sequence[Mapping[str, Any]],
        static_history_source_protocol_id: str,
        static_history_source_protocol_digest: str,
        static_history_source_generation_id: str,
        static_history_source_generation_index: int,
        target_generation_index: int,
        static_history_scorer_revision_digest: str,
        static_history_closure_evidence_ref: Mapping[str, Any],
        static_history_closure_verifier: Any,
        store_factory: Callable[[], Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any) -> dict[str, Any]:
    """Compatibility entry point for the fixed single-generation seed arm."""
    if (isinstance(static_history_source_generation_index, int)
            and not isinstance(static_history_source_generation_index, bool)
            and isinstance(target_generation_index, int)
            and not isinstance(target_generation_index, bool)
            and static_history_source_generation_index
                >= target_generation_index):
        raise ValueError("static_seed_strategy_history_input_invalid")
    result = _run_closed_generation_strategy_history_condition(
        protocol=protocol, attempt_specs=attempt_specs,
        closed_history_receipt_bundles=static_history_receipt_bundles,
        closed_history_source_protocol_id=static_history_source_protocol_id,
        closed_history_source_protocol_digest=(
            static_history_source_protocol_digest),
        closed_history_source_generation_id=(
            static_history_source_generation_id),
        closed_history_source_generation_index=(
            static_history_source_generation_index),
        target_generation_index=target_generation_index,
        closed_history_scorer_revision_digest=(
            static_history_scorer_revision_digest),
        closed_history_closure_evidence_ref=(
            static_history_closure_evidence_ref),
        closed_history_closure_verifier=static_history_closure_verifier,
        store_factory=store_factory,
        feedback_trace_evidence_verifier=(
            feedback_trace_evidence_verifier),
        execution_evidence_verifier=execution_evidence_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier)
    semantic = {key: value for key, value in result.items()
        if key != "cycle_digest"}
    semantic["static_history_roster_digest"] = semantic.pop(
        "history_roster_digest")
    semantic["static_history_record_digests"] = semantic.pop(
        "history_record_digests")
    semantic["static_history_bundle_digests"] = semantic.pop(
        "history_bundle_digests")
    semantic["static_history_source"] = semantic.pop("history_source")
    semantic["unscored_workbench_seed_preflight"] = semantic.pop(
        "unscored_workbench_history_preflight")
    semantic["schema_version"] = (
        "sentientos.static_seed_strategy_history_condition_run:v1")
    for row in semantic["stage_receipts"]:
        row["static_history_record_count"] = row.pop("history_record_count")
    return {**semantic, "cycle_digest": _digest_payload(semantic)}


def run_cumulative_closed_generation_strategy_history_condition(*,
        protocol: Mapping[str, Any],
        attempt_specs: Sequence[Mapping[str, Any]],
        closed_history_generations: Sequence[Mapping[str, Any]],
        target_generation_index: int,
        history_generation_closure_verifier: Any,
        store_factory: Callable[[], Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any) -> dict[str, Any]:
    """Run with outcomes from every independently closed earlier generation.

    Each source row has a source protocol identity, generation index, scorer
    revision, closure evidence reference, and its receipt bundles. The source
    generation indexes must be exactly ``0..target_generation_index - 1``.
    Nothing from the target generation can be admitted into this arm.
    """
    if (not isinstance(closed_history_generations, Sequence)
            or isinstance(closed_history_generations,
                (str, bytes, bytearray))
            or not isinstance(target_generation_index, int)
            or isinstance(target_generation_index, bool)
            or target_generation_index < 1
            or not callable(history_generation_closure_verifier)):
        raise ValueError("cumulative_closed_history_input_invalid")

    expected_source_fields = {
        "source_protocol_id", "source_protocol_digest",
        "source_generation_id", "source_generation_index",
        "scorer_revision_digest", "closure_evidence_ref", "receipt_bundles",
    }
    normalized_sources: list[dict[str, Any]] = []
    generation_indices: list[int] = []
    all_bundles: list[Mapping[str, Any]] = []
    for source in closed_history_generations:
        if (not isinstance(source, Mapping)
                or set(source) != expected_source_fields
                or not isinstance(source.get("source_protocol_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                    source["source_protocol_id"]) is None
                or not isinstance(source.get("source_protocol_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    source["source_protocol_digest"]) is None
                or not isinstance(source.get("source_generation_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                    source["source_generation_id"]) is None
                or type(source.get("source_generation_index")) is not int
                or source["source_generation_index"] < 0
                or not isinstance(source.get("scorer_revision_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    source["scorer_revision_digest"]) is None
                or not isinstance(source.get("closure_evidence_ref"), Mapping)
                or not isinstance(source.get("receipt_bundles"), Sequence)
                or isinstance(source["receipt_bundles"],
                    (str, bytes, bytearray))
                or not source["receipt_bundles"]):
            raise ValueError("cumulative_closed_history_source_invalid")
        closure_ref = source["closure_evidence_ref"]
        if (set(closure_ref) != {
                    "evidence_id", "evidence_digest", "evidence_type"}
                or not isinstance(closure_ref.get("evidence_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                    closure_ref["evidence_id"]) is None
                or not isinstance(closure_ref.get("evidence_digest"), str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    closure_ref["evidence_digest"]) is None
                or closure_ref.get("evidence_type")
                    != "closed_strategy_history_generation"):
            raise ValueError("cumulative_closed_history_closure_ref_invalid")
        generation_indices.append(source["source_generation_index"])
        normalized = dict(source)
        normalized["closure_evidence_ref"] = dict(closure_ref)
        normalized["receipt_bundles"] = list(source["receipt_bundles"])
        normalized_sources.append(normalized)
        all_bundles.extend(normalized["receipt_bundles"])

    if generation_indices != list(range(target_generation_index)):
        raise ValueError("cumulative_closed_history_generation_sequence_invalid")

    source_manifest_rows = [{
        "source_protocol_id": source["source_protocol_id"],
        "source_protocol_digest": source["source_protocol_digest"],
        "source_generation_id": source["source_generation_id"],
        "source_generation_index": source["source_generation_index"],
        "scorer_revision_digest": source["scorer_revision_digest"],
        "closure_evidence_id": source["closure_evidence_ref"]["evidence_id"],
        "closure_evidence_digest": source["closure_evidence_ref"][
            "evidence_digest"],
        "receipt_bundle_count": len(source["receipt_bundles"]),
    } for source in normalized_sources]
    aggregate_digest = _digest_payload(source_manifest_rows)
    aggregate_id = "closed-history-" + aggregate_digest[7:23]
    aggregate_source_id = "closed-gen-chain-" + aggregate_digest[7:23]
    aggregate_scorer_digest = _digest_payload([
        source["scorer_revision_digest"] for source in normalized_sources])
    aggregate_closure_ref = {
        "evidence_id": aggregate_id,
        "evidence_digest": aggregate_digest,
        "evidence_type": "closed_strategy_history_generation",
    }

    def verify_all_generation_closures(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        if (dict(evidence_ref) != aggregate_closure_ref
                or expected_bindings.get("source_protocol_id")
                    != aggregate_source_id
                or expected_bindings.get("source_protocol_digest")
                    != aggregate_digest
                or expected_bindings.get("source_generation_id")
                    != aggregate_source_id
                or expected_bindings.get("source_generation_index")
                    != target_generation_index - 1
                or expected_bindings.get("target_generation_index")
                    != target_generation_index
                or expected_bindings.get("scorer_revision_digest")
                    != aggregate_scorer_digest):
            return {"evidence_id": aggregate_id,
                "evidence_digest": aggregate_digest,
                "verified": False, "bindings": {}}
        task_digests = expected_bindings.get("source_task_digests")
        record_ids = expected_bindings.get("source_record_ids")
        record_digests = expected_bindings.get("source_record_digests")
        bundle_digests = expected_bindings.get("source_bundle_digests")
        if (not isinstance(task_digests, list)
                or not isinstance(record_ids, list)
                or not isinstance(record_digests, list)
                or not isinstance(bundle_digests, list)
                or len(task_digests) != len(record_ids)
                or len(task_digests) != len(record_digests)
                or len(task_digests) != len(bundle_digests)
                or sum(len(source["receipt_bundles"])
                    for source in normalized_sources) != len(task_digests)):
            return {"evidence_id": aggregate_id,
                "evidence_digest": aggregate_digest,
                "verified": False, "bindings": {}}
        offset = 0
        for source in normalized_sources:
            count = len(source["receipt_bundles"])
            task_slice = task_digests[offset:offset + count]
            id_slice = record_ids[offset:offset + count]
            record_slice = record_digests[offset:offset + count]
            bundle_slice = bundle_digests[offset:offset + count]
            group_roster_digest = _digest_payload([
                {"source_task_digest": task_digest,
                    "record_id": record_id,
                    "record_digest": record_digest,
                    "receipt_bundle_digest": bundle_digest,
                    "closure_evidence_digest": source[
                        "closure_evidence_ref"]["evidence_digest"]}
                for task_digest, record_id, record_digest, bundle_digest in zip(
                    task_slice, id_slice, record_slice, bundle_slice)])
            group_bindings = {
                "source_protocol_id": source["source_protocol_id"],
                "source_protocol_digest": source["source_protocol_digest"],
                "source_generation_id": source["source_generation_id"],
                "source_generation_index": source[
                    "source_generation_index"],
                "target_generation_index": target_generation_index,
                "scorer_revision_digest": source["scorer_revision_digest"],
                "history_roster_digest": group_roster_digest,
                "source_task_digests": task_slice,
                "source_record_ids": id_slice,
                "source_record_digests": record_slice,
                "source_bundle_digests": bundle_slice,
                "generation_closed": True,
                "independently_scored": True,
                "answer_values_recorded": False,
                "heldout_answers_accessed": False,
            }
            proof = history_generation_closure_verifier(
                evidence_ref=dict(source["closure_evidence_ref"]),
                expected_bindings=group_bindings)
            if (not isinstance(proof, Mapping)
                    or set(proof) != {"evidence_id", "evidence_digest",
                        "verified", "bindings"}
                    or proof.get("evidence_id")
                        != source["closure_evidence_ref"]["evidence_id"]
                    or proof.get("evidence_digest")
                        != source["closure_evidence_ref"]["evidence_digest"]
                    or proof.get("verified") is not True
                    or proof.get("bindings") != group_bindings):
                return {"evidence_id": aggregate_id,
                    "evidence_digest": aggregate_digest,
                    "verified": False, "bindings": {}}
            offset += count
        return {"evidence_id": aggregate_id,
            "evidence_digest": aggregate_digest,
            "verified": True, "bindings": dict(expected_bindings)}

    result = _run_closed_generation_strategy_history_condition(
        protocol=protocol, attempt_specs=attempt_specs,
        closed_history_receipt_bundles=all_bundles,
        closed_history_source_protocol_id=aggregate_source_id,
        closed_history_source_protocol_digest=aggregate_digest,
        closed_history_source_generation_id=aggregate_source_id,
        closed_history_source_generation_index=target_generation_index - 1,
        target_generation_index=target_generation_index,
        closed_history_scorer_revision_digest=aggregate_scorer_digest,
        closed_history_closure_evidence_ref=aggregate_closure_ref,
        closed_history_closure_verifier=verify_all_generation_closures,
        history_policy="cumulative_closed_generations",
        closure_recheck_count=len(normalized_sources),
        store_factory=store_factory,
        feedback_trace_evidence_verifier=(
            feedback_trace_evidence_verifier),
        execution_evidence_verifier=execution_evidence_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier)
    semantic = {key: value for key, value in result.items()
        if key != "cycle_digest"}
    semantic["closed_history_generations"] = [{
        "source_protocol_id": source["source_protocol_id"],
        "source_protocol_digest": source["source_protocol_digest"],
        "source_generation_id": source["source_generation_id"],
        "source_generation_index": source["source_generation_index"],
        "scorer_revision_digest": source["scorer_revision_digest"],
        "closure_evidence_digest": source["closure_evidence_ref"][
            "evidence_digest"],
        "receipt_bundle_count": len(source["receipt_bundles"]),
    } for source in normalized_sources]
    semantic["schema_version"] = (
        "sentientos.cumulative_closed_generation_strategy_history_condition_run:v1")
    return {**semantic, "cycle_digest": _digest_payload(semantic)}
