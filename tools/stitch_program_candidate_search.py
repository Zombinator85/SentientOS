"""Extract typed Stitch abstractions and instantiate them from support inputs.

Templates are learned only from digest-verified, source-qualified program
packets. Their target instances are still unqualified and are checked only
against released acquisition examples here. Independent target qualification
remains the scorer's responsibility.
"""
from __future__ import annotations

import itertools
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

from tools.search_boolean_procedure_cycle_candidates import (
    SEARCH_SCHEMA,
    _fits,
    _validate_acquisition_release,
)
from tools.stitch_program_interchange import (
    StitchInterchangeError,
    _canonical,
    _decode_stitch_json_term,
    _digest,
    _expand_stitch_json_term,
    _parse_term,
    _scalar,
    verify_stitch_program_packet_integrity,
)


LEGACY_TEMPLATE_SCHEMA = "sentientos.stitch_executable_program_template:v1"
TEMPLATE_SCHEMA = "sentientos.stitch_executable_program_template:v2"
TEMPLATE_INVENTORY_SCHEMA = (
    "sentientos.stitch_executable_program_template_inventory:v1")
TEMPLATE_SEARCH_GRAMMAR = (
    "sentientos.boolean_procedure_candidate_search:"
    "stitch-executable-template-v2")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_TEMPLATE_SLOTS = 16
_MAX_CANDIDATE_EVALUATIONS = 100_000
_SLOT_FIELD = "sentientos_stitch_slot"


class StitchCandidateSearchError(ValueError):
    """A Stitch abstraction or its target instantiation failed closed."""


def _slot_type(value: Any) -> str:
    if value is None:
        return "null"
    if type(value) is bool:
        return "boolean"
    if type(value) is int:
        return "integer"
    if type(value) is float:
        return "number"
    if isinstance(value, str):
        return "text"
    if isinstance(value, list):
        return "array"
    if isinstance(value, Mapping):
        return "object"
    raise StitchCandidateSearchError("stitch_template_slot_type_invalid")


def _replace_markers(value: Any, markers: Mapping[str, int]) -> tuple[Any, set[int]]:
    used: set[int] = set()
    if isinstance(value, str) and value in markers:
        index = markers[value]
        used.add(index)
        return {_SLOT_FIELD: index}, used
    if isinstance(value, list):
        result = []
        for child in value:
            checked, child_used = _replace_markers(child, markers)
            result.append(checked)
            used.update(child_used)
        return result, used
    if isinstance(value, Mapping):
        result_map = {}
        for key, child in value.items():
            if key in markers:
                raise StitchCandidateSearchError(
                    "stitch_template_slot_in_object_key")
            checked, child_used = _replace_markers(child, markers)
            result_map[key] = checked
            used.update(child_used)
        return result_map, used
    return value, used


def _count_name(term: Any, name: str) -> int:
    if isinstance(term, str):
        return int(term == name)
    if isinstance(term, list):
        return sum(_count_name(child, name) for child in term)
    return 0


def _match_template(template: Any, program: Any,
        observations: list[list[Any]]) -> None:
    if (isinstance(template, Mapping) and set(template) == {_SLOT_FIELD}
            and type(template[_SLOT_FIELD]) is int):
        index = template[_SLOT_FIELD]
        if index < 0 or index >= len(observations):
            raise StitchCandidateSearchError("stitch_template_slot_invalid")
        observations[index].append(program)
        return
    if isinstance(template, Mapping):
        if not isinstance(program, Mapping) or set(template) != set(program):
            raise StitchCandidateSearchError(
                "stitch_template_source_shape_mismatch")
        for key in template:
            _match_template(template[key], program[key], observations)
        return
    if isinstance(template, list):
        if not isinstance(program, list) or len(template) != len(program):
            raise StitchCandidateSearchError(
                "stitch_template_source_shape_mismatch")
        for left, right in zip(template, program, strict=True):
            _match_template(left, right, observations)
        return
    if template != program or type(template) is not type(program):
        raise StitchCandidateSearchError(
            "stitch_template_source_shape_mismatch")


def _template_slots(value: Any) -> set[int]:
    if isinstance(value, Mapping):
        if _SLOT_FIELD in value:
            if (set(value) != {_SLOT_FIELD}
                    or type(value[_SLOT_FIELD]) is not int):
                raise StitchCandidateSearchError("stitch_template_slot_invalid")
            return {value[_SLOT_FIELD]}
        found: set[int] = set()
        for child in value.values():
            found.update(_template_slots(child))
        return found
    if isinstance(value, list):
        found = set()
        for child in value:
            found.update(_template_slots(child))
        return found
    return set()


def _verify_search_result(*, result: Mapping[str, Any],
        source_packets: Sequence[Mapping[str, Any]]
        ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    required = {
        "schema_version", "source_archive_digest", "source_skill_digests",
        "source_program_digests", "input_type", "output_type",
        "stitch_version", "iterations_requested", "max_arity",
        "abstractions", "rewritten_source_expressions",
        "expanded_source_program_digests", "all_source_round_trips_verified",
        "qualification_inherited", "target_qualification_status",
        "stitch_cost_summary", "process_seconds", "wall_seconds",
        "qualification_answers_accessed", "heldout_answers_accessed",
        "authority", "result_digest"}
    if not isinstance(result, Mapping) or set(result) != required:
        raise StitchCandidateSearchError("stitch_search_result_invalid")
    semantic = {key: value for key, value in result.items()
        if key != "result_digest"}
    if (result.get("schema_version")
            != "sentientos.stitch_source_abstraction_search:v1"
            or not isinstance(result.get("result_digest"), str)
            or _DIGEST.fullmatch(result["result_digest"]) is None
            or result["result_digest"] != _digest(semantic)
            or result.get("all_source_round_trips_verified") is not True
            or result.get("qualification_inherited") is not False
            or result.get("target_qualification_status") != "unqualified"
            or result.get("qualification_answers_accessed") is not False
            or result.get("heldout_answers_accessed") is not False
            or result.get("authority") is not False
            or not isinstance(result.get("stitch_version"), str)
            or not result["stitch_version"]):
        raise StitchCandidateSearchError("stitch_search_result_invalid")
    packets = [verify_stitch_program_packet_integrity(packet=packet)
        for packet in source_packets]
    if (len(packets) < 2
            or result.get("source_archive_digest")
                != packets[0]["source_archive_digest"]
            or result.get("source_skill_digests")
                != [packet["source_skill_digest"] for packet in packets]
            or result.get("source_program_digests")
                != [packet["source_program_digest"] for packet in packets]
            or result.get("expanded_source_program_digests")
                != [packet["source_program_digest"] for packet in packets]
            or result.get("input_type") != packets[0]["input_type"]
            or result.get("output_type") != packets[0]["output_type"]
            or len({packet["input_type"] for packet in packets}) != 1
            or len({packet["output_type"] for packet in packets}) != 1):
        raise StitchCandidateSearchError("stitch_search_source_binding_invalid")
    abstractions = result.get("abstractions")
    rewritten = result.get("rewritten_source_expressions")
    expanded_digests = result.get("expanded_source_program_digests")
    if (not isinstance(abstractions, list) or not isinstance(rewritten, list)
            or len(rewritten) != len(packets)
            or not isinstance(expanded_digests, list)
            or len(expanded_digests) != len(packets)):
        raise StitchCandidateSearchError("stitch_search_result_invalid")
    return packets, abstractions


def extract_stitch_program_templates(*, result: Mapping[str, Any],
        source_packets: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Convert actually used Stitch abstractions to typed source templates.

    Each abstraction is generalized in the context of each rewritten source
    program where Stitch used it. Marker slots may occur only in JSON values,
    never object keys. Exact slot types are collected from verified source
    programs; no slot values are carried into the template.
    """
    packets, abstractions = _verify_search_result(result=result,
        source_packets=source_packets)
    rewritten = result["rewritten_source_expressions"]
    templates = []
    for definition in abstractions:
        if (not isinstance(definition, Mapping)
                or set(definition) != {"name", "arity", "body"}
                or not isinstance(definition.get("name"), str)
                or type(definition.get("arity")) is not int
                or not 0 <= definition["arity"] <= _MAX_TEMPLATE_SLOTS
                or not isinstance(definition.get("body"), str)):
            raise StitchCandidateSearchError("stitch_abstraction_invalid")
        name = definition["name"]
        arity = definition["arity"]
        abstraction_digest = _digest(dict(definition))
        marker_prefix = "__sentientos_stitch_slot_" + abstraction_digest[7:23]
        source_program_text = _canonical(
            [packet["program"] for packet in packets]).decode("utf-8")
        grouped: dict[tuple[bytes, int], dict[str, Any]] = {}
        for packet, expression in zip(packets, rewritten, strict=True):
            if not isinstance(expression, str):
                raise StitchCandidateSearchError("stitch_rewrite_invalid")
            uses = _count_name(_parse_term(expression), name)
            template_slot_count = arity * uses
            if uses < 1 or template_slot_count > _MAX_TEMPLATE_SLOTS:
                # Each call site gets independent slots. Over-budget source
                # rewrites remain excluded instead of sharing bindings.
                continue
            original_program = packet["program"]
            try:
                markers = {marker_prefix + "_" + str(index) + "__": index
                    for index in range(template_slot_count)}
                if any(marker in source_program_text for marker in markers):
                    raise StitchCandidateSearchError(
                        "stitch_slot_marker_collision")
                marker_argument_sets = [[_scalar(
                    marker_prefix + "_" + str(use * arity + index) + "__")
                    for index in range(arity)] for use in range(uses)]
                expanded = _expand_stitch_json_term(expression=expression,
                    abstractions=abstractions, override_name=name,
                    override_argument_sets=marker_argument_sets)
                source_template = _decode_stitch_json_term(expanded)
                program_template, used_slots = _replace_markers(
                    source_template, markers)
                if used_slots != set(range(template_slot_count)):
                    continue
                local_observations: list[list[Any]] = [
                    [] for _ in range(template_slot_count)]
                _match_template(program_template, original_program,
                    local_observations)
                if any(not values or any(value != values[0]
                        or type(value) is not type(values[0])
                        for value in values[1:])
                        for values in local_observations):
                    continue
            except (StitchCandidateSearchError, StitchInterchangeError) as exc:
                raise StitchCandidateSearchError(
                    "stitch_abstraction_source_match_invalid") from exc
            canonical_template = _canonical(program_template)
            group = grouped.setdefault((canonical_template, uses), {
                "program_template": program_template,
                    "slot_observations": [
                        [] for _ in range(template_slot_count)],
                "source_skill_digests": [], "source_use_count": 0})
            for index, values in enumerate(local_observations):
                group["slot_observations"][index].append(values[0])
            group["source_skill_digests"].append(packet["source_skill_digest"])
            group["source_use_count"] += 1
        for (_, call_count), group in grouped.items():
            slot_types = [sorted({_slot_type(value) for value in observations})
                for observations in group["slot_observations"]]
            if any(not types for types in slot_types):
                continue
            semantic = {
                "schema_version": TEMPLATE_SCHEMA,
                "source_archive_digest": result["source_archive_digest"],
                "source_skill_digests": group["source_skill_digests"],
                "source_input_type": result["input_type"],
                "source_output_type": result["output_type"],
                "stitch_version": result["stitch_version"],
                "abstraction_name": name,
                "abstraction_digest": abstraction_digest,
                "abstraction_arity": arity,
                "abstraction_call_count": call_count,
                "template_slot_count": arity * call_count,
                "program_template": group["program_template"],
                "slot_value_types": slot_types,
                "source_use_count": group["source_use_count"],
                "source_qualification_inherited": False,
                "authority": False,
            }
            templates.append({**semantic, "template_digest": _digest(semantic)})
    return templates


def verify_stitch_program_template(*, template: Mapping[str, Any]
        ) -> dict[str, Any]:
    base_fields = {"schema_version", "source_archive_digest", "source_skill_digests",
        "source_input_type", "source_output_type", "stitch_version",
        "abstraction_name", "abstraction_digest", "abstraction_arity",
        "program_template", "slot_value_types", "source_use_count",
        "source_qualification_inherited", "authority", "template_digest"}
    multi_call_fields = {"abstraction_call_count", "template_slot_count"}
    if not isinstance(template, Mapping):
        raise StitchCandidateSearchError("stitch_template_invalid")
    legacy = template.get("schema_version") == LEGACY_TEMPLATE_SCHEMA
    fields = base_fields if legacy else base_fields | multi_call_fields
    if set(template) != fields:
        raise StitchCandidateSearchError("stitch_template_invalid")
    semantic = {key: value for key, value in template.items()
        if key != "template_digest"}
    if (template.get("schema_version") not in {
                LEGACY_TEMPLATE_SCHEMA, TEMPLATE_SCHEMA}
            or not isinstance(template.get("source_archive_digest"), str)
            or _DIGEST.fullmatch(template["source_archive_digest"]) is None
            or not isinstance(template.get("source_skill_digests"), list)
            or not template["source_skill_digests"]
            or any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in template["source_skill_digests"])
            or len(set(template["source_skill_digests"]))
                != len(template["source_skill_digests"])
            or template.get("source_input_type") not in {"text", "sequence_text"}
            or template.get("source_output_type") != "boolean"
            or not isinstance(template.get("stitch_version"), str)
            or not template["stitch_version"]
            or not isinstance(template.get("abstraction_name"), str)
            or type(template.get("abstraction_arity")) is not int
            or not 0 <= template["abstraction_arity"] <= _MAX_TEMPLATE_SLOTS
            or not isinstance(template.get("program_template"), list)
            or not template["program_template"]
            or any(not isinstance(operation, Mapping)
                or not isinstance(operation.get("op"), str)
                for operation in template["program_template"])
            or not isinstance(template.get("slot_value_types"), list)
            or any(not isinstance(types, list) or not types
                or any(item not in {"text", "integer", "number", "boolean",
                    "null", "array", "object"} for item in types)
                or len(set(types)) != len(types)
                for types in template["slot_value_types"])
            or type(template.get("source_use_count")) is not int
            or template["source_use_count"] < 1
            or template.get("source_qualification_inherited") is not False
            or template.get("authority") is not False
            or not isinstance(template.get("template_digest"), str)
            or _DIGEST.fullmatch(template["template_digest"]) is None
            or template["template_digest"] != _digest(semantic)):
        raise StitchCandidateSearchError("stitch_template_invalid")
    if legacy:
        slot_count = template["abstraction_arity"]
    else:
        call_count = template["abstraction_call_count"]
        slot_count = template["template_slot_count"]
        if (type(call_count) is not int or call_count < 1
                or type(slot_count) is not int
                or not 0 <= slot_count <= _MAX_TEMPLATE_SLOTS
                or slot_count != template["abstraction_arity"] * call_count):
            raise StitchCandidateSearchError("stitch_template_invalid")
    if len(template["slot_value_types"]) != slot_count:
        raise StitchCandidateSearchError("stitch_template_invalid")
    if _template_slots(template["program_template"]) != set(range(
            slot_count)):
        raise StitchCandidateSearchError("stitch_template_slots_invalid")
    return dict(template)


def build_stitch_program_template_inventory(*, result: Mapping[str, Any],
        source_packets: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Seal every typed template extracted from one verified Stitch result.

    The inventory contains no source program, task example, or answer. It may
    validly contain zero templates so the custodian can preserve a null result
    without turning it into a runner input.
    """
    packets, _ = _verify_search_result(result=result,
        source_packets=source_packets)
    templates = extract_stitch_program_templates(result=result,
        source_packets=source_packets)
    checked_templates = [verify_stitch_program_template(template=template)
        for template in templates]
    checked_templates.sort(key=lambda template: template["template_digest"])
    source_skill_digests = [packet["source_skill_digest"] for packet in packets]
    semantic = {
        "schema_version": TEMPLATE_INVENTORY_SCHEMA,
        "source_archive_digest": result["source_archive_digest"],
        "source_result_digest": result["result_digest"],
        "source_input_type": result["input_type"],
        "source_output_type": result["output_type"],
        "source_skill_digests": source_skill_digests,
        "stitch_version": result["stitch_version"],
        "iterations_requested": result["iterations_requested"],
        "max_arity": result["max_arity"],
        "all_source_round_trips_verified": True,
        "template_count": len(checked_templates),
        "templates": checked_templates,
        "qualification_inherited": False,
        "target_qualification_status": "unqualified",
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "inventory_digest": _digest(semantic)}


def verify_stitch_program_template_inventory(*,
        inventory: Mapping[str, Any], expected_archive_digest: str,
        expected_source_result_digest: str | None = None
        ) -> dict[str, Any]:
    """Verify a custodian-published, answer-free template inventory."""
    fields = {"schema_version", "source_archive_digest",
        "source_result_digest", "source_input_type", "source_output_type",
        "source_skill_digests", "stitch_version", "iterations_requested",
        "max_arity", "all_source_round_trips_verified", "template_count",
        "templates", "qualification_inherited", "target_qualification_status",
        "qualification_answers_accessed", "heldout_answers_accessed",
        "authority", "inventory_digest"}
    if (not isinstance(inventory, Mapping) or set(inventory) != fields
            or inventory.get("schema_version") != TEMPLATE_INVENTORY_SCHEMA
            or inventory.get("source_archive_digest") != expected_archive_digest
            or not isinstance(expected_archive_digest, str)
            or _DIGEST.fullmatch(expected_archive_digest) is None
            or (expected_source_result_digest is not None
                and inventory.get("source_result_digest")
                    != expected_source_result_digest)
            or not isinstance(inventory.get("source_result_digest"), str)
            or _DIGEST.fullmatch(inventory["source_result_digest"]) is None
            or inventory.get("source_input_type") not in {"text", "sequence_text"}
            or inventory.get("source_output_type") != "boolean"
            or not isinstance(inventory.get("source_skill_digests"), list)
            or len(inventory["source_skill_digests"]) < 2
            or any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in inventory["source_skill_digests"])
            or len(set(inventory["source_skill_digests"]))
                != len(inventory["source_skill_digests"])
            or not isinstance(inventory.get("stitch_version"), str)
            or not inventory["stitch_version"]
            or type(inventory.get("iterations_requested")) is not int
            or not 1 <= inventory["iterations_requested"] <= 16
            or type(inventory.get("max_arity")) is not int
            or not 0 <= inventory["max_arity"] <= 8
            or inventory.get("all_source_round_trips_verified") is not True
            or type(inventory.get("template_count")) is not int
            or inventory["template_count"] < 0
            or not isinstance(inventory.get("templates"), list)
            or len(inventory["templates"]) != inventory["template_count"]
            or inventory.get("qualification_inherited") is not False
            or inventory.get("target_qualification_status") != "unqualified"
            or inventory.get("qualification_answers_accessed") is not False
            or inventory.get("heldout_answers_accessed") is not False
            or inventory.get("authority") is not False
            or not isinstance(inventory.get("inventory_digest"), str)
            or _DIGEST.fullmatch(inventory["inventory_digest"]) is None):
        raise StitchCandidateSearchError("stitch_template_inventory_invalid")
    checked_templates = [verify_stitch_program_template(template=template)
        for template in inventory["templates"]]
    template_digests = [template["template_digest"]
        for template in checked_templates]
    if (template_digests != sorted(set(template_digests))
            or any(template["source_archive_digest"] != expected_archive_digest
                or template["source_input_type"]
                    != inventory["source_input_type"]
                or template["source_output_type"]
                    != inventory["source_output_type"]
                or template["stitch_version"] != inventory["stitch_version"]
                or not set(template["source_skill_digests"]).issubset(
                    inventory["source_skill_digests"])
                for template in checked_templates)):
        raise StitchCandidateSearchError("stitch_template_inventory_binding_invalid")
    semantic = {key: value for key, value in inventory.items()
        if key != "inventory_digest"}
    if inventory["inventory_digest"] != _digest(semantic):
        raise StitchCandidateSearchError("stitch_template_inventory_digest_mismatch")
    return dict(inventory)


def _slot_values(types: Sequence[str], *, words: Sequence[str],
        examples: Sequence[Mapping[str, Any]], input_type: str) -> list[Any]:
    values: list[Any] = []
    for value_type in types:
        if value_type == "text":
            values.extend(words)
        elif value_type == "integer":
            values.extend([-1, *range(17)])
        elif value_type == "number":
            values.extend([-1.0, 0.0, 1.0])
        elif value_type == "boolean":
            values.extend([False, True])
        elif value_type == "null":
            values.append(None)
        elif value_type == "array" and input_type == "sequence_text":
            values.extend(example["input"] for example in examples
                if isinstance(example.get("input"), list))
    unique = []
    seen = set()
    for value in values:
        key = _canonical(value)
        if key not in seen:
            seen.add(key)
            unique.append(value)
    return unique


def _instantiate(value: Any, arguments: Sequence[Any]) -> Any:
    if isinstance(value, Mapping):
        if set(value) == {_SLOT_FIELD} and type(value[_SLOT_FIELD]) is int:
            index = value[_SLOT_FIELD]
            if not 0 <= index < len(arguments):
                raise StitchCandidateSearchError("stitch_template_slot_invalid")
            return arguments[index]
        return {key: _instantiate(child, arguments)
            for key, child in value.items()}
    if isinstance(value, list):
        return [_instantiate(child, arguments) for child in value]
    return value


def propose_stitch_program_template_candidate(*,
        template: Mapping[str, Any], acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        max_candidate_evaluations: int = _MAX_CANDIDATE_EVALUATIONS
        ) -> dict[str, Any]:
    """Enumerate typed slot bindings from acquisition inputs and test support.

    Numeric/bool/null slot pools are fixed finite grammar values; text slots
    use only vocabulary recovered from released acquisition inputs. No
    qualification or held-out answer material is accepted by this function.
    """
    checked = verify_stitch_program_template(template=template)
    try:
        task_digest, release_digest, examples, words, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchCandidateSearchError(
            "stitch_template_acquisition_release_invalid") from exc
    if (input_type != checked["source_input_type"]
            or checked["source_output_type"] != "boolean"):
        raise StitchCandidateSearchError("stitch_template_input_type_mismatch")
    if (not isinstance(excluded_candidate_digests, Sequence)
            or isinstance(excluded_candidate_digests,
                (str, bytes, bytearray))
            or any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in excluded_candidate_digests)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations
                <= _MAX_CANDIDATE_EVALUATIONS):
        raise StitchCandidateSearchError("stitch_template_search_policy_invalid")
    excluded = set(excluded_candidate_digests)
    pools = [_slot_values(types, words=words, examples=examples,
        input_type=input_type) for types in checked["slot_value_types"]]
    if any(not pool for pool in pools):
        raise StitchCandidateSearchError("stitch_template_slot_pool_empty")
    candidate_count = math.prod(len(pool) for pool in pools) if pools else 1
    if candidate_count > max_candidate_evaluations:
        semantic = {
            "schema_version": SEARCH_SCHEMA,
            "grammar_id": TEMPLATE_SEARCH_GRAMMAR,
            "strategy_id": "stitch_abstraction_template",
            "template_digest": checked["template_digest"],
            "abstraction_digest": checked["abstraction_digest"],
            "source_archive_digest": checked["source_archive_digest"],
            "source_skill_digests": checked["source_skill_digests"],
            "task_digest": task_digest,
            "acquisition_release_digest": release_digest,
            "status": "search_budget_exceeded",
            "candidate_program": None,
            "candidate_program_digest": None,
            "candidate_qualification_status": "unqualified",
            "candidate_evaluations": 0,
            "candidate_example_evaluations": 0,
            "candidate_programs_enumerated": 0,
            "support_label_count": len(examples),
            "qualification_answers_accessed": False,
            "heldout_answers_accessed": False,
            "answer_values_recorded": False,
            "authority": False,
        }
        return {**semantic, "search_digest": _digest(semantic)}

    enumerated = 0
    evaluated = 0
    for arguments in itertools.product(*pools):
        enumerated += 1
        program = _instantiate(checked["program_template"], arguments)
        if (not isinstance(program, list) or not program
                or any(not isinstance(operation, Mapping)
                    for operation in program)):
            raise StitchCandidateSearchError("stitch_candidate_program_invalid")
        digest = _digest(program)
        if digest in excluded:
            continue
        evaluated += 1
        try:
            fits = _fits(program, examples, candidate_digest=digest)
        except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
            fits = False
        if fits:
            semantic = {
                "schema_version": SEARCH_SCHEMA,
                "grammar_id": TEMPLATE_SEARCH_GRAMMAR,
                "strategy_id": "stitch_abstraction_template",
                "template_digest": checked["template_digest"],
                "abstraction_digest": checked["abstraction_digest"],
                "source_archive_digest": checked["source_archive_digest"],
                "source_skill_digests": checked["source_skill_digests"],
                "task_digest": task_digest,
                "acquisition_release_digest": release_digest,
                "status": "candidate_found",
                "candidate_program": program,
                "candidate_program_digest": digest,
                "candidate_qualification_status": "unqualified",
                "candidate_evaluations": evaluated,
                "candidate_example_evaluations": evaluated * len(examples),
                "candidate_programs_enumerated": enumerated,
                "support_label_count": len(examples),
                "qualification_answers_accessed": False,
                "heldout_answers_accessed": False,
                "answer_values_recorded": False,
                "authority": False,
            }
            return {**semantic, "search_digest": _digest(semantic)}
    semantic = {
        "schema_version": SEARCH_SCHEMA,
        "grammar_id": TEMPLATE_SEARCH_GRAMMAR,
        "strategy_id": "stitch_abstraction_template",
        "template_digest": checked["template_digest"],
        "abstraction_digest": checked["abstraction_digest"],
        "source_archive_digest": checked["source_archive_digest"],
        "source_skill_digests": checked["source_skill_digests"],
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "status": "search_exhausted",
        "candidate_program": None,
        "candidate_program_digest": None,
        "candidate_qualification_status": "unqualified",
        "candidate_evaluations": evaluated,
        "candidate_example_evaluations": evaluated * len(examples),
        "candidate_programs_enumerated": enumerated,
        "support_label_count": len(examples),
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "answer_values_recorded": False,
        "authority": False,
    }
    return {**semantic, "search_digest": _digest(semantic)}
