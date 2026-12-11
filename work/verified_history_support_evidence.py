"""Build and revalidate non-authoritative packets from verified history.

This adapter accepts only records and score projections freshly returned by
their respective owners. Its output is descriptive historical evidence; it
does not induce a rule, assert current truth, or grant candidate authority.
Consumers must call :func:`verify_evidence_packet` again before use.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from sentientos.resident_developmental_cognition import (
    _task_family_history_examples,
)


PACKET_SCHEMA = "sentientos.verified_history_support_evidence:v1"
BUNDLE_SCHEMA = "sentientos.verified_history_support_evidence_bundle:v1"
SCORED_TASK_SUPPORT_SCHEMA = (
    "sentientos.verified_scored_task_support_packet:v1")
RULE_CANDIDATE_SCHEMA = "sentientos.history_verified_affine_rule_candidate:v1"
MODULAR_RULE_CANDIDATE_SCHEMA = (
    "sentientos.history_verified_modular_rule_candidate:v1")
SCORED_SUPPORT_MATCH_SCHEMA = (
    "sentientos.history_rule_scored_support_match:v1")
_EXAMPLE_FIELDS = frozenset({
    "probe_input", "observed_answer", "evaluator_correct",
})


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _receipt_fields(receipt: Any) -> tuple[str | None, str | None]:
    if isinstance(receipt, Mapping):
        return receipt.get("receipt_id"), receipt.get("receipt_digest")
    return getattr(receipt, "receipt_id", None), getattr(
        receipt, "receipt_digest", None)


def _verified_packet_body(*, record: Mapping[str, Any], receipt: Any,
        score_support: Mapping[str, Any], task_family_id: str,
        source_fact_id: str) -> dict[str, Any]:
    if (not isinstance(record, Mapping)
            or not isinstance(task_family_id, str) or not task_family_id
            or not isinstance(source_fact_id, str) or not source_fact_id):
        raise ValueError("history_support_evidence_identity_invalid")
    record_id = record.get("record_id")
    record_digest = record.get("record_digest")
    receipt_id, receipt_digest = _receipt_fields(receipt)
    candidate = record.get("candidate")
    if (not isinstance(record_id, str) or not record_id
            or not isinstance(record_digest, str)
            or not record_digest.startswith("sha256:")
            or not isinstance(receipt_id, str) or not receipt_id
            or not isinstance(receipt_digest, str)
            or not receipt_digest.startswith("sha256:")
            or not isinstance(candidate, Mapping)):
        raise ValueError("history_support_evidence_admission_invalid")

    if (not isinstance(score_support, Mapping)
            or score_support.get("schema_version")
                != "sentientos.verified_task_family_score_support:v1"
            or score_support.get("status")
                != "canonical_run_and_objective_scores_reverified"):
        raise ValueError("history_support_evidence_score_projection_invalid")
    projection_body = {key: value for key, value in score_support.items()
        if key != "projection_digest"}
    if (score_support.get("projection_digest") != _digest(projection_body)
            or score_support.get("task_family_id") != task_family_id
            or score_support.get("historical_only") is not True
            or score_support.get("current_truth") is not False
            or score_support.get("candidate_authority") is not False
            or score_support.get("execution_authority") is not False
            or score_support.get("resident_integration") is not False):
        raise ValueError("history_support_evidence_score_projection_binding_invalid")

    experiences = _task_family_history_examples(candidate,
        task_family_id=task_family_id)
    matches = [row for row in experiences
        if isinstance(row, Mapping)
        and row.get("source_fact_id") == source_fact_id]
    if len(matches) != 1:
        raise ValueError("history_support_evidence_source_fact_not_unique")
    experience = matches[0]
    source_run_id = experience.get("source_run_id")
    source_run_digest = experience.get("source_run_digest")
    source_task_digest = experience.get("source_task_digest")
    source_score_digest = experience.get("source_score_digest")
    source_model_digest = experience.get("source_active_model_identity_digest")
    if (score_support.get("source_run_id") != source_run_id
            or score_support.get("source_run_digest") != source_run_digest
            or score_support.get("task_digest") != source_task_digest
            or score_support.get("active_model_identity_digest")
                != source_model_digest):
        raise ValueError("history_support_evidence_source_identity_mismatch")

    source_facts = candidate.get("selected_facts")
    if not isinstance(source_facts, (list, tuple)):
        raise ValueError("history_support_evidence_source_fact_roster_invalid")
    source_fact = [row for row in source_facts
        if isinstance(row, Mapping) and row.get("fact_id") == source_fact_id]
    if len(source_fact) != 1:
        raise ValueError("history_support_evidence_source_fact_not_unique")
    fact_payload = source_fact[0].get("payload")
    source_descriptor = (fact_payload.get("objective_task_descriptor")
        if isinstance(fact_payload, Mapping) else None)
    if (not isinstance(source_descriptor, Mapping)
            or source_descriptor.get("task_digest") != source_task_digest):
        raise ValueError("history_support_evidence_source_descriptor_invalid")
    record_context_id = source_descriptor.get("recurrence_context_id")
    score_context_id = score_support.get("recurrence_context_id")
    record_context_status = source_descriptor.get("recurrence_context_status")
    score_context_status = score_support.get("recurrence_context_status")
    if ((record_context_id is not None
            and (not isinstance(record_context_id, str)
                or not re.fullmatch(r"ctx_[0-9a-f]{64}", record_context_id)))
            or record_context_id != score_context_id
            or (record_context_id is not None
                and record_context_status not in {"stable", "changed"})
            or record_context_status != score_context_status):
        raise ValueError("history_support_evidence_recurrence_context_mismatch")

    conditions = score_support.get("condition_scores")
    if not isinstance(conditions, list):
        raise ValueError("history_support_evidence_condition_scores_invalid")
    rows_by_condition = {row.get("condition_id"): row for row in conditions
        if isinstance(row, Mapping)}
    if len(rows_by_condition) != len(conditions):
        raise ValueError("history_support_evidence_condition_scores_invalid")
    source_score = rows_by_condition.get("history_present")
    if (not isinstance(source_score, Mapping)
            or source_score.get("score_digest") != source_score_digest
            or not isinstance(source_score.get("score_schema_version"), str)
            or not isinstance(source_score.get("evaluator"), str)):
        raise ValueError("history_support_evidence_source_score_mismatch")

    recorded_rows = experience.get("examples")
    canonical_rows = source_score.get("examples")
    if (not isinstance(recorded_rows, list) or not recorded_rows
            or not isinstance(canonical_rows, list)):
        raise ValueError("history_support_evidence_examples_invalid")
    canonical_by_input: dict[int, Mapping[str, Any]] = {}
    for row in canonical_rows:
        if (not isinstance(row, Mapping)
                or type(row.get("probe_input")) is not int
                or row["probe_input"] in canonical_by_input):
            raise ValueError("history_support_evidence_score_rows_invalid")
        canonical_by_input[row["probe_input"]] = row

    examples: list[dict[str, Any]] = []
    seen_inputs: set[int] = set()
    for row in recorded_rows:
        if (not isinstance(row, Mapping)
                or set(row).difference(_EXAMPLE_FIELDS | {"abstained"})
                or not _EXAMPLE_FIELDS.issubset(row)
                or type(row.get("probe_input")) is not int
                or row["probe_input"] in seen_inputs):
            raise ValueError("history_support_evidence_recorded_row_invalid")
        canonical = canonical_by_input.get(row["probe_input"])
        if (not isinstance(canonical, Mapping)
                or any(row.get(field) != canonical.get(field)
                    for field in _EXAMPLE_FIELDS)):
            raise ValueError("history_support_evidence_recorded_score_mismatch")
        if "abstained" in row and (
                type(row["abstained"]) is not bool
                or row["abstained"] is not (
                    canonical.get("observed_answer") is None
                    and canonical.get("evaluator_correct") is None)):
            raise ValueError("history_support_evidence_abstention_mismatch")
        examples.append({field: row[field] for field in (
            "probe_input", "observed_answer", "evaluator_correct")})
        seen_inputs.add(row["probe_input"])

    body = {
        "schema_version": PACKET_SCHEMA,
        "source_record_id": record_id,
        "source_record_digest": record_digest,
        "source_admission_receipt_id": receipt_id,
        "source_admission_receipt_digest": receipt_digest,
        "source_fact_id": source_fact_id,
        "source_run_id": source_run_id,
        "source_run_digest": source_run_digest,
        "task_family_id": task_family_id,
        "source_task_digest": source_task_digest,
        "source_score_digest": source_score_digest,
        "source_score_schema_version": source_score["score_schema_version"],
        "evaluator": source_score["evaluator"],
        "condition_id": "history_present",
        "active_model_identity_digest": source_model_digest,
        "examples": examples,
        "examples_digest": _digest(examples),
        "evidence_posture": "canonical_history_score_rows_reverified",
        "historical_only": True,
        "current_truth": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    if record_context_id is not None:
        body["recurrence_context_id"] = record_context_id
        body["recurrence_context_status"] = record_context_status
        body["recurrence_context_posture"] = (
            "source_descriptor_and_canonical_score_owner_match:v2")
    return body


def _build_evidence_packet(*, record: Mapping[str, Any], receipt: Any,
        score_support: Mapping[str, Any], task_family_id: str,
        source_fact_id: str) -> dict[str, Any]:
    body = _verified_packet_body(record=record, receipt=receipt,
        score_support=score_support, task_family_id=task_family_id,
        source_fact_id=source_fact_id)
    return {**body, "evidence_digest": _digest(body)}


def issue_evidence_packet(*, record_id: str, record_digest: str,
        task_family_id: str, source_fact_id: str,
        reload_record: Callable[[str, str], tuple[Mapping[str, Any], Any]],
        reload_score_support: Callable[[Mapping[str, Any], str, str],
            Mapping[str, Any]]) -> dict[str, Any]:
    """Resolve both owners and project one admitted experience.

    ``reload_record`` must call ``DevelopmentalHistoryStore``'s verified
    admitted-record operation. ``reload_score_support`` must re-resolve the
    run through the canonical experiment store, including its invocation
    receipt verifier. Callers that provide arbitrary cached callbacks are
    outside this adapter's trust boundary.
    """
    record, receipt = reload_record(record_id, record_digest)
    score_support = reload_score_support(record, task_family_id, source_fact_id)
    return _build_evidence_packet(record=record, receipt=receipt,
        score_support=score_support, task_family_id=task_family_id,
        source_fact_id=source_fact_id)


def verify_evidence_packet(packet: Mapping[str, Any], *,
        reload_record: Callable[[str, str], tuple[Mapping[str, Any], Any]],
        reload_score_support: Callable[[Mapping[str, Any], str, str],
            Mapping[str, Any]], task_family_id: str,
        source_fact_id: str) -> dict[str, Any]:
    """Re-resolve owners' records and scores before consuming a packet.

    The callbacks are part of the trust boundary and must perform owner
    lookups, not return caller-cached payloads. This function cannot
    authenticate a caller that supplies untrusted callbacks.
    """
    if not isinstance(packet, Mapping):
        raise ValueError("history_support_evidence_packet_invalid")
    record_id = packet.get("source_record_id")
    record_digest = packet.get("source_record_digest")
    if not isinstance(record_id, str) or not isinstance(record_digest, str):
        raise ValueError("history_support_evidence_packet_identity_invalid")
    record, receipt = reload_record(record_id, record_digest)
    projection = reload_score_support(record, task_family_id, source_fact_id)
    expected = _build_evidence_packet(record=record, receipt=receipt,
        score_support=projection, task_family_id=task_family_id,
        source_fact_id=source_fact_id)
    if dict(packet) != expected:
        raise ValueError("history_support_evidence_packet_binding_invalid")
    return {
        "status": "history_support_evidence_reverified",
        "evidence_digest": expected["evidence_digest"],
        "example_count": len(expected["examples"]),
        "historical_only": True,
        "current_truth": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


def _induce_bounded_rule(packet: Mapping[str, Any]) -> dict[str, Any]:
    """Induce one registered bounded rule from verified positive history."""
    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from work.executable_developmental_candidate import (
        AFFINE_FAMILY, MODULAR_FAMILY, _compatible_rules,
    )

    family = packet.get("task_family_id")
    if family == MODULAR_FAMILY:
        rule_family = MODULAR_FAMILY
        candidate_schema = MODULAR_RULE_CANDIDATE_SCHEMA
        rule_label = "modular"
    elif family in set(FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS) | {AFFINE_FAMILY}:
        rule_family = AFFINE_FAMILY
        candidate_schema = RULE_CANDIDATE_SCHEMA
        rule_label = "affine"
    else:
        rule_family = None
        candidate_schema = None
        rule_label = None
    if rule_family is None:
        raise ValueError("history_rule_task_family_not_registered_for_bounded_dsl")
    examples = packet.get("examples")
    if not isinstance(examples, list):
        raise ValueError("history_rule_evidence_examples_invalid")
    positive = [row for row in examples
        if isinstance(row, Mapping) and row.get("evaluator_correct") is True]
    positive_inputs = {row.get("probe_input") for row in positive
        if type(row.get("probe_input")) is int}
    withheld = len(examples) - len(positive)
    source_packets = (packet.get("source_packets")
        if packet.get("schema_version") == BUNDLE_SCHEMA else [packet])
    if (not isinstance(source_packets, list) or not source_packets
            or any(not isinstance(row, Mapping)
                or row.get("task_family_id") != family
                for row in source_packets)):
        raise ValueError("history_rule_source_packet_roster_invalid")
    source_packet_digests = [row.get("evidence_digest")
        for row in source_packets]
    source_record_digests = sorted({row.get("source_record_digest")
        for row in source_packets})
    source_run_digests = sorted({row.get("source_run_digest")
        for row in source_packets})
    source_task_digests = sorted({row.get("source_task_digest")
        for row in source_packets})
    source_score_digests = sorted({row.get("source_score_digest")
        for row in source_packets})
    context_ids = [row.get("recurrence_context_id") for row in source_packets]
    context_statuses = [row.get("recurrence_context_status")
        for row in source_packets]
    has_context_binding = any(value is not None for value in context_ids)
    if (has_context_binding and (
            any(not isinstance(value, str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}", value) is None
                for value in context_ids)
            or len(set(context_ids)) != 1
            or any(value not in {"stable", "changed"}
                for value in context_statuses)
            or len(set(context_statuses)) != 1
            or any(row.get("recurrence_context_posture") !=
                "source_descriptor_and_canonical_score_owner_match:v2"
                for row in source_packets))):
        raise ValueError("history_rule_source_context_binding_invalid")
    context_binding = ({
        "recurrence_context_id": context_ids[0],
        "recurrence_context_status": context_statuses[0],
        "recurrence_context_posture": (
            "owner_verified_source_task_context:v2"),
    } if has_context_binding else {})
    if (len(positive) != len(positive_inputs)
            or any(type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                for row in positive)):
        raise ValueError("history_rule_positive_evidence_invalid")
    if len(positive_inputs) < 3:
        body = {
            "schema_version": candidate_schema,
            "status": "withheld_insufficient_distinct_positive_support",
            "source_task_family_id": family,
            "source_evidence_digest": packet.get("evidence_digest"),
            "source_packet_digests": source_packet_digests,
            "source_record_digest_set_digest": _digest(source_record_digests),
            "source_run_digest_set_digest": _digest(source_run_digests),
            "source_task_digest_set_digest": _digest(source_task_digests),
            **context_binding,
            "source_score_digest_set_digest": _digest(source_score_digests),
            "verified_positive_example_count": len(positive),
            "verified_positive_distinct_input_count": len(positive_inputs),
            "nonpositive_or_unknown_example_count": withheld,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
        return {**body, "candidate_digest": _digest(body)}
    status = None
    if (rule_family == MODULAR_FAMILY and any(
            not 0 <= row["probe_input"] <= 1_000_000
            or not 0 <= row["observed_answer"] <= 31
            for row in positive)):
        bounded_rules = []
        status = "withheld_modular_support_out_of_range"
        rule = None
    else:
        bounded_rules = _compatible_rules(rule_family, positive)
    if len(bounded_rules) != 1:
        if status != "withheld_modular_support_out_of_range":
            status = (f"withheld_no_bounded_{rule_label}_rule_fits"
                if not bounded_rules else
                f"withheld_ambiguous_{rule_label}_rule")
        rule = None
    else:
        status = f"unique_bounded_{rule_label}_rule_induced"
        rule = bounded_rules[0]
    body = {
        "schema_version": candidate_schema,
        "status": status,
        "source_task_family_id": family,
        "source_evidence_digest": packet.get("evidence_digest"),
        "source_rule": rule,
        "verified_positive_example_count": len(positive),
        "verified_positive_distinct_input_count": len(positive_inputs),
        "nonpositive_or_unknown_example_count": withheld,
        "source_packet_digests": source_packet_digests,
        "source_record_digest_set_digest": _digest(source_record_digests),
        "source_run_digest_set_digest": _digest(source_run_digests),
        "source_task_digest_set_digest": _digest(source_task_digests),
        **context_binding,
        "source_score_digest_set_digest": _digest(source_score_digests),
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "candidate_digest": _digest(body)}


def induce_verified_history_rule(owner: "HistorySupportEvidenceOwner", *,
        packet: Mapping[str, Any], task_family_id: str,
        source_fact_id: str | None = None) -> dict[str, Any]:
    """Reverify source owners, then induce a non-executable bounded rule.

    ``packet`` may bind one experience or a same-family evidence bundle. For a
    bundle, the primary ``source_fact_id`` argument is ignored because each
    packet carries its own fact identity, which is re-resolved independently.
    """
    if packet.get("schema_version") == BUNDLE_SCHEMA:
        owner.verify_bundle(packet, task_family_id=task_family_id)
    else:
        owner.verify(packet, task_family_id=task_family_id,
            source_fact_id=source_fact_id)
    return _induce_bounded_rule(packet)


def verify_verified_history_rule(owner: "HistorySupportEvidenceOwner", *,
        candidate: Mapping[str, Any], packet: Mapping[str, Any],
        task_family_id: str, source_fact_id: str | None = None) -> dict[str, Any]:
    """Re-resolve source evidence and reject any changed rule candidate."""
    expected = induce_verified_history_rule(owner, packet=packet,
        task_family_id=task_family_id, source_fact_id=source_fact_id)
    if not isinstance(candidate, Mapping) or dict(candidate) != expected:
        raise ValueError("history_rule_candidate_binding_invalid")
    return {
        "status": "history_rule_candidate_reverified",
        "candidate_digest": expected["candidate_digest"],
        "source_evidence_digest": expected.get("source_evidence_digest"),
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


def certify_history_rule_against_scored_support(*,
        history_owner: "HistorySupportEvidenceOwner",
        source_candidate: Mapping[str, Any],
        source_packet: Mapping[str, Any],
        source_task_family_id: str,
        scored_support_owner: "HistorySupportEvidenceOwner",
        scored_support_packet: Mapping[str, Any],
        source_fact_id: str | None = None) -> dict[str, Any]:
    """Compare a retained rule with independently reloaded scored experience.

    This is a post-hoc evidence match, not a prospective applicability or
    behavior result. Both source history and comparison-task labels are
    re-resolved through their owners; caller-supplied evaluator claims are not
    accepted. The canonical run verifier reloads the private task plan after
    scoring; this operation must not be used to prepare or select a blind
    target. No rule is executed.
    """
    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from work.executable_developmental_candidate import (
        AFFINE_FAMILY, MODULAR_FAMILY, _compatible_rules,
    )

    if (not isinstance(history_owner, HistorySupportEvidenceOwner)
            or not isinstance(scored_support_owner, HistorySupportEvidenceOwner)
            or not isinstance(source_candidate, Mapping)
            or not isinstance(source_packet, Mapping)
            or not isinstance(scored_support_packet, Mapping)):
        raise ValueError("history_scored_support_match_inputs_invalid")
    source_verification = verify_verified_history_rule(
        history_owner, candidate=source_candidate, packet=source_packet,
        task_family_id=source_task_family_id,
        source_fact_id=source_fact_id)
    target_verification = scored_support_owner.verify_score_support(
        scored_support_packet)
    source_rule = source_candidate.get("source_rule")
    target_family = scored_support_packet.get("task_family_id")
    target_examples = scored_support_packet.get("examples")
    if not isinstance(source_rule, Mapping) or not isinstance(target_examples, list):
        raise ValueError("history_scored_support_match_evidence_invalid")
    if target_family == MODULAR_FAMILY:
        rule_family = MODULAR_FAMILY
    elif (target_family == AFFINE_FAMILY
            or target_family in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS):
        rule_family = AFFINE_FAMILY
    else:
        raise ValueError("history_scored_support_match_family_unsupported")
    target_support = [{
        "probe_input": row.get("probe_input"),
        "observed_answer": row.get("observed_answer"),
    } for row in target_examples
        if isinstance(row, Mapping)
        and row.get("evaluator_correct") is True
        and type(row.get("probe_input")) is int
        and type(row.get("observed_answer")) is int]
    distinct_target_inputs = {row["probe_input"] for row in target_support}
    if (len(target_support) < 3
            or len(distinct_target_inputs) != len(target_support)):
        status = "withheld_insufficient_scored_target_support"
        target_rules: list[dict[str, Any]] = []
    else:
        target_rules = _compatible_rules(rule_family, target_support)
        status = (
            "withheld_scored_target_support_not_unique"
            if len(target_rules) != 1 else
            "withheld_source_rule_differs_from_scored_target_support"
            if dict(target_rules[0]) != dict(source_rule) else
            "history_rule_matches_canonical_scored_support")

    source_packets = (source_packet.get("source_packets")
        if source_packet.get("schema_version") == BUNDLE_SCHEMA
        else [source_packet])
    if (not isinstance(source_packets, list) or not source_packets
            or any(not isinstance(row, Mapping) for row in source_packets)):
        raise ValueError("history_scored_support_match_source_roster_invalid")
    source_task_digests = sorted({row.get("source_task_digest")
        for row in source_packets})
    source_probe_inputs = set(history_owner.verified_source_probe_inputs(
        source_packet, task_family_id=source_task_family_id,
        source_fact_id=source_fact_id))
    target_probe_inputs = set(scored_support_packet.get("probe_inputs", []))
    task_distinct = (scored_support_packet.get("task_digest")
        not in source_task_digests)
    overlap_count = len(source_probe_inputs.intersection(target_probe_inputs))
    if not task_distinct:
        status = "withheld_source_target_task_reuse"
    elif overlap_count:
        status = "withheld_source_target_probe_overlap"
    body = {
        "schema_version": SCORED_SUPPORT_MATCH_SCHEMA,
        "status": status,
        "rule_match": status ==
            "history_rule_matches_canonical_scored_support",
        "source_candidate_digest": source_candidate.get("candidate_digest"),
        "source_evidence_digest": source_packet.get("evidence_digest"),
        "source_owner_status": source_verification.get("status"),
        "source_task_digest_set_digest": _digest(source_task_digests),
        "source_task_family_id": source_candidate.get(
            "source_task_family_id"),
        "source_rule_digest": _digest(dict(source_rule)),
        "source_task_probe_inventory_digest": _digest(
            sorted(source_probe_inputs)),
        "target_support_evidence_digest": scored_support_packet.get(
            "evidence_digest"),
        "target_score_projection_digest": scored_support_packet.get(
            "score_projection_digest"),
        "target_active_model_identity_digest": scored_support_packet.get(
            "active_model_identity_digest"),
        "target_owner_status": target_verification.get("status"),
        "target_evaluator": scored_support_packet.get("evaluator"),
        "target_condition_id": scored_support_packet.get("condition_id"),
        "target_task_digest": scored_support_packet.get("task_digest"),
        "target_task_family_id": target_family,
        "target_probe_set_digest": scored_support_packet.get(
            "probe_set_digest"),
        "target_support_count": len(target_support),
        "target_support_distinct_input_count": len(distinct_target_inputs),
        "target_rule_digest": (_digest(target_rules[0])
            if len(target_rules) == 1 else None),
        "source_target_task_digest_distinct": task_distinct,
        "source_target_probe_overlap_count": overlap_count,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "certificate_digest": _digest(body)}


def verify_history_rule_scored_support_match(
        certificate: Mapping[str, Any], **inputs: Any) -> dict[str, Any]:
    """Re-resolve both evidence owners before accepting a score-match report."""
    expected = certify_history_rule_against_scored_support(**inputs)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("history_scored_support_match_binding_invalid")
    return {
        "status": "history_rule_scored_support_match_reverified",
        "certificate_digest": expected["certificate_digest"],
        "rule_match": expected["rule_match"],
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }


def verify_context_bound_history_source_plans(*, owner: "HistorySupportEvidenceOwner",
        candidate: Mapping[str, Any], packet: Mapping[str, Any],
        task_family_id: str, source_cohort_plan_path: Path,
        source_roster_path: Path, source_key_path: Path,
        source_fact_id: str | None = None) -> dict[str, Any]:
    """Bind an owner-reverified history rule to its private v7 source plans.

    The returned receipt contains only task/record digests and opaque context
    identity. It never returns the private mapping or roster key. Each source
    run must be present in the same verified context-bound source cohort, and
    the candidate rule must equal the private mapping reconstructed from that
    run's task plan.
    """
    if (not isinstance(owner, HistorySupportEvidenceOwner)
            or not isinstance(candidate, Mapping)
            or not isinstance(packet, Mapping)
            or not isinstance(source_cohort_plan_path, Path)
            or not isinstance(source_roster_path, Path)
            or not isinstance(source_key_path, Path)):
        raise ValueError("history_context_source_plan_inputs_invalid")
    candidate_verification = verify_verified_history_rule(owner,
        candidate=candidate, packet=packet,
        task_family_id=task_family_id, source_fact_id=source_fact_id)
    context_id = candidate.get("recurrence_context_id")
    context_status = candidate.get("recurrence_context_status")
    source_rule = candidate.get("source_rule")
    if (not isinstance(context_id, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
            or context_status != "stable"
            or not isinstance(source_rule, Mapping)
            or type(source_rule.get("multiplier")) is not int
            or type(source_rule.get("offset")) is not int):
        raise ValueError("history_context_source_candidate_not_stable")

    from scripts.prepare_variable_mapping_source_task import (
        PLAN_SCHEMA_V4, SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
        load_verified_source_cohort_plan, load_verified_source_task_plan,
    )
    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=source_cohort_plan_path, target_plan_path=None,
        roster_path=source_roster_path, key_path=source_key_path)
    if (cohort.get("schema_version") != SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA
            or cohort.get("inference_performed") is not False
            or cohort.get("authority") is not False):
        raise ValueError("history_context_source_cohort_not_v7")

    source_packets = (packet.get("source_packets")
        if packet.get("schema_version") == BUNDLE_SCHEMA else [packet])
    slots = cohort.get("source_slots")
    if (not isinstance(source_packets, list) or not source_packets
            or not isinstance(slots, list)):
        raise ValueError("history_context_source_packet_roster_invalid")
    source_task_digests: set[str] = set()
    source_record_digests: set[str] = set()
    source_run_digests: set[str] = set()
    source_score_digests: set[str] = set()
    plan_digests: set[str] = set()
    pair_ids: set[str] = set()
    cohort_root = source_cohort_plan_path.resolve(strict=True).parent
    for source in source_packets:
        if (not isinstance(source, Mapping)
                or source.get("task_family_id") != task_family_id):
            raise ValueError("history_context_source_packet_invalid")
        task_digest = source.get("source_task_digest")
        if (not isinstance(task_digest, str)
                or task_digest in source_task_digests):
            raise ValueError("history_context_source_task_digest_invalid")
        matching_slots = [row for row in slots
            if isinstance(row, Mapping) and row.get("task_digest") == task_digest]
        if len(matching_slots) != 1:
            raise ValueError("history_context_source_task_not_in_cohort")
        relative = Path(str(matching_slots[0].get("plan_path", "")))
        if (relative.is_absolute() or len(relative.parts) != 2
                or relative.parts[0] != "source-task-plans"
                or relative.is_symlink()):
            raise ValueError("history_context_source_plan_path_invalid")
        plan_path = (cohort_root / relative).resolve(strict=True)
        try:
            plan_path.relative_to(cohort_root)
        except ValueError as exc:
            raise ValueError("history_context_source_plan_path_invalid") from exc
        plan, task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=source_roster_path,
            key_path=source_key_path)
        descriptor = task.public_descriptor()
        specification = task.specification()
        if (plan.get("schema_version") != PLAN_SCHEMA_V4
                or descriptor.get("task_digest") != task_digest
                or descriptor.get("recurrence_context_id") != context_id
                or descriptor.get("recurrence_context_status") != "stable"
                or task_family_id != descriptor.get("task_family_id")
                or specification.get("multiplier")
                    != source_rule.get("multiplier")
                or specification.get("offset") != source_rule.get("offset")):
            raise ValueError("history_context_source_plan_rule_binding_mismatch")
        source_task_digests.add(task_digest)
        source_record_digest = source.get("source_record_digest")
        source_run_digest = source.get("source_run_digest")
        source_score_digest = source.get("source_score_digest")
        if not all(isinstance(value, str) and value.startswith("sha256:")
                for value in (source_record_digest, source_run_digest,
                    source_score_digest)):
            raise ValueError("history_context_source_evidence_digest_invalid")
        source_record_digests.add(source_record_digest)
        source_run_digests.add(source_run_digest)
        source_score_digests.add(source_score_digest)
        plan_digest = plan.get("plan_digest")
        pair_id = plan.get("pair_id")
        if not isinstance(plan_digest, str) or not isinstance(pair_id, str):
            raise ValueError("history_context_source_plan_identity_invalid")
        plan_digests.add(plan_digest)
        pair_ids.add(pair_id)
    if len(pair_ids) != 1:
        raise ValueError("history_context_source_mapping_roster_mixed")

    body = {
        "schema_version": "sentientos.history_context_source_plan_binding:v1",
        "status": "history_rule_and_context_reverified_against_v7_source_plans",
        "source_candidate_digest": candidate.get("candidate_digest"),
        "source_evidence_digest": packet.get("evidence_digest"),
        "source_owner_verification_status": candidate_verification["status"],
        "source_cohort_plan_digest": cohort.get("cohort_plan_digest"),
        "source_roster_digest": cohort.get("roster_digest"),
        "source_task_plan_digest_set_digest": _digest(sorted(plan_digests)),
        "source_record_digest_set_digest": _digest(sorted(source_record_digests)),
        "source_run_digest_set_digest": _digest(sorted(source_run_digests)),
        "source_task_digest_set_digest": _digest(sorted(source_task_digests)),
        "source_score_digest_set_digest": _digest(sorted(source_score_digests)),
        "recurrence_context_id": context_id,
        "recurrence_context_status": context_status,
        "source_task_rule_matches_private_plans": True,
        "target_keys_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "receipt_digest": _digest(body)}


class HistorySupportEvidenceOwner:
    """POSIX private-store adapter that resolves both evidence owners itself.

    ``history_root`` is the directory passed to ``DevelopmentalHistoryStore``
    (the resident-cognition/history directory). ``cycle_index`` is the
    owner-only private index containing source cognition-cycle directories.
    The adapter reloads records and source runs on both issue and verify.
    """

    def __init__(self, *, history_root: Path, cycle_index: Path) -> None:
        if os.name != "posix":
            raise ValueError("history_support_evidence_posix_store_required")
        self.history_root = self._private_directory(history_root)
        self.cycle_index = self._private_directory(cycle_index)

    @staticmethod
    def _private_directory(path: Path) -> Path:
        if path.is_symlink():
            raise ValueError("history_support_evidence_private_path_invalid")
        try:
            resolved = path.resolve(strict=True)
        except OSError as exc:
            raise ValueError("history_support_evidence_private_path_invalid") from exc
        metadata = resolved.stat()
        if (not resolved.is_dir()
                or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("history_support_evidence_private_path_invalid")
        return resolved

    def _reload_record(self, record_id: str,
            record_digest: str) -> tuple[dict[str, Any], Any]:
        from sentientos.resident_developmental_writeback import (
            DevelopmentalHistoryStore,
        )

        rows = DevelopmentalHistoryStore(self.history_root).load_verified_admitted_records(
            record_digests={record_id: record_digest})
        if len(rows) != 1:
            raise ValueError("history_support_evidence_record_not_unique")
        record, receipt = rows[0]
        return asdict(record), receipt

    def _reload_score_support(self, record: Mapping[str, Any],
            task_family_id: str, source_fact_id: str) -> Mapping[str, Any]:
        from sentientos.developmental_history_intervention_experiment import (
            DevelopmentalExperimentStore,
        )
        from sentientos.rootless_experimental_ollama_epistemic_session import (
            verify_rootless_historical_invocation_receipt,
        )

        candidate = record.get("candidate")
        if not isinstance(candidate, Mapping):
            raise ValueError("history_support_evidence_candidate_invalid")
        experiences = _task_family_history_examples(candidate,
            task_family_id=task_family_id)
        matches = [row for row in experiences
            if isinstance(row, Mapping)
            and row.get("source_fact_id") == source_fact_id]
        if len(matches) != 1:
            raise ValueError("history_support_evidence_source_fact_not_unique")
        experience = matches[0]
        run_id = experience.get("source_run_id")
        run_digest = experience.get("source_run_digest")
        task_digest = experience.get("source_task_digest")
        if (not isinstance(run_id, str)
                or re.fullmatch(r"devexp-run-[0-9a-f]{24}", run_id) is None
                or not isinstance(run_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", run_digest) is None
                or not isinstance(task_digest, str)):
            raise ValueError("history_support_evidence_source_identity_invalid")
        matches_on_disk = list(self.cycle_index.glob(
            "*/resident-cognition/state/developmental_experiments/runs/"
            + run_id + ".json"))
        if len(matches_on_disk) != 1:
            raise ValueError("history_support_evidence_source_run_not_unique")
        run_file = matches_on_disk[0]
        run_cycle = run_file.parents[4]
        try:
            run_cycle_resolved = run_cycle.resolve(strict=True)
            run_file_resolved = run_file.resolve(strict=True)
            relative_run_file = run_file.relative_to(run_cycle)
        except (OSError, ValueError) as exc:
            raise ValueError(
                "history_support_evidence_source_run_path_invalid") from exc
        cursor = run_cycle
        for component in relative_run_file.parts:
            cursor = cursor / component
            if cursor.is_symlink():
                raise ValueError(
                    "history_support_evidence_source_run_path_invalid")
        if (run_cycle.is_symlink()
                or run_cycle_resolved != run_cycle
                or self.cycle_index not in run_cycle_resolved.parents
                or run_cycle_resolved not in run_file_resolved.parents
                or not run_file_resolved.is_file()):
            raise ValueError("history_support_evidence_source_run_path_invalid")

        def verify_invocation(observation: Mapping[str, Any]) -> Mapping[str, Any]:
            return verify_rootless_historical_invocation_receipt(
                cycle_root=run_cycle,
                receipt_id=observation["inference_receipt_id"],
                receipt_digest=observation["inference_receipt_digest"],
                expected_request_id=observation["request_id"],
                expected_request_digest=observation["request_digest"],
                expected_active_model_identity=observation[
                    "active_model_identity"],
            )

        store = DevelopmentalExperimentStore(
            run_cycle / "resident-cognition" / "state",
            invocation_verifier=verify_invocation)
        return store.load_verified_task_family_score_support(
            run_id=run_id, expected_run_digest=run_digest,
            task_family_id=task_family_id, expected_task_digest=task_digest)

    def _reload_run_score_support(self, *, run_id: str, run_digest: str,
            task_family_id: str, task_digest: str) -> Mapping[str, Any]:
        """Resolve one canonical scored run without trusting a caller packet."""
        from sentientos.developmental_history_intervention_experiment import (
            DevelopmentalExperimentStore,
        )
        from sentientos.rootless_experimental_ollama_epistemic_session import (
            verify_rootless_historical_invocation_receipt,
        )

        if (not isinstance(run_id, str)
                or not re.fullmatch(r"devexp-run-[0-9a-f]{24}", run_id)
                or not isinstance(run_digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", run_digest)
                or not isinstance(task_family_id, str) or not task_family_id
                or not isinstance(task_digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", task_digest)):
            raise ValueError("history_support_evidence_score_identity_invalid")
        matches = list(self.cycle_index.glob(
            "*/resident-cognition/state/developmental_experiments/runs/"
            + run_id + ".json"))
        if len(matches) != 1:
            raise ValueError("history_support_evidence_score_run_not_unique")
        run_file = matches[0]
        run_cycle = run_file.parents[4]
        try:
            run_cycle_resolved = run_cycle.resolve(strict=True)
            run_file_resolved = run_file.resolve(strict=True)
            relative_run_file = run_file.relative_to(run_cycle)
        except (OSError, ValueError) as exc:
            raise ValueError(
                "history_support_evidence_score_run_path_invalid") from exc
        cursor = run_cycle
        for component in relative_run_file.parts:
            cursor = cursor / component
            if cursor.is_symlink():
                raise ValueError(
                    "history_support_evidence_score_run_path_invalid")
        if (run_cycle.is_symlink()
                or run_cycle_resolved != run_cycle
                or self.cycle_index not in run_cycle_resolved.parents
                or run_cycle_resolved not in run_file_resolved.parents
                or not run_file_resolved.is_file()):
            raise ValueError("history_support_evidence_score_run_path_invalid")

        def verify_invocation(observation: Mapping[str, Any]) -> Mapping[str, Any]:
            return verify_rootless_historical_invocation_receipt(
                cycle_root=run_cycle,
                receipt_id=observation["inference_receipt_id"],
                receipt_digest=observation["inference_receipt_digest"],
                expected_request_id=observation["request_id"],
                expected_request_digest=observation["request_digest"],
                expected_active_model_identity=observation[
                    "active_model_identity"],
            )

        store = DevelopmentalExperimentStore(
            run_cycle / "resident-cognition" / "state",
            invocation_verifier=verify_invocation)
        return store.load_verified_task_family_score_support(
            run_id=run_id, expected_run_digest=run_digest,
            task_family_id=task_family_id, expected_task_digest=task_digest)

    def _score_support_packet(self, *, run_id: str, run_digest: str,
            task_family_id: str, task_digest: str, condition_id: str
            ) -> dict[str, Any]:
        projection = self._reload_run_score_support(run_id=run_id,
            run_digest=run_digest, task_family_id=task_family_id,
            task_digest=task_digest)
        projection_body = {key: value for key, value in projection.items()
            if key != "projection_digest"}
        if (projection.get("projection_digest") != _digest(projection_body)
                or projection.get("schema_version")
                    != "sentientos.verified_task_family_score_support:v1"
                or projection.get("status")
                    != "canonical_run_and_objective_scores_reverified"
                or projection.get("source_run_id") != run_id
                or projection.get("source_run_digest") != run_digest
                or projection.get("task_family_id") != task_family_id
                or projection.get("task_digest") != task_digest
                or projection.get("historical_only") is not True
                or projection.get("current_truth") is not False
                or projection.get("candidate_authority") is not False
                or projection.get("execution_authority") is not False
                or projection.get("resident_integration") is not False):
            raise ValueError(
                "history_support_evidence_score_projection_invalid")
        conditions = projection.get("condition_scores")
        if not isinstance(conditions, list):
            raise ValueError(
                "history_support_evidence_score_condition_roster_invalid")
        matching = [row for row in conditions
            if isinstance(row, Mapping)
            and row.get("condition_id") == condition_id]
        if len(matching) != 1:
            raise ValueError(
                "history_support_evidence_score_condition_not_unique")
        score = matching[0]
        score_digest = score.get("score_digest")
        evaluator = score.get("evaluator")
        examples = score.get("examples")
        probes = projection.get("probe_inputs")
        active_model_identity_digest = projection.get(
            "active_model_identity_digest")
        if (not isinstance(score_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", score_digest) is None
                or not isinstance(evaluator, str) or not evaluator
                or not isinstance(active_model_identity_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}",
                    active_model_identity_digest) is None
                or not isinstance(score.get("score_schema_version"), str)
                or not isinstance(examples, list)
                or not isinstance(probes, list)
                or any(type(value) is not int for value in probes)
                or len(probes) != len(set(probes))):
            raise ValueError(
                "history_support_evidence_score_condition_invalid")
        checked_examples: list[dict[str, Any]] = []
        for row in examples:
            if (not isinstance(row, Mapping)
                    or set(row) != {"probe_input", "observed_answer",
                        "evaluator_correct", "source_score_digest",
                        "source_condition"}
                    or type(row.get("probe_input")) is not int
                    or row.get("probe_input") not in probes
                    or (row.get("observed_answer") is not None
                        and type(row.get("observed_answer")) is not int)
                    or type(row.get("evaluator_correct"))
                        not in {bool, type(None)}
                    or (row.get("evaluator_correct") is None)
                        != (row.get("observed_answer") is None)
                    or row.get("source_score_digest") != score_digest
                    or row.get("source_condition") != condition_id):
                raise ValueError(
                    "history_support_evidence_score_example_invalid")
            checked_examples.append(dict(row))
        if examples and [row["probe_input"] for row in examples] != probes:
            raise ValueError(
                "history_support_evidence_score_probe_order_invalid")
        body = {
            "schema_version": SCORED_TASK_SUPPORT_SCHEMA,
            "status": "canonical_scored_task_support_reverified",
            "source_run_id": run_id,
            "source_run_digest": run_digest,
            "task_family_id": task_family_id,
            "task_digest": task_digest,
            "active_model_identity_digest": active_model_identity_digest,
            "condition_id": condition_id,
            "score_digest": score_digest,
            "score_schema_version": score["score_schema_version"],
            "evaluator": evaluator,
            "probe_inputs": list(probes),
            "probe_set_digest": projection.get("probe_set_digest"),
            "examples": checked_examples,
            "examples_digest": _digest(checked_examples),
            "score_projection_digest": projection["projection_digest"],
            "evidence_posture": "canonical_run_score_and_invocation_receipts_reverified",
            "private_task_plan_reverified_after_scoring": True,
            "historical_only": True,
            "current_truth": False,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
        return {**body, "evidence_digest": _digest(body)}

    def issue_score_support(self, *, run_id: str, run_digest: str,
            task_family_id: str, task_digest: str,
            condition_id: str) -> dict[str, Any]:
        """Issue support rows only after canonical run and evaluator recheck."""
        return self._score_support_packet(run_id=run_id,
            run_digest=run_digest, task_family_id=task_family_id,
            task_digest=task_digest, condition_id=condition_id)

    def verify_score_support(self, packet: Mapping[str, Any]) -> dict[str, Any]:
        """Reload the canonical owner and reject caller-edited support rows."""
        if (not isinstance(packet, Mapping)
                or packet.get("schema_version") != SCORED_TASK_SUPPORT_SCHEMA):
            raise ValueError(
                "history_support_evidence_score_packet_invalid")
        expected = self._score_support_packet(
            run_id=packet.get("source_run_id"),
            run_digest=packet.get("source_run_digest"),
            task_family_id=packet.get("task_family_id"),
            task_digest=packet.get("task_digest"),
            condition_id=packet.get("condition_id"))
        if dict(packet) != expected:
            raise ValueError(
                "history_support_evidence_score_packet_binding_invalid")
        return {
            "status": "canonical_scored_task_support_packet_reverified",
            "evidence_digest": expected["evidence_digest"],
            "score_projection_digest": expected["score_projection_digest"],
            "evaluator": expected["evaluator"],
            "example_count": len(expected["examples"]),
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }

    def verified_source_probe_inputs(self, packet: Mapping[str, Any], *,
            task_family_id: str,
            source_fact_id: str | None = None) -> tuple[int, ...]:
        """Return the full source-task input roster after owner revalidation."""
        if not isinstance(packet, Mapping):
            raise ValueError(
                "history_support_evidence_source_packet_invalid")
        if packet.get("schema_version") == BUNDLE_SCHEMA:
            self.verify_bundle(packet, task_family_id=task_family_id)
            source_packets = packet.get("source_packets")
        else:
            if source_fact_id is None:
                raise ValueError(
                    "history_support_evidence_source_fact_required")
            self.verify(packet, task_family_id=task_family_id,
                source_fact_id=source_fact_id)
            source_packets = [packet]
        if (not isinstance(source_packets, list) or not source_packets
                or any(not isinstance(row, Mapping)
                    for row in source_packets)):
            raise ValueError(
                "history_support_evidence_source_packet_roster_invalid")
        all_inputs: set[int] = set()
        for source in source_packets:
            fact_id = source.get("source_fact_id")
            if not isinstance(fact_id, str):
                raise ValueError(
                    "history_support_evidence_source_fact_invalid")
            record, _receipt = self._reload_record(
                source.get("source_record_id"),
                source.get("source_record_digest"))
            projection = self._reload_score_support(
                record, task_family_id, fact_id)
            inputs = projection.get("probe_inputs")
            if (projection.get("task_digest")
                    != source.get("source_task_digest")
                    or not isinstance(inputs, list) or not inputs
                    or any(type(value) is not int for value in inputs)
                    or len(inputs) != len(set(inputs))):
                raise ValueError(
                    "history_support_evidence_source_probe_inventory_invalid")
            all_inputs.update(inputs)
        return tuple(sorted(all_inputs))

    def issue(self, *, record_id: str, record_digest: str,
            task_family_id: str, source_fact_id: str) -> dict[str, Any]:
        """Reload both owners and issue one historical-only evidence packet."""
        record, receipt = self._reload_record(record_id, record_digest)
        score_support = self._reload_score_support(record, task_family_id,
            source_fact_id)
        return _build_evidence_packet(record=record, receipt=receipt,
            score_support=score_support, task_family_id=task_family_id,
            source_fact_id=source_fact_id)

    def issue_bundle(self, *, sources: list[Mapping[str, str]],
            task_family_id: str) -> dict[str, Any]:
        """Resolve multiple same-family records and bind their support as one.

        Repeated inputs are deduplicated only when all three observed fields
        agree. A conflicting repeated input fails closed.
        """
        if (not isinstance(sources, list) or not sources
                or len(sources) > 16):
            raise ValueError("history_support_evidence_bundle_sources_invalid")
        packets: list[dict[str, Any]] = []
        seen_sources: set[tuple[str, str, str]] = set()
        rows_by_input: dict[int, dict[str, Any]] = {}
        for source in sources:
            if (not isinstance(source, Mapping)
                    or set(source) != {"record_id", "record_digest",
                        "source_fact_id"}
                    or any(not isinstance(source.get(key), str)
                        or not source[key] for key in source)):
                raise ValueError("history_support_evidence_bundle_source_invalid")
            source_key = (source["record_id"], source["record_digest"],
                source["source_fact_id"])
            if source_key in seen_sources:
                raise ValueError("history_support_evidence_bundle_source_duplicate")
            seen_sources.add(source_key)
            packet = self.issue(record_id=source["record_id"],
                record_digest=source["record_digest"],
                task_family_id=task_family_id,
                source_fact_id=source["source_fact_id"])
            packets.append(packet)
            for row in packet["examples"]:
                prior = rows_by_input.get(row["probe_input"])
                if prior is not None and prior != row:
                    raise ValueError(
                        "history_support_evidence_bundle_input_conflict")
                rows_by_input[row["probe_input"]] = row
        examples = [rows_by_input[key] for key in sorted(rows_by_input)]
        body = {
            "schema_version": BUNDLE_SCHEMA,
            "task_family_id": task_family_id,
            "source_packets": packets,
            "source_packet_digests": [row["evidence_digest"]
                for row in packets],
            "examples": examples,
            "examples_digest": _digest(examples),
            "source_evidence_posture": "each_source_owner_reverified",
            "historical_only": True,
            "current_truth": False,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
        return {**body, "evidence_digest": _digest(body)}

    def verify_bundle(self, packet: Mapping[str, Any], *,
            task_family_id: str) -> dict[str, Any]:
        """Reload every source in a bundle and compare its full projection."""
        if (not isinstance(packet, Mapping)
                or packet.get("schema_version") != BUNDLE_SCHEMA
                or packet.get("task_family_id") != task_family_id):
            raise ValueError("history_support_evidence_bundle_invalid")
        source_packets = packet.get("source_packets")
        if not isinstance(source_packets, list) or not source_packets:
            raise ValueError("history_support_evidence_bundle_sources_invalid")
        sources: list[dict[str, str]] = []
        for source_packet in source_packets:
            if (not isinstance(source_packet, Mapping)
                    or source_packet.get("schema_version") != PACKET_SCHEMA):
                raise ValueError("history_support_evidence_bundle_source_invalid")
            sources.append({
                "record_id": source_packet.get("source_record_id"),
                "record_digest": source_packet.get("source_record_digest"),
                "source_fact_id": source_packet.get("source_fact_id"),
            })
        expected = self.issue_bundle(sources=sources,
            task_family_id=task_family_id)
        if dict(packet) != expected:
            raise ValueError("history_support_evidence_bundle_binding_invalid")
        return {
            "status": "history_support_evidence_bundle_reverified",
            "evidence_digest": expected["evidence_digest"],
            "source_packet_count": len(source_packets),
            "example_count": len(expected["examples"]),
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }

    def verify(self, packet: Mapping[str, Any], *, task_family_id: str,
            source_fact_id: str) -> dict[str, Any]:
        """Reload record, admission receipt, run, score, and invocation receipts."""
        if not isinstance(packet, Mapping):
            raise ValueError("history_support_evidence_packet_invalid")
        record_id = packet.get("source_record_id")
        record_digest = packet.get("source_record_digest")
        if not isinstance(record_id, str) or not isinstance(record_digest, str):
            raise ValueError("history_support_evidence_packet_identity_invalid")
        record, receipt = self._reload_record(record_id, record_digest)
        score_support = self._reload_score_support(record, task_family_id,
            source_fact_id)
        expected = _build_evidence_packet(record=record, receipt=receipt,
            score_support=score_support, task_family_id=task_family_id,
            source_fact_id=source_fact_id)
        if dict(packet) != expected:
            raise ValueError("history_support_evidence_packet_binding_invalid")
        return {
            "status": "history_support_evidence_reverified",
            "evidence_digest": expected["evidence_digest"],
            "example_count": len(expected["examples"]),
            "historical_only": True,
            "current_truth": False,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
