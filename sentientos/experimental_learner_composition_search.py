"""Bounded composition search over learner-safe retained procedures.

The search accepts only candidate projections from a learner archive and uses
typed metadata plus explicit cross-context protocols. It does not accept target
skill IDs or target examples, claim applicability, or persist memory.
"""
from __future__ import annotations

import hashlib
import json
import re
from itertools import combinations, product
from collections.abc import Mapping, Sequence
from typing import Any, cast

from .experimental_procedural_skill import (
    COMPOSITION_SCHEMA_VERSION,
    ExperimentalProcedureError,
    _verify_context_protocol,
    _validate_program,
    build_sequence_map_text_operation,
    compose_experimental_procedures,
    verify_experimental_procedure,
)
from .experimental_procedural_skill_archive import (
    ExperimentalProcedureArchiveError,
    verify_learner_procedure_archive,
)

SEARCH_SCHEMA_VERSION = "sentientos.experimental_learner_composition_search:v1"
_MAX_PAIR_EVALUATIONS = 16_384
_MAX_PROTOCOLS = 4_096


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def search_learner_procedure_compositions(
        *,
        archive: Mapping[str, Any],
        input_type: str,
        output_type: str,
        allowed_task_family_ids: Sequence[str] | None = None,
        context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
        max_pair_evaluations: int = 4_096,
        allow_same_context_pairs: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Enumerate type-compatible ordered pairs from the whole learner archive.

    Selection is determined only by types, optional task-family metadata, and
    explicit context-transfer protocols. No source skill IDs or target examples
    are accepted, so callers cannot use target identity to narrow the search.
    Returned compositions remain provisional candidates.
    """
    checked = verify_learner_procedure_archive(archive)
    if input_type not in {"integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("learner_search_input_type_invalid")
    if output_type not in {"integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("learner_search_output_type_invalid")
    if (type(max_pair_evaluations) is not int
            or not 1 <= max_pair_evaluations <= _MAX_PAIR_EVALUATIONS
            or type(allow_same_context_pairs) is not bool):
        raise ExperimentalProcedureArchiveError("learner_search_bound_invalid")

    families: list[str] | None = None
    if allowed_task_family_ids is not None:
        if (not isinstance(allowed_task_family_ids, Sequence)
                or isinstance(allowed_task_family_ids, (str, bytes))
                or len(allowed_task_family_ids) > 64):
            raise ExperimentalProcedureArchiveError("learner_search_family_filter_invalid")
        if any(not isinstance(item, str) or not item.strip()
                or item.strip() != item or len(item) > 256
                for item in allowed_task_family_ids):
            raise ExperimentalProcedureArchiveError("learner_search_family_id_invalid")
        families = sorted(set(allowed_task_family_ids))

    if (not isinstance(context_transfer_protocols, Sequence)
            or isinstance(context_transfer_protocols, (str, bytes))
            or len(context_transfer_protocols) > _MAX_PROTOCOLS):
        raise ExperimentalProcedureArchiveError("learner_search_protocols_invalid")
    protocols: dict[tuple[str, str], Mapping[str, Any]] = {}
    for protocol in context_transfer_protocols:
        if not isinstance(protocol, Mapping):
            raise ExperimentalProcedureArchiveError("learner_search_protocol_invalid")
        pair = protocol.get("allowed_source_context_pair")
        if (not isinstance(pair, list) or len(pair) != 2
                or not all(isinstance(item, str) for item in pair)
                or pair[0] == pair[1]):
            raise ExperimentalProcedureArchiveError("learner_search_protocol_pair_invalid")
        key = tuple(sorted(pair))
        if key in protocols:
            raise ExperimentalProcedureArchiveError("learner_search_protocol_pair_repeated")
        protocols[key] = protocol

    def family_ok(skill: Mapping[str, Any]) -> bool:
        return families is None or skill["task_family_id"] in families

    projections = checked["projections"]
    first_skills = [skill for skill in projections
        if skill["input_type"] == input_type and family_ok(skill)]
    second_skills = [skill for skill in projections
        if skill["output_type"] == output_type and family_ok(skill)]
    pair_evaluations = len(first_skills) * len(second_skills)
    if pair_evaluations > max_pair_evaluations:
        raise ExperimentalProcedureArchiveError(
            "learner_search_pair_limit_exceeded")

    candidates: list[dict[str, Any]] = []
    type_compatible_pairs = 0
    skipped_context_pairs = 0
    skipped_same_context_pairs = 0
    used_protocol_digests: set[str] = set()
    for first in first_skills:
        for second in second_skills:
            if first["output_type"] != second["input_type"]:
                continue
            type_compatible_pairs += 1
            contexts = (cast(str, first["recurrence_context_id"]),
                cast(str, second["recurrence_context_id"]))
            pair_protocol: Mapping[str, Any] | None = None
            if contexts[0] == contexts[1]:
                if not allow_same_context_pairs:
                    skipped_same_context_pairs += 1
                    continue
            else:
                pair_protocol = protocols.get((min(contexts), max(contexts)))
                if pair_protocol is None:
                    skipped_context_pairs += 1
                    continue
                try:
                    verified_protocol = _verify_context_protocol(pair_protocol, contexts)
                except ExperimentalProcedureError as exc:
                    raise ExperimentalProcedureArchiveError(
                        "learner_search_protocol_binding_invalid") from exc
                used_protocol_digests.add(verified_protocol["protocol_digest"])
            candidate_identity_payload = {
                "archive_digest": checked["archive_digest"],
                "first_skill_id": first["skill_id"],
                "first_skill_digest": first["skill_digest"],
                "second_skill_id": second["skill_id"],
                "second_skill_digest": second["skill_digest"],
            }
            candidate_id = "learner-archive-composition-" + hashlib.sha256(
                _canonical(candidate_identity_payload)).hexdigest()
            try:
                candidate = compose_experimental_procedures(
                    first=first, second=second, candidate_id=candidate_id,
                    context_transfer_protocol=protocol, preserve_components=False)
            except ExperimentalProcedureError as exc:
                raise ExperimentalProcedureArchiveError(
                    "learner_search_composition_invalid") from exc
            if (candidate["input_type"] != input_type
                    or candidate["output_type"] != output_type):
                raise ExperimentalProcedureArchiveError(
                    "learner_search_type_invariant_failed")
            candidates.append(candidate)

    candidates.sort(key=lambda item: str(item["candidate_id"]))
    filter_semantic = {
        "input_type": input_type,
        "output_type": output_type,
        "allowed_task_family_ids": families,
        "max_pair_evaluations": max_pair_evaluations,
        "allow_same_context_pairs": allow_same_context_pairs,
        "context_transfer_protocol_digests": sorted(used_protocol_digests),
    }
    body = {
        "schema_version": SEARCH_SCHEMA_VERSION,
        "archive_digest": checked["archive_digest"],
        "filter": filter_semantic,
        "filter_digest": _digest(filter_semantic),
        "archive_entries_scanned": len(projections),
        "eligible_first_skill_ids": [skill["skill_id"] for skill in first_skills],
        "eligible_second_skill_ids": [skill["skill_id"] for skill in second_skills],
        "ordered_pair_evaluations": pair_evaluations,
        "type_compatible_pair_count": type_compatible_pairs,
        "context_protocol_skipped_pair_count": skipped_context_pairs,
        "same_context_pair_skipped_count": skipped_same_context_pairs,
        "candidate_count": len(candidates),
        "candidate_ids": [item["candidate_id"] for item in candidates],
        "candidate_digests": [item["candidate_digest"] for item in candidates],
        "qualification_claim": False,
        "applicability_established": False,
        "target_identity_used": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return candidates, {**body, "search_digest": _digest(body)}


MAP_TRANSFER_SCHEMA_VERSION = (
    "sentientos.experimental_learner_map_transfer_protocol:v1")
MAP_SEARCH_SCHEMA_VERSION = (
    "sentientos.experimental_learner_sequence_map_search:v1")
_MAX_MAP_SOURCE_EVALUATIONS = 16_384


def build_learner_sequence_map_transfer_protocol(
        *, experiment_id: str, source_projection: Mapping[str, Any],
        target_recurrence_context_id: str) -> dict[str, Any]:
    """Bind one learner-safe text skill to a distinct target context."""
    source = verify_experimental_procedure(source_projection)
    target = target_recurrence_context_id
    if (not isinstance(experiment_id, str) or not experiment_id
            or len(experiment_id) > 256
            or source["qualification_status"] != "candidate"
            or source["input_type"] != "text" or source["output_type"] != "text"
            or not isinstance(target, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}", target) is None
            or source["recurrence_context_id"] == target):
        raise ExperimentalProcedureArchiveError(
            "learner_map_transfer_protocol_invalid")
    semantic = {
        "schema_version": MAP_TRANSFER_SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "source_projection_digest": source["skill_digest"],
        "source_recurrence_context_id": source["recurrence_context_id"],
        "target_recurrence_context_id": target,
        "authority": False,
    }
    return {**semantic, "protocol_digest": _digest(semantic)}


def _verify_learner_sequence_map_transfer_protocol(
        protocol: Mapping[str, Any], *,
        source_projection: Mapping[str, Any],
        target_recurrence_context_id: str) -> dict[str, Any]:
    source = verify_experimental_procedure(source_projection)
    if not isinstance(protocol, Mapping):
        raise ExperimentalProcedureArchiveError(
            "learner_map_transfer_protocol_invalid")
    semantic = {key: value for key, value in protocol.items()
        if key != "protocol_digest"}
    experiment_id = protocol.get("experiment_id")
    if (set(protocol) != set(semantic) | {"protocol_digest"}
            or set(semantic) != {
                "schema_version", "experiment_id", "source_projection_digest",
                "source_recurrence_context_id", "target_recurrence_context_id",
                "authority"}
            or not isinstance(experiment_id, str) or not experiment_id
            or len(experiment_id) > 256
            or protocol.get("schema_version") != MAP_TRANSFER_SCHEMA_VERSION
            or protocol.get("authority") is not False
            or protocol.get("protocol_digest") != _digest(semantic)
            or protocol.get("source_projection_digest") != source["skill_digest"]
            or protocol.get("source_recurrence_context_id")
                != source["recurrence_context_id"]
            or protocol.get("target_recurrence_context_id")
                != target_recurrence_context_id
            or source["recurrence_context_id"] == target_recurrence_context_id):
        raise ExperimentalProcedureArchiveError(
            "learner_map_transfer_protocol_binding_invalid")
    return dict(protocol)


def search_learner_sequence_map_candidates(
        *, archive: Mapping[str, Any],
        target_recurrence_context_id: str,
        transfer_protocols: Sequence[Mapping[str, Any]],
        allowed_task_family_ids: Sequence[str] | None = None,
        max_source_evaluations: int = 4_096,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Select every eligible retained text procedure for a bounded map candidate.

    Search uses archive metadata and one-source transfer protocols only. It
    accepts no target examples, target skill IDs, or target-derived shortlist.
    Candidates remain provisional pending independent target validation.
    """
    checked = verify_learner_procedure_archive(archive)
    target = target_recurrence_context_id
    if (not isinstance(target, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}", target) is None
            or type(max_source_evaluations) is not int
            or not 1 <= max_source_evaluations <= _MAX_MAP_SOURCE_EVALUATIONS):
        raise ExperimentalProcedureArchiveError("learner_map_search_bound_invalid")
    families: list[str] | None = None
    if allowed_task_family_ids is not None:
        if (not isinstance(allowed_task_family_ids, Sequence)
                or isinstance(allowed_task_family_ids, (str, bytes))
                or len(allowed_task_family_ids) > 64
                or any(not isinstance(item, str) or not item.strip()
                    or item.strip() != item or len(item) > 256
                    for item in allowed_task_family_ids)):
            raise ExperimentalProcedureArchiveError("learner_map_search_family_filter_invalid")
        families = sorted(set(allowed_task_family_ids))
    if (not isinstance(transfer_protocols, Sequence)
            or isinstance(transfer_protocols, (str, bytes))
            or len(transfer_protocols) > _MAX_PROTOCOLS):
        raise ExperimentalProcedureArchiveError("learner_map_transfer_protocols_invalid")
    eligible = [
        skill for skill in checked["projections"]
        if skill["input_type"] == "text" and skill["output_type"] == "text"
        and (families is None or skill["task_family_id"] in families)
    ]
    if len(eligible) > max_source_evaluations:
        raise ExperimentalProcedureArchiveError(
            "learner_map_search_limit_exceeded")
    source_by_digest = {
        skill["skill_digest"]: skill for skill in checked["projections"]}
    protocols: dict[str, Mapping[str, Any]] = {}
    for protocol in transfer_protocols:
        if not isinstance(protocol, Mapping):
            raise ExperimentalProcedureArchiveError(
                "learner_map_transfer_protocol_invalid")
        digest = protocol.get("source_projection_digest")
        if (not isinstance(digest, str) or digest in protocols
                or digest not in source_by_digest):
            raise ExperimentalProcedureArchiveError(
                "learner_map_transfer_protocol_repeated_or_unbound")
        protocols[digest] = _verify_learner_sequence_map_transfer_protocol(
            protocol, source_projection=source_by_digest[digest],
            target_recurrence_context_id=target)
    candidates = []
    skipped_missing_protocol = 0
    used_protocol_digests = []
    for source in eligible:
        transfer_protocol = protocols.get(source["skill_digest"])
        if transfer_protocol is None:
            skipped_missing_protocol += 1
            continue
        operation = build_sequence_map_text_operation(source)
        sequence_map_candidate_payload = {
            "archive_digest": checked["archive_digest"],
            "source_projection_digest": source["skill_digest"],
            "target_recurrence_context_id": target,
            "transfer_protocol_digest": transfer_protocol["protocol_digest"],
        }
        candidate_id = "learner-sequence-map-" + hashlib.sha256(
            _canonical(sequence_map_candidate_payload)).hexdigest()
        body = {
            "schema_version": COMPOSITION_SCHEMA_VERSION,
            "candidate_id": candidate_id,
            "task_family_id": "typed_sequence_map",
            "input_type": "sequence_text",
            "output_type": "sequence_text",
            "program": [operation],
            "source_skill_ids": [source["skill_id"]],
            "source_skill_digests": [source["skill_digest"]],
            "source_context_ids": [source["recurrence_context_id"]],
            "target_recurrence_context_id": target,
            "context_transfer_protocol_digest": protocol["protocol_digest"],
            "qualification_status": "candidate",
            "epistemic_status": "provisional_learner_sequence_map",
            "authority": False,
            "production_eligible": False,
            "persistent_write_performed": False,
        }
        candidates.append({**body, "candidate_digest": _digest(body)})
        used_protocol_digests.append(protocol["protocol_digest"])
    candidates.sort(key=lambda item: item["candidate_id"])
    receipt_body = {
        "schema_version": MAP_SEARCH_SCHEMA_VERSION,
        "archive_digest": checked["archive_digest"],
        "target_recurrence_context_id": target,
        "allowed_task_family_ids": families,
        "max_source_evaluations": max_source_evaluations,
        "archive_entries_scanned": len(checked["projections"]),
        "eligible_source_skill_ids": [item["skill_id"] for item in eligible],
        "source_evaluations": len(eligible),
        "skipped_missing_protocol_count": skipped_missing_protocol,
        "used_transfer_protocol_digests": sorted(used_protocol_digests),
        "candidate_count": len(candidates),
        "candidate_ids": [item["candidate_id"] for item in candidates],
        "candidate_digests": [item["candidate_digest"] for item in candidates],
        "target_examples_used": False,
        "target_skill_identity_used": False,
        "qualification_claim": False,
        "applicability_established": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return candidates, {**receipt_body,
        "search_digest": _digest(receipt_body)}


def verify_learner_sequence_map_search(
        receipt: Mapping[str, Any], *,
        archive: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        target_recurrence_context_id: str,
        transfer_protocols: Sequence[Mapping[str, Any]],
        allowed_task_family_ids: Sequence[str] | None = None,
        max_source_evaluations: int = 4_096) -> dict[str, Any]:
    if (not isinstance(receipt, Mapping)
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(item, Mapping) for item in candidates)):
        raise ExperimentalProcedureArchiveError("learner_map_search_result_invalid")
    expected_candidates, expected_receipt = search_learner_sequence_map_candidates(
        archive=archive,
        target_recurrence_context_id=target_recurrence_context_id,
        transfer_protocols=transfer_protocols,
        allowed_task_family_ids=allowed_task_family_ids,
        max_source_evaluations=max_source_evaluations)
    if (dict(receipt) != expected_receipt
            or [dict(item) for item in candidates] != expected_candidates):
        raise ExperimentalProcedureArchiveError("learner_map_search_binding_invalid")
    return dict(expected_receipt)


def verify_learner_procedure_composition_search(
        receipt: Mapping[str, Any],
        *,
        archive: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        input_type: str,
        output_type: str,
        allowed_task_family_ids: Sequence[str] | None = None,
        context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
        max_pair_evaluations: int = 4_096,
        allow_same_context_pairs: bool = True,
) -> dict[str, Any]:
    """Recompute a search and verify exact candidate and archive bindings."""
    if (not isinstance(receipt, Mapping)
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(item, Mapping) for item in candidates)):
        raise ExperimentalProcedureArchiveError("learner_search_result_invalid")
    expected_candidates, expected_receipt = search_learner_procedure_compositions(
        archive=archive, input_type=input_type, output_type=output_type,
        allowed_task_family_ids=allowed_task_family_ids,
        context_transfer_protocols=context_transfer_protocols,
        max_pair_evaluations=max_pair_evaluations,
        allow_same_context_pairs=allow_same_context_pairs)
    if (dict(receipt) != expected_receipt
            or [dict(item) for item in candidates] != expected_candidates):
        raise ExperimentalProcedureArchiveError("learner_search_binding_invalid")
    return dict(expected_receipt)


SEQUENCE_SEARCH_SCHEMA_VERSION = (
    "sentientos.experimental_learner_procedure_sequence_search:v1")
_MAX_SEQUENCE_COMPONENTS = 8


def search_learner_procedure_sequences(
        *,
        archive: Mapping[str, Any],
        input_type: str,
        output_type: str,
        target_recurrence_context_id: str,
        component_count: int,
        context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
        allowed_task_family_ids: Sequence[str] | None = None,
        max_sequence_evaluations: int = 4_096,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Enumerate bounded ordered component sequences from retained projections.

    Cross-context transfer protocols bind each unordered pair of source
    recurrence contexts to the requested target context. The search accepts no
    target program, source IDs, or target examples.
    """
    checked = verify_learner_procedure_archive(archive)
    if input_type not in {"integer", "text", "sequence_text"}:
        raise ExperimentalProcedureArchiveError("learner_sequence_input_type_invalid")
    if output_type not in {"integer", "text", "sequence_text", "boolean"}:
        raise ExperimentalProcedureArchiveError("learner_sequence_output_type_invalid")
    if (type(component_count) is not int
            or not 2 <= component_count <= _MAX_SEQUENCE_COMPONENTS
            or type(max_sequence_evaluations) is not int
            or not 1 <= max_sequence_evaluations <= 65_536):
        raise ExperimentalProcedureArchiveError("learner_sequence_bound_invalid")
    target = target_recurrence_context_id
    if not isinstance(target, str) or re.fullmatch(r"ctx_[0-9a-f]{64}", target) is None:
        raise ExperimentalProcedureArchiveError("learner_sequence_target_context_invalid")

    families: list[str] | None = None
    if allowed_task_family_ids is not None:
        if (not isinstance(allowed_task_family_ids, Sequence)
                or isinstance(allowed_task_family_ids, (str, bytes))
                or len(allowed_task_family_ids) > 64
                or any(not isinstance(item, str) or not item
                    or item.strip() != item or len(item) > 256
                    for item in allowed_task_family_ids)):
            raise ExperimentalProcedureArchiveError("learner_sequence_family_filter_invalid")
        families = sorted(set(allowed_task_family_ids))

    if (not isinstance(context_transfer_protocols, Sequence)
            or isinstance(context_transfer_protocols, (str, bytes))
            or len(context_transfer_protocols) > _MAX_PROTOCOLS):
        raise ExperimentalProcedureArchiveError("learner_sequence_protocols_invalid")
    protocol_by_pair: dict[tuple[str, str], Mapping[str, Any]] = {}
    protocol_digests: dict[tuple[str, str], str] = {}
    for protocol in context_transfer_protocols:
        if not isinstance(protocol, Mapping):
            raise ExperimentalProcedureArchiveError("learner_sequence_protocol_invalid")
        pair = protocol.get("allowed_source_context_pair")
        if (not isinstance(pair, list) or len(pair) != 2
                or not all(isinstance(item, str) for item in pair)
                or pair[0] == pair[1]):
            raise ExperimentalProcedureArchiveError("learner_sequence_protocol_pair_invalid")
        key = tuple(sorted(pair))
        if key in protocol_by_pair:
            raise ExperimentalProcedureArchiveError("learner_sequence_protocol_repeated")
        try:
            verified_protocol = _verify_context_protocol(protocol, list(key))
        except ExperimentalProcedureError as exc:
            raise ExperimentalProcedureArchiveError(
                "learner_sequence_protocol_binding_invalid") from exc
        if verified_protocol["target_recurrence_context_id"] != target:
            raise ExperimentalProcedureArchiveError(
                "learner_sequence_protocol_target_mismatch")
        protocol_by_pair[key] = protocol
        protocol_digests[key] = verified_protocol["protocol_digest"]

    def family_ok(skill: Mapping[str, Any]) -> bool:
        return families is None or skill["task_family_id"] in families

    eligible = [skill for skill in checked["projections"]
        if family_ok(skill)]
    sequence_evaluations = len(eligible) ** component_count
    if sequence_evaluations > max_sequence_evaluations:
        raise ExperimentalProcedureArchiveError(
            "learner_sequence_search_limit_exceeded")
    if not eligible:
        raise ExperimentalProcedureArchiveError("learner_sequence_no_eligible_sources")

    candidates = []
    type_compatible_count = 0
    skipped_context_count = 0
    for sequence in product(eligible, repeat=component_count):
        if (sequence[0]["input_type"] != input_type
                or sequence[-1]["output_type"] != output_type
                or any(left["output_type"] != right["input_type"]
                    for left, right in zip(sequence, sequence[1:]))):
            continue
        type_compatible_count += 1
        contexts = sorted(set(
            skill["recurrence_context_id"] for skill in sequence))
        if len(contexts) == 1:
            if contexts[0] != target:
                skipped_context_count += 1
                continue
            used_protocols: list[str] = []
        else:
            pairs = [tuple(pair) for pair in combinations(contexts, 2)]
            if any(pair not in protocol_by_pair for pair in pairs):
                skipped_context_count += 1
                continue
            used_protocols = sorted(protocol_digests[pair] for pair in pairs)
        program = [operation for skill in sequence
            for operation in skill["program"]]
        try:
            normalized = _validate_program(program, input_type, output_type)
        except ExperimentalProcedureError:
            continue
        sequence_candidate_payload = {
            "archive_digest": checked["archive_digest"],
            "ordered_component_digests": [
                skill["skill_digest"] for skill in sequence],
            "target_recurrence_context_id": target,
            "transfer_protocol_digests": used_protocols,
        }
        candidate_id = "learner-sequence-" + hashlib.sha256(
            _canonical(sequence_candidate_payload)).hexdigest()
        body = {
            "schema_version": COMPOSITION_SCHEMA_VERSION,
            "candidate_id": candidate_id,
            "task_family_id": (sequence[0]["task_family_id"]
                if all(skill["task_family_id"] == sequence[0]["task_family_id"]
                    for skill in sequence)
                else "typed_cross_family_composition"),
            "input_type": input_type,
            "output_type": output_type,
            "program": normalized,
            "source_skill_ids": [skill["skill_id"] for skill in sequence],
            "source_skill_digests": [
                skill["skill_digest"] for skill in sequence],
            "source_context_ids": [
                skill["recurrence_context_id"] for skill in sequence],
            "target_recurrence_context_id": target,
            "context_transfer_protocol_digest": _digest(used_protocols)
                if used_protocols else None,
            "sequence_component_count": component_count,
            "qualification_status": "candidate",
            "epistemic_status": "provisional_learner_sequence_search",
            "authority": False,
            "production_eligible": False,
            "persistent_write_performed": False,
        }
        candidates.append({**body, "candidate_digest": _digest(body)})

    candidates.sort(key=lambda item: str(item["candidate_id"]))
    filter_body = {
        "input_type": input_type,
        "output_type": output_type,
        "target_recurrence_context_id": target,
        "component_count": component_count,
        "allowed_task_family_ids": families,
        "max_sequence_evaluations": max_sequence_evaluations,
        "context_transfer_protocol_digests": sorted(set(protocol_digests.values())),
    }
    receipt_body = {
        "schema_version": SEQUENCE_SEARCH_SCHEMA_VERSION,
        "archive_digest": checked["archive_digest"],
        "filter": filter_body,
        "filter_digest": _digest(filter_body),
        "archive_entries_scanned": len(checked["projections"]),
        "eligible_source_skill_ids": [skill["skill_id"] for skill in eligible],
        "sequence_evaluations": sequence_evaluations,
        "type_compatible_sequence_count": type_compatible_count,
        "context_protocol_skipped_sequence_count": skipped_context_count,
        "candidate_count": len(candidates),
        "candidate_ids": [item["candidate_id"] for item in candidates],
        "candidate_digests": [item["candidate_digest"] for item in candidates],
        "qualification_claim": False,
        "target_identity_used": False,
        "applicability_established": False,
        "authority": False,
        "persistent_write_performed": False,
    }
    return candidates, {**receipt_body,
        "search_digest": _digest(receipt_body)}


def verify_learner_procedure_sequence_search(
        receipt: Mapping[str, Any],
        *,
        archive: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        input_type: str,
        output_type: str,
        target_recurrence_context_id: str,
        component_count: int,
        context_transfer_protocols: Sequence[Mapping[str, Any]] = (),
        allowed_task_family_ids: Sequence[str] | None = None,
        max_sequence_evaluations: int = 4_096,
) -> dict[str, Any]:
    """Recompute sequence enumeration and verify exact digest bindings."""
    if (not isinstance(receipt, Mapping)
            or not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or any(not isinstance(item, Mapping) for item in candidates)):
        raise ExperimentalProcedureArchiveError("learner_sequence_result_invalid")
    expected_candidates, expected_receipt = search_learner_procedure_sequences(
        archive=archive, input_type=input_type, output_type=output_type,
        target_recurrence_context_id=target_recurrence_context_id,
        component_count=component_count,
        context_transfer_protocols=context_transfer_protocols,
        allowed_task_family_ids=allowed_task_family_ids,
        max_sequence_evaluations=max_sequence_evaluations)
    if (dict(receipt) != expected_receipt
            or [dict(item) for item in candidates] != expected_candidates):
        raise ExperimentalProcedureArchiveError("learner_sequence_binding_invalid")
    return dict(expected_receipt)
