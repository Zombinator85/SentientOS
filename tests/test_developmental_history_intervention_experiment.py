from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from sentientos.developmental_history_intervention_experiment import (
    CONDITION_ORDER, COUNTERBALANCED_CONDITION_ORDER,
    SCHEDULED_HISTORY_SELECTION_SCHEMA,
    DevelopmentalExperimentStore, DevelopmentalHistoryInterventionError,
    history_condition_order_for_trial, make_protocol, qualify_history_transfer_decision,
    qualify_restoration_stable_history_association, qualify_semantic_history_decision,
    summarize, verify_protocol,
)
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import (
    ResidentCognitionObservation, ResidentDevelopmentalCognitionError,
)
from tests.test_resident_developmental_cognition import FakeInvoker, owner, snapshot

pytestmark = pytest.mark.no_legacy_skip


def protocol():
    return make_protocol(snapshot_id="snapshot", snapshot_digest="sha256:snapshot",
        current_projection_id="projection", current_projection_digest="sha256:projection",
        current_fact_ids=("fact",), record_ids=("record",), record_digests=("sha256:record",),
        record_set_digest="sha256:set", model_id="model", model_artifact_digest="sha256:model",
        active_model_identity={"model":"exact"}, active_model_identity_digest="sha256:identity",
        authority_map_digest="sha256:authority", inference_budget={"max_new_tokens":512},
        generation_posture={"temperature":0, "hardware_determinism_claimed":False},
        instruction_template_digest="sha256:template")


def test_protocol_is_deterministic_preregistered_and_tamper_detecting(tmp_path: Path) -> None:
    first = protocol(); assert first == protocol()
    store = DevelopmentalExperimentStore(tmp_path); store.persist_protocol(first)
    assert (store.protocols / f"{first.protocol_id}.json").exists()
    assert first.condition_order == ("history_present", "history_withheld", "history_restored")
    assert first.generation_posture["temperature"] == 0 and not first.grants_authority
    with pytest.raises(DevelopmentalHistoryInterventionError, match="digest_mismatch"):
        verify_protocol(replace(first, snapshot_id="tampered"))


def test_history_condition_order_counterbalances_only_present_and_withheld() -> None:
    assert history_condition_order_for_trial(0) == CONDITION_ORDER
    assert history_condition_order_for_trial(1) == COUNTERBALANCED_CONDITION_ORDER
    assert history_condition_order_for_trial(2) == CONDITION_ORDER
    assert history_condition_order_for_trial(3) == COUNTERBALANCED_CONDITION_ORDER
    assert all(order[-1] == "history_restored" for order in (
        history_condition_order_for_trial(0), history_condition_order_for_trial(1)))
    for invalid in (-1, True, 1.5):
        with pytest.raises(DevelopmentalHistoryInterventionError,
                match="trial_index_invalid"):
            history_condition_order_for_trial(invalid)  # type: ignore[arg-type]


def test_scheduled_protocol_binds_trial_index_to_condition_order() -> None:
    kwargs = asdict(protocol())
    kwargs.pop("protocol_id")
    kwargs.pop("protocol_digest")
    kwargs.pop("condition_order")
    kwargs.pop("inference_purpose")
    kwargs.pop("planned_comparisons")
    kwargs.pop("non_claims")
    kwargs["schema_version"] = SCHEDULED_HISTORY_SELECTION_SCHEMA
    kwargs["condition_order_trial_index"] = 1
    kwargs["history_selection_digest"] = "sha256:" + "a" * 64
    kwargs["history_available_records_digest"] = "sha256:" + "b" * 64

    scheduled = make_protocol(
        condition_order=COUNTERBALANCED_CONDITION_ORDER, **kwargs)
    verify_protocol(scheduled)
    assert scheduled.condition_order_trial_index == 1

    mismatched = make_protocol(condition_order=CONDITION_ORDER, **kwargs)
    with pytest.raises(DevelopmentalHistoryInterventionError,
            match="protocol_control_invalid"):
        verify_protocol(mismatched)


def test_task_family_evidence_binding_rejects_unknown_offset_times() -> None:
    run = {
        "run_digest": "sha256:run",
        "protocol": {"objective_task_descriptor": {
            "family_posture": "operator_declared_protocol_bound",
            "probe_inputs": [1], "probe_count": 1,
            "task_family_id": "integer_affine_prediction"}},
        "objective_evaluation": {
            "assessment": "preregistered_probe_suite_scored",
            "probe_count": 1, "condition_correct_counts": [1, 0, 1],
            "history_correct_probe_delta": 1},
        "objective_scores": [{"condition_id": condition,
            "score": {"correct_count": count, "score_digest": "sha256:score",
                "probe_results": [{"probe_input": 1,
                    "correct": bool(count), "abstained": False}]}}
            for condition, count in zip(
                ("history_present", "history_withheld", "history_restored"), (1, 0, 1))],
        "conditions": [{"condition_id": condition,
            "observed_at": "2026-01-01T00:00:00-00:00" if index == 0
                else "2026-01-01T00:00:01+00:00"}
            for index, condition in enumerate(
                ("history_present", "history_withheld", "history_restored"))],
    }
    store = SimpleNamespace(load_run=lambda _run_id: run)
    with pytest.raises(DevelopmentalHistoryInterventionError,
            match="epistemic_task_family_event_time_invalid"):
        DevelopmentalExperimentStore.objective_task_family_evidence_binding(
            store, run_id="run", expected_run_digest="sha256:run",
            proposition_id="proposition")


def test_stable_difference_and_no_difference_are_bounded_descriptions() -> None:
    def observation(condition: str, output: str, records: tuple[str, ...]):
        present = bool(records)
        item = ResidentCognitionObservation(
            observation_id="", observation_digest="", condition_id=condition,
            tick_id="tick-n-plus-one", correlation_id="experiment:tick-n-plus-one",
            model_id="model-a", model_artifact_digest="sha256:model",
            request_id="request-" + condition, request_digest="sha256:request:" + condition,
            inference_receipt_id="receipt-" + condition,
            inference_receipt_digest="sha256:receipt:" + condition,
            output_digest=digest_payload({"output": output}),
            authority_map_digest="sha256:authority", active_model_identity={"model": "model-a"},
            generation_config={"temperature": 0}, current_snapshot_id="snapshot",
            current_snapshot_digest="sha256:snapshot", current_projection_id="projection",
            current_projection_digest="sha256:projection", current_fact_ids=("fact",),
            retrieved_record_ids=records,
            retrieved_record_digests=(("sha256:record",) if present else ()),
            developmental_projection_present=present,
            self_model_projection_present=False, epistemic_projection_present=False,
            schema_version="sentientos.resident_cognition_observation:v5",
        )
        semantic = asdict(item)
        semantic.pop("observation_id"); semantic.pop("observation_digest")
        semantic.pop("developmental_history_selection")
        semantic.pop("companion_history_citation_ids")
        semantic.pop("companion_epistemic_state_citation_ids")
        semantic.pop("companion_historical_conversation_citation_ids")
        semantic.pop("companion_historical_conversation_citation_digests")
        for field in ("canonical_user_memory_source_snapshot_digest",
                "canonical_user_memory_selection_digest",
                "canonical_user_memory_record_ids",
                "canonical_user_memory_record_digests",
                "companion_memory_citation_ids"):
            semantic.pop(field)
        semantic.pop("canonical_user_memory_semantic_selection_digest", None)
        for field in ("resource_allocation_digest", "resource_attempt_id",
                "resource_consumption_receipt_digests", "resource_linkage_digest"):
            semantic.pop(field)
        digest = "sha256:" + digest_payload(semantic)
        return replace(item, observation_id="devcog-" + digest[7:31], observation_digest=digest)

    stable = summarize(protocol(), [observation("history_present", "a", ("record",)),
        observation("history_withheld", "b", ()), observation("history_restored", "a", ("record",))])
    assert stable["classification"] == "history_presence_associated_stable_difference"
    assert stable["claims_posture"] == "bounded_observed_association_only"
    same = summarize(protocol(), [observation("history_present", "a", ("record",)),
        observation("history_withheld", "a", ()), observation("history_restored", "a", ("record",))])
    assert same["classification"] == "no_observable_history_difference"
    unstable_restoration = summarize(protocol(), [
        observation("history_present", "present-output", ("record",)),
        observation("history_withheld", "withheld-output", ()),
        observation("history_restored", "restored-output", ("record",)),
    ])
    assert unstable_restoration["classification"] == (
        "history_restoration_unstable_observation")
    assert unstable_restoration["restored_matches_present"] is False


def test_v2_comparison_rejects_unbound_observations_and_digest_rebinding() -> None:
    lightweight = lambda condition, records: SimpleNamespace(
        condition_id=condition, observation_id=condition,
        observation_digest="sha256:" + condition, output_digest="same",
        retrieved_record_ids=records)
    with pytest.raises(DevelopmentalHistoryInterventionError,
            match="observation_(identity_unbound|control_field_partition_invalid)"):
        summarize(protocol(), [lightweight("history_present", ("record",)),
            lightweight("history_withheld", ()), lightweight("history_restored", ("record",))])

    def bound(condition: str, output: str, records: tuple[str, ...]):
        present = bool(records)
        item = ResidentCognitionObservation(
            observation_id="", observation_digest="", condition_id=condition,
            tick_id="tick-n-plus-one", correlation_id="experiment:tick-n-plus-one",
            model_id="model-a", model_artifact_digest="sha256:model",
            request_id="request-" + condition, request_digest="sha256:request:" + condition,
            inference_receipt_id="receipt-" + condition,
            inference_receipt_digest="sha256:receipt:" + condition,
            output_digest=digest_payload({"output": output}), authority_map_digest="sha256:authority",
            active_model_identity={"model": "model-a"}, generation_config={"temperature": 0},
            current_snapshot_id="snapshot", current_snapshot_digest="sha256:snapshot",
            current_projection_id="projection", current_projection_digest="sha256:projection",
            current_fact_ids=("fact",), retrieved_record_ids=records,
            retrieved_record_digests=(("sha256:record",) if present else ()),
            developmental_projection_present=present)
        semantic = asdict(item); semantic.pop("observation_id"); semantic.pop("observation_digest")
        digest = "sha256:" + digest_payload(semantic)
        return replace(item, observation_id="devcog-" + digest[7:31], observation_digest=digest)

    observations = [bound("history_present", "a", ("record",)),
        bound("history_withheld", "b", ()), bound("history_restored", "a", ("record",))]
    observations[0] = replace(observations[0], output_digest=digest_payload({"output": "tampered"}))
    with pytest.raises(DevelopmentalHistoryInterventionError, match="observation_identity_mismatch"):
        summarize(protocol(), observations)


def test_run_recovery_rejects_self_consistent_but_unbound_controlled_claim(tmp_path: Path) -> None:
    store = DevelopmentalExperimentStore(tmp_path)
    run_id = store.persist_run({"protocol": {"protocol_id": "missing"},
        "conditions": [], "summary": {}, "validity": "valid_controlled_observation",
        "contamination_reasons": []})
    with pytest.raises(DevelopmentalHistoryInterventionError, match="run_artifact_control_invalid"):
        store.load_run(run_id)


def test_actual_current_evidence_is_bounded_and_independent_of_writeback_dedup(tmp_path: Path) -> None:
    composition, fake = owner(tmp_path)
    composition.run_tick(snapshot=snapshot(), tick_id="tick-n")
    composition.run_tick(snapshot=snapshot(), tick_id="tick-n-plus-one")
    cognition = next(r for r in fake.requests if r.purpose == "resident_developmental_retrieval_cognition")
    prompt = json.loads(cognition.prompt)
    current = prompt["current_evidence"]
    assert current["facts"] and current["sources"]
    assert current["facts"][0]["payload"] == {"value": 1}
    assert current["read_only"] and current["evidence_only"] and not current["authority"]
    # The fact was processed on tick N but remains visible as current context on tick N+1.
    assert cognition.upstream_evidence["current_fact_ids"] == [current["facts"][0]["fact_id"]]


def test_formal_run_preregisters_then_withholds_without_mutating_and_restores_exactly(tmp_path: Path) -> None:
    first, _ = owner(tmp_path); written = first.run_tick(snapshot=snapshot(), tick_id="tick-n").written_record_id
    record_path = next((tmp_path / "history" / "records").glob("*.json")); before = record_path.read_bytes()
    composition, fake = owner(tmp_path, comparison=True)
    result = composition.run_tick(snapshot=snapshot(2), tick_id="tick-n-plus-one")
    calls = [r for r in fake.requests if r.purpose == "resident_developmental_history_intervention_experiment" and "history_present" in r.linkage]
    assert [r.linkage["history_present"] for r in calls] == [True, False, True]
    assert calls[0].upstream_evidence["record_ids"] == [written]
    assert calls[1].upstream_evidence["record_ids"] == []
    assert calls[2].upstream_evidence["record_ids"] == [written]
    assert record_path.read_bytes() == before
    run = json.loads((composition.experiments.runs / f"{result.changed_cognition_measurement_id}.json").read_text())
    assert run["validity"] == "valid_controlled_observation"
    recovered_run = composition.experiments.load_run(result.changed_cognition_measurement_id)
    assert recovered_run == run
    assert run["protocol"]["record_digests"] == calls[2].upstream_evidence["record_digests"]
    assert not list((tmp_path / "history" / "records").glob("*withheld*"))


def test_interrupted_history_intervention_recovers_incomplete_without_replaying(tmp_path: Path) -> None:
    first, _ = owner(tmp_path)
    retained_record_id = first.run_tick(snapshot=snapshot(), tick_id="tick-n").written_record_id
    assert retained_record_id

    class InterruptOnWithheldCondition(FakeInvoker):
        def invoke(self, request, *, persist, include_output_in_receipt):
            if (request.purpose == "resident_developmental_history_intervention_experiment"
                    and request.linkage.get("condition_id") == "history_withheld"):
                raise KeyboardInterrupt("fixture_interrupted_between_history_conditions")
            return super().invoke(request, persist=persist,
                                  include_output_in_receipt=include_output_in_receipt)

    interrupted, _ = owner(tmp_path, comparison=True,
                           invoker=InterruptOnWithheldCondition())
    with pytest.raises(KeyboardInterrupt,
                       match="fixture_interrupted_between_history_conditions"):
        interrupted.run_tick(snapshot=snapshot(2), tick_id="tick-n-plus-one")

    protocols = list(interrupted.experiments.protocols.glob("*.json"))
    assert len(protocols) == 1
    protocol_id = protocols[0].stem
    recovered_protocol = interrupted.experiments.load_protocol(protocol_id)
    assert recovered_protocol.record_ids == (retained_record_id,)
    assert len(list(interrupted.experiments.runs.glob("*.json"))) == 0

    interrupted_rows = [row for row in interrupted._recover_observation_ticks(
        include_records=True).values() if row.get("tick_id") == "tick-n-plus-one"]
    assert [row["condition_id"] for row in interrupted_rows] == ["history_present"]
    assert interrupted_rows[0]["retrieved_record_ids"] == [retained_record_id]
    assert interrupted._state()["incomplete_ticks"] == [{
        "tick_id": "tick-n-plus-one", "snapshot_id": snapshot(2).snapshot_id,
        "snapshot_digest": snapshot(2).digest, "status": "interrupted_recovered"}]

    restarted, replay_invoker = owner(tmp_path, comparison=True)
    with pytest.raises(ResidentDevelopmentalCognitionError,
                       match="tick_already_completed"):
        restarted.run_tick(snapshot=snapshot(2), tick_id="tick-n-plus-one")
    assert replay_invoker.requests == []
    assert [row["condition_id"] for row in restarted._recover_observation_ticks(
        include_records=True).values() if row.get("tick_id") == "tick-n-plus-one"] == [
            "history_present"]
    assert len(list(restarted.experiments.runs.glob("*.json"))) == 0

    # The failed tick remains incomplete without preventing new later-tick
    # cognition over the retained history. This is a new protocol identity,
    # not a replay or completion claim for the interrupted experiment.
    later = restarted.run_tick(snapshot=snapshot(3), tick_id="tick-n-plus-two")
    assert later.status == "completed"
    assert later.prior_record_ids == (retained_record_id,)
    assert [request.linkage.get("condition_id") for request in replay_invoker.requests
            if request.purpose == "resident_developmental_history_intervention_experiment"
            and request.linkage.get("condition_id")] == [
                "history_present", "history_withheld", "history_restored"]
    assert later.changed_cognition_measurement_id is not None
    recovered_run = restarted.experiments.load_run(later.changed_cognition_measurement_id)
    assert recovered_run["validity"] == "valid_controlled_observation"
    assert any(row.get("tick_id") == "tick-n-plus-one"
               for row in restarted._state()["incomplete_ticks"])


def test_missing_record_is_not_deliberate_withholding(tmp_path: Path) -> None:
    first, _ = owner(tmp_path); first.run_tick(snapshot=snapshot(), tick_id="tick-n")
    next((tmp_path / "history" / "records").glob("*.json")).unlink()
    composition, _ = owner(tmp_path, comparison=True)
    with pytest.raises(Exception, match="developmental_history_recovery_failed"):
        composition.run_tick(snapshot=snapshot(2), tick_id="tick-n-plus-one")


def test_same_tick_history_exclusion_remains_explicit(tmp_path: Path) -> None:
    composition, _ = owner(tmp_path, comparison=True)
    result = composition.run_tick(snapshot=snapshot(), tick_id="tick-n")
    assert result.same_tick_history_excluded and not result.prior_record_ids
    assert not list(composition.experiments.protocols.glob("*.json"))


def test_active_model_drift_invalidates_before_later_condition(tmp_path: Path) -> None:
    first, _ = owner(tmp_path); first.run_tick(snapshot=snapshot(), tick_id="tick-n")
    class DriftingInvoker(FakeInvoker):
        def build_request(self, **kwargs):
            request = super().build_request(**kwargs)
            if kwargs["purpose"] == "resident_developmental_history_intervention_experiment" and len(
                [r for r in self.requests if r.purpose == kwargs["purpose"]]
            ) >= 3:
                request.model_id = "model-drifted"
            return request
    composition, _ = owner(tmp_path, comparison=True, invoker=DriftingInvoker())
    with pytest.raises(Exception, match="experiment_control_drift"):
        composition.run_tick(snapshot=snapshot(2), tick_id="tick-n-plus-one")
    assert list(composition.experiments.protocols.glob("*.json"))
    assert len(list(composition.experiments.runs.glob("*.json"))) == 0


def test_experiment_artifact_publication_is_private_and_immutable(tmp_path: Path) -> None:
    import os
    import stat

    if os.name != "posix":
        pytest.skip("descriptor-relative experiment publication requires POSIX")
    experiment_store = DevelopmentalExperimentStore(tmp_path)
    path = experiment_store.protocols / "devexp-protocol-000000000000000000000000.json"
    payload = {"bounded": "protocol"}
    experiment_store._write_immutable(path, payload)
    metadata = path.stat()
    assert stat.S_ISREG(metadata.st_mode)
    assert metadata.st_uid == os.geteuid()
    assert metadata.st_mode & 0o077 == 0
    assert experiment_store._read_json(path) == payload
    experiment_store._write_immutable(path, payload)
    with pytest.raises(DevelopmentalHistoryInterventionError, match="artifact_identity_collision"):
        experiment_store._write_immutable(path, {"bounded": "substitution"})


def test_experiment_artifact_publication_rejects_symlinked_owner_root(tmp_path: Path) -> None:
    import os

    if os.name != "posix":
        pytest.skip("no-follow experiment publication requires POSIX")
    target = tmp_path / "external"
    target.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(target, target_is_directory=True)
    experiment_store = DevelopmentalExperimentStore(alias)
    path = experiment_store.protocols / "devexp-protocol-000000000000000000000000.json"
    with pytest.raises(DevelopmentalHistoryInterventionError,
                       match="experiment_artifact_custody_invalid|experiment_artifact_publication_failed"):
        experiment_store._write_immutable(path, {"bounded": "protocol"})
    assert list(target.iterdir()) == []


def test_experiment_store_rejects_canonical_memory_subtree() -> None:
    from sentientos.canonical_memory import sentientos_memory_dir

    with pytest.raises(DevelopmentalHistoryInterventionError,
                       match="experiment_root_overlaps_canonical_memory"):
        DevelopmentalExperimentStore(sentientos_memory_dir())


def test_restoration_qualification_separates_history_difference_from_unstable_output() -> None:
    history_summary = {
        "present_vs_withheld_difference_observed": True,
        "restored_vs_withheld_difference_observed": True,
        "present_restoration_stable": True,
    }
    same_history_replay = {
        "prompt_digest_matches": True,
        "generation_config_matches": True,
        "active_model_identity_matches": True,
        "output_digest_matches": True,
    }
    repeatability = {
        "input_controls_match": True,
        "output_digest_matches": True,
        "response_digest_matches": True,
        "all_responses_admitted": True,
        "cognition_receipt_output_binding_verified": True,
    }

    qualified = qualify_restoration_stable_history_association(
        validity="valid_controlled_observation",
        history_summary=history_summary,
        same_history_replay=same_history_replay,
        present_restoration_delivery_replay=repeatability,
    )
    assert qualified == {
        "classification": "restoration_stable_history_associated_digest_difference",
        "restoration_stable_association_qualified": True,
        "measurement_scope": "exact_model_output_digest_only",
        "independent_repeatability_control_performed": False,
        "performance_improvement_established": False,
    }

    unstable = qualify_restoration_stable_history_association(
        validity="valid_controlled_observation",
        history_summary=history_summary,
        same_history_replay={**same_history_replay, "output_digest_matches": False},
        present_restoration_delivery_replay=repeatability,
    )
    assert unstable["classification"] == (
        "history_association_not_qualified_by_cross_owner_replay")
    assert unstable["restoration_stable_association_qualified"] is False
    assert unstable["performance_improvement_established"] is False


def test_restoration_qualification_rejects_incomplete_or_uncontrolled_runs() -> None:
    result = qualify_restoration_stable_history_association(
        validity="invalid_controlled_observation",
        history_summary={"present_vs_withheld_difference_observed": True},
        same_history_replay={},
        present_restoration_delivery_replay={},
    )
    assert result["classification"] == (
        "not_qualified_controlled_observation_invalid")
    assert result["restoration_stable_association_qualified"] is False
    assert result["performance_improvement_established"] is False

    no_effect = qualify_restoration_stable_history_association(
        validity="valid_controlled_observation",
        history_summary={
            "present_vs_withheld_difference_observed": False,
            "restored_vs_withheld_difference_observed": False,
            "present_restoration_stable": True,
        },
        same_history_replay={},
        present_restoration_delivery_replay={},
    )
    assert no_effect["classification"] == (
        "no_restoration_stable_history_difference")


def test_semantic_history_decision_qualification_separates_effect_from_improvement() -> None:
    def row(condition: str, disposition: str, token: bool, unavailable: bool,
            citation: bool) -> dict[str, object]:
        return {"condition_id": condition, "disposition": disposition,
            "answers_with_exact_past_idle_token": token,
            "abstains_for_unavailable_history": unavailable,
            "history_citation_bound": citation}

    rows = [row("history_present", "answer", True, False, True),
        row("history_withheld", "abstain", False, True, False),
        row("history_restored", "answer", True, False, True)]
    kwargs = {"semantic_decisions": rows, "controlled_inputs_match": True,
        "restored_prompt_matches": True,
        "restoration_stable_association_qualified": True}
    result = qualify_semantic_history_decision(**kwargs)
    assert result["history_changed_cognition"] is True
    assert result["decision_difference"] == "answer_with_history_vs_abstain_without_history"
    assert result["restored_decision_matches_present"] is True
    assert result["performance_improvement_established"] is False

    unstable = qualify_semantic_history_decision(**{
        **kwargs, "restoration_stable_association_qualified": False})
    assert unstable["history_associated_decision_difference_observed"] is True
    assert unstable["history_changed_cognition"] is False
    assert unstable["classification"] == (
        "history_associated_semantic_decision_difference_observed_repeatability_unqualified")
    assert unstable["performance_improvement_established"] is False


def test_history_transfer_requires_exact_expected_record_and_restored_decision() -> None:
    matched_inputs = {
        "schema_version": "sentientos.history_intervention_matched_inputs:v1",
        "question_digest": "sha256:question",
        "snapshot_digest": "sha256:snapshot",
        "current_projection_digest": "sha256:projection",
        "prior_self_model_digest": "sha256:self-model",
        "prior_epistemic_state_digest": "sha256:epistemic",
        "response_contract": "sentientos.companion_history_intervention_decision:v2",
        "condition_group": "tick-1:retrieval-comparison",
        "invocation_purpose": "resident_developmental_history_intervention_experiment",
        "expected_output_format": "json",
        "invocation_budget_digest": "sha256:budget",
        "instruction_digest": "sha256:instruction",
        "response_schema_digest": "sha256:schema",
        "history_neutral_prompt_digest": "sha256:neutral-prompt",
    }
    def row(condition: str, response: str, cited: list[str]) -> dict[str, object]:
        return {
            "condition_id": condition,
            "prompt_digest": "sha256:" + "a" * 64,
            "matched_control_inputs": dict(matched_inputs),
            "matched_control_inputs_digest": "sha256:" + digest_payload(matched_inputs),
            "current_fact_ids": ["fact-current"],
            "evidence_ids": ["fact-current"],
            "snapshot_digest": "sha256:snapshot",
            "generation_config": {"temperature": 0},
            "active_model_identity": {"model": "model-a"},
            "inference_status": "admitted_completed",
            "cognition_receipt_output_binding_verified": True,
            "disposition": "answer",
            "response": response,
            "response_digest": digest_payload({"text": response}),
            "output_digest": "output-" + response,
            "retrieved_record_ids": ["devrec-expected"] if cited else [],
            "history_record_ids": cited,
        }

    conditions = [
        row("history_present", "INSPECT", ["devrec-expected"]),
        row("history_withheld", "REACH", []),
        row("history_restored", "INSPECT", ["devrec-expected"]),
    ]
    qualified = qualify_history_transfer_decision(
        conditions=conditions, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert qualified["history_changed_new_decision"] is True
    assert qualified["restored_prompt_exact_match"] is True
    assert qualified["matched_non_history_inputs_bound"] is True
    assert qualified["target_evidence_cited"] is True
    assert qualified["response_difference_observed"] is True
    assert qualified["history_conditioned_response_difference_observed_under_matched_controls"] is True
    assert qualified["history_treatment_bound"] is True
    assert qualified["expected_history_cited"] is True
    assert qualified["performance_improvement_established"] is False

    irrelevant_citation = [dict(item) for item in conditions]
    irrelevant_citation[0]["history_record_ids"] = ["devrec-other"]
    irrelevant_citation[0]["retrieved_record_ids"] = ["devrec-other"]
    rejected = qualify_history_transfer_decision(
        conditions=irrelevant_citation, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert rejected["history_changed_new_decision"] is False
    assert rejected["target_evidence_cited"] is True
    assert rejected["expected_history_cited"] is False
    assert rejected["classification"] == (
        "response_difference_observed_but_history_treatment_or_controls_unqualified")
    assert rejected["history_conditioned_response_difference_observed_under_matched_controls"] is False
    assert "expected_history_record_not_cited_in_present_and_restored" in (
        rejected["qualification_failure_codes"])

    missing_history_citation = [dict(item) for item in conditions]
    missing_history_citation[0]["history_record_ids"] = []
    missing_history_citation[2]["history_record_ids"] = []
    for item in missing_history_citation:
        item["evidence_ids"] = []
    ungrounded = qualify_history_transfer_decision(
        conditions=missing_history_citation,
        expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert ungrounded["history_treatment_bound"] is True
    assert ungrounded["history_conditioned_response_difference_observed_under_matched_controls"] is True
    assert ungrounded["history_changed_new_decision"] is False
    assert ungrounded["target_evidence_cited"] is False
    assert ungrounded["expected_history_cited"] is False
    assert ungrounded["classification"] == (
        "controlled_history_conditioned_response_difference_observed_but_proposal_support_unqualified")

    missing_target = [dict(item) for item in conditions]
    missing_target[1]["evidence_ids"] = []
    target_rejected = qualify_history_transfer_decision(
        conditions=missing_target, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert target_rejected["response_difference_observed"] is True
    assert target_rejected["target_evidence_cited"] is False
    assert target_rejected["history_changed_new_decision"] is False
    assert target_rejected["history_conditioned_response_difference_observed_under_matched_controls"] is True

    question_mismatch = [dict(item) for item in conditions]
    changed_controls = dict(question_mismatch[1]["matched_control_inputs"])
    changed_controls["question_digest"] = "sha256:different-question"
    question_mismatch[1]["matched_control_inputs"] = changed_controls
    question_mismatch[1]["matched_control_inputs_digest"] = (
        "sha256:" + digest_payload(changed_controls))
    mismatched = qualify_history_transfer_decision(
        conditions=question_mismatch, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert mismatched["matched_non_history_inputs_bound"] is False
    assert mismatched["controlled_inputs_match"] is False
    assert mismatched["history_conditioned_response_difference_observed_under_matched_controls"] is False
    assert mismatched["classification"] == (
        "response_difference_observed_but_history_treatment_or_controls_unqualified")

    tampered_controls = [dict(item) for item in conditions]
    tampered_controls[0]["matched_control_inputs_digest"] = "sha256:incorrect"
    tampered = qualify_history_transfer_decision(
        conditions=tampered_controls, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert tampered["matched_non_history_inputs_bound"] is False
    assert tampered["controlled_inputs_match"] is False

    prompt_mismatch = [dict(item) for item in conditions]
    prompt_mismatch[2]["prompt_digest"] = "sha256:" + "b" * 64
    restored_mismatch = qualify_history_transfer_decision(
        conditions=prompt_mismatch, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert restored_mismatch["restored_prompt_exact_match"] is False
    assert restored_mismatch["history_conditioned_response_difference_observed_under_matched_controls"] is False
    assert "restored_prompt_digest_mismatch" in (
        restored_mismatch["qualification_failure_codes"])

    malformed_prompt = [dict(item) for item in conditions]
    malformed_prompt[0]["prompt_digest"] = "sha256:placeholder"
    malformed = qualify_history_transfer_decision(
        conditions=malformed_prompt, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert malformed["restored_prompt_exact_match"] is False
    assert "restored_prompt_digest_mismatch" in (
        malformed["qualification_failure_codes"])

    retrieval_mismatch = [dict(item) for item in conditions]
    retrieval_mismatch[0]["retrieved_record_ids"] = ["devrec-other"]
    unbound = qualify_history_transfer_decision(
        conditions=retrieval_mismatch, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert unbound["response_difference_observed"] is True
    assert unbound["history_treatment_bound"] is False
    assert unbound["history_conditioned_response_difference_observed_under_matched_controls"] is False

    null_result = [dict(item) for item in conditions]
    null_result[0]["response"] = null_result[1]["response"] = "REACH"
    null_result[0]["response_digest"] = null_result[1]["response_digest"] = (
        digest_payload({"text": "REACH"}))
    null_result[0]["output_digest"] = null_result[1]["output_digest"] = "output-REACH"
    unchanged = qualify_history_transfer_decision(
        conditions=null_result, expected_history_record_id="devrec-expected",
        expected_current_fact_id="fact-current",
        present_response="INSPECT", withheld_response="REACH",
        restored_response="INSPECT", restored_prompt_matches=True)
    assert unchanged["history_changed_new_decision"] is False
    assert unchanged["response_difference_observed"] is False
    assert unchanged["classification"] == "no_validated_new_decision_transfer_difference"
