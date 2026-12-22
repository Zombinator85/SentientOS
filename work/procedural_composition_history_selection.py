"""Select a support-fit composition lineage using the existing history selector.

This adapter keeps the existing acquisition-history objective and evidence
verifiers. History ranks executable semantics only; the returned candidate is
still an exact lineage from the current, context-bound composition search.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.experimental_candidate_equivalence import (
    normalize_candidate_program,
)
from sentientos.experimental_procedural_skill_archive import (
    filter_experimental_procedure_composition_candidates,
    search_experimental_procedure_compositions,
    verify_experimental_procedure_composition_search,
)
from work.acquisition_strategy_history_ablation import (
    select_experiment_acquisition_strategy,
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _semantic_key(candidate: Mapping[str, Any]) -> str:
    return normalize_candidate_program(candidate["program"],
        normalization_version=2)["normalized_program_digest"]


def _strategy_id(semantic_digest: str) -> str:
    if (not isinstance(semantic_digest, str)
            or not semantic_digest.startswith("sha256:")
            or len(semantic_digest) != 71):
        raise ValueError("composition_history_semantic_digest_invalid")
    return "semantic_" + semantic_digest.removeprefix("sha256:")


def _candidate_inventory(candidates: Sequence[Mapping[str, Any]]
        ) -> tuple[dict[str, list[Mapping[str, Any]]], str]:
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    seen = set()
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            raise ValueError("composition_history_candidate_invalid")
        candidate_digest = candidate.get("candidate_digest")
        if not isinstance(candidate_digest, str) or len(candidate_digest) != 71:
            raise ValueError("composition_history_candidate_digest_invalid")
        if candidate_digest in seen:
            raise ValueError("composition_history_duplicate_lineage")
        seen.add(candidate_digest)
        grouped.setdefault(_semantic_key(candidate), []).append(candidate)
    if not grouped:
        raise ValueError("composition_history_support_fit_empty")
    normalized = {semantic: sorted(rows,
        key=lambda row: row["candidate_digest"])
        for semantic, rows in sorted(grouped.items())}
    inventory = [{"semantic_digest": semantic,
        "lineage_candidate_digests": [row["candidate_digest"]
            for row in rows]} for semantic, rows in normalized.items()]
    return normalized, _digest(inventory)


def select_procedural_composition_by_history(*, archive: Mapping[str, Any],
        search_receipt: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        input_type: str, output_type: str,
        context_transfer_protocols: Sequence[Mapping[str, Any]],
        max_pair_evaluations: int,
        allow_same_context_pairs: bool,
        preserve_components: bool,
        target_recurrence_context_id: str,
        support_examples: Sequence[Mapping[str, Any]],
        task_profile_digest: str,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        default_candidate_digest: str | None = None,
        minimum_observations_per_strategy: int = 2) -> dict[str, Any]:
    """Choose a support-fit semantic strategy and retain its exact lineage.

    Selection does not qualify the returned candidate. Qualification still
    requires the separate exact-context validation and independent score gate.
    """
    if not isinstance(archive, Mapping):
        raise ValueError("composition_history_archive_invalid")
    verified_search = verify_experimental_procedure_composition_search(
        receipt=search_receipt, archive=archive, candidates=candidates,
        input_type=input_type, output_type=output_type,
        context_transfer_protocols=context_transfer_protocols,
        max_pair_evaluations=max_pair_evaluations,
        allow_same_context_pairs=allow_same_context_pairs,
        preserve_components=preserve_components)
    support_fit, filter_receipt = (
        filter_experimental_procedure_composition_candidates(
            search_receipt=search_receipt, candidates=candidates,
            target_recurrence_context_id=target_recurrence_context_id,
            labeled_examples=support_examples,
            reuse_proven_equivalent_programs=True,
            equivalence_normalization_version=2))
    if not support_fit:
        raise ValueError("composition_history_support_fit_empty")
    grouped, inventory_digest = _candidate_inventory(support_fit)
    lineage_to_semantic = {row["candidate_digest"]: semantic
        for semantic, rows in grouped.items() for row in rows}
    if default_candidate_digest is None:
        default_candidate_digest = min(lineage_to_semantic)
    if default_candidate_digest not in lineage_to_semantic:
        raise ValueError("composition_history_default_lineage_out_of_inventory")
    revisions = {_strategy_id(semantic): semantic for semantic in grouped}
    default_semantic = lineage_to_semantic[default_candidate_digest]
    default_strategy_id = _strategy_id(default_semantic)
    selected_strategy = select_experiment_acquisition_strategy(
        strategy_revision_digests=revisions,
        default_strategy_id=default_strategy_id,
        task_profile_digest=task_profile_digest,
        procedure_archive_digest=archive["archive_digest"],
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        minimum_observations_per_strategy=minimum_observations_per_strategy)
    selected_semantic = selected_strategy["selected_strategy_id"][
        len("semantic_"):]
    selected_semantic = "sha256:" + selected_semantic
    selected_candidate = grouped[selected_semantic][0]
    semantic = {"schema_version":
            "sentientos.procedural_composition_history_selection:v1",
        "search_digest": verified_search["search_digest"],
        "filter_digest": filter_receipt["filter_digest"],
        "target_recurrence_context_id": target_recurrence_context_id,
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": archive["archive_digest"],
        "support_fit_semantic_inventory_digest": inventory_digest,
        "eligible_semantic_strategy_ids": sorted(revisions),
        "eligible_lineage_candidate_digests": sorted(lineage_to_semantic),
        "semantic_to_lineage_candidate_digests": {
            key: [row["candidate_digest"] for row in rows]
            for key, rows in grouped.items()},
        "default_candidate_digest": default_candidate_digest,
        "default_semantic_digest": default_semantic,
        "selected_strategy_record": selected_strategy,
        "selected_semantic_digest": selected_semantic,
        "selected_candidate_id": selected_candidate["candidate_id"],
        "selected_candidate_digest": selected_candidate["candidate_digest"],
        "selected_program": selected_candidate["program"],
        "selected_source_skill_digests": selected_candidate[
            "source_skill_digests"],
        "history_records_scanned": selected_strategy[
            "history_records_scanned"],
        "selection_work_units": selected_strategy["selection_work_units"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "persistent_write_performed": False,
        "authority": False}
    return {**semantic, "selection_digest": _digest(semantic)}


def reverify_procedural_composition_history_selection(*,
        selection_record: Mapping[str, Any], **selection_inputs: Any) -> dict[str, Any]:
    """Replay history choice against the same search, support, and receipts."""
    expected = select_procedural_composition_by_history(**selection_inputs)
    if (not isinstance(selection_record, Mapping)
            or dict(selection_record) != expected):
        raise ValueError("composition_history_selection_replay_mismatch")
    return {"schema_version":
        "sentientos.procedural_composition_history_verification:v1",
        "selection_digest": expected["selection_digest"],
        "search_reverified": True, "support_filter_reverified": True,
        "outcome_evidence_reverified": True,
        "history_inventory_reverified": True,
        "lineage_preserved": True, "authority": False}
