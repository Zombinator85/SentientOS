"""Issue non-authoritative support-rule applicability certificates.

This research-only verifier admits the bounded integer DSL, revalidates every
source candidate against its source request, and re-induces the target rule
from public target support. It selects a guideline only when exactly one
source candidate has the same unique rule in the same task family. It never
opens target keys, runs a candidate, or grants resident authority.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
import re
from typing import Any

from work.executable_developmental_candidate import (
    AFFINE_FAMILY, MODULAR_FAMILY, _digest, induce, verify,
)
from work.experience_induction_guideline_selection import (
    candidate_bank_digest,
)

CERTIFICATE_SCHEMA = "sentientos.verified_guideline_applicability_certificate:v1"


def _guideline_body(row: Mapping[str, Any]) -> dict[str, Any]:
    required = {"guideline_id", "condition", "guideline",
        "invalidation_conditions", "guideline_digest",
        "candidate_record_digest"}
    if not isinstance(row, Mapping) or set(row) != required:
        raise ValueError("verified_guideline_record_shape_invalid")
    body = {key: row[key] for key in ("guideline_id", "condition",
        "guideline", "invalidation_conditions")}
    if row.get("guideline_digest") != _digest(body):
        raise ValueError("verified_guideline_digest_invalid")
    return body


def _rule_digest(rule: Mapping[str, Any]) -> str:
    return _digest(dict(rule))


def _expected_guideline(candidate: Mapping[str, Any]) -> dict[str, str]:
    """Render the only guideline wording admitted for each DSL rule."""
    rule = candidate.get("mechanism")
    family = candidate.get("activation", {}).get("task_family_id")
    if (not isinstance(rule, Mapping)
            or rule.get("dsl") != "sentientos.integer_rule_dsl:v1"):
        raise ValueError("verified_guideline_candidate_rule_invalid")
    if family == MODULAR_FAMILY and rule.get("operator") == "integer_modular_residue":
        modulus = rule.get("modulus")
        if type(modulus) is not int:
            raise ValueError("verified_guideline_candidate_modulus_invalid")
        return {
            "guideline_id": f"modular.residue.{modulus}",
            "condition": ("The current task is integer modular residue classification, "
                f"and every evaluator-correct support example agrees with modulus {modulus}."),
            "guideline": (f"For each probe x, answer x modulo {modulus}. Keep the answer "
                f"in the range 0 through {modulus-1} and verify that x minus the answer "
                f"is divisible by {modulus}."),
            "invalidation_conditions": (f"Do not apply if the task family differs or any "
                f"evaluator-correct support example conflicts with modulus {modulus}. "
                "Treat missing or ambiguous support as insufficient."),
        }
    if family == AFFINE_FAMILY and rule.get("operator") == "integer_affine":
        multiplier, offset = rule.get("multiplier"), rule.get("offset")
        if type(multiplier) is not int or type(offset) is not int:
            raise ValueError("verified_guideline_candidate_affine_parameters_invalid")
        return {
            "guideline_id": f"integer.affine.{multiplier}.{offset}",
            "condition": ("The current task is integer affine prediction, and every "
                f"evaluator-correct support example agrees with y = {multiplier}x + {offset}."),
            "guideline": (f"For each probe x, answer {multiplier} times x plus {offset}. "
                "Compute the product and offset exactly."),
            "invalidation_conditions": ("Do not apply if the task family differs or any "
                "evaluator-correct support example conflicts with this affine rule. "
                "Treat missing or ambiguous support as insufficient."),
        }
    raise ValueError("verified_guideline_rule_family_or_operator_mismatch")


def certify_applicability(*, target_request: Mapping[str, Any],
        source_bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Certify whether exactly one source-bound guideline matches target support.

    Each source binding has ``guideline``, ``candidate``, and
    ``source_request`` fields. Source candidates are reverified from their
    public source requests. Target rules are uniquely re-induced from public
    target support within the registered finite DSL. A match authorizes only
    selection of the bound guideline text for an experiment.
    """
    if not isinstance(target_request, Mapping) or not isinstance(
            source_bindings, Sequence) or isinstance(source_bindings, (str, bytes)):
        raise ValueError("verified_guideline_inputs_invalid")
    from work.executable_developmental_candidate import _validated_request

    target_descriptor, target_family, target_probes, target_support, target_request_digest = _validated_request(target_request)
    target_context_id = target_descriptor.get("recurrence_context_id")
    target_context_status = target_descriptor.get("recurrence_context_status")
    if (target_context_id is not None
            and (not isinstance(target_context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", target_context_id) is None
                or target_context_status not in {"stable", "changed"})):
        raise ValueError("verified_guideline_target_context_invalid")
    if target_context_id is None and target_context_status is not None:
        raise ValueError("verified_guideline_target_context_invalid")
    target_induction = induce(target_request)
    if target_induction.get("status") == "unique_bounded_candidate_induced":
        target_rule = target_induction["candidate"]["mechanism"]
        target_rule_digest = _rule_digest(target_rule)
        decision_basis = "unique_target_support_rule"
    else:
        target_rule = None
        target_rule_digest = None
        decision_basis = target_induction.get("status", "unknown_target_rule_status")

    verified_rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for binding in source_bindings:
        if (not isinstance(binding, Mapping)
                or set(binding) != {"guideline", "candidate", "source_request"}):
            raise ValueError("verified_guideline_source_binding_shape_invalid")
        guideline = binding["guideline"]
        body = _guideline_body(guideline)
        candidate = binding["candidate"]
        source_request = binding["source_request"]
        if not isinstance(candidate, Mapping) or not isinstance(source_request, Mapping):
            raise ValueError("verified_guideline_source_evidence_invalid")
        verification = verify(candidate, source_request)
        activation = candidate.get("activation", {})
        mechanism = candidate.get("mechanism", {})
        source_context_id = activation.get("recurrence_context_id")
        source_context_status = activation.get("recurrence_context_status")
        if (source_context_id is not None
                and (not isinstance(source_context_id, str)
                    or re.fullmatch(r"ctx_[0-9a-f]{64}",
                        source_context_id) is None
                    or source_context_status not in {"stable", "changed"})):
            raise ValueError("verified_guideline_source_context_invalid")
        if source_context_id is None and source_context_status is not None:
            raise ValueError("verified_guideline_source_context_invalid")
        if body != _expected_guideline(candidate):
            raise ValueError("verified_guideline_text_does_not_encode_candidate")
        identifier = body["guideline_id"]
        if identifier in seen_ids:
            raise ValueError("verified_guideline_id_duplicate")
        seen_ids.add(identifier)
        if (guideline.get("candidate_record_digest")
                != candidate.get("candidate_digest")
                or activation.get("task_family_id") not in {
                    AFFINE_FAMILY, MODULAR_FAMILY}):
            raise ValueError("verified_guideline_source_candidate_binding_invalid")
        same_stable_context = (
            source_context_id is None and target_context_id is None
            or source_context_id is not None and target_context_id is not None
                and source_context_id == target_context_id
                and source_context_status == target_context_status == "stable")
        verified_rows.append({
            "guideline": dict(guideline),
            "candidate_digest": candidate["candidate_digest"],
            "source_task_digest": activation["task_digest"],
            "source_task_family_id": activation["task_family_id"],
            "source_rule_digest": _rule_digest(mechanism),
            "source_verification_status": verification["status"],
            "same_family": activation["task_family_id"] == target_family,
            "same_rule": target_rule is not None and dict(mechanism) == dict(target_rule),
            "same_stable_context": same_stable_context,
        })
    if not verified_rows:
        raise ValueError("verified_guideline_bank_empty")
    bank = [row["guideline"] for row in verified_rows]
    bank_digest = candidate_bank_digest(bank)
    matches = [row for row in verified_rows
        if row["same_family"] and row["same_rule"]
            and row["same_stable_context"]]
    rule_matches = [row for row in verified_rows
        if row["same_family"] and row["same_rule"]]

    target_status = target_induction.get("status", "unknown_target_rule_status")
    if target_status == "ambiguous_within_declared_dsl":
        status, reason, selected = "withheld", "target_rule_ambiguous_within_bounded_dsl", []
    elif target_status == "no_rule_in_declared_dsl_fits_support":
        status, reason, selected = "withheld", "no_bounded_dsl_rule_fits_target_support", []
    elif target_rule is None:
        status, reason, selected = "withheld", "target_rule_not_uniquely_induced", []
    elif len(matches) == 1:
        status, reason, selected = "one_guideline_selected", "unique_same_family_support_rule_match", [matches[0]["guideline"]["guideline_id"]]
    elif len(matches) == 0:
        if (rule_matches and (target_context_status == "changed"
                or any(row.get("recurrence_context_status") == "changed"
                    for row in (binding.get("candidate", {}).get("activation", {})
                        for binding in source_bindings)))):
            reason = "changed_recurrence_context"
        else:
            reason = ("source_guideline_context_mismatch" if rule_matches
                else "no_source_guideline_matches_target_rule")
        status, selected = "withheld", []
    else:
        status, reason, selected = "withheld", "multiple_source_guidelines_match_target_rule", []

    support = target_request.get("target_support_examples")
    if not isinstance(support, list):
        raise ValueError("verified_guideline_target_support_invalid")
    body = {
        "schema_version": CERTIFICATE_SCHEMA,
        "status": status,
        "decision_reason": reason,
        "decision_basis": decision_basis,
        "target_induction_status": target_status,
        "target_support_count": len(target_support),
        "target_task_digest": target_descriptor["task_digest"],
        "target_task_family_id": target_family,
        "target_request_digest": target_request_digest,
        "target_support_digest": _digest(support),
        "target_probe_set_digest": _digest(sorted(target_probes)),
        "target_unique_rule_digest": target_rule_digest,
        "source_bank_digest": bank_digest,
        "source_candidate_evidence": [{
            "guideline_id": row["guideline"]["guideline_id"],
            "guideline_digest": row["guideline"]["guideline_digest"],
            "candidate_digest": row["candidate_digest"],
            "source_task_digest": row["source_task_digest"],
            "source_task_family_id": row["source_task_family_id"],
            "source_rule_digest": row["source_rule_digest"],
            "source_verification_status": row["source_verification_status"],
            "same_family_as_target": row["same_family"],
            "same_unique_rule_as_target": row["same_rule"],
            "same_stable_context_as_target": row["same_stable_context"],
        } for row in verified_rows],
        "selected_guideline_ids": selected,
        "answer_keys_read": False,
        "target_outcomes_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "certificate_digest": _digest(body)}


def verify_certificate(certificate: Mapping[str, Any], *,
        target_request: Mapping[str, Any],
        source_bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Recompute a certificate and reject any changed evidence or decision."""
    expected = certify_applicability(target_request=target_request,
        source_bindings=source_bindings)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("verified_guideline_certificate_binding_invalid")
    return {"status": "applicability_certificate_reverified",
        "certificate_digest": expected["certificate_digest"],
        "selected_guideline_ids": expected["selected_guideline_ids"],
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False}


HISTORY_CERTIFICATE_SCHEMA = (
    "sentientos.history_verified_applicability_certificate:v1")
HISTORY_CONTEXT_CERTIFICATE_SCHEMA = (
    "sentientos.history_verified_context_applicability_certificate:v1")


def certify_history_rule_applicability(*, target_request: Mapping[str, Any],
        target_cohort: Path, history_owner: Any,
        source_packet: Mapping[str, Any],
        source_rule_candidate: Mapping[str, Any],
        source_task_family_id: str,
        source_fact_id: str | None = None,
        source_cohort_plan_path: Path | None = None,
        source_roster_path: Path | None = None,
        source_key_path: Path | None = None) -> dict[str, Any]:
    """Match owner-verified history to a builder-verified affine target.

    This research-only path supports the generic bounded affine family and
    registered fixed-mapping source families. A generic-family candidate is
    selected only when separate synthetic target support uniquely matches it.
    It reads no target scoring key and creates no execution or resident
    authority.
    """
    import os
    import stat

    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from work.audit_affine_support_owner_receipts import (
        _read as _read_support_artifact, verify_cohort,
    )
    from work.executable_developmental_candidate import _compatible_rules
    from work.verified_history_support_evidence import (
        verify_context_bound_history_source_plans,
        verify_verified_history_rule,
    )

    if (not isinstance(target_request, Mapping)
            or not isinstance(target_cohort, Path)
            or not isinstance(source_packet, Mapping)
            or not isinstance(source_rule_candidate, Mapping)):
        raise ValueError("history_applicability_inputs_invalid")
    source_family = source_rule_candidate.get("source_task_family_id")
    if (not isinstance(source_family, str)
            or (source_family != AFFINE_FAMILY
                and source_family not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS)):
        raise ValueError("history_applicability_source_family_unregistered")
    if source_rule_candidate.get("status") != "unique_bounded_affine_rule_induced":
        raise ValueError("history_applicability_source_rule_not_unique")
    source_rule = source_rule_candidate.get("source_rule")
    if (not isinstance(source_rule, Mapping)
            or source_rule.get("dsl") != "sentientos.integer_rule_dsl:v1"
            or source_rule.get("operator") != "integer_affine"):
        raise ValueError("history_applicability_source_rule_invalid")
    fixed_source_mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS.get(source_family)
    if (fixed_source_mapping is not None
            and (source_rule.get("multiplier"), source_rule.get("offset"))
                != fixed_source_mapping):
        raise ValueError("history_applicability_source_rule_contract_mismatch")
    source_verification = verify_verified_history_rule(
        history_owner, candidate=source_rule_candidate, packet=source_packet,
        task_family_id=source_task_family_id, source_fact_id=source_fact_id)
    source_context_id = source_rule_candidate.get("recurrence_context_id")
    source_context_status = source_rule_candidate.get("recurrence_context_status")
    if (source_context_id is not None
            and (not isinstance(source_context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", source_context_id) is None
                or source_context_status not in {"stable", "changed"})):
        raise ValueError("history_applicability_source_context_invalid")
    if source_context_id is None and source_context_status is not None:
        raise ValueError("history_applicability_source_context_invalid")
    source_context_binding = None
    supplied_source_context_owner = (source_cohort_plan_path is not None
        or source_roster_path is not None or source_key_path is not None)
    if supplied_source_context_owner:
        if not all(isinstance(value, Path) for value in (
                source_cohort_plan_path, source_roster_path, source_key_path)):
            raise ValueError("history_applicability_source_context_owner_incomplete")
        source_context_binding = verify_context_bound_history_source_plans(
            owner=history_owner, candidate=source_rule_candidate,
            packet=source_packet, task_family_id=source_task_family_id,
            source_cohort_plan_path=source_cohort_plan_path,
            source_roster_path=source_roster_path,
            source_key_path=source_key_path, source_fact_id=source_fact_id)

    if os.name != "posix" or target_cohort.is_symlink():
        raise ValueError("history_applicability_target_cohort_invalid")
    cohort = target_cohort.resolve(strict=True)
    if (not cohort.is_dir()
            or cohort.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_applicability_target_cohort_invalid")
    target_audit = verify_cohort(cohort,
        verify_private_context_conditions=False)
    audit_body = {key: value for key, value in target_audit.items()
        if key != "audit_digest"}
    if (target_audit.get("schema_version")
            != "sentientos.affine_support_owner_audit:v1"
            or target_audit.get("status")
                != "all_support_owner_receipts_verified"
            or target_audit.get("audit_digest") != _digest(audit_body)
            or target_audit.get("probe_scoring_keys_opened") is not False
            or target_audit.get("heldout_probe_outputs_read") is not False
            or target_audit.get("support_oracle_read") is not False
            or target_audit.get("support_oracle_key_read") is not False
            or target_audit.get("support_owner_receipt_read") is not True
            or target_audit.get("model_inference_performed") is not False
            or target_audit.get(
                "private_context_rule_conditions_checked") is not False
            or target_audit.get("candidate_authority") is not False
            or target_audit.get("resident_integration") is not False):
        raise ValueError("history_applicability_target_owner_audit_invalid")
    descriptor = target_request.get("task_descriptor")
    task_digest = (descriptor.get("task_digest")
        if isinstance(descriptor, Mapping) else None)
    target_context_id = (descriptor.get("recurrence_context_id")
        if isinstance(descriptor, Mapping) else None)
    target_context_status = (descriptor.get("recurrence_context_status")
        if isinstance(descriptor, Mapping) else None)
    if (target_context_id is not None
            and (not isinstance(target_context_id, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", target_context_id) is None
                or target_context_status not in {"stable", "changed"})):
        raise ValueError("history_applicability_target_context_invalid")
    if target_context_id is None and target_context_status is not None:
        raise ValueError("history_applicability_target_context_invalid")
    if (not isinstance(descriptor, Mapping)
            or descriptor.get("task_family_id") != AFFINE_FAMILY
            or not isinstance(task_digest, str)
            or target_request.get("schema_version")
                != "sentientos.affine_verified_guideline_request:v1"
            or target_request.get("answer_keys_included") is not False
            or target_request.get("candidate_authority") is not False
            or target_request.get("model_inference_performed") is not False
            or target_request.get("resident_integration") is not False):
        raise ValueError("history_applicability_target_request_invalid")

    manifest, _manifest_file_digest = _read_support_artifact(
        cohort / "cohort-manifest.json")
    manifest_tasks = manifest.get("tasks")
    matches = ([row for row in manifest_tasks
        if isinstance(row, Mapping) and row.get("task_digest") == task_digest]
        if isinstance(manifest_tasks, list) else [])
    if len(matches) != 1:
        raise ValueError("history_applicability_target_task_not_unique")
    task_row = matches[0]
    if (task_row.get("role") not in {"positive_target", "negative_target"}
            or type(task_row.get("pair_index")) is not int
            or task_row.get("scale") not in {"low", "high"}):
        raise ValueError("history_applicability_target_role_invalid")
    task_root = cohort / "contexts" / f"context-pair-{task_row['pair_index']:02d}" / (
        f"magnitude-pair-{task_row['pair_index']:02d}-{task_row['scale']}")
    audited_request, _request_sha = _read_support_artifact(
        task_root / "target-request" / "target-request.json")
    if dict(audited_request) != dict(target_request):
        raise ValueError("history_applicability_target_request_mismatch")
    verified_tasks = target_audit.get("verified_tasks")
    verified = ([row for row in verified_tasks
        if isinstance(row, Mapping) and row.get("task_digest") == task_digest]
        if isinstance(verified_tasks, list) else [])
    support = target_request.get("target_support_examples")
    if (len(verified) != 1 or not isinstance(support, list)
            or verified[0].get("role") != task_row.get("role")
            or verified[0].get("support_digest") != _digest(support)
            or verified[0].get("support_labels_verified") is not True):
        raise ValueError("history_applicability_target_support_unverified")

    target_induction = (_compatible_rules(AFFINE_FAMILY, support)
        if support else [])
    distinct_positive_inputs = {row.get("probe_input") for row in support
        if isinstance(row, Mapping) and row.get("evaluator_correct") is True}
    source_examples = source_packet.get("examples")
    if (not isinstance(source_examples, list)
            or any(not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                for row in source_examples)):
        raise ValueError("history_applicability_source_examples_invalid")
    source_packets = (source_packet.get("source_packets")
        if source_packet.get("schema_version") ==
            "sentientos.verified_history_support_evidence_bundle:v1"
        else [source_packet])
    if (not isinstance(source_packets, list) or not source_packets
            or any(not isinstance(row, Mapping)
                or row.get("task_family_id") != source_family
                for row in source_packets)):
        raise ValueError("history_applicability_source_packet_roster_invalid")
    source_record_digests = sorted({row.get("source_record_digest")
        for row in source_packets})
    source_run_digests = sorted({row.get("source_run_digest")
        for row in source_packets})
    source_task_digests = sorted({row.get("source_task_digest")
        for row in source_packets})
    source_score_digests = sorted({row.get("source_score_digest")
        for row in source_packets})
    source_support_inputs = {row["probe_input"] for row in source_examples}
    target_support_inputs = {row["probe_input"] for row in support
        if isinstance(row, Mapping) and type(row.get("probe_input")) is int}
    source_target_support_overlap_count = len(
        source_support_inputs.intersection(target_support_inputs))
    source_target_task_digest_distinct = (
        task_digest not in source_task_digests)
    context_bound = source_context_id is not None or target_context_id is not None
    target_owner_context_id = verified[0].get("recurrence_context_id")
    target_owner_context_status = verified[0].get(
        "recurrence_context_status")
    target_context_binding_receipt = verified[0].get(
        "context_roster_binding_receipt_digest")
    target_context_owner_verified = (
        verified[0].get("context_roster_binding_verified") is True
        and isinstance(target_context_binding_receipt, str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}",
            target_context_binding_receipt) is not None
        and target_owner_context_id == target_context_id
        and target_owner_context_status == target_context_status)
    context_matches_stably = (source_context_id is not None
        and target_context_id is not None
        and source_context_id == target_context_id
        and target_context_owner_verified
        and source_context_status == target_context_status == "stable")
    shared_context_roster_verified = (
        isinstance(source_context_binding, Mapping)
        and source_context_binding.get(
            "source_task_rule_matches_private_plans") is True
        and isinstance(source_context_binding.get("source_roster_digest"), str)
        and target_audit.get("context_roster_binding_verified") is True
        and target_audit.get("context_roster_digest")
            == source_context_binding.get("source_roster_digest")
        and verified[0].get("context_roster_digest")
            == source_context_binding.get("source_roster_digest"))
    context_matches_with_shared_roster = (
        context_matches_stably and shared_context_roster_verified)
    if (context_bound and not context_matches_stably):
        target_rule = (target_induction[0]
            if len(target_induction) == 1 else None)
        if not target_context_owner_verified:
            status = "withheld_target_context_not_owner_attested"
        elif (source_context_status == "changed"
                or target_context_status == "changed"):
            status = "withheld_changed_recurrence_context"
        else:
            status = "withheld_recurrence_context_mismatch"
    elif (not support and context_matches_with_shared_roster):
        target_rule = source_rule
        status = "one_history_rule_selected_from_shared_stable_context"
    elif (len(support) < 3 or len(distinct_positive_inputs) < 3
            or len(target_induction) != 1):
        target_rule = None
        status = ("withheld_support_free_context_roster_not_owner_bound"
            if not support and context_matches_stably else
            "withheld_target_support_not_unique")
    elif not source_target_task_digest_distinct:
        target_rule = target_induction[0]
        status = "withheld_source_target_task_reuse"
    elif source_target_support_overlap_count:
        target_rule = target_induction[0]
        status = "withheld_source_target_support_overlap"
    else:
        target_rule = target_induction[0]
        status = ("one_history_rule_selected" if dict(target_rule) == dict(source_rule)
            else "withheld_source_target_rule_mismatch")
    selected = status in {
        "one_history_rule_selected",
        "one_history_rule_selected_from_shared_stable_context"}
    target_request_digest = _digest({key: value for key, value
        in target_request.items() if key != "request_digest"})
    body = {
        "schema_version": (HISTORY_CONTEXT_CERTIFICATE_SCHEMA
            if context_bound else HISTORY_CERTIFICATE_SCHEMA),
        "status": status,
        "selected": selected,
        "decision_basis": (
            "reverified_history_and_shared_stable_context_owner_bindings"
            if status == "one_history_rule_selected_from_shared_stable_context"
            else "reverified_history_score_and_synthetic_builder_support"),
        "source_candidate_digest": source_rule_candidate.get("candidate_digest"),
        "source_evidence_digest": source_packet.get("evidence_digest"),
        "source_record_digest_set_digest": _digest(source_record_digests),
        "source_run_digest_set_digest": _digest(source_run_digests),
        "source_task_digest_set_digest": _digest(source_task_digests),
        "source_score_digest_set_digest": _digest(source_score_digests),
        "source_task_family_id": source_family,
        "source_rule_digest": _rule_digest(source_rule),
        "source_owner_reverification_status": source_verification["status"],
        "target_cohort_manifest_digest": target_audit.get(
            "cohort_manifest_digest"),
        "target_support_owner_audit_digest": target_audit.get("audit_digest"),
        "target_support_owner_receipt_digest": verified[0].get(
            "support_owner_receipt_digest"),
        "source_context_binding_receipt_digest": (
            source_context_binding.get("receipt_digest")
            if isinstance(source_context_binding, Mapping) else None),
        "source_context_cohort_plan_digest": (
            source_context_binding.get("source_cohort_plan_digest")
            if isinstance(source_context_binding, Mapping) else None),
        "source_context_roster_digest": (
            source_context_binding.get("source_roster_digest")
            if isinstance(source_context_binding, Mapping) else None),
        "target_context_roster_binding_verified": (
            shared_context_roster_verified),
        "target_support_digest": _digest(support),
        "target_support_count": len(support),
        "target_task_digest": task_digest,
        "target_task_family_id": AFFINE_FAMILY,
        "target_request_digest": target_request_digest,
        "target_rule_digest": (_rule_digest(target_rule)
            if isinstance(target_rule, Mapping) else None),
        "positive_support_distinct_input_count": len(distinct_positive_inputs),
        "source_target_task_digest_distinct": source_target_task_digest_distinct,
        "source_target_support_overlap_count": source_target_support_overlap_count,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    if context_bound:
        body.update({
            "source_recurrence_context_id": source_context_id,
            "source_recurrence_context_status": source_context_status,
            "target_recurrence_context_id": target_context_id,
            "target_recurrence_context_status": target_context_status,
            "target_context_owner_verified": target_context_owner_verified,
            "target_context_binding_receipt_digest": (
                target_context_binding_receipt
                if target_context_owner_verified else None),
            "recurrence_context_match": context_matches_stably,
        })
    return {**body, "certificate_digest": _digest(body)}


def verify_history_rule_applicability_certificate(certificate: Mapping[str, Any],
        **inputs: Any) -> dict[str, Any]:
    """Re-resolve history and target support before consuming the certificate."""
    expected = certify_history_rule_applicability(**inputs)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("history_applicability_certificate_binding_invalid")
    return {
        "status": "history_applicability_certificate_reverified",
        "certificate_digest": expected["certificate_digest"],
        "selected": expected["selected"],
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


def execute_history_rule_applicability_cpu_pair(*,
        certificate: Mapping[str, Any], target_request: Mapping[str, Any],
        target_cohort: Path, history_owner: Any,
        source_packet: Mapping[str, Any],
        source_rule_candidate: Mapping[str, Any],
        source_task_family_id: str, source_fact_id: str | None = None,
        source_cohort_plan_path: Path | None = None,
        source_roster_path: Path | None = None,
        source_key_path: Path | None = None) -> dict[str, Any]:
    """Freeze current-only and certified-history outputs with the bounded DSL.

    This CPU research adapter closes the gap between independently stored
    source and target cohorts. It consumes no target key or held-out output,
    and creates no resident or execution authority.
    """
    from work.executable_developmental_candidate import (
        AFFINE_FAMILY, _compatible_rules, evaluate,
    )

    inputs = {
        "target_request": target_request,
        "target_cohort": target_cohort,
        "history_owner": history_owner,
        "source_packet": source_packet,
        "source_rule_candidate": source_rule_candidate,
        "source_task_family_id": source_task_family_id,
        "source_fact_id": source_fact_id,
        "source_cohort_plan_path": source_cohort_plan_path,
        "source_roster_path": source_roster_path,
        "source_key_path": source_key_path,
    }
    checked = verify_history_rule_applicability_certificate(
        certificate, **inputs)
    descriptor = target_request.get("task_descriptor")
    probes = (descriptor.get("probe_inputs")
        if isinstance(descriptor, Mapping) else None)
    if (not isinstance(probes, list) or not probes
            or any(type(probe) is not int for probe in probes)
            or certificate.get("target_request_digest") != _digest({
                key: value for key, value in target_request.items()
                if key != "request_digest"})
            or certificate.get("target_task_digest")
                != descriptor.get("task_digest")):
        raise ValueError("history_applicability_cpu_target_binding_invalid")
    support = target_request.get("target_support_examples")
    if not isinstance(support, list):
        raise ValueError("history_applicability_cpu_target_support_invalid")
    support_by_input: dict[int, int] = {}
    support_conflict = False
    for row in support:
        if (not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int):
            raise ValueError("history_applicability_cpu_target_support_invalid")
        x, y = row["probe_input"], row["observed_answer"]
        if x in support_by_input and support_by_input[x] != y:
            support_conflict = True
        else:
            support_by_input[x] = y
    support_rows = [{"probe_input": x, "observed_answer": y}
        for x, y in support_by_input.items()]
    current_rules = ([] if support_conflict or len(support_by_input) < 2
        else _compatible_rules(AFFINE_FAMILY, support_rows))
    current_rule = current_rules[0] if len(current_rules) == 1 else None
    current_support_status = (
        "conflicting_current_support" if support_conflict else
        "insufficient_distinct_current_support" if len(support_by_input) < 2 else
        "unique_bounded_affine_rule_from_current_support"
            if current_rule is not None else
        "no_bounded_affine_rule_fits_current_support"
            if not current_rules else "ambiguous_current_support")
    current_only = ([evaluate(current_rule, probe) for probe in probes]
        if current_rule is not None else [None] * len(probes))
    if checked["selected"]:
        rule = source_rule_candidate.get("source_rule")
        if (not isinstance(rule, Mapping)
                or certificate.get("source_rule_digest") != _rule_digest(rule)
                or certificate.get("target_rule_digest") != _rule_digest(rule)):
            raise ValueError("history_applicability_cpu_selected_rule_invalid")
        history_enabled = [evaluate(rule, probe) for probe in probes]
        policy = "owner_certified_history_exact_execution"
    else:
        history_enabled = list(current_only)
        policy = ("owner_certified_history_withheld_current_support_used"
            if current_rule is not None else
            "owner_certified_history_withheld_current_support_abstained")
    body = {
        "schema_version": "sentientos.history_rule_cpu_answer_pair:v1",
        "status": "history_rule_cpu_answer_pair_frozen",
        "target_task_digest": descriptor["task_digest"],
        "target_request_digest": certificate["target_request_digest"],
        "applicability_certificate_digest": checked["certificate_digest"],
        "source_candidate_digest": certificate["source_candidate_digest"],
        "policy": policy,
        "applicability_status": certificate.get("status"),
        "applicability_selected": checked["selected"],
        "target_context_owner_verified": certificate.get(
            "target_context_owner_verified"),
        "probe_count": len(probes),
        "current_support_distinct_input_count": len(support_by_input),
        "current_support_conflict": support_conflict,
        "current_support_status": current_support_status,
        "current_support_rule_digest": (_rule_digest(current_rule)
            if current_rule is not None else None),
        "current_only_answers": current_only,
        "history_enabled_answers": history_enabled,
        "current_only_answer_digest": _digest(current_only),
        "history_enabled_answer_digest": _digest(history_enabled),
        "applicability_reverified": True,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "pair_digest": _digest(body)}


def execute_history_rule_bank_applicability_cpu_pair(*,
        certificate: Mapping[str, Any] | None, target_request: Mapping[str, Any],
        target_cohort: Path, history_owner: Any | None = None,
        source_bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Freeze same-information outputs using the owner-verified rule bank."""
    from work.executable_developmental_candidate import (
        AFFINE_FAMILY, _compatible_rules, evaluate,
    )

    expected, checked = _certify_history_rule_bank_applicability(
        target_request=target_request, target_cohort=target_cohort,
        history_owner=history_owner, source_bindings=source_bindings)
    if (certificate is not None
            and (not isinstance(certificate, Mapping)
                or dict(certificate) != expected)):
        raise ValueError("history_rule_bank_certificate_binding_invalid")
    descriptor = target_request.get("task_descriptor")
    probes = (descriptor.get("probe_inputs")
        if isinstance(descriptor, Mapping) else None)
    request_digest = _digest({key: value for key, value in target_request.items()
        if key != "request_digest"})
    if (not isinstance(probes, list) or not probes
            or any(type(probe) is not int for probe in probes)
            or expected.get("target_task_digest")
                != descriptor.get("task_digest")
            or any(child.get("target_request_digest") != request_digest
                for _binding, child in checked)):
        raise ValueError("history_rule_bank_cpu_target_binding_invalid")
    support = target_request.get("target_support_examples")
    if not isinstance(support, list):
        raise ValueError("history_rule_bank_cpu_target_support_invalid")
    support_by_input: dict[int, int] = {}
    support_conflict = False
    for row in support:
        if (not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int):
            raise ValueError("history_rule_bank_cpu_target_support_invalid")
        x, y = row["probe_input"], row["observed_answer"]
        if x in support_by_input and support_by_input[x] != y:
            support_conflict = True
        else:
            support_by_input[x] = y
    support_rows = [{"probe_input": x, "observed_answer": y}
        for x, y in support_by_input.items()]
    current_rules = ([] if support_conflict or len(support_by_input) < 2
        else _compatible_rules(AFFINE_FAMILY, support_rows))
    current_rule = current_rules[0] if len(current_rules) == 1 else None
    current_only = ([evaluate(current_rule, probe) for probe in probes]
        if current_rule is not None else [None] * len(probes))
    if expected["selected"]:
        selected = [(binding, child) for binding, child in checked
            if child.get("source_candidate_digest")
                == expected["selected_candidate_digest"]]
        if len(selected) != 1:
            raise ValueError("history_rule_bank_cpu_selected_candidate_invalid")
        binding, child = selected[0]
        candidate = binding.get("source_rule_candidate")
        rule = candidate.get("source_rule") if isinstance(candidate, Mapping) else None
        if (not isinstance(rule, Mapping)
                or child.get("selected") is not True
                or _rule_digest(rule) != expected.get("selected_rule_digest")
                or _rule_digest(rule) != child.get("source_rule_digest")):
            raise ValueError("history_rule_bank_cpu_selected_rule_invalid")
        history_enabled = [evaluate(rule, probe) for probe in probes]
        policy = "owner_certified_history_bank_exact_execution"
    else:
        history_enabled = list(current_only)
        policy = ("history_bank_ambiguous_current_support_used"
            if expected.get("status") == "withheld_ambiguous_history_rule_bank"
            and current_rule is not None else
            "history_bank_ambiguous_current_support_abstained"
            if expected.get("status") == "withheld_ambiguous_history_rule_bank"
            else "history_bank_withheld_current_support_used"
            if current_rule is not None else
            "history_bank_withheld_current_support_abstained")
    support_status = (
        "conflicting_current_support" if support_conflict else
        "insufficient_distinct_current_support" if len(support_by_input) < 2 else
        "unique_bounded_affine_rule_from_current_support"
            if current_rule is not None else
        "no_bounded_affine_rule_fits_current_support"
            if not current_rules else "ambiguous_current_support")
    body = {
        "schema_version": "sentientos.history_rule_bank_cpu_answer_pair:v1",
        "status": "history_rule_bank_cpu_answer_pair_frozen",
        "target_task_digest": descriptor["task_digest"],
        "target_request_digest": request_digest,
        "applicability_certificate_digest": expected["certificate_digest"],
        "selected_candidate_digest": expected["selected_candidate_digest"],
        "selected_rule_digest": expected["selected_rule_digest"],
        "applicability_status": expected["status"],
        "applicability_selected": expected["selected"],
        "source_candidate_count": expected["source_candidate_count"],
        "candidate_applicability_outcomes": [{
            "source_candidate_digest": child.get(
                "source_candidate_digest"),
            "source_rule_digest": child.get("source_rule_digest"),
            "status": child.get("status"),
            "selected": child.get("selected"),
            "target_context_owner_verified": child.get(
                "target_context_owner_verified"),
        } for _binding, child in checked],
        "policy": policy,
        "probe_count": len(probes),
        "current_support_distinct_input_count": len(support_by_input),
        "current_support_conflict": support_conflict,
        "current_support_status": support_status,
        "current_only_answers": current_only,
        "history_enabled_answers": history_enabled,
        "current_only_answer_digest": _digest(current_only),
        "history_enabled_answer_digest": _digest(history_enabled),
        "applicability_reverified": True,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "pair_digest": _digest(body)}


def project_history_rule_to_guideline(*, certificate: Mapping[str, Any],
        target_request: Mapping[str, Any], target_cohort: Path,
        history_owner: Any, source_packet: Mapping[str, Any],
        source_rule_candidate: Mapping[str, Any],
        source_task_family_id: str,
        source_fact_id: str | None = None,
        source_cohort_plan_path: Path | None = None,
        source_roster_path: Path | None = None,
        source_key_path: Path | None = None) -> dict[str, Any]:
    """Project an owner-reverified decision into non-authoritative prompt text.

    This is a research adapter only. It emits no answer values and grants no
    execution or resident-integration authority. A withheld certificate yields
    no guideline, and every call reloads both evidence owners.
    """
    inputs = {
        "target_request": target_request,
        "target_cohort": target_cohort,
        "history_owner": history_owner,
        "source_packet": source_packet,
        "source_rule_candidate": source_rule_candidate,
        "source_task_family_id": source_task_family_id,
        "source_fact_id": source_fact_id,
        "source_cohort_plan_path": source_cohort_plan_path,
        "source_roster_path": source_roster_path,
        "source_key_path": source_key_path,
    }
    checked = verify_history_rule_applicability_certificate(
        certificate, **inputs)
    guideline = None
    if checked["selected"]:
        rule = source_rule_candidate.get("source_rule")
        multiplier = rule.get("multiplier") if isinstance(rule, Mapping) else None
        offset = rule.get("offset") if isinstance(rule, Mapping) else None
        if type(multiplier) is not int or type(offset) is not int:
            raise ValueError("history_prompt_projection_affine_rule_invalid")
        task_digest = certificate.get("target_task_digest")
        shared_context_selection = (
            certificate.get("status")
            == "one_history_rule_selected_from_shared_stable_context")
        body = {
            "guideline_id": "history:" + certificate["certificate_digest"][-16:],
            "condition": (
                "Use this experience only for target task " + task_digest
                + ("; the history owner verified the source rule, and the "
                    "source and target owners verified the same stable context "
                    "against the same private roster."
                    if shared_context_selection else
                    "; the history owner verified the source rule and the "
                    "target support owner independently verified matching support.")),
            "guideline": (
                f"For each probe input x, answer {multiplier} times x plus "
                f"{offset}. " + ("Use only within the owner-verified stable "
                    "recurrence context." if shared_context_selection else
                    "Check each proposed answer against the target support "
                    "examples before returning it.")),
            "invalidation_conditions": (
                "Do not use this experience for another task digest or task "
                "family, when either owner verification fails, when target "
                + ("context bindings or private roster bindings differ."
                    if shared_context_selection else
                    "support is ambiguous or conflicts with the rule, or when "
                    "source and target support inputs overlap.")),
        }
        if certificate.get("recurrence_context_match") is True:
            context_id = certificate.get("target_recurrence_context_id")
            body["condition"] += (
                f" The recurring context {context_id} is owner-bound and stable.")
            body["invalidation_conditions"] += (
                f" Do not apply outside recurring context {context_id} or "
                "when that context is marked changed.")
        guideline = {
            **body,
            "guideline_digest": _digest(body),
            "candidate_record_digest": source_rule_candidate.get(
                "candidate_digest"),
        }
        _guideline_body(guideline)
    body = {
        "schema_version": "sentientos.history_rule_prompt_projection:v1",
        "status": ("history_rule_guideline_projected" if guideline is not None
            else "history_rule_guideline_withheld"),
        "certificate_digest": certificate.get("certificate_digest"),
        "source_candidate_digest": source_rule_candidate.get(
            "candidate_digest"),
        "target_task_digest": certificate.get("target_task_digest"),
        "guideline": guideline,
        "owner_reverification_status": checked["status"],
        "model_inference_performed": False,
        "answer_keys_read": False,
        "target_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "projection_digest": _digest(body)}


def verify_history_rule_guideline_projection(projection: Mapping[str, Any],
        **inputs: Any) -> dict[str, Any]:
    """Re-resolve owners and require byte-equivalent guideline projection."""
    expected = project_history_rule_to_guideline(**inputs)
    if not isinstance(projection, Mapping) or dict(projection) != expected:
        raise ValueError("history_rule_prompt_projection_binding_invalid")
    return {
        "status": "history_rule_prompt_projection_reverified",
        "projection_digest": expected["projection_digest"],
        "guideline_projected": expected["guideline"] is not None,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


HISTORY_RULE_BANK_CERTIFICATE_SCHEMA = (
    "sentientos.history_verified_rule_bank_applicability_certificate:v2")


def _certify_history_rule_bank_applicability(*, target_request: Mapping[str, Any],
        target_cohort: Path, history_owner: Any | None,
        source_bindings: Sequence[Mapping[str, Any]]) -> tuple[
            dict[str, Any], list[tuple[Mapping[str, Any], dict[str, Any]]]]:
    """Reverify a bounded history candidate bank and bind its unique match."""
    if (not isinstance(source_bindings, Sequence)
            or isinstance(source_bindings, (str, bytes))
            or not 1 <= len(source_bindings) <= 32):
        raise ValueError("history_rule_bank_bindings_invalid")
    normalized: list[tuple[str, Mapping[str, Any]]] = []
    for binding in source_bindings:
        if (not isinstance(binding, Mapping)
                or set(binding).difference({
                    "source_packet", "source_rule_candidate",
                    "source_task_family_id", "source_fact_id",
                    "source_cohort_plan_path", "source_roster_path",
                    "source_key_path", "source_context_binding",
                    "history_owner"})
                or not {"source_packet", "source_rule_candidate",
                    "source_task_family_id"}.issubset(binding)):
            raise ValueError("history_rule_bank_binding_invalid")
        candidate = binding.get("source_rule_candidate")
        candidate_digest = (candidate.get("candidate_digest")
            if isinstance(candidate, Mapping) else None)
        if not isinstance(candidate_digest, str) or not candidate_digest:
            raise ValueError("history_rule_bank_candidate_identity_invalid")
        normalized.append((candidate_digest, binding))
    if len({digest for digest, _binding in normalized}) != len(normalized):
        raise ValueError("history_rule_bank_candidate_duplicate")
    normalized.sort(key=lambda pair: pair[0])

    checked: list[tuple[Mapping[str, Any], dict[str, Any]]] = []
    for _candidate_digest, binding in normalized:
        inputs = {
            "target_request": target_request,
            "target_cohort": target_cohort,
            "history_owner": binding.get("history_owner", history_owner),
            "source_packet": binding.get("source_packet"),
            "source_rule_candidate": binding.get("source_rule_candidate"),
            "source_task_family_id": binding.get("source_task_family_id"),
            "source_fact_id": binding.get("source_fact_id"),
            "source_cohort_plan_path": binding.get("source_cohort_plan_path"),
            "source_roster_path": binding.get("source_roster_path"),
            "source_key_path": binding.get("source_key_path"),
        }
        if inputs["history_owner"] is None:
            raise ValueError("history_rule_bank_source_owner_missing")
        certificate = certify_history_rule_applicability(**inputs)
        recorded_context = binding.get("source_context_binding")
        certified_context_digest = certificate.get(
            "source_context_binding_receipt_digest")
        if ((isinstance(recorded_context, Mapping)
                and recorded_context.get("receipt_digest")
                    != certified_context_digest)
                or (recorded_context is None
                    and certified_context_digest is not None)):
            raise ValueError("history_rule_bank_source_context_receipt_mismatch")
        checked.append((binding, certificate))

    matches = [certificate for _binding, certificate in checked
        if certificate.get("selected") is True]
    matching_rule_digests = sorted({certificate.get("source_rule_digest")
        for certificate in matches})
    if len(matching_rule_digests) == 1:
        status = "one_history_rule_selected_from_bank"
        selected_rule_digest = matching_rule_digests[0]
        selected_digest = min(certificate.get("source_candidate_digest")
            for certificate in matches)
    elif len(matching_rule_digests) > 1:
        status = "withheld_ambiguous_history_rule_bank"
        selected_rule_digest = None
        selected_digest = None
    else:
        status = "withheld_no_applicable_history_rule_in_bank"
        selected_rule_digest = None
        selected_digest = None
    body = {
        "schema_version": HISTORY_RULE_BANK_CERTIFICATE_SCHEMA,
        "status": status,
        "selected": len(matching_rule_digests) == 1,
        "selected_candidate_digest": selected_digest,
        "selected_rule_digest": selected_rule_digest,
        "matching_candidate_digests": [
            certificate.get("source_candidate_digest")
            for certificate in matches],
        "matching_candidate_digest_set_digest": _digest([
            certificate.get("source_candidate_digest")
            for certificate in matches]),
        "matching_distinct_rule_count": len(matching_rule_digests),
        "source_candidate_count": len(checked),
        "source_candidate_digest_set_digest": _digest([
            certificate.get("source_candidate_digest")
            for _binding, certificate in checked]),
        "child_certificate_digests": [
            certificate["certificate_digest"]
            for _binding, certificate in checked],
        "target_task_digest": (
            checked[0][1].get("target_task_digest") if checked else None),
        "target_support_owner_audit_digest": (
            checked[0][1].get("target_support_owner_audit_digest")
            if checked else None),
        "model_inference_performed": False,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "certificate_digest": _digest(body)}, checked


def certify_history_rule_bank_applicability(*, target_request: Mapping[str, Any],
        target_cohort: Path, history_owner: Any | None = None,
        source_bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Select only a unique owner-reverified source rule from a small bank.

    Each binding contains its own source packet, rule candidate, and family.
    It may also carry its own ``history_owner`` when sources live in distinct
    private stores; otherwise the shared owner is used. The existing
    single-candidate verifier remains the authority for each entry; this
    wrapper only resolves ambiguity across the complete bank. Owner objects
    are runtime dependencies and are not authenticated by this wrapper.
    """
    certificate, _checked = _certify_history_rule_bank_applicability(
        target_request=target_request, target_cohort=target_cohort,
        history_owner=history_owner, source_bindings=source_bindings)
    return certificate


def verify_history_rule_bank_applicability_certificate(
        certificate: Mapping[str, Any], **inputs: Any) -> dict[str, Any]:
    """Recompute every owner check and bind the full source bank roster."""
    expected = certify_history_rule_bank_applicability(**inputs)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("history_rule_bank_certificate_binding_invalid")
    return {
        "status": "history_rule_bank_certificate_reverified",
        "certificate_digest": expected["certificate_digest"],
        "selected": expected["selected"],
        "selected_candidate_digest": expected["selected_candidate_digest"],
        "selected_rule_digest": expected["selected_rule_digest"],
        "matching_candidate_digests": expected["matching_candidate_digests"],
        "matching_distinct_rule_count": expected[
            "matching_distinct_rule_count"],
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


def project_history_rule_bank_to_guideline(*, certificate: Mapping[str, Any],
        target_request: Mapping[str, Any], target_cohort: Path,
        history_owner: Any | None = None,
        source_bindings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Project a unique bank match through the existing single-rule adapter."""
    expected, checked = _certify_history_rule_bank_applicability(
        target_request=target_request, target_cohort=target_cohort,
        history_owner=history_owner, source_bindings=source_bindings)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("history_rule_bank_certificate_binding_invalid")
    guideline_projection = None
    if expected["selected"]:
        selected_digest = expected["selected_candidate_digest"]
        selected = [(binding, child) for binding, child in checked
            if child.get("source_candidate_digest") == selected_digest]
        if len(selected) != 1:
            raise ValueError("history_rule_bank_selected_binding_invalid")
        binding, child = selected[0]
        guideline_projection = project_history_rule_to_guideline(
            certificate=child,
            target_request=target_request,
            target_cohort=target_cohort,
            history_owner=binding.get("history_owner", history_owner),
            source_packet=binding["source_packet"],
            source_rule_candidate=binding["source_rule_candidate"],
            source_task_family_id=binding["source_task_family_id"],
            source_fact_id=binding.get("source_fact_id"),
            source_cohort_plan_path=binding.get("source_cohort_plan_path"),
            source_roster_path=binding.get("source_roster_path"),
            source_key_path=binding.get("source_key_path"),
        )
    body = {
        "schema_version": "sentientos.history_rule_bank_prompt_projection:v2",
        "status": ("history_rule_guideline_projected"
            if guideline_projection is not None
            else "history_rule_guideline_withheld"),
        "certificate_digest": expected["certificate_digest"],
        "selected_candidate_digest": expected["selected_candidate_digest"],
        "selected_rule_digest": expected["selected_rule_digest"],
        "matching_candidate_digests": expected[
            "matching_candidate_digests"],
        "guideline_projection": guideline_projection,
        "model_inference_performed": False,
        "answer_keys_read": False,
        "target_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "projection_digest": _digest(body)}


def verify_history_rule_bank_guideline_projection(
        projection: Mapping[str, Any], **inputs: Any) -> dict[str, Any]:
    """Recompute the bank decision and require an identical projection."""
    expected = project_history_rule_bank_to_guideline(**inputs)
    if not isinstance(projection, Mapping) or dict(projection) != expected:
        raise ValueError("history_rule_bank_projection_binding_invalid")
    return {
        "status": "history_rule_bank_projection_reverified",
        "projection_digest": expected["projection_digest"],
        "guideline_projected": expected["guideline_projection"] is not None,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
