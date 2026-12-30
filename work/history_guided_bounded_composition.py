"""Use complete scored history to bound composition search before enumeration.

The pair inventory is frozen from one verified source archive. When every
eligible ordered source pair has enough receipt-verified outcomes, prior
qualification rates may select a single pair and search only its two source
procedures. Without complete history, the same function falls back to the
ordinary exhaustive bounded search. Returned compositions remain provisional;
support fit, qualification, and held-out scoring are separate gates.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
    search_experimental_procedure_compositions,
    verify_experimental_procedure_archive,
)
from sentientos.experimental_procedural_skill import (
    execute_experimental_candidate,
)
from work.acquisition_strategy_history_ablation import (
    select_experiment_acquisition_strategy,
    verify_acquisition_strategy_outcome_record,
)


_SCHEMA = "sentientos.history_guided_bounded_composition_inventory:v1"
_RESULT_SCHEMA = "sentientos.history_guided_bounded_composition_search:v1"
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _strategy_identity(*, archive_digest: str, input_type: str,
        output_type: str, first: Mapping[str, Any],
        second: Mapping[str, Any], allowed_task_family_ids: list[str] | None,
        allow_same_context_pairs: bool, preserve_components: bool) -> dict[str, Any]:
    return {
        "archive_digest": archive_digest,
        "input_type": input_type,
        "output_type": output_type,
        "first_skill_digest": first["skill_digest"],
        "second_skill_digest": second["skill_digest"],
        "allowed_task_family_ids": allowed_task_family_ids,
        "allow_same_context_pairs": allow_same_context_pairs,
        "preserve_components": preserve_components,
    }


def build_composition_pair_strategy_inventory(*, archive: Mapping[str, Any],
        task_profile_digest: str, input_type: str, output_type: str,
        allowed_task_family_ids: Sequence[str] | None = None,
        context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
        allow_same_context_pairs: bool = True,
        preserve_components: bool = False) -> dict[str, Any]:
    """Freeze identities and revisions for all searchable ordered source pairs."""
    checked = verify_experimental_procedure_archive(archive)
    if (not isinstance(task_profile_digest, str)
            or _SHA256.fullmatch(task_profile_digest) is None
            or input_type not in {"integer", "text", "sequence_text"}
            or output_type not in {"integer", "text", "sequence_text",
                "boolean"}
            or type(allow_same_context_pairs) is not bool
            or type(preserve_components) is not bool
            or not isinstance(context_transfer_protocols, Sequence)
            or isinstance(context_transfer_protocols, (str, bytes))):
        raise ValueError("composition_pair_inventory_input_invalid")

    families = None
    if allowed_task_family_ids is not None:
        if (not isinstance(allowed_task_family_ids, Sequence)
                or isinstance(allowed_task_family_ids, (str, bytes))
                or any(not isinstance(item, str) or not item
                    for item in allowed_task_family_ids)):
            raise ValueError("composition_pair_inventory_family_filter_invalid")
        families = sorted(set(allowed_task_family_ids))

    allowed_context_pairs: set[tuple[str, str]] = set()
    for protocol in context_transfer_protocols:
        if not isinstance(protocol, Mapping):
            raise ValueError("composition_pair_inventory_protocol_invalid")
        pair = protocol.get("allowed_source_context_pair")
        if (not isinstance(pair, list) or len(pair) != 2
                or any(not isinstance(item, str) for item in pair)
                or pair[0] == pair[1]):
            raise ValueError("composition_pair_inventory_protocol_pair_invalid")
        allowed_context_pairs.add(tuple(sorted(pair)))

    procedures = checked["procedures"]
    first_skills = [skill for skill in procedures
        if skill["input_type"] == input_type and (families is None
            or skill["task_family_id"] in families)]
    second_skills = [skill for skill in procedures
        if skill["output_type"] == output_type and (families is None
            or skill["task_family_id"] in families)]
    pair_rows = []
    revisions: dict[str, str] = {}
    for first in first_skills:
        for second in second_skills:
            if first["output_type"] != second["input_type"]:
                continue
            if first["recurrence_context_id"] == second["recurrence_context_id"]:
                if not allow_same_context_pairs:
                    continue
            elif tuple(sorted((first["recurrence_context_id"],
                    second["recurrence_context_id"]))) not in allowed_context_pairs:
                continue
            identity = _strategy_identity(archive_digest=checked[
                "archive_digest"], input_type=input_type,
                output_type=output_type, first=first, second=second,
                allowed_task_family_ids=families,
                allow_same_context_pairs=allow_same_context_pairs,
                preserve_components=preserve_components)
            revision_digest = _digest(identity)
            strategy_id = "pair_" + revision_digest.removeprefix("sha256:")
            revisions[strategy_id] = revision_digest
            pair_rows.append({"strategy_id": strategy_id,
                "strategy_revision_digest": revision_digest,
                "first_skill_id": first["skill_id"],
                "first_skill_digest": first["skill_digest"],
                "second_skill_id": second["skill_id"],
                "second_skill_digest": second["skill_digest"]})
    pair_rows.sort(key=lambda row: row["strategy_id"])
    if not pair_rows:
        raise ValueError("composition_pair_inventory_empty")
    semantic = {"schema_version": _SCHEMA,
        "archive_digest": checked["archive_digest"],
        "task_profile_digest": task_profile_digest,
        "input_type": input_type, "output_type": output_type,
        "allowed_task_family_ids": families,
        "context_protocol_digests": sorted(protocol.get(
            "protocol_digest", "") for protocol in context_transfer_protocols),
        "allow_same_context_pairs": allow_same_context_pairs,
        "preserve_components": preserve_components,
        "pair_strategy_count": len(pair_rows),
        "pair_strategies": pair_rows,
        "strategy_revision_digests": revisions,
        "inventory_work_units": len(first_skills) * len(second_skills)}
    return {**semantic, "inventory_digest": _digest(semantic)}


def search_compositions_with_strategy_history(*, archive: Mapping[str, Any],
        pair_inventory: Mapping[str, Any],
        context_transfer_protocols: Sequence[Mapping[str, Any]],
        max_pair_evaluations: int,
        history_records: Sequence[Mapping[str, Any]],
        history_inventory_evidence_ref: Mapping[str, Any],
        history_inventory_verifier: Any,
        outcome_evidence_verifier: Any,
        history_task_profile_digests: Sequence[str] | None = None,
        allow_same_profile_history: bool = False,
        default_strategy_id: str | None = None,
        minimum_observations_per_strategy: int = 2,
        event_observer: Any = None) -> dict[str, Any]:
    """Select a pair only from complete history; otherwise search exhaustively.

    Pair inventory creation is experiment setup and must be counted in both
    arms. On a history-guided pass, the archive projection contains exactly the
    selected pair's source records; the ordinary search receipt then binds the
    reduced archive. A support and qualification gate must still follow.
    An optional observer is passed to the underlying bounded search so an
    external runner can record each actual ordered-pair evaluation.
    """
    checked_archive = verify_experimental_procedure_archive(archive)
    if (not isinstance(pair_inventory, Mapping)
            or pair_inventory.get("schema_version") != _SCHEMA
            or pair_inventory.get("archive_digest")
                != checked_archive["archive_digest"]
            or pair_inventory.get("inventory_digest") != _digest({
                key: value for key, value in pair_inventory.items()
                if key != "inventory_digest"})
            or type(max_pair_evaluations) is not int
            or max_pair_evaluations < 1
            or not isinstance(context_transfer_protocols, Sequence)
            or isinstance(context_transfer_protocols, (str, bytes))):
        raise ValueError("composition_pair_history_search_input_invalid")
    task_profile_digest = pair_inventory.get("task_profile_digest")
    input_type = pair_inventory.get("input_type")
    output_type = pair_inventory.get("output_type")
    allowed_families = pair_inventory.get("allowed_task_family_ids")
    allow_same_context_pairs = pair_inventory.get(
        "allow_same_context_pairs")
    preserve_components = pair_inventory.get("preserve_components")
    if (not isinstance(task_profile_digest, str)
            or not isinstance(input_type, str)
            or not isinstance(output_type, str)
            or (allowed_families is not None
                and (not isinstance(allowed_families, list)
                    or any(not isinstance(item, str)
                        for item in allowed_families)))
            or type(allow_same_context_pairs) is not bool
            or type(preserve_components) is not bool):
        raise ValueError("composition_pair_history_inventory_invalid")
    rebuilt_inventory = build_composition_pair_strategy_inventory(
        archive=checked_archive,
        task_profile_digest=task_profile_digest,
        input_type=input_type,
        output_type=output_type,
        allowed_task_family_ids=allowed_families,
        context_transfer_protocols=context_transfer_protocols,
        allow_same_context_pairs=allow_same_context_pairs,
        preserve_components=preserve_components)
    if dict(pair_inventory) != rebuilt_inventory:
        raise ValueError("composition_pair_history_inventory_replay_mismatch")
    strategies = pair_inventory.get("pair_strategies")
    revisions = pair_inventory.get("strategy_revision_digests")
    if (not isinstance(strategies, list) or not strategies
            or not isinstance(revisions, Mapping)
            or len(strategies) != pair_inventory.get("pair_strategy_count")
            or set(revisions) != {row.get("strategy_id") for row in strategies}):
        raise ValueError("composition_pair_history_inventory_invalid")

    if default_strategy_id is None:
        default_strategy_id = min(revisions)
    if default_strategy_id not in revisions:
        raise ValueError("composition_pair_history_default_invalid")
    selected = select_experiment_acquisition_strategy(
        strategy_revision_digests=revisions,
        default_strategy_id=default_strategy_id,
        task_profile_digest=pair_inventory["task_profile_digest"],
        procedure_archive_digest=checked_archive["archive_digest"],
        history_records=history_records,
        history_inventory_evidence_ref=history_inventory_evidence_ref,
        history_inventory_verifier=history_inventory_verifier,
        outcome_evidence_verifier=outcome_evidence_verifier,
        history_task_profile_digests=history_task_profile_digests,
        allow_same_profile_history=allow_same_profile_history,
        minimum_observations_per_strategy=minimum_observations_per_strategy,
        event_observer=event_observer)

    estimates = selected["strategy_estimates"]
    estimate_ids = {row["strategy_id"] for row in estimates}
    history_complete = (len(estimate_ids) == len(revisions)
        and estimate_ids == set(revisions))
    selected_strategy_id = (selected["selected_strategy_id"]
        if history_complete else None)
    search_archive = dict(checked_archive)
    selected_pair = None
    search_mode = "exhaustive_without_complete_history"
    if selected_strategy_id is not None:
        selected_pair = next(row for row in strategies
            if row["strategy_id"] == selected_strategy_id)
        selected_ids = {selected_pair["first_skill_id"],
            selected_pair["second_skill_id"]}
        procedures = [row for row in checked_archive["procedures"]
            if row["skill_id"] in selected_ids]
        if len(procedures) != len(selected_ids):
            raise ValueError("composition_pair_history_source_missing")
        search_archive = build_experimental_procedure_archive(
            archive_id="history-pair-" + selected_strategy_id.removeprefix(
                "pair_")[:32],
            procedures=procedures,
            source_protocol_digest=checked_archive["source_protocol_digest"],
            source_artifact_digests=checked_archive[
                "source_artifact_digests"],
            version=checked_archive["version"])
        search_mode = "history_guided_pair"

    candidates, search_receipt = search_experimental_procedure_compositions(
        archive=search_archive,
        input_type=pair_inventory["input_type"],
        output_type=pair_inventory["output_type"],
        allowed_task_family_ids=pair_inventory["allowed_task_family_ids"],
        context_transfer_protocols=context_transfer_protocols,
        max_pair_evaluations=max_pair_evaluations,
        allow_same_context_pairs=pair_inventory["allow_same_context_pairs"],
        preserve_components=pair_inventory["preserve_components"],
        event_observer=event_observer)
    selected_candidates = candidates
    if selected_pair is not None:
        expected_sources = [selected_pair["first_skill_digest"],
            selected_pair["second_skill_digest"]]
        selected_candidates = [candidate for candidate in candidates
            if candidate.get("source_skill_digests") == expected_sources]
        if len(selected_candidates) != 1:
            raise ValueError("composition_pair_history_selected_candidate_missing")

    semantic = {"schema_version": _RESULT_SCHEMA,
        "archive_digest": checked_archive["archive_digest"],
        "pair_inventory_digest": pair_inventory["inventory_digest"],
        "search_mode": search_mode,
        "history_complete_for_pair_inventory": history_complete,
        "history_selection_record": selected,
        "selected_strategy_id": selected_strategy_id,
        "selected_pair": selected_pair,
        "search_archive_digest": search_archive["archive_digest"],
        "search_receipt": search_receipt,
        "candidate_digests": [candidate["candidate_digest"]
            for candidate in candidates],
        "selected_candidate_digests": [candidate["candidate_digest"]
            for candidate in selected_candidates],
        "ordered_pair_evaluations": search_receipt[
            "ordered_pair_evaluations"],
        "history_records_scanned": selected["history_records_scanned"],
        "selection_work_units": selected["selection_work_units"],
        "inventory_work_units": pair_inventory["inventory_work_units"],
        "heldout_answers_accessed": False,
        "candidate_qualification_performed": False,
        "persistent_write_performed": False,
        "authority": False}
    return {**semantic,
        "search_plan_digest": _digest(semantic),
        "candidates": candidates,
        "selected_candidates": selected_candidates}


def reverify_history_guided_composition_search(*,
        search_plan: Mapping[str, Any], **search_inputs: Any) -> dict[str, Any]:
    """Replay pair selection and bounded search against the frozen inputs."""
    expected = search_compositions_with_strategy_history(**search_inputs)
    if not isinstance(search_plan, Mapping) or dict(search_plan) != expected:
        raise ValueError("composition_pair_history_search_replay_mismatch")
    return {"schema_version":
        "sentientos.history_guided_bounded_composition_verification:v1",
        "search_plan_digest": expected["search_plan_digest"],
        "history_selection_reverified": True,
        "bounded_composition_search_replayed": True,
        "candidate_lineage_preserved": True,
        "heldout_answers_accessed": False,
        "authority": False}


_SUPPORT_FALLBACK_SCHEMA = (
    "sentientos.history_guided_composition_support_fallback:v1")


def search_compositions_with_support_fit_fallback(*,
        support_examples: Sequence[Mapping[str, Any]],
        max_total_pair_evaluations: int,
        **search_inputs: Any) -> dict[str, Any]:
    """Fall back to the full pair inventory when a history-selected pair misses support.

    The selected pair receives one support-fit probe. If it fails, the same
    frozen archive and inventory are searched exhaustively under the same
    per-search pair budget. This does not qualify candidates or inspect held-out
    answers; those remain separate gates. Search and probe costs are exposed
    separately so callers can charge the fallback rather than treating it as
    free.
    """
    if (not isinstance(support_examples, Sequence)
            or isinstance(support_examples, (str, bytes))
            or not support_examples
            or any(not isinstance(row, Mapping)
                or "input" not in row or "observed_output" not in row
                for row in support_examples)):
        raise ValueError("composition_pair_support_examples_invalid")
    per_search_budget = search_inputs.get("max_pair_evaluations")
    if (type(max_total_pair_evaluations) is not int
            or max_total_pair_evaluations < 1
            or type(per_search_budget) is not int
            or per_search_budget < 1
            or max_total_pair_evaluations < 2 * per_search_budget):
        raise ValueError("composition_pair_support_fallback_budget_invalid")

    primary = search_compositions_with_strategy_history(**search_inputs)
    archive = verify_experimental_procedure_archive(search_inputs["archive"])
    inventory = search_inputs["pair_inventory"]
    fallback_triggered = False
    fallback_receipt = None
    support_probe = None
    final_candidates = primary["selected_candidates"]
    search_mode = primary["search_mode"]

    if primary["search_mode"] == "history_guided_pair":
        if len(final_candidates) != 1:
            raise ValueError("composition_pair_support_probe_candidate_invalid")
        candidate = final_candidates[0]
        predictions = [execute_experimental_candidate(candidate, row["input"])
            for row in support_examples]
        support_fit = predictions == [row["observed_output"]
            for row in support_examples]
        support_probe = {"candidate_digest": candidate["candidate_digest"],
            "support_fit": support_fit,
            "support_example_evaluations": len(support_examples)}
        if not support_fit:
            remaining_budget = (max_total_pair_evaluations
                - primary["ordered_pair_evaluations"])
            if remaining_budget < per_search_budget:
                raise ValueError("composition_pair_support_fallback_budget_exhausted")
            fallback_triggered = True
            fallback_candidates, fallback_receipt = (
                search_experimental_procedure_compositions(
                    archive=archive,
                    input_type=inventory["input_type"],
                    output_type=inventory["output_type"],
                    allowed_task_family_ids=inventory[
                        "allowed_task_family_ids"],
                    context_transfer_protocols=(
                        search_inputs["context_transfer_protocols"]),
                    max_pair_evaluations=search_inputs[
                        "max_pair_evaluations"],
                    allow_same_context_pairs=inventory[
                        "allow_same_context_pairs"],
                    preserve_components=inventory["preserve_components"],
                    event_observer=search_inputs.get("event_observer")))
            if not fallback_candidates:
                raise ValueError("composition_pair_support_fallback_empty")
            eligible_source_pairs = {
                (row["first_skill_digest"], row["second_skill_digest"])
                for row in inventory["pair_strategies"]}
            if any(tuple(candidate.get("source_skill_digests", ()))
                    not in eligible_source_pairs
                    for candidate in fallback_candidates):
                raise ValueError("composition_pair_support_fallback_lineage_invalid")
            final_candidates = fallback_candidates
            search_mode = "history_guided_pair_with_exhaustive_fallback"

    fallback_pair_evaluations = (fallback_receipt[
        "ordered_pair_evaluations"] if fallback_receipt is not None else 0)
    semantic = {"schema_version": _SUPPORT_FALLBACK_SCHEMA,
        "archive_digest": archive["archive_digest"],
        "pair_inventory_digest": inventory["inventory_digest"],
        "primary_search_plan_digest": primary["search_plan_digest"],
        "search_mode": search_mode,
        "fallback_triggered": fallback_triggered,
        "fallback_reason": ("selected_pair_support_mismatch"
            if fallback_triggered else None),
        "max_total_pair_evaluations": max_total_pair_evaluations,
        "support_examples_digest": _digest(list(support_examples)),
        "support_probe": support_probe,
        "primary_search_receipt": primary["search_receipt"],
        "fallback_search_receipt": fallback_receipt,
        "candidate_digests": [row["candidate_digest"]
            for row in final_candidates],
        "ordered_pair_evaluations": primary["ordered_pair_evaluations"]
            + fallback_pair_evaluations,
        "primary_ordered_pair_evaluations": primary[
            "ordered_pair_evaluations"],
        "fallback_ordered_pair_evaluations": fallback_pair_evaluations,
        "history_records_scanned": primary["history_records_scanned"],
        "selection_work_units": primary["selection_work_units"],
        "inventory_work_units": primary["inventory_work_units"],
        "heldout_answers_accessed": False,
        "candidate_qualification_performed": False,
        "authority": False}
    return {**semantic, "search_plan_digest": _digest(semantic),
        "candidates": final_candidates,
        "selected_candidates": final_candidates}


def reverify_compositions_with_support_fit_fallback(*,
        search_plan: Mapping[str, Any], **search_inputs: Any) -> dict[str, Any]:
    """Replay support probing and any exhaustive fallback from frozen inputs."""
    expected = search_compositions_with_support_fit_fallback(**search_inputs)
    if not isinstance(search_plan, Mapping) or dict(search_plan) != expected:
        raise ValueError("composition_pair_support_fallback_replay_mismatch")
    return {"schema_version":
        "sentientos.history_guided_composition_support_fallback_verification:v1",
        "search_plan_digest": expected["search_plan_digest"],
        "support_probe_reverified": expected["support_probe"] is not None,
        "fallback_replayed": expected["fallback_triggered"],
        "candidate_lineage_preserved": True,
        "heldout_answers_accessed": False,
        "authority": False}


def prepare_ordered_pair_history_generation_extension(*,
        pair_inventory: Mapping[str, Any],
        prior_history_records: Sequence[Mapping[str, Any]],
        generation_records: Sequence[Mapping[str, Any]],
        generation_index: int,
        outcome_evidence_verifier: Any,
        history_task_profile_digests: Sequence[str] | None = None) -> dict[str, Any]:
    """Prepare an append-only generation history roster for custodian signing.

    The returned inventory bindings are not a signed history bundle. A
    custodian must attest them before the records can narrow a later search.
    Every existing and newly scored outcome is reverified against its scorer
    receipt, the frozen pair revisions, archive, and declared profile scope.
    """
    if (not isinstance(pair_inventory, Mapping)
            or pair_inventory.get("schema_version") != _SCHEMA
            or pair_inventory.get("inventory_digest") != _digest({
                key: value for key, value in pair_inventory.items()
                if key != "inventory_digest"})
            or type(generation_index) is not int or generation_index < 0
            or not isinstance(prior_history_records, Sequence)
            or isinstance(prior_history_records, (str, bytes))
            or not isinstance(generation_records, Sequence)
            or isinstance(generation_records, (str, bytes))
            or not generation_records
            or not callable(outcome_evidence_verifier)):
        raise ValueError("composition_pair_generation_history_input_invalid")

    target_profile = pair_inventory.get("task_profile_digest")
    archive_digest = pair_inventory.get("archive_digest")
    revisions = pair_inventory.get("strategy_revision_digests")
    pair_rows = pair_inventory.get("pair_strategies")
    if (not isinstance(target_profile, str)
            or _SHA256.fullmatch(target_profile) is None
            or not isinstance(archive_digest, str)
            or _SHA256.fullmatch(archive_digest) is None
            or not isinstance(revisions, Mapping) or not revisions
            or not isinstance(pair_rows, list)
            or set(revisions) != {row.get("strategy_id")
                for row in pair_rows if isinstance(row, Mapping)}
            or any(not isinstance(row, Mapping)
                or revisions.get(row.get("strategy_id"))
                    != row.get("strategy_revision_digest")
                for row in pair_rows)
            or any(not isinstance(strategy_id, str)
                or not isinstance(revision, str)
                or _SHA256.fullmatch(revision) is None
                for strategy_id, revision in revisions.items())):
        raise ValueError("composition_pair_generation_history_inventory_invalid")

    profile_scope = ([target_profile] if history_task_profile_digests is None
        else list(history_task_profile_digests)
        if isinstance(history_task_profile_digests, Sequence)
            and not isinstance(history_task_profile_digests, (str, bytes))
        else [])
    if (not profile_scope
            or any(not isinstance(value, str)
                or _SHA256.fullmatch(value) is None for value in profile_scope)
            or len(set(profile_scope)) != len(profile_scope)):
        raise ValueError("composition_pair_generation_history_profile_scope_invalid")

    combined = [*prior_history_records, *generation_records]
    seen_record_ids: set[str] = set()
    seen_record_digests: set[str] = set()
    seen_strategy_tasks: set[tuple[str, str]] = set()
    for record in combined:
        verify_acquisition_strategy_outcome_record(record=record,
            evidence_verifier=outcome_evidence_verifier)
        strategy_id = record["strategy_id"]
        if (strategy_id not in revisions
                or revisions[strategy_id]
                    != record["strategy_revision_digest"]
                or record["procedure_archive_digest"] != archive_digest
                or record["task_profile_digest"] not in profile_scope):
            raise ValueError(
                "composition_pair_generation_history_scope_mismatch")
        record_id = record["record_id"]
        record_digest = record["record_digest"]
        strategy_task = (strategy_id, record["source_task_digest"])
        if (record_id in seen_record_ids
                or record_digest in seen_record_digests
                or strategy_task in seen_strategy_tasks):
            raise ValueError(
                "composition_pair_generation_history_duplicate_outcome")
        seen_record_ids.add(record_id)
        seen_record_digests.add(record_digest)
        seen_strategy_tasks.add(strategy_task)

    prior_rows = sorted(({"record_id": record["record_id"],
        "record_digest": record["record_digest"]}
        for record in prior_history_records), key=lambda row: row["record_id"])
    all_rows = sorted(({"record_id": record["record_id"],
        "record_digest": record["record_digest"]}
        for record in combined), key=lambda row: row["record_id"])
    sorted_records = sorted((dict(record) for record in combined),
        key=lambda record: record["record_id"])
    bindings = {
        "history_inventory_digest": _digest(all_rows),
        "history_record_count": len(all_rows),
        "task_profile_digest": target_profile,
        "history_task_profile_digests": sorted(profile_scope),
        "procedure_archive_digest": archive_digest,
        "strategy_revision_digests": dict(revisions),
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
    }
    semantic = {
        "schema_version":
            "sentientos.ordered_pair_history_generation_extension:v1",
        "generation_index": generation_index,
        "prior_history_inventory_digest": _digest(prior_rows),
        "generation_record_ids": sorted(
            record["record_id"] for record in generation_records),
        "generation_record_digests": sorted(
            record["record_digest"] for record in generation_records),
        "history_records": sorted_records,
        "history_inventory_bindings": bindings,
        "custodian_signature_required": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    extension_digest = _digest(semantic)
    attestation_payload = {
        "schema_version":
            "sentientos.ordered_pair_history_generation_attestation:v1",
        "extension_digest": extension_digest,
        "generation_index": generation_index,
        "history_inventory_bindings": bindings,
    }
    return {**semantic,
        "extension_digest": extension_digest,
        "custodian_attestation_payload": attestation_payload,
        "custodian_attestation_payload_digest": _digest(attestation_payload)}
