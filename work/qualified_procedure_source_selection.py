"""Deterministic, answer-free selection of independently qualified procedures.

This is an experimental workbench boundary. It revalidates source qualification
and, when applicability differs, an independently scored transfer receipt before
ranking candidates. It does not open answer keys, execute target probes, write
resident memory, or grant execution authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from fractions import Fraction
from typing import Any

from work.bounded_executable_procedure_composition import (
    MAX_COMPOSE_DEPTH,
    MAX_PROGRAM_NODES,
    REFERENCE_VERIFIER_ID,
    REFERENCE_VERIFIER_VERSION,
    SCHEMA as COMPOSITION_SEARCH_SCHEMA,
    _semantic_program as _composition_semantic_program,
    evaluate_program,
    qualify_composition_search_result,
    verify_composition_search_result,
    verify_qualified_executable_procedure,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.:-]{1,256}\Z")
_CONTEXT = re.compile(r"ctx_[0-9a-f]{64}\Z")
_SCHEMA = "sentientos.qualified_procedure_source_selection:v1"
_SCHEMA_V2 = "sentientos.qualified_procedure_source_selection:v2"
_SCHEMA_V3 = "sentientos.qualified_procedure_source_selection:v3"
_SCHEMA_V4 = "sentientos.qualified_procedure_source_selection:v4"
_SCHEMA_V5 = "sentientos.qualified_procedure_source_selection:v5"
_SCHEMA_V6 = "sentientos.qualified_procedure_source_selection:v6"


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _program_semantics(program: Mapping[str, Any]) -> dict[str, Any]:
    return _composition_semantic_program(program)


def _program_depth(program: Mapping[str, Any]) -> int:
    if program.get("node") == "primitive":
        return 0
    return 1 + max(_program_depth(program["inner"]),
        _program_depth(program["outer"]))


def _program_node_count(program: Mapping[str, Any]) -> int:
    if program.get("node") == "primitive":
        return 1
    return 1 + _program_node_count(program["inner"]) \
        + _program_node_count(program["outer"])


def _program_primitive_rule_count(program: Mapping[str, Any]) -> int:
    if program.get("node") == "primitive":
        return 1
    return (_program_primitive_rule_count(program["inner"])
        + _program_primitive_rule_count(program["outer"]))


def _primitive_program_nodes(program: Mapping[str, Any]):
    if program.get("node") == "primitive":
        yield program
        return
    yield from _primitive_program_nodes(program["inner"])
    yield from _primitive_program_nodes(program["outer"])


def _proof_matches(proof: Any, evidence_ref: Mapping[str, Any],
        bindings: Mapping[str, Any]) -> bool:
    return (isinstance(proof, Mapping)
        and set(proof) == {"evidence_id", "evidence_digest", "verified",
            "bindings"}
        and proof.get("evidence_id") == evidence_ref.get("evidence_id")
        and proof.get("evidence_digest") == evidence_ref.get("evidence_digest")
        and proof.get("verified") is True
        and proof.get("bindings") == dict(bindings))


def verify_source_selection_record_integrity(
        record: Mapping[str, Any]) -> dict[str, Any]:
    """Check the answer-free selection summary's shape, order, and digest.

    This does not reverify external receipts or prove that the candidate
    inventory was complete. Those checks must be repeated by the caller at
    the point where a selected procedure is considered for use.
    """
    schema = record.get("schema_version") if isinstance(record, Mapping) else None
    expected = {
        "schema_version", "target_task_digest", "target_task_family_id",
        "target_recurrence_context_id", "active_model_identity_digest",
        "candidate_count", "candidate_inventory_digest",
        "candidate_inventory_evidence_ref", "eligible_count",
        "rejected_count", "maximum_sources", "selected_sources",
        "answer_keys_accessed", "target_probes_executed",
        "resident_writeback_performed", "execution_authority", "authority",
        "selection_digest",
    }
    if schema == _SCHEMA_V2:
        expected.add("target_input_roster_digest")
    if schema in {_SCHEMA_V3, _SCHEMA_V4, _SCHEMA_V5, _SCHEMA_V6}:
        expected.add("source_candidate_records_scanned")
    if schema in {_SCHEMA_V5, _SCHEMA_V6}:
        expected.add("evidence_receipt_rechecks")
    if schema in {_SCHEMA_V2, _SCHEMA_V4, _SCHEMA_V6}:
        expected.add("target_input_roster_digest")
    if (not isinstance(record, Mapping) or set(record) != expected
            or not isinstance(schema, str)
            or schema not in {_SCHEMA, _SCHEMA_V2, _SCHEMA_V3, _SCHEMA_V4,
                _SCHEMA_V5, _SCHEMA_V6}
            or any(record.get(key) is not False for key in (
                "answer_keys_accessed", "target_probes_executed",
                "resident_writeback_performed", "execution_authority",
                "authority"))):
        raise ValueError("qualified_procedure_source_selection_record_invalid")
    semantic = {key: value for key, value in record.items()
        if key != "selection_digest"}
    if (not isinstance(record.get("selection_digest"), str)
            or _DIGEST.fullmatch(record["selection_digest"]) is None
            or record["selection_digest"] != _digest(semantic)
            or any(type(record.get(key)) is not int or record[key] < 0
                for key in ("candidate_count", "eligible_count", "rejected_count"))
            or record["candidate_count"] != record["eligible_count"]
                + record["rejected_count"]
            or (schema in {_SCHEMA_V3, _SCHEMA_V4, _SCHEMA_V5, _SCHEMA_V6}
                and record.get("source_candidate_records_scanned")
                    != 3 * record["candidate_count"])
            or (schema in {_SCHEMA_V5, _SCHEMA_V6}
                and (type(record.get("evidence_receipt_rechecks")) is not int
                    or record["evidence_receipt_rechecks"] < 1))
            or type(record.get("maximum_sources")) is not int
            or not 1 <= record["maximum_sources"] <= 10
            or not isinstance(record.get("selected_sources"), list)
            or len(record["selected_sources"])
                != min(record["eligible_count"], record["maximum_sources"])
            or not isinstance(record.get("candidate_inventory_digest"), str)
            or _DIGEST.fullmatch(record["candidate_inventory_digest"]) is None
            or (schema in {_SCHEMA_V2, _SCHEMA_V4, _SCHEMA_V6} and (
                not isinstance(record.get("target_input_roster_digest"), str)
                or _DIGEST.fullmatch(record["target_input_roster_digest"])
                    is None))
            or not isinstance(record.get("candidate_inventory_evidence_ref"),
                Mapping)
            or set(record["candidate_inventory_evidence_ref"])
                != {"evidence_id", "evidence_digest", "evidence_type"}
            or record["candidate_inventory_evidence_ref"].get("evidence_type")
                != "frozen_source_candidate_inventory"
            or not isinstance(record["candidate_inventory_evidence_ref"].get(
                "evidence_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                record["candidate_inventory_evidence_ref"]["evidence_id"])
                is None
            or not isinstance(record["candidate_inventory_evidence_ref"].get(
                "evidence_digest"), str)
            or _DIGEST.fullmatch(record["candidate_inventory_evidence_ref"][
                "evidence_digest"]) is None):
        raise ValueError("qualified_procedure_source_selection_record_invalid")
    rows = record["selected_sources"]
    for row in rows:
        if (not isinstance(row, Mapping)
                or set(row) != {"qualified_procedure_digest",
                    "source_acquisition_feedback_count",
                    "source_acquisition_evidence_digest",
                    "applicability_correct_count",
                    "applicability_scored_count",
                    "applicability_evidence_digest",
                    "applicability_evidence_kind"}
                or any(not isinstance(row.get(key), str)
                    or _DIGEST.fullmatch(row[key]) is None for key in (
                        "qualified_procedure_digest",
                        "source_acquisition_evidence_digest",
                        "applicability_evidence_digest"))
                or row.get("applicability_evidence_kind") not in {
                    "exact_scope_qualification", "cross_scope_transfer",
                    "cross_scope_transfer_cohort"}
                or type(row.get("source_acquisition_feedback_count")) is not int
                or row["source_acquisition_feedback_count"] < 0
                or type(row.get("applicability_correct_count")) is not int
                or type(row.get("applicability_scored_count")) is not int
                or row["applicability_scored_count"] < 1
                or not 0 <= row["applicability_correct_count"]
                    <= row["applicability_scored_count"]):
            raise ValueError("qualified_procedure_source_selection_row_invalid")
    if rows != sorted(rows, key=lambda row: (
            -Fraction(row["applicability_correct_count"],
                row["applicability_scored_count"]),
            row["source_acquisition_feedback_count"],
            row["qualified_procedure_digest"])):
        raise ValueError("qualified_procedure_source_selection_order_invalid")
    return {
        "schema_version":
            ("sentientos.qualified_procedure_source_selection_verification:v1"
                if schema == _SCHEMA else
                "sentientos.qualified_procedure_source_selection_verification:v2"),
        "selection_digest": record["selection_digest"],
        "record_integrity_verified": True,
        "external_evidence_reverified": False,
        "candidate_inventory_completeness_verified": False,
        "authority": False,
    }


def select_qualified_procedure_sources(*, candidates: Sequence[Mapping[str, Any]],
        target_task_digest: str, target_task_family_id: str,
        target_recurrence_context_id: str,
        active_model_identity_digest: str,
        source_qualification_verifier: Any,
        source_acquisition_evidence_verifier: Any,
        transfer_evidence_verifier: Any,
        candidate_inventory_evidence_ref: Mapping[str, Any],
        candidate_inventory_verifier: Any,
        maximum_sources: int = 10,
        target_input_roster_digest: str | None = None,
        transfer_disjointness_evidence_verifier: Any = None) -> dict[str, Any]:
    """Return a stable ranked inventory of sources eligible for one target.

    Each row has exactly ``procedure``, ``source_acquisition_feedback_count``,
    ``source_acquisition_evidence_ref``, and ``transfer_evidence_ref``. The
    source-cost verifier binds the count to an independent source receipt.
    V1 cross-family or cross-context candidates need a transfer receipt
    confirming independently scored accuracy for this exact target. When a
    frozen target input-roster digest is supplied, V2 additionally accepts an
    independently scored transfer cohort for the same target family/context,
    provided a separate receipt verifier proves its inputs disjoint from the
    complete target roster. No target answers are exposed.
    """
    if (not isinstance(candidates, Sequence)
            or isinstance(candidates, (str, bytes))
            or len(candidates) > 100
            or any(not isinstance(row, Mapping) for row in candidates)
            or not isinstance(target_task_digest, str)
            or _DIGEST.fullmatch(target_task_digest) is None
            or not isinstance(target_task_family_id, str)
            or _IDENTIFIER.fullmatch(target_task_family_id) is None
            or not isinstance(target_recurrence_context_id, str)
            or _CONTEXT.fullmatch(target_recurrence_context_id) is None
            or not isinstance(active_model_identity_digest, str)
            or _DIGEST.fullmatch(active_model_identity_digest) is None
            or not callable(source_qualification_verifier)
            or not callable(source_acquisition_evidence_verifier)
            or (transfer_evidence_verifier is not None
                and not callable(transfer_evidence_verifier))
            or not isinstance(candidate_inventory_evidence_ref, Mapping)
            or set(candidate_inventory_evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or candidate_inventory_evidence_ref.get("evidence_type")
                != "frozen_source_candidate_inventory"
            or not isinstance(candidate_inventory_evidence_ref.get("evidence_id"),
                str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                candidate_inventory_evidence_ref["evidence_id"]) is None
            or not isinstance(candidate_inventory_evidence_ref.get(
                "evidence_digest"), str)
            or _DIGEST.fullmatch(candidate_inventory_evidence_ref[
                "evidence_digest"]) is None
            or not callable(candidate_inventory_verifier)
            or type(maximum_sources) is not int
            or not 1 <= maximum_sources <= 10
            or (target_input_roster_digest is not None
                and (not isinstance(target_input_roster_digest, str)
                    or _DIGEST.fullmatch(target_input_roster_digest) is None))
            or (transfer_disjointness_evidence_verifier is not None
                and not callable(transfer_disjointness_evidence_verifier))):
        raise ValueError("qualified_procedure_source_selection_input_invalid")

    eligible: list[dict[str, Any]] = []
    seen: set[str] = set()
    inventory_rows: list[dict[str, Any]] = []
    rejected = 0
    # Bind the full supplied inventory before invoking any per-source evidence
    # verifier. Those callbacks may read private qualification or acquisition
    # receipts, so an incomplete or mismatched inventory must fail first.
    for row in candidates:
        if set(row) != {"procedure", "source_acquisition_feedback_count",
                "source_acquisition_evidence_ref", "transfer_evidence_ref"}:
            raise ValueError("qualified_procedure_source_row_invalid")
        procedure = row.get("procedure")
        feedback = row.get("source_acquisition_feedback_count")
        source_cost_ref = row.get("source_acquisition_evidence_ref")
        transfer_ref = row.get("transfer_evidence_ref")
        if (not isinstance(procedure, Mapping) or type(feedback) is not int
                or feedback < 0 or not isinstance(source_cost_ref, Mapping)
                or (transfer_ref is not None
                    and not isinstance(transfer_ref, Mapping))):
            raise ValueError("qualified_procedure_source_row_invalid")
        source_digest = procedure.get("qualified_procedure_digest")
        if (not isinstance(source_digest, str)
                or _DIGEST.fullmatch(source_digest) is None):
            raise ValueError("qualified_procedure_source_record_invalid")
        if source_digest in seen:
            raise ValueError("qualified_procedure_source_duplicate")
        seen.add(source_digest)
        inventory_rows.append({
            "qualified_procedure_digest": source_digest,
            "source_acquisition_feedback_count": feedback,
            "source_acquisition_evidence_ref_digest":
                _digest(dict(source_cost_ref)),
            "transfer_evidence_ref_digest": (None if transfer_ref is None
                else _digest(dict(transfer_ref))),
        })

    inventory_digest = _digest(sorted(inventory_rows,
        key=lambda item: item["qualified_procedure_digest"]))
    inventory_bindings = {
        "candidate_inventory_digest": inventory_digest,
        "candidate_count": len(candidates),
        "inventory_schema": "sentientos.qualified_procedure_source_inventory:v1",
    }
    inventory_proof = candidate_inventory_verifier(
        evidence_ref=dict(candidate_inventory_evidence_ref),
        expected_bindings=inventory_bindings)
    evidence_receipt_rechecks = 1
    if not _proof_matches(inventory_proof, candidate_inventory_evidence_ref,
            inventory_bindings):
        raise ValueError("qualified_procedure_source_inventory_unverified")

    for row in candidates:
        procedure = row.get("procedure")
        feedback = row.get("source_acquisition_feedback_count")
        source_cost_ref = row.get("source_acquisition_evidence_ref")
        transfer_ref = row.get("transfer_evidence_ref")
        source_digest = procedure.get("qualified_procedure_digest")
        if procedure.get("target_task_digest") == target_task_digest:
            rejected += 1
            continue
        if (procedure.get("active_model_identity_digest")
                != active_model_identity_digest):
            rejected += 1
            continue

        evidence_receipt_rechecks += 1
        verify_qualified_executable_procedure(procedure,
            evidence_verifier=source_qualification_verifier)
        if (set(source_cost_ref) != {"evidence_id", "evidence_digest",
                "evidence_type"}
                or source_cost_ref.get("evidence_type") not in {
                    "source_acquisition_feedback_ledger",
                    "verified_strategy_feedback_trace"}
                or not isinstance(source_cost_ref.get("evidence_id"), str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                    source_cost_ref["evidence_id"]) is None
                or not isinstance(source_cost_ref.get("evidence_digest"), str)
                or _DIGEST.fullmatch(source_cost_ref["evidence_digest"]) is None):
            rejected += 1
            continue
        cost_bindings = {
            "qualified_procedure_digest": source_digest,
            "source_task_digest": procedure["target_task_digest"],
            "source_task_family_id": procedure["target_task_family_id"],
            "source_recurrence_context_id":
                procedure["target_recurrence_context_id"],
            "active_model_identity_digest": active_model_identity_digest,
            "source_acquisition_feedback_count": feedback,
        }
        evidence_receipt_rechecks += 1
        cost_proof = source_acquisition_evidence_verifier(
            evidence_ref=dict(source_cost_ref), expected_bindings=cost_bindings)
        if not _proof_matches(cost_proof, source_cost_ref, cost_bindings):
            rejected += 1
            continue
        same_scope = (
            procedure.get("target_task_family_id") == target_task_family_id
            and procedure.get("target_recurrence_context_id")
                == target_recurrence_context_id)
        transfer_accuracy = (procedure["correct_count"],
            procedure["qualification_probe_count"])
        qualification_digest = procedure["qualification_evidence_ref"][
            "evidence_digest"]
        if same_scope and transfer_ref is not None:
            raise ValueError("qualified_procedure_unexpected_transfer_evidence")
        if not same_scope:
            if not callable(transfer_evidence_verifier):
                raise ValueError("qualified_procedure_transfer_verifier_required")
            if not isinstance(transfer_ref, Mapping):
                rejected += 1
                continue
            cohort_transfer = transfer_ref.get("evidence_type") == (
                "independent_procedure_transfer_cohort")
            expected_transfer_keys = ({"evidence_id", "evidence_digest",
                "evidence_type", "correct_count", "scored_count"}
                if not cohort_transfer else {"evidence_id", "evidence_digest",
                    "evidence_type", "transfer_cohort_digest",
                    "transfer_input_roster_digest", "disjointness_evidence_ref",
                    "correct_count", "scored_count"})
            if (set(transfer_ref) != expected_transfer_keys
                    or (not cohort_transfer and transfer_ref.get("evidence_type")
                        != "independent_procedure_transfer")
                    or not isinstance(transfer_ref.get("evidence_id"), str)
                    or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                        transfer_ref["evidence_id"]) is None
                    or not isinstance(transfer_ref.get("evidence_digest"), str)
                    or _DIGEST.fullmatch(transfer_ref["evidence_digest"]) is None
                    or type(transfer_ref.get("correct_count")) is not int
                    or type(transfer_ref.get("scored_count")) is not int
                    or transfer_ref["scored_count"] < 1
                    or not 0 <= transfer_ref["correct_count"]
                        <= transfer_ref["scored_count"]):
                rejected += 1
                continue
            if cohort_transfer:
                disjoint_ref = transfer_ref.get("disjointness_evidence_ref")
                if (target_input_roster_digest is None
                        or not callable(
                            transfer_disjointness_evidence_verifier)
                        or not isinstance(transfer_ref.get(
                            "transfer_cohort_digest"), str)
                        or _DIGEST.fullmatch(transfer_ref[
                            "transfer_cohort_digest"]) is None
                        or transfer_ref["transfer_cohort_digest"]
                            == target_task_digest
                        or not isinstance(transfer_ref.get(
                            "transfer_input_roster_digest"), str)
                        or _DIGEST.fullmatch(transfer_ref[
                            "transfer_input_roster_digest"]) is None
                        or transfer_ref["transfer_input_roster_digest"]
                            == target_input_roster_digest
                        or not isinstance(disjoint_ref, Mapping)
                        or set(disjoint_ref) != {"evidence_id",
                            "evidence_digest", "evidence_type"}
                        or disjoint_ref.get("evidence_type")
                            != "transfer_target_input_disjointness"
                        or not isinstance(disjoint_ref.get("evidence_id"), str)
                        or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                            disjoint_ref["evidence_id"]) is None
                        or not isinstance(disjoint_ref.get("evidence_digest"),
                            str)
                        or _DIGEST.fullmatch(disjoint_ref[
                            "evidence_digest"]) is None):
                    rejected += 1
                    continue
                bindings = {
                    "qualified_procedure_digest": source_digest,
                    "source_task_digest": procedure["target_task_digest"],
                    "source_task_family_id": procedure[
                        "target_task_family_id"],
                    "source_recurrence_context_id": procedure[
                        "target_recurrence_context_id"],
                    "transfer_cohort_digest": transfer_ref[
                        "transfer_cohort_digest"],
                    "transfer_input_roster_digest": transfer_ref[
                        "transfer_input_roster_digest"],
                    "target_task_family_id": target_task_family_id,
                    "target_recurrence_context_id": target_recurrence_context_id,
                    "target_input_roster_digest": target_input_roster_digest,
                    "active_model_identity_digest": active_model_identity_digest,
                    "correct_count": transfer_ref["correct_count"],
                    "scored_count": transfer_ref["scored_count"],
                    "answer_key_sealed": True,
                    "independent_scorer_required": True,
                }
            else:
                bindings = {
                    "qualified_procedure_digest": source_digest,
                    "target_task_digest": target_task_digest,
                    "source_task_family_id": procedure["target_task_family_id"],
                    "source_recurrence_context_id":
                        procedure["target_recurrence_context_id"],
                    "target_task_family_id": target_task_family_id,
                    "target_recurrence_context_id": target_recurrence_context_id,
                    "active_model_identity_digest": active_model_identity_digest,
                    "correct_count": transfer_ref["correct_count"],
                    "scored_count": transfer_ref["scored_count"],
                    "answer_key_sealed": True,
                    "independent_scorer_required": True,
                }
            evidence_receipt_rechecks += 1
            proof = transfer_evidence_verifier(evidence_ref=dict(transfer_ref),
                expected_bindings=bindings)
            if not _proof_matches(proof, transfer_ref, bindings):
                rejected += 1
                continue
            if cohort_transfer:
                disjoint_bindings = {
                    "transfer_cohort_digest": transfer_ref[
                        "transfer_cohort_digest"],
                    "transfer_input_roster_digest": transfer_ref[
                        "transfer_input_roster_digest"],
                    "target_task_digest": target_task_digest,
                    "target_input_roster_digest": target_input_roster_digest,
                    "target_roster_scope": "support_qualification_heldout",
                    "no_input_overlap": True,
                }
                evidence_receipt_rechecks += 1
                disjoint_proof = transfer_disjointness_evidence_verifier(
                    evidence_ref=dict(disjoint_ref),
                    expected_bindings=disjoint_bindings)
                if not _proof_matches(disjoint_proof, disjoint_ref,
                        disjoint_bindings):
                    rejected += 1
                    continue
            transfer_accuracy = (transfer_ref["correct_count"],
                transfer_ref["scored_count"])
        eligible.append({
            "qualified_procedure_digest": source_digest,
            "source_acquisition_feedback_count": feedback,
            "source_acquisition_evidence_digest":
                source_cost_ref["evidence_digest"],
            "applicability_correct_count": transfer_accuracy[0],
            "applicability_scored_count": transfer_accuracy[1],
            "applicability_evidence_digest": (qualification_digest
                if same_scope else transfer_ref["evidence_digest"]),
            "applicability_evidence_kind": ("exact_scope_qualification"
                if same_scope else ("cross_scope_transfer_cohort"
                    if isinstance(transfer_ref, Mapping)
                    and transfer_ref.get("evidence_type")
                        == "independent_procedure_transfer_cohort"
                    else "cross_scope_transfer")),
        })

    def rank_key(item: Mapping[str, Any]) -> tuple[Any, ...]:
        correct, scored = item["applicability_correct_count"], item[
            "applicability_scored_count"]
        return (-Fraction(correct, scored),
            item["source_acquisition_feedback_count"],
            item["qualified_procedure_digest"])

    eligible.sort(key=rank_key)
    selected = eligible[:maximum_sources]
    semantic = {
        "schema_version": (_SCHEMA_V5 if target_input_roster_digest is None
            else _SCHEMA_V6),
        "target_task_digest": target_task_digest,
        "target_task_family_id": target_task_family_id,
        "target_recurrence_context_id": target_recurrence_context_id,
        "active_model_identity_digest": active_model_identity_digest,
        "candidate_count": len(candidates),
        # Count the row-type guard, inventory-digest pass, and eligibility pass.
        "source_candidate_records_scanned": 3 * len(candidates),
        "evidence_receipt_rechecks": evidence_receipt_rechecks,
        "candidate_inventory_digest": inventory_digest,
        "candidate_inventory_evidence_ref":
            dict(candidate_inventory_evidence_ref),
        "eligible_count": len(eligible),
        "rejected_count": rejected,
        "maximum_sources": maximum_sources,
        "selected_sources": selected,
        "answer_keys_accessed": False,
        "target_probes_executed": False,
        "resident_writeback_performed": False,
        "execution_authority": False,
        "authority": False,
    }
    if target_input_roster_digest is not None:
        semantic["target_input_roster_digest"] = target_input_roster_digest
    return {**semantic, "selection_digest": _digest(semantic)}


def reverify_qualified_procedure_source_selection(*,
        record: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        source_qualification_verifier: Any,
        source_acquisition_evidence_verifier: Any,
        transfer_evidence_verifier: Any,
        candidate_inventory_verifier: Any,
        transfer_disjointness_evidence_verifier: Any = None) -> dict[str, Any]:
    """Replay selection against a supplied complete inventory and receipts.

    The caller supplies the inventory and an independent verifier bound to the
    frozen inventory receipt. This function reruns every applicable evidence
    gate and checks that the exact ranked result is reproducible from it.
    """
    verify_source_selection_record_integrity(record)
    expected = select_qualified_procedure_sources(
        candidates=candidates,
        target_task_digest=record["target_task_digest"],
        target_task_family_id=record["target_task_family_id"],
        target_recurrence_context_id=record["target_recurrence_context_id"],
        active_model_identity_digest=record["active_model_identity_digest"],
        source_qualification_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
        transfer_evidence_verifier=transfer_evidence_verifier,
        candidate_inventory_evidence_ref=record[
            "candidate_inventory_evidence_ref"],
        candidate_inventory_verifier=candidate_inventory_verifier,
        maximum_sources=record["maximum_sources"],
        target_input_roster_digest=record.get("target_input_roster_digest"),
        transfer_disjointness_evidence_verifier=(
            transfer_disjointness_evidence_verifier),
    )
    replayed_evidence_receipt_rechecks = expected[
        "evidence_receipt_rechecks"]
    if record["schema_version"] in {_SCHEMA, _SCHEMA_V2}:
        expected.pop("source_candidate_records_scanned")
        expected.pop("evidence_receipt_rechecks")
        expected["schema_version"] = record["schema_version"]
        expected["selection_digest"] = _digest({
            key: value for key, value in expected.items()
            if key != "selection_digest"})
    elif record["schema_version"] in {_SCHEMA_V3, _SCHEMA_V4}:
        expected.pop("evidence_receipt_rechecks")
        expected["schema_version"] = record["schema_version"]
        expected["selection_digest"] = _digest({
            key: value for key, value in expected.items()
            if key != "selection_digest"})
    if dict(record) != expected:
        raise ValueError("qualified_procedure_source_selection_replay_mismatch")
    verification_schema = {
        _SCHEMA: "sentientos.qualified_procedure_source_selection_reverification:v1",
        _SCHEMA_V2: "sentientos.qualified_procedure_source_selection_reverification:v2",
        _SCHEMA_V3: "sentientos.qualified_procedure_source_selection_reverification:v3",
        _SCHEMA_V4: "sentientos.qualified_procedure_source_selection_reverification:v4",
        _SCHEMA_V5: "sentientos.qualified_procedure_source_selection_reverification:v5",
        _SCHEMA_V6: "sentientos.qualified_procedure_source_selection_reverification:v6",
    }[record["schema_version"]]
    return {
        "schema_version": verification_schema,
        "selection_digest": record["selection_digest"],
        "evidence_receipt_rechecks": replayed_evidence_receipt_rechecks,
        "evidence_gates_replayed": True,
        "selection_reproduced_from_supplied_inventory": True,
        "frozen_inventory_binding_verified": True,
        "authority": False,
    }


def search_selected_qualified_procedure_compositions(*,
        selection_record: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        support_examples: Sequence[Mapping[str, Any]],
        source_qualification_verifier: Any,
        source_acquisition_evidence_verifier: Any,
        transfer_evidence_verifier: Any,
        candidate_inventory_verifier: Any,
        support_disjointness_evidence_ref: Mapping[str, Any],
        support_disjointness_verifier: Any,
        maximum_programs: int = 128,
        event_observer: Any = None,
        transfer_disjointness_evidence_verifier: Any = None) -> dict[str, Any]:
    """Search bounded ordered compositions from reverified selected procedures.

    This adapter replays source selection and evidence gates before searching
    the selected procedures. Sources may contain an already qualified bounded
    composition. Search examples are disclosed support observations, never
    held-out keys.
    An independent receipt must bind their commitment to the frozen source
    inventory and attest that the input roster is disjoint from prior source
    exposures.
    """
    selection_reverification = reverify_qualified_procedure_source_selection(
        record=selection_record,
        candidates=candidates,
        source_qualification_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
        transfer_evidence_verifier=transfer_evidence_verifier,
        candidate_inventory_verifier=candidate_inventory_verifier,
        transfer_disjointness_evidence_verifier=(
            transfer_disjointness_evidence_verifier),
    )
    if (not isinstance(support_examples, Sequence)
            or isinstance(support_examples, (str, bytes))
            or not 1 <= len(support_examples) <= 16
            or not isinstance(support_disjointness_evidence_ref, Mapping)
            or set(support_disjointness_evidence_ref) != {
                "evidence_id", "evidence_digest", "evidence_type"}
            or support_disjointness_evidence_ref.get("evidence_type")
                != "target_support_disjointness"
            or not isinstance(support_disjointness_evidence_ref.get(
                "evidence_id"), str)
            or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",
                support_disjointness_evidence_ref["evidence_id"]) is None
            or not isinstance(support_disjointness_evidence_ref.get(
                "evidence_digest"), str)
            or _DIGEST.fullmatch(support_disjointness_evidence_ref[
                "evidence_digest"]) is None
            or not callable(support_disjointness_verifier)
            or (event_observer is not None
                and not callable(event_observer))
            or type(maximum_programs) is not int
            or not 1 <= maximum_programs <= 128):
        raise ValueError("qualified_procedure_composition_input_invalid")

    procedure_by_digest = {
        row["procedure"]["qualified_procedure_digest"]: row["procedure"]
        for row in candidates
    }
    selected_digests = [row["qualified_procedure_digest"]
        for row in selection_record["selected_sources"]]
    if not selected_digests:
        raise ValueError("qualified_procedure_composition_selection_empty")
    source_program_candidates: list[tuple[str, dict[str, Any]]] = []
    for procedure_digest in selected_digests:
        procedure = procedure_by_digest[procedure_digest]
        program = procedure.get("program")
        if not isinstance(program, Mapping):
            raise ValueError("qualified_procedure_composition_source_program_invalid")
        evaluate_program(program, 0)
        source_program_candidates.append((procedure_digest, dict(program)))
    if len(set(selected_digests)) != len(selected_digests):
        raise ValueError("qualified_procedure_composition_duplicate_source")

    checked_support: list[dict[str, int]] = []
    support_inputs: set[int] = set()
    for row in support_examples:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_input", "observed_answer"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row["probe_input"] in support_inputs):
            raise ValueError("qualified_procedure_composition_support_invalid")
        support_inputs.add(row["probe_input"])
        checked_support.append({"probe_input": row["probe_input"],
            "observed_answer": row["observed_answer"]})

    support_input_digests = [_digest({"probe_input": row["probe_input"]})
        for row in checked_support]
    support_bindings = {
        "selection_digest": selection_record["selection_digest"],
        "candidate_inventory_digest":
            selection_record["candidate_inventory_digest"],
        "target_task_digest": selection_record["target_task_digest"],
        "support_input_commitment_digest": _digest(sorted(
            support_input_digests)),
        "support_input_count": len(checked_support),
        "disjoint_from_all_source_exposures": True,
    }
    if selection_record["schema_version"] in {
            _SCHEMA_V2, _SCHEMA_V4, _SCHEMA_V6}:
        support_bindings["target_input_roster_digest"] = selection_record[
            "target_input_roster_digest"]
    support_proof = support_disjointness_verifier(
        evidence_ref=dict(support_disjointness_evidence_ref),
        expected_bindings=support_bindings)
    if not _proof_matches(support_proof, support_disjointness_evidence_ref,
            support_bindings):
        raise ValueError("qualified_procedure_composition_support_overlap")

    # Capture the evaluator labels only after the independent disjointness
    # receipt has passed. Store digests, never answer values, in the observer.
    if event_observer is not None:
        recurrence_context_id = selection_record[
            "target_recurrence_context_id"]
        for feedback_index, row in enumerate(checked_support):
            event_observer("source_feedback_label", {
                "feedback_index": feedback_index,
                "input_digest": support_input_digests[feedback_index],
                "expected_output_digest": _digest({
                    "observed_answer": row["observed_answer"]}),
                "recurrence_context_id": recurrence_context_id,
            })

    source_programs = [program for _, program in source_program_candidates]
    source_groups: dict[bytes, list[dict[str, Any]]] = {}
    for program in source_programs:
        source_groups.setdefault(_canonical(_program_semantics(program)),
            []).append(program)
    pair_groups: dict[bytes, dict[bytes, dict[str, Any]]] = {}
    lineage_pair_count = 0
    pair_index = 0
    for inner_variants in source_groups.values():
        for outer_variants in source_groups.values():
            inner, outer = inner_variants[0], outer_variants[0]
            if event_observer is not None:
                event_observer("pair_evaluation", {
                    "pair_index": pair_index,
                    "first_skill_digest": _digest(inner),
                    "second_skill_digest": _digest(outer),
                })
            pair_index += 1
            if (1 + max(_program_depth(inner), _program_depth(outer))
                    <= MAX_COMPOSE_DEPTH
                    and 1 + _program_node_count(inner)
                        + _program_node_count(outer) <= MAX_PROGRAM_NODES):
                semantic_key = _canonical(_program_semantics({
                    "node": "compose", "inner": inner, "outer": outer}))
                variants = pair_groups.setdefault(semantic_key, {})
                for inner_lineage in inner_variants:
                    for outer_lineage in outer_variants:
                        program = {"node": "compose",
                            "inner": inner_lineage, "outer": outer_lineage}
                        variants[_canonical(program)] = program
                lineage_pair_count += len(inner_variants) * len(outer_variants)
    search_count = len(source_groups) + len(pair_groups)
    lineage_search_count = len(source_programs) + lineage_pair_count
    primitive_rules: dict[bytes, str] = {}
    for program in source_programs:
        for leaf in _primitive_program_nodes(program):
            primitive_rules.setdefault(_canonical(dict(leaf["rule"])),
                leaf["source_candidate_digest"])
    primitive_source_digests = [primitive_rules[key]
        for key in sorted(primitive_rules)]
    programs: dict[bytes, dict[bytes, dict[str, Any]]] = {}
    if search_count <= maximum_programs:
        for source_semantic_key, source_variants in source_groups.items():
            source_lineages: dict[bytes, dict[str, Any]] = (
                programs.setdefault(source_semantic_key, {}))
            for source_program in source_variants:
                source_lineages[_canonical(source_program)] = source_program
        for pair_semantic_key, pair_lineages in pair_groups.items():
            programs.setdefault(pair_semantic_key, {}).update(pair_lineages)
    fits: list[dict[str, Any]] = []
    primitive_rule_executions = 0
    if search_count <= maximum_programs:
        for key in sorted(programs):
            program = programs[key][sorted(programs[key])[0]]
            primitive_rule_executions += (
                _program_primitive_rule_count(program)
                * len(checked_support))
            predictions = []
            candidate_digest = _digest(program)
            for feedback_index, row in enumerate(checked_support):
                predictions.append(evaluate_program(
                    program, row["probe_input"]))
                if event_observer is not None:
                    event_observer("candidate_example_evaluation", {
                        "candidate_digest": candidate_digest,
                        "feedback_index": feedback_index,
                    })
            if all(prediction == row["observed_answer"]
                    for prediction, row in zip(predictions, checked_support)):
                fits.append({"program": program,
                    "program_digest": _digest(program),
                    "program_semantic_digest": _digest(
                        _program_semantics(program)),
                    "support_prediction_digest": _digest(predictions)})
    fit_by_semantics = {fit["program_semantic_digest"]: fit for fit in fits}
    fit_lineages = []
    for semantic_key in sorted(programs):
        semantic_digest = _digest(json.loads(
            semantic_key.decode("utf-8")))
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
    status = ("search_budget_exceeded" if search_count > maximum_programs else
        "no_support_fit" if not fits else
        "unique_support_fit" if len(fits) == 1 else "ambiguous_support_fit")
    search_semantic = {
        "schema_version": COMPOSITION_SEARCH_SCHEMA,
        "status": status,
        "reference_interpreter_id": REFERENCE_VERIFIER_ID,
        "reference_interpreter_version": REFERENCE_VERIFIER_VERSION,
        "source_candidate_inventory_digests": sorted(selected_digests),
        "unique_primitive_source_digests": primitive_source_digests,
        "source_candidate_count": len(selected_digests),
        "unique_primitive_count": len(primitive_source_digests),
        "maximum_programs": maximum_programs,
        "full_search_program_count": search_count,
        "lineage_program_count": (lineage_search_count
            if search_count > maximum_programs
            else sum(len(variants) for variants in programs.values())),
        "evaluated_program_count": len(programs),
        "candidate_example_executions": len(programs) * len(checked_support),
        "primitive_rule_executions": primitive_rule_executions,
        "support_fit_count": None if status == "search_budget_exceeded"
            else len(fits),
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
    }
    bounded_search_result = {**search_semantic,
        "search_digest": _digest(search_semantic)}
    verify_composition_search_result(bounded_search_result)
    body = {
        "schema_version": "sentientos.selected_qualified_procedure_composition_search:v7",
        "selection_digest": selection_record["selection_digest"],
        "target_task_digest": selection_record["target_task_digest"],
        "target_task_family_id": selection_record["target_task_family_id"],
        "target_recurrence_context_id":
            selection_record["target_recurrence_context_id"],
        "active_model_identity_digest":
            selection_record["active_model_identity_digest"],
        "selected_source_procedure_digests": selected_digests,
        "support_disjointness_evidence_ref":
            dict(support_disjointness_evidence_ref),
        "bounded_search_result": bounded_search_result,
        "unique_primitive_count": len(primitive_source_digests),
        "maximum_programs": maximum_programs,
        "full_search_program_count": search_count,
        "lineage_program_count": (lineage_search_count
            if search_count > maximum_programs
            else sum(len(variants) for variants in programs.values())),
        "evaluated_program_count": len(programs),
        "pair_evaluations": len(source_groups) ** 2,
        # Reverification scans candidate rows twice during selection, then
        # this search builds its digest-to-procedure lookup once.
        "source_candidate_records_scanned": (
            selection_record.get("source_candidate_records_scanned",
                3 * len(candidates)) + len(candidates)),
        "evidence_receipt_rechecks": (
            selection_reverification["evidence_receipt_rechecks"] + 1),
        "candidate_example_executions": len(programs) * len(checked_support),
        "primitive_rule_executions": primitive_rule_executions,
        "support_input_digests": support_input_digests,
        "status": status,
        "support_fit_count": None if status == "search_budget_exceeded"
            else len(fits),
        "support_fit_programs": fits,
        "support_fit_lineage_programs": fit_lineages,
        "source_selection_reverified": True,
        "target_probes_executed": False,
        "answer_keys_accessed": False,
        "resident_writeback_performed": False,
        "execution_authority": False,
        "authority": False,
    }
    return {**body, "search_digest": _digest(body)}


def qualify_selected_procedure_composition_search(*,
        search_record: Mapping[str, Any],
        selection_record: Mapping[str, Any],
        candidates: Sequence[Mapping[str, Any]],
        support_examples: Sequence[Mapping[str, Any]],
        source_qualification_verifier: Any,
        source_acquisition_evidence_verifier: Any,
        transfer_evidence_verifier: Any,
        candidate_inventory_verifier: Any,
        support_disjointness_evidence_ref: Mapping[str, Any],
        support_disjointness_verifier: Any,
        target_task_digest: str,
        target_task_family_id: str,
        target_recurrence_context_id: str,
        target_recurrence_context_status: str,
        active_model_identity_digest: str,
        qualification_probe_inputs: Sequence[int],
        prior_exposed_probe_input_digests: Sequence[str],
        correct_count: int,
        wrong_count: int,
        abstained_count: int,
        qualification_evidence_ref: Mapping[str, Any],
        evidence_verifier: Any,
        maximum_programs: int = 128,
        transfer_disjointness_evidence_verifier: Any = None) -> dict[str, Any]:
    """Independently qualify a unique fit with its source-selection lineage.

    Search and source-selection evidence are replayed before scoring is
    accepted. The qualification receipt must bind the selection digest, so a
    later source verifier can recheck the exact inventory lineage.
    """
    expected_search = search_selected_qualified_procedure_compositions(
        selection_record=selection_record,
        candidates=candidates,
        support_examples=support_examples,
        source_qualification_verifier=source_qualification_verifier,
        source_acquisition_evidence_verifier=
            source_acquisition_evidence_verifier,
        transfer_evidence_verifier=transfer_evidence_verifier,
        candidate_inventory_verifier=candidate_inventory_verifier,
        support_disjointness_evidence_ref=
            support_disjointness_evidence_ref,
        support_disjointness_verifier=support_disjointness_verifier,
        maximum_programs=maximum_programs,
        transfer_disjointness_evidence_verifier=(
            transfer_disjointness_evidence_verifier),
    )
    if (not isinstance(search_record, Mapping)
            or dict(search_record) != expected_search):
        raise ValueError("qualified_procedure_composition_search_replay_mismatch")
    if (target_task_digest != selection_record["target_task_digest"]
            or target_task_family_id != selection_record["target_task_family_id"]
            or target_recurrence_context_id
                != selection_record["target_recurrence_context_id"]
            or active_model_identity_digest
                != selection_record["active_model_identity_digest"]):
        raise ValueError("qualified_procedure_composition_target_binding_mismatch")
    return qualify_composition_search_result(
        search_result=search_record["bounded_search_result"],
        target_task_digest=target_task_digest,
        target_task_family_id=target_task_family_id,
        target_recurrence_context_id=target_recurrence_context_id,
        target_recurrence_context_status=target_recurrence_context_status,
        active_model_identity_digest=active_model_identity_digest,
        qualification_probe_inputs=qualification_probe_inputs,
        prior_exposed_probe_input_digests=prior_exposed_probe_input_digests,
        correct_count=correct_count,
        wrong_count=wrong_count,
        abstained_count=abstained_count,
        qualification_evidence_ref=qualification_evidence_ref,
        evidence_verifier=evidence_verifier,
        source_selection_digest=selection_record["selection_digest"],
    )
