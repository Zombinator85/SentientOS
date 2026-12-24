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
    build_strategy_outcome_receipt_bundle,
    verify_strategy_feedback_trace_receipt,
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
        minimum_observations_per_candidate: int = 2) -> dict[str, Any]:
    """Choose one exact support-fit lineage; history cannot add or authorize it."""
    if (not isinstance(search_result, Mapping)
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in (task_profile_digest, procedure_archive_digest,
                    permission_inventory_digest))
            or not isinstance(history_records, Sequence)
            or isinstance(history_records, (str, bytes))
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
        event_capture_payload=event_capture_payload)
