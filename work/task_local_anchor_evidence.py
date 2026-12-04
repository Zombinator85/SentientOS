"""Task-plan-bound anchor evidence for offline cognition experiments.

This module derives current-task examples from the private deterministic
objective-task oracle, then replays them against that task's salted public
commitment before returning a count-gate input. It does not read held-out
answers, invoke a model, or connect to resident response flow. The returned
anchor pairs are intended as private plan material until explicitly included
in a model-facing task descriptor.
"""
from __future__ import annotations

import re
import secrets
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from work.negative_guidance_intervention import digest


ANCHOR_EVIDENCE_SCHEMA = "sentientos.task_local_anchor_evidence:v1"
MIN_TASK_LOCAL_ANCHORS = 3
MAX_TASK_LOCAL_ANCHORS = 16
MAX_TASK_VALUE_ABS = 1_000_000
_TASK_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_VERIFICATION_SEAL = object()


class ObjectiveTaskOracle(Protocol):
    """Private synthetic task interface needed to build/replay anchors."""

    def specification(self) -> dict[str, Any]: ...

    def public_descriptor(self) -> dict[str, Any]: ...


@dataclass(frozen=True)
class PiecewiseShiftObjectiveTask:
    """Salted synthetic affine task with an optional predeclared regime shift."""

    multiplier: int
    offset: int
    probe_inputs: tuple[int, ...]
    shift_start: int | None = None
    shift_delta: int = 0
    commitment_nonce: str = field(
        default_factory=lambda: secrets.token_hex(32), repr=False)
    response_contract_version: int = 1

    def specification(self) -> dict[str, Any]:
        if (type(self.multiplier) is not int
                or type(self.offset) is not int
                or abs(self.multiplier) > MAX_TASK_VALUE_ABS
                or abs(self.offset) > MAX_TASK_VALUE_ABS
                or not isinstance(self.probe_inputs, tuple)
                or not self.probe_inputs
                or any(type(value) is not int
                    or abs(value) > MAX_TASK_VALUE_ABS
                    for value in self.probe_inputs)
                or len(set(self.probe_inputs)) != len(self.probe_inputs)
                or (self.shift_start is not None
                    and (type(self.shift_start) is not int
                        or abs(self.shift_start) > MAX_TASK_VALUE_ABS))
                or type(self.shift_delta) is not int
                or abs(self.shift_delta) > MAX_TASK_VALUE_ABS
                or (self.shift_start is None and self.shift_delta != 0)
                or (self.shift_start is not None and self.shift_delta == 0)
                or type(self.response_contract_version) is not int
                or self.response_contract_version != 1
                or not isinstance(self.commitment_nonce, str)
                or re.fullmatch(r"[0-9a-f]{64}", self.commitment_nonce) is None):
            raise ValueError("piecewise_shift_task_invalid")
        return {
            "schema_version": "sentientos.piecewise_shift_prediction_task:v1",
            "multiplier": self.multiplier,
            "offset": self.offset,
            "probe_inputs": list(self.probe_inputs),
            "shift_start": self.shift_start,
            "shift_delta": self.shift_delta,
            "oracle_scope": "deterministic_fixture_not_physical_measurement",
        }

    def output_for(self, value: int) -> int:
        result = self.multiplier * value + self.offset
        if self.shift_start is not None and value >= self.shift_start:
            result += self.shift_delta
        return result

    def public_descriptor(self) -> dict[str, Any]:
        specification = self.specification()
        return {
            "task_digest": digest({
                "schema_version": "sentientos.objective_task_commitment:v1",
                "task": specification,
                "nonce": self.commitment_nonce,
            }),
            "task_digest_posture": "salted_private_oracle_commitment:v1",
            "probe_inputs": list(self.probe_inputs),
        }


@dataclass(frozen=True)
class VerifiedTaskAnchorEvidence:
    task_digest: str
    evidence_digest: str
    examples: tuple[tuple[int, int], ...]
    verification_posture: str = (
        "recomputed_from_salted_objective_task_oracle")
    _verification_seal: object = field(default=None, repr=False, compare=False)


def _normalize_inputs(value: object, *, code: str) -> list[int]:
    if (not isinstance(value, (list, tuple))
            or any(type(item) is not int or abs(item) > MAX_TASK_VALUE_ABS
                for item in value)
            or len(set(value)) != len(value)):
        raise ValueError(code)
    return list(value)


def _normalize_pairs(value: object, *, code: str) -> list[tuple[int, int]]:
    if (not isinstance(value, (list, tuple))
            or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(item) is not int or abs(item) > MAX_TASK_VALUE_ABS
                    for item in pair)
                for pair in value)):
        raise ValueError(code)
    return [(pair[0], pair[1]) for pair in value]


def _task_bindings(task: ObjectiveTaskOracle) -> tuple[
        dict[str, Any], str, int, int, list[int]]:
    specification = task.specification()
    descriptor = task.public_descriptor()
    if (not isinstance(specification, Mapping)
            or not isinstance(descriptor, Mapping)
            or not isinstance(descriptor.get("task_digest"), str)
            or _TASK_DIGEST.fullmatch(descriptor["task_digest"]) is None
            or type(specification.get("multiplier")) is not int
            or type(specification.get("offset")) is not int
            or abs(specification["multiplier"]) > MAX_TASK_VALUE_ABS
            or abs(specification["offset"]) > MAX_TASK_VALUE_ABS):
        raise ValueError("task_anchor_objective_task_binding_invalid")
    nonce = getattr(task, "commitment_nonce", None)
    contract_version = getattr(task, "response_contract_version", None)
    if (not isinstance(nonce, str)
            or re.fullmatch(r"[0-9a-f]{64}", nonce) is None
            or type(contract_version) is not int
            or contract_version not in (1, 2)):
        raise ValueError("task_anchor_objective_task_commitment_invalid")
    commitment = {
        "schema_version": (
            "sentientos.objective_task_commitment:v1"
            if contract_version == 1 else
            "sentientos.objective_task_commitment:v2"),
        "task": dict(specification),
        "nonce": nonce,
    }
    if contract_version == 2:
        response_schema = descriptor.get("response_schema_version")
        if not isinstance(response_schema, str) or not response_schema:
            raise ValueError("task_anchor_objective_task_commitment_invalid")
        commitment["response_schema_version"] = response_schema
    if digest(commitment) != descriptor["task_digest"]:
        raise ValueError("task_anchor_objective_task_commitment_mismatch")
    probes = specification.get("probe_inputs")
    probe_inputs = _normalize_inputs(probes,
        code="task_anchor_objective_task_probes_invalid")
    if not probe_inputs:
        raise ValueError("task_anchor_objective_task_probes_invalid")
    if descriptor.get("probe_inputs") != probes:
        raise ValueError("task_anchor_objective_task_probe_binding_invalid")
    return (dict(specification), descriptor["task_digest"],
        specification["multiplier"], specification["offset"], probe_inputs)


def build_task_local_anchor_evidence(*, task: ObjectiveTaskOracle,
        anchor_inputs: Sequence[int],
        history_positive_pairs: Sequence[tuple[int, int]]) -> dict[str, Any]:
    """Create a digest-bound anchor envelope from a deterministic task oracle.

    The cohort plan must retain this envelope's digest. Historical positive
    pairs must already have been resolved and verified by their source reader;
    this function checks input disjointness but does not reverify their receipts.
    """
    specification, task_digest, multiplier, offset, probes = _task_bindings(task)
    anchors = _normalize_inputs(anchor_inputs,
        code="task_anchor_inputs_invalid")
    if not MIN_TASK_LOCAL_ANCHORS <= len(anchors) <= MAX_TASK_LOCAL_ANCHORS:
        raise ValueError("task_anchor_count_invalid")
    history_pairs = _normalize_pairs(history_positive_pairs,
        code="task_anchor_history_pairs_invalid")
    history_inputs = {probe for probe, _ in history_pairs}
    if history_inputs.intersection(anchors):
        raise ValueError("task_anchor_history_input_overlap")
    if set(probes).intersection(anchors):
        raise ValueError("task_anchor_query_input_overlap")
    output_for = getattr(task, "output_for", None)
    examples = []
    for probe in anchors:
        answer = (output_for(probe) if callable(output_for)
            else multiplier * probe + offset)
        if type(answer) is not int or abs(answer) > MAX_TASK_VALUE_ABS:
            raise ValueError("task_anchor_oracle_output_invalid")
        examples.append({"input": probe, "output": answer})
    semantic = {
        "schema_version": ANCHOR_EVIDENCE_SCHEMA,
        "source_task_digest": task_digest,
        "anchor_count": len(examples),
        "anchor_examples": examples,
        "evidence_provenance": (
            "deterministic_fixture_oracle_not_physical_measurement"),
    }
    # Touch the specification binding here as an explicit guard against task
    # objects whose descriptor and oracle are not a coherent objective task.
    if specification.get("probe_inputs") != probes:
        raise ValueError("task_anchor_objective_task_probe_binding_invalid")
    return {**semantic, "anchor_evidence_digest": digest(semantic)}


def verify_task_local_anchor_evidence(*, envelope: Mapping[str, Any],
        task: ObjectiveTaskOracle,
        history_positive_pairs: Sequence[tuple[int, int]]) -> VerifiedTaskAnchorEvidence:
    """Recompute anchors from the committed task before gate evaluation."""
    if not isinstance(envelope, Mapping):
        raise ValueError("task_anchor_envelope_invalid")
    rows = envelope.get("anchor_examples")
    if (not isinstance(rows, list)
            or any(not isinstance(row, Mapping)
                or set(row) != {"input", "output"}
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int
                for row in rows)):
        raise ValueError("task_anchor_envelope_examples_invalid")
    normalized = [(row["input"], row["output"]) for row in rows]
    inputs = [probe for probe, _ in normalized]
    expected = build_task_local_anchor_evidence(task=task,
        anchor_inputs=inputs, history_positive_pairs=history_positive_pairs)
    if dict(envelope) != expected:
        raise ValueError("task_anchor_envelope_replay_mismatch")
    return VerifiedTaskAnchorEvidence(
        task_digest=expected["source_task_digest"],
        evidence_digest=expected["anchor_evidence_digest"],
        examples=tuple(normalized),
        _verification_seal=_VERIFICATION_SEAL)


def is_verified_task_local_anchor_evidence(value: object) -> bool:
    """Check that the evidence object came through this module's replay path."""
    return (isinstance(value, VerifiedTaskAnchorEvidence)
        and value._verification_seal is _VERIFICATION_SEAL)
