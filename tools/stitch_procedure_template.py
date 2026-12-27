"""Typed, unqualified candidate instances from bounded Stitch templates.

This module does not run Stitch or confer source qualification. A caller must
extract a template from a verified archive and independently qualify every
instantiated candidate on its target task.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from tools.search_boolean_procedure_cycle_candidates import (
    SEARCH_SCHEMA,
    _fits,
    _predicates,
    _sequence_predicates,
    _validate_acquisition_release,
)

TEMPLATE_SCHEMA = "sentientos.stitch_text_rewrite_template:v1"
INSTANCE_SCHEMA = "sentientos.stitch_text_rewrite_instance:v1"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_WORDS = 64
_MAX_INSTANCES = _MAX_WORDS * _MAX_WORDS


class StitchProcedureTemplateError(ValueError):
    """A Stitch template or candidate instance failed its closed contract."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_text_rewrite_template(*, source_archive_digest: str,
        abstract_program: Sequence[Mapping[str, Any]],
        source_use_count: int, stitch_version: str) -> dict[str, Any]:
    """Validate and bind the observed two-slot, one-op Stitch abstraction.

    Slot zero must fill ``preceding_token`` and slot one must fill
    ``replacement``. The fixed target token remains private in the template
    packet. This function does not make the template a qualified procedure.
    """
    if (not isinstance(abstract_program, Sequence)
            or isinstance(abstract_program, (str, bytes, bytearray))
            or len(abstract_program) != 1
            or not isinstance(abstract_program[0], Mapping)
            or set(abstract_program[0]) != {"op", "preceding_token",
                "target_token", "replacement"}
            or abstract_program[0].get("op") != "text_replace_after_token"
            or abstract_program[0].get("preceding_token") != {"slot": 0}
            or abstract_program[0].get("replacement") != {"slot": 1}
            or type(abstract_program[0].get("target_token")) is not str
            or not abstract_program[0]["target_token"]):
        raise StitchProcedureTemplateError("stitch_abstraction_shape_invalid")
    semantic = {
        "schema_version": TEMPLATE_SCHEMA,
        "source_archive_digest": source_archive_digest,
        "abstraction_digest": _digest(abstract_program),
        "stitch_version": stitch_version,
        "input_type": "text",
        "output_type": "text",
        "operation": "text_replace_after_token",
        "parameter_fields": ["preceding_token", "replacement"],
        "fixed_fields": {"target_token": abstract_program[0]["target_token"]},
        "source_use_count": source_use_count,
        "source_qualification_inherited": False,
        "authority": False,
    }
    checked = _verify_template_semantic(semantic)
    return {**checked, "template_digest": _digest(checked)}


def _verify_template_semantic(semantic: Mapping[str, Any]
        ) -> dict[str, Any]:
    expected = {"schema_version", "source_archive_digest",
        "abstraction_digest", "stitch_version", "input_type",
        "output_type", "operation", "parameter_fields", "fixed_fields",
        "source_use_count", "source_qualification_inherited", "authority"}
    if (not isinstance(semantic, Mapping) or set(semantic) != expected
            or semantic.get("schema_version") != TEMPLATE_SCHEMA
            or not isinstance(semantic.get("source_archive_digest"), str)
            or _DIGEST.fullmatch(semantic["source_archive_digest"]) is None
            or not isinstance(semantic.get("abstraction_digest"), str)
            or _DIGEST.fullmatch(semantic["abstraction_digest"]) is None
            or not isinstance(semantic.get("stitch_version"), str)
            or not semantic["stitch_version"]
            or semantic.get("input_type") != "text"
            or semantic.get("output_type") != "text"
            or semantic.get("operation") != "text_replace_after_token"
            or semantic.get("parameter_fields") != [
                "preceding_token", "replacement"]
            or not isinstance(semantic.get("fixed_fields"), Mapping)
            or set(semantic["fixed_fields"]) != {"target_token"}
            or not isinstance(semantic["fixed_fields"].get("target_token"), str)
            or not semantic["fixed_fields"]["target_token"]
            or type(semantic.get("source_use_count")) is not int
            or semantic["source_use_count"] < 1
            or semantic.get("source_qualification_inherited") is not False
            or semantic.get("authority") is not False):
        raise StitchProcedureTemplateError("stitch_template_invalid")
    return dict(semantic)


def verify_text_rewrite_template(*, template: Mapping[str, Any]
        ) -> dict[str, Any]:
    fields = {"schema_version", "source_archive_digest", "abstraction_digest",
        "stitch_version", "input_type", "output_type", "operation",
        "parameter_fields", "fixed_fields", "source_use_count",
        "source_qualification_inherited", "authority", "template_digest"}
    if not isinstance(template, Mapping) or set(template) != fields:
        raise StitchProcedureTemplateError("stitch_template_invalid")
    semantic = {key: template[key] for key in fields if key != "template_digest"}
    checked = _verify_template_semantic(semantic)
    if (not isinstance(template.get("template_digest"), str)
            or _DIGEST.fullmatch(template["template_digest"]) is None
            or template["template_digest"] != _digest(checked)):
        raise StitchProcedureTemplateError("stitch_template_digest_mismatch")
    return {**checked, "template_digest": template["template_digest"]}


def instantiate_text_rewrite_template(*, template: Mapping[str, Any],
        acquisition_release: Mapping[str, Any], preceding_token: str,
        replacement: str) -> dict[str, Any]:
    """Build one ordinary text->text candidate, explicitly still unqualified."""
    checked = verify_text_rewrite_template(template=template)
    try:
        task_digest, release_digest, _, words, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchProcedureTemplateError(
            "stitch_template_acquisition_release_invalid") from exc
    if (input_type != "text"
            or not isinstance(preceding_token, str) or not preceding_token
            or not isinstance(replacement, str) or not replacement):
        raise StitchProcedureTemplateError("stitch_template_argument_invalid")
    if preceding_token not in words or replacement not in words:
        raise StitchProcedureTemplateError(
            "stitch_template_argument_not_in_acquisition_inputs")
    return _make_text_rewrite_instance(template=checked,
        task_digest=task_digest, release_digest=release_digest,
        preceding_token=preceding_token, replacement=replacement)


def _make_text_rewrite_instance(*, template: Mapping[str, Any],
        task_digest: str, release_digest: str, preceding_token: str,
        replacement: str) -> dict[str, Any]:
    program = [{"op": template["operation"],
        "preceding_token": preceding_token,
        "target_token": template["fixed_fields"]["target_token"],
        "replacement": replacement}]
    semantic = {
        "schema_version": INSTANCE_SCHEMA,
        "template_digest": template["template_digest"],
        "source_archive_digest": template["source_archive_digest"],
        "abstraction_digest": template["abstraction_digest"],
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "input_type": "text",
        "output_type": "text",
        "candidate_program": program,
        "candidate_program_digest": _digest(program),
        "target_qualification_status": "unqualified",
        "source_qualification_inherited": False,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "instance_digest": _digest(semantic)}


def instantiate_text_rewrite_grid(*, template: Mapping[str, Any],
        acquisition_release: Mapping[str, Any],
        max_instances: int = _MAX_INSTANCES
        ) -> list[dict[str, Any]]:
    """Instantiate from the existing closed acquisition-only release.

    The existing release verifier derives vocabulary from inputs only and
    rejects extra qualification/held-out fields before any candidate is made.
    """
    checked = verify_text_rewrite_template(template=template)
    if (type(max_instances) is not int or max_instances < 1
            or max_instances > _MAX_INSTANCES):
        raise StitchProcedureTemplateError("stitch_template_grid_invalid")
    try:
        task_digest, release_digest, _, vocabulary, _ = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchProcedureTemplateError(
            "stitch_template_acquisition_release_invalid") from exc
    vocabulary = list(vocabulary)
    if len(vocabulary) > _MAX_WORDS or len(vocabulary) ** 2 > max_instances:
        raise StitchProcedureTemplateError("stitch_template_grid_budget_exceeded")
    return [_make_text_rewrite_instance(template=checked,
                preceding_token=preceding, replacement=replacement,
                task_digest=task_digest, release_digest=release_digest)
        for preceding in vocabulary for replacement in vocabulary]


def propose_text_stitch_template_candidate(*, template: Mapping[str, Any],
        acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        max_candidate_evaluations: int = 100_000) -> dict[str, Any]:
    """Search acquisition inputs with template instances and text predicates.

    This is a separate, model-free candidate strategy. The found program is
    still unqualified and must go through the ordinary independent scorer.
    """
    checked = verify_text_rewrite_template(template=template)
    try:
        task_digest, release_digest, examples, words, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchProcedureTemplateError(
            "stitch_template_acquisition_release_invalid") from exc
    if input_type != "text":
        raise StitchProcedureTemplateError(
            "stitch_template_input_type_mismatch")
    if (not isinstance(excluded_candidate_digests, Sequence)
            or isinstance(excluded_candidate_digests,
                (str, bytes, bytearray))
            or any(not isinstance(digest, str)
                or _DIGEST.fullmatch(digest) is None
                for digest in excluded_candidate_digests)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= _MAX_INSTANCES * 64):
        raise StitchProcedureTemplateError("stitch_template_search_policy_invalid")

    excluded = set(excluded_candidate_digests)
    instances = instantiate_text_rewrite_grid(template=checked,
        acquisition_release=acquisition_release)
    evaluated = 0
    enumerated = 0
    for instance in instances:
        for predicate in _predicates(words):
            program = [*instance["candidate_program"], predicate]
            candidate_digest = _digest(program)
            enumerated += 1
            if candidate_digest in excluded:
                continue
            if evaluated >= max_candidate_evaluations:
                return _template_search_result(template=checked,
                    task_digest=task_digest, release_digest=release_digest,
                    status="search_budget_exceeded", program=None,
                    candidate_digest=None, enumerated=enumerated,
                    evaluated=evaluated, example_count=len(examples))
            evaluated += 1
            if _fits(program, examples, candidate_digest=candidate_digest):
                return _template_search_result(template=checked,
                    task_digest=task_digest, release_digest=release_digest,
                    status="candidate_found", program=program,
                    candidate_digest=candidate_digest, enumerated=enumerated,
                    evaluated=evaluated, example_count=len(examples))
    return _template_search_result(template=checked,
        task_digest=task_digest, release_digest=release_digest,
        status="search_exhausted", program=None, candidate_digest=None,
        enumerated=enumerated, evaluated=evaluated,
        example_count=len(examples))


def propose_sequence_stitch_template_candidate(*,
        template: Mapping[str, Any], acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        max_candidate_evaluations: int = 100_000) -> dict[str, Any]:
    """Search sequence tasks with the template used as a typed text mapper.

    The abstraction is a text -> text subprocedure. Each candidate wraps it in
    ``sequence_map_text_template`` with digest provenance, then applies one
    existing Boolean sequence predicate. The resulting full task candidate is
    still unqualified and must pass the ordinary independent scorer.
    """
    checked = verify_text_rewrite_template(template=template)
    try:
        task_digest, release_digest, examples, words, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchProcedureTemplateError(
            "stitch_template_acquisition_release_invalid") from exc
    if input_type != "sequence_text":
        raise StitchProcedureTemplateError(
            "stitch_template_sequence_input_type_mismatch")
    if (not isinstance(excluded_candidate_digests, Sequence)
            or isinstance(excluded_candidate_digests,
                (str, bytes, bytearray))
            or any(not isinstance(digest, str)
                or _DIGEST.fullmatch(digest) is None
                for digest in excluded_candidate_digests)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= _MAX_INSTANCES * 64):
        raise StitchProcedureTemplateError(
            "stitch_template_search_policy_invalid")

    excluded = set(excluded_candidate_digests)
    predicates = tuple(_sequence_predicates(words))
    enumerated = evaluated = 0
    for preceding_token in words:
        for replacement in words:
            mapped_program = [{"op": checked["operation"],
                "preceding_token": preceding_token,
                "target_token": checked["fixed_fields"]["target_token"],
                "replacement": replacement}]
            for predicate in predicates:
                program = [{"op": "sequence_map_text_template",
                    "template_digest": checked["template_digest"],
                    "source_archive_digest": checked[
                        "source_archive_digest"],
                    "abstraction_digest": checked["abstraction_digest"],
                    "program": mapped_program}, predicate]
                candidate_digest = _digest(program)
                enumerated += 1
                if candidate_digest in excluded:
                    continue
                if evaluated >= max_candidate_evaluations:
                    return _template_search_result(template=checked,
                        task_digest=task_digest,
                        release_digest=release_digest,
                        status="search_budget_exceeded", program=None,
                        candidate_digest=None, enumerated=enumerated,
                        evaluated=evaluated, example_count=len(examples),
                        grammar_id=(
                            "sentientos.boolean_procedure_candidate_search:"
                            "stitch-sequence-template-v1"))
                evaluated += 1
                if _fits(program, examples,
                        candidate_digest=candidate_digest):
                    return _template_search_result(template=checked,
                        task_digest=task_digest,
                        release_digest=release_digest,
                        status="candidate_found", program=program,
                        candidate_digest=candidate_digest,
                        enumerated=enumerated, evaluated=evaluated,
                        example_count=len(examples),
                        grammar_id=(
                            "sentientos.boolean_procedure_candidate_search:"
                            "stitch-sequence-template-v1"))
    return _template_search_result(template=checked,
        task_digest=task_digest, release_digest=release_digest,
        status="search_exhausted", program=None, candidate_digest=None,
        enumerated=enumerated, evaluated=evaluated,
        example_count=len(examples), grammar_id=(
            "sentientos.boolean_procedure_candidate_search:"
            "stitch-sequence-template-v1"))


def _template_search_result(*, template: Mapping[str, Any], task_digest: str,
        release_digest: str, status: str,
        program: list[dict[str, Any]] | None, candidate_digest: str | None,
        enumerated: int, evaluated: int, example_count: int,
        grammar_id: str = (
            "sentientos.boolean_procedure_candidate_search:"
            "stitch-text-template-v1")
        ) -> dict[str, Any]:
    semantic = {
        "schema_version": SEARCH_SCHEMA,
        "grammar_id": grammar_id,
        "strategy_id": "stitch_parameter_template",
        "template_digest": template["template_digest"],
        "source_archive_digest": template["source_archive_digest"],
        "abstraction_digest": template["abstraction_digest"],
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "status": status,
        "candidate_program": program,
        "candidate_program_digest": candidate_digest,
        "candidate_qualification_status": "unqualified",
        "candidate_evaluations": evaluated,
        "candidate_example_evaluations": evaluated * example_count,
        "candidate_programs_enumerated": enumerated,
        "support_label_count": example_count,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "answer_values_recorded": False,
        "authority": False,
    }
    return {**semantic, "search_digest": _digest(semantic)}


def verify_text_rewrite_instance(*, instance: Mapping[str, Any],
        template: Mapping[str, Any],
        acquisition_release: Mapping[str, Any]) -> dict[str, Any]:
    """Rebind a candidate to its exact template and input-only vocabulary."""
    checked_template = verify_text_rewrite_template(template=template)
    fields = {"schema_version", "template_digest", "source_archive_digest",
        "abstraction_digest", "task_digest", "acquisition_release_digest",
        "input_type", "output_type",
        "candidate_program", "candidate_program_digest",
        "target_qualification_status", "source_qualification_inherited",
        "answer_values_recorded", "heldout_answers_accessed", "authority",
        "instance_digest"}
    if not isinstance(instance, Mapping) or set(instance) != fields:
        raise StitchProcedureTemplateError("stitch_template_instance_invalid")
    try:
        task_digest, release_digest, _, words, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise StitchProcedureTemplateError(
            "stitch_template_acquisition_release_invalid") from exc
    program = instance.get("candidate_program")
    if (instance.get("schema_version") != INSTANCE_SCHEMA
            # This instance is a text -> text procedure. Sequence inputs need
            # an explicit sequence-map wrapper and must not be accepted by
            # this verifier as though the primitive ran on the sequence.
            or input_type != "text"
            or not isinstance(program, list) or len(program) != 1
            or not isinstance(program[0], Mapping)
            or set(program[0]) != {"op", "preceding_token", "target_token",
                "replacement"}
            or program[0].get("op") != checked_template["operation"]
            or program[0].get("target_token")
                != checked_template["fixed_fields"]["target_token"]
            or not isinstance(program[0].get("preceding_token"), str)
            or program[0]["preceding_token"] not in words
            or not isinstance(program[0].get("replacement"), str)
            or program[0]["replacement"] not in words):
        raise StitchProcedureTemplateError("stitch_template_instance_invalid")
    expected = _make_text_rewrite_instance(template=checked_template,
        task_digest=task_digest, release_digest=release_digest,
        preceding_token=program[0]["preceding_token"],
        replacement=program[0]["replacement"])
    if dict(instance) != expected:
        raise StitchProcedureTemplateError("stitch_template_instance_invalid")
    return expected


def summarize_text_rewrite_instance(*, instance: Mapping[str, Any],
        template: Mapping[str, Any],
        acquisition_release: Mapping[str, Any]) -> dict[str, Any]:
    """Return verified metadata safe for public summaries, never literals."""
    checked = verify_text_rewrite_instance(instance=instance, template=template,
        acquisition_release=acquisition_release)
    return {
        "schema_version": "sentientos.stitch_text_rewrite_instance_summary:v1",
        "template_digest": checked["template_digest"],
        "source_archive_digest": checked["source_archive_digest"],
        "abstraction_digest": checked["abstraction_digest"],
        "task_digest": checked["task_digest"],
        "acquisition_release_digest": checked["acquisition_release_digest"],
        "input_type": "text",
        "output_type": "text",
        "candidate_program_digest": checked["candidate_program_digest"],
        "target_qualification_status": "unqualified",
        "source_qualification_inherited": False,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
