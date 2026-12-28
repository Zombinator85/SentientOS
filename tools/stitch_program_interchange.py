"""Lossless SentientOS program interchange with Stitch's term syntax.

This module serializes a closed JSON procedure program into Stitch's
parenthesized lambda-calculus surface syntax, can invoke the optional CPU-only
``stitch_core`` runtime over source-only packets, and expands rewritten terms
back into SentientOS programs. It never confers qualification on an extracted
abstraction or target candidate. Provenance is carried in closed packets and
target qualification must be established by SentientOS's ordinary scorer.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import math
import re
import time
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.experimental_procedural_skill_archive import (
    verify_experimental_procedure_archive,
)

INTERCHANGE_SCHEMA = "sentientos.stitch_program_interchange:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_TOKEN = re.compile(r"\(|\)|[^\s()]+")
_SCALAR_PREFIX = "sentientos_scalar_"
_ARRAY_NIL = "sentientos_json_array_nil"
_ARRAY_CONS = "sentientos_json_array_cons"
_OBJECT_NIL = "sentientos_json_object_nil"
_OBJECT_CONS = "sentientos_json_object_cons"
_OBJECT_ENTRY = "sentientos_json_object_entry"
_ABSTRACTION_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
_ABSTRACTION_VARIABLE = re.compile(r"#([0-9]+)\Z")
_MAX_SOURCE_BYTES = 512 * 1024
_MAX_TERM_BYTES = 1024 * 1024
_MAX_DEPTH = 256
_MAX_NODES = 20_000
_MAX_ABSTRACTIONS = 256


class StitchInterchangeError(ValueError):
    """A procedure program cannot safely round-trip through Stitch syntax."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _check_digest(value: Any, field: str) -> str:
    if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
        raise StitchInterchangeError(field + "_invalid")
    return value


def _scalar(value: Any) -> str:
    if value is None or type(value) in {bool, int, float, str}:
        if isinstance(value, float) and not math.isfinite(value):
            raise StitchInterchangeError("stitch_program_scalar_invalid")
        try:
            payload = _canonical(value)
        except (TypeError, ValueError, UnicodeError) as exc:
            raise StitchInterchangeError(
                "stitch_program_scalar_invalid") from exc
        return _SCALAR_PREFIX + payload.hex()
    raise StitchInterchangeError("stitch_program_value_type_invalid")


def _term(value: Any, *, depth: int, budget: list[int]) -> str:
    budget[0] += 1
    if budget[0] > _MAX_NODES or depth > _MAX_DEPTH:
        raise StitchInterchangeError("stitch_program_complexity_limit")
    if isinstance(value, Mapping):
        if any(not isinstance(key, str) for key in value):
            raise StitchInterchangeError("stitch_program_object_key_invalid")
        result = _OBJECT_NIL
        for key in reversed(sorted(value)):
            entry = "(" + _OBJECT_ENTRY + " " + _scalar(key) + " " + \
                _term(value[key], depth=depth + 2, budget=budget) + ")"
            result = "(" + _OBJECT_CONS + " " + entry + " " + result + ")"
        return result
    if isinstance(value, list):
        result = _ARRAY_NIL
        for item in reversed(value):
            result = "(" + _ARRAY_CONS + " " + \
                _term(item, depth=depth + 1, budget=budget) + " " + result + ")"
        return result
    return _scalar(value)


def encode_stitch_program(*, program: Any) -> str:
    """Encode a nonempty operation list as a lossless Stitch input term.

    JSON object keys are emitted in sorted order because their insertion order
    is not part of SentientOS program semantics. Scalar tokens contain the
    canonical JSON bytes as hexadecimal, so arbitrary text cannot become
    Stitch syntax and values retain their JSON types.
    """
    if (not isinstance(program, list) or not program
            or any(not isinstance(operation, Mapping) for operation in program)):
        raise StitchInterchangeError("stitch_program_shape_invalid")
    encoded = _term(program, depth=0, budget=[0])
    try:
        source = _canonical(program)
    except (TypeError, ValueError, UnicodeError) as exc:
        raise StitchInterchangeError("stitch_program_value_invalid") from exc
    if len(source) > _MAX_SOURCE_BYTES:
        raise StitchInterchangeError("stitch_program_size_limit")
    if len(encoded.encode("ascii")) > _MAX_TERM_BYTES:
        raise StitchInterchangeError("stitch_program_term_size_limit")
    return encoded


def _parse_term(source: str) -> Any:
    if not isinstance(source, str):
        raise StitchInterchangeError("stitch_program_term_size_limit")
    try:
        encoded_source = source.encode("utf-8")
    except UnicodeError as exc:
        raise StitchInterchangeError(
            "stitch_program_term_syntax_invalid") from exc
    if len(encoded_source) > _MAX_TERM_BYTES:
        raise StitchInterchangeError("stitch_program_term_size_limit")
    tokens = _TOKEN.findall(source)
    if "".join(tokens) != re.sub(r"\s+", "", source):
        raise StitchInterchangeError("stitch_program_term_syntax_invalid")
    index = 0
    nodes = 0

    def parse(depth: int = 0) -> Any:
        nonlocal index, nodes
        nodes += 1
        if nodes > _MAX_NODES or depth > _MAX_DEPTH:
            raise StitchInterchangeError("stitch_program_complexity_limit")
        if index >= len(tokens):
            raise StitchInterchangeError("stitch_program_term_syntax_invalid")
        token = tokens[index]
        index += 1
        if token == "(":
            parts = []
            while index < len(tokens) and tokens[index] != ")":
                parts.append(parse(depth + 1))
            if index >= len(tokens) or not parts:
                raise StitchInterchangeError("stitch_program_term_syntax_invalid")
            index += 1
            return parts
        if token == ")":
            raise StitchInterchangeError("stitch_program_term_syntax_invalid")
        return token

    parsed = parse()
    if index != len(tokens):
        raise StitchInterchangeError("stitch_program_term_syntax_invalid")
    return parsed


def _decode_scalar(token: Any) -> Any:
    if not isinstance(token, str) or not token.startswith(_SCALAR_PREFIX):
        raise StitchInterchangeError("stitch_program_scalar_invalid")
    encoded = token[len(_SCALAR_PREFIX):]
    if (not encoded or len(encoded) % 2
            or re.fullmatch(r"[0-9a-f]+", encoded) is None):
        raise StitchInterchangeError("stitch_program_scalar_invalid")
    try:
        value = json.loads(bytes.fromhex(encoded).decode("utf-8"),
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
        raise StitchInterchangeError("stitch_program_scalar_invalid") from exc
    if value is None or type(value) in {bool, int, float, str}:
        if isinstance(value, float) and not math.isfinite(value):
            raise StitchInterchangeError("stitch_program_scalar_invalid")
        return value
    raise StitchInterchangeError("stitch_program_scalar_invalid")


def _decode_term(term: Any, *, depth: int, budget: list[int]) -> Any:
    budget[0] += 1
    if budget[0] > _MAX_NODES or depth > _MAX_DEPTH:
        raise StitchInterchangeError("stitch_program_complexity_limit")
    if isinstance(term, str):
        if term in {_ARRAY_NIL, _OBJECT_NIL}:
            return [] if term == _ARRAY_NIL else {}
        return _decode_scalar(term)
    if not isinstance(term, list) or not term:
        raise StitchInterchangeError("stitch_program_term_shape_invalid")
    constructor = term[0]
    if constructor == _ARRAY_CONS and len(term) == 3:
        head = _decode_term(term[1], depth=depth + 1, budget=budget)
        tail = _decode_term(term[2], depth=depth + 1, budget=budget)
        if not isinstance(tail, list):
            raise StitchInterchangeError("stitch_program_array_tail_invalid")
        return [head, *tail]
    if constructor == _OBJECT_CONS and len(term) == 3:
        entry = term[1]
        if (not isinstance(entry, list) or len(entry) != 3
                or entry[0] != _OBJECT_ENTRY):
            raise StitchInterchangeError("stitch_program_object_entry_invalid")
        key = _decode_scalar(entry[1])
        value = _decode_term(entry[2], depth=depth + 2, budget=budget)
        tail = _decode_term(term[2], depth=depth + 1, budget=budget)
        if (not isinstance(key, str) or not isinstance(tail, dict)
                or key in tail):
            raise StitchInterchangeError("stitch_program_object_tail_invalid")
        return {key: value, **tail}
    raise StitchInterchangeError("stitch_program_constructor_invalid")


def decode_stitch_program(*, expression: str) -> list[dict[str, Any]]:
    """Decode an unrewritten interchange term into ordinary program JSON."""
    term = _parse_term(expression)
    program = _decode_term(term, depth=0, budget=[0])
    if (not isinstance(program, list) or not program
            or any(not isinstance(operation, dict) for operation in program)):
        raise StitchInterchangeError("stitch_program_shape_invalid")
    return program


def _decode_stitch_json_term(term: Any) -> Any:
    """Decode a fully expanded Stitch term without requiring program shape."""
    return _decode_term(term, depth=0, budget=[0])


def _expand_stitch_json_term(*, expression: str, abstractions: Any,
        override_name: str | None = None,
        override_arguments: Sequence[Any] = (),
        override_argument_sets: Sequence[Sequence[Any]] | None = None) -> Any:
    """Expand Stitch terms, optionally replacing one abstraction's arguments.

    ``abstractions`` is a sequence of closed ``{name, arity, body}`` mappings,
    in Stitch's returned order. De Bruijn-style ``#0`` variables in a body
    refer to the first call argument, ``#1`` to the second, and so on. Unknown
    function names, arity mismatches, recursive definitions, free variables,
    and over-budget expansions are rejected. ``override_argument_sets`` can
    bind separate slot markers at each call site of ``override_name``; its
    count must exactly match the expanded expression's call count.
    """
    if (not isinstance(abstractions, list)
            or len(abstractions) > _MAX_ABSTRACTIONS):
        raise StitchInterchangeError("stitch_abstractions_invalid")
    if (override_argument_sets is not None
            and (override_name is None or override_arguments
                or not isinstance(override_argument_sets, Sequence)
                or isinstance(override_argument_sets, (str, bytes, bytearray))
                or any(not isinstance(arguments, Sequence)
                    or isinstance(arguments, (str, bytes, bytearray))
                    for arguments in override_argument_sets))):
        raise StitchInterchangeError("stitch_abstraction_override_invalid")
    definitions: dict[str, tuple[int, Any]] = {}
    for raw in abstractions:
        if (not isinstance(raw, Mapping)
                or set(raw) != {"name", "arity", "body"}
                or not isinstance(raw.get("name"), str)
                or _ABSTRACTION_NAME.fullmatch(raw["name"]) is None
                or type(raw.get("arity")) is not int
                or not 0 <= raw["arity"] <= 64
                or not isinstance(raw.get("body"), str)
                or raw["name"] in definitions):
            raise StitchInterchangeError("stitch_abstraction_invalid")
        body = _parse_term(raw["body"])
        definitions[raw["name"]] = (raw["arity"], body)

    budget = [0]
    override_use_index = [0]

    def apply_remaining_arguments(function: Any, arguments: Sequence[Any], *,
            bindings: list[Any] | None, stack: tuple[str, ...], depth: int
            ) -> Any:
        """Apply arguments beyond an abstraction's declared arity.

        Stitch permits an abstraction to return a function and then applies
        additional arguments to that result. Its surface syntax renders that
        as one flat parenthesized application, so the first abstraction call
        consumes exactly its declared arity and the remaining arguments are
        applied to the expanded result.
        """
        if not arguments:
            return function
        if isinstance(function, list) and function and isinstance(
                function[0], str):
            application = [*function, *arguments]
        else:
            application = [function, *arguments]
        return expand(application, bindings=bindings, stack=stack,
            depth=depth + 1)

    def expand(term: Any, *, bindings: list[Any] | None,
            stack: tuple[str, ...], depth: int) -> Any:
        budget[0] += 1
        if budget[0] > _MAX_NODES or depth > _MAX_DEPTH:
            raise StitchInterchangeError("stitch_expansion_complexity_limit")
        if isinstance(term, str):
            variable = _ABSTRACTION_VARIABLE.fullmatch(term)
            if variable is not None:
                index = int(variable.group(1))
                if bindings is None or index >= len(bindings):
                    raise StitchInterchangeError(
                        "stitch_abstraction_variable_invalid")
                return bindings[index]
            if term in definitions:
                arity, body = definitions[term]
                if arity != 0:
                    raise StitchInterchangeError(
                        "stitch_abstraction_arity_mismatch")
                if term in stack:
                    raise StitchInterchangeError(
                        "stitch_abstraction_cycle_invalid")
                return expand(body, bindings=[], stack=stack + (term,),
                    depth=depth + 1)
            if term.startswith("fn_") and term not in definitions:
                raise StitchInterchangeError("stitch_abstraction_unknown")
            return term
        if not isinstance(term, list) or not term:
            raise StitchInterchangeError("stitch_expansion_term_invalid")
        head = term[0]
        if isinstance(head, str) and head in definitions:
            arity, body = definitions[head]
            arguments = term[1:]
            if len(arguments) < arity:
                raise StitchInterchangeError(
                    "stitch_abstraction_arity_mismatch")
            if head in stack:
                raise StitchInterchangeError("stitch_abstraction_cycle_invalid")
            if head == override_name:
                if override_argument_sets is None:
                    resolved_arguments = list(override_arguments)
                else:
                    if override_use_index[0] >= len(override_argument_sets):
                        raise StitchInterchangeError(
                            "stitch_abstraction_override_use_mismatch")
                    resolved_arguments = list(
                        override_argument_sets[override_use_index[0]])
                    override_use_index[0] += 1
                if len(resolved_arguments) != arity:
                    raise StitchInterchangeError(
                        "stitch_abstraction_arity_mismatch")
            else:
                resolved_arguments = [expand(argument, bindings=bindings,
                    stack=stack, depth=depth + 1)
                    for argument in arguments[:arity]]
            expanded_body = expand(body, bindings=resolved_arguments,
                stack=stack + (head,), depth=depth + 1)
            return apply_remaining_arguments(expanded_body,
                arguments[arity:], bindings=bindings, stack=stack,
                depth=depth + 1)
        return [expand(part, bindings=bindings, stack=stack,
            depth=depth + 1) for part in term]

    if override_name is not None and override_name not in definitions:
        raise StitchInterchangeError("stitch_abstraction_unknown")
    expanded = expand(_parse_term(expression), bindings=None, stack=(), depth=0)
    if (override_argument_sets is not None
            and override_use_index[0] != len(override_argument_sets)):
        raise StitchInterchangeError(
            "stitch_abstraction_override_use_mismatch")
    return expanded


def expand_stitch_program(*, expression: str,
        abstractions: Any) -> list[dict[str, Any]]:
    """Expand Stitch ``fn_*`` calls and decode the resulting JSON program.

    ``abstractions`` is a sequence of closed ``{name, arity, body}`` mappings,
    in Stitch's returned order. De Bruijn-style ``#0`` variables in a body
    refer to the first call argument, ``#1`` to the second, and so on. Unknown
    function names, arity mismatches, recursive definitions, free variables,
    and over-budget expansions are rejected.
    """
    expanded = _expand_stitch_json_term(expression=expression,
        abstractions=abstractions)
    program = _decode_term(expanded, depth=0, budget=[0])
    if (not isinstance(program, list) or not program
            or any(not isinstance(operation, dict) for operation in program)):
        raise StitchInterchangeError("stitch_program_shape_invalid")
    return program


def _archive_skill(*, archive: Mapping[str, Any],
        source_skill_digest: str) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        checked = verify_experimental_procedure_archive(archive)
    except Exception as exc:
        raise StitchInterchangeError("stitch_source_archive_invalid") from exc
    skill_digest = _check_digest(source_skill_digest,
        "stitch_source_skill_digest")
    skill = next((item for item in checked["procedures"]
        if item["skill_digest"] == skill_digest), None)
    if skill is None:
        raise StitchInterchangeError("stitch_source_skill_not_in_archive")
    return checked, skill


def build_stitch_program_packet(*, source_archive: Mapping[str, Any],
        source_skill_digest: str) -> dict[str, Any]:
    """Bind a verified archived program to Stitch syntax without inheriting it."""
    checked_archive, skill = _archive_skill(archive=source_archive,
        source_skill_digest=source_skill_digest)
    archive_digest = checked_archive["archive_digest"]
    skill_digest = skill["skill_digest"]
    program = skill["program"]
    expression = encode_stitch_program(program=program)
    semantic = {
        "schema_version": INTERCHANGE_SCHEMA,
        "source_archive_digest": archive_digest,
        "source_skill_digest": skill_digest,
        "input_type": skill["input_type"],
        "output_type": skill["output_type"],
        "source_program_digest": _digest(program),
        "stitch_expression": expression,
        "round_trip_program_digest": _digest(
            decode_stitch_program(expression=expression)),
        "source_qualification_status": "referenced_only",
        "qualification_inherited": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic)}


def verify_stitch_program_packet_integrity(*, packet: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Verify a runner-safe packet without opening the source archive."""
    fields = {"schema_version", "source_archive_digest", "source_skill_digest",
        "input_type", "output_type",
        "source_program_digest", "stitch_expression",
        "round_trip_program_digest", "source_qualification_status",
        "qualification_inherited", "authority", "packet_digest"}
    if not isinstance(packet, Mapping) or set(packet) != fields:
        raise StitchInterchangeError("stitch_packet_invalid")
    semantic = {key: value for key, value in packet.items()
        if key != "packet_digest"}
    if (packet.get("schema_version") != INTERCHANGE_SCHEMA
            or not _valid_packet_digest(packet.get("source_archive_digest"))
            or not _valid_packet_digest(packet.get("source_skill_digest"))
            or packet.get("input_type") not in {"integer", "text",
                "sequence_text"}
            or packet.get("output_type") not in {"integer", "text",
                "sequence_text", "boolean"}
            or not _valid_packet_digest(packet.get("source_program_digest"))
            or not _valid_packet_digest(packet.get("round_trip_program_digest"))
            or packet.get("source_qualification_status") != "referenced_only"
            or packet.get("qualification_inherited") is not False
            or packet.get("authority") is not False
            or not isinstance(packet.get("stitch_expression"), str)):
        raise StitchInterchangeError("stitch_packet_binding_invalid")
    try:
        packet_digest = _digest(semantic)
    except (TypeError, ValueError, UnicodeError) as exc:
        raise StitchInterchangeError("stitch_packet_invalid") from exc
    if packet.get("packet_digest") != packet_digest:
        raise StitchInterchangeError("stitch_packet_digest_mismatch")
    program = decode_stitch_program(expression=packet["stitch_expression"])
    if (_digest(program) != packet.get("source_program_digest")
            or _digest(program) != packet.get("round_trip_program_digest")):
        raise StitchInterchangeError("stitch_packet_round_trip_mismatch")
    return {"program": program,
        "source_archive_digest": packet["source_archive_digest"],
        "source_skill_digest": packet["source_skill_digest"],
        "input_type": packet["input_type"],
        "output_type": packet["output_type"],
        "source_program_digest": packet["source_program_digest"],
        "authority": False}


def _valid_packet_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def verify_stitch_program_packet(*, packet: Mapping[str, Any],
        source_archive: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Verify archive membership and semantic round-trip, returning program."""
    checked_packet = verify_stitch_program_packet_integrity(packet=packet)
    try:
        checked_archive = verify_experimental_procedure_archive(source_archive)
    except Exception as exc:
        raise StitchInterchangeError("stitch_source_archive_invalid") from exc
    archive_digest = checked_archive["archive_digest"]
    if checked_packet["source_archive_digest"] != archive_digest:
        raise StitchInterchangeError("stitch_packet_binding_invalid")
    try:
        _, skill = _archive_skill(archive=checked_archive,
            source_skill_digest=checked_packet["source_skill_digest"])
    except StitchInterchangeError as exc:
        raise StitchInterchangeError(
            "stitch_packet_binding_invalid") from exc
    program = checked_packet["program"]
    if (program != skill["program"]
            or checked_packet["input_type"] != skill["input_type"]
            or checked_packet["output_type"] != skill["output_type"]):
        raise StitchInterchangeError("stitch_packet_round_trip_mismatch")
    return {"program": program,
        "source_archive_digest": archive_digest,
        "source_skill_digest": skill["skill_digest"],
        "input_type": skill["input_type"],
        "output_type": skill["output_type"],
        "source_program_digest": checked_packet["source_program_digest"],
        "target_qualification_status": "unqualified",
        "qualification_inherited": False,
        "authority": False}


def verify_stitch_program_rewrite(*, packet: Mapping[str, Any],
        source_archive: Mapping[str, Any], rewritten_expression: str,
        abstractions: Any) -> dict[str, Any]:
    """Verify expanded Stitch output exactly matches its archived source.

    The returned program remains an unqualified target candidate. Matching the
    source establishes serialization and expansion fidelity only.
    """
    source = verify_stitch_program_packet(packet=packet,
        source_archive=source_archive)
    expanded = expand_stitch_program(expression=rewritten_expression,
        abstractions=abstractions)
    if expanded != source["program"]:
        raise StitchInterchangeError("stitch_rewrite_program_mismatch")
    return {"program": expanded,
        "source_archive_digest": source["source_archive_digest"],
        "source_skill_digest": source["source_skill_digest"],
        "source_program_digest": _digest(expanded),
        "target_qualification_status": "unqualified",
        "qualification_inherited": False,
        "authority": False}


def run_stitch_program_abstraction_search(*,
        packets: Sequence[Mapping[str, Any]], iterations: int = 1,
        max_arity: int = 3, stitch_compress: Any | None = None,
        stitch_version: str | None = None) -> dict[str, Any]:
    """Run CPU Stitch on source-only packets and verify every source rewrite.

    The packets contain archived procedure programs, not task examples or
    answer values. Returned abstractions and rewritten programs remain
    unqualified; this function does not claim target transfer or competence.
    """
    if (not isinstance(packets, Sequence)
            or isinstance(packets, (str, bytes, bytearray))
            or not 2 <= len(packets) <= 256
            or type(iterations) is not int or not 1 <= iterations <= 16
            or type(max_arity) is not int or not 0 <= max_arity <= 8):
        raise StitchInterchangeError("stitch_search_policy_invalid")
    checked = [verify_stitch_program_packet_integrity(packet=packet)
        for packet in packets]
    archive_digests = {item["source_archive_digest"] for item in checked}
    skill_digests = [item["source_skill_digest"] for item in checked]
    type_pairs = {(item["input_type"], item["output_type"]) for item in checked}
    if (len(archive_digests) != 1 or len(set(skill_digests)) != len(skill_digests)
            or len(type_pairs) != 1):
        raise StitchInterchangeError("stitch_search_source_scope_invalid")

    compress_fn: Any = stitch_compress
    if compress_fn is None:
        try:
            from stitch_core import compress
            resolved_version = importlib.metadata.version("stitch_core")
        except (ImportError, importlib.metadata.PackageNotFoundError) as exc:
            raise StitchInterchangeError(
                "stitch_runtime_unavailable") from exc
        compress_fn = compress
        if stitch_version is not None and stitch_version != resolved_version:
            raise StitchInterchangeError("stitch_runtime_version_mismatch")
        stitch_version = resolved_version
    elif (not callable(compress_fn)
            or not isinstance(stitch_version, str) or not stitch_version):
        raise StitchInterchangeError("stitch_runtime_invalid")

    started_process = time.process_time()
    started_wall = time.perf_counter()
    try:
        result = compress_fn(
            [packet["stitch_expression"] for packet in packets],
            iterations=iterations, max_arity=max_arity, silent=True,
            rewritten_intermediates=True)
    except Exception as exc:
        raise StitchInterchangeError("stitch_runtime_failed") from exc
    process_seconds = time.process_time() - started_process
    wall_seconds = time.perf_counter() - started_wall
    raw_abstractions = getattr(result, "abstractions", None)
    rewritten = getattr(result, "rewritten", None)
    raw_summary = getattr(result, "json", None)
    if (not isinstance(raw_abstractions, list)
            or not isinstance(rewritten, list)
            or len(rewritten) != len(packets)
            or not isinstance(raw_summary, Mapping)):
        raise StitchInterchangeError("stitch_runtime_result_invalid")
    abstractions = []
    for item in raw_abstractions:
        definition = {"name": getattr(item, "name", None),
            "arity": getattr(item, "arity", None),
            "body": getattr(item, "body", None)}
        if (not isinstance(definition["name"], str)
                or type(definition["arity"]) is not int
                or not isinstance(definition["body"], str)):
            raise StitchInterchangeError("stitch_runtime_abstraction_invalid")
        abstractions.append(definition)
    if any(not isinstance(expression, str) for expression in rewritten):
        raise StitchInterchangeError("stitch_runtime_rewrite_invalid")

    expanded = [expand_stitch_program(expression=expression,
        abstractions=abstractions) for expression in rewritten]
    if any(program != source["program"]
            for program, source in zip(expanded, checked, strict=True)):
        raise StitchInterchangeError("stitch_source_round_trip_mismatch")
    cost_summary = {key: raw_summary[key] for key in (
        "original_cost", "final_cost", "compression_ratio")
        if key in raw_summary and type(raw_summary[key]) in {int, float}
            and math.isfinite(raw_summary[key])}
    semantic = {
        "schema_version": "sentientos.stitch_source_abstraction_search:v1",
        "source_archive_digest": next(iter(archive_digests)),
        "source_skill_digests": skill_digests,
        "input_type": checked[0]["input_type"],
        "output_type": checked[0]["output_type"],
        "source_program_digests": [item["source_program_digest"]
            for item in checked],
        "stitch_version": stitch_version,
        "iterations_requested": iterations,
        "max_arity": max_arity,
        "abstractions": abstractions,
        "rewritten_source_expressions": rewritten,
        "expanded_source_program_digests": [_digest(program)
            for program in expanded],
        "all_source_round_trips_verified": True,
        "qualification_inherited": False,
        "target_qualification_status": "unqualified",
        "stitch_cost_summary": cost_summary,
        "process_seconds": process_seconds,
        "wall_seconds": wall_seconds,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "result_digest": _digest(semantic)}
