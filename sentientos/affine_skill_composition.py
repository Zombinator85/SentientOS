"""Compose previously acquired integer-affine skills into provisional candidates.

This module performs bounded deterministic hypothesis generation only. Callers
must independently verify source skill records, frozen context-transfer
protocols, and evaluator-feedback receipts. Candidates are non-authoritative
and belong only in experiment-scoped storage until separate qualification.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

SCHEMA_VERSION = "sentientos.affine_skill_composition_candidate:v1"
SELECTION_SCHEMA_VERSION = "sentientos.affine_skill_composition_selection:v2"
CONTEXT_TRANSFER_SCHEMA_VERSION = "sentientos.affine_skill_context_transfer_protocol:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_SKILL_COUNT = 32
_MAX_SUPPORT_ROWS = 64
_MAX_CONTEXT_PAIRS = 64
_MAX_COEFFICIENT = 1_000_000
_MAX_INPUT = 1_000_000
_MAX_OUTPUT = 1_000_000_000_000
_HEX = frozenset("0123456789abcdef")


class AffineSkillCompositionError(ValueError):
    """Malformed, unbounded, or unverified composition input."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_context_id(value: Any) -> bool:
    return (isinstance(value, str) and len(value) == 68
        and value.startswith("ctx_")
        and all(character in _HEX for character in value[4:]))


def _relation(value: Any) -> dict[str, int]:
    if (not isinstance(value, Mapping)
            or set(value) != {"multiplier", "offset"}
            or type(value["multiplier"]) is not int
            or type(value["offset"]) is not int
            or abs(value["multiplier"]) > _MAX_COEFFICIENT
            or abs(value["offset"]) > _MAX_COEFFICIENT):
        raise AffineSkillCompositionError("affine_skill_relation_invalid")
    return {"multiplier": value["multiplier"], "offset": value["offset"]}


def _validate_skills(skills: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    if (not isinstance(skills, Sequence) or isinstance(skills, (str, bytes))
            or not 2 <= len(skills) <= _MAX_SKILL_COUNT):
        raise AffineSkillCompositionError("affine_skill_inventory_invalid")
    normalized = []
    identities = set()
    digests = set()
    for skill in skills:
        if not isinstance(skill, Mapping):
            raise AffineSkillCompositionError("affine_skill_record_invalid")
        skill_id = skill.get("skill_id")
        record_digest = skill.get("record_digest")
        source_task_digest = skill.get("source_task_digest")
        recurrence_context_id = skill.get("recurrence_context_id")
        epistemic_status = skill.get("epistemic_status")
        relation = _relation(skill.get("relation"))
        if (not isinstance(skill_id, str) or not skill_id or len(skill_id) > 256
                or not isinstance(record_digest, str)
                or _DIGEST.fullmatch(record_digest) is None
                or not isinstance(source_task_digest, str)
                or _DIGEST.fullmatch(source_task_digest) is None
                or not _valid_context_id(recurrence_context_id)
                or not isinstance(epistemic_status, str)
                or not epistemic_status or len(epistemic_status) > 96
                or skill_id in identities or record_digest in digests):
            raise AffineSkillCompositionError("affine_skill_identity_invalid")
        identities.add(skill_id)
        digests.add(record_digest)
        normalized.append({"skill_id": skill_id,
            "record_digest": record_digest,
            "source_task_digest": source_task_digest,
            "recurrence_context_id": recurrence_context_id,
            "epistemic_status": epistemic_status,
            "relation": relation})
    return normalized


def affine_skill_from_retained_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Verify one immutable developmental record and project a provisional affine skill.

    The caller must load the record through the verified resident history store.
    This function rechecks record and candidate content identities, extracts a
    relation stated in the retained interpretation, and verifies it against the
    exact affine source examples embedded in that candidate. It grants no
    authority and never upgrades the source epistemic status.
    """
    if not isinstance(record, Mapping):
        raise AffineSkillCompositionError("retained_affine_record_invalid")
    try:
        semantic_record = {key: value for key, value in record.items()
            if key not in {"record_id", "record_digest"}}
        record_digest = _digest(semantic_record)
        record_id = "devrec-" + record_digest.removeprefix("sha256:")[:24]
        candidate = record.get("candidate")
        if not isinstance(candidate, Mapping):
            raise AffineSkillCompositionError("retained_affine_candidate_invalid")
        semantic_candidate = {key: value for key, value in candidate.items()
            if key not in {"candidate_id", "candidate_digest"}}
        candidate_digest = _digest(semantic_candidate)
        candidate_id = "devcand-" + candidate_digest.removeprefix("sha256:")[:24]
    except (TypeError, ValueError, OverflowError) as exc:
        raise AffineSkillCompositionError(
            "retained_affine_record_identity_invalid") from exc
    if (record.get("schema_version") != "sentientos.resident_developmental_writeback:v1"
            or record.get("record_id") != record_id
            or record.get("record_digest") != record_digest
            or record.get("current_truth") is not False
            or record.get("authority") is not False
            or record.get("policy") is not False
            or record.get("canonical_explicit_user_retention") is not False
            or record.get("epistemic_posture") !=
                "historical_interpretation_not_current_truth"):
        raise AffineSkillCompositionError("retained_affine_record_identity_invalid")
    if (candidate.get("candidate_id") != candidate_id
            or candidate.get("candidate_digest") != candidate_digest
            or not isinstance(candidate.get("epistemic_status"), str)
            or not candidate.get("epistemic_status")
            or not isinstance(candidate.get("interpretation"), str)
            or len(candidate["interpretation"]) > 4000):
        raise AffineSkillCompositionError("retained_affine_candidate_identity_invalid")
    facts = candidate.get("selected_facts")
    if not isinstance(facts, list) or not facts:
        raise AffineSkillCompositionError("retained_affine_source_examples_missing")
    descriptors = []
    for fact in facts:
        if not isinstance(fact, Mapping):
            continue
        payload = fact.get("payload")
        if not isinstance(payload, Mapping):
            continue
        descriptor = payload.get("objective_task_descriptor")
        if isinstance(descriptor, Mapping):
            descriptors.append(descriptor)
    if len(descriptors) != 1:
        raise AffineSkillCompositionError(
            "retained_affine_source_descriptor_ambiguous")
    descriptor = descriptors[0]
    source_task_digest = descriptor.get("task_digest")
    recurrence_context_id = descriptor.get("recurrence_context_id")
    observations = descriptor.get("synthetic_training_observations")
    if (descriptor.get("task_family_id") != "integer_affine_prediction"
            or descriptor.get("training_evidence_provenance") !=
                "deterministic_fixture_oracle_not_physical_measurement"
            or not isinstance(source_task_digest, str)
            or _DIGEST.fullmatch(source_task_digest) is None
            or not _valid_context_id(recurrence_context_id)
            or not isinstance(observations, list)
            or not 2 <= len(observations) <= _MAX_SUPPORT_ROWS):
        raise AffineSkillCompositionError(
            "retained_affine_source_descriptor_invalid")
    text = candidate["interpretation"]
    stated_relations = set()
    for match in re.finditer(
            r"output\s*=\s*(-?\d+)\s*\*\s*input"
            r"(?:\s*([+-])\s*(\d+))?", text, re.IGNORECASE):
        multiplier = int(match.group(1))
        offset = int(match.group(3) or "0")
        if match.group(2) == "-":
            offset = -offset
        stated_relations.add((multiplier, offset))
    for match in re.finditer(
            r"output\s*=\s*input(?:\s*([+-])\s*(\d+))?",
            text, re.IGNORECASE):
        offset = int(match.group(2) or "0")
        if match.group(1) == "-":
            offset = -offset
        stated_relations.add((1, offset))
    if len(stated_relations) != 1:
        raise AffineSkillCompositionError(
            "retained_affine_interpretation_relation_ambiguous")
    multiplier, offset = next(iter(stated_relations))
    relation = _relation({"multiplier": multiplier, "offset": offset})
    seen_inputs = set()
    for row in observations:
        if (not isinstance(row, Mapping)
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int
                or abs(row["input"]) > _MAX_INPUT
                or abs(row["output"]) > _MAX_OUTPUT
                or row["input"] in seen_inputs):
            raise AffineSkillCompositionError(
                "retained_affine_source_observation_invalid")
        seen_inputs.add(row["input"])
        if relation["multiplier"] * row["input"] + relation["offset"] != row["output"]:
            raise AffineSkillCompositionError(
                "retained_affine_interpretation_source_mismatch")
    return {
        "skill_id": record_id,
        "record_digest": record_digest,
        "source_task_digest": source_task_digest,
        "recurrence_context_id": recurrence_context_id,
        "epistemic_status": candidate["epistemic_status"],
        "interpretation_digest": _digest(text),
        "relation": relation,
    }


def build_experimental_context_transfer_protocol(*, experiment_id: str,
        target_recurrence_context_id: str,
        allowed_source_context_pairs: Sequence[Sequence[str]]) -> dict[str, Any]:
    """Build a digest-bound, non-authoritative experimental context protocol.

    The caller must freeze this object in the study protocol and verify that
    binding before use. Its digest is integrity metadata, not authorization.
    """
    if (not isinstance(experiment_id, str) or not experiment_id
            or len(experiment_id) > 256
            or not _valid_context_id(target_recurrence_context_id)
            or not isinstance(allowed_source_context_pairs, Sequence)
            or isinstance(allowed_source_context_pairs, (str, bytes))
            or not 1 <= len(allowed_source_context_pairs) <= _MAX_CONTEXT_PAIRS):
        raise AffineSkillCompositionError("affine_skill_context_protocol_invalid")
    pairs = []
    for pair in allowed_source_context_pairs:
        if (not isinstance(pair, Sequence) or isinstance(pair, (str, bytes))
                or len(pair) != 2 or not all(_valid_context_id(x) for x in pair)):
            raise AffineSkillCompositionError("affine_skill_context_pair_invalid")
        pairs.append(sorted(pair))
    if len(set(tuple(pair) for pair in pairs)) != len(pairs):
        raise AffineSkillCompositionError("affine_skill_context_pair_repeated")
    semantic = {
        "schema_version": CONTEXT_TRANSFER_SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "target_recurrence_context_id": target_recurrence_context_id,
        "allowed_source_context_pairs": sorted(pairs),
        "authority": False,
    }
    return {**semantic, "protocol_digest": _digest(semantic)}


def _validate_context_protocol(protocol: Mapping[str, Any] | None, *,
        source_contexts: set[str]) -> dict[str, Any] | None:
    if protocol is None:
        return None
    if not isinstance(protocol, Mapping):
        raise AffineSkillCompositionError("affine_skill_context_protocol_invalid")
    semantic = {key: value for key, value in protocol.items()
        if key != "protocol_digest"}
    required = {"schema_version", "experiment_id",
        "target_recurrence_context_id", "allowed_source_context_pairs",
        "authority"}
    if (set(protocol) != required | {"protocol_digest"}
            or protocol.get("schema_version") != CONTEXT_TRANSFER_SCHEMA_VERSION
            or not isinstance(protocol.get("experiment_id"), str)
            or not protocol["experiment_id"]
            or not _valid_context_id(protocol.get("target_recurrence_context_id"))
            or protocol.get("authority") is not False
            or not isinstance(protocol.get("protocol_digest"), str)
            or _DIGEST.fullmatch(protocol["protocol_digest"]) is None
            or protocol["protocol_digest"] != _digest(semantic)):
        raise AffineSkillCompositionError("affine_skill_context_protocol_digest_invalid")
    pairs = protocol.get("allowed_source_context_pairs")
    if (protocol["target_recurrence_context_id"] in source_contexts
            or not isinstance(pairs, list) or not 1 <= len(pairs) <= _MAX_CONTEXT_PAIRS
            or any(not isinstance(pair, list) or len(pair) != 2
                or pair != sorted(pair)
                or not all(_valid_context_id(x) for x in pair)
                or not set(pair) <= source_contexts for pair in pairs)
            or len({tuple(pair) for pair in pairs}) != len(pairs)):
        raise AffineSkillCompositionError("affine_skill_context_pair_invalid")
    return dict(protocol)


def enumerate_ordered_compositions(
        skills: Sequence[Mapping[str, Any]], *,
        context_transfer_protocol: Mapping[str, Any] | None = None
        ) -> list[dict[str, Any]]:
    """Enumerate ordered pairs without choosing a composition order.

    Same-context source skills may compose directly. Cross-context skills
    compose only when the exact source-context pair appears in a digest-valid,
    experiment-scoped protocol. Callers must separately verify each retained
    source record and bind the protocol into a frozen study.
    """
    normalized = _validate_skills(skills)
    contexts = {skill["recurrence_context_id"] for skill in normalized}
    protocol = _validate_context_protocol(context_transfer_protocol,
        source_contexts=contexts)
    authorized_pairs = ({tuple(pair) for pair in
        protocol["allowed_source_context_pairs"]} if protocol else set())
    candidates = []
    for first in normalized:
        for second in normalized:
            if first["skill_id"] == second["skill_id"]:
                continue
            source_contexts = (first["recurrence_context_id"],
                second["recurrence_context_id"])
            cross_context = source_contexts[0] != source_contexts[1]
            context_pair = tuple(sorted(source_contexts))
            if protocol is None:
                if cross_context:
                    continue
                target_context_id = first["recurrence_context_id"]
                transfer_digest = None
            else:
                if context_pair not in authorized_pairs:
                    continue
                target_context_id = protocol["target_recurrence_context_id"]
                transfer_digest = protocol["protocol_digest"]
            first_relation, second_relation = first["relation"], second["relation"]
            multiplier = second_relation["multiplier"] * first_relation["multiplier"]
            offset = (second_relation["multiplier"] * first_relation["offset"]
                + second_relation["offset"])
            if (abs(multiplier) > _MAX_COEFFICIENT
                    or abs(offset) > _MAX_COEFFICIENT):
                raise AffineSkillCompositionError(
                    "affine_skill_composition_out_of_range")
            semantic = {
                "schema_version": SCHEMA_VERSION,
                "source_skill_ids": [first["skill_id"], second["skill_id"]],
                "source_record_digests": [first["record_digest"],
                    second["record_digest"]],
                "source_task_digests": [first["source_task_digest"],
                    second["source_task_digest"]],
                "source_recurrence_context_ids": list(source_contexts),
                "source_epistemic_statuses": [first["epistemic_status"],
                    second["epistemic_status"]],
                "epistemic_status": "provisional_experimental_composition",
                "target_recurrence_context_id": target_context_id,
                "context_transfer_protocol_digest": transfer_digest,
                "application_order": "second_after_first",
                "relation": {"multiplier": multiplier, "offset": offset},
                "authority": False,
                "production_eligible": False,
            }
            candidates.append({**semantic, "candidate_digest": _digest(semantic)})
    return candidates


def select_composed_relation(*, skills: Sequence[Mapping[str, Any]],
        evaluator_feedback: Sequence[Mapping[str, Any]],
        context_transfer_protocol: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Select a unique composition using one or more evaluator labels.

    A single label is accepted only when it uniquely identifies one relation
    among the bounded composed candidates; intersections remain ambiguous. The
    function validates feedback shape, not provenance. Callers must verify
    evaluator receipts and frozen protocols before passing rows. It writes no
    ordinary memory and promotes no candidate.
    """
    normalized_skills = _validate_skills(skills)
    if (not isinstance(evaluator_feedback, Sequence)
            or isinstance(evaluator_feedback, (str, bytes))
            or not 1 <= len(evaluator_feedback) <= _MAX_SUPPORT_ROWS):
        raise AffineSkillCompositionError("affine_skill_selection_inputs_invalid")
    rows = []
    for row in evaluator_feedback:
        if (not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or abs(row["probe_input"]) > _MAX_INPUT
                or type(row.get("source_feedback_answer")) is not int
                or abs(row["source_feedback_answer"]) > _MAX_OUTPUT):
            raise AffineSkillCompositionError("affine_skill_feedback_row_invalid")
        context = row.get("recurrence_context_id")
        if context is not None and not _valid_context_id(context):
            raise AffineSkillCompositionError("affine_skill_feedback_context_invalid")
        rows.append({"probe_input": row["probe_input"],
            "source_feedback_answer": row["source_feedback_answer"],
            "recurrence_context_id": context})
    if len({row["probe_input"] for row in rows}) != len(rows):
        raise AffineSkillCompositionError("affine_skill_feedback_inputs_repeated")
    source_contexts = {
        skill["recurrence_context_id"] for skill in normalized_skills}
    protocol = _validate_context_protocol(context_transfer_protocol,
        source_contexts=source_contexts)
    candidates = enumerate_ordered_compositions(normalized_skills,
        context_transfer_protocol=protocol)
    if protocol is not None:
        target_context = protocol["target_recurrence_context_id"]
        if any(row["recurrence_context_id"] != target_context for row in rows):
            raise AffineSkillCompositionError("affine_skill_feedback_context_mismatch")
    else:
        feedback_contexts = {
            row["recurrence_context_id"] for row in rows}
        if (len(feedback_contexts) != 1
                or None in feedback_contexts
                or not feedback_contexts <= source_contexts):
            raise AffineSkillCompositionError(
                "affine_skill_feedback_context_mismatch")
        feedback_context = next(iter(feedback_contexts))
        candidates = [candidate for candidate in candidates
            if candidate["target_recurrence_context_id"] == feedback_context]
    matches = []
    for candidate in candidates:
        relation = candidate["relation"]
        if all(relation["multiplier"] * row["probe_input"] + relation["offset"]
                == row["source_feedback_answer"] for row in rows):
            matches.append(candidate)
    distinct = {(row["relation"]["multiplier"], row["relation"]["offset"])
        for row in matches}
    selected_candidates: list[dict[str, Any]]
    if not distinct:
        status, selected_relation, selected_candidates = (
            "no_composed_candidate_matches_support", None, [])
    elif len(distinct) > 1:
        status, selected_relation, selected_candidates = (
            "ambiguous_composed_candidates", None, [])
    else:
        status = "unique_composed_relation_matches_support"
        multiplier, offset = next(iter(distinct))
        selected_relation = {"multiplier": multiplier, "offset": offset}
        selected_candidates = [{
            "candidate_digest": row["candidate_digest"],
            "source_skill_ids": row["source_skill_ids"],
            "source_record_digests": row["source_record_digests"],
            "source_recurrence_context_ids": row[
                "source_recurrence_context_ids"],
            "source_epistemic_statuses": row["source_epistemic_statuses"],
            "epistemic_status": row["epistemic_status"],
            "target_recurrence_context_id": row[
                "target_recurrence_context_id"],
            "context_transfer_protocol_digest": row[
                "context_transfer_protocol_digest"],
        } for row in matches]
    semantic_result = {
        "schema_version": SELECTION_SCHEMA_VERSION,
        "status": status,
        "relation": selected_relation,
        "matched_compositions": selected_candidates,
        "candidate_count": len(candidates),
        "support_count": len(rows),
        "support_mode": ("single_label_candidate_discrimination"
            if len(rows) == 1 else "multi_label_candidate_support"),
        "support_digest": _digest(rows),
        "source_skill_inventory_digest": _digest(normalized_skills),
        "epistemic_status": "provisional_experimental_composition",
        "context_transfer_protocol_digest": (
            protocol.get("protocol_digest") if protocol is not None else None),
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    return {**semantic_result, "selection_digest": _digest(semantic_result)}
