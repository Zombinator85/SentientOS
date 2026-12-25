from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.bounded_executable_procedure_composition import (
    MAX_PROGRAM_NODES,
    _semantic_program,
    evaluate_program,
    qualify_composition_search_result,
    search_compositions,
    verify_qualified_executable_procedure,
)
from work.cumulative_procedure_generation import (
    qualify_and_append_composition_generation,
    reverify_cumulative_procedure_generation,
    run_cumulative_procedure_generation_chain,
    reverify_cumulative_procedure_generation_chain,
)
from sentientos.durable_learning_cost_ledger import (
    cumulative_procedure_generation_chain_cost_observations,
)
from work.executable_developmental_candidate import AFFINE_FAMILY, induce
from work.qualified_procedure_archive import (
    append_qualified_procedure_archive,
    create_qualified_procedure_archive,
    persist_qualified_procedure_archive,
    qualified_procedure_archive_source_rows,
    verify_qualified_procedure_archive,
)
from work.qualified_procedure_history_selection import (
    select_qualified_procedure_by_acquisition_history,
)
from work.qualified_procedure_source_selection import (
    reverify_qualified_procedure_source_selection,
    qualify_selected_procedure_composition_search,
    search_selected_qualified_procedure_compositions,
    select_qualified_procedure_sources,
    verify_source_selection_record_integrity,
)
from work.support_fit_history_selection import (
    build_history_selected_support_fit_attempt_receipt_bundle,
    run_history_selected_support_fit_attempt,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    build_strategy_feedback_trace_receipt,
    build_strategy_execution_receipt,
)
from work.strategy_feedback_trace_contract import (
    StrategyFeedbackEventCapture,
    verify_strategy_feedback_event_capture_payload,
)


pytestmark = pytest.mark.no_legacy_skip

_MODEL = "sha256:" + "c" * 64
_CONTEXT = "ctx_" + "b" * 64
_INVENTORY_REF = {
    "evidence_id": "source-inventory-v1",
    "evidence_digest": "sha256:" + "e" * 64,
    "evidence_type": "frozen_source_candidate_inventory",
}


def _candidate(multiplier: int, offset: int, index: int) -> dict:
    support = [
        {"probe_input": value,
            "observed_answer": multiplier * value + offset,
            "evaluator_correct": True}
        for value in (0, 2)]
    task_digest = "sha256:" + hashlib.sha256(
        f"task-{index}".encode()).hexdigest()
    return induce({
        "schema_version": "sentientos.executable_candidate_induction_request:v1",
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
        "target_probes_included": True,
        "task_descriptor": {
            "task_family_id": AFFINE_FAMILY,
            "task_digest": task_digest,
            "probe_inputs": [100, 101],
        },
        "target_support_examples": support,
    })["candidate"]


def _qualified(index: int, *, task_digest: str | None = None,
        family: str = AFFINE_FAMILY, context: str = _CONTEXT,
        model: str = _MODEL, multiplier: int = 3, offset: int = 4) -> dict:
    search = search_compositions(
        source_candidates=[_candidate(multiplier, offset, index)],
        support_examples=[
            {"probe_input": 1,
                "observed_answer": multiplier + offset},
            {"probe_input": 2,
                "observed_answer": 2 * multiplier + offset},
        ],
    )
    evidence_ref = {
        "evidence_id": f"qual-{index}",
        "evidence_digest": "sha256:" + format(index, "064x"),
        "evidence_type": "independent_procedure_qualification",
    }
    return qualify_composition_search_result(
        search_result=search,
        target_task_digest=task_digest or "sha256:" + format(index + 100, "064x"),
        target_task_family_id=family,
        target_recurrence_context_id=context,
        target_recurrence_context_status="stable",
        active_model_identity_digest=model,
        qualification_probe_inputs=list(range(200 + index * 20,
            212 + index * 20)),
        prior_exposed_probe_input_digests=search["support_input_digests"],
        correct_count=12, wrong_count=0, abstained_count=0,
        qualification_evidence_ref=evidence_ref,
        evidence_verifier=lambda *, evidence_ref, expected_bindings: {
            "evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True,
            "bindings": expected_bindings,
        },
    )


def _row(procedure: dict, feedback: int, index: int,
        transfer_ref: dict | None = None) -> dict:
    return {
        "procedure": procedure,
        "source_acquisition_feedback_count": feedback,
        "source_acquisition_evidence_ref": {
            "evidence_id": f"acquisition-{index}",
            "evidence_digest": "sha256:" + format(index + 300, "064x"),
            "evidence_type": "source_acquisition_feedback_ledger",
        },
        "transfer_evidence_ref": transfer_ref,
    }


def _verify(*, evidence_ref, expected_bindings):
    return {
        "evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True,
        "bindings": expected_bindings,
    }


def _select(candidates: list[dict], *, target_digest: str,
        transfer_verifier=_verify,
        inventory_ref: dict = _INVENTORY_REF,
        target_input_roster_digest: str | None = None,
        transfer_disjointness_verifier=None,
        evidence_verifier=_verify) -> dict:
    return select_qualified_procedure_sources(
        candidates=candidates,
        target_task_digest=target_digest,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id=_CONTEXT,
        active_model_identity_digest=_MODEL,
        source_qualification_verifier=evidence_verifier,
        source_acquisition_evidence_verifier=evidence_verifier,
        transfer_evidence_verifier=transfer_verifier,
        candidate_inventory_evidence_ref=inventory_ref,
        candidate_inventory_verifier=evidence_verifier,
        target_input_roster_digest=target_input_roster_digest,
        transfer_disjointness_evidence_verifier=(
            transfer_disjointness_verifier),
    )


def test_selection_rechecks_receipts_rejects_same_task_and_ranks_feedback() -> None:
    target_digest = "sha256:" + "f" * 64
    expensive = _qualified(1)
    cheap = _qualified(2)
    same_task = _qualified(3, task_digest=target_digest)
    wrong_model = _qualified(4, model="sha256:" + "d" * 64)
    rows = [
        _row(expensive, 8, 1),
        _row(same_task, 1, 3),
        _row(wrong_model, 1, 4),
        _row(cheap, 3, 2),
    ]

    selection = _select(rows, target_digest=target_digest)

    assert selection["eligible_count"] == 2
    assert selection["rejected_count"] == 2
    assert [row["qualified_procedure_digest"]
        for row in selection["selected_sources"]] == [
            cheap["qualified_procedure_digest"],
            expensive["qualified_procedure_digest"],
        ]
    assert selection["answer_keys_accessed"] is False
    assert selection["target_probes_executed"] is False
    assert selection["resident_writeback_performed"] is False
    assert selection["authority"] is False
    assert verify_source_selection_record_integrity(selection)[
        "record_integrity_verified"] is True
    replay = reverify_qualified_procedure_source_selection(
        record=selection,
        candidates=rows,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
    )
    assert replay["selection_reproduced_from_supplied_inventory"] is True
    assert replay["frozen_inventory_binding_verified"] is True


def test_selection_rejects_inventory_before_opening_source_receipts() -> None:
    procedure = _qualified(31)
    rows = [_row(procedure, 2, 31)]
    calls: list[str] = []

    def reject_inventory(*, evidence_ref, expected_bindings):
        calls.append("inventory")
        return {
            "evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": False,
            "bindings": expected_bindings,
        }

    def source_verifier(*, evidence_ref, expected_bindings):
        calls.append("source")
        return _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    with pytest.raises(ValueError,
            match="qualified_procedure_source_inventory_unverified"):
        select_qualified_procedure_sources(
            candidates=rows,
            target_task_digest="sha256:" + "f" * 64,
            target_task_family_id=AFFINE_FAMILY,
            target_recurrence_context_id=_CONTEXT,
            active_model_identity_digest=_MODEL,
            source_qualification_verifier=source_verifier,
            source_acquisition_evidence_verifier=source_verifier,
            transfer_evidence_verifier=_verify,
            candidate_inventory_evidence_ref=_INVENTORY_REF,
            candidate_inventory_verifier=reject_inventory,
        )

    assert calls == ["inventory"]


def test_cross_scope_candidate_requires_verified_target_bound_transfer() -> None:
    target_digest = "sha256:" + "f" * 64
    local = _qualified(5)
    remote = _qualified(6, family="integer_modular_residue_classification",
        context="ctx_" + "a" * 64)
    transfer_ref = {
        "evidence_id": "transfer-6",
        "evidence_digest": "sha256:" + "7" * 64,
        "evidence_type": "independent_procedure_transfer",
        "correct_count": 3,
        "scored_count": 4,
    }
    rows = [_row(remote, 1, 6, transfer_ref), _row(local, 9, 5)]

    def reject_transfer(*, evidence_ref, expected_bindings):
        proof = _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "target_task_digest": "sha256:" + "0" * 64}
        return proof

    selection = _select(rows, target_digest=target_digest,
        transfer_verifier=reject_transfer)

    assert selection["eligible_count"] == 1
    assert selection["rejected_count"] == 1
    assert selection["selected_sources"][0]["qualified_procedure_digest"] == (
        local["qualified_procedure_digest"])


def test_verified_transfer_accuracy_ranks_after_perfect_exact_scope() -> None:
    target_digest = "sha256:" + "f" * 64
    local = _qualified(9)
    remote = _qualified(10, family="integer_modular_residue_classification",
        context="ctx_" + "a" * 64)
    transfer_ref = {
        "evidence_id": "transfer-10",
        "evidence_digest": "sha256:" + "1" * 64,
        "evidence_type": "independent_procedure_transfer",
        "correct_count": 3,
        "scored_count": 4,
    }
    selection = _select([
        _row(remote, 1, 10, transfer_ref),
        _row(local, 8, 9),
    ], target_digest=target_digest)

    assert selection["eligible_count"] == 2
    assert selection["selected_sources"][0]["qualified_procedure_digest"] == (
        local["qualified_procedure_digest"])
    assert selection["selected_sources"][1]["qualified_procedure_digest"] == (
        remote["qualified_procedure_digest"])
    assert selection["selected_sources"][1]["applicability_correct_count"] == 3
    assert selection["selected_sources"][1]["applicability_scored_count"] == 4
    assert selection["selected_sources"][1]["applicability_evidence_kind"] == (
        "cross_scope_transfer")
    assert selection["selected_sources"][0]["applicability_evidence_kind"] == (
        "exact_scope_qualification")


def test_prior_transfer_cohort_selects_and_replays_before_target_feedback() -> None:
    target_digest = "sha256:" + "f" * 64
    target_roster = "sha256:" + "9" * 64
    source = _qualified(101, family="integer_modular_residue_classification",
        context="ctx_" + "a" * 64)
    transfer_ref = {
        "evidence_id": "transfer-cohort-101",
        "evidence_digest": "sha256:" + "1" * 64,
        "evidence_type": "independent_procedure_transfer_cohort",
        "transfer_cohort_digest": "sha256:" + "2" * 64,
        "transfer_input_roster_digest": "sha256:" + "3" * 64,
        "disjointness_evidence_ref": {
            "evidence_id": "transfer-disjointness-101",
            "evidence_digest": "sha256:" + "4" * 64,
            "evidence_type": "transfer_target_input_disjointness",
        },
        "correct_count": 9,
        "scored_count": 10,
    }
    rows = [_row(source, 2, 101, transfer_ref)]
    selection = _select(rows, target_digest=target_digest,
        target_input_roster_digest=target_roster,
        transfer_disjointness_verifier=_verify)

    assert selection["schema_version"] == (
        "sentientos.qualified_procedure_source_selection:v6")
    assert selection["source_candidate_records_scanned"] == 3 * len(rows)
    assert selection["selected_sources"][0]["applicability_evidence_kind"] == (
        "cross_scope_transfer_cohort")
    assert selection["target_task_digest"] == target_digest
    assert selection["target_input_roster_digest"] == target_roster
    replay = reverify_qualified_procedure_source_selection(
        record=selection,
        candidates=rows,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        transfer_disjointness_evidence_verifier=_verify,
    )
    assert replay["selection_reproduced_from_supplied_inventory"] is True

    def falsely_claim_overlap_check(*, evidence_ref, expected_bindings):
        proof = _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings, "no_input_overlap": False}
        return proof

    rejected = _select(rows, target_digest=target_digest,
        target_input_roster_digest=target_roster,
        transfer_disjointness_verifier=falsely_claim_overlap_check)
    assert rejected["eligible_count"] == 0
    assert rejected["rejected_count"] == 1

    search = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=[
            {"probe_input": 1, "observed_answer": 25},
            {"probe_input": 2, "observed_answer": 34},
        ],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "target-support-101",
            "evidence_digest": "sha256:" + "5" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
        transfer_disjointness_evidence_verifier=_verify,
    )
    assert search["status"] == "unique_support_fit"
    assert search["source_selection_reverified"] is True
    assert search["source_candidate_records_scanned"] == 4 * len(rows)
    assert search["evidence_receipt_rechecks"] == (
        selection["evidence_receipt_rechecks"] + 1)
    qualified = qualify_selected_procedure_composition_search(
        search_record=search,
        selection_record=selection,
        candidates=rows,
        support_examples=[
            {"probe_input": 1, "observed_answer": 25},
            {"probe_input": 2, "observed_answer": 34},
        ],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "target-support-101",
            "evidence_digest": "sha256:" + "5" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
        target_task_digest=target_digest,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id=_CONTEXT,
        target_recurrence_context_status="stable",
        active_model_identity_digest=_MODEL,
        qualification_probe_inputs=list(range(4000, 4012)),
        prior_exposed_probe_input_digests=search["support_input_digests"],
        correct_count=12,
        wrong_count=0,
        abstained_count=0,
        qualification_evidence_ref={
            "evidence_id": "target-qualification-101",
            "evidence_digest": "sha256:" + "a" * 64,
            "evidence_type": "independent_procedure_qualification",
        },
        evidence_verifier=_verify,
        transfer_disjointness_evidence_verifier=_verify,
    )
    assert qualified["source_selection_digest"] == selection[
        "selection_digest"]


def test_prior_transfer_cohort_rejects_missing_disjointness_verifier() -> None:
    source = _qualified(102, family="integer_modular_residue_classification",
        context="ctx_" + "a" * 64)
    transfer_ref = {
        "evidence_id": "transfer-cohort-102",
        "evidence_digest": "sha256:" + "6" * 64,
        "evidence_type": "independent_procedure_transfer_cohort",
        "transfer_cohort_digest": "sha256:" + "7" * 64,
        "transfer_input_roster_digest": "sha256:" + "8" * 64,
        "disjointness_evidence_ref": {
            "evidence_id": "transfer-disjointness-102",
            "evidence_digest": "sha256:" + "9" * 64,
            "evidence_type": "transfer_target_input_disjointness",
        },
        "correct_count": 1,
        "scored_count": 2,
    }
    selection = _select([_row(source, 2, 102, transfer_ref)],
        target_digest="sha256:" + "f" * 64,
        target_input_roster_digest="sha256:" + "a" * 64)
    assert selection["eligible_count"] == 0
    assert selection["rejected_count"] == 1


def test_selection_integrity_rejects_tampered_order_or_counts() -> None:
    target_digest = "sha256:" + "f" * 64
    first, second = _qualified(7), _qualified(8)
    selection = _select([_row(first, 2, 7), _row(second, 4, 8)],
        target_digest=target_digest)

    tampered = dict(selection)
    tampered["rejected_count"] = 1
    with pytest.raises(ValueError,
            match="qualified_procedure_source_selection_record_invalid"):
        verify_source_selection_record_integrity(tampered)


def test_reverified_selected_primitives_feed_bounded_composition_search() -> None:
    target_digest = "sha256:" + "f" * 64
    inner = _qualified(11, multiplier=3, offset=4)
    outer = _qualified(12, multiplier=2, offset=1)
    rows = [_row(inner, 4, 11), _row(outer, 5, 12)]
    selection = _select(rows, target_digest=target_digest)

    result = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=[
            {"probe_input": 10, "observed_answer": 69},
            {"probe_input": 11, "observed_answer": 75},
        ],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "target-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
    )

    assert result["status"] == "unique_support_fit"
    assert result["selection_digest"] == selection["selection_digest"]
    assert result["source_selection_reverified"] is True
    assert result["target_probes_executed"] is False
    assert result["answer_keys_accessed"] is False
    assert result["resident_writeback_performed"] is False
    assert result["authority"] is False
    program = result["support_fit_programs"][0]["program"]
    assert program["node"] == "compose"
    assert evaluate_program(program, 3) == 27


def test_selected_equivalent_sources_keep_distinct_fit_lineages() -> None:
    target_digest = "sha256:" + "f" * 64
    first = _qualified(71, multiplier=2, offset=1)
    second = _qualified(72, multiplier=3, offset=2)
    rows = [_row(first, 2, 71), _row(second, 3, 72)]
    selection = _select(rows, target_digest=target_digest)

    result = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=[
            {"probe_input": 1, "observed_answer": 11},
            {"probe_input": 2, "observed_answer": 17},
        ],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "equivalent-source-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
    )

    search = result["bounded_search_result"]
    assert search["status"] == "unique_support_fit"
    assert search["source_candidate_count"] == 2
    assert search["unique_primitive_count"] == 2
    assert search["full_search_program_count"] == 5
    assert search["lineage_program_count"] == 6
    assert search["evaluated_program_count"] == 5
    assert result["pair_evaluations"] == 4
    assert search["support_fit_count"] == 1
    assert len(search["support_fit_programs"]) == 1
    assert len(search["support_fit_lineage_programs"]) == 2
    assert {row["program"]["inner"]["source_candidate_digest"]
        for row in search["support_fit_lineage_programs"]} == {
            first["source_candidate_digests"][0],
            second["source_candidate_digests"][0]}


def test_pair_evaluations_count_unique_source_semantic_pairs() -> None:
    first = _qualified(75, multiplier=2, offset=1)
    second = _qualified(76, multiplier=2, offset=1)
    rows = [_row(first, 2, 75), _row(second, 3, 76)]
    selection = _select(rows, target_digest="sha256:" + "f" * 64)

    result = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=[{"probe_input": 1, "observed_answer": 3}],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "equivalent-source-pair-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
    )

    assert len(result["selected_source_procedure_digests"]) == 2
    assert result["pair_evaluations"] == 1


def test_composition_search_captures_feedback_and_work_from_actual_loops() -> None:
    rows = [
        _row(_qualified(81, multiplier=2, offset=1), 2, 81),
        _row(_qualified(82, multiplier=3, offset=2), 3, 82),
    ]
    support_examples = [
        {"probe_input": 1, "observed_answer": 11},
        {"probe_input": 2, "observed_answer": 20},
    ]
    capture = StrategyFeedbackEventCapture()

    result = search_selected_qualified_procedure_compositions(
        selection_record=_select(rows,
            target_digest="sha256:" + "f" * 64),
        candidates=rows,
        support_examples=support_examples,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "trace-captured-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
        event_observer=capture,
    )

    payload = verify_strategy_feedback_event_capture_payload(
        capture.evidence_payload())
    kinds = [row["event_kind"] for row in payload["event_records"]]
    assert kinds.count("source_feedback_label") == len(support_examples)
    assert kinds.count("pair_evaluation") == result["pair_evaluations"]
    assert kinds.count("candidate_example_evaluation") == result[
        "candidate_example_executions"]
    assert payload["answer_values_recorded"] is False
    assert all("observed_answer" not in row["details"]
        for row in payload["event_records"])


def test_history_selected_support_fit_runner_measures_and_qualifies_attempt() -> None:
    task_digest = "sha256:" + "f" * 64
    rows = [
        _row(_qualified(83, multiplier=3, offset=2), 2, 83),
        _row(_qualified(84, multiplier=2, offset=1), 3, 84),
    ]
    support_examples = [
        {"probe_input": 1, "observed_answer": 11},
        {"probe_input": 2, "observed_answer": 17},
    ]
    search_inputs = {
        "selection_record": _select(rows, target_digest=task_digest),
        "candidates": rows,
        "support_examples": support_examples,
        "source_qualification_verifier": _verify,
        "source_acquisition_evidence_verifier": _verify,
        "transfer_evidence_verifier": _verify,
        "candidate_inventory_verifier": _verify,
        "support_disjointness_evidence_ref": {
            "evidence_id": "runner-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        "support_disjointness_verifier": _verify,
    }
    profile_digest = "sha256:" + "1" * 64
    archive_digest = "sha256:" + "2" * 64
    selection_inputs = {
        "task_profile_digest": profile_digest,
        "procedure_archive_digest": archive_digest,
        "permission_inventory_digest": "sha256:" + "3" * 64,
        "history_records": [],
        "history_inventory_evidence_ref": {
            "evidence_id": "runner-history-v1",
            "evidence_digest": "sha256:" + "4" * 64,
            "evidence_type": "frozen_strategy_outcome_inventory",
        },
        "history_inventory_verifier": _verify,
        "outcome_evidence_verifier": _verify,
        "history_permission_inventory_verifier": _verify,
    }
    search_input_digests = [
        _digest_probe(value) for value in (1, 2)]
    context = {
        "target_task_digest": task_digest,
        "target_task_family_id": AFFINE_FAMILY,
        "target_recurrence_context_id": _CONTEXT,
        "target_recurrence_context_status": "stable",
        "active_model_identity_digest": _MODEL,
        "qualification_probe_inputs": list(range(700, 712)),
        "prior_exposed_probe_input_digests": search_input_digests,
    }
    outcome_ref = {"evidence_id": "runner-outcome-v1",
        "evidence_digest": "sha256:" + "5" * 64,
        "evidence_type": "independently_scored_strategy_outcome"}

    result = run_history_selected_support_fit_attempt(
        search_inputs=search_inputs,
        history_selection_inputs=selection_inputs,
        qualification_context=context,
        qualification_evaluator=lambda **kwargs: {
            "correct_count": len(kwargs["qualification_probe_inputs"]),
            "wrong_count": 0, "abstained_count": 0,
            "qualification_evidence_ref": {
                "evidence_id": "runner-qualification-v1",
                "evidence_digest": "sha256:" + "6" * 64,
                "evidence_type": "independent_procedure_qualification"},
            "outcome_evidence_ref": outcome_ref},
        qualification_evidence_verifier=_verify,
        preselection_history_recheck={
            "work_kind": "stored_history_prefix_recheck",
            "prefix_digest": _digest_document(["prefix"]),
            "bundle_count": 1, "elapsed_ns": 17})

    assert result["termination_status"] == "qualified"
    assert result["selection_record"] is not None
    assert result["qualified_procedure"]["target_task_digest"] == task_digest
    assert result["elapsed_ns"] > 0
    assert result["peak_memory_bytes"] >= 0
    assert result["memory_measurement_method"] == "python_tracemalloc_peak"
    assert result["execution_measurement_payload_digest"] == _digest_document(
        result["execution_measurement_payload"])
    assert result["execution_measurement_payload"][
        "event_capture_payload_digest"] == result["event_capture_payload"][
            "payload_digest"]
    payload = verify_strategy_feedback_event_capture_payload(
        result["event_capture_payload"])
    event_kinds = [row["event_kind"] for row in payload["event_records"]]
    assert event_kinds.count("history_prefix_recheck") == 1
    assert event_kinds.count("source_feedback_label") == 2
    assert event_kinds.count("candidate_example_evaluation") == result[
        "search_record"]["candidate_example_executions"]
    assert event_kinds.count("selection_work_unit") == result[
        "selection_record"]["selection_work_units"]
    assert event_kinds.count("qualification") == 1
    bundle = build_history_selected_support_fit_attempt_receipt_bundle(
        attempt_result=result,
        history_selection_inputs=selection_inputs,
        record_id="runner-receipt-v1",
        feedback_trace_evidence_ref={
            "evidence_id": "runner-trace-v1",
            "evidence_digest": payload["payload_digest"],
            "evidence_type": "verified_strategy_feedback_trace"},
        execution_evidence_ref={
            "evidence_id": "runner-execution-v1",
            "evidence_digest": "sha256:" + "7" * 64,
            "evidence_type": "verified_strategy_execution_receipt"},
        feedback_trace_evidence_verifier=_verify,
        execution_evidence_verifier=_verify,
        outcome_evidence_verifier=_verify,
        qualification_evidence_verifier=_verify)
    outcome = bundle["outcome_record"]
    assert bundle["all_costs_receipt_derived"] is True
    assert bundle["schema_version"] == (
        "sentientos.strategy_outcome_receipt_bundle:v3")
    assert bundle["qualification_score_receipt"]["correct_count"] == 12
    assert bundle["qualification_score_receipt"]["wrong_count"] == 0
    assert bundle["qualification_score_receipt"]["abstained_count"] == 0
    assert outcome["pair_evaluations"] == event_kinds.count("pair_evaluation")
    assert outcome["candidate_example_evaluations"] == event_kinds.count(
        "candidate_example_evaluation")
    assert outcome["feedback_label_count"] == event_kinds.count(
        "source_feedback_label")
    assert outcome["selection_work_units"] == event_kinds.count(
        "selection_work_unit")
    assert outcome["elapsed_ns"] == result["elapsed_ns"]
    assert outcome["peak_memory_bytes"] == result["peak_memory_bytes"]

    failed_result = run_history_selected_support_fit_attempt(
        search_inputs=search_inputs,
        history_selection_inputs=selection_inputs,
        qualification_context=context,
        qualification_evaluator=lambda **kwargs: {
            "correct_count": len(kwargs["qualification_probe_inputs"]) - 3,
            "wrong_count": 2, "abstained_count": 1,
            "qualification_evidence_ref": {
                "evidence_id": "runner-failed-qualification-v1",
                "evidence_digest": "sha256:" + "a" * 64,
                "evidence_type": "independent_procedure_qualification"},
            "outcome_evidence_ref": {
                "evidence_id": "runner-failed-outcome-v1",
                "evidence_digest": "sha256:" + "b" * 64,
                "evidence_type": "independently_scored_strategy_outcome"}},
        qualification_evidence_verifier=_verify)
    failed_payload = verify_strategy_feedback_event_capture_payload(
        failed_result["event_capture_payload"])
    failed_bundle = build_history_selected_support_fit_attempt_receipt_bundle(
        attempt_result=failed_result,
        history_selection_inputs=selection_inputs,
        record_id="runner-failed-receipt-v1",
        feedback_trace_evidence_ref={
            "evidence_id": "runner-failed-trace-v1",
            "evidence_digest": failed_payload["payload_digest"],
            "evidence_type": "verified_strategy_feedback_trace"},
        execution_evidence_ref={
            "evidence_id": "runner-failed-execution-v1",
            "evidence_digest": "sha256:" + "c" * 64,
            "evidence_type": "verified_strategy_execution_receipt"},
        feedback_trace_evidence_verifier=_verify,
        execution_evidence_verifier=_verify,
        outcome_evidence_verifier=_verify)
    score_receipt = failed_bundle["qualification_score_receipt"]
    assert failed_bundle["schema_version"] == (
        "sentientos.strategy_outcome_receipt_bundle:v3")
    assert score_receipt["correct_count"] == 9
    assert score_receipt["wrong_count"] == 2
    assert score_receipt["abstained_count"] == 1
    assert score_receipt["qualification_probe_count"] == 12


def test_composition_search_budget_exceeded_still_counts_pair_checks() -> None:
    rows = [
        _row(_qualified(73, multiplier=2, offset=1), 2, 73),
        _row(_qualified(74, multiplier=3, offset=2), 3, 74),
    ]
    result = search_selected_qualified_procedure_compositions(
        selection_record=_select(rows, target_digest="sha256:" + "f" * 64),
        candidates=rows,
        support_examples=[{"probe_input": 1, "observed_answer": 11}],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "budget-bound-support-v1",
            "evidence_digest": "sha256:" + "8" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
        maximum_programs=1,
    )

    assert result["status"] == "search_budget_exceeded"
    assert result["pair_evaluations"] == 4


def test_selected_composition_qualification_persists_selection_lineage() -> None:
    target_digest = "sha256:" + "f" * 64
    inner = _qualified(14, multiplier=3, offset=4)
    outer = _qualified(15, multiplier=2, offset=1)
    rows = [_row(inner, 4, 14), _row(outer, 5, 15)]
    selection = _select(rows, target_digest=target_digest)
    support_examples = [
        {"probe_input": 10, "observed_answer": 69},
        {"probe_input": 11, "observed_answer": 75},
    ]
    support_ref = {
        "evidence_id": "target-support-qual-v1",
        "evidence_digest": "sha256:" + "8" * 64,
        "evidence_type": "target_support_disjointness",
    }
    search_record = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=support_examples,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref=support_ref,
        support_disjointness_verifier=_verify,
    )
    prior_exposure_digests = [
        _digest_probe(value)
        for value in (0, 1, 2, 10, 11, *range(480, 492), *range(500, 512))
    ]
    qualification_ref = {
        "evidence_id": "composition-qualification-v1",
        "evidence_digest": "sha256:" + "a" * 64,
        "evidence_type": "independent_procedure_qualification",
    }

    qualified = qualify_selected_procedure_composition_search(
        search_record=search_record,
        selection_record=selection,
        candidates=rows,
        support_examples=support_examples,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref=support_ref,
        support_disjointness_verifier=_verify,
        target_task_digest=target_digest,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id=_CONTEXT,
        target_recurrence_context_status="stable",
        active_model_identity_digest=_MODEL,
        qualification_probe_inputs=list(range(700, 712)),
        prior_exposed_probe_input_digests=prior_exposure_digests,
        correct_count=12,
        wrong_count=0,
        abstained_count=0,
        qualification_evidence_ref=qualification_ref,
        evidence_verifier=_verify,
    )

    assert qualified["schema_version"] == (
        "sentientos.qualified_executable_procedure:v3")
    assert qualified["source_selection_digest"] == selection["selection_digest"]
    checked = verify_qualified_executable_procedure(qualified,
        evidence_verifier=_verify)
    assert checked["record_integrity_verified"] is True
    assert checked["source_selection_binding_reverified"] is True


def test_cumulative_generation_replays_then_appends_to_prior_archive() -> None:
    verifier_call_count = 0

    def counted_verify(*, evidence_ref, expected_bindings):
        nonlocal verifier_call_count
        verifier_call_count += 1
        return _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    first = _qualified(21, multiplier=3, offset=4)
    second = _qualified(22, multiplier=2, offset=1)
    first_row, second_row = _row(first, 4, 21), _row(second, 5, 22)
    archive = create_qualified_procedure_archive(archive_id="generation-chain-v1")
    for row in (first_row, second_row):
        archive = append_qualified_procedure_archive(
            archive=archive,
            procedure=row["procedure"],
            source_acquisition_feedback_count=(
                row["source_acquisition_feedback_count"]),
            source_acquisition_evidence_ref=(
                row["source_acquisition_evidence_ref"]),
            qualification_evidence_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
        )
    target_digest = "sha256:" + "f" * 64
    rows = qualified_procedure_archive_source_rows(archive)
    selection = _select(rows, target_digest=target_digest,
        transfer_verifier=counted_verify, evidence_verifier=counted_verify)
    support_examples = [
        {"probe_input": 10, "observed_answer": 69},
        {"probe_input": 11, "observed_answer": 75},
    ]
    support_ref = {
        "evidence_id": "generation-support-v1",
        "evidence_digest": "sha256:" + "8" * 64,
        "evidence_type": "target_support_disjointness",
    }
    search_record = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=support_examples,
        source_qualification_verifier=counted_verify,
        source_acquisition_evidence_verifier=counted_verify,
        transfer_evidence_verifier=counted_verify,
        candidate_inventory_verifier=counted_verify,
        support_disjointness_evidence_ref=support_ref,
        support_disjointness_verifier=counted_verify,
    )
    qualified_ref = {
        "evidence_id": "generation-qualification-v1",
        "evidence_digest": "sha256:" + "9" * 64,
        "evidence_type": "independent_procedure_qualification",
    }
    source_events = StrategyFeedbackEventCapture()
    for index in range(2):
        source_events("source_feedback_label", {
            "feedback_index": index,
            "input_digest": "sha256:" + format(index + 1, "064x"),
            "expected_output_digest": "sha256:" + format(index + 3, "064x"),
            "recurrence_context_id": _CONTEXT,
        })
    source_trace_ref = {
        "evidence_id": "generation-feedback-trace-v1",
        "evidence_digest": "sha256:" + "b" * 64,
        "evidence_type": "verified_strategy_feedback_trace",
    }
    source_trace = build_strategy_feedback_trace_receipt(
        record_id="generation-feedback-v1",
        strategy_id="generation-strategy-v1",
        strategy_revision_digest="sha256:" + "c" * 64,
        source_task_digest=target_digest,
        task_profile_digest="sha256:" + "d" * 64,
        procedure_archive_digest=archive["archive_digest"],
        event_rows=source_events.event_rows(),
        evidence_ref=source_trace_ref,
        evidence_verifier=counted_verify,
    )
    source_execution = build_strategy_execution_receipt(
        record_id=source_trace["record_id"],
        strategy_id=source_trace["strategy_id"],
        strategy_revision_digest=source_trace["strategy_revision_digest"],
        source_task_digest=source_trace["source_task_digest"],
        task_profile_digest=source_trace["task_profile_digest"],
        procedure_archive_digest=source_trace["procedure_archive_digest"],
        event_rows_digest=source_trace["event_rows_digest"],
        elapsed_ns=1234, peak_memory_bytes=5678,
        evidence_ref={
            "evidence_id": "generation-execution-v1",
            "evidence_digest": "sha256:" + "e" * 64,
            "evidence_type": "verified_strategy_execution_receipt",
        },
        evidence_verifier=counted_verify,
    )
    generation_inputs = dict(
        archive=archive,
        candidates=rows,
        selection_record=selection,
        search_record=search_record,
        support_examples=support_examples,
        source_qualification_verifier=counted_verify,
        source_acquisition_evidence_verifier=counted_verify,
        transfer_evidence_verifier=counted_verify,
        candidate_inventory_verifier=counted_verify,
        support_disjointness_evidence_ref=support_ref,
        support_disjointness_verifier=counted_verify,
        target_task_digest=target_digest,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id=_CONTEXT,
        target_recurrence_context_status="stable",
        active_model_identity_digest=_MODEL,
        qualification_probe_inputs=list(range(700, 712)),
        prior_exposed_probe_input_digests=[_digest_probe(value)
            for value in (10, 11, *range(500, 512), *range(600, 612))],
        correct_count=12,
        wrong_count=0,
        abstained_count=0,
        qualification_evidence_ref=qualified_ref,
        qualification_evidence_verifier=counted_verify,
        source_acquisition_feedback_trace_receipt=source_trace,
        source_acquisition_feedback_trace_verifier=counted_verify,
        source_acquisition_execution_receipt=source_execution,
        source_acquisition_execution_receipt_verifier=counted_verify,
    )
    with pytest.raises(ValueError,
            match="cumulative_generation_feedback_trace_input_invalid"):
        qualify_and_append_composition_generation(**{
            **generation_inputs, "source_acquisition_feedback_count": 7})
    other_execution = build_strategy_execution_receipt(
        record_id="generation-feedback-other-v1",
        strategy_id=source_trace["strategy_id"],
        strategy_revision_digest=source_trace["strategy_revision_digest"],
        source_task_digest=source_trace["source_task_digest"],
        task_profile_digest=source_trace["task_profile_digest"],
        procedure_archive_digest=source_trace["procedure_archive_digest"],
        event_rows_digest=source_trace["event_rows_digest"],
        elapsed_ns=1234, peak_memory_bytes=5678,
        evidence_ref={
            "evidence_id": "generation-execution-other-v1",
            "evidence_digest": "sha256:" + "f" * 64,
            "evidence_type": "verified_strategy_execution_receipt",
        },
        evidence_verifier=_verify,
    )
    with pytest.raises(ValueError,
            match="cumulative_generation_execution_trace_binding_mismatch"):
        qualify_and_append_composition_generation(**{
            **generation_inputs,
            "source_acquisition_feedback_trace_verifier": _verify,
            "source_acquisition_execution_receipt": other_execution,
            "source_acquisition_execution_receipt_verifier": _verify,
        })
    generation = qualify_and_append_composition_generation(**generation_inputs)

    assert len(archive["entries"]) == 2
    assert generation["generation_record"]["schema_version"] == (
        "sentientos.cumulative_procedure_generation:v14")
    assert generation["generation_record"][
        "source_acquisition_feedback_trace_digest"] == source_trace[
            "record_digest"]
    assert generation["generation_record"][
        "source_acquisition_execution_receipt_digest"] == source_execution[
            "record_digest"]
    assert generation["generation_record"]["generation"] == 3
    assert generation["generation_record"]["qualification_replayed"] is True
    assert generation["generation_record"][
        "source_inventory_restricted_to_prior_archive"] is True
    assert generation["generation_record"]["resident_writeback_performed"] is False
    assert generation["generation_record"]["cost_observations"] == {
        "evidence_receipt_rechecks": (
            selection["evidence_receipt_rechecks"]
            + 2 * search_record["evidence_receipt_rechecks"]
            + 6 * len(archive["entries"]) + 7),
        "target_feedback_labels": 2,
        "pair_evaluations": 2 * search_record["pair_evaluations"],
        "source_candidate_records_scanned": (
            selection["source_candidate_records_scanned"]
            + 2 * search_record["source_candidate_records_scanned"]
            + len(generation_inputs["candidates"])),
        "candidate_example_executions": search_record[
            "candidate_example_executions"] * 2,
        "primitive_rule_executions": search_record[
            "primitive_rule_executions"] * 2,
        "qualification_examples": 12,
        "source_acquisition_elapsed_ns": 1234,
        "source_acquisition_peak_memory_bytes": 5678,
    }
    assert verifier_call_count == generation["generation_record"][
        "cost_observations"]["evidence_receipt_rechecks"]
    assert len(generation["archive"]["entries"]) == 3
    assert generation["qualified_procedure"]["source_selection_digest"] == (
        selection["selection_digest"])
    assert verify_qualified_procedure_archive(
        archive=generation["archive"],
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )["generation_count"] == 3
    replay = reverify_cumulative_procedure_generation(
        generation_record=generation["generation_record"],
        generation_inputs=generation_inputs,
    )
    assert replay["cost_observations_replayed"] is True

    tampered = dict(generation["generation_record"])
    tampered["cost_observations"] = {
        **tampered["cost_observations"], "target_feedback_labels": 6}
    with pytest.raises(ValueError,
            match="cumulative_generation_record_replay_mismatch"):
        reverify_cumulative_procedure_generation(
            generation_record=tampered,
            generation_inputs=generation_inputs,
        )


    next_target_digest = "sha256:" + "d" * 64
    next_rows = qualified_procedure_archive_source_rows(generation["archive"])
    next_selection = _select(next_rows, target_digest=next_target_digest)
    next_support = [
        {"probe_input": 13, "observed_answer": 175},
        {"probe_input": 14, "observed_answer": 187},
    ]
    next_support_ref = {
        "evidence_id": "generation-4-support-v1",
        "evidence_digest": "sha256:" + "b" * 64,
        "evidence_type": "target_support_disjointness",
    }
    next_search = search_selected_qualified_procedure_compositions(
        selection_record=next_selection,
        candidates=next_rows,
        support_examples=next_support,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref=next_support_ref,
        support_disjointness_verifier=_verify,
    )
    assert next_search["status"] == "unique_support_fit"
    second_generation = qualify_and_append_composition_generation(
        archive=generation["archive"],
        candidates=next_rows,
        selection_record=next_selection,
        search_record=next_search,
        support_examples=next_support,
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref=next_support_ref,
        support_disjointness_verifier=_verify,
        target_task_digest=next_target_digest,
        target_task_family_id=AFFINE_FAMILY,
        target_recurrence_context_id=_CONTEXT,
        target_recurrence_context_status="stable",
        active_model_identity_digest=_MODEL,
        qualification_probe_inputs=list(range(900, 912)),
        prior_exposed_probe_input_digests=[_digest_probe(value)
            for value in (10, 11, 13, 14, *range(700, 712))],
        correct_count=12,
        wrong_count=0,
        abstained_count=0,
        qualification_evidence_ref={
            "evidence_id": "generation-4-qualification-v1",
            "evidence_digest": "sha256:" + "c" * 64,
            "evidence_type": "independent_procedure_qualification",
        },
        source_acquisition_feedback_count=6,
        source_acquisition_evidence_ref={
            "evidence_id": "generation-4-acquisition-v1",
            "evidence_digest": "sha256:" + "d" * 64,
            "evidence_type": "source_acquisition_feedback_ledger",
        },
        qualification_evidence_verifier=_verify,
    )
    nested_program = second_generation["qualified_procedure"]["program"]
    assert nested_program["node"] == "compose"
    assert nested_program["inner"]["node"] == "compose"
    assert evaluate_program(nested_program, 15) == 199
    assert second_generation["generation_record"]["generation"] == 4
    assert len(second_generation["archive"]["entries"]) == 4


def test_history_choice_is_replayed_and_bound_to_generation_lineage() -> None:
    permission_verification_count = 0
    first, second = _qualified(31, multiplier=3, offset=4), _qualified(
        32, multiplier=2, offset=1)
    first_row, second_row = _row(first, 4, 31), _row(second, 5, 32)
    archive = create_qualified_procedure_archive(
        archive_id="history-guided-generation-v1")
    for row in (first_row, second_row):
        archive = append_qualified_procedure_archive(
            archive=archive,
            procedure=row["procedure"],
            source_acquisition_feedback_count=(
                row["source_acquisition_feedback_count"]),
            source_acquisition_evidence_ref=(
                row["source_acquisition_evidence_ref"]),
            qualification_evidence_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
        )

    source_a = first["qualified_procedure_digest"]
    source_b = second["qualified_procedure_digest"]
    source_digests = [source_a, source_b]
    profile = _digest_document({"task_profile": "affine-history-test"})
    history_profile = _digest_document({
        "task_profile": "affine-history-training-profile"})
    permission_digest = _digest_document({"permission": "generation-v1"})
    permission_bindings = {
        "permission_inventory_digest": permission_digest,
        "eligible_source_candidate_digests": sorted(source_digests),
        "task_profile_digest": profile,
        "procedure_archive_digest": archive["archive_digest"],
        "authority": False,
        "execution_authority": False,
    }
    permission_ref = {
        "evidence_id": "history-generation-permission-v1",
        "evidence_digest": _digest_document(permission_bindings),
        "evidence_type": "qualified_procedure_permission_inventory",
    }

    verifier_call_count = 0

    def counted_verify(*, evidence_ref, expected_bindings):
        nonlocal verifier_call_count
        verifier_call_count += 1
        return _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    def verify_permission(*, evidence_ref, expected_bindings):
        proof = _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["verified"] = evidence_ref["evidence_digest"] == (
            _digest_document(expected_bindings))
        return proof

    def counted_permission(*, evidence_ref, expected_bindings):
        nonlocal permission_verification_count, verifier_call_count
        verifier_call_count += 1
        permission_verification_count += 1
        return verify_permission(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    def history_outcome(source: str, index: int, qualified: bool) -> dict:
        return build_acquisition_strategy_outcome_record(
            record_id=f"history-generation-{index}",
            strategy_id=source,
            strategy_revision_digest=source,
            source_task_digest=_digest_document({"source_task": index}),
            task_profile_digest=history_profile,
            procedure_archive_digest=archive["archive_digest"],
            termination_status="qualified" if qualified else "failed",
            pair_evaluations=20 + index,
            candidate_example_evaluations=10 + index,
            feedback_label_count=2,
            selection_work_units=1,
            elapsed_ns=1000 + index,
            peak_memory_bytes=2048 + index,
            evidence_ref={
                "evidence_id": f"history-score-{index}",
                "evidence_digest": _digest_document({"score": index}),
                "evidence_type": "independently_scored_strategy_outcome",
            },
            evidence_verifier=_verify,
        )

    history_inputs = {
        "eligible_source_candidate_digests": source_digests,
        "permission_inventory_digest": permission_digest,
        "permission_inventory_evidence_ref": permission_ref,
        "default_source_candidate_digest": source_b,
        "task_profile_digest": profile,
        "history_task_profile_digests": [history_profile],
        "procedure_archive_digest": archive["archive_digest"],
        "history_records": [
            history_outcome(source_a, 1, True),
            history_outcome(source_a, 2, True),
            history_outcome(source_b, 3, False),
            history_outcome(source_b, 4, False),
        ],
        "history_inventory_evidence_ref": {
            "evidence_id": "history-generation-ledger-v1",
            "evidence_digest": "sha256:" + "b" * 64,
            "evidence_type": "frozen_strategy_outcome_inventory",
        },
        "minimum_observations_per_source": 2,
    }
    history_verifiers = {
        "permission_inventory_verifier": counted_permission,
        "history_inventory_verifier": counted_verify,
        "outcome_evidence_verifier": counted_verify,
    }
    history_selection = select_qualified_procedure_by_acquisition_history(
        **history_inputs, **history_verifiers)
    assert history_selection["selected_source_candidate_digest"] == source_a
    assert history_selection["permission_inventory_verification_count"] == 1
    assert history_selection["history_selection_record"][
        "history_task_profile_digests"] == [history_profile]

    target_digest = "sha256:" + "d" * 64
    candidates = [first_row]
    selection = _select(candidates, target_digest=target_digest,
        evidence_verifier=counted_verify, transfer_verifier=counted_verify)
    support_examples = [
        {"probe_input": 10, "observed_answer": 106},
        {"probe_input": 11, "observed_answer": 115},
    ]
    support_ref = {
        "evidence_id": "history-generation-support-v1",
        "evidence_digest": "sha256:" + "c" * 64,
        "evidence_type": "target_support_disjointness",
    }
    search = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=candidates,
        support_examples=support_examples,
        source_qualification_verifier=counted_verify,
        source_acquisition_evidence_verifier=counted_verify,
        transfer_evidence_verifier=counted_verify,
        candidate_inventory_verifier=counted_verify,
        support_disjointness_evidence_ref=support_ref,
        support_disjointness_verifier=counted_verify,
    )
    generation_inputs = {
        "archive": archive,
        "candidates": candidates,
        "selection_record": selection,
        "search_record": search,
        "support_examples": support_examples,
        "source_qualification_verifier": counted_verify,
        "source_acquisition_evidence_verifier": counted_verify,
        "transfer_evidence_verifier": counted_verify,
        "candidate_inventory_verifier": counted_verify,
        "support_disjointness_evidence_ref": support_ref,
        "support_disjointness_verifier": counted_verify,
        "target_task_digest": target_digest,
        "target_task_family_id": AFFINE_FAMILY,
        "target_recurrence_context_id": _CONTEXT,
        "target_recurrence_context_status": "stable",
        "active_model_identity_digest": _MODEL,
        "qualification_probe_inputs": list(range(850, 862)),
        "prior_exposed_probe_input_digests": [
            _digest_probe(value) for value in (10, 11, *range(500, 512))],
        "correct_count": 12,
        "wrong_count": 0,
        "abstained_count": 0,
        "qualification_evidence_ref": {
            "evidence_id": "history-generation-qualification-v1",
            "evidence_digest": "sha256:" + "a" * 64,
            "evidence_type": "independent_procedure_qualification",
        },
        "source_acquisition_feedback_count": 7,
        "source_acquisition_evidence_ref": {
            "evidence_id": "history-generation-acquisition-v1",
            "evidence_digest": "sha256:" + "9" * 64,
            "evidence_type": "source_acquisition_feedback_ledger",
        },
        "qualification_evidence_verifier": counted_verify,
        "history_selection_record": history_selection,
        "history_selection_inputs": history_inputs,
        "history_selection_verifiers": history_verifiers,
    }
    generation = qualify_and_append_composition_generation(**generation_inputs)

    assert generation["generation_record"]["schema_version"] == (
        "sentientos.cumulative_procedure_generation:v12")
    assert generation["generation_record"]["history_selection_digest"] == (
        history_selection["selection_digest"])
    assert generation["generation_record"]["cost_observations"][
        "history_records_scanned"] == 3 * history_selection[
            "history_records_scanned"]
    assert generation["generation_record"]["cost_observations"][
        "history_selection_work_units"] == 3 * history_selection[
            "selection_work_units"] - 1
    assert generation["generation_record"]["cost_observations"][
        "history_permission_inventory_verifications"] == 2
    assert permission_verification_count == generation["generation_record"][
        "cost_observations"]["history_permission_inventory_verifications"]
    assert generation["generation_record"]["cost_observations"][
        "evidence_receipt_rechecks"] == (
            selection["evidence_receipt_rechecks"]
            + 2 * search["evidence_receipt_rechecks"]
            + 6 * len(archive["entries"]) + 3
            + 3 * history_selection["history_records_scanned"] + 5)
    assert verifier_call_count == generation["generation_record"][
        "cost_observations"]["evidence_receipt_rechecks"]
    assert source_a in search["selected_source_procedure_digests"]
    replay = reverify_cumulative_procedure_generation(
        generation_record=generation["generation_record"],
        generation_inputs=generation_inputs,
    )
    assert replay["selection_and_search_replayed"] is True

    changed_history_inputs = dict(history_inputs)
    changed_history_inputs["permission_inventory_digest"] = (
        _digest_document({"permission": "changed"}))
    changed_generation_inputs = {
        **generation_inputs,
        "history_selection_inputs": changed_history_inputs,
    }
    with pytest.raises(ValueError,
            match="qualified_procedure_history_permission_inventory_unverified"):
        qualify_and_append_composition_generation(**changed_generation_inputs)


def test_cumulative_generation_rejects_source_injection() -> None:
    archive = create_qualified_procedure_archive(archive_id="generation-guard-v1")
    procedure = _qualified(23)
    row = _row(procedure, 3, 23)
    archive = append_qualified_procedure_archive(
        archive=archive,
        procedure=procedure,
        source_acquisition_feedback_count=3,
        source_acquisition_evidence_ref=row["source_acquisition_evidence_ref"],
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    injected = _row(_qualified(24), 1, 24)

    with pytest.raises(ValueError,
            match="cumulative_generation_source_inventory_not_archived"):
        qualify_and_append_composition_generation(
            archive=archive,
            candidates=[injected],
            selection_record={},
            search_record={},
            support_examples=[],
            source_qualification_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
            transfer_evidence_verifier=_verify,
            candidate_inventory_verifier=_verify,
            support_disjointness_evidence_ref={},
            support_disjointness_verifier=_verify,
            target_task_digest="sha256:" + "f" * 64,
            target_task_family_id=AFFINE_FAMILY,
            target_recurrence_context_id=_CONTEXT,
            target_recurrence_context_status="stable",
            active_model_identity_digest=_MODEL,
            qualification_probe_inputs=list(range(700, 712)),
            prior_exposed_probe_input_digests=[],
            correct_count=12,
            wrong_count=0,
            abstained_count=0,
            qualification_evidence_ref={},
            source_acquisition_feedback_count=1,
            source_acquisition_evidence_ref={},
            qualification_evidence_verifier=_verify,
        )


def test_generation_chain_reloads_each_archive_before_preparing_next(tmp_path: Path) -> None:
    first = _qualified(41, multiplier=3, offset=4)
    second = _qualified(42, multiplier=2, offset=1)
    archive = create_qualified_procedure_archive(archive_id="reload-chain-v1")
    for row in (_row(first, 4, 41), _row(second, 5, 42)):
        archive = append_qualified_procedure_archive(
            archive=archive,
            procedure=row["procedure"],
            source_acquisition_feedback_count=(
                row["source_acquisition_feedback_count"]),
            source_acquisition_evidence_ref=(
                row["source_acquisition_evidence_ref"]),
            qualification_evidence_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
        )
    observed_prior_digests: list[str] = []

    def prepare(index: int, prior_archive: dict) -> dict:
        observed_prior_digests.append(prior_archive["archive_digest"])
        target_digest = ("sha256:" + "f" * 64 if index == 1 else
            "sha256:" + "d" * 64)
        target_profile = _digest_document({"task_profile": f"target-{index}"})
        history_profile = _digest_document({"task_profile": "training-bank"})
        support_examples = ([
            {"probe_input": 10, "observed_answer": 106},
            {"probe_input": 11, "observed_answer": 115},
        ] if index == 1 else [
            {"probe_input": 13, "observed_answer": 1213},
            {"probe_input": 14, "observed_answer": 1294},
        ])
        rows = qualified_procedure_archive_source_rows(prior_archive)
        chosen_row = rows[0] if index == 1 else rows[-1]
        chosen_digest = chosen_row["procedure"][
            "qualified_procedure_digest"]
        permission_digest = _digest_document({"permission": index})
        permission_bindings = {
            "permission_inventory_digest": permission_digest,
            "eligible_source_candidate_digests": sorted(
                row["procedure"]["qualified_procedure_digest"]
                for row in rows),
            "task_profile_digest": target_profile,
            "procedure_archive_digest": prior_archive["archive_digest"],
            "authority": False,
            "execution_authority": False,
        }
        history_records = []
        for source_index, row in enumerate(rows):
            source_digest = row["procedure"][
                "qualified_procedure_digest"]
            for repeat in (1, 2):
                record_index = index * 100 + source_index * 2 + repeat
                history_records.append(
                    build_acquisition_strategy_outcome_record(
                        record_id=f"chain-history-{record_index}",
                        strategy_id=source_digest,
                        strategy_revision_digest=source_digest,
                        source_task_digest=_digest_document({
                            "training_task": record_index}),
                        task_profile_digest=history_profile,
                        procedure_archive_digest=(
                            prior_archive["archive_digest"]),
                        termination_status=("qualified"
                            if source_digest == chosen_digest else "failed"),
                        pair_evaluations=20 + source_index,
                        candidate_example_evaluations=10 + source_index,
                        feedback_label_count=2,
                        selection_work_units=1,
                        elapsed_ns=1000 + record_index,
                        peak_memory_bytes=2048 + record_index,
                        evidence_ref={
                            "evidence_id": f"chain-history-score-{record_index}",
                            "evidence_digest": _digest_document({
                                "history_score": record_index}),
                            "evidence_type":
                                "independently_scored_strategy_outcome",
                        },
                        evidence_verifier=_verify,
                    ))
        history_inputs = {
            "eligible_source_candidate_digests": [
                row["procedure"]["qualified_procedure_digest"]
                for row in rows],
            "permission_inventory_digest": permission_digest,
            "permission_inventory_evidence_ref": {
                "evidence_id": f"chain-permission-{index}",
                "evidence_digest": _digest_document(permission_bindings),
                "evidence_type": "qualified_procedure_permission_inventory",
            },
            "default_source_candidate_digest": rows[0]["procedure"][
                "qualified_procedure_digest"],
            "task_profile_digest": target_profile,
            "history_task_profile_digests": [history_profile],
            "procedure_archive_digest": prior_archive["archive_digest"],
            "history_records": history_records,
            "history_inventory_evidence_ref": {
                "evidence_id": f"chain-history-inventory-{index}",
                "evidence_digest": _digest_document({
                    "history_inventory": index}),
                "evidence_type": "frozen_strategy_outcome_inventory",
            },
            "minimum_observations_per_source": 2,
        }
        history_verifiers = {
            "permission_inventory_verifier": _verify,
            "history_inventory_verifier": _verify,
            "outcome_evidence_verifier": _verify,
        }
        history_selection = select_qualified_procedure_by_acquisition_history(
            **history_inputs, **history_verifiers)
        assert history_selection["selected_source_candidate_digest"] == (
            chosen_digest)
        candidates = [chosen_row]
        selection = _select(candidates, target_digest=target_digest,
            inventory_ref={
                "evidence_id": f"chain-inventory-{index}",
                "evidence_digest": "sha256:" + format(110 + index, "064x"),
                "evidence_type": "frozen_source_candidate_inventory",
            },
            target_input_roster_digest=("sha256:" + hashlib.sha256(
                f"target-roster-{index}".encode()).hexdigest()),
            transfer_disjointness_verifier=_verify)
        support_ref = {
            "evidence_id": f"chain-support-{index}",
            "evidence_digest": "sha256:" + format(120 + index, "064x"),
            "evidence_type": "target_support_disjointness",
        }
        search = search_selected_qualified_procedure_compositions(
            selection_record=selection,
            candidates=candidates,
            support_examples=support_examples,
            source_qualification_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
            transfer_evidence_verifier=_verify,
            candidate_inventory_verifier=_verify,
            support_disjointness_evidence_ref=support_ref,
            support_disjointness_verifier=_verify,
            transfer_disjointness_evidence_verifier=_verify,
        )
        if index == 1:
            prior_exposures = (10, 11, *range(500, 512), *range(600, 612))
            qualification_start = 700
            feedback = 7
        else:
            prior_exposures = (10, 11, 13, 14, *range(500, 512),
                *range(600, 612), *range(700, 712))
            qualification_start = 900
            feedback = 6
        source_events = StrategyFeedbackEventCapture()
        for feedback_index in range(feedback):
            source_events("source_feedback_label", {
                "feedback_index": feedback_index,
                "input_digest": _digest_document({
                    "stage": index, "input": feedback_index}),
                "expected_output_digest": _digest_document({
                    "stage": index, "expected": feedback_index}),
                "recurrence_context_id": _CONTEXT,
            })
        feedback_trace = build_strategy_feedback_trace_receipt(
            record_id=f"chain-feedback-{index}",
            strategy_id=chosen_digest,
            strategy_revision_digest=chosen_digest,
            source_task_digest=target_digest,
            task_profile_digest=target_profile,
            procedure_archive_digest=prior_archive["archive_digest"],
            event_rows=source_events.event_rows(),
            evidence_ref={
                "evidence_id": f"chain-feedback-trace-{index}",
                "evidence_digest": _digest_document({
                    "feedback-trace": index}),
                "evidence_type": "verified_strategy_feedback_trace",
            },
            evidence_verifier=_verify,
        )
        execution_receipt = build_strategy_execution_receipt(
            record_id=feedback_trace["record_id"],
            strategy_id=feedback_trace["strategy_id"],
            strategy_revision_digest=feedback_trace[
                "strategy_revision_digest"],
            source_task_digest=feedback_trace["source_task_digest"],
            task_profile_digest=feedback_trace["task_profile_digest"],
            procedure_archive_digest=feedback_trace[
                "procedure_archive_digest"],
            event_rows_digest=feedback_trace["event_rows_digest"],
            elapsed_ns=1000 * index, peak_memory_bytes=4096 + index,
            evidence_ref={
                "evidence_id": f"chain-execution-{index}",
                "evidence_digest": _digest_document({
                    "execution": index}),
                "evidence_type": "verified_strategy_execution_receipt",
            },
            evidence_verifier=_verify,
        )
        return {
            "candidates": candidates,
            "selection_record": selection,
            "search_record": search,
            "support_examples": support_examples,
            "source_qualification_verifier": _verify,
            "source_acquisition_evidence_verifier": _verify,
            "transfer_evidence_verifier": _verify,
            "candidate_inventory_verifier": _verify,
            "support_disjointness_evidence_ref": support_ref,
            "support_disjointness_verifier": _verify,
            "target_task_digest": target_digest,
            "target_task_family_id": AFFINE_FAMILY,
            "target_recurrence_context_id": _CONTEXT,
            "target_recurrence_context_status": "stable",
            "active_model_identity_digest": _MODEL,
            "qualification_probe_inputs": list(range(
                qualification_start, qualification_start + 12)),
            "prior_exposed_probe_input_digests": [_digest_probe(value)
                for value in prior_exposures],
            "correct_count": 12,
            "wrong_count": 0,
            "abstained_count": 0,
            "qualification_evidence_ref": {
                "evidence_id": f"chain-qualification-{index}",
                "evidence_digest": "sha256:" + format(130 + index, "064x"),
                "evidence_type": "independent_procedure_qualification",
            },
            "source_acquisition_feedback_trace_receipt": feedback_trace,
            "source_acquisition_feedback_trace_verifier": _verify,
            "source_acquisition_execution_receipt": execution_receipt,
            "source_acquisition_execution_receipt_verifier": _verify,
            "qualification_evidence_verifier": _verify,
            "transfer_disjointness_evidence_verifier": _verify,
            "history_selection_record": history_selection,
            "history_selection_inputs": history_inputs,
            "history_selection_verifiers": history_verifiers,
        }

    checkpoint_paths = [tmp_path / "generation-3.json",
        tmp_path / "generation-4.json"]
    result = run_cumulative_procedure_generation_chain(
        initial_archive=archive,
        generation_count=2,
        checkpoint_paths=checkpoint_paths,
        prepare_generation=prepare,
        archive_qualification_evidence_verifier=_verify,
        archive_source_acquisition_evidence_verifier=_verify,
    )

    stages = result["chain_record"]["stages"]
    assert result["chain_record"]["schema_version"] == (
        "sentientos.cumulative_procedure_generation_chain:v10")
    assert result["chain_record"][
        "starting_archive_acquisition_feedback_labels"] == 9
    assert len(stages) == 2
    assert observed_prior_digests[0] == archive["archive_digest"]
    assert observed_prior_digests[1] == stages[0]["resulting_archive_digest"]
    assert stages[0]["checkpoint_reload_verified"] is True
    assert stages[1]["checkpoint_reload_verified"] is True
    assert stages[0]["fresh_process_deserialization_verified"] is True
    assert stages[1]["fresh_process_deserialization_verified"] is True
    assert stages[0]["external_receipts_reverified_after_restart"] is True
    assert stages[1]["external_receipts_reverified_after_restart"] is True
    assert result["chain_record"]["final_archive_digest"] == (
        result["archive"]["archive_digest"])
    assert len(result["archive"]["entries"]) == 4
    expected_costs = {
        "evidence_receipt_rechecks": sum(
            stage["generation_cost_observations"][
                "evidence_receipt_rechecks"] for stage in stages),
        "target_feedback_labels": 13,
        "source_candidate_records_scanned": sum(
            stage["generation_cost_observations"][
                "source_candidate_records_scanned"] for stage in stages),
        "pair_evaluations": sum(
            stage["generation_cost_observations"]["pair_evaluations"]
            for stage in stages),
        "candidate_example_executions": sum(
            stage["generation_cost_observations"][
                "candidate_example_executions"] for stage in stages),
        "primitive_rule_executions": sum(
            stage["generation_cost_observations"][
                "primitive_rule_executions"] for stage in stages),
        "qualification_examples": 24,
        "history_records_scanned": sum(
            stage["generation_cost_observations"][
                "history_records_scanned"] for stage in stages),
        "history_selection_work_units": sum(
            stage["generation_cost_observations"][
                "history_selection_work_units"] for stage in stages),
        "history_permission_inventory_verifications": sum(
            stage["generation_cost_observations"][
                "history_permission_inventory_verifications"]
            for stage in stages),
        "source_acquisition_elapsed_ns": 3000,
        "source_acquisition_peak_memory_bytes": 8195,
    }
    assert result["chain_record"]["cumulative_cost_observations"] == (
        expected_costs)
    verified_stage_digests: list[str] = []

    def verify_generation_cost_source(evidence: dict) -> bool:
        digest = evidence.get("stage_digest", evidence.get("archive_digest"))
        verified_stage_digests.append(digest)
        return isinstance(digest, str)

    lifecycle_costs = cumulative_procedure_generation_chain_cost_observations(
        condition_id="history-available",
        chain_record=result["chain_record"], initial_archive=archive,
        evidence_verifier=verify_generation_cost_source)
    assert verified_stage_digests == [
        archive["archive_digest"],
        stages[0]["stage_digest"], stages[1]["stage_digest"]]
    assert sum(row["amount"] for row in lifecycle_costs
        if row["dimension"] == "source_feedback_labels") == 22
    assert all(any(row["dimension"] == "archive_bytes_written"
        and row["stage_id"] == f"generation-{index}"
        and row["amount"] > 0 for row in lifecycle_costs)
        for index in (1, 2))
    assert all(any(row["dimension"] == "archive_bytes_restored"
        and row["stage_id"] == f"generation-{index}"
        and row["amount"] > 0 for row in lifecycle_costs)
        for index in (1, 2))
    resumed = run_cumulative_procedure_generation_chain(
        initial_archive=archive,
        generation_count=2,
        checkpoint_paths=checkpoint_paths,
        prepare_generation=prepare,
        archive_qualification_evidence_verifier=_verify,
        archive_source_acquisition_evidence_verifier=_verify,
    )
    resumed_costs = cumulative_procedure_generation_chain_cost_observations(
        condition_id="history-available",
        chain_record=resumed["chain_record"], initial_archive=archive,
        evidence_verifier=verify_generation_cost_source)
    assert all(row["amount"] == 0 for row in resumed_costs
        if row["dimension"] == "archive_bytes_written")
    assert all(row["amount"] > 0 for row in resumed_costs
        if row["dimension"] == "archive_bytes_restored")

    def resolve_verifiers(_index: int, stage_inputs: dict) -> dict:
        return {
            "source_qualification_verifier": _verify,
            "source_acquisition_evidence_verifier": _verify,
            "transfer_evidence_verifier": _verify,
            "candidate_inventory_verifier": _verify,
            "support_disjointness_verifier": _verify,
            "qualification_evidence_verifier": _verify,
            "source_acquisition_feedback_trace_verifier": _verify,
            "source_acquisition_execution_receipt_verifier": _verify,
            "transfer_disjointness_evidence_verifier": _verify,
            "history_selection_verifiers": {
                "permission_inventory_verifier": _verify,
                "history_inventory_verifier": _verify,
                "outcome_evidence_verifier": _verify,
            } if "history_selection_inputs" in stage_inputs else None,
        }

    checked = reverify_cumulative_procedure_generation_chain(
        chain_record=result["chain_record"],
        initial_archive=archive,
        checkpoint_paths=checkpoint_paths,
        stage_verifier_resolver=resolve_verifiers,
        archive_qualification_evidence_verifier=_verify,
        archive_source_acquisition_evidence_verifier=_verify,
    )
    assert checked["generations_replayed"] == 2
    assert checked["fresh_process_checkpoints_reverified"] is True
    assert checked["cost_observations_replayed"] is True
    assert checked["source_attempts_rerun"] is False
    for stage in stages:
        history_inputs = stage["generation_inputs"][
            "history_selection_inputs"]
        assert history_inputs["history_task_profile_digests"] != [
            history_inputs["task_profile_digest"]]
        assert stage["generation_record"]["history_selection_digest"] == (
            stage["generation_inputs"]["history_selection_record"][
                "selection_digest"])

    tampered_chain = dict(result["chain_record"])
    tampered_chain["cumulative_cost_observations"] = {
        **expected_costs, "target_feedback_labels": 12}
    tampered_semantic = {key: value for key, value in tampered_chain.items()
        if key != "chain_digest"}
    tampered_chain["chain_digest"] = _digest_document(tampered_semantic)
    with pytest.raises(ValueError,
            match="cumulative_generation_chain_cost_total_mismatch"):
        reverify_cumulative_procedure_generation_chain(
            chain_record=tampered_chain,
            initial_archive=archive,
            checkpoint_paths=checkpoint_paths,
            stage_verifier_resolver=resolve_verifiers,
            archive_qualification_evidence_verifier=_verify,
            archive_source_acquisition_evidence_verifier=_verify,
        )

    tampered_seed_cost = dict(result["chain_record"])
    tampered_seed_cost["starting_archive_acquisition_feedback_labels"] += 1
    tampered_seed_semantic = {key: value for key, value in
        tampered_seed_cost.items() if key != "chain_digest"}
    tampered_seed_cost["chain_digest"] = _digest_document(
        tampered_seed_semantic)
    with pytest.raises(ValueError,
            match="cumulative_generation_chain_initial_archive_mismatch"):
        reverify_cumulative_procedure_generation_chain(
            chain_record=tampered_seed_cost,
            initial_archive=archive,
            checkpoint_paths=checkpoint_paths,
            stage_verifier_resolver=resolve_verifiers,
            archive_qualification_evidence_verifier=_verify,
            archive_source_acquisition_evidence_verifier=_verify,
        )


def _digest_probe(value: int) -> str:
    return "sha256:" + hashlib.sha256(json.dumps({"probe_input": value},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _digest_document(value: dict) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode()
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _program_semantics(program: dict) -> dict:
    return _semantic_program(program)


def _balanced_program(depth: int, offset: int,
        source_digest: str) -> dict:
    if depth == 0:
        return {"node": "primitive", "source_candidate_digest": source_digest,
            "rule": {"dsl": "sentientos.integer_rule_dsl:v1",
                "operator": "integer_affine", "multiplier": 1,
                "offset": offset}}
    return {"node": "compose",
        "inner": _balanced_program(depth - 1, offset, source_digest),
        "outer": _balanced_program(depth - 1, offset, source_digest)}


def _replace_qualified_program(record: dict, program: dict) -> dict:
    updated = dict(record)
    updated["program"] = program
    updated["program_digest"] = _digest_document(program)
    updated["program_semantic_digest"] = _digest_document(
        _program_semantics(program))
    semantic = {key: value for key, value in updated.items()
        if key not in {"qualified_procedure_id", "qualified_procedure_digest"}}
    updated["qualified_procedure_digest"] = _digest_document(semantic)
    updated["qualified_procedure_id"] = "devexp-qualified-procedure-" + (
        updated["qualified_procedure_digest"][7:31])
    return updated


def test_selected_composition_skips_pairs_over_ast_node_bound() -> None:
    first = _qualified(61)
    second = _qualified(62)
    first = _replace_qualified_program(first, _balanced_program(7, 0,
        first["source_candidate_digests"][0]))
    second = _replace_qualified_program(second, _balanced_program(7, 1,
        second["source_candidate_digests"][0]))
    rows = [_row(first, 4, 61), _row(second, 5, 62)]
    selection = _select(rows, target_digest="sha256:" + "f" * 64)

    result = search_selected_qualified_procedure_compositions(
        selection_record=selection,
        candidates=rows,
        support_examples=[
            {"probe_input": 1, "observed_answer": 129},
            {"probe_input": 2, "observed_answer": 130},
        ],
        source_qualification_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
        transfer_evidence_verifier=_verify,
        candidate_inventory_verifier=_verify,
        support_disjointness_evidence_ref={
            "evidence_id": "large-procedure-support-v1",
            "evidence_digest": "sha256:" + "9" * 64,
            "evidence_type": "target_support_disjointness",
        },
        support_disjointness_verifier=_verify,
    )

    assert MAX_PROGRAM_NODES == 255
    assert result["status"] == "unique_support_fit"
    assert result["full_search_program_count"] == 2
    assert result["pair_evaluations"] == 4
    assert result["candidate_example_executions"] == 4
    assert result["primitive_rule_executions"] == 512
    assert result["support_fit_count"] == 1
    assert result["support_fit_programs"][0]["program_digest"] == (
        second["program_digest"])


def test_qualified_procedure_archive_appends_and_rechecks_after_json_reload() -> None:
    first = _qualified(16)
    second = _qualified(17, multiplier=2, offset=1)
    archive = create_qualified_procedure_archive(archive_id="cpu-pilot-v1")
    first_ref = {
        "evidence_id": "archive-acquisition-16",
        "evidence_digest": "sha256:" + "b" * 64,
        "evidence_type": "source_acquisition_feedback_ledger",
    }
    second_ref = {
        "evidence_id": "archive-acquisition-17",
        "evidence_digest": "sha256:" + "c" * 64,
        "evidence_type": "source_acquisition_feedback_ledger",
    }

    after_first = append_qualified_procedure_archive(
        archive=archive,
        procedure=first,
        source_acquisition_feedback_count=6,
        source_acquisition_evidence_ref=first_ref,
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    after_second = append_qualified_procedure_archive(
        archive=after_first,
        procedure=second,
        source_acquisition_feedback_count=5,
        source_acquisition_evidence_ref=second_ref,
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    reloaded = json.loads(json.dumps(after_second))

    assert archive["entries"] == []
    assert len(after_first["entries"]) == 1
    assert verify_qualified_procedure_archive(
        archive=reloaded,
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )["generation_count"] == 2
    rows = qualified_procedure_archive_source_rows(reloaded)
    assert [row["procedure"]["qualified_procedure_digest"] for row in rows] == [
        first["qualified_procedure_digest"], second["qualified_procedure_digest"]]

    tampered = dict(reloaded)
    tampered["entries"] = [dict(reloaded["entries"][0]),
        dict(reloaded["entries"][1])]
    tampered["entries"][1]["previous_archive_digest"] = "sha256:" + "0" * 64
    with pytest.raises(ValueError,
            match="qualified_procedure_archive_lineage_invalid"):
        verify_qualified_procedure_archive(
            archive=tampered,
            qualification_evidence_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
        )


def test_persisted_archive_reloads_in_fresh_process(tmp_path: Path) -> None:
    procedure = _qualified(18)
    archive = append_qualified_procedure_archive(
        archive=create_qualified_procedure_archive(archive_id="restart-pilot-v1"),
        procedure=procedure,
        source_acquisition_feedback_count=7,
        source_acquisition_evidence_ref={
            "evidence_id": "restart-acquisition-v1",
            "evidence_digest": "sha256:" + "d" * 64,
            "evidence_type": "source_acquisition_feedback_ledger",
        },
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    path = tmp_path / "qualified-procedures.json"
    persisted = persist_qualified_procedure_archive(
        path=path,
        archive=archive,
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    assert persisted["file_created"] is True

    script = """
import json
import sys
from work.qualified_procedure_archive import load_qualified_procedure_archive
def verify(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}
archive, check = load_qualified_procedure_archive(path=sys.argv[1],
    qualification_evidence_verifier=verify,
    source_acquisition_evidence_verifier=verify)
print(archive["archive_id"], check["generation_count"])
"""
    child = subprocess.run([sys.executable, "-c", script, str(path)],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        check=True)

    assert child.stdout.strip() == "restart-pilot-v1 1"
    assert persisted["archive_digest"] == archive["archive_digest"]
    second = persist_qualified_procedure_archive(
        path=path,
        archive=archive,
        qualification_evidence_verifier=_verify,
        source_acquisition_evidence_verifier=_verify,
    )
    assert second["already_present"] is True


def test_composition_search_rejects_unverified_support_disjointness() -> None:
    target_digest = "sha256:" + "f" * 64
    rows = [_row(_qualified(13, multiplier=3, offset=4), 4, 13)]
    selection = _select(rows, target_digest=target_digest)

    def reject_support(*, evidence_ref, expected_bindings):
        proof = _verify(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "disjoint_from_all_source_exposures": False}
        return proof

    with pytest.raises(ValueError,
            match="qualified_procedure_composition_support_overlap"):
        search_selected_qualified_procedure_compositions(
            selection_record=selection,
            candidates=rows,
            support_examples=[
                {"probe_input": 10, "observed_answer": 34},
            ],
            source_qualification_verifier=_verify,
            source_acquisition_evidence_verifier=_verify,
            transfer_evidence_verifier=_verify,
            candidate_inventory_verifier=_verify,
            support_disjointness_evidence_ref={
                "evidence_id": "target-support-reject-v1",
                "evidence_digest": "sha256:" + "9" * 64,
                "evidence_type": "target_support_disjointness",
            },
            support_disjointness_verifier=reject_support,
        )
