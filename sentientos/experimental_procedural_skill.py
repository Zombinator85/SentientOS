"""Bounded typed procedures for experiment-scoped cognition studies.

This module represents a small whitelist of deterministic transformations as
serializable programs. It does not read or write resident memory, execute
arbitrary code, promote epistemic status, or grant authority. Callers must bind
source records and validation receipts to a frozen experiment protocol.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

SKILL_SCHEMA_VERSION = "sentientos.experimental_procedural_skill:v1"
COMPOSITION_SCHEMA_VERSION = "sentientos.experimental_procedure_composition:v1"
CONTEXT_PROTOCOL_SCHEMA_VERSION = "sentientos.experimental_procedure_context_protocol:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_CONTEXT = re.compile(r"ctx_[0-9a-f]{64}\Z")
_MAX_PROGRAM = 32
_MAX_COMPOSITION_DEPTH = 8
_MAX_COMPOSITION_PROCEDURES = 256
_MAX_COMPOSITION_OPERATIONS = 512
_MAX_STRING = 4096
_MAX_SEQUENCE = 256
_MAX_INT = 1_000_000
_MAX_INT_OUTPUT = 1_000_000_000_000
_ALLOWED_INPUT_TYPES = frozenset({"integer", "text", "sequence_text"})
_ALLOWED_OUTPUT_TYPES = _ALLOWED_INPUT_TYPES | {"boolean"}
_QUALIFICATION_STATES = frozenset({"candidate", "target_validated"})


class ExperimentalProcedureError(ValueError):
    """Invalid or out-of-bounds experimental procedure data."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _program_semantics(program: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Return primitive operations, expanding only when calculating identity."""
    operations: list[dict[str, Any]] = []
    for op in program:
        if op.get("op") == "procedure_call":
            operations.extend(_program_semantics(op["skill"]["program"]))
        elif op.get("op") == "sequence_map_text":
            operations.append({
                "op": "sequence_map_text",
                "source_skill_id": op["source_skill_id"],
                "source_skill_digest": op["source_skill_digest"],
                "source_program_digest": op["source_program_digest"],
                "program": _program_semantics(op["program"]),
            })
        else:
            operations.append(dict(op))
    return operations


def _inline_procedure_calls(
        program: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Expand qualified calls so a flattened composite has no dangling nodes."""
    operations: list[dict[str, Any]] = []
    for op in program:
        if op.get("op") == "procedure_call":
            operations.extend(_inline_procedure_calls(op["skill"]["program"]))
        elif op.get("op") == "sequence_map_text":
            mapped = dict(op)
            mapped["program"] = _inline_procedure_calls(op["program"])
            operations.append(mapped)
        else:
            operations.append(dict(op))
    return operations


def _program_digest(program: Sequence[Mapping[str, Any]]) -> str:
    """Hash behavior independently of how qualified components are grouped."""
    return _digest(_program_semantics(program))


def _check_context(value: Any) -> str:
    if not isinstance(value, str) or _CONTEXT.fullmatch(value) is None:
        raise ExperimentalProcedureError("procedure_context_invalid")
    return value


def _check_digest(value: Any, error: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise ExperimentalProcedureError(error)
    return value


def _type_of(value: Any, expected: str) -> None:
    if expected == "integer":
        valid = type(value) is int and abs(value) <= _MAX_INT_OUTPUT
    elif expected == "text":
        valid = isinstance(value, str) and len(value) <= _MAX_STRING
    elif expected == "sequence_text":
        valid = (isinstance(value, list) and len(value) <= _MAX_SEQUENCE
            and all(isinstance(item, str) and len(item) <= _MAX_STRING
                for item in value))
    elif expected == "boolean":
        valid = type(value) is bool
    else:
        raise ExperimentalProcedureError("procedure_type_unsupported")
    if not valid:
        raise ExperimentalProcedureError("procedure_input_type_mismatch")


def _validate_op(op: Any, *, depth: int = 0,
        budget: dict[str, int] | None = None) -> tuple[str, str, dict[str, Any]]:
    if not isinstance(op, Mapping) or not isinstance(op.get("op"), str):
        raise ExperimentalProcedureError("procedure_operation_invalid")
    name = op["op"]
    if name == "procedure_call":
        if set(op) != {"op", "skill"}:
            raise ExperimentalProcedureError("procedure_call_invalid")
        if depth >= _MAX_COMPOSITION_DEPTH:
            raise ExperimentalProcedureError("procedure_composition_depth_exceeded")
        skill = verify_experimental_procedure(op["skill"],
            _depth=depth + 1, _budget=budget)
        if skill["qualification_status"] != "target_validated":
            raise ExperimentalProcedureError("procedure_component_source_unqualified")
        return skill["input_type"], skill["output_type"], {
            "op": "procedure_call", "skill": skill}
    if name == "integer_affine":
        if (set(op) != {"op", "multiplier", "offset"}
                or type(op["multiplier"]) is not int
                or type(op["offset"]) is not int
                or abs(op["multiplier"]) > _MAX_INT
                or abs(op["offset"]) > _MAX_INT):
            raise ExperimentalProcedureError("procedure_affine_operation_invalid")
        return "integer", "integer", dict(op)
    if name == "integer_to_decimal_text":
        if set(op) != {"op"}:
            raise ExperimentalProcedureError("procedure_operation_invalid")
        return "integer", "text", dict(op)
    if name in {"text_reverse", "text_split_whitespace"}:
        if set(op) != {"op"}:
            raise ExperimentalProcedureError("procedure_operation_invalid")
        return (("text", "text", dict(op)) if name == "text_reverse"
            else ("text", "sequence_text", dict(op)))
    if name in {"sequence_join_whitespace", "sequence_reverse"}:
        if set(op) != {"op"}:
            raise ExperimentalProcedureError("procedure_operation_invalid")
        return (("sequence_text", "text", dict(op))
            if name == "sequence_join_whitespace"
            else ("sequence_text", "sequence_text", dict(op)))
    if name == "sequence_map_text":
        required = {"op", "source_skill_id", "source_skill_digest",
            "source_program_digest", "program"}
        if (set(op) != required or depth >= _MAX_COMPOSITION_DEPTH
                or not isinstance(op["source_skill_id"], str)
                or not op["source_skill_id"]
                or len(op["source_skill_id"]) > 256):
            raise ExperimentalProcedureError("procedure_sequence_map_invalid")
        source_digest = _check_digest(op["source_skill_digest"],
            "procedure_sequence_map_source_digest_invalid")
        source_program_digest = _check_digest(op["source_program_digest"],
            "procedure_sequence_map_program_digest_invalid")
        program = _validate_program(op["program"], "text", "text",
            depth=depth + 1, budget=budget)
        if any(item["op"] in {"procedure_call", "sequence_map_text"}
                for item in program):
            raise ExperimentalProcedureError("procedure_sequence_map_program_invalid")
        if source_program_digest != _program_digest(program):
            raise ExperimentalProcedureError(
                "procedure_sequence_map_source_program_digest_mismatch")
        return "sequence_text", "sequence_text", {
            "op": "sequence_map_text",
            "source_skill_id": op["source_skill_id"],
            "source_skill_digest": source_digest,
            "source_program_digest": source_program_digest,
            "program": program}
    if name == "sequence_rotate_left":
        if (set(op) != {"op", "amount"}
                or type(op["amount"]) is not int
                or abs(op["amount"]) > _MAX_SEQUENCE):
            raise ExperimentalProcedureError("procedure_rotation_invalid")
        return "sequence_text", "sequence_text", dict(op)
    if name in {"text_prefix", "text_suffix"}:
        if (set(op) != {"op", "value"}
                or not isinstance(op["value"], str)
                or len(op["value"]) > 256):
            raise ExperimentalProcedureError("procedure_text_operation_invalid")
        return "text", "text", dict(op)
    if name == "text_replace_literal":
        if (set(op) != {"op", "target", "replacement"}
                or not isinstance(op["target"], str)
                or not op["target"]
                or not isinstance(op["replacement"], str)
                or len(op["target"]) > 256
                or len(op["replacement"]) > 256):
            raise ExperimentalProcedureError("procedure_text_replacement_invalid")
        return "text", "text", dict(op)
    if name == "text_replace_after_token":
        if (set(op) != {"op", "preceding_token", "target_token", "replacement"}
                or not isinstance(op["preceding_token"], str)
                or not isinstance(op["target_token"], str)
                or not isinstance(op["replacement"], str)
                or not op["preceding_token"] or not op["target_token"]
                or len(op["preceding_token"]) > 256
                or len(op["target_token"]) > 256
                or len(op["replacement"]) > 256
                or any(char.isspace() for char in op["preceding_token"])
                or any(char.isspace() for char in op["target_token"])):
            raise ExperimentalProcedureError("procedure_conditional_text_operation_invalid")
        return "text", "text", dict(op)
    if name == "integer_equals":
        if (set(op) != {"op", "value"} or type(op["value"]) is not int
                or abs(op["value"]) > _MAX_INT):
            raise ExperimentalProcedureError("procedure_integer_boolean_operation_invalid")
        return "integer", "boolean", dict(op)
    if name == "integer_greater_than":
        if (set(op) != {"op", "value"} or type(op["value"]) is not int
                or abs(op["value"]) > _MAX_INT):
            raise ExperimentalProcedureError("procedure_integer_boolean_operation_invalid")
        return "integer", "boolean", dict(op)
    if name == "integer_multiple_of":
        if (set(op) != {"op", "divisor"} or type(op["divisor"]) is not int
                or not 1 <= op["divisor"] <= _MAX_INT):
            raise ExperimentalProcedureError("procedure_integer_boolean_operation_invalid")
        return "integer", "boolean", dict(op)
    if name == "integer_in_closed_range":
        if (set(op) != {"op", "minimum", "maximum"}
                or type(op["minimum"]) is not int
                or type(op["maximum"]) is not int
                or abs(op["minimum"]) > _MAX_INT
                or abs(op["maximum"]) > _MAX_INT
                or op["minimum"] > op["maximum"]):
            raise ExperimentalProcedureError("procedure_integer_boolean_operation_invalid")
        return "integer", "boolean", dict(op)
    if name in {"text_contains_literal", "text_starts_with_literal",
            "text_ends_with_literal"}:
        if (set(op) != {"op", "value"}
                or not isinstance(op["value"], str) or not op["value"]
                or len(op["value"]) > 256):
            raise ExperimentalProcedureError("procedure_boolean_operation_invalid")
        return "text", "boolean", dict(op)
    if name == "text_length_parity":
        if (set(op) != {"op", "parity"} or type(op["parity"]) is not int
                or op["parity"] not in {0, 1}):
            raise ExperimentalProcedureError("procedure_boolean_operation_invalid")
        return "text", "boolean", dict(op)
    if name == "text_length_modulo":
        if (set(op) != {"op", "modulus", "residue"}
                or type(op["modulus"]) is not int
                or not 2 <= op["modulus"] <= 16
                or type(op["residue"]) is not int
                or not 0 <= op["residue"] < op["modulus"]):
            raise ExperimentalProcedureError(
                "procedure_boolean_operation_invalid")
        return "text", "boolean", dict(op)
    if name in {"sequence_contains_literal", "sequence_first_contains_literal",
            "sequence_last_contains_literal"}:
        if (set(op) != {"op", "value"}
                or not isinstance(op["value"], str) or not op["value"]
                or len(op["value"]) > 256):
            raise ExperimentalProcedureError("procedure_boolean_operation_invalid")
        return "sequence_text", "boolean", dict(op)
    if name == "sequence_length_parity":
        if (set(op) != {"op", "parity"} or type(op["parity"]) is not int
                or op["parity"] not in {0, 1}):
            raise ExperimentalProcedureError("procedure_boolean_operation_invalid")
        return "sequence_text", "boolean", dict(op)
    if name == "boolean_not":
        if set(op) != {"op"}:
            raise ExperimentalProcedureError("procedure_boolean_operation_invalid")
        return "boolean", "boolean", dict(op)
    raise ExperimentalProcedureError("procedure_operation_not_whitelisted")


def _validate_program(program: Any, input_type: Any,
        output_type: Any, *, depth: int = 0,
        budget: dict[str, int] | None = None) -> list[dict[str, Any]]:
    if (not isinstance(input_type, str)
            or input_type not in _ALLOWED_INPUT_TYPES
            or not isinstance(output_type, str)
            or output_type not in _ALLOWED_OUTPUT_TYPES
            or not isinstance(program, Sequence) or isinstance(program, (str, bytes))
            or not 1 <= len(program) <= _MAX_PROGRAM):
        raise ExperimentalProcedureError("procedure_program_invalid")
    current = input_type
    normalized = []
    if budget is None:
        budget = {"procedures": 0, "operations": 0}
    for raw_op in program:
        budget["operations"] += 1
        if budget["operations"] > _MAX_COMPOSITION_OPERATIONS:
            raise ExperimentalProcedureError("procedure_composition_size_exceeded")
        op_input, op_output, op = _validate_op(raw_op,
            depth=depth, budget=budget)
        if current != op_input:
            raise ExperimentalProcedureError("procedure_type_boundary_mismatch")
        normalized.append(op)
        current = op_output
    if current != output_type:
        raise ExperimentalProcedureError("procedure_output_type_mismatch")
    return normalized


def build_experimental_procedure(*, skill_id: str, task_family_id: str,
        input_type: str, output_type: str, program: Sequence[Mapping[str, Any]],
        source_bindings: Sequence[Mapping[str, Any]],
        recurrence_context_id: str,
        dependency_skill_digests: Sequence[str] = (), version: int = 1
        ) -> dict[str, Any]:
    """Create a digest-bound typed procedure without asserting source truth."""
    if (not isinstance(skill_id, str) or not skill_id or len(skill_id) > 256
            or not isinstance(task_family_id, str) or not task_family_id
            or len(task_family_id) > 256
            or type(version) is not int or not 1 <= version <= 1_000_000):
        raise ExperimentalProcedureError("procedure_identity_invalid")
    context = _check_context(recurrence_context_id)
    normalized_program = _validate_program(program, input_type, output_type)
    if (not isinstance(source_bindings, Sequence)
            or isinstance(source_bindings, (str, bytes))
            or not 1 <= len(source_bindings) <= 64):
        raise ExperimentalProcedureError("procedure_source_bindings_invalid")
    bindings = []
    seen = set()
    for row in source_bindings:
        if (not isinstance(row, Mapping)
                or set(row) != {"source_id", "source_digest"}
                or not isinstance(row["source_id"], str)
                or not row["source_id"] or len(row["source_id"]) > 256):
            raise ExperimentalProcedureError("procedure_source_binding_invalid")
        if row["source_id"] in seen:
            raise ExperimentalProcedureError("procedure_source_binding_repeated")
        seen.add(row["source_id"])
        bindings.append({"source_id": row["source_id"], "source_digest":
            _check_digest(row["source_digest"], "procedure_source_digest_invalid")})
    if (not isinstance(dependency_skill_digests, Sequence)
            or isinstance(dependency_skill_digests, (str, bytes))
            or len(dependency_skill_digests) > 64):
        raise ExperimentalProcedureError("procedure_evidence_invalid")
    for item in dependency_skill_digests:
        _check_digest(item, "procedure_dependency_digest_invalid")
    if len(set(dependency_skill_digests)) != len(dependency_skill_digests):
        raise ExperimentalProcedureError("procedure_evidence_repeated")
    dependencies = sorted(dependency_skill_digests)
    component_digests = [op["skill"]["skill_digest"]
        for op in normalized_program if op["op"] == "procedure_call"]
    if component_digests and (sorted(component_digests) != dependencies
            or sorted(binding["source_digest"] for binding in bindings)
                != dependencies):
        raise ExperimentalProcedureError("procedure_component_binding_mismatch")
    semantic = {
        "schema_version": SKILL_SCHEMA_VERSION, "skill_id": skill_id,
        "task_family_id": task_family_id, "input_type": input_type,
        "output_type": output_type, "program": normalized_program,
        "source_bindings": sorted(bindings, key=lambda x: x["source_id"]),
        "recurrence_context_id": context,
        "qualification_status": "candidate",
        "validation_receipt_digests": [], "qualification_receipts": [],
        "source_candidate_digest": None,
        "dependency_skill_digests": dependencies, "version": version,
        "authority": False, "production_eligible": False,
        "persistent_write_performed": False,
    }
    return {**semantic, "skill_digest": _digest(semantic)}


def verify_experimental_procedure(skill: Mapping[str, Any], *, _depth: int = 0,
        _budget: dict[str, int] | None = None) -> dict[str, Any]:
    if _budget is None:
        _budget = {"procedures": 0, "operations": 0}
    _budget["procedures"] += 1
    if (_depth > _MAX_COMPOSITION_DEPTH
            or _budget["procedures"] > _MAX_COMPOSITION_PROCEDURES):
        raise ExperimentalProcedureError("procedure_composition_size_exceeded")
    if not isinstance(skill, Mapping):
        raise ExperimentalProcedureError("procedure_record_invalid")
    semantic = {key: value for key, value in skill.items() if key != "skill_digest"}
    status = skill.get("qualification_status")
    if (set(skill) != set(semantic) | {"skill_digest"}
            or skill.get("schema_version") != SKILL_SCHEMA_VERSION
            or skill.get("skill_digest") != _digest(semantic)
            or skill.get("authority") is not False
            or skill.get("production_eligible") is not False
            or skill.get("persistent_write_performed") is not False
            or not isinstance(status, str) or status not in _QUALIFICATION_STATES):
        raise ExperimentalProcedureError("procedure_digest_or_posture_invalid")
    normalized = _validate_program(skill.get("program"),
        skill.get("input_type"), skill.get("output_type"),
        depth=_depth, budget=_budget)
    if normalized != skill.get("program"):
        raise ExperimentalProcedureError("procedure_program_noncanonical")
    component_digests = [op["skill"]["skill_digest"]
        for op in normalized if op["op"] == "procedure_call"]
    if component_digests and (sorted(component_digests)
            != skill.get("dependency_skill_digests")
            or sorted(binding.get("source_digest")
                for binding in skill.get("source_bindings", []))
                != skill.get("dependency_skill_digests")):
        raise ExperimentalProcedureError("procedure_component_binding_mismatch")
    receipt_rows = skill.get("qualification_receipts")
    receipt_digests = skill.get("validation_receipt_digests")
    if status == "candidate":
        if (receipt_rows != [] or receipt_digests != []
                or skill.get("source_candidate_digest") is not None):
            raise ExperimentalProcedureError("procedure_candidate_has_qualification_claim")
    else:
        source_candidate_digest = _check_digest(skill.get("source_candidate_digest"),
            "procedure_source_candidate_digest_invalid")
        if (not isinstance(receipt_rows, list) or len(receipt_rows) != 1
                or not isinstance(receipt_digests, list) or len(receipt_digests) != 1):
            raise ExperimentalProcedureError("procedure_qualification_evidence_missing")
        receipt = _verify_validation_receipt(receipt_rows[0])
        if (receipt["candidate_digest"] != source_candidate_digest
                or receipt["validation_digest"] != receipt_digests[0]
                or not isinstance(skill.get("program"), list)
                or receipt["program_digest"] != _program_digest(skill["program"])
                or receipt["target_recurrence_context_id"]
                    != skill.get("recurrence_context_id")
                or receipt["input_type"] != skill.get("input_type")
                or receipt["output_type"] != skill.get("output_type")):
            raise ExperimentalProcedureError("procedure_qualification_binding_mismatch")
        for row in receipt["validation_rows"]:
            _type_of(row["input"], skill["input_type"])
            _type_of(row["expected_output"], skill["output_type"])
            result = _execute_program(row["input"], normalized,
                skill["input_type"], skill["output_type"])
            if result != row["expected_output"]:
                raise ExperimentalProcedureError("procedure_qualification_replay_mismatch")
    return dict(skill)


def build_sequence_map_text_operation(
        source_skill: Mapping[str, Any]) -> dict[str, Any]:
    """Build a bounded map operation from one verified text skill.

    The operation retains the source skill and normalized program digests while
    embedding only its executable behavior. It does not authorize transfer or
    qualify the mapped candidate.
    """
    source = verify_experimental_procedure(source_skill)
    if source["input_type"] != "text" or source["output_type"] != "text":
        raise ExperimentalProcedureError("procedure_sequence_map_source_type_invalid")
    program = _validate_program(
        _program_semantics(source["program"]), "text", "text")
    if any(item["op"] in {"procedure_call", "sequence_map_text"}
            for item in program):
        raise ExperimentalProcedureError("procedure_sequence_map_program_invalid")
    return {
        "op": "sequence_map_text",
        "source_skill_id": source["skill_id"],
        "source_skill_digest": source["skill_digest"],
        "source_program_digest": _program_digest(program),
        "program": program,
    }


def _apply_op(value: Any, op: Mapping[str, Any]) -> Any:
    name = op["op"]
    if name == "procedure_call":
        skill = op["skill"]
        return _execute_program(value, skill["program"],
            skill["input_type"], skill["output_type"])
    if name == "integer_affine":
        result = op["multiplier"] * value + op["offset"]
        if abs(result) > _MAX_INT_OUTPUT:
            raise ExperimentalProcedureError("procedure_integer_result_out_of_range")
        return result
    if name == "integer_to_decimal_text":
        return str(value)
    if name == "text_reverse":
        return value[::-1]
    if name == "text_split_whitespace":
        return value.split()
    if name == "sequence_join_whitespace":
        return " ".join(value)
    if name == "sequence_reverse":
        return list(reversed(value))
    if name == "sequence_rotate_left":
        if not value:
            return []
        amount = op["amount"] % len(value)
        return value[amount:] + value[:amount]
    if name == "sequence_map_text":
        return [_execute_program(item, op["program"], "text", "text")
            for item in value]
    if name == "text_replace_literal":
        return value.replace(op["target"], op["replacement"])
    if name == "text_prefix":
        return op["value"] + value
    if name == "text_suffix":
        return value + op["value"]
    if name == "text_replace_after_token":
        parts = []
        cursor = 0
        previous_token = None
        for match in re.finditer(r"\S+", value):
            token = match.group(0)
            parts.append(value[cursor:match.start()])
            parts.append(op["replacement"]
                if previous_token == op["preceding_token"]
                and token == op["target_token"] else token)
            previous_token = token
            cursor = match.end()
        parts.append(value[cursor:])
        return "".join(parts)
    if name == "integer_equals":
        return value == op["value"]
    if name == "integer_greater_than":
        return value > op["value"]
    if name == "integer_multiple_of":
        return value % op["divisor"] == 0
    if name == "integer_in_closed_range":
        return op["minimum"] <= value <= op["maximum"]
    if name == "text_contains_literal":
        return op["value"] in value
    if name == "text_starts_with_literal":
        return value.startswith(op["value"])
    if name == "text_ends_with_literal":
        return value.endswith(op["value"])
    if name == "text_length_parity":
        return len(value) % 2 == op["parity"]
    if name == "text_length_modulo":
        return len(value) % op["modulus"] == op["residue"]
    if name == "sequence_contains_literal":
        return any(op["value"] in item for item in value)
    if name == "sequence_first_contains_literal":
        return bool(value) and op["value"] in value[0]
    if name == "sequence_last_contains_literal":
        return bool(value) and op["value"] in value[-1]
    if name == "sequence_length_parity":
        return len(value) % 2 == op["parity"]
    if name == "boolean_not":
        return not value
    raise ExperimentalProcedureError("procedure_operation_not_whitelisted")


def _execute_program(value: Any, program: Sequence[Mapping[str, Any]],
        input_type: str, output_type: str) -> Any:
    _type_of(value, input_type)
    result = value
    for op in program:
        if op["op"] == "procedure_call":
            child = op["skill"]
            result = _execute_program(result, child["program"],
                child["input_type"], child["output_type"])
            step_output = child["output_type"]
        else:
            _, step_output, _ = _validate_op(op)
            result = _apply_op(result, op)
        _type_of(result, step_output)
    _type_of(result, output_type)
    return result


def execute_experimental_procedure(skill: Mapping[str, Any], value: Any) -> Any:
    checked = verify_experimental_procedure(skill)
    return _execute_program(value, checked["program"],
        checked["input_type"], checked["output_type"])


def build_context_transfer_protocol(*, experiment_id: str,
        target_recurrence_context_id: str,
        allowed_source_context_pair: Sequence[str]) -> dict[str, Any]:
    if (not isinstance(experiment_id, str) or not experiment_id
            or len(experiment_id) > 256
            or not isinstance(allowed_source_context_pair, Sequence)
            or isinstance(allowed_source_context_pair, (str, bytes))
            or len(allowed_source_context_pair) != 2):
        raise ExperimentalProcedureError("procedure_context_protocol_invalid")
    target = _check_context(target_recurrence_context_id)
    pair = sorted(_check_context(item) for item in allowed_source_context_pair)
    if pair[0] == pair[1] or target in pair:
        raise ExperimentalProcedureError("procedure_context_pair_invalid")
    semantic = {"schema_version": CONTEXT_PROTOCOL_SCHEMA_VERSION,
        "experiment_id": experiment_id,
        "target_recurrence_context_id": target,
        "allowed_source_context_pair": pair, "authority": False}
    return {**semantic, "protocol_digest": _digest(semantic)}


def _verify_context_protocol(protocol: Mapping[str, Any],
        source_contexts: Sequence[str]) -> dict[str, Any]:
    if not isinstance(protocol, Mapping):
        raise ExperimentalProcedureError("procedure_context_protocol_invalid")
    semantic = {key: value for key, value in protocol.items()
        if key != "protocol_digest"}
    if (set(protocol) != set(semantic) | {"protocol_digest"}
            or protocol.get("schema_version") != CONTEXT_PROTOCOL_SCHEMA_VERSION
            or protocol.get("authority") is not False
            or protocol.get("protocol_digest") != _digest(semantic)
            or protocol.get("allowed_source_context_pair") != sorted(source_contexts)
            or protocol.get("target_recurrence_context_id") in source_contexts):
        raise ExperimentalProcedureError("procedure_context_protocol_digest_invalid")
    _check_context(protocol.get("target_recurrence_context_id"))
    return dict(protocol)


def _compose_verified_experimental_procedure_records(*, left: Mapping[str, Any],
        right: Mapping[str, Any], candidate_id: str,
        verified_context_transfer_protocol: Mapping[str, Any] | None,
        preserve_components: bool) -> dict[str, Any]:
    """Compose records already normalized by ``verify_experimental_procedure``.

    Cross-context callers must pass the normalized result of
    ``_verify_context_protocol``. This internal boundary avoids repeating
    recursive source and protocol verification when a search has already
    verified an archive and memoized a protocol for its context pair.
    """
    if (preserve_components and (left["qualification_status"] != "target_validated"
            or right["qualification_status"] != "target_validated")):
        raise ExperimentalProcedureError("procedure_component_source_unqualified")
    if left["output_type"] != right["input_type"]:
        raise ExperimentalProcedureError("procedure_type_boundary_mismatch")
    contexts = [left["recurrence_context_id"], right["recurrence_context_id"]]
    if contexts[0] == contexts[1]:
        if verified_context_transfer_protocol is not None:
            raise ExperimentalProcedureError("procedure_unneeded_context_protocol")
        target, protocol_digest = contexts[0], None
    else:
        if verified_context_transfer_protocol is None:
            raise ExperimentalProcedureError("procedure_cross_context_blocked")
        if (verified_context_transfer_protocol.get(
                    "allowed_source_context_pair") != sorted(contexts)
                or verified_context_transfer_protocol.get(
                    "target_recurrence_context_id") in contexts):
            raise ExperimentalProcedureError("procedure_context_protocol_invalid")
        target = verified_context_transfer_protocol[
            "target_recurrence_context_id"]
        protocol_digest = verified_context_transfer_protocol["protocol_digest"]
    if not isinstance(candidate_id, str) or not candidate_id or len(candidate_id) > 256:
        raise ExperimentalProcedureError("procedure_candidate_identity_invalid")
    semantic = {
        "schema_version": COMPOSITION_SCHEMA_VERSION, "candidate_id": candidate_id,
        "task_family_id": (left["task_family_id"] if left["task_family_id"]
            == right["task_family_id"] else "typed_cross_family_composition"),
        "input_type": left["input_type"], "output_type": right["output_type"],
        "program": ([{"op": "procedure_call", "skill": left},
            {"op": "procedure_call", "skill": right}]
            if preserve_components else _inline_procedure_calls(
                [*left["program"], *right["program"]])),
        "source_skill_ids": [left["skill_id"], right["skill_id"]],
        "source_skill_digests": [left["skill_digest"], right["skill_digest"]],
        "source_context_ids": contexts, "target_recurrence_context_id": target,
        "context_transfer_protocol_digest": protocol_digest,
        "qualification_status": "candidate",
        "epistemic_status": "provisional_experimental_composition",
        "authority": False, "production_eligible": False,
        "persistent_write_performed": False,
    }
    _validate_program(semantic["program"], semantic["input_type"],
        semantic["output_type"])
    return {**semantic, "candidate_digest": _digest(semantic)}


def build_experimental_program_candidate(*, candidate_id: str,
        task_family_id: str, input_type: str, output_type: str,
        program: Sequence[Mapping[str, Any]],
        recurrence_context_id: str) -> dict[str, Any]:
    """Build a provisional candidate from one bounded whitelisted program.

    This is the primitive-program counterpart to
    :func:`compose_experimental_procedures`. It deliberately carries no
    source-skill evidence and grants no qualification, authority, persistence,
    or production eligibility. Callers should bind a collection of these
    candidates to a separately digested, frozen candidate archive.
    """
    if (not isinstance(candidate_id, str) or not candidate_id
            or len(candidate_id) > 256
            or not isinstance(task_family_id, str) or not task_family_id
            or len(task_family_id) > 256):
        raise ExperimentalProcedureError("procedure_candidate_identity_invalid")
    context = _check_context(recurrence_context_id)
    normalized_program = _validate_program(program, input_type, output_type)
    semantic = {
        "schema_version": COMPOSITION_SCHEMA_VERSION,
        "candidate_id": candidate_id,
        "task_family_id": task_family_id,
        "input_type": input_type,
        "output_type": output_type,
        "program": normalized_program,
        "source_skill_ids": [],
        "source_skill_digests": [],
        "source_context_ids": [],
        "target_recurrence_context_id": context,
        "context_transfer_protocol_digest": None,
        "qualification_status": "candidate",
        "epistemic_status": "provisional_experimental_program",
        "authority": False,
        "production_eligible": False,
        "persistent_write_performed": False,
    }
    return {**semantic, "candidate_digest": _digest(semantic)}


def compose_experimental_procedures(*, first: Mapping[str, Any],
        second: Mapping[str, Any], candidate_id: str,
        context_transfer_protocol: Mapping[str, Any] | None = None,
        preserve_components: bool = False) -> dict[str, Any]:
    """Compose second(first(x)) as a provisional candidate.

    With ``preserve_components=True``, execution retains qualified source
    procedures as verified call nodes. Otherwise, their complete nested call
    trees are inlined into the candidate program.
    """
    if type(preserve_components) is not bool:
        raise ExperimentalProcedureError("procedure_composition_mode_invalid")
    left = verify_experimental_procedure(first)
    right = verify_experimental_procedure(second)
    contexts = [left["recurrence_context_id"], right["recurrence_context_id"]]
    verified_protocol = None
    if contexts[0] != contexts[1]:
        if context_transfer_protocol is None:
            raise ExperimentalProcedureError("procedure_cross_context_blocked")
        verified_protocol = _verify_context_protocol(
            context_transfer_protocol, contexts)
    elif context_transfer_protocol is not None:
        raise ExperimentalProcedureError("procedure_unneeded_context_protocol")
    return _compose_verified_experimental_procedure_records(
        left=left, right=right, candidate_id=candidate_id,
        verified_context_transfer_protocol=verified_protocol,
        preserve_components=preserve_components)


def execute_experimental_candidate(candidate: Mapping[str, Any], value: Any) -> Any:
    if not isinstance(candidate, Mapping):
        raise ExperimentalProcedureError("procedure_candidate_invalid")
    semantic = {key: item for key, item in candidate.items()
        if key != "candidate_digest"}
    if (set(candidate) != set(semantic) | {"candidate_digest"}
            or candidate.get("schema_version") != COMPOSITION_SCHEMA_VERSION
            or candidate.get("candidate_digest") != _digest(semantic)
            or candidate.get("qualification_status") != "candidate"
            or candidate.get("authority") is not False
            or candidate.get("production_eligible") is not False
            or candidate.get("persistent_write_performed") is not False):
        raise ExperimentalProcedureError("procedure_candidate_digest_or_posture_invalid")
    _type_of(value, candidate["input_type"])
    program = _validate_program(candidate["program"],
        candidate["input_type"], candidate["output_type"])
    component_skills = [op["skill"]
        for op in program if op["op"] == "procedure_call"]
    if component_skills and (
            [skill["skill_digest"] for skill in component_skills]
                != candidate.get("source_skill_digests")
            or [skill["skill_id"] for skill in component_skills]
                != candidate.get("source_skill_ids")
            or [skill["recurrence_context_id"] for skill in component_skills]
                != candidate.get("source_context_ids")):
        raise ExperimentalProcedureError("procedure_candidate_component_binding_mismatch")
    return _execute_program(value, program,
        candidate["input_type"], candidate["output_type"])


def _conditional_text_match_count(value: str,
        operation: Mapping[str, Any]) -> int:
    matches = 0
    previous_token = None
    for match in re.finditer(r"\S+", value):
        token = match.group(0)
        if (previous_token == operation["preceding_token"]
                and token == operation["target_token"]):
            matches += 1
        previous_token = token
    return matches


def _execute_program_with_conditions(value: Any,
        program: Sequence[Mapping[str, Any]], input_type: str,
        output_type: str, *, path: tuple[int, ...] = ()
        ) -> tuple[Any, list[dict[str, Any]]]:
    _type_of(value, input_type)
    result = value
    observations: list[dict[str, Any]] = []
    for index, operation in enumerate(program):
        operation_path = path + (index,)
        if operation["op"] == "procedure_call":
            child = operation["skill"]
            result, child_observations = _execute_program_with_conditions(
                result, child["program"], child["input_type"],
                child["output_type"], path=operation_path)
            observations.extend(child_observations)
            step_output = child["output_type"]
        else:
            if operation["op"] == "sequence_map_text":
                mapped = []
                for item_index, item in enumerate(result):
                    mapped_item, child_observations = (
                        _execute_program_with_conditions(item,
                            operation["program"], "text", "text",
                            path=operation_path + (item_index,)))
                    mapped.append(mapped_item)
                    observations.extend(child_observations)
                result = mapped
                step_output = "sequence_text"
            else:
                if operation["op"] == "text_replace_after_token":
                    count = _conditional_text_match_count(result, operation)
                    observations.append({
                        "operation_path": list(operation_path),
                        "predicate": "preceding_token_immediately_before_target_token",
                        "preceding_token": operation["preceding_token"],
                        "target_token": operation["target_token"],
                        "match_count": count,
                        "satisfied": count > 0,
                    })
                _, step_output, _ = _validate_op(operation)
                result = _apply_op(result, operation)
        _type_of(result, step_output)
    _type_of(result, output_type)
    return result, observations


def predict_experimental_candidate_with_conditions(
        candidate: Mapping[str, Any], value: Any) -> dict[str, Any]:
    """Report a candidate prediction separately from its explicit condition.

    Applicability describes only predicates encoded in the program. It does
    not establish relevance to a real task, context, or user request and grants
    no execution authority.
    """
    if not isinstance(candidate, Mapping):
        raise ExperimentalProcedureError("procedure_candidate_invalid")
    semantic = {key: item for key, item in candidate.items()
        if key != "candidate_digest"}
    if (set(candidate) != set(semantic) | {"candidate_digest"}
            or candidate.get("schema_version") != COMPOSITION_SCHEMA_VERSION
            or candidate.get("candidate_digest") != _digest(semantic)
            or candidate.get("qualification_status") != "candidate"
            or candidate.get("authority") is not False
            or candidate.get("production_eligible") is not False
            or candidate.get("persistent_write_performed") is not False):
        raise ExperimentalProcedureError(
            "procedure_candidate_digest_or_posture_invalid")
    _type_of(value, candidate["input_type"])
    program = _validate_program(candidate["program"],
        candidate["input_type"], candidate["output_type"])
    component_skills = [op["skill"] for op in program
        if op["op"] == "procedure_call"]
    if component_skills and (
            [skill["skill_digest"] for skill in component_skills]
                != candidate.get("source_skill_digests")
            or [skill["skill_id"] for skill in component_skills]
                != candidate.get("source_skill_ids")
            or [skill["recurrence_context_id"] for skill in component_skills]
                != candidate.get("source_context_ids")):
        raise ExperimentalProcedureError(
            "procedure_candidate_component_binding_mismatch")
    prediction, conditions = _execute_program_with_conditions(
        value, program, candidate["input_type"], candidate["output_type"])
    if not conditions:
        status, applicable = "unconditional", True
    elif len(conditions) == 1:
        applicable = conditions[0]["satisfied"]
        status = "condition_satisfied" if applicable else "condition_not_satisfied"
    else:
        applicable = None
        status = "multiple_conditions_unresolved"
    body = {
        "schema_version": "sentientos.experimental_candidate_condition_prediction:v1",
        "candidate_digest": candidate["candidate_digest"],
        "input_digest": _digest({
            "input_type": candidate["input_type"], "value": value}),
        "rule_prediction": prediction,
        "condition_observations": conditions,
        "applicability_status": status,
        "applicable": applicable,
        "committed_answer": prediction if applicable is True else None,
        "applicability_scope": "explicit_program_predicates_only",
        "applicability_assessed": len(conditions) <= 1,
        "application_selected": applicable is True,
        "authority": False,
        "persistent_write_performed": False,
    }
    return {**body, "prediction_digest": _digest(body)}


def verify_experimental_candidate_condition_prediction(
        *, receipt: Mapping[str, Any], candidate: Mapping[str, Any],
        value: Any) -> dict[str, Any]:
    expected = predict_experimental_candidate_with_conditions(candidate, value)
    if not isinstance(receipt, Mapping) or dict(receipt) != expected:
        raise ExperimentalProcedureError(
            "procedure_candidate_condition_prediction_binding_invalid")
    return dict(expected)


VALIDATION_RECEIPT_SCHEMA_VERSION = "sentientos.experimental_procedure_validation:v1"


def validate_experimental_candidate(*, candidate: Mapping[str, Any],
        acquisition_examples: Sequence[Mapping[str, Any]],
        validation_examples: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Validate a candidate against disjoint, context-bound exact examples.

    Example rows contain input, expected_output, and
    recurrence_context_id. The receipt proves agreement only on these rows.
    """
    if not isinstance(candidate, Mapping):
        raise ExperimentalProcedureError("procedure_candidate_invalid")
    semantic_candidate = {key: value for key, value in candidate.items()
        if key != "candidate_digest"}
    if (candidate.get("schema_version") != COMPOSITION_SCHEMA_VERSION
            or candidate.get("candidate_digest") != _digest(semantic_candidate)
            or candidate.get("qualification_status") != "candidate"
            or candidate.get("authority") is not False):
        raise ExperimentalProcedureError("procedure_candidate_digest_or_posture_invalid")
    if (not isinstance(acquisition_examples, Sequence)
            or isinstance(acquisition_examples, (str, bytes))
            or not 1 <= len(acquisition_examples) <= 64
            or not isinstance(validation_examples, Sequence)
            or isinstance(validation_examples, (str, bytes))
            or not 2 <= len(validation_examples) <= 64):
        raise ExperimentalProcedureError("procedure_validation_examples_invalid")
    target_context = candidate.get("target_recurrence_context_id")
    _check_context(target_context)
    acquired, checked = [], []
    acquired_inputs = set()
    for row in acquisition_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"input", "expected_output", "recurrence_context_id"}
                or row["recurrence_context_id"] != target_context):
            raise ExperimentalProcedureError("procedure_acquisition_example_invalid")
        _type_of(row["input"], candidate["input_type"])
        _type_of(row["expected_output"], candidate["output_type"])
        encoded = _canonical(row["input"])
        if encoded in acquired_inputs:
            raise ExperimentalProcedureError("procedure_acquisition_input_repeated")
        acquired_inputs.add(encoded)
        if execute_experimental_candidate(candidate, row["input"]) != row["expected_output"]:
            raise ExperimentalProcedureError("procedure_acquisition_mismatch")
        acquired.append({"input": row["input"], "expected_output": row["expected_output"]})
    validation_inputs = set()
    for row in validation_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"input", "expected_output", "recurrence_context_id"}
                or row["recurrence_context_id"] != target_context):
            raise ExperimentalProcedureError("procedure_validation_example_invalid")
        _type_of(row["input"], candidate["input_type"])
        _type_of(row["expected_output"], candidate["output_type"])
        encoded = _canonical(row["input"])
        if encoded in acquired_inputs:
            raise ExperimentalProcedureError("procedure_validation_input_overlaps_acquisition")
        if encoded in validation_inputs:
            raise ExperimentalProcedureError("procedure_validation_input_repeated")
        validation_inputs.add(encoded)
        observed = execute_experimental_candidate(candidate, row["input"])
        if observed != row["expected_output"]:
            raise ExperimentalProcedureError("procedure_validation_mismatch")
        checked.append({"input": row["input"], "expected_output": row["expected_output"]})
    semantic_receipt = {
        "schema_version": VALIDATION_RECEIPT_SCHEMA_VERSION,
        "status": "held_out_procedure_validation_passed",
        "candidate_digest": candidate["candidate_digest"],
        "program_digest": _program_digest(candidate["program"]),
        "input_type": candidate["input_type"],
        "output_type": candidate["output_type"],
        "acquisition_inputs": [row["input"] for row in acquired],
        "acquisition_input_digest": _digest(sorted(
            item.decode("utf-8") for item in acquired_inputs)),
        "validation_rows": checked,
        "validation_rows_digest": _digest(checked),
        "validation_input_digest": _digest(sorted(
            item.decode("utf-8") for item in validation_inputs)),
        "validation_count": len(checked),
        "target_recurrence_context_id": target_context,
        "scope": "exact_agreement_on_bound_held_out_inputs_only",
        "authority": False,
    }
    return {**semantic_receipt, "validation_digest": _digest(semantic_receipt)}


def _verify_validation_receipt(receipt: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(receipt, Mapping):
        raise ExperimentalProcedureError("procedure_validation_receipt_invalid")
    semantic = {key: value for key, value in receipt.items()
        if key != "validation_digest"}
    if (set(receipt) != set(semantic) | {"validation_digest"}
            or receipt.get("schema_version") != VALIDATION_RECEIPT_SCHEMA_VERSION
            or receipt.get("status") != "held_out_procedure_validation_passed"
            or receipt.get("authority") is not False
            or receipt.get("scope") != "exact_agreement_on_bound_held_out_inputs_only"
            or receipt.get("validation_digest") != _digest(semantic)
            or type(receipt.get("validation_count")) is not int
            or not 2 <= receipt["validation_count"] <= 64
            or not isinstance(receipt.get("validation_rows"), list)
            or len(receipt["validation_rows"]) != receipt["validation_count"]
            or receipt.get("validation_rows_digest") != _digest(receipt["validation_rows"])):
        raise ExperimentalProcedureError("procedure_validation_receipt_digest_invalid")
    _check_digest(receipt.get("candidate_digest"),
        "procedure_validation_candidate_digest_invalid")
    _check_digest(receipt.get("program_digest"),
        "procedure_validation_program_digest_invalid")
    _check_digest(receipt.get("acquisition_input_digest"),
        "procedure_acquisition_input_digest_invalid")
    _check_context(receipt.get("target_recurrence_context_id"))
    if (receipt.get("input_type") not in _ALLOWED_INPUT_TYPES
            or receipt.get("output_type") not in _ALLOWED_OUTPUT_TYPES):
        raise ExperimentalProcedureError("procedure_validation_types_invalid")
    acquisition_inputs = receipt.get("acquisition_inputs")
    if (not isinstance(acquisition_inputs, list)
            or not 1 <= len(acquisition_inputs) <= 64):
        raise ExperimentalProcedureError("procedure_acquisition_inputs_invalid")
    acquisition_keys = [_canonical(value).decode("utf-8")
        for value in acquisition_inputs]
    for value in acquisition_inputs:
        _type_of(value, receipt["input_type"])
    if len(set(acquisition_keys)) != len(acquisition_keys):
        raise ExperimentalProcedureError("procedure_acquisition_input_repeated")
    if receipt.get("acquisition_input_digest") != _digest(sorted(acquisition_keys)):
        raise ExperimentalProcedureError("procedure_acquisition_input_digest_invalid")
    for row in receipt["validation_rows"]:
        if not isinstance(row, Mapping) or set(row) != {"input", "expected_output"}:
            raise ExperimentalProcedureError("procedure_validation_row_invalid")
        _type_of(row["input"], receipt["input_type"])
        _type_of(row["expected_output"], receipt["output_type"])
    input_keys = [_canonical(row["input"]).decode("utf-8")
        for row in receipt["validation_rows"]]
    if len(set(input_keys)) != len(input_keys):
        raise ExperimentalProcedureError("procedure_validation_input_repeated")
    if set(input_keys) & set(acquisition_keys):
        raise ExperimentalProcedureError("procedure_validation_input_overlaps_acquisition")
    if receipt.get("validation_input_digest") != _digest(sorted(input_keys)):
        raise ExperimentalProcedureError("procedure_validation_input_digest_invalid")
    return dict(receipt)


def build_target_validated_procedure(*, candidate: Mapping[str, Any],
        validation_receipt: Mapping[str, Any], skill_id: str,
        version: int = 1) -> dict[str, Any]:
    """Create a new experiment-scoped skill bound to a validated candidate.

    This is a versioned projection, not ordinary-memory writeback or authority.
    """
    if not isinstance(candidate, Mapping):
        raise ExperimentalProcedureError("procedure_candidate_invalid")
    semantic_candidate = {key: value for key, value in candidate.items()
        if key != "candidate_digest"}
    if (candidate.get("schema_version") != COMPOSITION_SCHEMA_VERSION
            or candidate.get("candidate_digest") != _digest(semantic_candidate)
            or candidate.get("qualification_status") != "candidate"):
        raise ExperimentalProcedureError("procedure_candidate_digest_or_posture_invalid")
    receipt = _verify_validation_receipt(validation_receipt)
    if (receipt["candidate_digest"] != candidate["candidate_digest"]
            or receipt["program_digest"] != _program_digest(candidate["program"])
            or receipt["target_recurrence_context_id"]
                != candidate["target_recurrence_context_id"]):
        raise ExperimentalProcedureError("procedure_validation_candidate_binding_mismatch")
    bindings = [{"source_id": source_id, "source_digest": source_digest}
        for source_id, source_digest in zip(candidate["source_skill_ids"],
            candidate["source_skill_digests"])]
    skill = build_experimental_procedure(skill_id=skill_id,
        task_family_id=candidate["task_family_id"],
        input_type=candidate["input_type"], output_type=candidate["output_type"],
        program=candidate["program"], source_bindings=bindings,
        recurrence_context_id=candidate["target_recurrence_context_id"],
        dependency_skill_digests=candidate["source_skill_digests"], version=version)
    semantic_skill = {key: value for key, value in skill.items() if key != "skill_digest"}
    semantic_skill["qualification_status"] = "target_validated"
    semantic_skill["validation_receipt_digests"] = [receipt["validation_digest"]]
    semantic_skill["qualification_receipts"] = [dict(receipt)]
    semantic_skill["source_candidate_digest"] = candidate["candidate_digest"]
    return {**semantic_skill, "skill_digest": _digest(semantic_skill)}



def validate_experimental_procedure(*, skill: Mapping[str, Any],
        acquisition_examples: Sequence[Mapping[str, Any]],
        validation_examples: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Validate a primitive candidate on disjoint typed examples."""
    checked_skill = verify_experimental_procedure(skill)
    if checked_skill["qualification_status"] != "candidate":
        raise ExperimentalProcedureError("procedure_source_not_candidate")
    if (not isinstance(acquisition_examples, Sequence)
            or isinstance(acquisition_examples, (str, bytes))
            or not 1 <= len(acquisition_examples) <= 64
            or not isinstance(validation_examples, Sequence)
            or isinstance(validation_examples, (str, bytes))
            or not 2 <= len(validation_examples) <= 64):
        raise ExperimentalProcedureError("procedure_validation_examples_invalid")
    context = checked_skill["recurrence_context_id"]
    acquired_inputs = set()
    for row in acquisition_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"input", "expected_output", "recurrence_context_id"}
                or row["recurrence_context_id"] != context):
            raise ExperimentalProcedureError("procedure_acquisition_example_invalid")
        _type_of(row["input"], checked_skill["input_type"])
        _type_of(row["expected_output"], checked_skill["output_type"])
        if _canonical(row["input"]) in acquired_inputs:
            raise ExperimentalProcedureError("procedure_acquisition_input_repeated")
        acquired_inputs.add(_canonical(row["input"]))
        if execute_experimental_procedure(checked_skill, row["input"]) != row["expected_output"]:
            raise ExperimentalProcedureError("procedure_acquisition_mismatch")
    validation_inputs = set()
    rows = []
    for row in validation_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"input", "expected_output", "recurrence_context_id"}
                or row["recurrence_context_id"] != context):
            raise ExperimentalProcedureError("procedure_validation_example_invalid")
        _type_of(row["input"], checked_skill["input_type"])
        _type_of(row["expected_output"], checked_skill["output_type"])
        encoded = _canonical(row["input"])
        if encoded in acquired_inputs:
            raise ExperimentalProcedureError("procedure_validation_input_overlaps_acquisition")
        if encoded in validation_inputs:
            raise ExperimentalProcedureError("procedure_validation_input_repeated")
        validation_inputs.add(encoded)
        observed = execute_experimental_procedure(checked_skill, row["input"])
        if observed != row["expected_output"]:
            raise ExperimentalProcedureError("procedure_validation_mismatch")
        rows.append({"input": row["input"], "expected_output": row["expected_output"]})
    semantic = {
        "schema_version": VALIDATION_RECEIPT_SCHEMA_VERSION,
        "status": "held_out_procedure_validation_passed",
        "candidate_digest": checked_skill["skill_digest"],
        "program_digest": _program_digest(checked_skill["program"]),
        "input_type": checked_skill["input_type"],
        "output_type": checked_skill["output_type"],
        "acquisition_inputs": [row["input"] for row in acquisition_examples],
        "acquisition_input_digest": _digest(sorted(
            item.decode("utf-8") for item in acquired_inputs)),
        "validation_rows": rows,
        "validation_rows_digest": _digest(rows),
        "validation_input_digest": _digest(sorted(
            item.decode("utf-8") for item in validation_inputs)),
        "validation_count": len(rows),
        "target_recurrence_context_id": context,
        "scope": "exact_agreement_on_bound_held_out_inputs_only",
        "authority": False,
    }
    return {**semantic, "validation_digest": _digest(semantic)}


def build_target_validated_procedure_from_skill(*, skill: Mapping[str, Any],
        validation_receipt: Mapping[str, Any], skill_id: str) -> dict[str, Any]:
    """Version a primitive procedure after its independent held-out pass."""
    checked_skill = verify_experimental_procedure(skill)
    if checked_skill["qualification_status"] != "candidate":
        raise ExperimentalProcedureError("procedure_source_not_candidate")
    receipt = _verify_validation_receipt(validation_receipt)
    if (receipt["candidate_digest"] != checked_skill["skill_digest"]
            or receipt["program_digest"] != _program_digest(checked_skill["program"])
            or receipt["target_recurrence_context_id"]
                != checked_skill["recurrence_context_id"]
            or receipt["input_type"] != checked_skill["input_type"]
            or receipt["output_type"] != checked_skill["output_type"]):
        raise ExperimentalProcedureError("procedure_validation_candidate_binding_mismatch")
    if not isinstance(skill_id, str) or not skill_id or len(skill_id) > 256:
        raise ExperimentalProcedureError("procedure_identity_invalid")
    semantic = {key: value for key, value in checked_skill.items()
        if key != "skill_digest"}
    semantic["skill_id"] = skill_id
    semantic["version"] = checked_skill["version"] + 1
    semantic["qualification_status"] = "target_validated"
    semantic["validation_receipt_digests"] = [receipt["validation_digest"]]
    semantic["qualification_receipts"] = [dict(receipt)]
    semantic["source_candidate_digest"] = checked_skill["skill_digest"]
    return {**semantic, "skill_digest": _digest(semantic)}


LEARNER_PROJECTION_BINDING_SCHEMA_VERSION = (
    "sentientos.experimental_procedure_learner_projection_binding:v1")


def build_learner_procedure_projection(*, qualified_skill: Mapping[str, Any],
        learner_skill_id: str) -> dict[str, Any]:
    """Copy qualified behavior into a learner-safe, explicitly unqualified skill.

    Qualification receipts and nested qualified-call records are omitted. The
    primitive operation sequence is expanded and revalidated as a fresh
    candidate, so the resulting digest identifies exactly the executable
    behavior while making no qualification claim.
    """
    checked = verify_experimental_procedure(qualified_skill)
    if checked["qualification_status"] != "target_validated":
        raise ExperimentalProcedureError("procedure_projection_source_unqualified")
    operations = _program_semantics(checked["program"])
    if len(operations) > _MAX_PROGRAM:
        raise ExperimentalProcedureError("procedure_projection_program_too_large")
    return build_experimental_procedure(
        skill_id=learner_skill_id,
        task_family_id=checked["task_family_id"],
        input_type=checked["input_type"],
        output_type=checked["output_type"],
        program=operations,
        source_bindings=checked["source_bindings"],
        recurrence_context_id=checked["recurrence_context_id"],
        dependency_skill_digests=checked["dependency_skill_digests"],
        version=checked["version"],
    )


def build_private_learner_projection_binding(*,
        qualified_skill: Mapping[str, Any],
        learner_projection: Mapping[str, Any]) -> dict[str, Any]:
    """Build a scorer-private link from a learner projection to full evidence.

    This record contains no qualification rows. The scorer must retain the
    supplied qualified skill and this binding in private custody; a content
    digest alone does not authenticate the scorer or enforce filesystem access.
    """
    checked = verify_experimental_procedure(qualified_skill)
    projection = verify_experimental_procedure(learner_projection)
    if checked["qualification_status"] != "target_validated":
        raise ExperimentalProcedureError("procedure_projection_source_unqualified")
    if projection["qualification_status"] != "candidate":
        raise ExperimentalProcedureError("procedure_projection_not_candidate")
    same_binding = all(projection[field] == checked[field] for field in (
        "task_family_id", "input_type", "output_type",
        "recurrence_context_id", "source_bindings", "dependency_skill_digests"))
    if (not same_binding
            or _program_digest(projection["program"])
                != _program_digest(checked["program"])):
        raise ExperimentalProcedureError("procedure_projection_binding_mismatch")
    receipts = checked["qualification_receipts"]
    semantic = {
        "schema_version": LEARNER_PROJECTION_BINDING_SCHEMA_VERSION,
        "qualified_skill_digest": checked["skill_digest"],
        "learner_projection_digest": projection["skill_digest"],
        "program_digest": _program_digest(checked["program"]),
        "recurrence_context_id": checked["recurrence_context_id"],
        "input_type": checked["input_type"],
        "output_type": checked["output_type"],
        "validation_receipt_digests": checked["validation_receipt_digests"],
        "qualification_count": sum(row["validation_count"] for row in receipts),
        "learner_visible": False,
        "authority": False,
    }
    return {**semantic, "binding_digest": _digest(semantic)}


def verify_private_learner_projection_binding(*,
        binding: Mapping[str, Any], qualified_skill: Mapping[str, Any],
        learner_projection: Mapping[str, Any]) -> dict[str, Any]:
    """Verify scorer-private evidence and exact learner projection linkage."""
    expected = build_private_learner_projection_binding(
        qualified_skill=qualified_skill, learner_projection=learner_projection)
    if not isinstance(binding, Mapping) or dict(binding) != expected:
        raise ExperimentalProcedureError("procedure_projection_binding_invalid")
    return dict(binding)
