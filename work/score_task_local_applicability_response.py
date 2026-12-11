"""Score a task-local applicability response after its gate is committed.

Candidate extraction is answer-key-blind. The scoring entry point verifies the
frozen gate receipt before consulting the private task oracle for held-out
answers. It stores only counts and digests, never model answers or key values.
This is experimental tooling; it does not invoke models or enter resident flow.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sentientos.governed_local_model_invocation import validate_receipt
from sentientos.local_model_authority import digest_payload
from work.negative_guidance_intervention import digest
from work.task_local_anchor_evidence import (
    ObjectiveTaskOracle,
    VerifiedTaskAnchorEvidence,
    build_anchor_conditioned_task_descriptor,
    is_verified_task_local_anchor_evidence,
    verify_task_local_anchor_evidence,
)
from work.task_local_relation_applicability_gate import (
    assess_verified_task_local_applicability,
    verify_frozen_task_local_decision,
)
from work.prepare_task_local_applicability_preflight import (
    verify_task_local_applicability_source_bindings,
)


MAX_RESPONSE_BYTES = 4096
MAX_QUERY_COUNT = 16
MAX_VALUE_ABS = 1_000_000
GATE_PASS_STATUS = "candidate_fits_available_evidence_shadow_only"
GATE_DECISION_RECORD_SCHEMA = "sentientos.task_local_gate_decision_record:v2"
_TASK_LOCAL_HISTORY_EVIDENCE_SEAL = object()
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_CONDITION_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_OPTIONAL_PREFIX_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{64}\Z")
_RECEIPT_METADATA_FIELDS = {
    "request_id", "request_digest", "raw_prompt_stored",
    "ephemeral_prompt_handling",
}


def summarize_anchor_span_coverage(*, anchor_pairs: object,
        query_inputs: object) -> dict[str, Any]:
    """Count queries inside the verified anchors' closed input interval.

    This is a necessary condition for interpolation in one-dimensional input
    space, not evidence that no hidden regime change lies between anchors.
    """
    if (not isinstance(anchor_pairs, (list, tuple)) or not anchor_pairs
            or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                or type(pair[0]) is not int or type(pair[1]) is not int
                for pair in anchor_pairs)
            or not isinstance(query_inputs, Sequence)
            or isinstance(query_inputs, (str, bytes))
            or not query_inputs
            or any(type(value) is not int for value in query_inputs)
            or len(set(query_inputs)) != len(query_inputs)):
        raise ValueError("task_local_query_coverage_input_invalid")
    anchor_inputs = [pair[0] for pair in anchor_pairs]
    if len(set(anchor_inputs)) != len(anchor_inputs):
        raise ValueError("task_local_query_coverage_duplicate_anchor_input")
    lower, upper = min(anchor_inputs), max(anchor_inputs)
    inside = sum(lower <= value <= upper for value in query_inputs)
    outside = len(query_inputs) - inside
    semantic = {
        "schema_version": "sentientos.task_local_query_coverage:v1",
        "query_count": len(query_inputs),
        "query_input_digest": digest({"query_inputs": list(query_inputs)}),
        "anchor_count": len(anchor_pairs),
        "anchor_input_digest": digest({"anchor_inputs": anchor_inputs}),
        "inside_anchor_span_count": inside,
        "outside_anchor_span_count": outside,
        "all_queries_inside_anchor_span": outside == 0,
        "coverage_posture": (
            "within_observed_anchor_span_only" if outside == 0 else
            "query_extrapolates_beyond_observed_anchor_span"),
        "hidden_change_between_anchors_ruled_out": False,
        "authority": False,
    }
    return {**semantic, "coverage_digest": digest(semantic)}


@dataclass(frozen=True)
class VerifiedTaskLocalCondition:
    """One condition reconstructed from the source-verified public plan."""

    plan_digest: str
    condition_id: str
    task_digest: str
    anchor_evidence_digest: str
    probe_inputs: tuple[int, ...]
    query_commitment_digest: str
    task_descriptor_digest: str
    task_prompt_component_digest: str
    _verification_seal: object = field(
        default=None, repr=False, compare=False)


@dataclass(frozen=True)
class VerifiedTaskLocalHistoryEvidence:
    """History support reconstructed from a verified public preflight plan."""

    plan_digest: str
    evidence_digest: str
    examples: tuple[tuple[int, int], ...]
    conditions: tuple[VerifiedTaskLocalCondition, ...]
    _verification_seal: object = field(
        default=None, repr=False, compare=False)


def is_verified_task_local_history_evidence(value: object) -> bool:
    return (isinstance(value, VerifiedTaskLocalHistoryEvidence)
        and value._verification_seal is _TASK_LOCAL_HISTORY_EVIDENCE_SEAL)


def is_verified_task_local_condition(value: object) -> bool:
    return (isinstance(value, VerifiedTaskLocalCondition)
        and value._verification_seal is _TASK_LOCAL_HISTORY_EVIDENCE_SEAL)


def verify_frozen_task_local_history_evidence(*, plan: object,
        expected_plan_digest: str,
        repository_root: str | Path) -> VerifiedTaskLocalHistoryEvidence:
    """Verify history pairs using the frozen public plan, without its key."""
    if (not isinstance(plan, Mapping)
            or not isinstance(expected_plan_digest, str)
            or not _matches_digest(expected_plan_digest,
                str(plan.get("preflight_plan_digest", "")))
            or plan.get("schema_version") !=
                "sentientos.task_local_applicability_preflight:v1"
            or plan.get("model_inference") is not False
            or plan.get("authority") is not False):
        raise ValueError("task_local_history_plan_invalid")
    verify_task_local_applicability_source_bindings(
        plan=dict(plan), repository_root=repository_root)
    rows = plan.get("history_positive_examples")
    if (not isinstance(rows, list)
            or any(not isinstance(row, Mapping)
                or set(row) != {"input", "output"}
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int
                or abs(row["input"]) > MAX_VALUE_ABS
                or abs(row["output"]) > MAX_VALUE_ABS
                for row in rows)):
        raise ValueError("task_local_history_plan_examples_invalid")
    examples = tuple((row["input"], row["output"]) for row in rows)
    evidence_digest = _synthetic_history_pairs_digest(examples)
    if not _matches_digest(plan.get("history_evidence_digest"),
            evidence_digest):
        raise ValueError("task_local_history_plan_digest_mismatch")
    conditions = plan.get("conditions")
    condition_ids = ([condition.get("condition_id")
        for condition in conditions if isinstance(condition, Mapping)]
        if isinstance(conditions, list) else [])
    if (not isinstance(conditions, list) or not conditions
            or plan.get("condition_order") != condition_ids
            or any(not isinstance(condition_id, str)
                for condition_id in condition_ids)
            or len(set(condition_ids)) != len(condition_ids)
            or any(not isinstance(condition, Mapping)
                or condition.get("history_evidence_digest") !=
                    plan["history_evidence_digest"]
                or not isinstance(condition.get("task_descriptor"), Mapping)
                or condition["task_descriptor"].get(
                    "history_positive_examples") != rows
                for condition in conditions)):
        raise ValueError("task_local_history_plan_condition_binding_mismatch")
    verified_conditions: list[VerifiedTaskLocalCondition] = []
    for condition in conditions:
        descriptor = condition["task_descriptor"]
        probes = _probe_vector(descriptor.get("probe_inputs"))
        descriptor_body = {key: value for key, value in descriptor.items()
            if key != "descriptor_digest"}
        prompt_digest = digest({
            "task_digest": descriptor.get("task_digest"),
            "anchor_evidence_digest": descriptor.get(
                "anchor_evidence_digest"),
            "question": descriptor.get("question"),
            "answer_format": descriptor.get("answer_format"),
        })
        query_digest = digest({
            "task_digest": condition.get("task_digest"),
            "probe_inputs": probes,
        })
        if (not isinstance(condition.get("condition_id"), str)
                or descriptor.get("task_digest") != condition.get("task_digest")
                or descriptor.get("anchor_evidence_digest") !=
                    condition.get("anchor_evidence_digest")
                or not _matches_digest(descriptor.get("descriptor_digest"),
                    digest(descriptor_body))
                or not _matches_digest(
                    descriptor.get("task_prompt_component_digest"),
                    prompt_digest)
                or not _matches_digest(condition.get("query_commitment_digest"),
                    query_digest)):
            raise ValueError("task_local_history_plan_condition_descriptor_invalid")
        verified_conditions.append(VerifiedTaskLocalCondition(
            plan_digest="sha256:" + expected_plan_digest.removeprefix("sha256:"),
            condition_id=condition["condition_id"],
            task_digest=condition["task_digest"],
            anchor_evidence_digest=condition["anchor_evidence_digest"],
            probe_inputs=tuple(probes),
            query_commitment_digest="sha256:" +
                condition["query_commitment_digest"].removeprefix("sha256:"),
            task_descriptor_digest="sha256:" +
                descriptor["descriptor_digest"].removeprefix("sha256:"),
            task_prompt_component_digest="sha256:" +
                descriptor["task_prompt_component_digest"].removeprefix(
                    "sha256:"),
            _verification_seal=_TASK_LOCAL_HISTORY_EVIDENCE_SEAL))
    return VerifiedTaskLocalHistoryEvidence(
        plan_digest="sha256:" + expected_plan_digest.removeprefix("sha256:"),
        evidence_digest="sha256:" + evidence_digest.removeprefix("sha256:"),
        examples=examples,
        conditions=tuple(verified_conditions),
        _verification_seal=_TASK_LOCAL_HISTORY_EVIDENCE_SEAL)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("task_local_response_duplicate_json_key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError("task_local_response_nonfinite_json_value")


def _reject_float(_value: str) -> None:
    raise ValueError("task_local_response_float_invalid")


def _probe_vector(value: object) -> list[int]:
    if (not isinstance(value, (list, tuple))
            or not 1 <= len(value) <= MAX_QUERY_COUNT
            or any(type(probe) is not int or abs(probe) > MAX_VALUE_ABS
                for probe in value)
            or len(set(value)) != len(value)):
        raise ValueError("task_local_scoring_probe_set_invalid")
    return list(value)


def _synthetic_history_pairs_digest(
        value: Sequence[tuple[int, int]]) -> str:
    if (not isinstance(value, (list, tuple))
            or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(item) is not int or abs(item) > MAX_VALUE_ABS
                    for item in pair)
                for pair in value)):
        raise ValueError("task_local_history_pairs_invalid")
    return digest({
        "schema_version": "sentientos.synthetic_history_positive_support:v1",
        "examples": [
            {"input": pair[0], "output": pair[1]}
            for pair in value],
    })


def _matches_digest(value: object, computed: str) -> bool:
    return (isinstance(value, str)
        and _OPTIONAL_PREFIX_DIGEST.fullmatch(value) is not None
        and value in {computed, computed.removeprefix("sha256:")})


def _response_digest(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("task_local_response_size_or_type_invalid")
    try:
        return digest({"output": value})
    except (UnicodeEncodeError, TypeError, ValueError) as exc:
        raise ValueError("task_local_response_encoding_invalid") from exc


def _parse_response(response_text: object, *, probe_inputs: Sequence[int]
        ) -> tuple[tuple[int, int] | None, tuple[int | None, ...]]:
    if not isinstance(response_text, str):
        raise ValueError("task_local_response_size_or_type_invalid")
    try:
        response_size = len(response_text.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ValueError("task_local_response_encoding_invalid") from exc
    if response_size > MAX_RESPONSE_BYTES:
        raise ValueError("task_local_response_size_or_type_invalid")
    try:
        parsed = json.loads(response_text, object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
            parse_float=_reject_float)
    except (json.JSONDecodeError, TypeError, RecursionError) as exc:
        raise ValueError("task_local_response_json_invalid") from exc
    if not isinstance(parsed, dict) or set(parsed) != {
            "answers", "inferred_relation"}:
        raise ValueError("task_local_response_shape_invalid")
    answers = parsed.get("answers")
    if (not isinstance(answers, list) or len(answers) != len(probe_inputs)
            or any(type(value) is not int and value is not None
                for value in answers)
            or any(type(value) is int and abs(value) > MAX_VALUE_ABS
                for value in answers)):
        raise ValueError("task_local_response_answers_invalid")
    relation_value = parsed.get("inferred_relation")
    if relation_value is None:
        relation = None
    elif (isinstance(relation_value, dict)
            and set(relation_value) == {"multiplier", "offset"}
            and type(relation_value.get("multiplier")) is int
            and type(relation_value.get("offset")) is int
            and abs(relation_value["multiplier"]) <= MAX_VALUE_ABS
            and abs(relation_value["offset"]) <= MAX_VALUE_ABS):
        relation = (relation_value["multiplier"], relation_value["offset"])
    else:
        raise ValueError("task_local_response_relation_invalid")
    return relation, tuple(answers)


def extract_candidate_relation(*, response_text: object,
        probe_inputs: Sequence[int], expected_output_digest: str
        ) -> tuple[int, int] | None:
    """Extract only the candidate relation for pre-scoring gate evaluation."""
    if (not isinstance(response_text, str)
            or not _matches_digest(expected_output_digest,
                _response_digest(response_text))):
        raise ValueError("task_local_response_output_digest_invalid")
    probes = _probe_vector(probe_inputs)
    try:
        relation, _answers = _parse_response(response_text,
            probe_inputs=probes)
    except ValueError:
        return None
    return relation


def _oracle_output(task: ObjectiveTaskOracle, probe: int) -> int:
    output_for = getattr(task, "output_for", None)
    if callable(output_for):
        value = output_for(probe)
    else:
        specification = task.specification()
        multiplier, offset = specification.get("multiplier"), specification.get("offset")
        if type(multiplier) is not int or type(offset) is not int:
            raise ValueError("task_local_scoring_oracle_invalid")
        value = multiplier * probe + offset
    if type(value) is not int or abs(value) > MAX_VALUE_ABS:
        raise ValueError("task_local_scoring_output_invalid")
    return value


def _query_regions(probes: Sequence[int], regions: Mapping[str, Sequence[int]]
        ) -> dict[str, tuple[int, ...]]:
    if not isinstance(regions, Mapping) or not regions:
        raise ValueError("task_local_scoring_query_regions_invalid")
    normalized: dict[str, tuple[int, ...]] = {}
    seen: set[int] = set()
    for name, values in regions.items():
        if (not isinstance(name, str) or not name or len(name) > 64
                or not isinstance(values, (list, tuple))
                or any(type(value) is not int for value in values)
                or len(set(values)) != len(values)
                or seen.intersection(values)):
            raise ValueError("task_local_scoring_query_regions_invalid")
        normalized[name] = tuple(values)
        seen.update(values)
    if seen != set(probes):
        raise ValueError("task_local_scoring_query_regions_incomplete")
    return normalized


def _outcome_counts(answers: Sequence[int | None], expected: Sequence[int]
        ) -> dict[str, int]:
    counts = {"correct": 0, "wrong": 0, "abstained": 0}
    for answer, target in zip(answers, expected, strict=True):
        if answer is None:
            counts["abstained"] += 1
        elif answer == target:
            counts["correct"] += 1
        else:
            counts["wrong"] += 1
    return counts


def create_gate_decision_record(*, condition_id: str,
        preflight_plan_digest: str, decision: Mapping[str, Any],
        history_evidence_digest: str, candidate_source_digest: str,
        candidate_source_kind: str, task_digest: str,
        anchor_evidence_digest: str) -> dict[str, Any]:
    """Bind an answer-key-blind decision to one frozen condition and sources."""
    expected_digests = (
        preflight_plan_digest, history_evidence_digest,
        candidate_source_digest, task_digest, anchor_evidence_digest)
    if (not isinstance(condition_id, str)
            or _CONDITION_ID.fullmatch(condition_id) is None
            or not isinstance(candidate_source_kind, str)
            or candidate_source_kind not in {
                "validated_model_receipt", "predeclared_fixture_relation"}
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in expected_digests)
            or not isinstance(decision, Mapping)):
        raise ValueError("task_local_gate_record_input_invalid")
    decision_digest = decision.get("gate_decision_digest")
    verify_frozen_task_local_decision(
        decision=decision,
        expected_decision_digest=decision_digest,
        expected_history_evidence_digest=history_evidence_digest,
        expected_candidate_source_digest=candidate_source_digest,
        expected_candidate_source_kind=candidate_source_kind,
        expected_task_digest=task_digest,
        expected_anchor_evidence_digest=anchor_evidence_digest)
    semantic = {
        "schema_version": GATE_DECISION_RECORD_SCHEMA,
        "condition_id": condition_id,
        "preflight_plan_digest": preflight_plan_digest,
        "history_evidence_digest": history_evidence_digest,
        "candidate_source_digest": candidate_source_digest,
        "candidate_source_kind": candidate_source_kind,
        "task_digest": task_digest,
        "anchor_evidence_digest": anchor_evidence_digest,
        "gate_decision_digest": decision_digest,
        "gate_decision": dict(decision),
    }
    return {**semantic, "record_digest": digest(semantic)}


def verify_task_local_candidate_receipt(*, receipt: object,
        expected_request_digest: str, expected_prompt_digest: str,
        expected_model_identity_digest: str, expected_task_plan_digest: str,
        expected_purpose: str) -> dict[str, Any]:
    """Verify an admitted model receipt against a frozen request binding.

    The returned mapping includes the private response text for immediate
    gate/scoring use. Callers must keep it in private custody and publish only
    the returned digests and count-only results.
    """
    expected_digests = (
        expected_request_digest, expected_prompt_digest,
        expected_model_identity_digest, expected_task_plan_digest)
    if (not isinstance(receipt, Mapping)
            or any(not isinstance(value, str)
                or _OPTIONAL_PREFIX_DIGEST.fullmatch(value) is None
                for value in expected_digests)
            or not isinstance(expected_purpose, str)
            or not expected_purpose):
        raise ValueError("task_local_candidate_receipt_binding_invalid")
    valid, reasons = validate_receipt(receipt)
    if not valid:
        raise ValueError("task_local_candidate_receipt_invalid:" +
            ",".join(reasons))
    request = receipt.get("request")
    if not isinstance(request, Mapping):
        raise ValueError("task_local_candidate_receipt_request_invalid")
    request_semantic = {key: value for key, value in request.items()
        if key not in _RECEIPT_METADATA_FIELDS}
    request_digest = digest_payload(request_semantic)
    upstream = request.get("upstream_evidence")
    active_identity = request.get("active_model_identity")
    output_text = receipt.get("output_text")
    output_digest = receipt.get("output_digest")
    receipt_digest = receipt.get("receipt_digest")
    if (request.get("request_digest") != request_digest
            or request.get("request_id") != "lmreq-" + request_digest[:24]
            or not _matches_digest(expected_request_digest,
                "sha256:" + request_digest)
            or not isinstance(request.get("prompt_digest"), str)
            or not _matches_digest(expected_prompt_digest,
                "sha256:" + request["prompt_digest"])
            or request.get("purpose") != expected_purpose
            or receipt.get("purpose") != expected_purpose
            or not isinstance(upstream, Mapping)
            or not isinstance(upstream.get("objective_task_plan_digest"), str)
            or not _matches_digest(expected_task_plan_digest,
                upstream["objective_task_plan_digest"]
                    if upstream["objective_task_plan_digest"].startswith("sha256:")
                    else "sha256:" + upstream["objective_task_plan_digest"])
            or not isinstance(active_identity, Mapping)
            or not _matches_digest(expected_model_identity_digest,
                "sha256:" + digest_payload(dict(active_identity)))
            or receipt.get("status") != "admitted_completed"
            or receipt.get("output_truncated") is not False
            or receipt.get("fallback_occurred") is not False
            or not isinstance(receipt.get("effects"), Mapping)
            or receipt["effects"].get("local_model_inference") is not True
            or not isinstance(output_text, str)
            or not isinstance(output_digest, str)
            or not _matches_digest(output_digest,
                "sha256:" + digest_payload({"output": output_text}))
            or type(receipt.get("output_size_bytes")) is not int
            or receipt["output_size_bytes"] != len(
                output_text.encode("utf-8"))
            or not isinstance(receipt_digest, str)
            or _OPTIONAL_PREFIX_DIGEST.fullmatch(receipt_digest) is None):
        raise ValueError("task_local_candidate_receipt_binding_mismatch")
    raw_receipt_digest = receipt_digest.removeprefix("sha256:")
    return {
        "receipt_digest": "sha256:" + raw_receipt_digest,
        "request_digest": "sha256:" + request_digest,
        "prompt_digest": expected_prompt_digest,
        "model_identity_digest": expected_model_identity_digest,
        "task_plan_digest": expected_task_plan_digest,
        "response_text": output_text,
        "response_output_digest": "sha256:" +
            output_digest.removeprefix("sha256:"),
    }


def build_task_local_gate_record_from_receipt(*, receipt: object,
        expected_request_digest: str, expected_prompt_digest: str,
        expected_model_identity_digest: str, expected_task_plan_digest: str,
        expected_purpose: str,
        history_evidence: VerifiedTaskLocalHistoryEvidence,
        condition_evidence: VerifiedTaskLocalCondition,
        task_anchor_evidence: VerifiedTaskAnchorEvidence) -> dict[str, Any]:
    """Bind a response-derived gate record before query outputs are opened.

    The supplied anchor evidence must already have been replay-verified from
    the private oracle. This function sees query inputs but accepts no query
    answer key or expected outputs, so those cannot affect the gate decision.
    """
    verified_receipt = verify_task_local_candidate_receipt(
        receipt=receipt,
        expected_request_digest=expected_request_digest,
        expected_prompt_digest=expected_prompt_digest,
        expected_model_identity_digest=expected_model_identity_digest,
        expected_task_plan_digest=expected_task_plan_digest,
        expected_purpose=expected_purpose)
    if (not is_verified_task_local_history_evidence(history_evidence)
            or not is_verified_task_local_condition(condition_evidence)
            or condition_evidence not in history_evidence.conditions
            or not _matches_digest(condition_evidence.plan_digest,
                history_evidence.plan_digest)
            or not is_verified_task_local_anchor_evidence(task_anchor_evidence)
            or task_anchor_evidence.task_digest !=
                condition_evidence.task_digest
            or task_anchor_evidence.evidence_digest !=
                condition_evidence.anchor_evidence_digest):
        raise ValueError("task_local_gate_verified_evidence_binding_mismatch")
    preflight_plan_digest = history_evidence.plan_digest
    condition_id = condition_evidence.condition_id
    expected_task_digest = condition_evidence.task_digest
    expected_anchor_evidence_digest = condition_evidence.anchor_evidence_digest
    history_positive_pairs = history_evidence.examples
    history_evidence_digest = history_evidence.evidence_digest
    probes = list(condition_evidence.probe_inputs)
    anchor_inputs = {probe for probe, _answer
        in task_anchor_evidence.examples}
    history_inputs = {pair[0] for pair in history_positive_pairs
        if isinstance(pair, (list, tuple)) and len(pair) == 2}
    if (set(probes).intersection(anchor_inputs)
            or set(probes).intersection(history_inputs)):
        raise ValueError("task_local_gate_probe_binding_mismatch")
    relation = extract_candidate_relation(
        response_text=verified_receipt["response_text"],
        probe_inputs=probes,
        expected_output_digest=verified_receipt["response_output_digest"])
    decision = assess_verified_task_local_applicability(
        candidate_relation=relation,
        history_positive_pairs=history_positive_pairs,
        history_evidence_verified=True,
        history_evidence_digest=history_evidence_digest,
        candidate_source_digest=verified_receipt["receipt_digest"],
        candidate_source_kind="validated_model_receipt",
        task_anchor_evidence=task_anchor_evidence)
    record = create_gate_decision_record(
        condition_id=condition_id,
        preflight_plan_digest=preflight_plan_digest,
        decision=decision,
        history_evidence_digest=history_evidence_digest,
        candidate_source_digest=verified_receipt["receipt_digest"],
        candidate_source_kind="validated_model_receipt",
        task_digest=expected_task_digest,
        anchor_evidence_digest=expected_anchor_evidence_digest)
    return {
        "gate_decision_record": record,
        "candidate_receipt_digest": verified_receipt["receipt_digest"],
        "request_digest": verified_receipt["request_digest"],
        "response_output_digest": verified_receipt["response_output_digest"],
        "model_inference_performed_by_builder": False,
        "query_answer_key_opened": False,
        "authority": False,
    }


def verify_gate_decision_record(*, record: object,
        expected_record_digest: str,
        expected_condition_id: str,
        expected_preflight_plan_digest: str,
        history_evidence_digest: str,
        candidate_source_digest: str,
        candidate_source_kind: str,
        task_digest: str,
        anchor_evidence_digest: str) -> dict[str, Any]:
    """Verify the exact pre-scoring decision record against frozen bindings."""
    if (not isinstance(record, Mapping)
            or not isinstance(expected_record_digest, str)
            or _DIGEST.fullmatch(expected_record_digest) is None
            or not isinstance(expected_condition_id, str)
            or _CONDITION_ID.fullmatch(expected_condition_id) is None):
        raise ValueError("task_local_gate_record_invalid")
    semantic = {key: value for key, value in record.items()
        if key != "record_digest"}
    expected_fields = {
        "schema_version", "condition_id", "preflight_plan_digest",
        "history_evidence_digest", "candidate_source_digest",
        "candidate_source_kind",
        "task_digest", "anchor_evidence_digest", "gate_decision_digest",
        "gate_decision",
    }
    expected_bindings = {
        "schema_version": GATE_DECISION_RECORD_SCHEMA,
        "condition_id": expected_condition_id,
        "preflight_plan_digest": expected_preflight_plan_digest,
        "history_evidence_digest": history_evidence_digest,
        "candidate_source_digest": candidate_source_digest,
        "candidate_source_kind": candidate_source_kind,
        "task_digest": task_digest,
        "anchor_evidence_digest": anchor_evidence_digest,
    }
    if (not isinstance(expected_preflight_plan_digest, str)
            or _DIGEST.fullmatch(expected_preflight_plan_digest) is None
            or set(record) != expected_fields | {"record_digest"}
            or record.get("record_digest") != expected_record_digest
            or any(record.get(key) != value
                for key, value in expected_bindings.items())
            or digest(semantic) != expected_record_digest
            or not isinstance(record.get("gate_decision"), Mapping)):
        raise ValueError("task_local_gate_record_binding_mismatch")
    decision = record["gate_decision"]
    verify_frozen_task_local_decision(
        decision=decision,
        expected_decision_digest=record["gate_decision_digest"],
        expected_history_evidence_digest=history_evidence_digest,
        expected_candidate_source_digest=candidate_source_digest,
        expected_candidate_source_kind=candidate_source_kind,
        expected_task_digest=task_digest,
        expected_anchor_evidence_digest=anchor_evidence_digest)
    return dict(decision)


def score_after_gate_commit(*, response_text: object,
        response_output_digest: str,
        candidate_receipt_digest: str,
        gate_decision_record: object,
        expected_gate_decision_record_digest: str,
        expected_condition_id: str,
        preflight_plan_digest: str,
        history_evidence_digest: str,
        expected_task_digest: str,
        expected_anchor_evidence_digest: str,
        expected_task_descriptor_digest: str,
        expected_task_prompt_component_digest: str,
        expected_query_regions_digest: str,
        task: ObjectiveTaskOracle,
        anchor_envelope: Mapping[str, Any],
        history_positive_pairs: Sequence[tuple[int, int]],
        query_regions: Mapping[str, Sequence[int]],
        require_query_span_coverage: bool = True) -> dict[str, Any]:
    """Verify the pre-scoring gate receipt, then score raw and shadow answers.

    The caller must first validate the model receipt and history receipts, and
    freeze all expected digests. This function deliberately verifies the gate
    decision against those digests before rebuilding the descriptor or
    consulting query outputs.
    """
    gate_decision = verify_gate_decision_record(
        record=gate_decision_record,
        expected_record_digest=expected_gate_decision_record_digest,
        expected_condition_id=expected_condition_id,
        expected_preflight_plan_digest=preflight_plan_digest,
        history_evidence_digest=history_evidence_digest,
        candidate_source_digest=candidate_receipt_digest,
        candidate_source_kind="validated_model_receipt",
        task_digest=expected_task_digest,
        anchor_evidence_digest=expected_anchor_evidence_digest)
    expected_gate_decision_digest = gate_decision["gate_decision_digest"]

    task_descriptor = build_anchor_conditioned_task_descriptor(task=task,
        envelope=anchor_envelope,
        history_positive_pairs=history_positive_pairs)
    task_digest = task_descriptor["task_digest"]
    anchor_digest = task_descriptor["anchor_evidence_digest"]
    if (task_digest != expected_task_digest
            or anchor_digest != expected_anchor_evidence_digest
            or task_descriptor["descriptor_digest"] !=
                expected_task_descriptor_digest
            or task_descriptor["task_prompt_component_digest"] !=
                expected_task_prompt_component_digest):
        raise ValueError("task_local_scoring_frozen_descriptor_mismatch")

    if (not isinstance(response_text, str)
            or not _matches_digest(response_output_digest,
                _response_digest(response_text))):
        raise ValueError("task_local_scoring_response_digest_mismatch")
    probes = task_descriptor["probe_inputs"]
    probes = _probe_vector(probes)
    regions = _query_regions(probes, query_regions)
    regions_digest = digest({name: list(values)
        for name, values in regions.items()})
    if (not isinstance(expected_query_regions_digest, str)
            or _DIGEST.fullmatch(expected_query_regions_digest) is None
            or regions_digest != expected_query_regions_digest):
        raise ValueError("task_local_scoring_frozen_regions_mismatch")

    candidate_relation = extract_candidate_relation(
        response_text=response_text, probe_inputs=probes,
        expected_output_digest=response_output_digest)
    task_anchor_evidence = verify_task_local_anchor_evidence(
        envelope=anchor_envelope, task=task,
        history_positive_pairs=history_positive_pairs)
    if type(require_query_span_coverage) is not bool:
        raise ValueError("task_local_spatial_coverage_policy_invalid")
    query_coverage = (summarize_anchor_span_coverage(
        anchor_pairs=task_anchor_evidence.examples, query_inputs=probes)
        if require_query_span_coverage else None)
    replayed_decision = assess_verified_task_local_applicability(
        candidate_relation=candidate_relation,
        history_positive_pairs=history_positive_pairs,
        history_evidence_verified=True,
        history_evidence_digest=history_evidence_digest,
        candidate_source_digest=candidate_receipt_digest,
        candidate_source_kind="validated_model_receipt",
        task_anchor_evidence=task_anchor_evidence)
    if gate_decision != replayed_decision:
        raise ValueError("task_local_scoring_gate_replay_mismatch")

    try:
        _candidate_relation, raw_answers = _parse_response(response_text,
            probe_inputs=probes)
        response_status = "parsed"
    except ValueError:
        candidate_relation, raw_answers = None, tuple(None for _ in probes)
        response_status = "invalid_response"

    expected_answers = tuple(_oracle_output(task, probe) for probe in probes)
    raw_counts = _outcome_counts(raw_answers, expected_answers)
    raw_by_region = {
        name: _outcome_counts(
            tuple(raw_answers[probes.index(probe)] for probe in region),
            tuple(expected_answers[probes.index(probe)] for probe in region))
        for name, region in regions.items()}

    gate_passed = gate_decision.get("status") == GATE_PASS_STATUS
    if gate_passed:
        if candidate_relation is None:
            raise ValueError("task_local_scoring_gate_candidate_missing")
        multiplier, offset = candidate_relation
        if query_coverage is None:
            projection_eligible = tuple(True for _ in probes)
        else:
            anchor_inputs = [input_value for input_value, _output_value
                in task_anchor_evidence.examples]
            lower, upper = min(anchor_inputs), max(anchor_inputs)
            projection_eligible = tuple(lower <= probe <= upper
                for probe in probes)
        projected = tuple(
            multiplier * probe + offset if eligible else None
            for probe, eligible in zip(probes, projection_eligible, strict=True))
        projected_counts = _outcome_counts(projected, expected_answers)
        projected_by_region = {
            name: _outcome_counts(
                tuple(projected[probes.index(probe)] for probe in region),
                tuple(expected_answers[probes.index(probe)] for probe in region))
            for name, region in regions.items()}
    else:
        projection_eligible = tuple(False for _ in probes)
        projected_counts = None
        projected_by_region = None
    projected_count = sum(projection_eligible)
    withheld_count = len(probes) - projected_count
    if not gate_passed:
        projection_posture = "withheld_by_task_local_gate"
    elif query_coverage is None:
        projection_posture = "shadow_only"
    elif query_coverage["all_queries_inside_anchor_span"]:
        projection_posture = "shadow_only_within_anchor_span"
    else:
        projection_posture = "shadow_only_withheld_outside_anchor_span"

    semantic = {
        "schema_version": (
            "sentientos.task_local_applicability_score:v3"
            if require_query_span_coverage else
            "sentientos.task_local_applicability_score:v1"),
        "task_digest": task_digest,
        "anchor_evidence_digest": anchor_digest,
        "history_evidence_digest": history_evidence_digest,
        "candidate_receipt_digest": candidate_receipt_digest,
        "gate_decision_digest": expected_gate_decision_digest,
        "gate_decision_record_digest": expected_gate_decision_record_digest,
        "preflight_plan_digest": preflight_plan_digest,
        "condition_id": expected_condition_id,
        "gate_status": gate_decision["status"],
        "response_output_digest": response_output_digest,
        "query_regions_digest": expected_query_regions_digest,
        "response_status": response_status,
        "query_count": len(probes),
        "raw_model_outcomes": raw_counts,
        "raw_model_outcomes_by_region": raw_by_region,
        "shadow_projection_outcomes": projected_counts,
        "shadow_projection_outcomes_by_region": projected_by_region,
        "projected_count": projected_count,
        "withheld_count": withheld_count,
        "projection_posture": projection_posture,
        "authority": False,
    }
    if require_query_span_coverage:
        semantic["query_spatial_coverage"] = query_coverage
        semantic["query_spatial_coverage_required"] = True
    return {**semantic, "score_digest": digest(semantic)}
