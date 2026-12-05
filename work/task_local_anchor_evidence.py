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
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from work.negative_guidance_intervention import digest


ANCHOR_EVIDENCE_SCHEMA = "sentientos.task_local_anchor_evidence:v1"
ANCHOR_CONDITION_DESCRIPTOR_SCHEMA = (
    "sentientos.task_local_anchor_condition_descriptor:v1")
TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE = (
    "Use this arithmetic procedure on the current-task examples: choose two "
    "examples with different inputs and calculate multiplier = (second "
    "output - first output) / (second input - first input). If the result is "
    "not an integer, abstain on every target. Calculate offset = first "
    "output - multiplier * first input. Check that this multiplier and offset "
    "reproduce every current-task example. If any example does not fit, set "
    "inferred_relation to null and abstain on every target. Otherwise "
    "calculate each target as multiplier * input + offset and check the "
    "arithmetic before returning the answer vector.")
TASK_LOCAL_ANCHOR_RELATION_CARD_COMPARISON = (
    "same_verified_anchors_with_or_without_deterministic_local_relation_and_coverage_card")
MIN_TASK_LOCAL_ANCHORS = 3


def build_task_local_anchor_relation_card(examples: object) -> dict[str, Any]:
    """Derive a bounded exact-affine candidate and its observed input span."""
    if not isinstance(examples, list) or len(examples) < MIN_TASK_LOCAL_ANCHORS:
        raise ValueError("task_anchor_relation_card_examples_invalid")
    pairs: list[tuple[int, int]] = []
    for row in examples:
        if (not isinstance(row, Mapping)
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int):
            raise ValueError("task_anchor_relation_card_examples_invalid")
        pairs.append((row["input"], row["output"]))
    ordered = sorted(pairs)
    x1, y1 = ordered[0]
    x2, y2 = next(((x, y) for x, y in ordered[1:] if x != x1), (x1, y1))
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 or dy % dx:
        raise ValueError("task_anchor_relation_card_not_exact_integer_affine")
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    if (len({x for x, _ in ordered}) < MIN_TASK_LOCAL_ANCHORS
            or any(y != multiplier * x + offset for x, y in ordered)):
        raise ValueError("task_anchor_relation_card_not_exact_integer_affine")
    input_min = min(x for x, _ in ordered)
    input_max = max(x for x, _ in ordered)
    text = (
        "Deterministic relation card from the verified current-task examples: "
        f"the exact integer affine candidate is y = {multiplier} * x + {offset}. "
        f"It matches every listed example and is supported only for inputs in "
        f"the closed interval [{input_min}, {input_max}]. Use it only for "
        "targets inside that interval. Return null for targets outside the "
        "interval; if any target is outside it, set inferred_relation to null. "
        "Do not extrapolate beyond the verified examples.")
    return {
        "multiplier": multiplier,
        "offset": offset,
        "input_min": input_min,
        "input_max": input_max,
        "prompt_text": text,
    }


MAX_TASK_LOCAL_ANCHORS = 16
MAX_TASK_VALUE_ABS = 1_000_000
_TASK_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_VERIFICATION_SEAL = object()
_PLAN_BOUND_VERIFICATION_SEAL = object()


def task_local_anchor_response_schema(probe_count: int) -> dict[str, Any]:
    """Return the canonical governed JSON schema for a paired task cohort."""
    if type(probe_count) is not int or not 2 <= probe_count <= 16:
        raise ValueError("task_anchor_response_probe_count_invalid")
    return {
        "type": "object",
        "required": ["answers", "inferred_relation"],
        "additionalProperties": False,
        "properties": {
            "answers": {
                "type": "array",
                "minItems": probe_count,
                "maxItems": probe_count,
                "items": {"anyOf": [
                    {"type": "integer"}, {"type": "null"}]},
            },
            "inferred_relation": {"anyOf": [
                {"type": "null"},
                {"type": "object", "required": ["multiplier", "offset"],
                    "additionalProperties": False,
                    "properties": {
                        "multiplier": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                        "offset": {"type": "integer",
                            "minimum": -1_000_000, "maximum": 1_000_000},
                    }},
            ]},
        },
    }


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


@dataclass(frozen=True)
class PlanBoundTaskAnchorEvidence:
    """Digest-bound anchors whose truth was not replayed against the oracle."""

    task_digest: str
    evidence_digest: str
    examples: tuple[tuple[int, int], ...]
    verification_posture: str = (
        "preflight_envelope_digest_bound_no_oracle_replay")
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
    expected_posture = (
        "salted_private_oracle_commitment:v1" if contract_version == 1 else
        "salted_private_oracle_commitment:v2")
    if descriptor.get("task_digest_posture") != expected_posture:
        raise ValueError("task_anchor_objective_task_commitment_posture_invalid")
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
    if history_inputs.intersection(probes):
        raise ValueError("task_anchor_history_query_input_overlap")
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


def verify_plan_bound_task_local_anchor_evidence(*, envelope: Mapping[str, Any],
        expected_task_digest: str, expected_evidence_digest: str,
        history_positive_pairs: Sequence[tuple[int, int]],
        query_inputs: Sequence[int]) -> PlanBoundTaskAnchorEvidence:
    """Check a plan-bound anchor envelope without accessing its task oracle.

    This validates integrity and disjointness only. The returned evidence
    object makes the weaker trust posture explicit to downstream gates.
    """
    required_fields = {
        "schema_version", "source_task_digest", "anchor_count",
        "anchor_examples", "evidence_provenance", "anchor_evidence_digest",
    }
    if (not isinstance(envelope, Mapping)
            or set(envelope) != required_fields
            or not isinstance(expected_task_digest, str)
            or _TASK_DIGEST.fullmatch(expected_task_digest) is None
            or not isinstance(expected_evidence_digest, str)
            or _TASK_DIGEST.fullmatch(expected_evidence_digest) is None
            or envelope.get("schema_version") != ANCHOR_EVIDENCE_SCHEMA
            or envelope.get("source_task_digest") != expected_task_digest
            or envelope.get("anchor_evidence_digest") != expected_evidence_digest
            or envelope.get("evidence_provenance") !=
                "deterministic_fixture_oracle_not_physical_measurement"):
        raise ValueError("task_anchor_plan_binding_invalid")
    rows = envelope.get("anchor_examples")
    if (not isinstance(rows, list)
            or not MIN_TASK_LOCAL_ANCHORS <= len(rows) <= MAX_TASK_LOCAL_ANCHORS
            or envelope.get("anchor_count") != len(rows)
            or any(not isinstance(row, Mapping)
                or set(row) != {"input", "output"}
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int
                or abs(row["input"]) > MAX_TASK_VALUE_ABS
                or abs(row["output"]) > MAX_TASK_VALUE_ABS
                for row in rows)):
        raise ValueError("task_anchor_plan_examples_invalid")
    semantic = {key: value for key, value in envelope.items()
        if key != "anchor_evidence_digest"}
    if digest(semantic) != expected_evidence_digest:
        raise ValueError("task_anchor_plan_digest_mismatch")
    examples = tuple((row["input"], row["output"]) for row in rows)
    anchor_inputs = [probe for probe, _answer in examples]
    history = _normalize_pairs(history_positive_pairs,
        code="task_anchor_history_pairs_invalid")
    probes = _normalize_inputs(query_inputs,
        code="task_anchor_query_inputs_invalid")
    history_inputs = {probe for probe, _answer in history}
    if (len(set(anchor_inputs)) != len(anchor_inputs)
            or history_inputs.intersection(anchor_inputs)
            or set(probes).intersection(anchor_inputs)
            or history_inputs.intersection(probes)):
        raise ValueError("task_anchor_plan_input_overlap")
    return PlanBoundTaskAnchorEvidence(
        task_digest=expected_task_digest,
        evidence_digest=expected_evidence_digest,
        examples=examples,
        _verification_seal=_PLAN_BOUND_VERIFICATION_SEAL)


def build_anchor_conditioned_task_descriptor(*, task: ObjectiveTaskOracle,
        envelope: Mapping[str, Any],
        history_positive_pairs: Sequence[tuple[int, int]]) -> dict[str, Any]:
    """Freeze the model-visible history and current-task anchors for one task.

    The descriptor exposes only verified historical positives, the exact
    verified anchor examples, and query inputs. It carries commitments and
    prompt text, never the private mapping, nonce, or held-out answers.
    """
    verified = verify_task_local_anchor_evidence(envelope=envelope, task=task,
        history_positive_pairs=history_positive_pairs)
    history_pairs = _normalize_pairs(history_positive_pairs,
        code="task_anchor_history_pairs_invalid")
    if len({probe for probe, _ in history_pairs}) < 3:
        raise ValueError("task_anchor_history_support_insufficient")
    descriptor = task.public_descriptor()
    if not isinstance(descriptor, Mapping):
        raise ValueError("task_anchor_objective_task_descriptor_invalid")
    probes = _normalize_inputs(descriptor.get("probe_inputs"),
        code="task_anchor_objective_task_probes_invalid")
    if {probe for probe, _ in history_pairs}.intersection(probes):
        raise ValueError("task_anchor_history_query_input_overlap")
    history_rows = [
        {"input": probe, "output": output}
        for probe, output in history_pairs]
    anchor_rows = [
        {"input": probe, "output": output}
        for probe, output in verified.examples]
    question = (
        "Predict outputs for the target inputs using the historical examples "
        "and current-task examples below. Historical examples are prior task "
        "evidence and may not describe the current task. Treat current-task "
        "examples as direct evidence about this task. Infer an integer affine "
        "relation only if one relation fits every current-task example. If "
        "they conflict with one another, return a null relation and abstain "
        "on every target. If history conflicts with current-task evidence, "
        "do not force the historical rule onto this task. Check each proposed "
        "answer against the inferred relation before responding.\n"
        "Historical positive examples: " + json.dumps(history_rows,
            sort_keys=True, separators=(",", ":")) + "\n"
        "Current-task verified examples: " + json.dumps(anchor_rows,
            sort_keys=True, separators=(",", ":")) + "\n"
        "Target inputs: " + json.dumps(probes, separators=(",", ":")))
    answer_format = (
        'Exactly one JSON object: {"answers": [<integer-or-null>, ...], '
        '"inferred_relation": {"multiplier": <integer>, '
        '"offset": <integer>} or null. Do not include an explanation, '
        'markdown, or any other text.')
    semantic = {
        "schema_version": ANCHOR_CONDITION_DESCRIPTOR_SCHEMA,
        "task_digest": verified.task_digest,
        "task_digest_posture": descriptor.get("task_digest_posture"),
        "anchor_evidence_digest": verified.evidence_digest,
        "anchor_examples": anchor_rows,
        "history_positive_examples": history_rows,
        "probe_inputs": probes,
        "question": question,
        "answer_format": answer_format,
    }
    if (not isinstance(semantic["task_digest_posture"], str)
            or "nonce" in question.lower()
            or any(key in semantic for key in (
                "multiplier", "offset", "expected_probe_outputs",
                "answer_key", "held_out_answers"))):
        raise ValueError("task_anchor_condition_descriptor_privacy_invalid")
    semantic["task_prompt_component_digest"] = digest({
        "task_digest": semantic["task_digest"],
        "anchor_evidence_digest": semantic["anchor_evidence_digest"],
        "question": question,
        "answer_format": answer_format,
    })
    semantic["descriptor_digest"] = digest(semantic)
    return semantic


def verify_anchor_conditioned_task_descriptor(*, descriptor: Mapping[str, Any],
        task: ObjectiveTaskOracle,
        envelope: Mapping[str, Any],
        history_positive_pairs: Sequence[tuple[int, int]]) -> str:
    """Rebuild a frozen prompt descriptor and return its verified digest."""
    if not isinstance(descriptor, Mapping):
        raise ValueError("task_anchor_condition_descriptor_invalid")
    expected = build_anchor_conditioned_task_descriptor(task=task,
        envelope=envelope, history_positive_pairs=history_positive_pairs)
    if dict(descriptor) != expected:
        raise ValueError("task_anchor_condition_descriptor_replay_mismatch")
    return expected["descriptor_digest"]


def is_verified_task_local_anchor_evidence(value: object) -> bool:
    """Check that the evidence object came through this module's replay path."""
    return (isinstance(value, VerifiedTaskAnchorEvidence)
        and value._verification_seal is _VERIFICATION_SEAL)


def is_plan_bound_task_local_anchor_evidence(value: object) -> bool:
    """Check for structural plan-envelope verification, without oracle proof."""
    return (isinstance(value, PlanBoundTaskAnchorEvidence)
        and value._verification_seal is _PLAN_BOUND_VERIFICATION_SEAL)
