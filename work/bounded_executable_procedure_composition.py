"""Bounded, non-authoritative composition search for executable procedures.

This workbench extension searches ordered pairs of selected procedures and
allows each source to contain an already qualified, bounded composition. It
does not qualify source evidence, select sources, read target keys, execute
target probes, persist memory, or grant authority. Callers must independently
verify source qualification and transfer scope before passing candidates
here. A support fit remains a hypothesis until a separate scorer verifies
disjoint qualification examples.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from work.executable_developmental_candidate import (
    REFERENCE_VERIFIER_ID,
    REFERENCE_VERIFIER_VERSION,
    evaluate,
    verify_record,
)


_LEGACY_SCHEMA = "sentientos.bounded_executable_procedure_composition:v1"
_V2_SCHEMA = "sentientos.bounded_executable_procedure_composition:v2"
SCHEMA = "sentientos.bounded_executable_procedure_composition:v3"
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_MAX_SOURCES = 10
_MAX_PROGRAMS = 128
_MAX_SUPPORT_EXAMPLES = 16
MAX_COMPOSE_DEPTH = 40
MAX_PROGRAM_NODES = 255
_MIN_QUALIFICATION_PROBES = 12
_MAX_QUALIFICATION_PROBES = 100_000


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _sealed_result(value: dict[str, Any]) -> dict[str, Any]:
    return {**value, "search_digest": _digest(value)}


def verify_composition_search_result(result: Mapping[str, Any]) -> dict[str, Any]:
    """Verify the answer-free search record's exact shape and digest."""
    common = {
        "schema_version", "status", "reference_interpreter_id",
        "reference_interpreter_version", "source_candidate_inventory_digests",
        "unique_primitive_source_digests", "source_candidate_count",
        "unique_primitive_count", "maximum_programs",
        "full_search_program_count", "lineage_program_count",
        "evaluated_program_count",
        "candidate_example_executions", "primitive_rule_executions",
        "support_fit_count",
        "support_fit_programs", "support_fit_lineage_programs",
        "qualification_required",
        "qualification_performed", "target_probes_executed",
        "answer_keys_accessed", "resident_writeback_performed",
        "source_qualification_reverified",
        "cross_context_transfer_reverified", "candidate_authority",
        "execution_authority", "authority", "support_input_digests",
        "search_digest",
    }
    v2_common = common - {"lineage_program_count",
        "support_fit_lineage_programs"}
    legacy_common = v2_common - {"primitive_rule_executions"}
    schema_version = result.get("schema_version") if isinstance(
        result, Mapping) else None
    expected = (legacy_common if schema_version == _LEGACY_SCHEMA else
        v2_common if schema_version == _V2_SCHEMA else common)
    if (not isinstance(result, Mapping) or set(result) != expected
            or result.get("schema_version") not in {
                SCHEMA, _V2_SCHEMA, _LEGACY_SCHEMA}
            or result.get("status") not in {
                "search_budget_exceeded", "no_support_fit",
                "unique_support_fit", "ambiguous_support_fit"}
            or result.get("qualification_required") is not True
            or result.get("qualification_performed") is not False
            or result.get("target_probes_executed") is not False
            or result.get("answer_keys_accessed") is not False
            or result.get("resident_writeback_performed") is not False
            or result.get("source_qualification_reverified") is not False
            or result.get("cross_context_transfer_reverified") is not False
            or result.get("candidate_authority") is not False
            or result.get("execution_authority") is not False
            or result.get("authority") is not False):
        raise ValueError("procedure_composition_search_record_invalid")
    for key in ("source_candidate_count", "unique_primitive_count",
            "maximum_programs", "full_search_program_count",
            "evaluated_program_count", "candidate_example_executions"):
        if type(result.get(key)) is not int or result[key] < 0:
            raise ValueError("procedure_composition_search_record_invalid")
    if (result.get("schema_version") in {SCHEMA, _V2_SCHEMA}
            and (type(result.get("primitive_rule_executions")) is not int
                or result["primitive_rule_executions"] < 0)):
        raise ValueError("procedure_composition_search_record_invalid")
    if (result.get("schema_version") == SCHEMA
            and (type(result.get("lineage_program_count")) is not int
                or result["lineage_program_count"] < 0)):
        raise ValueError("procedure_composition_search_record_invalid")
    semantic = {key: value for key, value in result.items()
        if key != "search_digest"}
    if result.get("search_digest") != _digest(semantic):
        raise ValueError("procedure_composition_search_digest_mismatch")
    if result.get("schema_version") == SCHEMA:
        fits = result.get("support_fit_programs")
        lineages = result.get("support_fit_lineage_programs")
        if (not isinstance(fits, list) or not isinstance(lineages, list)
                or (result["status"] == "search_budget_exceeded"
                    and (result.get("support_fit_count") is not None
                        or fits or lineages))
                or (result["status"] != "search_budget_exceeded"
                    and (type(result.get("support_fit_count")) is not int
                        or result["support_fit_count"] != len(fits)))):
            raise ValueError("procedure_composition_search_record_invalid")
        fit_by_semantics: dict[str, str] = {}
        for fit in fits:
            if (not isinstance(fit, Mapping)
                    or set(fit) != {"program", "program_digest",
                        "program_semantic_digest",
                        "support_prediction_digest"}):
                raise ValueError("procedure_composition_search_record_invalid")
            program = _validate_program(fit["program"])
            semantic_digest = _digest(_semantic_program(program))
            if (fit.get("program_digest") != _digest(program)
                    or fit.get("program_semantic_digest") != semantic_digest
                    or semantic_digest in fit_by_semantics):
                raise ValueError("procedure_composition_search_record_invalid")
            fit_by_semantics[semantic_digest] = fit[
                "support_prediction_digest"]
        lineage_digests: set[str] = set()
        for lineage in lineages:
            if (not isinstance(lineage, Mapping)
                    or set(lineage) != {"program", "program_digest",
                        "program_semantic_digest",
                        "support_prediction_digest"}):
                raise ValueError("procedure_composition_search_record_invalid")
            program = _validate_program(lineage["program"])
            semantic_digest = _digest(_semantic_program(program))
            if (lineage.get("program_digest") != _digest(program)
                    or lineage.get("program_digest") in lineage_digests
                    or lineage.get("program_semantic_digest") != semantic_digest
                    or semantic_digest not in fit_by_semantics
                    or lineage.get("support_prediction_digest")
                        != fit_by_semantics[semantic_digest]):
                raise ValueError("procedure_composition_search_record_invalid")
            lineage_digests.add(lineage["program_digest"])
        if (len(lineage_digests) != len(lineages)
                or len(fit_by_semantics) != len(fits)):
            raise ValueError("procedure_composition_search_record_invalid")
    return {"schema_version":
            "sentientos.bounded_executable_procedure_composition_verification:v2",
        "search_digest": result["search_digest"],
        "search_record_integrity_verified": True,
        "source_qualification_reverified": False,
        "cross_context_transfer_reverified": False,
        "authority": False}


def _affine_coefficients(program: Mapping[str, Any]
        ) -> tuple[int, int] | None:
    if program.get("node") == "primitive":
        rule = program.get("rule")
        if (isinstance(rule, Mapping)
                and rule.get("dsl") == "sentientos.integer_rule_dsl:v1"
                and rule.get("operator") == "integer_affine"
                and set(rule) == {"dsl", "operator", "multiplier", "offset"}
                and type(rule.get("multiplier")) is int
                and type(rule.get("offset")) is int):
            return rule["multiplier"], rule["offset"]
        return None
    if program.get("node") == "compose":
        inner = _affine_coefficients(program["inner"])
        outer = _affine_coefficients(program["outer"])
        if inner is not None and outer is not None:
            inner_multiplier, inner_offset = inner
            outer_multiplier, outer_offset = outer
            return (outer_multiplier * inner_multiplier,
                outer_multiplier * inner_offset + outer_offset)
    return None


def _semantic_program(program: Mapping[str, Any]) -> dict[str, Any]:
    """Canonicalize affine behavior while excluding evidence lineage IDs."""
    affine = _affine_coefficients(program)
    if affine is not None:
        return {"node": "integer_affine_semantics",
            "multiplier": affine[0], "offset": affine[1]}
    if program.get("node") == "primitive":
        return {"node": "primitive", "rule": dict(program["rule"])}
    return {"node": "compose",
        "inner": _semantic_program(program["inner"]),
        "outer": _semantic_program(program["outer"])}


def _primitive_rule_count(program: Mapping[str, Any]) -> int:
    if program["node"] == "primitive":
        return 1
    return (_primitive_rule_count(program["inner"])
        + _primitive_rule_count(program["outer"]))


def _program_source_digests(program: Mapping[str, Any]) -> list[str]:
    if program["node"] == "primitive":
        return [program["source_candidate_digest"]]
    return sorted(set(_program_source_digests(program["inner"])
        + _program_source_digests(program["outer"])))


def _primitive_leaf(candidate: Mapping[str, Any]) -> dict[str, Any]:
    verify_record(candidate)
    mechanism = candidate.get("mechanism")
    if not isinstance(mechanism, Mapping):
        raise ValueError("procedure_composition_primitive_invalid")
    return {
        "node": "primitive",
        "source_candidate_digest": candidate["candidate_digest"],
        "rule": dict(mechanism),
    }


def _validate_program(program: Mapping[str, Any], *,
        _compose_depth: int = 0,
        _node_count: list[int] | None = None) -> dict[str, Any]:
    if _node_count is None:
        _node_count = [0]
    _node_count[0] += 1
    if _node_count[0] > MAX_PROGRAM_NODES:
        raise ValueError("procedure_composition_node_budget_exceeded")
    if not isinstance(program, Mapping):
        raise ValueError("procedure_composition_program_invalid")
    if program.get("node") == "primitive":
        if set(program) != {"node", "source_candidate_digest", "rule"}:
            raise ValueError("procedure_composition_program_invalid")
        source_digest = program.get("source_candidate_digest")
        rule = program.get("rule")
        if (not isinstance(source_digest, str)
                or _SHA256.fullmatch(source_digest) is None
                or not isinstance(rule, Mapping)):
            raise ValueError("procedure_composition_program_invalid")
        checked_rule = dict(rule)
        evaluate(checked_rule, 0)
        return {"node": "primitive",
            "source_candidate_digest": source_digest,
            "rule": checked_rule}
    if program.get("node") == "compose":
        if _compose_depth >= MAX_COMPOSE_DEPTH:
            raise ValueError("procedure_composition_depth_exceeded")
        if set(program) != {"node", "inner", "outer"}:
            raise ValueError("procedure_composition_program_invalid")
        inner = _validate_program(program["inner"],
            _compose_depth=_compose_depth + 1, _node_count=_node_count)
        outer = _validate_program(program["outer"],
            _compose_depth=_compose_depth + 1, _node_count=_node_count)
        return {"node": "compose", "inner": inner, "outer": outer}
    raise ValueError("procedure_composition_node_unknown")


def evaluate_program(program: Mapping[str, Any], value: int) -> int:
    """Evaluate a bounded tree of primitive rules and ordered compositions."""
    if type(value) is not int:
        raise ValueError("procedure_composition_input_must_be_integer")
    checked = _validate_program(program)
    def evaluate_checked(node: Mapping[str, Any], current: int) -> int:
        if node["node"] == "primitive":
            return evaluate(node["rule"], current)
        inner_value = evaluate_checked(node["inner"], current)
        return evaluate_checked(node["outer"], inner_value)

    return evaluate_checked(checked, value)


def search_compositions(*, source_candidates: Sequence[Mapping[str, Any]],
        support_examples: Sequence[Mapping[str, Any]],
        maximum_programs: int = _MAX_PROGRAMS) -> dict[str, Any]:
    """Search single rules and ordered pairs using support examples only.

    ``source_candidates`` must already have been selected and their source and
    transfer qualification independently verified by the caller. This helper
    rechecks candidate shape and digests only. It fails closed when the full
    one- and two-leaf search exceeds the bound instead of selecting from a
    truncated search space.
    """
    if (not isinstance(source_candidates, Sequence)
            or isinstance(source_candidates, (str, bytes))
            or not source_candidates
            or len(source_candidates) > _MAX_SOURCES
            or any(not isinstance(candidate, Mapping)
                for candidate in source_candidates)
            or type(maximum_programs) is not int
            or not 1 <= maximum_programs <= _MAX_PROGRAMS
            or not isinstance(support_examples, Sequence)
            or isinstance(support_examples, (str, bytes))
            or not 1 <= len(support_examples) <= _MAX_SUPPORT_EXAMPLES):
        raise ValueError("procedure_composition_search_input_invalid")

    checked_support: list[dict[str, int]] = []
    support_inputs: set[int] = set()
    for row in support_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_input", "observed_answer"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row["probe_input"] in support_inputs):
            raise ValueError("procedure_composition_support_invalid")
        support_inputs.add(row["probe_input"])
        checked_support.append({"probe_input": row["probe_input"],
            "observed_answer": row["observed_answer"]})
    support_input_digests = [
        _digest({"probe_input": row["probe_input"]})
        for row in checked_support]

    raw_leaves = [_primitive_leaf(candidate) for candidate in source_candidates]
    candidate_digests = [leaf["source_candidate_digest"] for leaf in raw_leaves]
    if len(set(candidate_digests)) != len(candidate_digests):
        raise ValueError("procedure_composition_duplicate_source_candidate")
    raw_leaves.sort(key=lambda leaf: (
        _canonical(leaf["rule"]), leaf["source_candidate_digest"]))
    leaves_by_semantics: dict[bytes, list[dict[str, Any]]] = {}
    for leaf in raw_leaves:
        leaves_by_semantics.setdefault(_canonical(leaf["rule"]), []).append(leaf)
    leaves = [variants[0] for variants in leaves_by_semantics.values()]
    lineage_search_count = len(raw_leaves) + len(raw_leaves) ** 2
    semantic_program_keys = {
        _canonical(_semantic_program(leaf)) for leaf in leaves}
    for inner in leaves:
        for outer in leaves:
            semantic_program_keys.add(_canonical(_semantic_program({
                "node": "compose", "inner": inner, "outer": outer})))
    search_count = len(semantic_program_keys)
    if search_count > maximum_programs:
        return _sealed_result({
            "schema_version": SCHEMA,
            "status": "search_budget_exceeded",
            "reference_interpreter_id": REFERENCE_VERIFIER_ID,
            "reference_interpreter_version": REFERENCE_VERIFIER_VERSION,
            "source_candidate_inventory_digests": sorted(candidate_digests),
            "unique_primitive_source_digests": [
                leaf["source_candidate_digest"] for leaf in leaves],
            "source_candidate_count": len(source_candidates),
            "unique_primitive_count": len(leaves),
            "maximum_programs": maximum_programs,
            "full_search_program_count": search_count,
            "lineage_program_count": lineage_search_count,
            "evaluated_program_count": 0,
            "candidate_example_executions": 0,
            "primitive_rule_executions": 0,
            "support_fit_count": None,
            "support_fit_programs": [],
            "support_fit_lineage_programs": [],
            "support_input_digests": support_input_digests,
            "qualification_required": True,
            "qualification_performed": False,
            "target_probes_executed": False,
            "answer_keys_accessed": False,
            "resident_writeback_performed": False,
            "source_qualification_reverified": False,
            "cross_context_transfer_reverified": False,
            "candidate_authority": False,
            "execution_authority": False,
            "authority": False,
        })

    programs: dict[bytes, dict[bytes, dict[str, Any]]] = {}
    for variants in leaves_by_semantics.values():
        for leaf in variants:
            semantic_key = _canonical(_semantic_program(leaf))
            programs.setdefault(semantic_key, {})[_canonical(leaf)] = leaf
    for inner_variants in leaves_by_semantics.values():
        for outer_variants in leaves_by_semantics.values():
            representative = {"node": "compose",
                "inner": inner_variants[0], "outer": outer_variants[0]}
            semantic_key = _canonical(_semantic_program(representative))
            lineages = programs.setdefault(semantic_key, {})
            for inner in inner_variants:
                for outer in outer_variants:
                    program = {"node": "compose", "inner": inner,
                        "outer": outer}
                    lineages[_canonical(program)] = program

    fits: list[dict[str, Any]] = []
    primitive_rule_executions = 0
    for key in sorted(programs):
        lineage_variants = [programs[key][lineage_key]
            for lineage_key in sorted(programs[key])]
        program = lineage_variants[0]
        primitive_rule_executions += (
            _primitive_rule_count(program) * len(checked_support))
        predictions = [evaluate_program(program, row["probe_input"])
            for row in checked_support]
        if all(prediction == row["observed_answer"]
                for prediction, row in zip(predictions, checked_support)):
            fits.append({"program": program,
                "program_digest": _digest(program),
                "program_semantic_digest": _digest(
                    _semantic_program(program)),
                "support_prediction_digest": _digest(predictions)})

    fit_by_semantics = {fit["program_semantic_digest"]: fit
        for fit in fits}
    fit_lineages = []
    for semantic_key in sorted(programs):
        semantic_digest = _digest(json.loads(semantic_key.decode("utf-8")))
        fit = fit_by_semantics.get(semantic_digest)
        if fit is None:
            continue
        for lineage_key in sorted(programs[semantic_key]):
            lineage = programs[semantic_key][lineage_key]
            fit_lineages.append({"program": lineage,
                "program_digest": _digest(lineage),
                "program_semantic_digest": semantic_digest,
                "support_prediction_digest": fit[
                    "support_prediction_digest"]})

    fit_count = len(fits)
    return _sealed_result({
        "schema_version": SCHEMA,
        "status": ("no_support_fit" if fit_count == 0 else
            "unique_support_fit" if fit_count == 1 else
            "ambiguous_support_fit"),
        "reference_interpreter_id": REFERENCE_VERIFIER_ID,
        "reference_interpreter_version": REFERENCE_VERIFIER_VERSION,
        "source_candidate_inventory_digests": sorted(candidate_digests),
        "unique_primitive_source_digests": [
            leaf["source_candidate_digest"] for leaf in leaves],
        "source_candidate_count": len(source_candidates),
        "unique_primitive_count": len(leaves),
        "maximum_programs": maximum_programs,
        "full_search_program_count": search_count,
        "lineage_program_count": sum(len(variants)
            for variants in programs.values()),
        "evaluated_program_count": len(programs),
        "candidate_example_executions": len(programs) * len(checked_support),
        "primitive_rule_executions": primitive_rule_executions,
        "support_fit_count": fit_count,
        "support_fit_programs": fits,
        "support_fit_lineage_programs": fit_lineages,
        "support_input_digests": support_input_digests,
        "qualification_required": True,
        "qualification_performed": False,
        "target_probes_executed": False,
        "answer_keys_accessed": False,
        "resident_writeback_performed": False,
        "source_qualification_reverified": False,
        "cross_context_transfer_reverified": False,
        "candidate_authority": False,
        "execution_authority": False,
        "authority": False,
    })


def qualify_composition_search_result(*, search_result: Mapping[str, Any],
        target_task_digest: str, target_task_family_id: str,
        target_recurrence_context_id: str,
        target_recurrence_context_status: str,
        active_model_identity_digest: str,
        qualification_probe_inputs: Sequence[int],
        prior_exposed_probe_input_digests: Sequence[str],
        correct_count: int, wrong_count: int, abstained_count: int,
        qualification_evidence_ref: Mapping[str, Any],
        evidence_verifier: Any,
        source_selection_digest: str | None = None,
        selected_lineage_program_digest: str | None = None,
        candidate_selection_digest: str | None = None,
        event_observer: Any = None) -> dict[str, Any]:
    """Qualify one selected support-fit lineage against disjoint score evidence.

    The independent scorer must seal its receipt until invocation/run-receipt
    checks pass and expose only the count summary bound below. Qualification is
    exact for this task/context. Cross-context transfer and source-candidate
    qualification remain separate gates.
    """
    verify_composition_search_result(search_result)
    fits = search_result.get("support_fit_programs")
    expected_fit_fields = {"program", "program_digest",
        "program_semantic_digest", "support_prediction_digest"}
    if search_result.get("schema_version") != SCHEMA:
        expected_fit_fields.discard("program_semantic_digest")
    if (not isinstance(fits, list) or not fits
            or any(not isinstance(fit, Mapping)
                or set(fit) != expected_fit_fields for fit in fits)):
        raise ValueError("procedure_composition_support_fit_inventory_invalid")
    if selected_lineage_program_digest is None:
        if (search_result.get("status") != "unique_support_fit"
                or len(fits) != 1):
            raise ValueError("procedure_composition_not_uniquely_support_fitted")
        fit = fits[0]
        program = _validate_program(fit["program"])
    else:
        if (search_result.get("schema_version") != SCHEMA
                or not isinstance(selected_lineage_program_digest, str)
                or _SHA256.fullmatch(selected_lineage_program_digest) is None
                or not isinstance(candidate_selection_digest, str)
                or _SHA256.fullmatch(candidate_selection_digest) is None):
            raise ValueError("procedure_composition_history_selection_invalid")
        lineages = search_result.get("support_fit_lineage_programs")
        if not isinstance(lineages, list):
            raise ValueError("procedure_composition_search_record_invalid")
        selected = [row for row in lineages
            if row.get("program_digest") == selected_lineage_program_digest]
        if len(selected) != 1:
            raise ValueError("procedure_composition_selected_lineage_missing")
        selected = selected[0]
        fit = next((row for row in fits
            if row.get("program_semantic_digest")
                == selected.get("program_semantic_digest")), None)
        if fit is None:
            raise ValueError("procedure_composition_selected_fit_missing")
        program = _validate_program(selected["program"])
    program_digest = _digest(program)
    semantic_digest = _digest(_semantic_program(program))
    if ((selected_lineage_program_digest is None
            and fit.get("program_digest") != program_digest)
            or (selected_lineage_program_digest is not None
                and selected_lineage_program_digest != program_digest)
            or ("program_semantic_digest" in fit
                and fit["program_semantic_digest"] != semantic_digest)):
        raise ValueError("procedure_composition_program_digest_mismatch")
    if (not isinstance(target_task_digest, str)
            or _SHA256.fullmatch(target_task_digest) is None
            or not isinstance(target_task_family_id, str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}",
                target_task_family_id) is None
            or not isinstance(target_recurrence_context_id, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}",
                target_recurrence_context_id) is None
            or target_recurrence_context_status != "stable"
            or not isinstance(active_model_identity_digest, str)
            or _SHA256.fullmatch(active_model_identity_digest) is None
            or not isinstance(qualification_probe_inputs, Sequence)
            or isinstance(qualification_probe_inputs, (str, bytes))
            or not _MIN_QUALIFICATION_PROBES <= len(
                qualification_probe_inputs) <= _MAX_QUALIFICATION_PROBES
            or any(type(value) is not int for value in qualification_probe_inputs)
            or len(set(qualification_probe_inputs)) != len(
                qualification_probe_inputs)
            or not isinstance(prior_exposed_probe_input_digests, Sequence)
            or isinstance(prior_exposed_probe_input_digests, (str, bytes))
            or any(not isinstance(value, str)
                or _SHA256.fullmatch(value) is None
                for value in prior_exposed_probe_input_digests)
            or len(set(prior_exposed_probe_input_digests)) != len(
                prior_exposed_probe_input_digests)
            or type(correct_count) is not int
            or type(wrong_count) is not int
            or type(abstained_count) is not int
            or correct_count != len(qualification_probe_inputs)
            or wrong_count != 0 or abstained_count != 0
            or not isinstance(qualification_evidence_ref, Mapping)
            or set(qualification_evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or qualification_evidence_ref.get("evidence_type")
                != "independent_procedure_qualification"
            or not isinstance(qualification_evidence_ref.get("evidence_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                qualification_evidence_ref["evidence_id"]) is None
            or not isinstance(qualification_evidence_ref.get(
                "evidence_digest"), str)
            or _SHA256.fullmatch(qualification_evidence_ref[
                "evidence_digest"]) is None
            or (source_selection_digest is not None
                and (not isinstance(source_selection_digest, str)
                    or _SHA256.fullmatch(source_selection_digest) is None))
            or (selected_lineage_program_digest is None
                and candidate_selection_digest is not None)
            or (event_observer is not None and not callable(event_observer))
            or not callable(evidence_verifier)):
        raise ValueError("procedure_composition_qualification_input_invalid")

    qualification_input_digests = [
        _digest({"probe_input": value})
        for value in qualification_probe_inputs]
    prior_exposed_digests = set(prior_exposed_probe_input_digests)
    support_digests = set(search_result["support_input_digests"])
    if (not support_digests.issubset(prior_exposed_digests)
            or set(qualification_input_digests) & prior_exposed_digests):
        raise ValueError("procedure_composition_qualification_probe_overlap")
    qualification_commitment = _digest(qualification_input_digests)
    prior_inventory_digest = _digest(sorted(prior_exposed_digests))
    source_digests = _program_source_digests(program)
    bindings = {
        "search_digest": search_result["search_digest"],
        "program_digest": program_digest,
        "program_semantic_digest": semantic_digest,
        "source_candidate_digests": source_digests,
        "target_task_digest": target_task_digest,
        "target_task_family_id": target_task_family_id,
        "target_recurrence_context_id": target_recurrence_context_id,
        "target_recurrence_context_status": target_recurrence_context_status,
        "active_model_identity_digest": active_model_identity_digest,
        "qualification_input_commitment_digest": qualification_commitment,
        "qualification_probe_count": len(qualification_probe_inputs),
        "prior_probe_exposure_inventory_digest": prior_inventory_digest,
        "prior_probe_exposure_count": len(prior_exposed_digests),
        "qualification_inputs_disjoint_from_prior_exposure": True,
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "abstained_count": abstained_count,
        "independent_scorer_required": True,
        "run_receipts_verified_before_score_open": True,
    }
    if source_selection_digest is not None:
        bindings["source_selection_digest"] = source_selection_digest
    if candidate_selection_digest is not None:
        bindings["candidate_selection_digest"] = candidate_selection_digest
    proof = evidence_verifier(evidence_ref=dict(qualification_evidence_ref),
        expected_bindings=bindings)
    if (not isinstance(proof, Mapping)
            or set(proof) != {"evidence_id", "evidence_digest", "verified",
                "bindings"}
            or proof.get("evidence_id")
                != qualification_evidence_ref["evidence_id"]
            or proof.get("evidence_digest")
                != qualification_evidence_ref["evidence_digest"]
            or proof.get("verified") is not True
            or proof.get("bindings") != bindings):
        raise ValueError("procedure_composition_qualification_evidence_unverified")
    if event_observer is not None:
        event_observer("qualification", {
            "program_digest": program_digest,
            "target_task_digest": target_task_digest,
            "qualification_evidence_digest": qualification_evidence_ref[
                "evidence_digest"],
            "qualification_probe_count": len(qualification_probe_inputs),
        })

    semantic = {
        "schema_version": (
            "sentientos.qualified_executable_procedure:v4"
            if candidate_selection_digest is not None else
            "sentientos.qualified_executable_procedure:v3"
            if source_selection_digest is not None else
            "sentientos.qualified_executable_procedure:v2"),
        "status": "independently_qualified_for_exact_task_context",
        "program": program,
        "program_digest": program_digest,
        "program_semantic_digest": bindings["program_semantic_digest"],
        "search_digest": search_result["search_digest"],
        "source_candidate_digests": source_digests,
        "target_task_digest": target_task_digest,
        "target_task_family_id": target_task_family_id,
        "target_recurrence_context_id": target_recurrence_context_id,
        "target_recurrence_context_status": target_recurrence_context_status,
        "active_model_identity_digest": active_model_identity_digest,
        "qualification_evidence_ref": dict(qualification_evidence_ref),
        "qualification_input_commitment_digest": qualification_commitment,
        "prior_probe_exposure_inventory_digest": prior_inventory_digest,
        "prior_probe_exposure_count": len(prior_exposed_digests),
        "qualification_probe_count": len(qualification_probe_inputs),
        "correct_count": correct_count,
        "wrong_count": wrong_count,
        "abstained_count": abstained_count,
        "source_qualification_reverified": False,
        "cross_context_transfer_qualified": False,
        "resident_integration": False,
        "candidate_authority": False,
        "execution_authority": False,
        "authority": False,
    }
    if source_selection_digest is not None:
        semantic["source_selection_digest"] = source_selection_digest
    if candidate_selection_digest is not None:
        semantic["candidate_selection_digest"] = candidate_selection_digest
    qualified_digest = _digest(semantic)
    return {**semantic,
        "qualified_procedure_id": "devexp-qualified-procedure-"
            + qualified_digest[7:31],
        "qualified_procedure_digest": qualified_digest}


def verify_qualified_executable_procedure(record: Mapping[str, Any], *,
        evidence_verifier: Any) -> dict[str, Any]:
    """Recheck a qualified record and its independent score evidence.

    The verifier callback must validate the referenced receipt's custody and
    exact bindings without opening answer keys. This function checks record
    integrity and evidence binding only; it grants no transfer or execution
    authority.
    """
    expected_keys = {
        "schema_version", "status", "program", "program_digest",
        "program_semantic_digest", "search_digest",
        "source_candidate_digests", "target_task_digest",
        "target_task_family_id", "target_recurrence_context_id",
        "target_recurrence_context_status", "active_model_identity_digest",
        "qualification_evidence_ref", "qualification_input_commitment_digest",
        "prior_probe_exposure_inventory_digest", "prior_probe_exposure_count",
        "qualification_probe_count", "correct_count", "wrong_count",
        "abstained_count", "source_qualification_reverified",
        "cross_context_transfer_qualified", "resident_integration",
        "candidate_authority", "execution_authority", "authority",
        "qualified_procedure_id", "qualified_procedure_digest",
    }
    record_schema = (record.get("schema_version")
        if isinstance(record, Mapping) else None)
    if record_schema == "sentientos.qualified_executable_procedure:v3":
        expected_keys.add("source_selection_digest")
    elif record_schema == "sentientos.qualified_executable_procedure:v4":
        expected_keys.add("candidate_selection_digest")
        if "source_selection_digest" in record:
            expected_keys.add("source_selection_digest")
    if (not isinstance(record, Mapping) or set(record) != expected_keys
            or record_schema not in {
                "sentientos.qualified_executable_procedure:v2",
                "sentientos.qualified_executable_procedure:v3",
                "sentientos.qualified_executable_procedure:v4"}
            or record.get("status")
                != "independently_qualified_for_exact_task_context"
            or record.get("target_recurrence_context_status") != "stable"
            or any(record.get(key) is not False for key in (
                "source_qualification_reverified",
                "cross_context_transfer_qualified", "resident_integration",
                "candidate_authority", "execution_authority", "authority"))
            or type(record.get("prior_probe_exposure_count")) is not int
            or record["prior_probe_exposure_count"] < 1
            or type(record.get("qualification_probe_count")) is not int
            or not _MIN_QUALIFICATION_PROBES <= record[
                "qualification_probe_count"] <= _MAX_QUALIFICATION_PROBES
            or type(record.get("correct_count")) is not int
            or record["correct_count"] != record["qualification_probe_count"]
            or type(record.get("wrong_count")) is not int
            or record["wrong_count"] != 0
            or type(record.get("abstained_count")) is not int
            or record["abstained_count"] != 0
            or not callable(evidence_verifier)):
        raise ValueError("qualified_procedure_record_invalid")

    for key in ("program_digest", "program_semantic_digest", "search_digest",
            "target_task_digest", "active_model_identity_digest",
            "qualification_input_commitment_digest",
            "prior_probe_exposure_inventory_digest",
            "qualified_procedure_digest"):
        value = record.get(key)
        if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
            raise ValueError("qualified_procedure_record_invalid")
    if record_schema in {"sentientos.qualified_executable_procedure:v3",
            "sentientos.qualified_executable_procedure:v4"} and (
            "source_selection_digest" in record):
        value = record.get("source_selection_digest")
        if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
            raise ValueError("qualified_procedure_record_invalid")
    if record_schema == "sentientos.qualified_executable_procedure:v4":
        value = record.get("candidate_selection_digest")
        if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
            raise ValueError("qualified_procedure_record_invalid")
    family = record.get("target_task_family_id")
    context = record.get("target_recurrence_context_id")
    sources = record.get("source_candidate_digests")
    evidence_ref = record.get("qualification_evidence_ref")
    if (not isinstance(family, str)
            or re.fullmatch(r"[A-Za-z0-9_.:-]{1,256}", family) is None
            or not isinstance(context, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}", context) is None
            or not isinstance(sources, list) or not sources
            or any(not isinstance(value, str)
                or _SHA256.fullmatch(value) is None for value in sources)
            or len(set(sources)) != len(sources)
            or not isinstance(evidence_ref, Mapping)
            or set(evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or evidence_ref.get("evidence_type")
                != "independent_procedure_qualification"
            or not isinstance(evidence_ref.get("evidence_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                evidence_ref["evidence_id"]) is None
            or not isinstance(evidence_ref.get("evidence_digest"), str)
            or _SHA256.fullmatch(evidence_ref["evidence_digest"]) is None):
        raise ValueError("qualified_procedure_record_invalid")

    program_value = record.get("program")
    if not isinstance(program_value, Mapping):
        raise ValueError("qualified_procedure_record_invalid")
    program = _validate_program(program_value)
    program_digest = _digest(program)
    program_semantic_digest = _digest(_semantic_program(program))
    if (record.get("program_digest") != program_digest
            or record.get("program_semantic_digest")
                != program_semantic_digest):
        raise ValueError("qualified_procedure_program_digest_mismatch")
    semantic = {key: value for key, value in record.items()
        if key not in {"qualified_procedure_id", "qualified_procedure_digest"}}
    qualified_digest = _digest(semantic)
    if (record.get("qualified_procedure_digest") != qualified_digest
            or record.get("qualified_procedure_id")
                != "devexp-qualified-procedure-" + qualified_digest[7:31]):
        raise ValueError("qualified_procedure_record_digest_mismatch")

    bindings = {
        "search_digest": record["search_digest"],
        "program_digest": program_digest,
        "program_semantic_digest": program_semantic_digest,
        "source_candidate_digests": sources,
        "target_task_digest": record["target_task_digest"],
        "target_task_family_id": family,
        "target_recurrence_context_id": context,
        "target_recurrence_context_status": "stable",
        "active_model_identity_digest": record["active_model_identity_digest"],
        "qualification_input_commitment_digest": record[
            "qualification_input_commitment_digest"],
        "qualification_probe_count": record["qualification_probe_count"],
        "prior_probe_exposure_inventory_digest": record[
            "prior_probe_exposure_inventory_digest"],
        "prior_probe_exposure_count": record["prior_probe_exposure_count"],
        "qualification_inputs_disjoint_from_prior_exposure": True,
        "correct_count": record["correct_count"],
        "wrong_count": record["wrong_count"],
        "abstained_count": record["abstained_count"],
        "independent_scorer_required": True,
        "run_receipts_verified_before_score_open": True,
    }
    if record_schema in {"sentientos.qualified_executable_procedure:v3",
            "sentientos.qualified_executable_procedure:v4"} and (
            "source_selection_digest" in record):
        bindings["source_selection_digest"] = record[
            "source_selection_digest"]
    if record_schema == "sentientos.qualified_executable_procedure:v4":
        bindings["candidate_selection_digest"] = record[
            "candidate_selection_digest"]
    proof = evidence_verifier(evidence_ref=dict(evidence_ref),
        expected_bindings=bindings)
    if (not isinstance(proof, Mapping)
            or set(proof) != {"evidence_id", "evidence_digest", "verified",
                "bindings"}
            or proof.get("evidence_id") != evidence_ref["evidence_id"]
            or proof.get("evidence_digest") != evidence_ref["evidence_digest"]
            or proof.get("verified") is not True
            or proof.get("bindings") != bindings):
        raise ValueError("qualified_procedure_evidence_unverified")
    return {
        "schema_version":
            "sentientos.qualified_executable_procedure_verification:v1",
        "qualified_procedure_digest": qualified_digest,
        "record_integrity_verified": True,
        "independent_qualification_evidence_reverified": True,
        "source_selection_binding_reverified":
            "source_selection_digest" in record,
        "candidate_selection_binding_reverified": record_schema ==
            "sentientos.qualified_executable_procedure:v4",
        "source_qualification_reverified": False,
        "cross_context_transfer_qualified": False,
        "resident_integration": False,
        "authority": False,
    }
