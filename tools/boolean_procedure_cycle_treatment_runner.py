"""Dispatch one treatment-bound, answer-free candidate search proposal.

Persistent state, OS request handling, and scorer feedback are layered around
this deterministic proposal function. This module selects no treatment or
material on its own: every call requires a scorer-attested binding.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.boolean_procedure_cycle_library import (
    CycleLibraryCandidateError,
    verify_cycle_library_candidate_inventory,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_ARM_CONDITION_V3,
    TREATMENT_ARM_CONDITION_V4,
    TREATMENT_ARM_CONDITION_V5,
    TREATMENT_ARM_CONDITION_V6,
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    TREATMENT_BINDING_SCHEMA_V5,
    TREATMENT_BINDING_SCHEMA_V6,
    TREATMENT_BINDING_SCHEMA_V2,
    FAILURE_CONFLICT_TREATMENT_IDS,
    CycleTreatmentBindingError,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
    _validate_acquisition_release,
    as_program_response,
    propose_next_cycle_candidate,
)
from tools.stitch_procedure_template import (
    StitchProcedureTemplateError,
    propose_sequence_stitch_template_candidate,
    propose_text_stitch_template_candidate,
    verify_text_rewrite_template,
)
from tools.stitch_program_candidate_search import (
    StitchCandidateSearchError,
    propose_stitch_program_template_candidate,
    verify_stitch_program_template,
)

TREATMENT_ARM_CONDITION = {
    "primitive": "no-library-no-history",
    "retained_procedure": "library-no-history",
    "stitch_abstraction": "ordinary-exposure",
}
TREATMENT_ARM_CONDITION_ALL = {
    **TREATMENT_ARM_CONDITION, **TREATMENT_ARM_CONDITION_V2,
    **TREATMENT_ARM_CONDITION_V3, **TREATMENT_ARM_CONDITION_V4}
TREATMENT_ARM_CONDITION_ALL.update(TREATMENT_ARM_CONDITION_V5)
TREATMENT_ARM_CONDITION_ALL.update(TREATMENT_ARM_CONDITION_V6)
STITCH_SEARCH_MAX_CANDIDATE_EVALUATIONS = 100_000
_TREATMENT_SEARCH_FILES = (
    "tools/boolean_procedure_cycle_treatment_runner.py",
    "tools/boolean_procedure_cycle_treatment_lifecycle.py",
    "tools/run_boolean_procedure_cycle_treatment_runner.py",
    "tools/cognition_cycle_custodian_action.py",
    "tools/search_boolean_procedure_cycle_candidates.py",
    "tools/stitch_program_candidate_search.py",
    "tools/stitch_procedure_template.py",
    "tools/stitch_program_interchange.py",
    "tools/prepare_stitch_program_template_inventory.py",
    "tools/boolean_procedure_cycle_library.py",
    "tools/boolean_procedure_cycle_treatment_binding.py",
)


class CycleTreatmentRunnerError(ValueError):
    """A treatment runner proposal exceeded its signed scope."""


def current_treatment_search_implementation_digest() -> str:
    """Return a manifest digest for all code that can generate candidates."""
    repository_root = Path(__file__).resolve().parent.parent
    files = {}
    for relative in _TREATMENT_SEARCH_FILES:
        path = repository_root / relative
        if path.is_symlink() or not path.is_file():
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_implementation_unavailable")
        files[relative] = "sha256:" + hashlib.sha256(
            path.read_bytes()).hexdigest()
    manifest = json.dumps(files, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(manifest).hexdigest()


def propose_treatment_candidate(*, treatment_binding: Mapping[str, Any],
        treatment_attestation: Mapping[str, Any], public_key: bytes,
        scorer_software_digest: str, signing_key_id: str,
        acquisition_release: Mapping[str, Any],
        excluded_candidate_digests: Sequence[str] = (),
        library_inventory: Mapping[str, Any] | None = None,
        stitch_template: Mapping[str, Any] | None = None,
        max_candidate_evaluations: int,
        event_observer: Any = None) -> dict[str, Any]:
    """Propose one candidate under the exact attested treatment contract.

    The retained-procedure arm can see only a validated answer-free inventory;
    the Stitch arm can see only its bound template packet. All arms receive the
    same kind of acquisition release. Results remain unqualified.
    """
    try:
        binding = verify_cycle_treatment_binding(binding=treatment_binding)
    except CycleTreatmentBindingError as exc:
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_binding_invalid") from exc
    if not verify_cycle_treatment_attestation(
            binding=binding, scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, public_key=public_key,
            attestation=treatment_attestation):
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_attestation_invalid")
    if (type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= 5_000_000
            or binding["search_implementation_digest"]
            != current_treatment_search_implementation_digest()
            or max_candidate_evaluations
                != binding["max_candidate_evaluations"]):
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_implementation_or_budget_mismatch")
    try:
        task_digest, _, _, _, input_type = (
            _validate_acquisition_release(acquisition_release))
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_release_invalid") from exc
    if task_digest != binding["task_digest"]:
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_task_mismatch")
    if input_type not in {"text", "sequence_text"}:
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_input_type_invalid")
    treatment_id = binding["treatment_id"]
    arm_conditions = (
        TREATMENT_ARM_CONDITION_V6
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V6 else
        TREATMENT_ARM_CONDITION_V5
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V5 else
        TREATMENT_ARM_CONDITION_V4
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V4 else
        TREATMENT_ARM_CONDITION_V3
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V3 else
        TREATMENT_ARM_CONDITION_V2
        if binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V2 else
        TREATMENT_ARM_CONDITION)
    library_treatments = {"retained_procedure", "retained_static",
        "retained_cumulative"}
    primitive_treatments = {"primitive", "failure_conflict", "fail_fast",
        "shared_prefix", "failure_conflict_cached",
        "failure_conflict_uncached"}
    if (treatment_id not in arm_conditions
            or (treatment_id in primitive_treatments
                and (library_inventory is not None or stitch_template is not None))
            or (treatment_id in library_treatments
                and (library_inventory is None or stitch_template is not None))
            or (treatment_id == "stitch_abstraction"
                and (stitch_template is None or library_inventory is not None))):
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_material_scope_invalid")
    if treatment_id in primitive_treatments:
        if binding["authorized_material_digest"] is not None:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_material_digest_invalid")
        proposal = propose_next_cycle_candidate(
            acquisition_release=acquisition_release,
            excluded_candidate_digests=excluded_candidate_digests,
            strategy_order=DEFAULT_STRATEGY_ORDER,
            max_candidate_evaluations=max_candidate_evaluations,
            enable_failure_conflict_pruning=(
                treatment_id in FAILURE_CONFLICT_TREATMENT_IDS),
            enable_failure_conflict_noop_cache=(
                treatment_id != "failure_conflict_uncached"),
            enable_fail_fast_support_evaluation=(
                binding.get("support_evaluation_mode") == "fail_fast"),
            enable_shared_prefix_execution=(
                binding.get("prefix_execution_mode")
                    == "shared_exact_prefix"),
            event_observer=event_observer)
    elif treatment_id in library_treatments:
        if library_inventory is None:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_material_scope_invalid")
        try:
            inventory = verify_cycle_library_candidate_inventory(
                inventory=library_inventory,
                expected_archive_digest=binding["source_archive_digest"],
                input_type="text",
                output_type="boolean" if input_type == "text" else "text")
        except (CycleLibraryCandidateError, TypeError) as exc:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_library_invalid") from exc
        if inventory["inventory_digest"] != binding[
                "authorized_material_digest"]:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_material_digest_invalid")
        proposal = propose_next_cycle_candidate(
            acquisition_release=acquisition_release,
            excluded_candidate_digests=excluded_candidate_digests,
            strategy_order=DEFAULT_STRATEGY_ORDER,
            max_candidate_evaluations=max_candidate_evaluations,
            library_candidates=inventory["candidates"],
            event_observer=event_observer)
    else:
        if max_candidate_evaluations > STITCH_SEARCH_MAX_CANDIDATE_EVALUATIONS:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_stitch_budget_exceeded")
        if stitch_template is None:
            raise CycleTreatmentRunnerError(
                "cycle_treatment_runner_material_scope_invalid")
        template_schema = (stitch_template.get("schema_version")
            if isinstance(stitch_template, Mapping) else None)
        if template_schema == "sentientos.stitch_text_rewrite_template:v1":
            try:
                template = verify_text_rewrite_template(
                    template=stitch_template)
            except (StitchProcedureTemplateError, TypeError) as exc:
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_template_invalid") from exc
            if (template["source_archive_digest"]
                    != binding["source_archive_digest"]
                    or template["template_digest"]
                        != binding["authorized_material_digest"]
                    or template["source_use_count"] < 2):
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_material_digest_invalid")
            try:
                search = (propose_text_stitch_template_candidate
                    if input_type == "text" else
                    propose_sequence_stitch_template_candidate)
                proposal = search(template=template,
                    acquisition_release=acquisition_release,
                    excluded_candidate_digests=excluded_candidate_digests,
                    max_candidate_evaluations=max_candidate_evaluations)
            except StitchProcedureTemplateError as exc:
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_stitch_search_invalid") from exc
        else:
            try:
                template = verify_stitch_program_template(
                    template=stitch_template)
            except (StitchCandidateSearchError, TypeError) as exc:
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_template_invalid") from exc
            if (template["source_archive_digest"]
                    != binding["source_archive_digest"]
                    or template["template_digest"]
                        != binding["authorized_material_digest"]
                    or template["source_use_count"] < 2):
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_material_digest_invalid")
            try:
                proposal = propose_stitch_program_template_candidate(
                    template=template, acquisition_release=acquisition_release,
                    excluded_candidate_digests=excluded_candidate_digests,
                    max_candidate_evaluations=max_candidate_evaluations)
            except StitchCandidateSearchError as exc:
                raise CycleTreatmentRunnerError(
                    "cycle_treatment_runner_stitch_search_invalid") from exc
    if proposal.get("status") == "candidate_found":
        response = as_program_response(search_result=proposal)
    elif proposal.get("status") in {
            "search_exhausted", "search_budget_exceeded"}:
        response = {"schema_version":
                "sentientos.boolean_procedure_cycle_program_response:v1",
            "task_digest": task_digest, "status": "abstained",
            "candidate_program": None}
    else:
        raise CycleTreatmentRunnerError(
            "cycle_treatment_runner_search_status_invalid")
    result = {
        "treatment_id": treatment_id,
        "arm_condition": arm_conditions[treatment_id],
        "treatment_binding_digest": binding["binding_digest"],
        "task_digest": task_digest,
        "status": proposal["status"],
        "program_response": response,
        "proposal_digest": proposal["search_digest"],
        "candidate_program_digest": proposal.get(
            "candidate_program_digest"),
        "strategy_id": proposal.get("strategy_id"),
        "candidate_programs_enumerated": proposal[
            "candidate_programs_enumerated"],
        "candidate_evaluations": proposal["candidate_evaluations"],
        "candidate_example_evaluations": proposal[
            "candidate_example_evaluations"],
        "candidate_qualification_status": "unqualified",
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
        result["failure_conflict_work"] = {
            "enabled": True,
            "explanations_derived": proposal.get(
                "failure_conflict_explanations_derived", 0),
            "applicability_checks": proposal.get(
                "failure_conflict_applicability_checks", 0),
            "candidate_programs_pruned": proposal.get(
                "failure_conflict_candidate_programs_pruned", 0),
            "partial_operator_applications": proposal.get(
                "failure_conflict_partial_operator_applications", 0),
            "partial_operator_application_budget": proposal.get(
                "failure_conflict_partial_operator_application_budget", 0),
            "noop_cache_entries": proposal.get(
                "failure_conflict_noop_cache_entries", 0),
            "noop_cache_hits": proposal.get(
                "failure_conflict_noop_cache_hits", 0),
            "noop_cache_misses": proposal.get(
                "failure_conflict_noop_cache_misses", 0),
            "noop_cache_capacity_bypasses": proposal.get(
                "failure_conflict_noop_cache_capacity_bypasses", 0),
            "noop_cache_capacity": proposal.get(
                "failure_conflict_noop_cache_capacity", 0),
            "budget_exhausted": proposal.get(
                "failure_conflict_budget_exhausted", False)}
        if treatment_id in {"failure_conflict_cached",
                "failure_conflict_uncached"}:
            result["failure_conflict_work"]["noop_cache_enabled"] = proposal.get(
                "failure_conflict_noop_cache_enabled", True)
    if treatment_id == "shared_prefix":
        result["shared_prefix_work"] = {
            "enabled": True,
            "cache_capacity": proposal.get("prefix_cache_capacity", 0),
            "cache_entries": proposal.get("prefix_cache_entries", 0),
            "cache_hits": proposal.get("prefix_cache_hits", 0),
            "cache_misses": proposal.get("prefix_cache_misses", 0),
            "capacity_bypasses": proposal.get(
                "prefix_cache_capacity_bypasses", 0),
            "operator_applications": proposal.get(
                "prefix_operator_applications", 0),
            "operator_applications_avoided": proposal.get(
                "prefix_operator_applications_avoided", 0),
            "operator_applications_without_cache": proposal.get(
                "prefix_operator_applications_without_cache", 0)}
    return result
