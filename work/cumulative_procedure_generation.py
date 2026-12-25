"""Evidence-gated CPU workbench transition between procedure generations.

This module composes the existing source selector, bounded composition search,
qualification gate, and append-only archive. It does not write resident memory
or grant execution authority.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from work.qualified_procedure_archive import (
    append_qualified_procedure_archive,
    load_qualified_procedure_archive,
    persist_qualified_procedure_archive,
    verify_qualified_procedure_archive,
)
from work.qualified_procedure_source_selection import (
    qualify_selected_procedure_composition_search,
)
from work.qualified_procedure_history_selection import (
    reverify_qualified_procedure_history_selection,
)
from work.strategy_feedback_trace_contract import (
    verify_strategy_feedback_trace_receipt,
    verify_strategy_execution_receipt,
)


_FRESH_PROCESS_READER = r'''
import hashlib
import json
import sys
from pathlib import Path
document = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
body = {key: value for key, value in document.items()
    if key != "archive_digest"}
canonical = json.dumps(body, ensure_ascii=False, sort_keys=True,
    separators=(",", ":"), allow_nan=False).encode("utf-8")
calculated = "sha256:" + hashlib.sha256(canonical).hexdigest()
print(json.dumps({"archive_id": document.get("archive_id"),
    "archive_digest": document.get("archive_digest"),
    "calculated_archive_digest": calculated,
    "generation_count": len(document.get("entries", []))},
    sort_keys=True))
'''
_REQUIRED_STAGE_VERIFIER_KEYS = frozenset({
    "source_qualification_verifier",
    "source_acquisition_evidence_verifier",
    "transfer_evidence_verifier",
    "candidate_inventory_verifier",
    "support_disjointness_verifier",
    "qualification_evidence_verifier",
})
_OPTIONAL_STAGE_VERIFIER_KEYS = frozenset({
    "transfer_disjointness_evidence_verifier",
    "history_selection_verifiers",
    "source_acquisition_feedback_trace_verifier",
    "source_acquisition_execution_receipt_verifier",
})
_STAGE_VERIFIER_KEYS = (
    _REQUIRED_STAGE_VERIFIER_KEYS | _OPTIONAL_STAGE_VERIFIER_KEYS)
_BASE_COST_OBSERVATION_KEYS = frozenset({
    "evidence_receipt_rechecks",
    "target_feedback_labels",
    "pair_evaluations",
    "source_candidate_records_scanned",
    "candidate_example_executions",
    "primitive_rule_executions",
    "qualification_examples",
})
_HISTORY_COST_OBSERVATION_KEYS = frozenset({
    "history_records_scanned",
    "history_selection_work_units",
    "history_permission_inventory_verifications",
})
_EXECUTION_COST_OBSERVATION_KEYS = frozenset({
    "source_acquisition_elapsed_ns",
    "source_acquisition_peak_memory_bytes",
})


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _sum_generation_cost_observations(
        observations: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    totals = {key: 0 for key in sorted(_BASE_COST_OBSERVATION_KEYS)}
    has_history_cost = any(
        isinstance(row, Mapping)
        and bool(set(row) & _HISTORY_COST_OBSERVATION_KEYS)
        for row in observations)
    has_execution_cost = any(
        isinstance(row, Mapping)
        and bool(set(row) & _EXECUTION_COST_OBSERVATION_KEYS)
        for row in observations)
    if has_execution_cost and not all(
            isinstance(row, Mapping)
            and _EXECUTION_COST_OBSERVATION_KEYS.issubset(row)
            for row in observations):
        raise ValueError("cumulative_generation_execution_cost_incomplete")
    if has_history_cost:
        totals.update({key: 0 for key in sorted(
            _HISTORY_COST_OBSERVATION_KEYS)})
    if has_execution_cost:
        totals.update({key: 0 for key in sorted(
            _EXECUTION_COST_OBSERVATION_KEYS)})
    for row in observations:
        expected = (_BASE_COST_OBSERVATION_KEYS
            | (_HISTORY_COST_OBSERVATION_KEYS
                if isinstance(row, Mapping)
                and bool(set(row) & _HISTORY_COST_OBSERVATION_KEYS)
                else frozenset())
            | (_EXECUTION_COST_OBSERVATION_KEYS
                if has_execution_cost else frozenset()))
        if (not isinstance(row, Mapping) or set(row) != expected
                or any(type(row[key]) is not int or row[key] < 0
                    for key in expected)):
            raise ValueError("cumulative_generation_cost_observations_invalid")
        for key in expected:
            totals[key] += row[key]
    return totals


def _fresh_process_checkpoint_summary(path: Path) -> dict[str, Any]:
    try:
        child = subprocess.run([sys.executable, "-c",
            _FRESH_PROCESS_READER, str(path)],
            capture_output=True, text=True, check=True, timeout=120)
        summary = json.loads(child.stdout)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        raise ValueError(
            "cumulative_generation_chain_fresh_process_reload_failed") \
            from error
    if not isinstance(summary, Mapping):
        raise ValueError("cumulative_generation_chain_reload_mismatch")
    return dict(summary)


def _verify_inventory_is_archived(*, archive: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]]) -> None:
    """Reject a generation inventory that injects or alters archived sources."""
    archived = {
        entry["procedure"]["qualified_procedure_digest"]: entry
        for entry in archive["entries"]
    }
    seen: set[str] = set()
    for row in candidates:
        if (not isinstance(row, Mapping)
                or set(row) != {"procedure", "source_acquisition_feedback_count",
                    "source_acquisition_evidence_ref", "transfer_evidence_ref"}
                or not isinstance(row.get("procedure"), Mapping)
                or type(row.get("source_acquisition_feedback_count")) is not int
                or row["source_acquisition_feedback_count"] < 0
                or not isinstance(row.get("source_acquisition_evidence_ref"),
                    Mapping)
                or (row.get("transfer_evidence_ref") is not None
                    and not isinstance(row.get("transfer_evidence_ref"),
                        Mapping))):
            raise ValueError("cumulative_generation_source_inventory_invalid")
        digest = row["procedure"].get("qualified_procedure_digest")
        if (not isinstance(digest, str) or digest not in archived
                or digest in seen):
            raise ValueError("cumulative_generation_source_inventory_not_archived")
        source = archived[digest]
        if (dict(row["procedure"]) != dict(source["procedure"])
                or row["source_acquisition_feedback_count"]
                    != source["source_acquisition_feedback_count"]
                or dict(row["source_acquisition_evidence_ref"])
                    != dict(source["source_acquisition_evidence_ref"])):
            raise ValueError("cumulative_generation_archived_source_changed")
        seen.add(digest)


def qualify_and_append_composition_generation(*, archive: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        selection_record: Mapping[str, Any],
        search_record: Mapping[str, Any],
        support_examples: Sequence[Mapping[str, Any]],
        source_qualification_verifier: Any,
        source_acquisition_evidence_verifier: Any,
        transfer_evidence_verifier: Any,
        candidate_inventory_verifier: Any,
        support_disjointness_evidence_ref: Mapping[str, Any],
        support_disjointness_verifier: Any,
        target_task_digest: str,
        target_task_family_id: str,
        target_recurrence_context_id: str,
        target_recurrence_context_status: str,
        active_model_identity_digest: str,
        qualification_probe_inputs: Sequence[int],
        prior_exposed_probe_input_digests: Sequence[str],
        correct_count: int,
        wrong_count: int,
        abstained_count: int,
        qualification_evidence_ref: Mapping[str, Any],
        qualification_evidence_verifier: Any,
        source_acquisition_feedback_count: int | None = None,
        source_acquisition_evidence_ref: Mapping[str, Any] | None = None,
        source_acquisition_feedback_trace_receipt: Mapping[str, Any] | None = None,
        source_acquisition_feedback_trace_verifier: Any = None,
        source_acquisition_execution_receipt: Mapping[str, Any] | None = None,
        source_acquisition_execution_receipt_verifier: Any = None,
        maximum_programs: int = 128,
        transfer_disjointness_evidence_verifier: Any = None,
        history_selection_record: Mapping[str, Any] | None = None,
        history_selection_inputs: Mapping[str, Any] | None = None,
        history_selection_verifiers: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Qualify one selected composition and append it as the next generation.

    The supplied source inventory may be a frozen subset of the archive, but
    every listed procedure and its acquisition ledger must match the verified
    archive exactly. Selection, search, and qualification are replayed before
    a new archive generation is returned. The caller is still responsible for
    independently persisting this immutable artifact and maintaining custody.
    New receipt-driven stages provide a verified feedback trace instead of a
    caller-entered count. The older count/ref pair remains for replaying
    existing archives and experiments.
    """
    trace_receipt = None
    execution_receipt = None
    if source_acquisition_feedback_trace_receipt is not None:
        if (source_acquisition_feedback_count is not None
                or source_acquisition_evidence_ref is not None
                or not callable(source_acquisition_feedback_trace_verifier)
                or not isinstance(source_acquisition_execution_receipt, Mapping)
                or not callable(
                    source_acquisition_execution_receipt_verifier)):
            raise ValueError(
                "cumulative_generation_feedback_trace_input_invalid")
        trace_receipt = verify_strategy_feedback_trace_receipt(
            receipt=source_acquisition_feedback_trace_receipt,
            evidence_verifier=source_acquisition_feedback_trace_verifier)
        if (trace_receipt["source_task_digest"] != target_task_digest
                or trace_receipt["procedure_archive_digest"]
                    != archive.get("archive_digest")):
            raise ValueError(
                "cumulative_generation_feedback_trace_binding_mismatch")
        execution_receipt = verify_strategy_execution_receipt(
            receipt=source_acquisition_execution_receipt,
            evidence_verifier=source_acquisition_execution_receipt_verifier)
        execution_identity_keys = (
            "record_id", "strategy_id", "strategy_revision_digest",
            "source_task_digest", "task_profile_digest",
            "procedure_archive_digest", "event_rows_digest")
        if any(trace_receipt[key] != execution_receipt[key]
                for key in execution_identity_keys):
            raise ValueError(
                "cumulative_generation_execution_trace_binding_mismatch")
        source_acquisition_feedback_count = trace_receipt[
            "feedback_label_count"]
        source_acquisition_evidence_ref = trace_receipt["evidence_ref"]
    elif (source_acquisition_feedback_trace_verifier is not None
            or source_acquisition_execution_receipt is not None
            or source_acquisition_execution_receipt_verifier is not None
            or type(source_acquisition_feedback_count) is not int
            or source_acquisition_feedback_count < 0
            or not isinstance(source_acquisition_evidence_ref, Mapping)):
        raise ValueError(
            "cumulative_generation_acquisition_cost_input_invalid")

    prior_check = verify_qualified_procedure_archive(
        archive=archive,
        qualification_evidence_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
    )
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or not candidates):
        raise ValueError("cumulative_generation_source_inventory_invalid")
    _verify_inventory_is_archived(archive=archive, candidates=candidates)

    if history_selection_record is None:
        if (history_selection_inputs is not None
                or history_selection_verifiers is not None):
            raise ValueError(
                "cumulative_generation_history_selection_input_invalid")
    else:
        verifier_keys = {
            "permission_inventory_verifier",
            "history_inventory_verifier",
            "outcome_evidence_verifier",
        }
        if (not isinstance(history_selection_record, Mapping)
                or not isinstance(selection_record, Mapping)
                or not isinstance(history_selection_inputs, Mapping)
                or not isinstance(history_selection_verifiers, Mapping)
                or set(history_selection_verifiers) != verifier_keys
                or any(not callable(history_selection_verifiers[key])
                    for key in verifier_keys)):
            raise ValueError(
                "cumulative_generation_history_selection_input_invalid")
        history_reverification = reverify_qualified_procedure_history_selection(
            selection_record=history_selection_record,
            **dict(history_selection_inputs),
            **dict(history_selection_verifiers),
        )
        selected_history_digest = history_selection_record.get(
            "selected_source_candidate_digest")
        selected_sources = selection_record.get("selected_sources")
        candidate_digests = [row["procedure"][
            "qualified_procedure_digest"] for row in candidates]
        if (history_selection_inputs.get("procedure_archive_digest")
                != archive.get("archive_digest")
                or selected_history_digest not in
                    history_selection_inputs.get(
                        "eligible_source_candidate_digests", ())
                or candidate_digests != [selected_history_digest]
                or not isinstance(selected_sources, list)
                or [row.get("qualified_procedure_digest")
                    for row in selected_sources] != [selected_history_digest]):
            raise ValueError(
                "cumulative_generation_history_source_binding_mismatch")

    procedure = qualify_selected_procedure_composition_search(
        search_record=search_record,
        selection_record=selection_record,
        candidates=candidates,
        support_examples=support_examples,
        source_qualification_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
        transfer_evidence_verifier=transfer_evidence_verifier,
        candidate_inventory_verifier=candidate_inventory_verifier,
        support_disjointness_evidence_ref=
            support_disjointness_evidence_ref,
        support_disjointness_verifier=support_disjointness_verifier,
        target_task_digest=target_task_digest,
        target_task_family_id=target_task_family_id,
        target_recurrence_context_id=target_recurrence_context_id,
        target_recurrence_context_status=target_recurrence_context_status,
        active_model_identity_digest=active_model_identity_digest,
        qualification_probe_inputs=qualification_probe_inputs,
        prior_exposed_probe_input_digests=
            prior_exposed_probe_input_digests,
        correct_count=correct_count,
        wrong_count=wrong_count,
        abstained_count=abstained_count,
        qualification_evidence_ref=qualification_evidence_ref,
        evidence_verifier=qualification_evidence_verifier,
        maximum_programs=maximum_programs,
        transfer_disjointness_evidence_verifier=(
            transfer_disjointness_evidence_verifier),
    )
    if (procedure.get("source_selection_digest")
            != selection_record.get("selection_digest")
            or not set(procedure.get("source_candidate_digests", ()))
                <= set(search_record["bounded_search_result"][
                    "unique_primitive_source_digests"])):
        raise ValueError("cumulative_generation_source_lineage_mismatch")
    if (history_selection_record is not None
            and history_selection_record["selected_source_candidate_digest"]
                not in search_record.get(
                    "selected_source_procedure_digests", ())):
        raise ValueError(
            "cumulative_generation_history_source_not_used")

    next_archive = append_qualified_procedure_archive(
        archive=archive,
        procedure=procedure,
        source_acquisition_feedback_count=source_acquisition_feedback_count,
        source_acquisition_evidence_ref=source_acquisition_evidence_ref,
        qualification_evidence_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
    )
    semantic = {
        "schema_version": ("sentientos.cumulative_procedure_generation:v14"
            if trace_receipt is not None else
            "sentientos.cumulative_procedure_generation:v12"
            if history_selection_record is not None else
            "sentientos.cumulative_procedure_generation:v10"),
        "archive_id": archive["archive_id"],
        "generation": len(next_archive["entries"]),
        "previous_archive_digest": archive["archive_digest"],
        "source_selection_digest": selection_record["selection_digest"],
        "composition_search_digest": search_record["search_digest"],
        "qualified_procedure_digest": procedure[
            "qualified_procedure_digest"],
        "resulting_archive_digest": next_archive["archive_digest"],
        "prior_archive_generation_count": prior_check["generation_count"],
        "cost_observations": {
            # Include the caller's selection/search, mandatory search replay,
            # archive receipt rechecks, and history replay when enabled.
            "evidence_receipt_rechecks": (
                selection_record.get("evidence_receipt_rechecks",
                    search_record["evidence_receipt_rechecks"] - 1)
                + 2 * search_record["evidence_receipt_rechecks"]
                + 6 * prior_check["generation_count"] + 3
                # Each trace and execution receipt is verified at creation
                # and replayed once by this generation transition.
                + (4 if trace_receipt is not None else 0)
                + (0 if history_selection_record is None else
                    history_selection_record.get(
                        "evidence_receipt_rechecks",
                        history_selection_record["history_records_scanned"] + 2)
                    + history_reverification[
                        "evidence_receipt_rechecks"])),
            "target_feedback_labels": source_acquisition_feedback_count,
            # The submitted search was run once by the caller and replayed
            # once here before qualification; count both physical passes.
            "pair_evaluations": 2 * search_record["pair_evaluations"],
            # Includes the caller's selection and search, the mandatory
            # search replay, and one archive-membership check of each row.
            "source_candidate_records_scanned": (
                selection_record.get("source_candidate_records_scanned",
                    3 * len(candidates))
                + 2 * search_record.get("source_candidate_records_scanned",
                    4 * len(candidates))
                + len(candidates)),
            "candidate_example_executions": search_record[
                "candidate_example_executions"] * 2,
            "primitive_rule_executions": search_record[
                "primitive_rule_executions"] * 2,
            "qualification_examples": len(qualification_probe_inputs),
        },
        "qualification_replayed": True,
        "source_inventory_restricted_to_prior_archive": True,
        "resident_writeback_performed": False,
        "execution_authority": False,
        "authority": False,
    }
    if history_selection_record is not None:
        semantic["history_selection_digest"] = history_selection_record[
            "selection_digest"]
        semantic["cost_observations"].update({
            # The caller's selection and both passes in the mandatory replay
            # are counted: replay first reselects, then the generic verifier
            # independently replays the history selector once more.
            "history_records_scanned": 3 * history_selection_record[
                "history_records_scanned"],
            "history_selection_work_units": (
                3 * history_selection_record["selection_work_units"] - 1),
            "history_permission_inventory_verifications": (
                history_selection_record[
                    "permission_inventory_verification_count"]
                + history_reverification[
                    "permission_inventory_verification_count"]),
        })
    if trace_receipt is not None:
        semantic["source_acquisition_feedback_trace_digest"] = trace_receipt[
            "record_digest"]
        semantic["source_acquisition_execution_receipt_digest"] = (
            execution_receipt["record_digest"])
        semantic["cost_observations"].update({
            "source_acquisition_elapsed_ns": execution_receipt["elapsed_ns"],
            "source_acquisition_peak_memory_bytes": execution_receipt[
                "peak_memory_bytes"],
        })
    return {
        "generation_record": {**semantic,
            "generation_digest": _digest(semantic)},
        "qualified_procedure": procedure,
        "archive": next_archive,
    }


def reverify_cumulative_procedure_generation(*,
        generation_record: Mapping[str, Any],
        generation_inputs: Mapping[str, Any]) -> dict[str, Any]:
    """Replay a generation from its supplied prior archive and receipts.

    This re-runs source selection, support search, qualification, and archive
    append verification through the same external evidence callbacks. The
    supplied cost observations are compared with those replayed artifacts.
    """
    parameters = inspect.signature(
        qualify_and_append_composition_generation).parameters
    required_inputs = {name for name, parameter in parameters.items()
        if parameter.default is inspect.Parameter.empty}
    if (not isinstance(generation_record, Mapping)
            or not isinstance(generation_inputs, Mapping)
            or not required_inputs.issubset(generation_inputs)
            or not set(generation_inputs).issubset(parameters)):
        raise ValueError("cumulative_generation_reverification_input_invalid")
    replayed = qualify_and_append_composition_generation(
        **dict(generation_inputs))
    if dict(generation_record) != replayed["generation_record"]:
        raise ValueError("cumulative_generation_record_replay_mismatch")
    return {
        "schema_version": "sentientos.cumulative_procedure_generation_verification:v1",
        "generation_digest": generation_record["generation_digest"],
        "selection_and_search_replayed": True,
        "qualification_receipt_reverified": True,
        "archive_lineage_reverified": True,
        "cost_observations_replayed": True,
        "resident_writeback_performed": False,
        "authority": False,
    }


def run_cumulative_procedure_generation_chain(*,
        initial_archive: Mapping[str, Any],
        generation_count: int,
        checkpoint_paths: Sequence[str | Path],
        prepare_generation: Any,
        archive_qualification_evidence_verifier: Any,
        archive_source_acquisition_evidence_verifier: Any) -> dict[str, Any]:
    """Execute a prepared generation chain with an immutable reload per stage.

    ``prepare_generation(index, prior_archive)`` supplies only the stage
    evidence and task data accepted by
    :func:`qualify_and_append_composition_generation`; the runner supplies the
    verified prior archive itself. Every result is persisted to a distinct
    immutable checkpoint, reloaded, and reverified before the next stage is
    prepared. The callback is responsible for using the frozen experiment
    protocol and custody gates. This function does not invoke a model or write
    resident memory.
    """
    if (type(generation_count) is not int or not 1 <= generation_count <= 100
            or not isinstance(checkpoint_paths, Sequence)
            or isinstance(checkpoint_paths, (str, bytes))
            or len(checkpoint_paths) != generation_count
            or not callable(prepare_generation)):
        raise ValueError("cumulative_generation_chain_input_invalid")
    paths: list[Path] = []
    normalized_paths: set[str] = set()
    for raw_path in checkpoint_paths:
        if not isinstance(raw_path, (str, Path)):
            raise ValueError("cumulative_generation_chain_checkpoint_invalid")
        path = Path(raw_path)
        normalized = str(path.resolve(strict=False))
        if normalized in normalized_paths:
            raise ValueError("cumulative_generation_chain_checkpoint_duplicate")
        normalized_paths.add(normalized)
        paths.append(path)

    verify_qualified_procedure_archive(
        archive=initial_archive,
        qualification_evidence_verifier=
            archive_qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            archive_source_acquisition_evidence_verifier,
    )
    parameters = inspect.signature(
        qualify_and_append_composition_generation).parameters
    stage_required = {name for name, parameter in parameters.items()
        if name != "archive" and parameter.default is inspect.Parameter.empty}
    stage_allowed = set(parameters) - {"archive"}
    archive = dict(initial_archive)
    initial_digest = archive["archive_digest"]
    stages: list[dict[str, Any]] = []
    for index, checkpoint_path in enumerate(paths, start=1):
        prior_digest = archive["archive_digest"]
        archive_view = json.loads(_canonical(archive).decode("utf-8"))
        stage_inputs = prepare_generation(index, archive_view)
        if (not isinstance(stage_inputs, Mapping)
                or "archive" in stage_inputs
                or not stage_required.issubset(stage_inputs)
                or not set(stage_inputs).issubset(stage_allowed)):
            raise ValueError("cumulative_generation_chain_stage_invalid")
        if (not _REQUIRED_STAGE_VERIFIER_KEYS.issubset(stage_inputs)
                or not set(stage_inputs).issubset(
                    set(stage_allowed) | _STAGE_VERIFIER_KEYS)
                or any(not callable(stage_inputs[name])
                    for name in _REQUIRED_STAGE_VERIFIER_KEYS
                    if name != "transfer_evidence_verifier")
                or (stage_inputs["transfer_evidence_verifier"] is not None
                    and not callable(stage_inputs[
                        "transfer_evidence_verifier"]))
                or (stage_inputs.get(
                    "transfer_disjointness_evidence_verifier") is not None
                    and not callable(stage_inputs[
                        "transfer_disjointness_evidence_verifier"]))
                or (stage_inputs.get(
                    "source_acquisition_feedback_trace_receipt") is not None
                    and not callable(stage_inputs.get(
                        "source_acquisition_feedback_trace_verifier")))
                or (stage_inputs.get(
                    "source_acquisition_feedback_trace_verifier") is not None
                    and not callable(stage_inputs[
                        "source_acquisition_feedback_trace_verifier"]))
                or (stage_inputs.get(
                    "source_acquisition_feedback_trace_receipt") is not None
                    and (not isinstance(stage_inputs.get(
                        "source_acquisition_execution_receipt"), Mapping)
                    or not callable(stage_inputs.get(
                        "source_acquisition_execution_receipt_verifier"))))
                or (stage_inputs.get(
                    "source_acquisition_execution_receipt_verifier") is not None
                    and not callable(stage_inputs[
                        "source_acquisition_execution_receipt_verifier"]))
                or (stage_inputs.get(
                    "source_acquisition_execution_receipt") is not None
                    and not isinstance(stage_inputs.get(
                        "source_acquisition_feedback_trace_receipt"), Mapping))):
            raise ValueError("cumulative_generation_chain_stage_verifiers_invalid")
        if stage_inputs.get("history_selection_record") is not None:
            history_verifiers = stage_inputs.get(
                "history_selection_verifiers")
            if (not isinstance(history_verifiers, Mapping)
                    or set(history_verifiers) != {
                        "permission_inventory_verifier",
                        "history_inventory_verifier",
                        "outcome_evidence_verifier"}
                    or any(not callable(value)
                        for value in history_verifiers.values())):
                raise ValueError(
                    "cumulative_generation_chain_stage_verifiers_invalid")
        stage_data = {key: value for key, value in stage_inputs.items()
            if key not in _STAGE_VERIFIER_KEYS}
        try:
            _canonical(stage_data)
        except (TypeError, ValueError) as error:
            raise ValueError(
                "cumulative_generation_chain_stage_not_serializable") from error
        transition = qualify_and_append_composition_generation(
            archive=archive, **dict(stage_inputs))
        intended_archive = transition["archive"]
        persisted = persist_qualified_procedure_archive(
            path=checkpoint_path,
            archive=intended_archive,
            qualification_evidence_verifier=
                archive_qualification_evidence_verifier,
            source_acquisition_evidence_verifier=
                archive_source_acquisition_evidence_verifier,
        )
        child_summary = _fresh_process_checkpoint_summary(checkpoint_path)
        if (not isinstance(child_summary, Mapping)
                or child_summary.get("archive_id")
                    != intended_archive["archive_id"]
                or child_summary.get("archive_digest")
                    != intended_archive["archive_digest"]
                or child_summary.get("calculated_archive_digest")
                    != intended_archive["archive_digest"]
                or child_summary.get("generation_count")
                    != len(intended_archive["entries"])):
            raise ValueError("cumulative_generation_chain_reload_mismatch")
        reloaded, archive_check = load_qualified_procedure_archive(
            path=checkpoint_path,
            qualification_evidence_verifier=
                archive_qualification_evidence_verifier,
            source_acquisition_evidence_verifier=
                archive_source_acquisition_evidence_verifier,
        )
        if reloaded["archive_digest"] != intended_archive["archive_digest"]:
            raise ValueError("cumulative_generation_chain_reload_mismatch")
        checkpoint_bytes = checkpoint_path.read_bytes()
        if checkpoint_bytes != _canonical(reloaded) + b"\n":
            raise ValueError("cumulative_generation_chain_reload_mismatch")
        checkpoint_sha256 = "sha256:" + hashlib.sha256(checkpoint_bytes).hexdigest()
        checkpoint_bytes_written = (0 if persisted["already_present"]
            else len(checkpoint_bytes))
        stage_semantic = {
            "generation": index,
            "prior_archive_digest": prior_digest,
            "generation_digest": transition["generation_record"][
                "generation_digest"],
            "generation_record": transition["generation_record"],
            "generation_inputs": stage_data,
            "generation_inputs_digest": _digest(stage_data),
            "resulting_archive_digest": reloaded["archive_digest"],
            "checkpoint_path_digest": _digest({
                "path": str(checkpoint_path.resolve(strict=False))}),
            "checkpoint_file_sha256": checkpoint_sha256,
            "checkpoint_bytes_written": checkpoint_bytes_written,
            # One deserialization is done in a fresh process and a second is
            # done by the current process before the next stage is prepared.
            "archive_bytes_restored": 2 * len(checkpoint_bytes),
            "checkpoint_reload_verified": True,
            "fresh_process_deserialization_verified": True,
            "external_receipts_reverified_after_restart": True,
            "persisted_already_present": persisted["already_present"],
            "generation_cost_observations": transition[
                "generation_record"]["cost_observations"],
            "archive_generation_count": archive_check["generation_count"],
        }
        stages.append({**stage_semantic,
            "stage_digest": _digest(stage_semantic)})
        archive = reloaded

    semantic = {
        "schema_version": "sentientos.cumulative_procedure_generation_chain:v10",
        "archive_id": archive["archive_id"],
        "initial_archive_digest": initial_digest,
        "generation_count": generation_count,
        "stages": stages,
        # The chain starts from an already-built archive. Bind its acquisition
        # feedback volume separately so target-generation totals do not omit
        # the seed procedures or mislabel their feedback as target feedback.
        "starting_archive_acquisition_feedback_labels": sum(
            entry["source_acquisition_feedback_count"]
            for entry in initial_archive["entries"]),
        "cumulative_cost_observations": _sum_generation_cost_observations(
            [stage["generation_cost_observations"] for stage in stages]),
        "final_archive_digest": archive["archive_digest"],
        "checkpoint_reload_verified_each_stage": True,
        "fresh_process_deserialization_verified_each_stage": True,
        "resident_writeback_performed": False,
        "execution_authority": False,
        "authority": False,
    }
    return {"chain_record": {**semantic,
            "chain_digest": _digest(semantic)},
        "archive": archive}


def reverify_cumulative_procedure_generation_chain(*,
        chain_record: Mapping[str, Any],
        initial_archive: Mapping[str, Any],
        checkpoint_paths: Sequence[str | Path],
        stage_verifier_resolver: Any,
        archive_qualification_evidence_verifier: Any,
        archive_source_acquisition_evidence_verifier: Any) -> dict[str, Any]:
    """Replay a persisted chain using stored stage data and receipt verifiers.

    The resolver only supplies verifier callbacks for existing evidence. Stage
    data is taken from the chain record; this function does not invoke the
    preparation callback or rerun source acquisition attempts.
    """
    expected_chain_keys = {
        "schema_version", "archive_id", "initial_archive_digest",
        "generation_count", "stages", "cumulative_cost_observations",
        "starting_archive_acquisition_feedback_labels",
        "final_archive_digest",
        "checkpoint_reload_verified_each_stage",
        "fresh_process_deserialization_verified_each_stage",
        "resident_writeback_performed", "execution_authority", "authority",
        "chain_digest",
    }
    if (not isinstance(chain_record, Mapping)
            or set(chain_record) != expected_chain_keys
            or chain_record.get("schema_version")
                != "sentientos.cumulative_procedure_generation_chain:v10"
            or type(chain_record.get("generation_count")) is not int
            or not 1 <= chain_record["generation_count"] <= 100
            or not isinstance(chain_record.get("stages"), list)
            or len(chain_record["stages"]) != chain_record["generation_count"]
            or not isinstance(checkpoint_paths, Sequence)
            or isinstance(checkpoint_paths, (str, bytes))
            or len(checkpoint_paths) != chain_record["generation_count"]
            or not callable(stage_verifier_resolver)
            or chain_record.get("checkpoint_reload_verified_each_stage") is not True
            or chain_record.get(
                "fresh_process_deserialization_verified_each_stage") is not True
            or chain_record.get("resident_writeback_performed") is not False
            or chain_record.get("execution_authority") is not False
            or chain_record.get("authority") is not False):
        raise ValueError("cumulative_generation_chain_record_invalid")
    semantic = {key: value for key, value in chain_record.items()
        if key != "chain_digest"}
    if chain_record.get("chain_digest") != _digest(semantic):
        raise ValueError("cumulative_generation_chain_digest_mismatch")
    if any(not isinstance(path, (str, Path)) for path in checkpoint_paths):
        raise ValueError("cumulative_generation_chain_checkpoint_invalid")
    paths = [Path(path) for path in checkpoint_paths]
    if len({str(path.resolve(strict=False)) for path in paths}) != len(paths):
        raise ValueError("cumulative_generation_chain_checkpoint_duplicate")

    verify_qualified_procedure_archive(
        archive=initial_archive,
        qualification_evidence_verifier=
            archive_qualification_evidence_verifier,
        source_acquisition_evidence_verifier=
            archive_source_acquisition_evidence_verifier,
    )
    if (chain_record["archive_id"] != initial_archive.get("archive_id")
            or chain_record["initial_archive_digest"]
                != initial_archive.get("archive_digest")
            or chain_record["starting_archive_acquisition_feedback_labels"]
                != sum(entry["source_acquisition_feedback_count"]
                    for entry in initial_archive["entries"])):
        raise ValueError("cumulative_generation_chain_initial_archive_mismatch")

    parameters = inspect.signature(
        qualify_and_append_composition_generation).parameters
    required_data = {name for name, parameter in parameters.items()
        if name != "archive" and name not in _STAGE_VERIFIER_KEYS
        and parameter.default is inspect.Parameter.empty}
    allowed_data = set(parameters) - {"archive"} - _STAGE_VERIFIER_KEYS
    archive = dict(initial_archive)
    prior_digest = archive["archive_digest"]
    replayed_cost_observations: list[Mapping[str, Any]] = []
    for index, (stage, checkpoint_path) in enumerate(
            zip(chain_record["stages"], paths), start=1):
        stage_keys = {
            "generation", "prior_archive_digest", "generation_digest",
            "generation_record", "generation_inputs",
            "generation_inputs_digest", "resulting_archive_digest",
            "checkpoint_path_digest", "checkpoint_file_sha256",
            "checkpoint_bytes_written", "archive_bytes_restored",
            "checkpoint_reload_verified",
            "fresh_process_deserialization_verified",
            "external_receipts_reverified_after_restart",
            "persisted_already_present", "generation_cost_observations",
            "archive_generation_count", "stage_digest",
        }
        if (not isinstance(stage, Mapping) or set(stage) != stage_keys
                or stage.get("generation") != index
                or stage.get("prior_archive_digest") != prior_digest
                or stage.get("checkpoint_reload_verified") is not True
                or stage.get("fresh_process_deserialization_verified") is not True
                or stage.get("external_receipts_reverified_after_restart")
                    is not True
                or type(stage.get("persisted_already_present")) is not bool
                or type(stage.get("checkpoint_bytes_written")) is not int
                or type(stage.get("archive_bytes_restored")) is not int
                or stage["checkpoint_bytes_written"] < 0
                or stage["archive_bytes_restored"] < 0
                or not isinstance(stage.get("generation_inputs"), Mapping)
                or not isinstance(stage.get("generation_record"), Mapping)):
            raise ValueError("cumulative_generation_chain_stage_invalid")
        stage_semantic = {key: value for key, value in stage.items()
            if key != "stage_digest"}
        if stage.get("stage_digest") != _digest(stage_semantic):
            raise ValueError("cumulative_generation_chain_stage_digest_mismatch")
        if (not required_data.issubset(stage["generation_inputs"])
                or not set(stage["generation_inputs"]).issubset(allowed_data)
                or _digest(dict(stage["generation_inputs"]))
                    != stage["generation_inputs_digest"]
                or stage.get("checkpoint_path_digest") != _digest({
                    "path": str(checkpoint_path.resolve(strict=False))})):
            raise ValueError("cumulative_generation_chain_stage_input_mismatch")
        verifiers = stage_verifier_resolver(index,
            dict(stage["generation_inputs"]))
        if (not isinstance(verifiers, Mapping)
                or not _REQUIRED_STAGE_VERIFIER_KEYS.issubset(verifiers)
                or not set(verifiers).issubset(_STAGE_VERIFIER_KEYS)
                or any(not callable(verifiers[name])
                    for name in _REQUIRED_STAGE_VERIFIER_KEYS
                    if name != "transfer_evidence_verifier")
                or (verifiers["transfer_evidence_verifier"] is not None
                    and not callable(verifiers[
                        "transfer_evidence_verifier"]))
                or (verifiers.get(
                    "transfer_disjointness_evidence_verifier") is not None
                    and not callable(verifiers[
                        "transfer_disjointness_evidence_verifier"]))
                or (stage["generation_inputs"].get(
                    "source_acquisition_feedback_trace_receipt") is not None
                    and not callable(verifiers.get(
                        "source_acquisition_feedback_trace_verifier")))
                or (verifiers.get(
                    "source_acquisition_feedback_trace_verifier") is not None
                    and not callable(verifiers[
                        "source_acquisition_feedback_trace_verifier"]))
                or (stage["generation_inputs"].get(
                    "source_acquisition_feedback_trace_receipt") is not None
                    and (not isinstance(stage["generation_inputs"].get(
                        "source_acquisition_execution_receipt"), Mapping)
                    or not callable(verifiers.get(
                        "source_acquisition_execution_receipt_verifier"))))
                or (verifiers.get(
                    "source_acquisition_execution_receipt_verifier") is not None
                    and not callable(verifiers[
                        "source_acquisition_execution_receipt_verifier"]))
                or (stage["generation_inputs"].get(
                    "source_acquisition_execution_receipt") is not None
                    and not isinstance(stage["generation_inputs"].get(
                        "source_acquisition_feedback_trace_receipt"), Mapping))):
            raise ValueError("cumulative_generation_chain_stage_verifiers_invalid")
        transition = qualify_and_append_composition_generation(
            archive=archive,
            **dict(stage["generation_inputs"]),
            **dict(verifiers),
        )
        if (dict(stage["generation_record"])
                != transition["generation_record"]
                or stage["generation_digest"]
                    != transition["generation_record"]["generation_digest"]
                or dict(stage["generation_cost_observations"])
                    != transition["generation_record"]["cost_observations"]
                or stage["resulting_archive_digest"]
                    != transition["archive"]["archive_digest"]):
            raise ValueError("cumulative_generation_chain_generation_replay_mismatch")
        replayed_cost_observations.append(
            transition["generation_record"]["cost_observations"])

        child_summary = _fresh_process_checkpoint_summary(checkpoint_path)
        if (child_summary.get("archive_id") != chain_record["archive_id"]
                or child_summary.get("archive_digest")
                    != stage["resulting_archive_digest"]
                or child_summary.get("calculated_archive_digest")
                    != stage["resulting_archive_digest"]):
            raise ValueError("cumulative_generation_chain_reload_mismatch")
        reloaded, archive_check = load_qualified_procedure_archive(
            path=checkpoint_path,
            qualification_evidence_verifier=
                archive_qualification_evidence_verifier,
            source_acquisition_evidence_verifier=
                archive_source_acquisition_evidence_verifier,
        )
        checkpoint_bytes = checkpoint_path.read_bytes()
        if (checkpoint_bytes != _canonical(reloaded) + b"\n"
                or "sha256:" + hashlib.sha256(checkpoint_bytes).hexdigest()
                    != stage["checkpoint_file_sha256"]
                or stage.get("checkpoint_bytes_written") != (
                    0 if stage["persisted_already_present"]
                    else len(checkpoint_bytes))
                or stage.get("archive_bytes_restored")
                    != 2 * len(checkpoint_bytes)
                or reloaded["archive_digest"]
                    != stage["resulting_archive_digest"]
                or archive_check["generation_count"]
                    != stage["archive_generation_count"]):
            raise ValueError("cumulative_generation_chain_reload_mismatch")
        prior_digest = reloaded["archive_digest"]
        archive = reloaded

    if archive["archive_digest"] != chain_record["final_archive_digest"]:
        raise ValueError("cumulative_generation_chain_final_archive_mismatch")
    cumulative_cost_observations = _sum_generation_cost_observations(
        replayed_cost_observations)
    if (chain_record["cumulative_cost_observations"]
            != cumulative_cost_observations):
        raise ValueError("cumulative_generation_chain_cost_total_mismatch")
    return {
        "schema_version":
            "sentientos.cumulative_procedure_generation_chain_verification:v1",
        "chain_digest": chain_record["chain_digest"],
        "generations_replayed": chain_record["generation_count"],
        "fresh_process_checkpoints_reverified": True,
        "external_receipts_reverified": True,
        "cost_observations_replayed": True,
        "source_attempts_rerun": False,
        "resident_writeback_performed": False,
        "authority": False,
    }
