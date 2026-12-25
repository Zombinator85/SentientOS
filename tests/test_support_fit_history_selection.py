from __future__ import annotations

import hashlib
import json

import pytest

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
    verify_acquisition_strategy_outcome_record,
)
from work.bounded_executable_procedure_composition import (
    evaluate_program, search_compositions,
    verify_qualified_executable_procedure,
)
from work.executable_developmental_candidate import AFFINE_FAMILY, induce
from work.support_fit_history_selection import (
    build_support_fit_strategy_outcome_record,
    build_support_fit_strategy_outcome_receipt_bundle,
    qualify_history_selected_support_fit,
    reverify_support_fit_lineage_history_selection,
    select_support_fit_lineage_by_history,
)
from work.strategy_feedback_trace_contract import (
    build_strategy_execution_receipt,
    build_strategy_feedback_trace_receipt,
)


pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    body = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(body).hexdigest()


def _proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _permission_proof(*, record, permission_inventory_digest):
    return {"record_digest": record["record_digest"],
        "candidate_selection_digest": record["candidate_selection_digest"],
        "permission_inventory_digest": permission_inventory_digest,
        "verified": True}


def _source_candidate(multiplier: int, offset: int, index: int) -> dict:
    return induce({
        "schema_version": "sentientos.executable_candidate_induction_request:v1",
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
        "target_probes_included": True,
        "task_descriptor": {"task_family_id": AFFINE_FAMILY,
            "task_digest": _digest({"source_task": index}),
            "probe_inputs": [100, 101]},
        "target_support_examples": [
            {"probe_input": x, "observed_answer": multiplier * x + offset,
                "evaluator_correct": True} for x in (0, 2)],
    })["candidate"]


def _outcome(*, candidate: str, index: int, qualified: bool,
        pair_evaluations: int, profile: str, archive: str) -> dict:
    return build_acquisition_strategy_outcome_record(
        record_id=f"candidate-{index}", strategy_id=candidate,
        strategy_revision_digest=candidate,
        source_task_digest=_digest({"source_task": index}),
        task_profile_digest=profile,
        procedure_archive_digest=archive,
        termination_status="qualified" if qualified else "failed",
        pair_evaluations=pair_evaluations,
        candidate_example_evaluations=pair_evaluations // 2,
        feedback_label_count=2, selection_work_units=1,
        elapsed_ns=pair_evaluations * 100,
        peak_memory_bytes=pair_evaluations * 8,
        evidence_ref={"evidence_id": f"score-{index}",
            "evidence_digest": _digest({"score": index}),
            "evidence_type": "independently_scored_strategy_outcome"},
        candidate_selection_digest=_digest({"selection": index}),
        qualified_procedure_digest=(
            _digest({"qualified_procedure": index}) if qualified else None),
        evidence_verifier=_proof)


def _inputs(search_result: dict, *, records: list[dict], profile: str,
        archive: str, permission: str) -> dict:
    return {"search_result": search_result,
        "task_profile_digest": profile,
        "procedure_archive_digest": archive,
        "permission_inventory_digest": permission,
        "history_records": records,
        "history_inventory_evidence_ref": {
            "evidence_id": "history-inventory-v1",
            "evidence_digest": _digest({"history_inventory": 1}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "history_inventory_verifier": _proof,
        "outcome_evidence_verifier": _proof,
        "history_permission_inventory_verifier": _permission_proof}


def test_equivalent_lineages_share_history_but_keep_exact_selection():
    result = search_compositions(
        source_candidates=[_source_candidate(2, 1, 1),
            _source_candidate(3, 2, 2)],
        support_examples=[{"probe_input": 1, "observed_answer": 11},
            {"probe_input": 2, "observed_answer": 17}])
    candidates = [row["program_digest"]
        for row in result["support_fit_lineage_programs"]]
    assert len(candidates) == 2
    semantic = result["support_fit_lineage_programs"][0][
        "program_semantic_digest"]
    assert all(row["program_semantic_digest"] == semantic
        for row in result["support_fit_lineage_programs"])
    profile = _digest({"profile": "fresh-same-signature"})
    archive = _digest({"archive": result["source_candidate_inventory_digests"]})
    permission = _digest({"permissions": result[
        "source_candidate_inventory_digests"]})
    records = [
        _outcome(candidate=semantic, index=1, qualified=False,
            pair_evaluations=20, profile=profile, archive=archive),
        _outcome(candidate=semantic, index=2, qualified=False,
            pair_evaluations=18, profile=profile, archive=archive),
        _outcome(candidate=semantic, index=3, qualified=True,
            pair_evaluations=30, profile=profile, archive=archive),
        _outcome(candidate=semantic, index=4, qualified=True,
            pair_evaluations=28, profile=profile, archive=archive),
    ]
    shared = _inputs(result, records=[], profile=profile, archive=archive,
        permission=permission)
    shared["default_lineage_program_digest"] = candidates[0]
    control = select_support_fit_lineage_by_history(**shared)
    treatment_inputs = {**shared, "history_records": records}
    history_events = []
    treatment = select_support_fit_lineage_by_history(
        **treatment_inputs,
        event_observer=lambda kind, details: history_events.append(
            (kind, dict(details))))

    expected_lineage = candidates[0]
    assert control["selected_lineage_program_digest"] == expected_lineage
    assert treatment["selected_lineage_program_digest"] == expected_lineage
    assert treatment["selected_program_semantic_digest"] == semantic
    assert treatment["history_selection_record"]["strategy_estimates"][0][
        "observation_count"] == 4
    assert treatment["history_selection_record"]["strategy_estimates"][0][
        "qualified_count"] == 2
    assert treatment["search_digest"] == result["search_digest"]
    assert treatment["support_fit_lineage_inventory_digest"] == control[
        "support_fit_lineage_inventory_digest"]
    assert treatment["eligible_lineage_program_digests"] == control[
        "eligible_lineage_program_digests"]
    assert treatment["history_records_scanned"] == 4
    assert sum(kind == "selection_work_unit"
        and details.get("work_kind") == "verified_permission_inventory"
        for kind, details in history_events) == 4
    assert sum(kind == "selection_work_unit"
        and details.get("work_kind") == "verified_history_outcome"
        for kind, details in history_events) == 4
    assert treatment["answer_values_recorded"] is False
    assert treatment["permission_inventory_reverified"] is False
    assert treatment["authority"] is False
    replay = reverify_support_fit_lineage_history_selection(
        selection_record=treatment, **treatment_inputs)
    assert replay["same_search_inventory_reverified"] is True
    assert replay["history_reverified"] is True

    qualification_events = []
    qualification = qualify_history_selected_support_fit(
        selection_record=treatment,
        selection_inputs=treatment_inputs,
        qualification_inputs={
            "target_task_digest": _digest({"target": "fresh"}),
            "target_task_family_id": AFFINE_FAMILY,
            "target_recurrence_context_id": "ctx_" + "a" * 64,
            "target_recurrence_context_status": "stable",
            "active_model_identity_digest": _digest({"model": "fixture"}),
            "qualification_probe_inputs": list(range(100, 112)),
            "prior_exposed_probe_input_digests": result[
                "support_input_digests"],
            "correct_count": 12, "wrong_count": 0, "abstained_count": 0,
            "qualification_evidence_ref": {
                "evidence_id": "qualified-lineage-v1",
                "evidence_digest": _digest({"qualification": 1}),
                "evidence_type": "independent_procedure_qualification"},
            "evidence_verifier": _proof,
        },
        event_observer=lambda kind, details: qualification_events.append(
            (kind, dict(details))))
    assert len(qualification_events) == 1
    assert qualification_events[0][0] == "qualification"
    assert qualification_events[0][1]["program_digest"] == expected_lineage
    assert qualification_events[0][1]["qualification_probe_count"] == 12
    assert qualification["qualified_procedure"]["program_digest"] == expected_lineage
    assert qualification["qualified_procedure"]["candidate_selection_digest"] == (
        treatment["selection_digest"])
    assert qualification["qualified_procedure"]["schema_version"] == (
        "sentientos.qualified_executable_procedure:v4")
    assert qualification["qualified_procedure"]["search_digest"] == (
        result["search_digest"])
    assert qualification["cross_context_transfer_qualified"] is False
    outcome = build_support_fit_strategy_outcome_record(
        record_id="next-history-qualified-1",
        selection_record=treatment,
        selection_inputs=treatment_inputs,
        source_task_digest=qualification["qualified_procedure"][
            "target_task_digest"],
        termination_status="qualified",
        qualified_procedure=qualification["qualified_procedure"],
        pair_evaluations=12, candidate_example_evaluations=24,
        feedback_label_count=2, selection_work_units=6,
        elapsed_ns=1000, peak_memory_bytes=4096,
        outcome_evidence_ref={"evidence_id": "outcome-1",
            "evidence_digest": _digest({"outcome": 1}),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualification_evidence_verifier=_proof)
    assert outcome["schema_version"] == "sentientos.acquisition_strategy_outcome:v2"
    assert outcome["candidate_selection_digest"] == treatment["selection_digest"]
    assert outcome["qualified_procedure_digest"] == qualification[
        "qualified_procedure"]["qualified_procedure_digest"]
    verified_outcome = verify_acquisition_strategy_outcome_record(
        record=outcome, evidence_verifier=_proof)
    assert verified_outcome["scorer_receipt_reverified"] is True
    outcome_task_digest = qualification["qualified_procedure"][
        "target_task_digest"]
    event_kinds = (["pair_evaluation"] * 12
        + ["candidate_example_evaluation"] * 24
        + ["source_feedback_label"] * 2
        + ["selection_work_unit"] * 6
        + ["qualification"])
    event_rows = [{"event_index": index,
        "event_digest": _digest({"event": index}),
        "event_kind": kind, "occurred": True}
        for index, kind in enumerate(event_kinds)]
    trace = build_strategy_feedback_trace_receipt(
        record_id="next-history-qualified-receipt-1",
        strategy_id=treatment["selected_program_semantic_digest"],
        strategy_revision_digest=treatment[
            "selected_program_semantic_digest"],
        source_task_digest=outcome_task_digest,
        task_profile_digest=profile,
        procedure_archive_digest=archive,
        event_rows=event_rows,
        evidence_ref={"evidence_id": "trace-qualified-1",
            "evidence_digest": _digest({"trace": 1}),
            "evidence_type": "verified_strategy_feedback_trace"},
        evidence_verifier=_proof)
    execution = build_strategy_execution_receipt(
        record_id=trace["record_id"], strategy_id=trace["strategy_id"],
        strategy_revision_digest=trace["strategy_revision_digest"],
        source_task_digest=trace["source_task_digest"],
        task_profile_digest=trace["task_profile_digest"],
        procedure_archive_digest=trace["procedure_archive_digest"],
        event_rows_digest=trace["event_rows_digest"], elapsed_ns=1000,
        peak_memory_bytes=4096,
        evidence_ref={"evidence_id": "execution-qualified-1",
            "evidence_digest": _digest({"execution": 1}),
            "evidence_type": "verified_strategy_execution_receipt"},
        evidence_verifier=_proof)
    receipt_bundle = build_support_fit_strategy_outcome_receipt_bundle(
        selection_record=treatment, selection_inputs=treatment_inputs,
        termination_status="qualified",
        qualified_procedure=qualification["qualified_procedure"],
        feedback_trace_receipt=trace,
        feedback_trace_evidence_verifier=_proof,
        execution_receipt=execution, execution_evidence_verifier=_proof,
        outcome_evidence_ref={"evidence_id": "outcome-bundle-1",
            "evidence_digest": _digest({"outcome_bundle": 1}),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof,
        qualification_evidence_verifier=_proof)
    receipt_outcome = receipt_bundle["outcome_record"]
    assert receipt_outcome["candidate_selection_digest"] == treatment[
        "selection_digest"]
    assert receipt_outcome["pair_evaluations"] == 12
    assert receipt_outcome["candidate_example_evaluations"] == 24
    assert receipt_outcome["feedback_label_count"] == 2
    assert receipt_outcome["selection_work_units"] == 6
    assert receipt_outcome["elapsed_ns"] == 1000
    assert receipt_outcome["peak_memory_bytes"] == 4096
    failed_outcome = build_support_fit_strategy_outcome_record(
        record_id="next-history-failed-2",
        selection_record=treatment,
        selection_inputs=treatment_inputs,
        source_task_digest=_digest({"failed_task": 2}),
        termination_status="failed", qualified_procedure=None,
        pair_evaluations=12, candidate_example_evaluations=24,
        feedback_label_count=3, selection_work_units=6,
        elapsed_ns=1200, peak_memory_bytes=4096,
        outcome_evidence_ref={"evidence_id": "outcome-2",
            "evidence_digest": _digest({"outcome": 2}),
            "evidence_type": "independently_scored_strategy_outcome"},
        outcome_evidence_verifier=_proof)
    assert failed_outcome["termination_status"] == "failed"
    assert failed_outcome["qualified_procedure_digest"] is None
    next_task = select_support_fit_lineage_by_history(
        **{**shared, "history_records": [outcome, failed_outcome]})
    assert next_task["selected_lineage_program_digest"] == expected_lineage
    assert next_task["history_records_scanned"] == 2


def test_replay_rejects_changed_search_lineage_inventory():
    result = search_compositions(
        source_candidates=[_source_candidate(2, 1, 11),
            _source_candidate(3, 2, 12)],
        support_examples=[{"probe_input": 1, "observed_answer": 11},
            {"probe_input": 2, "observed_answer": 17}])
    profile = _digest({"profile": 2})
    archive = _digest({"archive": 2})
    inputs = _inputs(result, records=[], profile=profile, archive=archive,
        permission=_digest({"permission": 2}))
    selected = select_support_fit_lineage_by_history(**inputs)
    changed = dict(result)
    changed["support_fit_lineage_programs"] = list(
        reversed(result["support_fit_lineage_programs"]))
    # Reordering is canonicalized; a changed search receipt is rejected.
    changed["search_digest"] = _digest({"tampered": True})
    with pytest.raises(ValueError, match="procedure_composition_search_digest_mismatch"):
        reverify_support_fit_lineage_history_selection(
            selection_record=selected,
            **{**inputs, "search_result": changed})


def test_history_rejects_outcomes_without_candidate_selection_binding():
    result = search_compositions(
        source_candidates=[_source_candidate(2, 1, 31),
            _source_candidate(3, 2, 32)],
        support_examples=[{"probe_input": 1, "observed_answer": 11},
            {"probe_input": 2, "observed_answer": 17}])
    semantic = result["support_fit_lineage_programs"][0][
        "program_semantic_digest"]
    profile = _digest({"profile": "candidate-bound-outcomes"})
    archive = _digest({"archive": "candidate-bound-outcomes"})
    legacy = build_acquisition_strategy_outcome_record(
        record_id="unbound-legacy-outcome", strategy_id=semantic,
        strategy_revision_digest=semantic,
        source_task_digest=_digest({"source": "legacy"}),
        task_profile_digest=profile, procedure_archive_digest=archive,
        termination_status="qualified", pair_evaluations=1,
        candidate_example_evaluations=1, feedback_label_count=1,
        selection_work_units=1, elapsed_ns=1, peak_memory_bytes=1,
        evidence_ref={"evidence_id": "legacy-score",
            "evidence_digest": _digest({"score": "legacy"}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=_proof)
    inputs = _inputs(result, records=[legacy], profile=profile,
        archive=archive, permission=_digest({"permission": "legacy"}))
    with pytest.raises(ValueError,
            match="support_fit_history_candidate_evidence_required"):
        select_support_fit_lineage_by_history(**inputs)


def test_history_rejects_permission_inventory_mismatch():
    result = search_compositions(
        source_candidates=[_source_candidate(2, 3, 41),
            _source_candidate(3, 2, 42)],
        support_examples=[{"probe_input": 1, "observed_answer": 5}])
    semantic = result["support_fit_lineage_programs"][0][
        "program_semantic_digest"]
    profile = _digest({"profile": "permission-isolation"})
    archive = _digest({"archive": "permission-isolation"})
    permission = _digest({"permission_inventory": "current"})
    record = _outcome(candidate=semantic, index=43, qualified=True,
        pair_evaluations=12, profile=profile, archive=archive)
    inputs = _inputs(result, records=[record], profile=profile,
        archive=archive, permission=permission)

    def mismatched_permission_proof(*, record, permission_inventory_digest):
        return {"record_digest": record["record_digest"],
            "candidate_selection_digest": record[
                "candidate_selection_digest"],
            "permission_inventory_digest": _digest({"permission": "other"}),
            "verified": True}

    inputs["history_permission_inventory_verifier"] = (
        mismatched_permission_proof)
    with pytest.raises(ValueError,
            match="support_fit_history_permission_inventory_unverified"):
        select_support_fit_lineage_by_history(**inputs)


def test_history_choice_can_disambiguate_then_qualify_one_fit():
    result = search_compositions(
        source_candidates=[_source_candidate(2, 3, 21),
            _source_candidate(3, 2, 22)],
        support_examples=[{"probe_input": 1, "observed_answer": 5}])
    assert result["status"] == "ambiguous_support_fit"
    candidates = [row["program_digest"]
        for row in result["support_fit_lineage_programs"]]
    assert len(candidates) >= 2
    profile = _digest({"profile": "ambiguous-fresh-target"})
    archive = _digest({"archive": "same-fixed-library"})
    target_candidate = candidates[1]
    target_semantic = next(row["program_semantic_digest"] for row in
        result["support_fit_lineage_programs"]
        if row["program_digest"] == target_candidate)
    records = [_outcome(candidate=target_semantic, index=index,
        qualified=True, pair_evaluations=20 + index, profile=profile,
        archive=archive) for index in (5, 6)]
    inputs = _inputs(result, records=records, profile=profile, archive=archive,
        permission=_digest({"permissions": "same-fixed-library"}))
    inputs["default_lineage_program_digest"] = candidates[0]
    selection = select_support_fit_lineage_by_history(**inputs)
    target_lineages = selection["semantic_strategy_lineage_inventory"][
        target_semantic]
    selected_lineage = target_lineages[0]
    assert selection["selected_program_semantic_digest"] == target_semantic
    assert selection["selected_lineage_program_digest"] == selected_lineage

    selected_program = next(row["program"]
        for row in result["support_fit_lineage_programs"]
        if row["program_digest"] == selected_lineage)
    qualification_inputs = {
        "target_task_digest": _digest({"ambiguous_target": True}),
        "target_task_family_id": AFFINE_FAMILY,
        "target_recurrence_context_id": "ctx_" + "b" * 64,
        "target_recurrence_context_status": "stable",
        "active_model_identity_digest": _digest({"model": "fixture"}),
        "qualification_probe_inputs": list(range(200, 212)),
        "prior_exposed_probe_input_digests": result[
            "support_input_digests"],
        "correct_count": 12, "wrong_count": 0, "abstained_count": 0,
        "qualification_evidence_ref": {
            "evidence_id": "ambiguous-fit-qualification-v1",
            "evidence_digest": _digest({"qualification": "ambiguous"}),
            "evidence_type": "independent_procedure_qualification"},
        "evidence_verifier": _proof,
    }
    qualified = qualify_history_selected_support_fit(
        selection_record=selection, selection_inputs=inputs,
        qualification_inputs=qualification_inputs)
    assert qualified["qualified_procedure"]["program_digest"] == selected_lineage
    assert qualified["qualified_procedure"]["program"] == selected_program
    assert qualified["qualified_procedure"]["candidate_selection_digest"] == (
        selection["selection_digest"])
    verified = verify_qualified_executable_procedure(
        qualified["qualified_procedure"], evidence_verifier=_proof)
    assert verified["candidate_selection_binding_reverified"] is True
