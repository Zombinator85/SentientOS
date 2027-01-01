"""Independent reference scorer for private Boolean procedure-cycle tasks.

This module intentionally does not import the procedural skill runtime. Task
plans contain a hidden, bounded reference program and a random custody nonce;
the experiment runner receives task inputs and acquisition labels through its
own channel. Scoring output contains counts and commitments, never answer
values or the hidden program.
"""
from __future__ import annotations

import base64
import hashlib
import itertools
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any


TASK_SCHEMA = "sentientos.boolean_procedure_cycle_task:v1"
TASK_SCHEMA_V2 = "sentientos.boolean_procedure_cycle_task:v2"
RESPONSE_SCHEMA = "sentientos.boolean_procedure_cycle_response:v1"
PROGRAM_RESPONSE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_program_response:v1")
SCORE_SCHEMA = "sentientos.boolean_procedure_cycle_score:v1"
ATTESTATION_SCHEMA = "sentientos.boolean_procedure_score_attestation:v1"
ROSTER_SCHEMA = "sentientos.boolean_procedure_cycle_roster:v2"
ROSTER_AUDIT_SCHEMA = "sentientos.boolean_procedure_cycle_roster_audit:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_CONTEXT = re.compile(r"ctx_[0-9a-f]{64}\Z")
_NONCE = re.compile(r"[0-9a-f]{64}\Z")
_MAX_INT = 1_000_000
_MAX_STRING = 4096
_MAX_SEQUENCE = 256
_MAX_PROGRAM = 16
TEXT_CANDIDATE_GRAMMAR = "sentientos.text_candidate_grammar:tokens-v2"
TEXT_OPERATOR_PROFILE_DEPTHS = {
    "conditional-modulo3": 2,
    "double-conditional-modulo3": 3,
}
TEXT_OPERATOR_PROFILE_OPERATORS = {
    "conditional-modulo3": (
        "text_replace_after_token", "text_length_modulo"),
    "double-conditional-modulo3": (
        "text_replace_after_token", "text_replace_after_token",
        "text_length_modulo"),
}
TEXT_MODULO_CANDIDATE_GRAMMAR = (
    "sentientos.text_modulo_candidate_grammar:tokens-v1")
SEQUENCE_CANDIDATE_GRAMMAR = (
    "sentientos.boolean_procedure_candidate_search:typed-sequence-v1")
_CERTIFIED_TEXT_TASK_FAMILY = "typed-text-boolean-cycle-v2"
_CERTIFIED_SEQUENCE_TASK_FAMILY = "sequence-procedure-typed-v1"
CYCLE_CONDITIONS = (
    "no-library-no-history",
    "library-no-history",
    "no-library-static-history",
    "library-static-history",
    "no-library-cumulative-history",
    "library-cumulative-history",
    "ordinary-exposure",
)
MIN_TARGET_TASKS_PER_GENERATION = 2
# Three generations of 134 targets provide a bounded 402-target cohort for
# full-lifecycle break-even studies while retaining the existing generation
# and custody model.
MAX_TARGET_TASKS_PER_GENERATION = 134
MAX_SEQUENCE_CANDIDATE_PROGRAMS = 8_192


class BooleanProcedureScoreError(ValueError):
    """Raised when a private task plan or response is not scoreable."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _check_input(value: Any, expected_type: str) -> None:
    if expected_type == "integer":
        valid = type(value) is int and abs(value) <= _MAX_INT
    elif expected_type == "text":
        valid = isinstance(value, str) and len(value) <= _MAX_STRING
    elif expected_type == "sequence_text":
        valid = (isinstance(value, list) and len(value) <= _MAX_SEQUENCE
            and all(isinstance(item, str) and len(item) <= _MAX_STRING
                for item in value))
    elif expected_type == "boolean":
        valid = type(value) is bool
    else:
        raise BooleanProcedureScoreError("boolean_cycle_input_type_invalid")
    if not valid:
        raise BooleanProcedureScoreError("boolean_cycle_probe_input_invalid")


def _operation_signature(operation: Any) -> tuple[str, str]:
    if not isinstance(operation, Mapping) or not isinstance(
            operation.get("op"), str):
        raise BooleanProcedureScoreError("boolean_cycle_program_invalid")
    name = operation["op"]
    if name == "integer_affine":
        if (set(operation) != {"op", "multiplier", "offset"}
                or type(operation["multiplier"]) is not int
                or type(operation["offset"]) is not int
                or not 1 <= abs(operation["multiplier"]) <= 1000
                or abs(operation["offset"]) > _MAX_INT):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "integer", "integer"
    if name == "text_reverse":
        if set(operation) != {"op"}:
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "text"
    if name in {"text_prefix", "text_suffix"}:
        if (set(operation) != {"op", "value"}
                or not isinstance(operation["value"], str)
                or len(operation["value"]) > 256):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "text"
    if name == "text_replace_literal":
        if (set(operation) != {"op", "target", "replacement"}
                or not isinstance(operation["target"], str)
                or not operation["target"]
                or not isinstance(operation["replacement"], str)
                or len(operation["target"]) > 256
                or len(operation["replacement"]) > 256):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "text"
    if name == "text_replace_after_token":
        if (set(operation) != {"op", "preceding_token", "target_token",
                "replacement"}
                or any(not isinstance(operation[key], str)
                    for key in ("preceding_token", "target_token",
                        "replacement"))
                or not operation["preceding_token"]
                or not operation["target_token"]
                or any(len(operation[key]) > 256 for key in (
                    "preceding_token", "target_token", "replacement"))
                or any(any(char.isspace() for char in operation[key])
                    for key in ("preceding_token", "target_token"))):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "text"
    if name in {"integer_equals", "integer_greater_than"}:
        if (set(operation) != {"op", "value"}
                or type(operation["value"]) is not int
                or abs(operation["value"]) > _MAX_INT):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "integer", "boolean"
    if name == "integer_multiple_of":
        if (set(operation) != {"op", "divisor"}
                or type(operation["divisor"]) is not int
                or not 1 <= operation["divisor"] <= _MAX_INT):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "integer", "boolean"
    if name == "integer_in_closed_range":
        if (set(operation) != {"op", "minimum", "maximum"}
                or type(operation["minimum"]) is not int
                or type(operation["maximum"]) is not int
                or abs(operation["minimum"]) > _MAX_INT
                or abs(operation["maximum"]) > _MAX_INT
                or operation["minimum"] > operation["maximum"]):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "integer", "boolean"
    if name in {"text_contains_literal", "text_starts_with_literal",
            "text_ends_with_literal"}:
        if (set(operation) != {"op", "value"}
                or not isinstance(operation["value"], str)
                or not operation["value"] or len(operation["value"]) > 256):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "boolean"
    if name == "text_length_parity":
        if (set(operation) != {"op", "parity"}
                or type(operation["parity"]) is not int
                or operation["parity"] not in {0, 1}):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "boolean"
    if name == "text_length_modulo":
        if (set(operation) != {"op", "modulus", "residue"}
                or type(operation["modulus"]) is not int
                or not 2 <= operation["modulus"] <= 16
                or type(operation["residue"]) is not int
                or not 0 <= operation["residue"] < operation["modulus"]):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "text", "boolean"
    if name in {"sequence_contains_literal",
            "sequence_first_contains_literal", "sequence_last_contains_literal"}:
        if (set(operation) != {"op", "value"}
                or not isinstance(operation["value"], str)
                or not operation["value"] or len(operation["value"]) > 256):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "boolean"
    if name == "sequence_join_whitespace":
        if set(operation) != {"op"}:
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "text"
    if name == "sequence_reverse":
        if set(operation) != {"op"}:
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "sequence_text"
    if name == "sequence_rotate_left":
        if (set(operation) != {"op", "amount"}
                or type(operation["amount"]) is not int
                or abs(operation["amount"]) > _MAX_SEQUENCE):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "sequence_text"
    if name == "sequence_map_text":
        required = {"op", "source_skill_id", "source_skill_digest",
            "source_program_digest", "program"}
        if (set(operation) != required
                or not isinstance(operation["source_skill_id"], str)
                or _ID.fullmatch(operation["source_skill_id"]) is None
                or not _is_digest(operation["source_skill_digest"])
                or not _is_digest(operation["source_program_digest"])
                or not isinstance(operation["program"], list)
                or not 1 <= len(operation["program"]) <= _MAX_PROGRAM):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        inner_type = "text"
        for inner in operation["program"]:
            inner_input, inner_output = _operation_signature(inner)
            if inner_input != inner_type or inner_output != "text":
                raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
            if inner["op"] in {"sequence_map_text", "sequence_reverse",
                    "sequence_join_whitespace", "sequence_rotate_left"}:
                raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
            inner_type = inner_output
        if _digest(operation["program"]) != operation["source_program_digest"]:
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "sequence_text"
    if name == "sequence_map_text_template":
        required = {"op", "template_digest", "source_archive_digest",
            "abstraction_digest", "program"}
        if (set(operation) != required
                or not _is_digest(operation["template_digest"])
                or not _is_digest(operation["source_archive_digest"])
                or not _is_digest(operation["abstraction_digest"])
                or not isinstance(operation["program"], list)
                or not 1 <= len(operation["program"]) <= _MAX_PROGRAM):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        for inner in operation["program"]:
            inner_input, inner_output = _operation_signature(inner)
            if (inner_input != "text" or inner_output != "text"
                    or inner["op"] in {"sequence_map_text",
                        "sequence_map_text_template", "sequence_reverse",
                        "sequence_join_whitespace", "sequence_rotate_left"}):
                raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "sequence_text"
    if name == "sequence_length_parity":
        if (set(operation) != {"op", "parity"}
                or type(operation["parity"]) is not int
                or operation["parity"] not in {0, 1}):
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "sequence_text", "boolean"
    if name == "boolean_not":
        if set(operation) != {"op"}:
            raise BooleanProcedureScoreError("boolean_cycle_operation_invalid")
        return "boolean", "boolean"
    raise BooleanProcedureScoreError("boolean_cycle_operation_not_supported")


def _validate_task(task: Mapping[str, Any]) -> dict[str, Any]:
    expected = {"schema_version", "task_id", "task_family_id",
        "input_type", "program", "recurrence_context_id",
        "recurrence_context_status", "custody_nonce", "probe_rows"}
    if not isinstance(task, Mapping):
        raise BooleanProcedureScoreError("boolean_cycle_task_invalid")
    schema = task.get("schema_version")
    if schema == TASK_SCHEMA_V2:
        expected |= {"source_procedure_archive_digest", "source_skill_digests"}
    if (set(task) != expected
            or schema not in {TASK_SCHEMA, TASK_SCHEMA_V2}
            or not isinstance(task.get("task_id"), str)
            or _ID.fullmatch(task["task_id"]) is None
            or not isinstance(task.get("task_family_id"), str)
            or _ID.fullmatch(task["task_family_id"]) is None
            or not isinstance(task.get("input_type"), str)
            or task["input_type"] not in {
                "integer", "text", "sequence_text"}
            or not isinstance(task.get("recurrence_context_id"), str)
            or _CONTEXT.fullmatch(task["recurrence_context_id"]) is None
            or task.get("recurrence_context_status") != "stable"
            or not isinstance(task.get("custody_nonce"), str)
            or _NONCE.fullmatch(task["custody_nonce"]) is None
            or not isinstance(task.get("program"), list)
            or not 1 <= len(task["program"]) <= _MAX_PROGRAM
            or not isinstance(task.get("probe_rows"), list)
            or not task["probe_rows"]):
        raise BooleanProcedureScoreError("boolean_cycle_task_invalid")

    if schema == TASK_SCHEMA_V2:
        digests = task["source_skill_digests"]
        if (not _is_digest(task["source_procedure_archive_digest"])
                or not isinstance(digests, list)
                or any(not _is_digest(item) for item in digests)
                or digests != sorted(set(digests))):
            raise BooleanProcedureScoreError("boolean_cycle_task_invalid")

    prior_type = task["input_type"]
    for operation in task["program"]:
        operation_input, operation_output = _operation_signature(operation)
        if operation_input != prior_type:
            raise BooleanProcedureScoreError("boolean_cycle_program_type_invalid")
        prior_type = operation_output
        if operation["op"] == "sequence_map_text":
            if (schema != TASK_SCHEMA_V2
                    or operation["source_skill_digest"]
                        not in task["source_skill_digests"]):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_operation_source_unbound")
        if operation["op"] == "sequence_map_text_template":
            if (schema != TASK_SCHEMA_V2
                    or operation["source_archive_digest"]
                        != task["source_procedure_archive_digest"]):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_template_source_unbound")
    if prior_type != "boolean":
        raise BooleanProcedureScoreError("boolean_cycle_program_output_invalid")

    probe_ids: set[str] = set()
    input_digests: set[str] = set()
    role_counts: Counter[str] = Counter()
    for row in task["probe_rows"]:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_id", "role", "input"}
                or not isinstance(row.get("probe_id"), str)
                or _ID.fullmatch(row["probe_id"]) is None
                or row["probe_id"] in probe_ids
                or not isinstance(row.get("role"), str)
                or row["role"] not in {
                    "acquisition", "qualification", "heldout"}):
            raise BooleanProcedureScoreError("boolean_cycle_probe_row_invalid")
        _check_input(row["input"], task["input_type"])
        input_digest = _digest(row["input"])
        if input_digest in input_digests:
            raise BooleanProcedureScoreError("boolean_cycle_probe_overlap_invalid")
        probe_ids.add(row["probe_id"])
        input_digests.add(input_digest)
        role_counts[row["role"]] += 1
    if (not role_counts["acquisition"] or not role_counts["qualification"]
            or not role_counts["heldout"]):
        raise BooleanProcedureScoreError("boolean_cycle_probe_roles_incomplete")
    return dict(task)


def boolean_procedure_task_digest(*, task: Mapping[str, Any]) -> str:
    """Return a nonce-bound task commitment suitable for a response packet."""
    return _digest(_validate_task(task))


def release_boolean_procedure_acquisition_examples(*,
        task: Mapping[str, Any]) -> dict[str, Any]:
    """Release only the preregistered source examples to an acquisition arm."""
    checked_task = _validate_task(task)
    examples = [{"probe_id": row["probe_id"], "input": row["input"],
        "expected_output": _reference_answer(checked_task, row["input"])}
        for row in checked_task["probe_rows"]
        if row["role"] == "acquisition"]
    semantic = {"schema_version":
            "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": _digest(checked_task),
        "examples": examples,
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False}
    return {**semantic, "release_digest": _digest(semantic)}


def release_boolean_procedure_scoring_probes(*,
        task: Mapping[str, Any]) -> dict[str, Any]:
    """Release qualification/held-out inputs without the reference program."""
    checked_task = _validate_task(task)
    probes = [{"probe_id": row["probe_id"], "role": row["role"],
        "input": row["input"]}
        for row in checked_task["probe_rows"]
        if row["role"] in {"qualification", "heldout"}]
    semantic = {
        "schema_version": "sentientos.boolean_procedure_scoring_probes:v1",
        "task_digest": _digest(checked_task),
        "probes": probes,
        "answer_values_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _sequence_depth_certificate_matches(*, task: Mapping[str, Any],
        certificate: Mapping[str, Any]) -> bool:
    """Check an independent sequence-depth certificate against its task."""
    expected_fields = {"schema_version", "task_digest",
        "procedure_archive_digest", "library_inventory_digest",
        "candidate_grammar_id", "search_status", "candidate_count",
        "acquisition_probe_count", "qualification_probe_count",
        "heldout_probe_count", "heldout_answers_accessed",
        "target_program_depth", "minimum_candidate_depth",
        "minimum_depth_fitting_candidate_count",
        "target_program_fits_visible_examples",
        "target_program_is_minimum_depth_candidate",
        "minimum_depth_verified", "answer_values_recorded", "authority",
        "certificate_digest"}
    if not isinstance(certificate, Mapping) or set(certificate) != expected_fields:
        return False
    semantic = {key: value for key, value in certificate.items()
        if key != "certificate_digest"}
    roles = Counter(row["role"] for row in task["probe_rows"])
    target_depth = _recursive_program_cost(task["program"])
    return (certificate.get("schema_version")
            == "sentientos.boolean_procedure_sequence_minimum_depth:v1"
        and certificate.get("task_digest") == _digest(task)
        and certificate.get("procedure_archive_digest")
            == task.get("source_procedure_archive_digest")
        and isinstance(certificate.get("library_inventory_digest"), str)
        and _DIGEST.fullmatch(certificate["library_inventory_digest"]) is not None
        and certificate.get("candidate_grammar_id") == SEQUENCE_CANDIDATE_GRAMMAR
        and certificate.get("search_status") == "search_exhausted"
        and type(certificate.get("candidate_count")) is int
        and 1 <= certificate["candidate_count"]
            <= MAX_SEQUENCE_CANDIDATE_PROGRAMS
        and certificate.get("acquisition_probe_count") == roles["acquisition"]
        and certificate.get("qualification_probe_count") == roles["qualification"]
        and certificate.get("heldout_probe_count") == roles["heldout"]
        and certificate.get("heldout_answers_accessed") is False
        and certificate.get("target_program_depth") == target_depth
        and certificate.get("minimum_candidate_depth") == target_depth
        and type(certificate.get("minimum_depth_fitting_candidate_count")) is int
        and certificate["minimum_depth_fitting_candidate_count"] >= 1
        and certificate.get("target_program_fits_visible_examples") is True
        and certificate.get("target_program_is_minimum_depth_candidate") is True
        and certificate.get("minimum_depth_verified") is True
        and certificate.get("answer_values_recorded") is False
        and certificate.get("authority") is False
        and certificate.get("certificate_digest") == _digest(semantic))


def audit_boolean_procedure_cycle_roster(*,
        cohort: Mapping[str, Any],
        sequence_minimum_depth_certificates: Mapping[str, Mapping[str, Any]]
            | None = None) -> dict[str, Any]:
    """Validate matched conditions and certified cycle task complexity.

    The cohort object contains private task plans. This audit returns only
    nonce-bound commitments and task counts; it does not return task inputs or
    reference programs and never evaluates reference answers.
    """
    expected_fields = {"schema_version", "cohort_id", "cycle_design_digest",
        "target_tasks_per_generation", "conditions", "generations"}
    scheduled_fields = expected_fields | {"target_depths_by_generation"}
    profiled_fields = scheduled_fields | {"target_profile_ids_by_generation"}
    schedule = (cohort.get("target_depths_by_generation")
        if isinstance(cohort, Mapping) else None)
    profile_schedule = (cohort.get("target_profile_ids_by_generation")
        if isinstance(cohort, Mapping) else None)
    target_count = (cohort.get("target_tasks_per_generation")
        if isinstance(cohort, Mapping) else None)
    if (not isinstance(cohort, Mapping)
            or set(cohort) not in (expected_fields, scheduled_fields,
            profiled_fields)
            or cohort.get("schema_version") != ROSTER_SCHEMA
            or not isinstance(cohort.get("cohort_id"), str)
            or _ID.fullmatch(cohort["cohort_id"]) is None
            or not isinstance(cohort.get("cycle_design_digest"), str)
            or _DIGEST.fullmatch(cohort["cycle_design_digest"]) is None
            or type(target_count) is not int
                or not MIN_TARGET_TASKS_PER_GENERATION
                    <= target_count <= MAX_TARGET_TASKS_PER_GENERATION
            or ("target_depths_by_generation" in cohort
                and (not isinstance(schedule, list) or len(schedule) != 3
                    or not (
                        all(type(depth) is int and depth in {1, 2, 3}
                            for depth in schedule)
                        or all(isinstance(depths, list)
                            and len(depths) == target_count
                            and all(type(depth) is int and depth in {1, 2, 3}
                                for depth in depths)
                            for depths in schedule))))
            or ("target_profile_ids_by_generation" in cohort
                and (not isinstance(profile_schedule, list)
                    or len(profile_schedule) != 3
                    or not isinstance(schedule, list)
                    or any(not isinstance(row, list) or len(row) != target_count
                        or any(not isinstance(profile_id, str)
                            or profile_id not in TEXT_OPERATOR_PROFILE_DEPTHS
                            for profile_id in row)
                        for row in profile_schedule)
                    or schedule != [[TEXT_OPERATOR_PROFILE_DEPTHS[profile_id]
                        for profile_id in row] for row in profile_schedule]))
            or not isinstance(cohort.get("conditions"), list)
            or tuple(cohort["conditions"]) != CYCLE_CONDITIONS
            or any(not isinstance(condition, str)
                or _ID.fullmatch(condition) is None
                for condition in cohort["conditions"])
            or len(set(cohort["conditions"])) != len(cohort["conditions"])
            or not isinstance(cohort.get("generations"), list)
            or len(cohort["generations"]) < 3):
        raise BooleanProcedureScoreError("boolean_cycle_roster_invalid")

    if (sequence_minimum_depth_certificates is not None
            and not isinstance(sequence_minimum_depth_certificates, Mapping)):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_depth_certificates_invalid")
    conditions = cohort["conditions"]
    seen_generation_ids: set[str] = set()
    seen_task_ids: set[str] = set()
    seen_contexts: set[str] = set()
    seen_inputs: set[str] = set()
    seen_programs: set[str] = set()
    generation_rows: list[dict[str, Any]] = []
    previous_max_depth = 0
    unique_task_count = 0
    common_family: str | None = None
    for expected_index, generation in enumerate(cohort["generations"]):
        if (not isinstance(generation, Mapping)
                or set(generation) != {"generation_index", "generation_id",
                    "tasks_by_condition"}
                or type(generation.get("generation_index")) is not int
                or generation["generation_index"] != expected_index
                or not isinstance(generation.get("generation_id"), str)
                or _ID.fullmatch(generation["generation_id"]) is None
                or generation["generation_id"] in seen_generation_ids
                or not isinstance(generation.get("tasks_by_condition"), Mapping)
                or set(generation["tasks_by_condition"]) != set(conditions)):
            raise BooleanProcedureScoreError("boolean_cycle_roster_generation_invalid")
        seen_generation_ids.add(generation["generation_id"])

        task_digests_by_condition: dict[str, list[str]] = {}
        checked_tasks_by_digest: dict[str, dict[str, Any]] = {}
        for condition in conditions:
            tasks = generation["tasks_by_condition"][condition]
            if (not isinstance(tasks, list) or len(tasks) != target_count
                    or any(not isinstance(task, Mapping) for task in tasks)):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_condition_tasks_invalid")
            digests: list[str] = []
            for task in tasks:
                checked_task = _validate_task(task)
                if common_family is None:
                    common_family = checked_task["task_family_id"]
                elif checked_task["task_family_id"] != common_family:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_roster_family_mismatch")
                task_digest = _digest(checked_task)
                digests.append(task_digest)
                checked_tasks_by_digest[task_digest] = checked_task
            task_digests_by_condition[condition] = digests
        first_condition = conditions[0]
        reference_digests = task_digests_by_condition[first_condition]
        if (len(set(reference_digests)) != len(reference_digests)
                or any(task_digests_by_condition[condition] != reference_digests
                    for condition in conditions[1:])):
            raise BooleanProcedureScoreError(
                "boolean_cycle_roster_condition_rosters_mismatch")
        if (schedule is not None and reference_digests
                and checked_tasks_by_digest[reference_digests[0]][
                    "task_family_id"] != _CERTIFIED_TEXT_TASK_FAMILY):
            raise BooleanProcedureScoreError(
                "boolean_cycle_roster_depth_schedule_family_invalid")

        depths: list[int] = []
        depth_certificates: list[dict[str, Any]] = []
        generation_programs: set[str] = set()
        generation_contexts: set[str] = set()
        for task_index, task_digest in enumerate(reference_digests):
            task = checked_tasks_by_digest[task_digest]
            if profile_schedule is not None:
                profile_id = profile_schedule[expected_index][task_index]
                if (tuple(operation.get("op")
                        for operation in task["program"])
                        != TEXT_OPERATOR_PROFILE_OPERATORS[profile_id]):
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_roster_profile_mismatch")
            if task["task_family_id"] == _CERTIFIED_TEXT_TASK_FAMILY:
                depth_certificate = audit_text_candidate_minimum_depth(task=task)
                if not depth_certificate["minimum_depth_verified"]:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_task_minimum_depth_not_verified")
                depth_certificates.append(depth_certificate)
            elif (task["task_family_id"] == _CERTIFIED_SEQUENCE_TASK_FAMILY
                    and sequence_minimum_depth_certificates is not None):
                depth_certificate = sequence_minimum_depth_certificates.get(
                    task_digest)
                if (not isinstance(depth_certificate, Mapping)
                        or not _sequence_depth_certificate_matches(
                            task=task, certificate=depth_certificate)):
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_sequence_minimum_depth_certificate_invalid")
                depth_certificates.append({"grammar_id":
                    SEQUENCE_CANDIDATE_GRAMMAR})
            if task["task_id"] in seen_task_ids:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_task_id_reused")
            seen_task_ids.add(task["task_id"])
            context_id = task["recurrence_context_id"]
            if context_id in seen_contexts:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_context_reused")
            generation_contexts.add(context_id)
            program_digest = _digest({"input_type": task["input_type"],
                "program": task["program"]})
            if program_digest in seen_programs:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_program_reused")
            generation_programs.add(program_digest)
            for row in task["probe_rows"]:
                input_digest = _digest({"input_type": task["input_type"],
                    "input": row["input"]})
                if input_digest in seen_inputs:
                    raise BooleanProcedureScoreError(
                        "boolean_cycle_roster_cross_task_input_overlap")
                seen_inputs.add(input_digest)
            depths.append(_recursive_program_cost(task["program"]))
        minimum_depth = min(depths)
        maximum_depth = max(depths)
        is_balanced_sequence = (
            target_count == 6
            and checked_tasks_by_digest[reference_digests[0]]["task_family_id"]
                == _CERTIFIED_SEQUENCE_TASK_FAMILY
            and sequence_minimum_depth_certificates is not None)
        if is_balanced_sequence:
            if Counter(depths) != Counter({2: 2, 3: 2, 4: 2}):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_sequence_depth_balance_invalid")
        elif schedule is not None:
            scheduled_depths = schedule[expected_index]
            if type(scheduled_depths) is int:
                scheduled_depths = [scheduled_depths] * target_count
            if depths != scheduled_depths:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_depth_schedule_mismatch")
        else:
            if minimum_depth <= previous_max_depth:
                raise BooleanProcedureScoreError(
                    "boolean_cycle_roster_difficulty_not_increasing")
            previous_max_depth = maximum_depth
        seen_programs.update(generation_programs)
        seen_contexts.update(generation_contexts)
        unique_task_count += len(reference_digests)
        generation_rows.append({
            "generation_index": expected_index,
            "generation_id": generation["generation_id"],
            "task_count_per_condition": len(reference_digests),
            "task_digests": reference_digests,
            "minimum_program_depth": minimum_depth,
            "maximum_program_depth": maximum_depth,
            "task_depth_counts": [
                {"depth": depth, "count": depths.count(depth)}
                for depth in sorted(set(depths))],
            "minimum_candidate_depth_verified": (
                len(depth_certificates) == len(reference_digests)),
            "candidate_grammar_id": (
                TEXT_CANDIDATE_GRAMMAR
                if len(depth_certificates) == len(reference_digests)
                    and task["task_family_id"] == _CERTIFIED_TEXT_TASK_FAMILY
                else SEQUENCE_CANDIDATE_GRAMMAR
                if len(depth_certificates) == len(reference_digests)
                    and task["task_family_id"] == _CERTIFIED_SEQUENCE_TASK_FAMILY
                else None),
        })

    semantic = {
        "schema_version": ROSTER_AUDIT_SCHEMA,
        "cohort_id": cohort["cohort_id"],
        "cycle_design_digest": cohort["cycle_design_digest"],
        "conditions": list(conditions),
        "generation_count": len(generation_rows),
        "unique_task_count": unique_task_count,
        "matched_task_rosters_verified": True,
        "cross_task_input_overlap_count": 0,
        "cross_generation_program_reuse_count": 0,
        "generation_rows": generation_rows,
        "candidate_grammar_id": (generation_rows[0]["candidate_grammar_id"]
            if generation_rows and generation_rows[0]["candidate_grammar_id"]
                is not None and all(row["candidate_grammar_id"]
                    == generation_rows[0]["candidate_grammar_id"]
                    for row in generation_rows) else None),
        "reference_answers_evaluated": False,
        "answer_values_recorded": False,
        "authority": False,
    }
    return {**semantic, "roster_digest": _digest(semantic)}


def _apply_reference_operation(value: Any,
        operation: Mapping[str, Any]) -> Any:
    name = operation["op"]
    if name == "integer_affine":
        return operation["multiplier"] * value + operation["offset"]
    if name == "text_reverse":
        return value[::-1]
    if name == "text_prefix":
        return operation["value"] + value
    if name == "text_suffix":
        return value + operation["value"]
    if name == "text_replace_literal":
        return value.replace(operation["target"], operation["replacement"])
    if name == "text_replace_after_token":
        parts: list[str] = []
        cursor = 0
        previous_token: str | None = None
        for match in re.finditer(r"\S+", value):
            token = match.group(0)
            parts.append(value[cursor:match.start()])
            parts.append(operation["replacement"]
                if previous_token == operation["preceding_token"]
                and token == operation["target_token"] else token)
            previous_token = token
            cursor = match.end()
        parts.append(value[cursor:])
        return "".join(parts)
    if name == "integer_equals":
        return value == operation["value"]
    if name == "integer_greater_than":
        return value > operation["value"]
    if name == "integer_multiple_of":
        return value % operation["divisor"] == 0
    if name == "integer_in_closed_range":
        return operation["minimum"] <= value <= operation["maximum"]
    if name == "text_contains_literal":
        return operation["value"] in value
    if name == "text_starts_with_literal":
        return value.startswith(operation["value"])
    if name == "text_ends_with_literal":
        return value.endswith(operation["value"])
    if name == "text_length_parity":
        return len(value) % 2 == operation["parity"]
    if name == "text_length_modulo":
        return len(value) % operation["modulus"] == operation["residue"]
    if name == "sequence_contains_literal":
        return any(operation["value"] in item for item in value)
    if name == "sequence_first_contains_literal":
        return bool(value) and operation["value"] in value[0]
    if name == "sequence_last_contains_literal":
        return bool(value) and operation["value"] in value[-1]
    if name == "sequence_length_parity":
        return len(value) % 2 == operation["parity"]
    if name == "sequence_join_whitespace":
        return " ".join(value)
    if name == "sequence_reverse":
        return list(reversed(value))
    if name == "sequence_rotate_left":
        if not value:
            return []
        amount = operation["amount"] % len(value)
        return value[amount:] + value[:amount]
    if name in {"sequence_map_text", "sequence_map_text_template"}:
        return [_apply_text_program(item, operation["program"])
            for item in value]
    if name == "boolean_not":
        return not value
    raise BooleanProcedureScoreError("boolean_cycle_operation_not_supported")


def _apply_text_program(value: str, program: Sequence[Mapping[str, Any]]) -> str:
    result: Any = value
    for operation in program:
        result = _apply_reference_operation(result, operation)
    if not isinstance(result, str):
        raise BooleanProcedureScoreError("boolean_cycle_reference_output_invalid")
    return result


def _reference_answer(task: Mapping[str, Any], value: Any) -> bool:
    result = value
    for operation in task["program"]:
        result = _apply_reference_operation(result, operation)
    if type(result) is not bool:
        raise BooleanProcedureScoreError("boolean_cycle_reference_output_invalid")
    return result


def _recursive_program_cost(program: Sequence[Mapping[str, Any]]) -> int:
    """Count outer operations and every embedded sequence-map operation."""
    return len(program) + sum(len(operation["program"])
        for operation in program if operation.get("op") in {
            "sequence_map_text", "sequence_map_text_template"})


def audit_text_candidate_minimum_depth(*, task: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Prove no shorter candidate fits labeled acquisition/qualification rows.

    This audit is deliberately limited to a finite, declared grammar. Candidate
    constants are nonempty whitespace-delimited tokens observed in acquisition
    or qualification inputs; text transforms are reverse, prefix, suffix,
    literal replacement, or token-conditional replacement; terminal tests are
    literal contains/starts/ends or character-length parity. It does not search
    held-out inputs and does not claim semantic minimality outside this grammar.
    """
    checked = _validate_task(task)
    if checked["input_type"] != "text":
        raise BooleanProcedureScoreError("text_candidate_grammar_input_invalid")
    target_depth = len(checked["program"])
    if target_depth > 3:
        raise BooleanProcedureScoreError("text_candidate_grammar_depth_unsupported")
    rows = [row for row in checked["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    inputs = [row["input"] for row in rows]
    targets = tuple(_reference_answer(checked, value) for value in inputs)
    words = tuple(sorted({word for value in inputs for word in value.split()}))
    if not words:
        raise BooleanProcedureScoreError("text_candidate_grammar_vocabulary_empty")
    word_set = set(words)
    transforms_in_grammar = {"text_reverse", "text_prefix", "text_suffix",
        "text_replace_literal", "text_replace_after_token"}
    terminal = checked["program"][-1]
    if terminal["op"] not in {"text_contains_literal",
            "text_starts_with_literal", "text_ends_with_literal",
            "text_length_parity", "text_length_modulo"}:
        raise BooleanProcedureScoreError(
            "text_candidate_reference_outside_grammar")
    if terminal["op"] == "text_length_modulo":
        if (terminal["modulus"] != 3
                or type(terminal["residue"]) is not int
                or terminal["residue"] not in range(3)):
            raise BooleanProcedureScoreError(
                "text_candidate_reference_outside_grammar")
    elif (terminal["op"] != "text_length_parity"
            and terminal["value"] not in word_set):
        raise BooleanProcedureScoreError(
            "text_candidate_reference_outside_grammar")
    for operation in checked["program"][:-1]:
        name = operation["op"]
        if name not in transforms_in_grammar:
            raise BooleanProcedureScoreError(
                "text_candidate_reference_outside_grammar")
        constants = [operation[key] for key in (
            ("value",) if name in {"text_prefix", "text_suffix"}
            else ("target", "replacement") if name == "text_replace_literal"
            else ("preceding_token", "target_token", "replacement")
            if name == "text_replace_after_token" else ())]
        if any(value not in word_set and value != "" for value in constants):
            raise BooleanProcedureScoreError(
                "text_candidate_reference_outside_grammar")

    def matches(program: Sequence[Mapping[str, Any]],
            values: Sequence[str] = inputs) -> bool:
        return tuple(_reference_answer({"program": list(program)}, value)
            for value in values) == targets

    predicates: list[dict[str, Any]] = [
        {"op": "text_length_parity", "parity": parity}
        for parity in (0, 1)]
    predicates.extend({"op": "text_length_modulo", "modulus": 3,
        "residue": residue} for residue in range(3))
    for word in words:
        predicates.extend((
            {"op": "text_contains_literal", "value": word},
            {"op": "text_starts_with_literal", "value": word},
            {"op": "text_ends_with_literal", "value": word},
        ))

    one_stage_count = len(predicates)
    if any(matches((predicate,)) for predicate in predicates):
        return {"grammar_id": TEXT_CANDIDATE_GRAMMAR,
            "labeled_probe_count": len(rows),
            "observed_token_count": len(words),
            "tested_shorter_candidate_count": one_stage_count,
            "minimum_depth_verified": target_depth == 1}
    if target_depth <= 2:
        return {"grammar_id": TEXT_CANDIDATE_GRAMMAR,
            "labeled_probe_count": len(rows),
            "observed_token_count": len(words),
            "tested_shorter_candidate_count": one_stage_count,
            "minimum_depth_verified": True}

    transforms: list[dict[str, Any]] = [{"op": "text_reverse"}]
    for word in words:
        transforms.extend((
            {"op": "text_prefix", "value": word},
            {"op": "text_suffix", "value": word},
        ))
    replacements = (*words, "")
    for target in words:
        for replacement in replacements:
            transforms.append({"op": "text_replace_literal",
                "target": target, "replacement": replacement})
    for preceding in words:
        for target in words:
            for replacement in replacements:
                transforms.append({"op": "text_replace_after_token",
                    "preceding_token": preceding, "target_token": target,
                    "replacement": replacement})

    tested = one_stage_count
    for transform in transforms:
        transformed: list[str] = []
        for value in inputs:
            try:
                result = _apply_reference_operation(value, transform)
            except BooleanProcedureScoreError:
                transformed = []
                break
            if not isinstance(result, str):
                transformed = []
                break
            transformed.append(result)
        if not transformed:
            continue
        for predicate in predicates:
            tested += 1
            outputs = tuple(_apply_reference_operation(value, predicate)
                for value in transformed)
            if outputs == targets:
                return {"grammar_id": TEXT_CANDIDATE_GRAMMAR,
                    "labeled_probe_count": len(rows),
                    "observed_token_count": len(words),
                    "tested_shorter_candidate_count": tested,
                    "minimum_depth_verified": False}
    return {"grammar_id": TEXT_CANDIDATE_GRAMMAR,
        "labeled_probe_count": len(rows),
        "observed_token_count": len(words),
        "tested_shorter_candidate_count": tested,
        "minimum_depth_verified": True}


def audit_text_length_modulo_minimum_depth(*, task: Mapping[str, Any],
        literal_vocabulary: Sequence[str], max_candidates: int = 4_096
        ) -> dict[str, Any]:
    """Certify minimum replacement-chain depth for a fixed modulo family.

    The finite grammar has the task's fixed length modulus, every residue for
    that modulus, and the two ordered literal rewrites declared by the
    four-symbol cohort vocabulary: symbol 0 to symbol 2, then symbol 1 to
    symbol 3. Programs use zero, one, or both rewrites in that order. Only
    acquisition and qualification labels are evaluated. The target itself
    must fit; no shorter candidate may fit those visible labels.
    """
    checked = _validate_task(task)
    vocabulary = tuple(literal_vocabulary) if isinstance(
        literal_vocabulary, Sequence) and not isinstance(
            literal_vocabulary, (str, bytes)) else ()
    if (checked["input_type"] != "text"
            or len(vocabulary) != 4
            or any(not isinstance(value, str) or not value or len(value) > 256
                for value in vocabulary)
            or len(set(vocabulary)) != len(vocabulary)
            or type(max_candidates) is not int or max_candidates < 1):
        raise BooleanProcedureScoreError(
            "text_modulo_candidate_grammar_input_invalid")
    target_program = checked["program"]
    target_depth = len(target_program)
    if (target_depth > 3 or target_program[-1].get("op")
            != "text_length_modulo"):
        raise BooleanProcedureScoreError(
            "text_modulo_candidate_reference_outside_grammar")
    terminal = target_program[-1]
    modulus = terminal["modulus"]
    if (type(modulus) is not int or not 2 <= modulus <= 16
            or any(operation.get("op") != "text_replace_literal"
                for operation in target_program[:-1])):
        raise BooleanProcedureScoreError(
            "text_modulo_candidate_reference_outside_grammar")
    transforms = ((vocabulary[0], vocabulary[2]),
        (vocabulary[1], vocabulary[3]))
    target_transforms = tuple((operation.get("target"),
        operation.get("replacement")) for operation in target_program[:-1])
    allowed_transform_sequences = {1: ((),), 2: ((transforms[0],),
            (transforms[1],)), 3: (transforms,)}
    if target_transforms not in allowed_transform_sequences[target_depth]:
        raise BooleanProcedureScoreError(
            "text_modulo_candidate_reference_outside_grammar")
    rows = [row for row in checked["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    if not any(row["role"] == "acquisition" for row in rows) or not any(
            row["role"] == "qualification" for row in rows):
        raise BooleanProcedureScoreError(
            "text_modulo_candidate_probe_roles_incomplete")
    visible_answers = tuple(_reference_answer(checked, row["input"])
        for row in rows)
    transforms = tuple({"op": "text_replace_literal", "target": target,
        "replacement": replacement} for target, replacement in transforms)
    predicates = tuple({"op": "text_length_modulo", "modulus": modulus,
        "residue": residue} for residue in range(modulus))
    candidate_digests: set[str] = set()
    minimum_depth: int | None = None
    minimum_fitting_count = 0
    target_fits = False
    candidate_count = 0
    search_status = "search_exhausted"
    # Stream the exhaustive shorter-depth search. Candidate spaces grow
    # quadratically with the transform grammar, so never materialize them.
    shorter_programs = itertools.chain.from_iterable(
        ((predicate,) for predicate in predicates)
        if transform_count == 0 else
        itertools.product(transforms, predicates)
        if transform_count == 1 else
        ((*transforms, predicate) for predicate in predicates)
        for transform_count in range(target_depth))
    for program in itertools.chain(shorter_programs,
            (tuple(target_program),)):
        candidate_digest = _digest(program)
        if candidate_digest in candidate_digests:
            continue
        candidate_digests.add(candidate_digest)
        candidate_count += 1
        if candidate_count > max_candidates:
            search_status = "candidate_count_bound_exceeded"
            break
        results = []
        for row in rows:
            result: Any = row["input"]
            for operation in program:
                result = _apply_reference_operation(result, operation)
            results.append(result)
        if tuple(results) != visible_answers:
            continue
        depth = len(program)
        if minimum_depth is None or depth < minimum_depth:
            minimum_depth = depth
            minimum_fitting_count = 1
        elif depth == minimum_depth:
            minimum_fitting_count += 1
        if candidate_digest == _digest(target_program):
            target_fits = True
    minimum_verified = (search_status == "search_exhausted"
        and target_fits and minimum_depth == target_depth)
    semantic = {"schema_version":
            "sentientos.text_modulo_minimum_depth_certificate:v1",
        "task_digest": boolean_procedure_task_digest(task=checked),
        "literal_vocabulary_digest": _digest(list(vocabulary)),
        "candidate_grammar_id": TEXT_MODULO_CANDIDATE_GRAMMAR,
        "search_status": search_status,
        "candidate_count": candidate_count,
        "visible_probe_count": len(rows),
        "acquisition_probe_count": sum(row["role"] == "acquisition"
            for row in rows),
        "qualification_probe_count": sum(row["role"] == "qualification"
            for row in rows),
        "heldout_probe_count": sum(row["role"] == "heldout"
            for row in checked["probe_rows"]),
        "heldout_answers_accessed": False,
        "modulus": modulus,
        "target_program_depth": target_depth,
        "minimum_candidate_depth": minimum_depth,
        "minimum_depth_fitting_candidate_count": minimum_fitting_count,
        "target_program_fits_visible_examples": target_fits,
        "minimum_depth_verified": minimum_verified,
        "answer_values_recorded": False,
        "authority": False}
    return {**semantic, "certificate_digest": _digest(semantic)}


def _sequence_minimum_depth_candidates(*, words: Sequence[str],
        acquisition_examples: Sequence[Mapping[str, Any]],
        library_candidates: Sequence[Mapping[str, Any]]
        ) -> Sequence[tuple[dict[str, Any], ...]]:
    """Independently enumerate the pinned typed-sequence audit grammar.

    Keep this finite verifier separate from the runner-facing proposal
    generator. The grammar comprises direct sequence predicates, whitespace
    join plus text predicates, reversal/rotation plus sequence predicates,
    and an allowlisted one- or two-operation text procedure mapped over the
    sequence plus a sequence predicate.
    """
    sequence_words = set(words)
    for example in acquisition_examples:
        sequence_words.update(" ".join(example["input"]).split())
    for candidate in library_candidates:
        source_program = candidate["candidate_program"]
        for operation in source_program:
            for field in ("value", "target", "replacement", "target_token",
                    "preceding_token"):
                value = operation.get(field)
                if isinstance(value, str) and value:
                    sequence_words.update(value.split())
        if (len(source_program) == 2
                and source_program[0].get("op") == "text_replace_after_token"
                and source_program[1].get("op") == "text_suffix"):
            replacement = source_program[0].get("replacement")
            suffix = source_program[1].get("value")
            if isinstance(replacement, str) and isinstance(suffix, str):
                sequence_words.update((replacement + suffix).split())

    sequence_predicates: list[dict[str, Any]] = []
    for word in sorted(sequence_words):
        sequence_predicates.extend((
            {"op": "sequence_contains_literal", "value": word},
            {"op": "sequence_first_contains_literal", "value": word},
            {"op": "sequence_last_contains_literal", "value": word},
        ))
    sequence_predicates.extend({"op": "sequence_length_parity", "parity": parity}
        for parity in (0, 1))

    text_words = set(sequence_words)
    for example in acquisition_examples:
        joined = " ".join(example["input"])
        text_words.add(joined)
        tokens = joined.split()
        text_words.update(" ".join(tokens[index:index + 2])
            for index in range(max(0, len(tokens) - 1)))
    text_predicates: list[dict[str, Any]] = []
    for word in sorted(text_words):
        text_predicates.extend((
            {"op": "text_contains_literal", "value": word},
            {"op": "text_starts_with_literal", "value": word},
            {"op": "text_ends_with_literal", "value": word},
        ))
    text_predicates.extend({"op": "text_length_parity", "parity": parity}
        for parity in (0, 1))

    programs: list[tuple[dict[str, Any], ...]] = []
    programs.extend((predicate,) for predicate in sequence_predicates)
    programs.extend(({"op": "sequence_join_whitespace"}, predicate)
        for predicate in text_predicates)
    for transform in (
            {"op": "sequence_reverse"},
            {"op": "sequence_rotate_left", "amount": -1},
            {"op": "sequence_rotate_left", "amount": 1}):
        programs.extend((transform, predicate)
            for predicate in sequence_predicates)

    for candidate in library_candidates:
        source_program = candidate["candidate_program"]
        inner_count = len(source_program)
        if (inner_count == 1
                and source_program[0].get("op") != "text_replace_after_token"):
            continue
        if (inner_count == 2 and (source_program[0].get("op")
                != "text_replace_after_token"
                or source_program[1].get("op") not in {
                    "text_suffix", "text_replace_after_token"})):
            continue
        if inner_count not in {1, 2}:
            continue
        mapped = {"op": "sequence_map_text",
            "source_skill_id": candidate["source_skill_id"],
            "source_skill_digest": candidate["source_skill_digest"],
            "source_program_digest": candidate["candidate_program_digest"],
            "program": source_program}
        programs.extend((mapped, predicate) for predicate in sequence_predicates)
    return tuple(programs)


def audit_sequence_candidate_minimum_depth(*, task: Mapping[str, Any],
        library_inventory: Mapping[str, Any],
        max_candidates: int = MAX_SEQUENCE_CANDIDATE_PROGRAMS
        ) -> dict[str, Any]:
    """Independently certify typed-sequence minimum cost from visible labels.

    Only acquisition and qualification rows contribute answers. The candidate
    inventory is answer-free and must match the task's bound source archive
    and skill allowlist. The task contract is structurally validated, but
    held-out labels are never evaluated.
    """
    checked = _validate_task(task)
    if (checked["input_type"] != "sequence_text"
            or checked.get("schema_version") != TASK_SCHEMA_V2
            or type(max_candidates) is not int or max_candidates < 1):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_depth_input_invalid")
    try:
        from tools.boolean_procedure_cycle_library import (
            verify_cycle_library_candidate_inventory,
        )
        inventory = verify_cycle_library_candidate_inventory(
            inventory=library_inventory,
            expected_archive_digest=checked["source_procedure_archive_digest"],
            input_type="text", output_type="text")
    except Exception as exc:
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_depth_inventory_invalid") from exc
    allowed_digests = set(checked["source_skill_digests"])
    candidates = inventory["candidates"]
    if any(candidate["source_skill_digest"] not in allowed_digests
            for candidate in candidates):
        raise BooleanProcedureScoreError(
            "boolean_cycle_sequence_depth_allowlist_mismatch")

    visible_rows = [row for row in checked["probe_rows"]
        if row["role"] in {"acquisition", "qualification"}]
    acquisition_rows = [row for row in visible_rows
        if row["role"] == "acquisition"]
    examples = [{"input": row["input"],
        "expected_output": _reference_answer(checked, row["input"])}
        for row in visible_rows]
    words = tuple(sorted({word for row in acquisition_rows
        for item in row["input"] for word in item.split()}))
    target_digest = _digest(checked["program"])
    target_depth = _recursive_program_cost(checked["program"])
    seen: set[str] = set()
    minimum_depth: int | None = None
    minimum_fitting_count = 0
    target_fits = False
    enumerated = 0
    status = "search_exhausted"
    for program in _sequence_minimum_depth_candidates(words=words,
            acquisition_examples=[{"input": row["input"]}
                for row in acquisition_rows], library_candidates=candidates):
        candidate_digest = _digest(program)
        if candidate_digest in seen:
            continue
        seen.add(candidate_digest)
        enumerated += 1
        if enumerated > max_candidates:
            status = "candidate_count_bound_exceeded"
            break
        fits = True
        for example in examples:
            result: Any = example["input"]
            for operation in program:
                result = _apply_reference_operation(result, operation)
            if type(result) is not bool or result is not example["expected_output"]:
                fits = False
                break
        if not fits:
            continue
        depth = _recursive_program_cost(program)
        if minimum_depth is None or depth < minimum_depth:
            minimum_depth = depth
            minimum_fitting_count = 1
        elif depth == minimum_depth:
            minimum_fitting_count += 1
        if candidate_digest == target_digest:
            target_fits = True

    verified = status == "search_exhausted" and minimum_depth is not None
    semantic = {"schema_version":
            "sentientos.boolean_procedure_sequence_minimum_depth:v1",
        "task_digest": boolean_procedure_task_digest(task=checked),
        "procedure_archive_digest": checked["source_procedure_archive_digest"],
        "library_inventory_digest": inventory["inventory_digest"],
        "candidate_grammar_id": SEQUENCE_CANDIDATE_GRAMMAR,
        "search_status": status,
        "candidate_count": enumerated,
        "acquisition_probe_count": len(acquisition_rows),
        "qualification_probe_count": len(visible_rows) - len(acquisition_rows),
        "heldout_probe_count": sum(row["role"] == "heldout"
            for row in checked["probe_rows"]),
        "heldout_answers_accessed": False,
        "target_program_depth": target_depth,
        "minimum_candidate_depth": minimum_depth,
        "minimum_depth_fitting_candidate_count": minimum_fitting_count,
        "target_program_fits_visible_examples": target_fits,
        "target_program_is_minimum_depth_candidate": verified
            and target_fits and target_depth == minimum_depth,
        "minimum_depth_verified": verified,
        "answer_values_recorded": False,
        "authority": False}
    return {**semantic, "certificate_digest": _digest(semantic)}


def score_boolean_procedure_cycle_task(*, task: Mapping[str, Any],
        response: Mapping[str, Any]) -> dict[str, Any]:
    """Score qualification and held-out predictions without returning answers.

    The caller must keep the task plan and its nonce in the private custody
    domain. The response contains only predictions for qualification and
    held-out probes; acquisition labels stay outside the response packet.
    Missing or malformed predictions count as invalid, and integer lookalikes
    such as ``0`` and ``1`` never count as Boolean answers.
    """
    checked_task = _validate_task(task)
    task_digest = _digest(checked_task)
    if (not isinstance(response, Mapping)
            or set(response) != {"schema_version", "task_digest", "predictions"}
            or response.get("schema_version") != RESPONSE_SCHEMA
            or response.get("task_digest") != task_digest
            or not isinstance(response.get("predictions"), list)):
        raise BooleanProcedureScoreError("boolean_cycle_response_invalid")

    score_rows = {row["probe_id"]: row for row in checked_task["probe_rows"]
        if row["role"] in {"qualification", "heldout"}}
    parsed: dict[str, tuple[str, bool | None]] = {}
    duplicate_ids: set[str] = set()
    for prediction in response["predictions"]:
        probe_id = prediction.get("probe_id") if isinstance(
            prediction, Mapping) else None
        if not isinstance(probe_id, str) or probe_id not in score_rows:
            raise BooleanProcedureScoreError("boolean_cycle_prediction_identity_invalid")
        if probe_id in parsed:
            duplicate_ids.add(probe_id)
            continue
        if (set(prediction) == {"probe_id", "status", "value"}
                and prediction.get("status") == "answered"
                and type(prediction.get("value")) is bool):
            parsed[probe_id] = ("answered", prediction["value"])
        elif (set(prediction) == {"probe_id", "status"}
                and prediction.get("status") == "abstained"):
            parsed[probe_id] = ("abstained", None)
        elif (set(prediction) == {"probe_id", "status"}
                and prediction.get("status") == "invalid"):
            parsed[probe_id] = ("invalid", None)
        else:
            parsed[probe_id] = ("invalid", None)

    outcome_rows: list[dict[str, str]] = []
    by_role: dict[str, Counter[str]] = {
        "qualification": Counter(), "heldout": Counter()}
    for probe_id, probe in score_rows.items():
        role = probe["role"]
        prediction = parsed.get(probe_id)
        if probe_id in duplicate_ids or prediction is None:
            outcome = "invalid"
        elif prediction[0] == "abstained":
            outcome = "abstained"
        elif prediction[0] == "invalid":
            outcome = "invalid"
        elif prediction[1] == _reference_answer(checked_task, probe["input"]):
            outcome = "correct"
        else:
            outcome = "wrong"
        by_role[role][outcome] += 1
        outcome_rows.append({"probe_commitment": _digest({
            "custody_nonce": checked_task["custody_nonce"],
            "probe_id": probe_id}), "role": role, "outcome": outcome})

    aggregate = {
        role: {outcome: counts[outcome] for outcome in (
            "correct", "wrong", "abstained", "invalid")}
        for role, counts in by_role.items()}
    semantic = {
        "schema_version": SCORE_SCHEMA,
        "task_digest": task_digest,
        "response_digest": _digest(response),
        "task_family_id": checked_task["task_family_id"],
        "qualification_probe_count": sum(by_role["qualification"].values()),
        "heldout_probe_count": sum(by_role["heldout"].values()),
        "outcomes_by_role": aggregate,
        "probe_outcomes": outcome_rows,
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    outcome_rows.sort(key=lambda row: row["probe_commitment"])
    semantic["probe_outcomes"] = outcome_rows
    return {**semantic, "score_digest": _digest(semantic)}


def _validate_candidate_program(program: Any, input_type: str,
        task: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    if not isinstance(program, list) or not 1 <= len(program) <= _MAX_PROGRAM:
        raise BooleanProcedureScoreError("boolean_cycle_candidate_program_invalid")
    prior_type = input_type
    checked: list[dict[str, Any]] = []
    for operation in program:
        operation_input, operation_output = _operation_signature(operation)
        if operation_input != prior_type:
            raise BooleanProcedureScoreError(
                "boolean_cycle_candidate_program_type_invalid")
        prior_type = operation_output
        if operation["op"] == "sequence_map_text":
            if (task is None or task.get("schema_version") != TASK_SCHEMA_V2
                    or operation["source_skill_digest"]
                        not in task["source_skill_digests"]):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_operation_source_unbound")
        if operation["op"] == "sequence_map_text_template":
            if (task is None or task.get("schema_version") != TASK_SCHEMA_V2
                    or operation["source_archive_digest"]
                        != task["source_procedure_archive_digest"]):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_template_source_unbound")
        checked.append(dict(operation))
    if prior_type != "boolean":
        raise BooleanProcedureScoreError(
            "boolean_cycle_candidate_program_output_invalid")
    return checked


def score_boolean_procedure_cycle_qualification(*, task: Mapping[str, Any],
        response: Mapping[str, Any]) -> dict[str, Any]:
    """Return acquisition/qualification feedback without evaluating held-out rows.

    This is the per-candidate oracle response used during acquisition. It has
    no held-out counts or commitments, and the function never evaluates a
    held-out reference answer. Final held-out scoring remains a separate
    generation-close operation.
    """
    checked_task = _validate_task(task)
    task_digest = _digest(checked_task)
    if (not isinstance(response, Mapping)
            or set(response) != {"schema_version", "task_digest", "status",
                "candidate_program"}
            or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
            or response.get("task_digest") != task_digest
            or not isinstance(response.get("status"), str)
            or response.get("status") not in {"candidate", "abstained"}
            or (response.get("status") == "abstained"
                and response.get("candidate_program") is not None)
            or (response.get("status") == "candidate"
                and not isinstance(response.get("candidate_program"), list))):
        raise BooleanProcedureScoreError(
            "boolean_cycle_program_response_invalid")

    candidate: list[dict[str, Any]] | None = None
    candidate_error = False
    if response["status"] == "candidate":
        try:
            candidate = _validate_candidate_program(
                response["candidate_program"], checked_task["input_type"],
                checked_task)
        except BooleanProcedureScoreError:
            candidate_error = True
    by_role: dict[str, Counter[str]] = {
        "acquisition": Counter(), "qualification": Counter()}
    for row in checked_task["probe_rows"]:
        if row["role"] == "heldout":
            continue
        if response["status"] == "abstained":
            outcome = "abstained"
        elif candidate_error or candidate is None:
            outcome = "invalid"
        else:
            value = row["input"]
            try:
                for operation in candidate:
                    value = _apply_reference_operation(value, operation)
            except (BooleanProcedureScoreError, ArithmeticError, TypeError,
                    ValueError):
                outcome = "invalid"
            else:
                if type(value) is not bool:
                    outcome = "invalid"
                elif value == _reference_answer(checked_task, row["input"]):
                    outcome = "correct"
                else:
                    outcome = "wrong"
        by_role[row["role"]][outcome] += 1

    acquisition = by_role["acquisition"]
    qualification = by_role["qualification"]
    qualified = (candidate is not None and not candidate_error
        and acquisition["correct"] == sum(acquisition.values())
        and qualification["correct"] == sum(qualification.values()))
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_qualification_score:v1",
        "task_digest": task_digest,
        "response_digest": _digest(response),
        "candidate_program_digest": (_digest(candidate)
            if candidate is not None and not candidate_error else None),
        "candidate_qualified": qualified,
        "outcomes_by_role": {
            role: {outcome: counts[outcome] for outcome in (
                "correct", "wrong", "abstained", "invalid")}
            for role, counts in by_role.items()},
        "acquisition_probe_count": sum(acquisition.values()),
        "qualification_probe_count": sum(qualification.values()),
        "heldout_evaluated": False,
        "heldout_answers_accessed": False,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}


def close_boolean_procedure_cycle_generation(*, cohort: Mapping[str, Any],
        generation_index: int,
        accepted_responses: Mapping[str, Mapping[str, Mapping[str, Any]]],
        sequence_minimum_depth_certificates: Mapping[str,
            Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Close one complete matched generation after a qualification barrier.

    ``accepted_responses`` is keyed by condition and nonce-bound task digest.
    The function requires the exact frozen condition/task roster. It scores
    every response using the qualification-only scorer first. Qualified
    candidates and explicit abstentions resolve an attempt; malformed or
    unqualified candidate responses still abort the batch. Only after every
    arm and task has resolved does it compute final scores, where an
    abstention earns zero, and return an answer-free generation receipt.

    This is an oracle-side batch operation. The caller must keep the cohort
    and responses in the private scoring domain and must separately attest the
    returned scores when the OS-separated scorer workflow is used.
    """
    if (type(generation_index) is not int or generation_index < 0
            or not isinstance(accepted_responses, Mapping)):
        raise BooleanProcedureScoreError("boolean_cycle_generation_close_input_invalid")
    roster_audit = audit_boolean_procedure_cycle_roster(cohort=cohort,
        sequence_minimum_depth_certificates=(
            sequence_minimum_depth_certificates))
    generations = cohort["generations"]
    if generation_index >= len(generations):
        raise BooleanProcedureScoreError("boolean_cycle_generation_index_invalid")
    generation = generations[generation_index]
    conditions = cohort["conditions"]
    if set(accepted_responses) != set(conditions):
        raise BooleanProcedureScoreError("boolean_cycle_generation_responses_incomplete")

    checked: list[tuple[str, dict[str, Any], Mapping[str, Any], dict[str, Any]]] = []
    for condition in conditions:
        tasks = generation["tasks_by_condition"][condition]
        response_map = accepted_responses[condition]
        if not isinstance(response_map, Mapping):
            raise BooleanProcedureScoreError(
                "boolean_cycle_generation_responses_incomplete")
        task_by_digest = {_digest(_validate_task(task)): _validate_task(task)
            for task in tasks}
        if set(response_map) != set(task_by_digest):
            raise BooleanProcedureScoreError(
                "boolean_cycle_generation_responses_incomplete")
        for task_digest, task in task_by_digest.items():
            response = response_map[task_digest]
            qualification = score_boolean_procedure_cycle_qualification(
                task=task, response=response)
            if (qualification["candidate_qualified"] is not True
                    and response.get("status") != "abstained"):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_generation_qualification_incomplete")
            checked.append((condition, task, response, qualification))

    # This second pass is deliberately unreachable until the entire matched
    # generation has passed qualification.
    condition_scores: dict[str, list[dict[str, Any]]] = {
        condition: [] for condition in conditions}
    for condition, task, response, qualification in checked:
        final_score = score_boolean_procedure_cycle_program(
            task=task, response=response)
        if (final_score["candidate_qualified"]
                != qualification["candidate_qualified"]
                or final_score["task_digest"] != qualification["task_digest"]
                or final_score["response_digest"] != qualification[
                    "response_digest"]):
            raise BooleanProcedureScoreError(
                "boolean_cycle_generation_score_binding_invalid")
        condition_scores[condition].append({
            "task_digest": final_score["task_digest"],
            "response_digest": final_score["response_digest"],
            "qualification_score_digest": qualification["score_digest"],
            "final_score_digest": final_score["score_digest"],
            "heldout_accuracy_numerator": final_score[
                "heldout_accuracy_numerator"],
            "heldout_accuracy_denominator": final_score[
                "heldout_accuracy_denominator"],
            "outcomes_by_role": final_score["outcomes_by_role"],
        })
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_generation_close:v1",
        "cohort_id": cohort["cohort_id"],
        "cycle_design_digest": cohort["cycle_design_digest"],
        "roster_digest": roster_audit["roster_digest"],
        "generation_index": generation_index,
        "generation_id": generation["generation_id"],
        "condition_task_counts": {
            condition: len(condition_scores[condition])
            for condition in conditions},
        "condition_scores": condition_scores,
        "all_candidates_qualified_before_heldout_scoring": all(
            row[3]["candidate_qualified"] for row in checked),
        "heldout_scoring_complete": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "close_digest": _digest(semantic)}


def close_boolean_procedure_cycle_seed_cohort(*, cohort: Mapping[str, Any],
        accepted_responses: Mapping[str, Mapping[str, Any]],
        policy_bindings: Mapping[str, Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes, signer: Any) -> dict[str, Any]:
    """Independently close all 18 strategy-seed tasks behind one barrier.

    Every candidate is checked against its seed task, fixed strategy priority,
    and oracle-attested bootstrap policy. The function qualifies all
    acquisition and qualification rows first. If any candidate fails, no
    held-out scoring occurs and no close receipt is returned.
    """
    from tools.boolean_procedure_cycle_strategy_policy import (
        verify_cycle_strategy_policy,
        verify_cycle_strategy_policy_attestation,
    )
    from tools.prepare_cognition_cycle_cohort import (
        audit_cycle_seed_cohort,
        cycle_task_profile_digest,
    )

    audit = audit_cycle_seed_cohort(cohort=cohort)
    if (not _is_digest(protocol_digest)
            or not _is_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or not _ID.fullmatch(signing_key_id)
            or not isinstance(public_key, bytes) or len(public_key) != 32
            or not callable(signer)
            or not isinstance(accepted_responses, Mapping)
            or not isinstance(policy_bindings, Mapping)):
        raise BooleanProcedureScoreError(
            "boolean_cycle_seed_close_input_invalid")
    task_entries = cohort["tasks"]
    task_by_digest = {
        boolean_procedure_task_digest(task=entry["task"]): entry
        for entry in task_entries}
    if (set(accepted_responses) != set(task_by_digest)
            or set(policy_bindings) != set(task_by_digest)):
        raise BooleanProcedureScoreError(
            "boolean_cycle_seed_close_incomplete")

    checked: list[tuple[str, Mapping[str, Any], Mapping[str, Any],
        Mapping[str, Any], Mapping[str, Any], Mapping[str, Any]]] = []
    for task_digest, entry in task_by_digest.items():
        task = entry["task"]
        packet = accepted_responses[task_digest]
        binding = policy_bindings[task_digest]
        expected_packet_fields = {
            "schema_version", "action", "arm_condition", "task_digest",
            "strategy_policy_digest", "source_skill_id", "source_skill_digest",
            "library_inventory_digest", "state_digest", "status",
            "program_response", "search_work", "search_event_payload"}
        if (not isinstance(packet, Mapping)
                or set(packet) != expected_packet_fields
                or packet.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_runner_output:v4"
                or packet.get("action") != "retained_candidate"
                or packet.get("arm_condition") != "no-library-no-history"
                or packet.get("task_digest") != task_digest
                or packet.get("status") != "qualified"
                or packet.get("source_skill_id") is not None
                or packet.get("source_skill_digest") is not None
                or packet.get("library_inventory_digest") is not None
                or packet.get("search_event_payload") is not None
                or not isinstance(packet.get("search_work"), Mapping)
                or set(packet["search_work"]) != {"search_calls",
                    "candidate_programs_enumerated", "candidate_evaluations",
                    "candidate_example_evaluations", "library_candidates_scanned",
                    "library_candidates_proposed"}
                or any(type(value) is not int or value < 0
                    for value in packet["search_work"].values())
                or not _is_digest(packet.get("strategy_policy_digest"))
                or not _is_digest(packet.get("state_digest"))
                or not isinstance(binding, Mapping)
                or set(binding) != {"policy", "attestation"}):
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_candidate_binding_invalid")
        try:
            policy = verify_cycle_strategy_policy(policy=binding["policy"])
        except (TypeError, ValueError) as exc:
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_policy_invalid") from exc
        if (policy.get("schema_version")
                    != "sentientos.boolean_cycle_strategy_seed_policy:v1"
                or policy.get("arm_condition") != "no-library-no-history"
                or policy.get("task_digest") != task_digest
                or policy.get("task_profile_digest")
                    != cycle_task_profile_digest(task=task)
                or policy.get("generation_index") != entry["generation_index"]
                or policy.get("seed_design_digest")
                    != cohort["seed_design_digest"]
                or policy.get("seed_task_index") != entry["seed_task_index"]
                or policy.get("seed_priority_strategy_id")
                    != entry["strategy_priority_id"]
                or policy.get("policy_digest")
                    != packet["strategy_policy_digest"]
                or not verify_cycle_strategy_policy_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=public_key,
                    policy=policy, attestation=binding["attestation"])):
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_policy_binding_invalid")
        response = packet["program_response"]
        qualification = score_boolean_procedure_cycle_qualification(
            task=task, response=response)
        if qualification["candidate_qualified"] is not True:
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_qualification_incomplete")
        checked.append((task_digest, entry, packet, qualification,
            policy, binding["attestation"]))

    # Held-out scoring begins only after all 18 tasks have qualified.
    scores = []
    for (task_digest, entry, packet, qualification, policy,
            policy_attestation) in checked:
        score = score_boolean_procedure_cycle_program(
            task=entry["task"], response=packet["program_response"])
        if (score["candidate_qualified"] is not True
                or score["task_digest"] != task_digest
                or score["response_digest"]
                    != qualification["response_digest"]):
            raise BooleanProcedureScoreError(
                "boolean_cycle_seed_score_binding_invalid")
        attestation = create_boolean_procedure_score_attestation(
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, score=score, signer=signer)
        scores.append({
            "seed_task_index": entry["seed_task_index"],
            "generation_index": entry["generation_index"],
            "strategy_priority_id": entry["strategy_priority_id"],
            "task_digest": task_digest,
            "response_digest": score["response_digest"],
            "policy_digest": packet["strategy_policy_digest"],
            "task_profile_digest": policy["task_profile_digest"],
            "procedure_archive_digest": policy["procedure_archive_digest"],
            "strategy_revision_digests": policy["strategy_revision_digests"],
            "strategy_order": policy["strategy_order"],
            "strategy_policy": policy,
            "strategy_policy_attestation": policy_attestation,
            "search_work": dict(packet["search_work"]),
            "qualification_score_digest": qualification["score_digest"],
            "score": score,
            "attestation": attestation,
        })
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_seed_close:v1",
        "seed_cohort_id": cohort["seed_cohort_id"],
        "seed_design_digest": cohort["seed_design_digest"],
        "seed_roster_audit_digest": audit["audit_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "task_count": len(scores),
        "strategy_priority_counts": audit["strategy_priority_counts"],
        "scores": scores,
        "all_seed_candidates_qualified_before_heldout_scoring": True,
        "heldout_scoring_complete": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    close_digest = _digest(semantic)
    attestation_payload = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_seed_close_attestation:v1",
        "seed_cohort_id": cohort["seed_cohort_id"],
        "seed_design_digest": cohort["seed_design_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "close_digest": close_digest,
        "all_seed_candidates_qualified_before_heldout_scoring": True,
        "authority": False,
    }
    try:
        signature = signer(_canonical(attestation_payload))
    except Exception as exc:
        raise BooleanProcedureScoreError(
            "boolean_cycle_seed_close_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise BooleanProcedureScoreError(
            "boolean_cycle_seed_close_signing_failed")
    close_attestation = {**attestation_payload,
        "signature": base64.urlsafe_b64encode(signature).decode("ascii")
            .rstrip("=")}
    return {**semantic, "close_digest": close_digest,
        "close_attestation": close_attestation}


def verify_boolean_procedure_cycle_seed_close_attestation(*,
        receipt: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes) -> bool:
    """Verify an exact answer-free seed close receipt and oracle signature."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )

        if (not isinstance(receipt, Mapping)
                or not _is_digest(protocol_digest)
                or not _is_digest(scorer_software_digest)
                or not isinstance(signing_key_id, str)
                or not _ID.fullmatch(signing_key_id)
                or not isinstance(public_key, bytes) or len(public_key) != 32):
            return False
        attestation = receipt.get("close_attestation")
        receipt_fields = {
            "schema_version", "seed_cohort_id", "seed_design_digest",
            "seed_roster_audit_digest", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "task_count",
            "strategy_priority_counts", "scores",
            "all_seed_candidates_qualified_before_heldout_scoring",
            "heldout_scoring_complete", "answer_values_recorded",
            "answer_values_revealed", "authority", "close_digest",
            "close_attestation"}
        attestation_fields = {
            "schema_version", "seed_cohort_id", "seed_design_digest",
            "protocol_digest", "scorer_software_digest", "signing_key_id",
            "close_digest", "all_seed_candidates_qualified_before_heldout_scoring",
            "authority", "signature"}
        if (set(receipt) != receipt_fields
                or receipt.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_seed_close:v1"
                or receipt.get("protocol_digest") != protocol_digest
                or receipt.get("scorer_software_digest")
                    != scorer_software_digest
                or receipt.get("signing_key_id") != signing_key_id
                or type(receipt.get("task_count")) is not int
                or receipt["task_count"] not in {12, 18}
                or not isinstance(receipt.get("scores"), list)
                or len(receipt["scores"]) != receipt["task_count"]
                or receipt.get(
                    "all_seed_candidates_qualified_before_heldout_scoring")
                    is not True
                or receipt.get("heldout_scoring_complete") is not True
                or receipt.get("answer_values_recorded") is not False
                or receipt.get("answer_values_revealed") is not False
                or receipt.get("authority") is not False
                or not _is_digest(receipt.get("close_digest"))
                or not isinstance(attestation, Mapping)
                or set(attestation) != attestation_fields
                or attestation.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_seed_close_attestation:v1"
                or attestation.get("seed_cohort_id")
                    != receipt.get("seed_cohort_id")
                or attestation.get("seed_design_digest")
                    != receipt.get("seed_design_digest")
                or attestation.get("protocol_digest") != protocol_digest
                or attestation.get("scorer_software_digest")
                    != scorer_software_digest
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("close_digest") != receipt["close_digest"]
                or attestation.get(
                    "all_seed_candidates_qualified_before_heldout_scoring")
                    is not True
                or attestation.get("authority") is not False
                or not isinstance(attestation.get("signature"), str)
                or re.fullmatch(r"[A-Za-z0-9_-]{86}",
                    attestation["signature"]) is None):
            return False
        semantic = {key: value for key, value in receipt.items()
            if key not in {"close_digest", "close_attestation"}}
        if receipt["close_digest"] != _digest(semantic):
            return False
        encoded_signature = attestation["signature"]
        signature = base64.b64decode(encoded_signature + "==",
            altchars=b"-_", validate=True)
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
        return True
    except Exception:
        return False


def score_boolean_procedure_cycle_program(*, task: Mapping[str, Any],
        response: Mapping[str, Any]) -> dict[str, Any]:
    """Independently execute an acquired program and score all task roles.

    The response carries the proposed typed program, never answer values.
    The scorer executes it against the sealed reference task, returns only
    per-role outcome counts and a candidate-program digest, and qualifies it
    only when it fits the released acquisition examples and independently
    passes every qualification input. Held-out results remain a separate
    score. This is an experiment-scoped qualification result, not production
    authority.
    """
    checked_task = _validate_task(task)
    task_digest = _digest(checked_task)
    if (not isinstance(response, Mapping)
            or set(response) != {"schema_version", "task_digest", "status",
                "candidate_program"}
            or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
            or response.get("task_digest") != task_digest
            or not isinstance(response.get("status"), str)
            or response.get("status") not in {"candidate", "abstained"}
            or (response.get("status") == "abstained"
                and response.get("candidate_program") is not None)
            or (response.get("status") == "candidate"
                and not isinstance(response.get("candidate_program"), list))):
        raise BooleanProcedureScoreError("boolean_cycle_program_response_invalid")

    candidate: list[dict[str, Any]] | None = None
    candidate_error = False
    if response["status"] == "candidate":
        try:
            candidate = _validate_candidate_program(
                response["candidate_program"], checked_task["input_type"],
                checked_task)
        except BooleanProcedureScoreError:
            candidate_error = True

    by_role: dict[str, Counter[str]] = {
        "acquisition": Counter(), "qualification": Counter(),
        "heldout": Counter()}
    outcome_rows: list[dict[str, str]] = []
    for row in checked_task["probe_rows"]:
        if response["status"] == "abstained":
            outcome = "abstained"
        elif candidate_error or candidate is None:
            outcome = "invalid"
        else:
            value = row["input"]
            try:
                for operation in candidate:
                    value = _apply_reference_operation(value, operation)
            except (BooleanProcedureScoreError, ArithmeticError, TypeError,
                    ValueError):
                outcome = "invalid"
            else:
                if type(value) is not bool:
                    outcome = "invalid"
                elif value == _reference_answer(checked_task, row["input"]):
                    outcome = "correct"
                else:
                    outcome = "wrong"
        by_role[row["role"]][outcome] += 1
        outcome_rows.append({"probe_commitment": _digest({
            "custody_nonce": checked_task["custody_nonce"],
            "probe_id": row["probe_id"]}), "role": row["role"],
            "outcome": outcome})

    acquisition = by_role["acquisition"]
    qualification = by_role["qualification"]
    heldout = by_role["heldout"]
    qualified = (candidate is not None and not candidate_error
        and acquisition["correct"] == sum(acquisition.values())
        and qualification["correct"] == sum(qualification.values()))
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_program_score:v1",
        "task_digest": task_digest,
        "response_digest": _digest(response),
        "candidate_program_digest": (_digest(candidate)
            if candidate is not None and not candidate_error else None),
        "candidate_qualified": qualified,
        "outcomes_by_role": {
            role: {outcome: counts[outcome] for outcome in (
                "correct", "wrong", "abstained", "invalid")}
            for role, counts in by_role.items()},
        "heldout_accuracy_numerator": heldout["correct"],
        "heldout_accuracy_denominator": sum(heldout.values()),
        "probe_outcomes": sorted(outcome_rows,
            key=lambda row: row["probe_commitment"]),
        "reference_answers_evaluated": True,
        "answer_values_recorded": False,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}


def _score_semantic(score: Mapping[str, Any]) -> dict[str, Any]:
    program_schema = "sentientos.boolean_procedure_cycle_program_score:v1"
    qualification_schema = (
        "sentientos.boolean_procedure_cycle_qualification_score:v1")
    if isinstance(score, Mapping) and score.get("schema_version") == (
            qualification_schema):
        required = {"schema_version", "task_digest", "response_digest",
            "candidate_program_digest", "candidate_qualified",
            "outcomes_by_role", "acquisition_probe_count",
            "qualification_probe_count", "heldout_evaluated",
            "heldout_answers_accessed", "answer_values_recorded",
            "answer_values_revealed", "authority", "score_digest"}
        if (set(score) != required
                or not _is_digest(score.get("task_digest"))
                or not _is_digest(score.get("response_digest"))
                or (score.get("candidate_program_digest") is not None
                    and not _is_digest(score.get("candidate_program_digest")))
                or type(score.get("candidate_qualified")) is not bool
                or type(score.get("acquisition_probe_count")) is not int
                or score["acquisition_probe_count"] < 1
                or type(score.get("qualification_probe_count")) is not int
                or score["qualification_probe_count"] < 1
                or score.get("heldout_evaluated") is not False
                or score.get("heldout_answers_accessed") is not False
                or score.get("answer_values_recorded") is not False
                or score.get("answer_values_revealed") is not False
                or score.get("authority") is not False
                or not _is_digest(score.get("score_digest"))):
            raise BooleanProcedureScoreError(
                "boolean_cycle_qualification_score_invalid")
        role_names = {"acquisition", "qualification"}
        observed = score.get("outcomes_by_role")
        if not isinstance(observed, Mapping) or set(observed) != role_names:
            raise BooleanProcedureScoreError(
                "boolean_cycle_qualification_score_invalid")
        for role, expected_count in (
                ("acquisition", score["acquisition_probe_count"]),
                ("qualification", score["qualification_probe_count"])):
            counts = observed[role]
            if (not isinstance(counts, Mapping)
                    or set(counts) != {"correct", "wrong", "abstained", "invalid"}
                    or any(type(counts[key]) is not int or counts[key] < 0
                        for key in counts)
                    or sum(counts.values()) != expected_count):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_qualification_score_invalid")
        acquisition = observed["acquisition"]
        qualification = observed["qualification"]
        qualified_from_counts = (
            score["candidate_program_digest"] is not None
            and acquisition["correct"] == score["acquisition_probe_count"]
            and qualification["correct"] == score["qualification_probe_count"])
        if score["candidate_qualified"] != qualified_from_counts:
            raise BooleanProcedureScoreError(
                "boolean_cycle_qualification_score_invalid")
        semantic = {key: value for key, value in score.items()
            if key != "score_digest"}
        if score["score_digest"] != _digest(semantic):
            raise BooleanProcedureScoreError(
                "boolean_cycle_qualification_score_digest_mismatch")
        return semantic

    if isinstance(score, Mapping) and score.get("schema_version") == program_schema:
        required = {"schema_version", "task_digest", "response_digest",
            "candidate_program_digest", "candidate_qualified",
            "outcomes_by_role", "heldout_accuracy_numerator",
            "heldout_accuracy_denominator", "probe_outcomes",
            "reference_answers_evaluated", "answer_values_recorded",
            "answer_values_revealed", "authority", "score_digest"}
        if (set(score) != required
                or not _is_digest(score.get("task_digest"))
                or not _is_digest(score.get("response_digest"))
                or (score.get("candidate_program_digest") is not None
                    and not _is_digest(score.get("candidate_program_digest")))
                or type(score.get("candidate_qualified")) is not bool
                or type(score.get("heldout_accuracy_numerator")) is not int
                or type(score.get("heldout_accuracy_denominator")) is not int
                or score["heldout_accuracy_denominator"] < 1
                or not 0 <= score["heldout_accuracy_numerator"]
                    <= score["heldout_accuracy_denominator"]
                or score.get("reference_answers_evaluated") is not True
                or score.get("answer_values_recorded") is not False
                or score.get("answer_values_revealed") is not False
                or score.get("authority") is not False
                or not isinstance(score.get("probe_outcomes"), list)
                or not _is_digest(score.get("score_digest"))):
            raise BooleanProcedureScoreError("boolean_cycle_program_score_invalid")
        role_names = {"acquisition", "qualification", "heldout"}
        counts: dict[str, Counter[str]] = {role: Counter()
            for role in role_names}
        commitments: set[str] = set()
        for row in score["probe_outcomes"]:
            if (not isinstance(row, Mapping)
                    or set(row) != {"probe_commitment", "role", "outcome"}
                    or not _is_digest(row.get("probe_commitment"))
                    or row["probe_commitment"] in commitments
                    or row.get("role") not in role_names
                    or row.get("outcome") not in {
                        "correct", "wrong", "abstained", "invalid"}):
                raise BooleanProcedureScoreError(
                    "boolean_cycle_program_score_invalid")
            commitments.add(row["probe_commitment"])
            counts[row["role"]][row["outcome"]] += 1
        observed = score.get("outcomes_by_role")
        expected = {role: {outcome: counts[role][outcome] for outcome in (
            "correct", "wrong", "abstained", "invalid")}
            for role in role_names}
        if observed != expected or counts["heldout"]["correct"] != score[
                "heldout_accuracy_numerator"] or sum(counts["heldout"].values()) != score[
                    "heldout_accuracy_denominator"]:
            raise BooleanProcedureScoreError("boolean_cycle_program_score_invalid")
        qualified_from_counts = (
            score["candidate_program_digest"] is not None
            and counts["acquisition"]["correct"]
                == sum(counts["acquisition"].values())
            and counts["qualification"]["correct"]
                == sum(counts["qualification"].values()))
        if score["candidate_qualified"] != qualified_from_counts:
            raise BooleanProcedureScoreError("boolean_cycle_program_score_invalid")
        semantic = {key: value for key, value in score.items()
            if key != "score_digest"}
        if score["score_digest"] != _digest(semantic):
            raise BooleanProcedureScoreError(
                "boolean_cycle_program_score_digest_mismatch")
        return semantic

    expected_keys = {"schema_version", "task_digest", "response_digest",
        "task_family_id", "qualification_probe_count", "heldout_probe_count",
        "outcomes_by_role", "probe_outcomes",
        "reference_answers_evaluated", "answer_values_recorded",
        "answer_values_revealed", "authority", "score_digest"}
    if (not isinstance(score, Mapping) or set(score) != expected_keys
            or score.get("schema_version") != SCORE_SCHEMA
            or not _is_digest(score.get("task_digest"))
            or not _is_digest(score.get("response_digest"))
            or not _is_digest(score.get("score_digest"))
            or not isinstance(score.get("task_family_id"), str)
            or _ID.fullmatch(score["task_family_id"]) is None
            or type(score.get("qualification_probe_count")) is not int
            or score["qualification_probe_count"] < 0
            or type(score.get("heldout_probe_count")) is not int
            or score["heldout_probe_count"] < 0
            or score.get("reference_answers_evaluated") is not True
            or score.get("answer_values_recorded") is not False
            or score.get("answer_values_revealed") is not False
            or score.get("authority") is not False
            or not isinstance(score.get("probe_outcomes"), list)
            or len(score["probe_outcomes"]) != (
                score["qualification_probe_count"]
                + score["heldout_probe_count"])):
        raise BooleanProcedureScoreError("boolean_cycle_score_invalid")
    role_counts: dict[str, Counter[str]] = {
        "qualification": Counter(), "heldout": Counter()}
    commitments: set[str] = set()
    for row in score["probe_outcomes"]:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_commitment", "role", "outcome"}
                or not _is_digest(row.get("probe_commitment"))
                or row["probe_commitment"] in commitments
                or not isinstance(row.get("role"), str)
                or row["role"] not in role_counts
                or not isinstance(row.get("outcome"), str)
                or row["outcome"] not in {
                    "correct", "wrong", "abstained", "invalid"}):
            raise BooleanProcedureScoreError("boolean_cycle_score_invalid")
        commitments.add(row["probe_commitment"])
        role_counts[row["role"]][row["outcome"]] += 1
    expected_roles = {"qualification": score["qualification_probe_count"],
        "heldout": score["heldout_probe_count"]}
    if score.get("outcomes_by_role") != {
            role: {outcome: role_counts[role][outcome] for outcome in (
                "correct", "wrong", "abstained", "invalid")}
            for role in expected_roles} or any(
            sum(role_counts[role].values()) != expected_count
            for role, expected_count in expected_roles.items()):
        raise BooleanProcedureScoreError("boolean_cycle_score_invalid")
    semantic = {key: value for key, value in score.items()
        if key != "score_digest"}
    if score["score_digest"] != _digest(semantic):
        raise BooleanProcedureScoreError("boolean_cycle_score_digest_mismatch")
    return semantic


def create_boolean_procedure_score_attestation(*,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, score: Mapping[str, Any],
        signer: Any) -> dict[str, Any]:
    """Sign a score binding with a scorer-process-owned Ed25519 signer."""
    semantic_score = _score_semantic(score)
    if (not _is_digest(protocol_digest)
            or not _is_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not callable(signer)):
        raise BooleanProcedureScoreError("boolean_cycle_attestation_input_invalid")
    payload = {
        "schema_version": ATTESTATION_SCHEMA,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "task_digest": semantic_score["task_digest"],
        "response_digest": semantic_score["response_digest"],
        "score_digest": score["score_digest"],
        "authority": False,
    }
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise BooleanProcedureScoreError(
            "boolean_cycle_attestation_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise BooleanProcedureScoreError("boolean_cycle_attestation_signature_invalid")
    return {**payload, "signature": base64.urlsafe_b64encode(signature).decode(
        "ascii").rstrip("=")}


def verify_boolean_procedure_score_attestation(*,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes,
        score: Mapping[str, Any], attestation: Mapping[str, Any]) -> bool:
    """Verify the exact protocol, scorer, task, response, and score binding."""
    try:
        semantic_score = _score_semantic(score)
        expected_fields = {"schema_version", "protocol_digest",
            "scorer_software_digest", "signing_key_id", "task_digest",
            "response_digest", "score_digest", "authority", "signature"}
        if (not _is_digest(protocol_digest)
                or not _is_digest(scorer_software_digest)
                or not isinstance(signing_key_id, str)
                or _ID.fullmatch(signing_key_id) is None
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation, Mapping)
                or set(attestation) != expected_fields
                or attestation.get("schema_version") != ATTESTATION_SCHEMA
                or attestation.get("protocol_digest") != protocol_digest
                or attestation.get("scorer_software_digest")
                    != scorer_software_digest
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("task_digest") != semantic_score["task_digest"]
                or attestation.get("response_digest")
                    != semantic_score["response_digest"]
                or attestation.get("score_digest") != score["score_digest"]
                or attestation.get("authority") is not False
                or not isinstance(attestation.get("signature"), str)):
            return False
        encoded = attestation["signature"]
        if re.fullmatch(r"[A-Za-z0-9_-]{86}", encoded) is None:
            return False
        signature = base64.b64decode(encoded + "==", altchars=b"-_",
            validate=True)
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
        return True
    except Exception:
        return False
