"""Select a support-fit composition lineage from verified acquisition history.

This workbench adapter reuses the existing answer-free strategy selector. It
aggregates outcome estimates by verified executable semantics, then binds the
choice and qualification to one exact candidate lineage from the current
search inventory. Equivalent computation never merges source evidence or
permission lineages.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import tracemalloc
from collections.abc import Mapping, Sequence
from typing import Any

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
    reverify_experiment_acquisition_strategy_selection,
    select_experiment_acquisition_strategy,
)
from work.bounded_executable_procedure_composition import (
    qualify_composition_search_result,
    verify_composition_search_result,
    verify_qualified_executable_procedure,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_strategy_execution_receipt,
    build_strategy_feedback_trace_receipt,
    build_strategy_qualification_score_receipt,
    build_strategy_outcome_receipt_bundle,
    verify_strategy_feedback_event_capture_payload,
    verify_strategy_feedback_trace_receipt,
)
from work.qualified_procedure_source_selection import (
    search_selected_qualified_procedure_compositions,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_SCHEMA = "sentientos.support_fit_history_selection:v2"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _inventory(search_result: Mapping[str, Any]) -> tuple[list[str], str]:
    rows = search_result.get("support_fit_lineage_programs")
    if not isinstance(rows, list) or not rows:
        raise ValueError("support_fit_history_selection_no_candidates")
    inventory = []
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("support_fit_history_selection_invalid_candidate")
        program_digest = row.get("program_digest")
        semantic_digest = row.get("program_semantic_digest")
        if (not isinstance(program_digest, str)
                or _DIGEST.fullmatch(program_digest) is None
                or not isinstance(semantic_digest, str)
                or _DIGEST.fullmatch(semantic_digest) is None):
            raise ValueError("support_fit_history_selection_invalid_candidate")
        inventory.append({"lineage_program_digest": program_digest,
            "program_semantic_digest": semantic_digest})
    inventory.sort(key=lambda row: row["lineage_program_digest"])
    digests = [row["lineage_program_digest"] for row in inventory]
    if len(set(digests)) != len(digests):
        raise ValueError("support_fit_history_selection_duplicate_candidate")
    return digests, _digest(inventory)


def _semantic_lineage_inventory(search_result: Mapping[str, Any]
        ) -> tuple[dict[str, list[str]], str]:
    rows = search_result.get("support_fit_lineage_programs")
    if not isinstance(rows, list) or not rows:
        raise ValueError("support_fit_history_selection_no_candidates")
    grouped: dict[str, list[str]] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            raise ValueError("support_fit_history_selection_invalid_candidate")
        program_digest = row.get("program_digest")
        semantic_digest = row.get("program_semantic_digest")
        if (not isinstance(program_digest, str)
                or _DIGEST.fullmatch(program_digest) is None
                or not isinstance(semantic_digest, str)
                or _DIGEST.fullmatch(semantic_digest) is None):
            raise ValueError("support_fit_history_selection_invalid_candidate")
        grouped.setdefault(semantic_digest, []).append(program_digest)
    normalized = {semantic: sorted(lineages)
        for semantic, lineages in sorted(grouped.items())}
    if any(len(set(lineages)) != len(lineages)
            for lineages in normalized.values()):
        raise ValueError("support_fit_history_selection_duplicate_candidate")
    return normalized, _digest(normalized)


def select_support_fit_lineage_by_history(*, search_result: Mapping[str, Any],
        task_profile_digest: str, procedure_archive_digest: str,
        permission_inventory_digest: str,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        history_permission_inventory_verifier: Any,
        default_lineage_program_digest: str | None = None,
        minimum_observations_per_candidate: int = 2,
        event_observer: Any = None) -> dict[str, Any]:
    """Choose one exact support-fit lineage; history cannot add or authorize it."""
    if (not isinstance(search_result, Mapping)
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in (task_profile_digest, procedure_archive_digest,
                    permission_inventory_digest))
            or not isinstance(history_records, Sequence)
            or isinstance(history_records, (str, bytes))
            or (event_observer is not None
                and not callable(event_observer))
            or not callable(history_permission_inventory_verifier)
            or type(minimum_observations_per_candidate) is not int
            or minimum_observations_per_candidate < 2):
        raise ValueError("support_fit_history_selection_input_invalid")
    verified_search = verify_composition_search_result(search_result)
    if search_result.get("status") not in {
            "unique_support_fit", "ambiguous_support_fit"}:
        raise ValueError("support_fit_history_selection_search_not_qualifiable")
    candidate_digests, candidate_inventory_digest = _inventory(search_result)
    semantic_lineages, semantic_inventory_digest = (
        _semantic_lineage_inventory(search_result))
    if any(not isinstance(record, Mapping)
            or record.get("schema_version")
                != "sentientos.acquisition_strategy_outcome:v2"
            or not isinstance(record.get("candidate_selection_digest"), str)
            or _DIGEST.fullmatch(record["candidate_selection_digest"]) is None
            for record in history_records):
        raise ValueError("support_fit_history_candidate_evidence_required")
    for record in history_records:
        candidate_selection_digest = record["candidate_selection_digest"]
        expected_permission_binding = {
            "record_digest": record.get("record_digest"),
            "candidate_selection_digest": candidate_selection_digest,
            "permission_inventory_digest": permission_inventory_digest,
            "verified": True,
        }
        permission_proof = history_permission_inventory_verifier(
            record=dict(record),
            permission_inventory_digest=permission_inventory_digest)
        if (not isinstance(permission_proof, Mapping)
                or dict(permission_proof) != expected_permission_binding):
            raise ValueError(
                "support_fit_history_permission_inventory_unverified")
        if event_observer is not None:
            event_observer("selection_work_unit", {
                "work_kind": "verified_permission_inventory",
                "record_digest": record.get("record_digest"),
            })
    default = default_lineage_program_digest or candidate_digests[0]
    if default not in candidate_digests:
        raise ValueError("support_fit_history_selection_default_out_of_inventory")
    default_semantic = next(semantic for semantic, lineages
        in semantic_lineages.items() if default in lineages)
    # Outcome history estimates executable behavior. A fresh exact lineage is
    # still selected from the current search inventory and qualified separately.
    revisions = {semantic: semantic for semantic in semantic_lineages}
    selected = select_experiment_acquisition_strategy(
        strategy_revision_digests=revisions,
        default_strategy_id=default_semantic,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        minimum_observations_per_strategy=minimum_observations_per_candidate,
        event_observer=event_observer,
    )
    selected_semantic = selected["selected_strategy_id"]
    selected_lineage = (default if selected_semantic == default_semantic
        else semantic_lineages[selected_semantic][0])
    semantic = {
        "schema_version": _SCHEMA,
        "search_digest": verified_search["search_digest"],
        "support_fit_lineage_inventory_digest": candidate_inventory_digest,
        "eligible_lineage_program_digests": candidate_digests,
        "semantic_strategy_lineage_inventory": semantic_lineages,
        "semantic_strategy_lineage_inventory_digest": semantic_inventory_digest,
        "selected_program_semantic_digest": selected_semantic,
        "selected_lineage_program_digest": selected_lineage,
        "default_lineage_program_digest": default,
        "default_program_semantic_digest": default_semantic,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": procedure_archive_digest,
        "permission_inventory_digest": permission_inventory_digest,
        "history_selection_record": selected,
        "history_records_scanned": selected["history_records_scanned"],
        "selection_work_units": selected["selection_work_units"],
        "history_permission_inventory_records_verified": True,
        "history_permission_inventory_record_count": len(history_records),
        "heldout_answers_accessed": False,
        "answer_values_recorded": False,
        "permission_inventory_reverified": False,
        "authority": False,
        "execution_authority": False,
    }
    return {**semantic, "selection_digest": _digest(semantic)}


def run_history_selected_support_fit_attempt(*,
        search_inputs: Mapping[str, Any],
        history_selection_inputs: Mapping[str, Any],
        qualification_context: Mapping[str, Any],
        qualification_evaluator: Any,
        qualification_evidence_verifier: Any,
        preselection_history_recheck: Mapping[str, Any] | None = None,
        maximum_events: int = 100_000) -> dict[str, Any]:
    """Run one deterministic search, history choice, and sealed qualification.

    The evaluator callback receives only the selected procedure and frozen
    qualification context, and returns an answer-free count summary plus
    independently verifiable receipt references. Event counts are captured
    inside the actual search, selector, and qualification loops. The returned
    execution measurement covers this operation and reports Python allocation
    peak explicitly; it is not a process-wide memory measurement.
    """
    if (not isinstance(search_inputs, Mapping)
            or "event_observer" in search_inputs
            or not isinstance(history_selection_inputs, Mapping)
            or "search_result" in history_selection_inputs
            or "event_observer" in history_selection_inputs
            or not isinstance(qualification_context, Mapping)
            or not callable(qualification_evaluator)
            or not callable(qualification_evidence_verifier)
            or type(maximum_events) is not int or maximum_events < 1
            or (preselection_history_recheck is not None
                and (not isinstance(preselection_history_recheck, Mapping)
                    or set(preselection_history_recheck) != {
                        "work_kind", "prefix_digest", "bundle_count",
                        "elapsed_ns"}
                    or preselection_history_recheck.get("work_kind")
                        != "stored_history_prefix_recheck"
                    or not isinstance(preselection_history_recheck.get(
                        "prefix_digest"), str)
                    or _DIGEST.fullmatch(preselection_history_recheck[
                        "prefix_digest"]) is None
                    or type(preselection_history_recheck.get(
                        "bundle_count")) is not int
                    or preselection_history_recheck["bundle_count"] < 0
                    or type(preselection_history_recheck.get(
                        "elapsed_ns")) is not int
                    or preselection_history_recheck["elapsed_ns"] < 0))
            or tracemalloc.is_tracing()):
        raise ValueError("support_fit_attempt_runner_input_invalid")
    required_context = {"target_task_digest", "target_task_family_id",
        "target_recurrence_context_id", "target_recurrence_context_status",
        "active_model_identity_digest", "qualification_probe_inputs",
        "prior_exposed_probe_input_digests"}
    if (set(qualification_context) != required_context
            or not isinstance(qualification_context.get(
                "qualification_probe_inputs"), Sequence)
            or isinstance(qualification_context.get(
                "qualification_probe_inputs"), (str, bytes))
            or not 12 <= len(qualification_context[
                "qualification_probe_inputs"]) <= 100_000
            or any(type(value) is not int for value in qualification_context[
                "qualification_probe_inputs"])
            or len(set(qualification_context[
                "qualification_probe_inputs"])) != len(
                    qualification_context["qualification_probe_inputs"])
            or not isinstance(qualification_context.get(
                "prior_exposed_probe_input_digests"), Sequence)
            or isinstance(qualification_context.get(
                "prior_exposed_probe_input_digests"), (str, bytes))
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in qualification_context[
                    "prior_exposed_probe_input_digests"])
            or len(set(qualification_context[
                "prior_exposed_probe_input_digests"])) != len(
                    qualification_context["prior_exposed_probe_input_digests"])
            or not isinstance(qualification_context.get(
                "target_task_family_id"), str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}",
                qualification_context["target_task_family_id"]) is None
            or not isinstance(qualification_context.get(
                "target_recurrence_context_id"), str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}",
                qualification_context["target_recurrence_context_id"]) is None
            or qualification_context.get("target_recurrence_context_status")
                != "stable"
            or not isinstance(qualification_context.get(
                "active_model_identity_digest"), str)
            or _DIGEST.fullmatch(qualification_context[
                "active_model_identity_digest"]) is None):
        raise ValueError("support_fit_attempt_qualification_context_invalid")
    task_digest = qualification_context["target_task_digest"]
    if (not isinstance(task_digest, str)
            or _DIGEST.fullmatch(task_digest) is None):
        raise ValueError("support_fit_attempt_task_binding_invalid")

    capture = StrategyFeedbackEventCapture(maximum_events=maximum_events)
    if preselection_history_recheck is not None:
        capture("history_prefix_recheck", {
            key: value for key, value in preselection_history_recheck.items()
            if key != "work_kind"})
    tracemalloc.start()
    started_ns = time.perf_counter_ns()
    try:
        search_record = search_selected_qualified_procedure_compositions(
            **dict(search_inputs), event_observer=capture)
        if search_record.get("target_task_digest") != task_digest:
            raise ValueError("support_fit_attempt_search_task_mismatch")
        bounded_search = search_record.get("bounded_search_result")
        if not isinstance(bounded_search, Mapping):
            raise ValueError("support_fit_attempt_search_result_invalid")
        search_status = search_record.get("status")
        selection_record = None
        selected_program = None
        if search_status in {"unique_support_fit", "ambiguous_support_fit"}:
            selection_inputs = {**dict(history_selection_inputs),
                "search_result": dict(bounded_search)}
            selection_record = select_support_fit_lineage_by_history(
                **selection_inputs, event_observer=capture)
            if selection_record.get("search_digest") != bounded_search.get(
                    "search_digest"):
                raise ValueError("support_fit_attempt_selection_search_mismatch")
            selected_digest = selection_record[
                "selected_lineage_program_digest"]
            lineage_rows = bounded_search.get(
                "support_fit_lineage_programs")
            if not isinstance(lineage_rows, list):
                raise ValueError("support_fit_attempt_lineage_inventory_invalid")
            selected_rows = [row for row in lineage_rows
                if isinstance(row, Mapping)
                and row.get("program_digest") == selected_digest]
            if len(selected_rows) != 1:
                raise ValueError("support_fit_attempt_selected_lineage_missing")
            selected_program = dict(selected_rows[0]["program"])
        elif search_status not in {"search_budget_exceeded", "no_support_fit"}:
            raise ValueError("support_fit_attempt_search_status_invalid")

        raw_score = qualification_evaluator(
            target_task_digest=task_digest,
            selected_program=selected_program,
            qualification_probe_inputs=list(qualification_context[
                "qualification_probe_inputs"]))
        score_fields = {"correct_count", "wrong_count", "abstained_count",
            "qualification_evidence_ref", "outcome_evidence_ref"}
        if not isinstance(raw_score, Mapping) or set(raw_score) != score_fields:
            raise ValueError("support_fit_attempt_score_summary_invalid")
        counts = [raw_score[key] for key in (
            "correct_count", "wrong_count", "abstained_count")]
        probe_count = len(qualification_context["qualification_probe_inputs"])
        if (any(type(value) is not int or value < 0 for value in counts)
                or sum(counts) != probe_count
                or (selected_program is None
                    and (counts[0] != 0 or counts[1] != 0
                        or counts[2] != probe_count))):
            raise ValueError("support_fit_attempt_score_count_invalid")
        qualification_ref = raw_score["qualification_evidence_ref"]
        outcome_ref = raw_score["outcome_evidence_ref"]
        if ((selected_program is not None
                and (not isinstance(qualification_ref, Mapping)
                    or set(qualification_ref) != {
                        "evidence_id", "evidence_digest", "evidence_type"}
                    or qualification_ref.get("evidence_type")
                        != "independent_procedure_qualification"))
                or (selected_program is None and qualification_ref is not None)
                or not isinstance(outcome_ref, Mapping)
                or set(outcome_ref) != {
                    "evidence_id", "evidence_digest", "evidence_type"}
                or outcome_ref.get("evidence_type")
                    != "independently_scored_strategy_outcome"):
            raise ValueError("support_fit_attempt_score_receipt_invalid")

        qualification_record = None
        if (selected_program is not None
                and counts == [probe_count, 0, 0]):
            qualification_record = qualify_history_selected_support_fit(
                selection_record=selection_record,
                selection_inputs=selection_inputs,
                qualification_inputs={**dict(qualification_context),
                    "correct_count": counts[0], "wrong_count": counts[1],
                    "abstained_count": counts[2],
                    "qualification_evidence_ref": dict(qualification_ref),
                    "evidence_verifier": qualification_evidence_verifier},
                event_observer=capture)
        termination_status = (
            "qualified" if qualification_record is not None else
            "abstained" if counts[2] == probe_count else "failed")
        event_payload = capture.evidence_payload()
    finally:
        elapsed_ns = max(0, time.perf_counter_ns() - started_ns)
        _current_memory_bytes, peak_memory_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

    if selection_record is None:
        strategy_id = ("search_budget_exceeded"
            if search_status == "search_budget_exceeded" else "no_support_fit")
        strategy_revision_digest = _digest({
            "search_digest": search_record["search_digest"],
            "termination_status": termination_status})
        candidate_selection_digest = None
        qualified_procedure = None
    else:
        strategy_id = selection_record["selected_program_semantic_digest"]
        strategy_revision_digest = strategy_id
        candidate_selection_digest = selection_record["selection_digest"]
        qualified_procedure = (qualification_record[
            "qualified_procedure"] if qualification_record is not None else None)
    execution_measurement = {"schema_version":
            "sentientos.support_fit_attempt_execution_measurement:v1",
        "source_task_digest": task_digest,
        "search_digest": search_record["search_digest"],
        "selection_digest": (None if selection_record is None else
            selection_record["selection_digest"]),
        "event_capture_payload_digest": event_payload["payload_digest"],
        "elapsed_ns": elapsed_ns,
        "peak_memory_bytes": peak_memory_bytes,
        "memory_measurement_method": "python_tracemalloc_peak",
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False}
    return {"schema_version":
            "sentientos.procedural_strategy_attempt_measurement:v1",
        "source_task_digest": task_digest,
        "task_profile_digest": history_selection_inputs[
            "task_profile_digest"],
        "procedure_archive_digest": history_selection_inputs[
            "procedure_archive_digest"],
        "search_record": search_record,
        "selection_record": selection_record,
        "qualification_record": qualification_record,
        "strategy_id": strategy_id,
        "strategy_revision_digest": strategy_revision_digest,
        "candidate_selection_digest": candidate_selection_digest,
        "qualified_procedure": qualified_procedure,
        "termination_status": termination_status,
        "score_summary": {key: raw_score[key] for key in score_fields},
        "qualification_score_binding": {
            "target_task_family_id": qualification_context[
                "target_task_family_id"],
            "target_recurrence_context_id": qualification_context[
                "target_recurrence_context_id"],
            "target_recurrence_context_status": qualification_context[
                "target_recurrence_context_status"],
            "active_model_identity_digest": qualification_context[
                "active_model_identity_digest"],
            "qualification_input_commitment_digest": _digest([
                _digest({"probe_input": value}) for value in
                qualification_context["qualification_probe_inputs"]]),
            "prior_probe_exposure_inventory_digest": _digest(sorted(
                qualification_context[
                    "prior_exposed_probe_input_digests"])),
            "qualification_probe_count": probe_count,
        },
        "event_capture_payload": event_payload,
        "execution_measurement_payload": execution_measurement,
        "execution_measurement_payload_digest": _digest(
            execution_measurement),
        "elapsed_ns": elapsed_ns,
        "peak_memory_bytes": peak_memory_bytes,
        "memory_measurement_method": "python_tracemalloc_peak",
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False}


def build_history_selected_support_fit_attempt_receipt_bundle(*,
        attempt_result: Mapping[str, Any],
        history_selection_inputs: Mapping[str, Any], record_id: str,
        feedback_trace_evidence_ref: Mapping[str, Any],
        execution_evidence_ref: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any,
        execution_evidence_verifier: Any,
        outcome_evidence_verifier: Any,
        qualification_evidence_verifier: Any = None) -> dict[str, Any]:
    """Turn one completed selected attempt into independently checked receipts.

    Counts come only from the captured loop events, and resource values come
    only from the digest-bound execution measurement returned by the runner.
    Custody verifiers must independently bind those values to persisted runner
    and evaluator evidence; this helper does not provide that custody.
    """
    if (not isinstance(attempt_result, Mapping)
            or not isinstance(history_selection_inputs, Mapping)
            or not isinstance(attempt_result.get("selection_record"), Mapping)
            or not isinstance(attempt_result.get("search_record"), Mapping)
            or not isinstance(attempt_result.get(
                "execution_measurement_payload"), Mapping)):
        raise ValueError("support_fit_attempt_receipt_input_invalid")
    selection_record = dict(attempt_result["selection_record"])
    search_record = attempt_result["search_record"]
    bounded_search = search_record.get("bounded_search_result")
    if not isinstance(bounded_search, Mapping):
        raise ValueError("support_fit_attempt_receipt_search_invalid")
    selection_inputs = {**dict(history_selection_inputs),
        "search_result": dict(bounded_search)}
    reverify_support_fit_lineage_history_selection(
        selection_record=selection_record, **selection_inputs)

    payload = verify_strategy_feedback_event_capture_payload(
        attempt_result.get("event_capture_payload"))
    measurement = dict(attempt_result["execution_measurement_payload"])
    if (attempt_result.get("execution_measurement_payload_digest")
            != _digest(measurement)
            or measurement.get("schema_version")
                != "sentientos.support_fit_attempt_execution_measurement:v1"
            or measurement.get("source_task_digest")
                != attempt_result.get("source_task_digest")
            or measurement.get("search_digest")
                != search_record.get("search_digest")
            or measurement.get("selection_digest")
                != selection_record.get("selection_digest")
            or measurement.get("event_capture_payload_digest")
                != payload.get("payload_digest")
            or attempt_result.get("termination_status") not in {
                "qualified", "failed", "abstained"}):
        raise ValueError("support_fit_attempt_receipt_measurement_mismatch")
    strategy_id = selection_record["selected_program_semantic_digest"]
    task_profile_digest = selection_record["task_profile_digest"]
    procedure_archive_digest = selection_record["procedure_archive_digest"]
    trace = build_strategy_feedback_trace_receipt(
        record_id=record_id, strategy_id=strategy_id,
        strategy_revision_digest=strategy_id,
        source_task_digest=attempt_result["source_task_digest"],
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        event_rows=payload["event_rows"],
        evidence_ref=feedback_trace_evidence_ref,
        evidence_verifier=feedback_trace_evidence_verifier)
    execution = build_strategy_execution_receipt(
        record_id=record_id, strategy_id=strategy_id,
        strategy_revision_digest=strategy_id,
        source_task_digest=attempt_result["source_task_digest"],
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=procedure_archive_digest,
        event_rows_digest=trace["event_rows_digest"],
        elapsed_ns=measurement["elapsed_ns"],
        peak_memory_bytes=measurement["peak_memory_bytes"],
        evidence_ref=execution_evidence_ref,
        evidence_verifier=execution_evidence_verifier)
    qualification_record = attempt_result.get("qualification_record")
    qualified_procedure = attempt_result.get("qualified_procedure")
    score_summary = attempt_result.get("score_summary")
    if (not isinstance(score_summary, Mapping)
            or not isinstance(score_summary.get("outcome_evidence_ref"), Mapping)):
        raise ValueError("support_fit_attempt_receipt_outcome_evidence_missing")
    score_binding = attempt_result.get("qualification_score_binding")
    qualification_ref = score_summary.get("qualification_evidence_ref")
    if (not isinstance(score_binding, Mapping)
            or not isinstance(qualification_ref, Mapping)):
        raise ValueError("support_fit_attempt_score_receipt_binding_missing")
    qualification_score_receipt = build_strategy_qualification_score_receipt(
        record_id=record_id, strategy_id=selection_record[
            "selected_program_semantic_digest"],
        strategy_revision_digest=selection_record[
            "selected_program_semantic_digest"],
        source_task_digest=attempt_result["source_task_digest"],
        task_profile_digest=selection_record["task_profile_digest"],
        procedure_archive_digest=selection_record[
            "procedure_archive_digest"],
        candidate_selection_digest=selection_record["selection_digest"],
        program_digest=selection_record[
            "selected_lineage_program_digest"],
        target_task_family_id=score_binding["target_task_family_id"],
        target_recurrence_context_id=score_binding[
            "target_recurrence_context_id"],
        target_recurrence_context_status=score_binding[
            "target_recurrence_context_status"],
        active_model_identity_digest=score_binding[
            "active_model_identity_digest"],
        qualification_input_commitment_digest=score_binding[
            "qualification_input_commitment_digest"],
        prior_probe_exposure_inventory_digest=score_binding[
            "prior_probe_exposure_inventory_digest"],
        qualification_probe_count=score_binding[
            "qualification_probe_count"],
        correct_count=score_summary["correct_count"],
        wrong_count=score_summary["wrong_count"],
        abstained_count=score_summary["abstained_count"],
        evidence_ref=qualification_ref,
        evidence_verifier=outcome_evidence_verifier)
    if (attempt_result["termination_status"] == "qualified"
            and (not isinstance(qualification_record, Mapping)
                or not isinstance(qualified_procedure, Mapping))):
        raise ValueError("support_fit_attempt_receipt_qualification_missing")
    return build_support_fit_strategy_outcome_receipt_bundle(
        selection_record=selection_record,
        selection_inputs=selection_inputs,
        termination_status=attempt_result["termination_status"],
        qualified_procedure=qualified_procedure,
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier,
        execution_receipt=execution,
        execution_evidence_verifier=execution_evidence_verifier,
        outcome_evidence_ref=score_summary["outcome_evidence_ref"],
        outcome_evidence_verifier=outcome_evidence_verifier,
        qualification_score_receipt=qualification_score_receipt,
        qualification_evidence_verifier=qualification_evidence_verifier,
        event_capture_payload=payload)


def reverify_support_fit_lineage_history_selection(*,
        selection_record: Mapping[str, Any], **selection_inputs: Any) -> dict[str, Any]:
    """Replay the choice against the same verified search and history receipts."""
    expected = select_support_fit_lineage_by_history(**selection_inputs)
    if not isinstance(selection_record, Mapping) or dict(selection_record) != expected:
        raise ValueError("support_fit_history_selection_replay_mismatch")
    selected = expected["history_selection_record"]
    semantic_lineages = expected["semantic_strategy_lineage_inventory"]
    generic = reverify_experiment_acquisition_strategy_selection(
        selection_record=selected,
        strategy_revision_digests={semantic: semantic
            for semantic in semantic_lineages},
        default_strategy_id=expected["default_program_semantic_digest"],
        task_profile_digest=expected["task_profile_digest"],
        procedure_archive_digest=expected["procedure_archive_digest"],
        history_records=selection_inputs["history_records"],
        history_inventory_evidence_ref=(
            selection_inputs["history_inventory_evidence_ref"]),
        history_inventory_verifier=(
            selection_inputs["history_inventory_verifier"]),
        outcome_evidence_verifier=(
            selection_inputs["outcome_evidence_verifier"]),
        minimum_observations_per_strategy=selection_inputs.get(
            "minimum_observations_per_candidate", 2),
    )
    return {"selection_digest": expected["selection_digest"],
        "search_digest": expected["search_digest"],
        "candidate_inventory_digest": expected[
            "support_fit_lineage_inventory_digest"],
        "history_selection_digest": generic["selection_digest"],
        "same_search_inventory_reverified": True,
        "history_reverified": True,
        "history_permission_inventory_reverified": True,
        "authority": False}


def qualify_history_selected_support_fit(*, selection_record: Mapping[str, Any],
        selection_inputs: Mapping[str, Any],
        qualification_inputs: Mapping[str, Any],
        event_observer: Any = None) -> dict[str, Any]:
    """Qualify the exact history-selected lineage with its independent score.

    The history receipt is replayed first. Qualification then binds both the
    original search digest and history-selection digest, and still requires
    the existing exact-context disjoint qualification gate.
    """
    if (not isinstance(selection_inputs, Mapping)
            or not isinstance(qualification_inputs, Mapping)
            or "search_result" not in selection_inputs
            or any(key in qualification_inputs for key in (
                "search_result", "source_selection_digest",
                "selected_lineage_program_digest"))):
        raise ValueError("support_fit_history_qualification_input_invalid")
    replay = reverify_support_fit_lineage_history_selection(
        selection_record=selection_record, **dict(selection_inputs))
    qualified = qualify_composition_search_result(
        search_result=selection_inputs["search_result"],
        candidate_selection_digest=selection_record["selection_digest"],
        selected_lineage_program_digest=selection_record[
            "selected_lineage_program_digest"],
        event_observer=event_observer,
        **dict(qualification_inputs))
    return {"qualified_procedure": qualified,
        "selection_replay": replay,
        "selected_lineage_program_digest": selection_record[
            "selected_lineage_program_digest"],
        "search_digest": selection_record["search_digest"],
        "selection_digest": selection_record["selection_digest"],
        "qualification_exact_context_only": True,
        "cross_context_transfer_qualified": False,
        "resident_integration": False,
        "authority": False}


def build_support_fit_strategy_outcome_record(*, record_id: str,
        selection_record: Mapping[str, Any],
        selection_inputs: Mapping[str, Any], source_task_digest: str,
        termination_status: str,
        qualified_procedure: Mapping[str, Any] | None,
        pair_evaluations: int, candidate_example_evaluations: int,
        feedback_label_count: int, selection_work_units: int,
        elapsed_ns: int, peak_memory_bytes: int,
        outcome_evidence_ref: Mapping[str, Any],
        outcome_evidence_verifier: Any,
        qualification_evidence_verifier: Any = None) -> dict[str, Any]:
    """Create the next answer-free history record from one scored choice.

    A qualified procedure is reverified and bound into the v2 outcome record.
    Failed/abstained choices can also become history records, with the
    independently scored outcome receipt binding the selected candidate.
    """
    reverify_support_fit_lineage_history_selection(
        selection_record=selection_record, **dict(selection_inputs))
    if termination_status == "qualified":
        if (not isinstance(qualified_procedure, Mapping)
                or not callable(qualification_evidence_verifier)):
            raise ValueError("support_fit_history_outcome_qualification_missing")
        verify_qualified_executable_procedure(qualified_procedure,
            evidence_verifier=qualification_evidence_verifier)
        if (qualified_procedure.get("candidate_selection_digest")
                != selection_record.get("selection_digest")
                or qualified_procedure.get("search_digest")
                    != selection_record.get("search_digest")
                or qualified_procedure.get("program_semantic_digest")
                    != selection_record.get(
                        "selected_program_semantic_digest")
                or qualified_procedure.get("program_digest")
                    != selection_record.get(
                        "selected_lineage_program_digest")
                or qualified_procedure.get("target_task_digest")
                    != source_task_digest):
            raise ValueError("support_fit_history_outcome_binding_mismatch")
        qualified_digest = qualified_procedure[
            "qualified_procedure_digest"]
    elif termination_status in {"abstained", "failed", "timed_out", "invalid"}:
        if qualified_procedure is not None:
            raise ValueError("support_fit_history_outcome_unexpected_qualification")
        qualified_digest = None
    else:
        raise ValueError("support_fit_history_outcome_status_invalid")
    return build_acquisition_strategy_outcome_record(
        record_id=record_id,
        strategy_id=selection_record["selected_program_semantic_digest"],
        strategy_revision_digest=selection_record[
            "selected_program_semantic_digest"],
        source_task_digest=source_task_digest,
        task_profile_digest=selection_record["task_profile_digest"],
        procedure_archive_digest=selection_record[
            "procedure_archive_digest"],
        termination_status=termination_status,
        pair_evaluations=pair_evaluations,
        candidate_example_evaluations=candidate_example_evaluations,
        feedback_label_count=feedback_label_count,
        selection_work_units=selection_work_units,
        elapsed_ns=elapsed_ns,
        peak_memory_bytes=peak_memory_bytes,
        evidence_ref=outcome_evidence_ref,
        evidence_verifier=outcome_evidence_verifier,
        candidate_selection_digest=selection_record["selection_digest"],
        qualified_procedure_digest=qualified_digest)


def build_support_fit_strategy_outcome_receipt_bundle(*,
        selection_record: Mapping[str, Any],
        selection_inputs: Mapping[str, Any], termination_status: str,
        qualified_procedure: Mapping[str, Any] | None,
        feedback_trace_receipt: Mapping[str, Any],
        feedback_trace_evidence_verifier: Any,
        event_capture_payload: Mapping[str, Any] | None = None,
        execution_receipt: Mapping[str, Any],
        execution_evidence_verifier: Any,
        outcome_evidence_ref: Mapping[str, Any],
        outcome_evidence_verifier: Any,
        qualification_score_receipt: Mapping[str, Any] | None = None,
        qualification_evidence_verifier: Any = None) -> dict[str, Any]:
    """Build a support-fit outcome using receipt-derived cost dimensions.

    Replays the exact search/strategy selection, verifies the event and
    execution receipts, and binds qualification when present. No cost count,
    elapsed time, or memory value is accepted from the caller.
    """
    reverify_support_fit_lineage_history_selection(
        selection_record=selection_record, **dict(selection_inputs))
    trace = verify_strategy_feedback_trace_receipt(
        receipt=feedback_trace_receipt,
        evidence_verifier=feedback_trace_evidence_verifier)
    selected_strategy = selection_record["selected_program_semantic_digest"]
    if (trace["strategy_id"] != selected_strategy
            or trace["strategy_revision_digest"] != selected_strategy
            or trace["task_profile_digest"]
                != selection_record["task_profile_digest"]
            or trace["procedure_archive_digest"]
                != selection_record["procedure_archive_digest"]):
        raise ValueError("support_fit_history_receipt_binding_mismatch")
    if termination_status == "qualified":
        if (not isinstance(qualified_procedure, Mapping)
                or not callable(qualification_evidence_verifier)):
            raise ValueError("support_fit_history_outcome_qualification_missing")
        verify_qualified_executable_procedure(qualified_procedure,
            evidence_verifier=qualification_evidence_verifier)
        if (qualified_procedure.get("candidate_selection_digest")
                != selection_record.get("selection_digest")
                or qualified_procedure.get("search_digest")
                    != selection_record.get("search_digest")
                or qualified_procedure.get("program_semantic_digest")
                    != selected_strategy
                or qualified_procedure.get("program_digest")
                    != selection_record.get(
                        "selected_lineage_program_digest")
                or qualified_procedure.get("target_task_digest")
                    != trace["source_task_digest"]):
            raise ValueError("support_fit_history_outcome_binding_mismatch")
        qualified_digest = qualified_procedure[
            "qualified_procedure_digest"]
    elif termination_status in {"abstained", "failed", "timed_out", "invalid"}:
        if qualified_procedure is not None:
            raise ValueError(
                "support_fit_history_outcome_unexpected_qualification")
        qualified_digest = None
    else:
        raise ValueError("support_fit_history_outcome_status_invalid")
    return build_strategy_outcome_receipt_bundle(
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=feedback_trace_evidence_verifier,
        execution_receipt=execution_receipt,
        execution_evidence_verifier=execution_evidence_verifier,
        termination_status=termination_status,
        outcome_evidence_ref=outcome_evidence_ref,
        outcome_evidence_verifier=outcome_evidence_verifier,
        candidate_selection_digest=selection_record["selection_digest"],
        qualified_procedure_digest=qualified_digest,
        qualification_score_receipt=qualification_score_receipt,
        event_capture_payload=event_capture_payload)
