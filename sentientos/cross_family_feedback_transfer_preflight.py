"""Frozen, answer-free prompt-pair preflight for cross-family feedback use.

This module binds a reverified source-feedback applicability proof to a fresh
registered target and creates two otherwise-identical candidate-only prompts.
It does not run inference, score outcomes, or establish transfer.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.objective_task_family_registry import (
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
)
from sentientos.resident_developmental_cognition import (
    _cross_family_feedback_applicability_prompt_projection,
)


_SCHEMA = "sentientos.cross_family_feedback_transfer_preflight:v2"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_REVISION = re.compile(r"[0-9a-f]{40}\Z")
_CONTEXT_ID = re.compile(r"ctx_[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


def _canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _source_inputs_for_proof(history: object, proof: Mapping[str, Any]
        ) -> tuple[set[int], set[str]]:
    bindings = proof.get("source_record_bindings")
    if not isinstance(history, (list, tuple)) or not isinstance(bindings, list):
        raise ValueError("cross_family_preflight_source_history_invalid")
    expected: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    for item in bindings:
        if (not isinstance(item, Mapping)
                or not all(isinstance(item.get(key), str) and item.get(key)
                    for key in ("record_id", "record_digest", "source_fact_id"))):
            raise ValueError("cross_family_preflight_source_bindings_invalid")
        key = (item["record_id"], item["record_digest"], item["source_fact_id"])
        if key in expected:
            raise ValueError("cross_family_preflight_source_bindings_invalid")
        expected[key] = item
    found: set[tuple[str, str, str]] = set()
    source_inputs: set[int] = set()
    source_task_digests: set[str] = set()
    for packet in history:
        if not isinstance(packet, Mapping):
            raise ValueError("cross_family_preflight_source_history_invalid")
        record_id = packet.get("record_id")
        record_digest = packet.get("record_digest")
        experiences = packet.get("task_relevant_experience")
        if (not isinstance(record_id, str) or not isinstance(record_digest, str)
                or not isinstance(experiences, (list, tuple))):
            continue
        for experience in experiences:
            if not isinstance(experience, Mapping):
                raise ValueError("cross_family_preflight_source_history_invalid")
            fact_id = experience.get("source_fact_id")
            if not isinstance(fact_id, str):
                continue
            key = (record_id, record_digest, fact_id)
            binding = expected.get(key)
            if binding is None:
                continue
            rows = experience.get("source_feedback_examples")
            if (experience.get("task_family_id") != "integer_affine_prediction"
                    or not isinstance(rows, (list, tuple)) or not rows):
                raise ValueError("cross_family_preflight_source_feedback_invalid")
            found.add(key)
            source_task_digests.add(binding["source_task_digest"])
            for row in rows:
                if (not isinstance(row, Mapping)
                        or type(row.get("probe_input")) is not int
                        or type(row.get("source_feedback_answer")) is not int
                        or row.get("source_feedback_digest")
                            != binding["source_feedback_digest"]):
                    raise ValueError("cross_family_preflight_source_feedback_invalid")
                source_inputs.add(row["probe_input"])
    if found != set(expected):
        raise ValueError("cross_family_preflight_source_binding_missing")
    return source_inputs, source_task_digests


def make_cross_family_feedback_transfer_preflight(*, history: object,
        target_task_descriptor: object, proof: object,
        target_probe_inputs: Sequence[int], protocol_id: str,
        protocol_digest: str, implementation_revision: str,
        implementation_source_digest: str) -> dict[str, Any]:
    """Freeze an answer-free present/withheld prompt pair for one target.

    The supplied history remains in evaluator/owner custody. Both generated
    prompts contain the same task and probes; only the verified proof
    projection differs. Target answers and source examples are never emitted.
    """
    if (not isinstance(protocol_id, str)
            or _IDENTIFIER.fullmatch(protocol_id) is None
            or not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None
            or not isinstance(implementation_revision, str)
            or _REVISION.fullmatch(implementation_revision) is None
            or not isinstance(implementation_source_digest, str)
            or _DIGEST.fullmatch(implementation_source_digest) is None
            or not isinstance(target_probe_inputs, Sequence)
            or isinstance(target_probe_inputs, (str, bytes))
            or not 1 <= len(target_probe_inputs) <= 16
            or any(type(value) is not int for value in target_probe_inputs)
            or len(set(target_probe_inputs)) != len(target_probe_inputs)):
        raise ValueError("cross_family_preflight_input_invalid")
    projection = _cross_family_feedback_applicability_prompt_projection(
        history=history, target_task_descriptor=target_task_descriptor,
        proof=proof)
    if (projection is None or not isinstance(target_task_descriptor, Mapping)
            or not isinstance(proof, Mapping)):
        raise ValueError("cross_family_preflight_proof_invalid")
    family_id = target_task_descriptor.get("task_family_id")
    task_digest = target_task_descriptor.get("task_digest")
    target_context_id = target_task_descriptor.get("recurrence_context_id")
    if (not isinstance(family_id, str) or not isinstance(task_digest, str)
            or not isinstance(target_context_id, str)
            or _CONTEXT_ID.fullmatch(target_context_id) is None
            or target_task_descriptor.get("recurrence_context_status") != "stable"
            or projection.get("target_task_family_id") != family_id
            or projection.get("target_task_digest") != task_digest):
        raise ValueError("cross_family_preflight_target_binding_invalid")
    allowed_ranges = FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES.get(family_id, ())
    if (not allowed_ranges or any(not any(low <= value <= high
            for low, high in allowed_ranges) for value in target_probe_inputs)):
        raise ValueError("cross_family_preflight_target_probe_out_of_range")
    source_inputs, source_task_digests = _source_inputs_for_proof(history, proof)
    source_context_ids = {
        binding["source_recurrence_context_id"]
        for binding in proof["source_record_bindings"]
    }
    if (task_digest in source_task_digests
            or target_context_id in source_context_ids
            or set(target_probe_inputs) & source_inputs):
        raise ValueError("cross_family_preflight_source_target_overlap")

    task = {
        "task_family_id": family_id,
        "task_digest": task_digest,
        "probe_inputs": list(target_probe_inputs),
    }
    common = {
        "schema_version": "sentientos.cross_family_feedback_target_prompt:v1",
        "instruction": (
            "Return one integer prediction for each target probe in order. "
            "Use the supplied candidate relation only as a fallible prediction. "
            "If no candidate relation is supplied, abstain."),
        "target_task": task,
    }
    prompt_present = _canonical({**common,
        "candidate_applicability": projection}).decode("utf-8")
    prompt_withheld = _canonical({**common,
        "candidate_applicability": None}).decode("utf-8")
    source_bindings = proof.get("source_record_bindings")
    candidate_selection_work = proof.get("candidate_selection_work")
    if (not isinstance(source_bindings, list)
            or not isinstance(candidate_selection_work, Mapping)):
        raise ValueError("cross_family_preflight_source_bindings_invalid")
    prompt_pair = [
        {"condition_id": "cross_family_feedback_present",
            "prompt": prompt_present, "prompt_digest": _digest(prompt_present),
            "candidate_projection_digest": _digest(projection)},
        {"condition_id": "cross_family_feedback_withheld",
            "prompt": prompt_withheld, "prompt_digest": _digest(prompt_withheld),
            "candidate_projection_digest": None},
    ]
    body = {
        "schema_version": _SCHEMA,
        "protocol_id": protocol_id,
        "protocol_digest": protocol_digest,
        "implementation_revision": implementation_revision,
        "implementation_source_digest": implementation_source_digest,
        "target_task_family_id": family_id,
        "target_task_digest": task_digest,
        "target_recurrence_context_id": target_context_id,
        "target_recurrence_context_status": "stable",
        "target_probe_inputs": list(target_probe_inputs),
        "target_probe_set_digest": _digest(list(target_probe_inputs)),
        "source_proof_digest": proof.get("proof_digest"),
        "source_record_bindings_digest": _digest(source_bindings),
        "source_record_count": len(source_bindings),
        "source_feedback_observation_count": proof.get(
            "source_feedback_observation_count"),
        "supporting_distinct_input_count": proof.get(
            "supporting_distinct_input_count"),
        "candidate_selection_work": dict(candidate_selection_work),
        "candidate_selection_work_digest": _digest(
            dict(candidate_selection_work)),
        "source_target_probe_overlap_count": 0,
        "prompt_pair": prompt_pair,
        "source_answers_included": False,
        "target_answers_included": False,
        "held_out_transfer_evaluated": False,
        "model_inference_performed": False,
        "candidate_selection_cost_status": "bounded_deterministic_counts_recorded",
        "learning_established": False,
        "authority": False,
    }
    return {**body, "preflight_digest": _digest(body)}


def verify_cross_family_feedback_transfer_preflight(*, preflight: object,
        history: object, target_task_descriptor: object, proof: object,
        target_probe_inputs: Sequence[int], protocol_id: str,
        protocol_digest: str, implementation_revision: str,
        implementation_source_digest: str) -> dict[str, Any]:
    """Rebuild the frozen pair and reject any changed source or prompt field."""
    if not isinstance(preflight, Mapping):
        raise ValueError("cross_family_preflight_artifact_invalid")
    rebuilt = make_cross_family_feedback_transfer_preflight(
        history=history, target_task_descriptor=target_task_descriptor,
        proof=proof, target_probe_inputs=target_probe_inputs,
        protocol_id=protocol_id, protocol_digest=protocol_digest,
        implementation_revision=implementation_revision,
        implementation_source_digest=implementation_source_digest)
    if dict(preflight) != rebuilt:
        raise ValueError("cross_family_preflight_artifact_mismatch")
    return rebuilt
