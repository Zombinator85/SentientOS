from __future__ import annotations

import hashlib
import json

import pytest

from work.acquisition_strategy_history_ablation import (
    build_consolidated_acquisition_strategy_history,
    build_acquisition_strategy_outcome_record,
    reverify_experiment_acquisition_strategy_selection,
    select_experiment_acquisition_strategy_from_consolidated_history,
    select_experiment_acquisition_strategy,
    verify_acquisition_strategy_outcome_record,
    verify_consolidated_acquisition_strategy_history,
)

pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _outcome(strategy_id: str, record_id: str, *, qualified: bool,
        work: int, task_profile: str, archive: str) -> dict:
    return build_acquisition_strategy_outcome_record(
        record_id=record_id,
        strategy_id=strategy_id,
        strategy_revision_digest=_digest({"strategy": strategy_id}),
        source_task_digest=_digest({"task": record_id}),
        task_profile_digest=task_profile,
        procedure_archive_digest=archive,
        termination_status="qualified" if qualified else "timed_out",
        pair_evaluations=work,
        candidate_example_evaluations=work // 2,
        feedback_label_count=2,
        selection_work_units=1,
        elapsed_ns=work * 100,
        peak_memory_bytes=work * 8,
        evidence_ref={"evidence_id": "score-" + record_id,
            "evidence_digest": _digest({"score": record_id}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=_proof)


def _select(records, *, inventory_ok=True):
    revisions = {key: _digest({"strategy": key}) for key in ("legacy", "indexed")}

    def inventory_verifier(*, evidence_ref, expected_bindings):
        proof = _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        if not inventory_ok:
            proof["bindings"] = {**expected_bindings,
                "history_record_count": expected_bindings[
                    "history_record_count"] + 1}
        return proof

    inputs = _selection_inputs(records, inventory_verifier)
    return select_experiment_acquisition_strategy(**inputs)


def _selection_inputs(records, inventory_verifier, *,
        history_task_profile_digests=None):
    revisions = {key: _digest({"strategy": key})
        for key in ("legacy", "indexed")}
    return dict(
        strategy_revision_digests=revisions,
        default_strategy_id="legacy",
        task_profile_digest=_digest({"profile": "small-text"}),
        procedure_archive_digest=_digest({"archive": "frozen"}),
        history_records=records,
        history_inventory_evidence_ref={"evidence_id": "inventory-1",
            "evidence_digest": _digest({"inventory": 1}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        history_inventory_verifier=inventory_verifier,
        outcome_evidence_verifier=_proof,
        history_task_profile_digests=history_task_profile_digests,
    )


@pytest.fixture
def matching_records():
    profile = _digest({"profile": "small-text"})
    archive = _digest({"archive": "frozen"})
    return [
        _outcome("legacy", "l1", qualified=True, work=90,
            task_profile=profile, archive=archive),
        _outcome("legacy", "l2", qualified=True, work=100,
            task_profile=profile, archive=archive),
        _outcome("indexed", "i1", qualified=True, work=40,
            task_profile=profile, archive=archive),
        _outcome("indexed", "i2", qualified=True, work=50,
            task_profile=profile, archive=archive),
    ]


def test_history_selects_lower_work_strategy_after_equal_success(
        matching_records):
    selection = _select(matching_records)

    assert selection["selected_strategy_id"] == "indexed"
    assert selection["fallback_reason"] is None
    assert selection["minimum_observations_per_strategy"] == 2
    assert selection["strategy_observation_counts"] == {
        "indexed": 2, "legacy": 2}
    assert selection["selection_work_units"] == 6
    assert selection["outcome_receipt_rechecks"] == len(matching_records)
    assert selection["history_inventory_receipt_rechecks"] == 1
    assert selection["outcome_evidence_reverified"] is True
    assert selection["history_inventory_reverified"] is True
    assert selection["answer_values_recorded"] is False
    assert selection["heldout_answers_accessed"] is False

    replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=selection,
        **_selection_inputs(matching_records, _proof))
    assert replay["selection_digest"] == selection["selection_digest"]
    assert replay["schema_version"].endswith(":v2")
    assert replay["outcome_receipt_rechecks"] == len(matching_records)
    assert replay["history_inventory_receipt_rechecks"] == 1
    tampered = {**selection, "selected_strategy_id": "legacy"}
    with pytest.raises(ValueError,
            match="acquisition_strategy_history_selection_replay_mismatch"):
        reverify_experiment_acquisition_strategy_selection(
            selection_record=tampered,
            **_selection_inputs(matching_records, _proof))


def test_selection_replay_preserves_v2_receipt_compatibility(
        matching_records):
    selection = _select(matching_records)
    v3_semantic = {key: value for key, value in selection.items()
        if key not in {"outcome_receipt_rechecks",
            "history_inventory_receipt_rechecks", "selection_digest"}}
    v3_semantic["schema_version"] = (
        "sentientos.acquisition_strategy_history_selection:v3")
    v3 = {**v3_semantic, "selection_digest": _digest(v3_semantic)}

    v3_replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=v3,
        **_selection_inputs(matching_records, _proof))
    assert v3_replay["selection_digest"] == v3["selection_digest"]

    legacy_semantic = {key: value for key, value in selection.items()
        if key not in {"minimum_observations_per_strategy",
            "strategy_observation_counts", "outcome_receipt_rechecks",
            "history_inventory_receipt_rechecks", "selection_digest"}}
    legacy_semantic["schema_version"] = (
        "sentientos.acquisition_strategy_history_selection:v2")
    legacy = {**legacy_semantic, "selection_digest": _digest(legacy_semantic)}

    replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=legacy,
        **_selection_inputs(matching_records, _proof))

    assert replay["selection_digest"] == legacy["selection_digest"]


def test_selection_receipt_recheck_counts_match_verifier_calls(matching_records):
    calls = {"outcome": 0, "inventory": 0}

    def inventory_verifier(*, evidence_ref, expected_bindings):
        calls["inventory"] += 1
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    def outcome_verifier(*, evidence_ref, expected_bindings):
        calls["outcome"] += 1
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    inputs = _selection_inputs(matching_records, inventory_verifier)
    inputs["outcome_evidence_verifier"] = outcome_verifier
    selection = select_experiment_acquisition_strategy(**inputs)

    assert calls == {"outcome": len(matching_records), "inventory": 1}
    assert selection["outcome_receipt_rechecks"] == calls["outcome"]
    assert selection["history_inventory_receipt_rechecks"] == calls[
        "inventory"]

    calls.update(outcome=0, inventory=0)
    replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=selection, **inputs)
    assert calls == {"outcome": len(matching_records), "inventory": 1}
    assert replay["outcome_receipt_rechecks"] == calls["outcome"]
    assert replay["history_inventory_receipt_rechecks"] == calls[
        "inventory"]


def test_independent_score_receipt_binds_fields_without_digest_cycle():
    observed = {}

    def recording_proof(*, evidence_ref, expected_bindings):
        observed.update(expected_bindings)
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    record = build_acquisition_strategy_outcome_record(
        record_id="record-cycle-check", strategy_id="legacy",
        strategy_revision_digest=_digest({"strategy": "legacy"}),
        source_task_digest=_digest({"task": "predecessor-1"}),
        task_profile_digest=_digest({"profile": "text-text"}),
        procedure_archive_digest=_digest({"archive": "frozen"}),
        termination_status="qualified", pair_evaluations=12,
        candidate_example_evaluations=8, feedback_label_count=2,
        selection_work_units=0, elapsed_ns=100, peak_memory_bytes=512,
        evidence_ref={"evidence_id": "score-cycle-check",
            "evidence_digest": _digest({"score": "cycle-check"}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=recording_proof)

    assert "record_digest" not in observed
    assert observed["pair_evaluations"] == 12
    assert record["record_digest"] == _digest({key: value
        for key, value in record.items() if key != "record_digest"})


def test_history_keeps_failures_in_qualification_rate(matching_records):
    matching_records[2] = _outcome("indexed", "i1", qualified=False,
        work=1, task_profile=_digest({"profile": "small-text"}),
        archive=_digest({"archive": "frozen"}))
    matching_records[3] = _outcome("indexed", "i2", qualified=False,
        work=1, task_profile=_digest({"profile": "small-text"}),
        archive=_digest({"archive": "frozen"}))

    selection = _select(matching_records)

    assert selection["selected_strategy_id"] == "legacy"
    indexed = next(row for row in selection["strategy_estimates"]
        if row["strategy_id"] == "indexed")
    assert indexed["qualification_rate_numerator"] == 0
    assert indexed["qualification_rate_denominator"] == 2


def test_repeated_strategy_outcome_for_same_task_is_rejected(matching_records):
    duplicate = _outcome("legacy", "l1-repeat", qualified=False, work=1,
        task_profile=_digest({"profile": "small-text"}),
        archive=_digest({"archive": "frozen"}))
    duplicate["source_task_digest"] = matching_records[0]["source_task_digest"]
    duplicate["record_digest"] = _digest({key: value
        for key, value in duplicate.items() if key != "record_digest"})

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_duplicate_strategy_task"):
        _select([*matching_records, duplicate])


def test_exact_strategy_tie_prefers_frozen_default():
    profile = _digest({"profile": "small-text"})
    archive = _digest({"archive": "frozen"})
    records = [_outcome(strategy, f"tie-{strategy}-{index}",
        qualified=True, work=20, task_profile=profile, archive=archive)
        for strategy in ("legacy", "indexed") for index in range(2)]

    selection = _select(records)

    assert selection["selected_strategy_id"] == "legacy"
    assert selection["selection_objective"][-2] == "default_strategy_first"


def test_empty_or_thin_history_uses_default(matching_records):
    selection = _select(matching_records[:1])

    assert selection["selected_strategy_id"] == "legacy"
    assert selection["fallback_reason"] == "insufficient_matching_history"
    assert selection["minimum_observations_per_strategy"] == 2
    assert selection["strategy_observation_counts"] == {
        "indexed": 0, "legacy": 1}


def test_no_matching_history_reports_zero_observations_for_each_strategy():
    records = [_outcome(strategy, f"other-profile-{strategy}-{index}",
        qualified=True, work=10,
        task_profile=_digest({"profile": "different"}),
        archive=_digest({"archive": "frozen"}))
        for strategy in ("legacy", "indexed") for index in range(2)]

    selection = _select(records)

    assert selection["matching_history_record_count"] == 0
    assert selection["fallback_reason"] == "insufficient_matching_history"
    assert selection["strategy_observation_counts"] == {
        "indexed": 0, "legacy": 0}


def test_explicit_profile_scope_transfers_strategy_history_to_new_profile():
    training_profile = _digest({"profile": "training"})
    archive = _digest({"archive": "frozen"})
    records = [
        _outcome("legacy", f"legacy-{index}", qualified=False, work=80,
            task_profile=training_profile, archive=archive)
        for index in range(2)
    ] + [
        _outcome("indexed", f"indexed-{index}", qualified=True, work=100,
            task_profile=training_profile, archive=archive)
        for index in range(2)
    ]
    inputs = _selection_inputs(records, _proof,
        history_task_profile_digests=[training_profile])

    selection = select_experiment_acquisition_strategy(**inputs)

    assert selection["schema_version"] == (
        "sentientos.acquisition_strategy_history_selection:v4")
    assert selection["task_profile_digest"] == _digest(
        {"profile": "small-text"})
    assert selection["history_task_profile_digests"] == [training_profile]
    assert selection["matching_history_record_count"] == 4
    assert selection["selected_strategy_id"] == "indexed"
    replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=selection, **inputs)
    assert replay["selection_digest"] == selection["selection_digest"]


def test_explicit_archive_scope_transfers_history_across_frozen_archives():
    training_profile = _digest({"profile": "source-family"})
    target_profile = _digest({"profile": "excluded-target-family"})
    source_archives = [_digest({"archive": key})
        for key in ("source-a", "source-b")]
    target_archive = _digest({"archive": "target-family"})
    records = [
        _outcome("legacy", f"cross-archive-legacy-{index}",
            qualified=False, work=80, task_profile=training_profile,
            archive=source_archives[index])
        for index in range(2)
    ] + [
        _outcome("indexed", f"cross-archive-indexed-{index}",
            qualified=True, work=100, task_profile=training_profile,
            archive=source_archives[index])
        for index in range(2)
    ]
    inventory_scopes = []

    def inventory_verifier(*, evidence_ref, expected_bindings):
        inventory_scopes.append(expected_bindings[
            "history_procedure_archive_digests"])
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    inputs = _selection_inputs(records, inventory_verifier,
        history_task_profile_digests=[training_profile])
    inputs["task_profile_digest"] = target_profile
    inputs["procedure_archive_digest"] = target_archive
    inputs["history_procedure_archive_digests"] = source_archives

    selection = select_experiment_acquisition_strategy(**inputs)

    assert selection["schema_version"] == (
        "sentientos.acquisition_strategy_history_selection:v5")
    assert selection["history_procedure_archive_digests"] == sorted(
        source_archives)
    assert selection["matching_history_record_count"] == 4
    assert selection["selected_strategy_id"] == "indexed"
    assert inventory_scopes == [sorted(source_archives)]
    replay = reverify_experiment_acquisition_strategy_selection(
        selection_record=selection, **inputs)
    assert replay["selection_digest"] == selection["selection_digest"]


def test_archive_scope_ignores_unlisted_source_archives():
    source_profile = _digest({"profile": "source-family"})
    listed_archive = _digest({"archive": "listed"})
    actual_archive = _digest({"archive": "unlisted"})
    records = [_outcome(strategy, f"unlisted-{strategy}-{index}",
        qualified=True, work=1, task_profile=source_profile,
        archive=actual_archive)
        for strategy in ("legacy", "indexed") for index in range(2)]
    inputs = _selection_inputs(records, _proof,
        history_task_profile_digests=[source_profile])
    inputs["history_procedure_archive_digests"] = [listed_archive]

    selection = select_experiment_acquisition_strategy(**inputs)

    assert selection["matching_history_record_count"] == 0
    assert selection["selected_strategy_id"] == "legacy"
    assert selection["fallback_reason"] == "insufficient_matching_history"


def test_unknown_cost_measurements_remain_none_in_v3_receipt():
    observed = {}

    def recording_proof(*, evidence_ref, expected_bindings):
        observed.update(expected_bindings)
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    record = build_acquisition_strategy_outcome_record(
        record_id="unknown-costs", strategy_id="legacy",
        strategy_revision_digest=_digest({"strategy": "legacy"}),
        source_task_digest=_digest({"task": "unknown-costs"}),
        task_profile_digest=_digest({"profile": "text-text"}),
        procedure_archive_digest=_digest({"archive": "frozen"}),
        termination_status="qualified", pair_evaluations=12,
        candidate_example_evaluations=8, feedback_label_count=2,
        selection_work_units=1, elapsed_ns=None, peak_memory_bytes=512,
        candidate_selection_digest=_digest({"selection": "unknown-costs"}),
        qualified_procedure_digest=_digest({"procedure": "qualified"}),
        evidence_ref={"evidence_id": "score-unknown-costs",
            "evidence_digest": _digest({"score": "unknown-costs"}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=recording_proof)

    assert record["schema_version"] == (
        "sentientos.acquisition_strategy_outcome:v3")
    assert record["elapsed_ns"] is None
    assert observed["elapsed_ns"] is None
    assert verify_acquisition_strategy_outcome_record(
        record=record, evidence_verifier=_proof)["scorer_receipt_reverified"]


def test_unknown_required_outcome_costs_fail_closed():
    with pytest.raises(ValueError,
            match="acquisition_strategy_outcome_input_invalid"):
        build_acquisition_strategy_outcome_record(
            record_id="unknown-required-cost", strategy_id="legacy",
            strategy_revision_digest=_digest({"strategy": "legacy"}),
            source_task_digest=_digest({"task": "unknown-required-cost"}),
            task_profile_digest=_digest({"profile": "text-text"}),
            procedure_archive_digest=_digest({"archive": "frozen"}),
            termination_status="qualified", pair_evaluations=None,
            candidate_example_evaluations=8, feedback_label_count=2,
            selection_work_units=1, elapsed_ns=10, peak_memory_bytes=512,
            evidence_ref={"evidence_id": "score-unknown-required-cost",
                "evidence_digest": _digest({"score": "unknown-required-cost"}),
                "evidence_type": "independently_scored_strategy_outcome"},
            evidence_verifier=_proof)


def test_default_profile_scope_keeps_cross_profile_history_isolated():
    training_profile = _digest({"profile": "training"})
    archive = _digest({"archive": "frozen"})
    records = [_outcome(strategy, f"cross-{strategy}-{index}",
        qualified=True, work=1, task_profile=training_profile, archive=archive)
        for strategy in ("legacy", "indexed") for index in range(2)]

    selection = _select(records)

    assert selection["history_task_profile_digests"] == [
        _digest({"profile": "small-text"})]
    assert selection["matching_history_record_count"] == 0
    assert selection["selected_strategy_id"] == "legacy"


def test_explicit_profile_scope_rejects_evaluation_profile(matching_records):
    target_profile = _digest({"profile": "small-text"})
    inputs = _selection_inputs(matching_records, _proof,
        history_task_profile_digests=[target_profile])

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_profile_scope_includes_target"):
        select_experiment_acquisition_strategy(**inputs)


def test_explicit_profile_scope_can_allow_verified_same_profile_history(
        matching_records):
    target_profile = _digest({"profile": "small-text"})
    inputs = _selection_inputs(matching_records, _proof,
        history_task_profile_digests=[target_profile])

    selection = select_experiment_acquisition_strategy(**inputs,
        allow_same_profile_history=True)

    assert selection["history_task_profile_digests"] == [target_profile]
    assert selection["matching_history_record_count"] == len(matching_records)
    assert selection["fallback_reason"] is None


def test_other_archive_or_profile_history_cannot_influence_choice():
    records = [_outcome(strategy, f"other-{strategy}-{index}",
        qualified=True, work=1,
        task_profile=_digest({"profile": "different"}),
        archive=_digest({"archive": "different"}))
        for strategy in ("legacy", "indexed") for index in range(2)]

    selection = _select(records)

    assert selection["matching_history_record_count"] == 0
    assert selection["selected_strategy_id"] == "legacy"
    assert selection["fallback_reason"] == "insufficient_matching_history"


def test_consolidated_history_matches_raw_selection_for_excluded_profile(
        matching_records):
    source_selection = _select(matching_records)
    target_profile = _digest({"profile": "sequence-text-target"})
    selection_ref = {"evidence_id": "selection-source-1",
        "evidence_digest": _digest({"selection-source": 1}),
        "evidence_type": "independently_verified_strategy_selection"}
    summary = build_consolidated_acquisition_strategy_history(
        source_selection_record=source_selection,
        target_task_profile_digest=target_profile,
        source_selection_evidence_ref=selection_ref,
        source_selection_evidence_verifier=_proof)

    verification = verify_consolidated_acquisition_strategy_history(
        summary=summary, source_selection_evidence_verifier=_proof)
    consolidated = select_experiment_acquisition_strategy_from_consolidated_history(
        summary=summary,
        strategy_revision_digests=source_selection[
            "strategy_revision_digests"],
        default_strategy_id="legacy", task_profile_digest=target_profile,
        procedure_archive_digest=source_selection[
            "procedure_archive_digest"],
        source_selection_evidence_verifier=_proof)
    training_profile = _digest({"profile": "small-text"})
    raw_inputs = _selection_inputs(matching_records, _proof,
        history_task_profile_digests=[training_profile])
    raw_inputs["task_profile_digest"] = target_profile
    raw = select_experiment_acquisition_strategy(**raw_inputs)

    assert verification["source_selection_reverified"] is True
    assert summary["history_task_profile_digests"] == [training_profile]
    assert target_profile not in summary["history_task_profile_digests"]
    assert consolidated["selected_strategy_id"] == raw["selected_strategy_id"]
    assert consolidated["selected_strategy_id"] == "indexed"
    assert consolidated["consolidated_history_records_scanned"] == 1
    assert consolidated["selection_work_units"] == 3
    assert consolidated["source_history_records_scanned"] == 4
    assert consolidated["source_selection_work_units"] == 6
    assert consolidated["consolidation_work_units"] == 3
    assert consolidated["answer_values_recorded"] is False
    assert consolidated["heldout_answers_accessed"] is False


def test_consolidated_history_rejects_target_profile_in_source_scope(
        matching_records):
    target_profile = _digest({"profile": "not-excluded"})
    inputs = _selection_inputs(matching_records, _proof,
        history_task_profile_digests=[target_profile])
    source_selection = select_experiment_acquisition_strategy(**inputs)
    selection_ref = {"evidence_id": "selection-source-2",
        "evidence_digest": _digest({"selection-source": 2}),
        "evidence_type": "independently_verified_strategy_selection"}

    with pytest.raises(ValueError,
            match="acquisition_strategy_consolidated_history_input_invalid"):
        build_consolidated_acquisition_strategy_history(
            source_selection_record=source_selection,
            target_task_profile_digest=target_profile,
            source_selection_evidence_ref=selection_ref,
            source_selection_evidence_verifier=_proof)


def test_consolidated_history_rejects_unverified_or_tampered_source(
        matching_records):
    source_selection = _select(matching_records)
    target_profile = _digest({"profile": "sequence-target"})
    selection_ref = {"evidence_id": "selection-source-3",
        "evidence_digest": _digest({"selection-source": 3}),
        "evidence_type": "independently_verified_strategy_selection"}

    def reject_selection(*, evidence_ref, expected_bindings):
        proof = _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "source_selection_digest": _digest({"wrong": True})}
        return proof

    with pytest.raises(ValueError,
            match="acquisition_strategy_consolidated_history_source_unverified"):
        build_consolidated_acquisition_strategy_history(
            source_selection_record=source_selection,
            target_task_profile_digest=target_profile,
            source_selection_evidence_ref=selection_ref,
            source_selection_evidence_verifier=reject_selection)

    summary = build_consolidated_acquisition_strategy_history(
        source_selection_record=source_selection,
        target_task_profile_digest=target_profile,
        source_selection_evidence_ref=selection_ref,
        source_selection_evidence_verifier=_proof)
    tampered = dict(summary)
    tampered["strategy_estimates"] = []
    with pytest.raises(ValueError,
            match="acquisition_strategy_consolidated_history_digest_mismatch"):
        verify_consolidated_acquisition_strategy_history(
            summary=tampered, source_selection_evidence_verifier=_proof)


def test_consolidated_history_scope_must_match_current_strategy_archive(
        matching_records):
    source_selection = _select(matching_records)
    target_profile = _digest({"profile": "sequence-target"})
    summary = build_consolidated_acquisition_strategy_history(
        source_selection_record=source_selection,
        target_task_profile_digest=target_profile,
        source_selection_evidence_ref={"evidence_id": "selection-source-4",
            "evidence_digest": _digest({"selection-source": 4}),
            "evidence_type": "independently_verified_strategy_selection"},
        source_selection_evidence_verifier=_proof)

    with pytest.raises(ValueError,
            match="acquisition_strategy_consolidated_history_scope_mismatch"):
        select_experiment_acquisition_strategy_from_consolidated_history(
            summary=summary,
            strategy_revision_digests={
                **source_selection["strategy_revision_digests"],
                "new": _digest({"strategy": "new"})},
            default_strategy_id="legacy", task_profile_digest=target_profile,
            procedure_archive_digest=source_selection[
                "procedure_archive_digest"],
            source_selection_evidence_verifier=_proof)


def test_unverified_complete_inventory_fails_closed(matching_records):
    with pytest.raises(ValueError,
            match="acquisition_strategy_history_inventory_unverified"):
        _select(matching_records, inventory_ok=False)


def test_unverified_history_inventory_prevents_outcome_receipt_reads(
        matching_records):
    receipt_checks = []

    def reject_inventory(*, evidence_ref, expected_bindings):
        proof = _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "history_record_count": expected_bindings[
                "history_record_count"] + 1}
        return proof

    def record_receipt_check(*, evidence_ref, expected_bindings):
        receipt_checks.append(evidence_ref["evidence_id"])
        return _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)

    inputs = _selection_inputs(matching_records, reject_inventory)
    inputs["outcome_evidence_verifier"] = record_receipt_check
    with pytest.raises(ValueError,
            match="acquisition_strategy_history_inventory_unverified"):
        select_experiment_acquisition_strategy(**inputs)

    assert receipt_checks == []


def test_tampered_or_answer_bearing_outcome_is_rejected(matching_records):
    tampered = dict(matching_records[0])
    tampered["pair_evaluations"] += 1
    with pytest.raises(ValueError,
            match="acquisition_strategy_outcome_digest_mismatch"):
        _select([tampered, *matching_records[1:]])

    answer_bearing = dict(matching_records[0])
    answer_bearing["heldout_output"] = "hidden"
    with pytest.raises(ValueError, match="acquisition_strategy_outcome_invalid"):
        _select([answer_bearing, *matching_records[1:]])

    missing_receipt = dict(matching_records[0])
    missing_receipt["evidence_ref"] = None
    missing_receipt["record_digest"] = _digest({
        key: value for key, value in missing_receipt.items()
        if key != "record_digest"})
    with pytest.raises(ValueError,
            match="acquisition_strategy_outcome_evidence_invalid"):
        _select([missing_receipt, *matching_records[1:]])
