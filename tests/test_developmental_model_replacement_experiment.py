from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Mapping

import pytest

from sentientos.developmental_model_replacement_experiment import (
    CONDITION_ORDER, OBJECTIVE_SOURCE_FEEDBACK_POLICY, PURPOSE,
    CognitiveModelIdentity, DevelopmentalModelReplacementError,
    DevelopmentalModelReplacementExperiment, FrozenCausalContext,
    ModelDevelopmentClaim, ModelDevelopmentProvenance,
    ObjectivePredictionTask, _digest, _inference_event_time,
    _objective_score, _objective_source_evaluator_feedback,
    _verify_objective_score,
    _prior_cognition_bindings, variable_mapping_application_task_set,
)
from sentientos.local_model_authority import digest_payload
from sentientos.persistent_epistemic_state import (PersistentEpistemicStateOwner,
    make_proposition, make_cognitive_projection)

pytestmark = pytest.mark.no_legacy_skip


def digest(value: Any) -> str:
    return "sha256:" + digest_payload(value)


def _objective_suite_plan() -> dict[str, Any]:
    task = ObjectivePredictionTask(3, 2, 7, additional_probe_inputs=(8, 9),
        task_family_id="test-affine-family")
    task_spec = task.specification()
    return {"task": task_spec, "plan_digest": digest({"plan": 1}),
        "task_descriptor": {"task_digest": digest({"task": task_spec})}}


def test_objective_suite_scorer_accepts_valid_json_whitespace_and_scores_values():
    plan = _objective_suite_plan()
    output = ' { "answers" : [ 20, 21, 22 ] } '

    score = _objective_score(plan, output, _digest({"output": output}))

    assert score["status"] == "incorrect"
    assert score["answer"] == [20, 21, 22]
    assert score["correct_count"] == 0
    assert [row["probe_input"] for row in score["probe_results"]] == [7, 8, 9]


@pytest.mark.parametrize("output", [
    '{"answers":[23,26,29]}',
    ' { "answers" : [ 23, 26, 29 ] } ',
])
def test_objective_suite_scorer_accepts_canonical_and_whitespace_json(output):
    score = _objective_score(_objective_suite_plan(), output,
        _digest({"output": output}))

    assert score["status"] == "correct"
    assert score["answer"] == [23, 26, 29]
    assert score["correct_count"] == 3


def test_objective_suite_scorer_still_rejects_duplicate_json_keys():
    output = '{"answers":[23,26,29],"answers":[23,26,29]}'

    score = _objective_score(_objective_suite_plan(), output,
        _digest({"output": output}))

    assert score["status"] == "invalid_answer"
    assert score["answer"] is None


def _source_feedback_plan(*, requires_history: bool = False,
        feedback_enabled: bool = True):
    task = ObjectivePredictionTask(3, 2, 7, additional_probe_inputs=(8, 9),
        task_family_id="test-affine-family",
        requires_task_family_history=requires_history,
        family_contract_version=8, response_contract_version=2,
        recurrence_context_id="ctx_" + "f" * 64,
        recurrence_context_status="stable",
        source_evaluator_feedback_policy=(OBJECTIVE_SOURCE_FEEDBACK_POLICY
            if feedback_enabled and not requires_history else None))
    task_spec = task.specification()
    return {"task": task_spec, "plan_digest": digest({"plan": "source-feedback"}),
        "task_descriptor": task.public_descriptor()}


def _source_feedback_output(answers: list[int]) -> str:
    return json.dumps({"answers": answers,
        "confidence_basis_points": [5000 for _ in answers],
        "inferred_relation": None}, sort_keys=True, separators=(",", ":"))


def test_source_evaluator_feedback_preserves_wrong_predictions_as_separate_data():
    plan = _source_feedback_plan()
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))

    feedback = _objective_source_evaluator_feedback(plan, score)

    descriptor = plan["task_descriptor"]
    assert descriptor["requires_task_family_history"] is False
    assert descriptor["source_evaluator_feedback_policy"] == OBJECTIVE_SOURCE_FEEDBACK_POLICY
    assert not {"multiplier", "offset", "synthetic_training_observations",
        "training_evidence_provenance"}.intersection(descriptor)
    assert "output = 3 * input + 2" not in descriptor["question"]
    assert "Verified examples" not in descriptor["question"]
    assert score["answer"] == [999, 998, 997]
    assert score["correct_count"] == 0
    assert [row["correct"] for row in score["probe_results"]] == [False, False, False]
    assert feedback is not None
    assert [row["source_feedback_answer"] for row in feedback["rows"]] == [23, 26, 29]
    assert [row["model_prediction"] for row in feedback["rows"]] == [999, 998, 997]
    assert [row["model_evaluator_correct"] for row in feedback["rows"]] == [
        False, False, False]
    assert feedback["source_score_digest"] == score["score_digest"]
    assert feedback["feedback_observation_count"] == 3
    assert feedback["additional_model_calls"] == 0
    assert feedback["schema_version"] == (
        "sentientos.objective_source_evaluator_feedback:v2")
    assert feedback["model_response_status"] == "incorrect"


def test_source_evaluator_feedback_preserves_labels_for_unparseable_attempt():
    plan = _source_feedback_plan()
    output = ('{"answers":[23,26,29],"answers":[23,26,29],'
        '"confidence_basis_points":[5000,5000,5000],"inferred_relation":null}')
    output_digest = _digest({"output": output})

    score = _objective_score(plan, output, output_digest)
    verified = _verify_objective_score(plan, score, output_digest)
    feedback = _objective_source_evaluator_feedback(plan, verified)

    assert verified["status"] == "invalid_answer"
    assert verified["answer"] is None
    assert verified["probe_results"] == []
    assert feedback is not None
    assert feedback["model_response_status"] == "invalid_answer"
    assert [row["source_feedback_answer"] for row in feedback["rows"]] == [
        23, 26, 29]
    assert [row["model_prediction"] for row in feedback["rows"]] == [
        None, None, None]
    assert [row["model_evaluator_correct"] for row in feedback["rows"]] == [
        None, None, None]
    assert [row["model_abstained"] for row in feedback["rows"]] == [
        False, False, False]


def test_unparseable_heldout_attempt_does_not_receive_source_feedback():
    plan = _source_feedback_plan(requires_history=True)
    output = '{"answers":[23,26,29],"answers":[23,26,29]}'

    score = _objective_score(plan, output, _digest({"output": output}))

    assert score["status"] == "invalid_answer"
    assert score["probe_results"] == []
    assert _objective_source_evaluator_feedback(plan, score) is None


def test_source_evaluator_feedback_is_unavailable_for_history_required_targets():
    plan = _source_feedback_plan(requires_history=True)
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))

    assert _objective_source_evaluator_feedback(plan, score) is None


def test_source_evaluator_feedback_requires_explicit_regime_declaration():
    plan = _source_feedback_plan(feedback_enabled=False)
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))

    assert _objective_source_evaluator_feedback(plan, score) is None


def test_source_feedback_regime_cannot_be_declared_for_heldout_task():
    task = ObjectivePredictionTask(3, 2, 7, additional_probe_inputs=(8, 9),
        task_family_id="test-affine-family", requires_task_family_history=True,
        source_evaluator_feedback_policy=OBJECTIVE_SOURCE_FEEDBACK_POLICY)

    with pytest.raises(DevelopmentalModelReplacementError,
            match="objective_source_feedback_policy_invalid"):
        task.specification()


def test_variable_mapping_feedback_opt_in_marks_only_source_tasks():
    tasks = variable_mapping_application_task_set(
        multiplier=2, offset=1,
        support_inputs_by_run=(tuple(range(1, 15)), tuple(range(15, 29)),
            tuple(range(29, 43))),
        probe_inputs=tuple(range(100, 112)),
        commitment_nonces=tuple(f"{value:064x}" for value in range(1, 5)),
        protocol_version=3, family_contract_version=7,
        recurrence_context_id="ctx_" + "a" * 64,
        recurrence_context_status="stable", source_evaluator_feedback=True)

    assert len(tasks) == 4
    assert all(task.specification().get("source_evaluator_feedback_policy")
        == OBJECTIVE_SOURCE_FEEDBACK_POLICY for task in tasks[:3])
    assert all(task.public_descriptor().get("source_evaluator_feedback_policy")
        == OBJECTIVE_SOURCE_FEEDBACK_POLICY for task in tasks[:3])
    assert tasks[3].requires_task_family_history is True
    assert "source_evaluator_feedback_policy" not in tasks[3].specification()
    assert "source_evaluator_feedback_policy" not in tasks[3].public_descriptor()


def test_variable_mapping_feedback_opt_in_requires_context_bound_v3_sources():
    with pytest.raises(DevelopmentalModelReplacementError,
            match="variable_mapping_task_coefficients_invalid"):
        variable_mapping_application_task_set(
            multiplier=2, offset=1,
            support_inputs_by_run=(tuple(range(1, 15)), tuple(range(15, 29)),
                tuple(range(29, 43))),
            probe_inputs=tuple(range(100, 112)),
            protocol_version=3, family_contract_version=5,
            source_evaluator_feedback=True)


def test_source_evaluator_feedback_rejects_changed_prediction_score_rows():
    plan = _source_feedback_plan()
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))
    score["probe_results"][0]["observed_answer"] = 23
    score["score_digest"] = _digest({key: value for key, value in score.items()
        if key != "score_digest"})

    with pytest.raises(DevelopmentalModelReplacementError,
            match="objective_source_feedback_outcome_binding_invalid"):
        _objective_source_evaluator_feedback(plan, score)


@pytest.mark.parametrize("binding", ["plan_digest", "task_digest"])
def test_source_evaluator_feedback_rejects_score_from_another_source_task(binding):
    plan = _source_feedback_plan()
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))
    score[binding] = digest({"different_source_task": binding})
    score["score_digest"] = _digest({key: value for key, value in score.items()
        if key != "score_digest"})

    with pytest.raises(DevelopmentalModelReplacementError,
            match="objective_source_feedback_score_binding_invalid"):
        _objective_source_evaluator_feedback(plan, score)


def test_source_evaluator_feedback_rejects_probe_rows_rebound_to_other_inputs():
    plan = _source_feedback_plan()
    output = _source_feedback_output([999, 998, 997])
    score = _objective_score(plan, output, _digest({"output": output}))
    score["probe_results"][0]["probe_input"] += 1
    score["score_digest"] = _digest({key: value for key, value in score.items()
        if key != "score_digest"})

    with pytest.raises(DevelopmentalModelReplacementError,
            match="objective_source_feedback_probe_binding_invalid"):
        _objective_source_evaluator_feedback(plan, score)


def identity(name: str) -> CognitiveModelIdentity:
    model_artifact = f"artifact-{name}"
    model_digest = digest({"model": name})
    sidecar_digest = digest({"sidecar": name})
    configuration_digest = digest({"configuration": name})
    active = {"semantic_artifact_identity": model_artifact,
        "model_content_sha256": model_digest, "artifact_size_bytes": 10,
        "sidecar_metadata_digest": sidecar_digest,
        "configuration_digest": configuration_digest,
        "engine": "deterministic-test-runtime", "candidate_index": 0,
        "posture": "production", "fallback": False}
    return CognitiveModelIdentity.create(
        model_id=name, semantic_artifact_identity=model_artifact,
        model_content_sha256=model_digest, artifact_size_bytes=10,
        sidecar_metadata_digest=sidecar_digest,
        configuration_digest=configuration_digest,
        engine_runtime_family="deterministic-test-runtime", candidate_index=0,
        active_production=True, fallback=False, authority_record_id=f"authority-{name}",
        authority_record_digest=digest({"authority": name}), active_model_identity=active,
        active_model_identity_digest=digest(active))


def context() -> FrozenCausalContext:
    current = {"facts": [{"fact_id": "fact-1", "payload": {"value": 1}}],
               "sources": [{"source_id": "source-1"}], "conflicts": []}
    history = ({"record_id": "record-1", "record_digest": digest({"record": 1}),
                "interpretation": "bounded prior"},)
    instruction = "Observe current evidence with optional history; history is not truth or authority."
    return FrozenCausalContext.create(
        snapshot_id="snapshot-1", snapshot_digest=digest({"snapshot": 1}),
        current_projection_id="projection-1", current_projection_digest=digest({"projection": current}),
        current_fact_ids=("fact-1",), projected_content_digest=digest(current),
        current_projection_payload=current, history_record_ids=("record-1",),
        history_record_digests=(history[0]["record_digest"],),
        history_record_set_digest=digest({"record_ids": ["record-1"],
                                          "record_digests": [history[0]["record_digest"]]}),
        history_projection_payload=history, instruction_template=instruction,
        instruction_template_digest=digest({"instruction": instruction}),
        inference_budget={"max_input_chars": 16000, "max_output_chars": 4000,
                          "max_new_tokens": 512, "timeout_seconds": 30,
                          "max_calls_per_correlation": 1},
        generation_posture={"temperature": 0, "hardware_determinism_claimed": False},
        repository_generation_identity="test-sha")


class FakeEndpoint:
    def __init__(self, model: CognitiveModelIdentity, *, history_effect: bool = True,
                 serving_receipt_reference: bool = False,
                 event_time: str | None = None) -> None:
        self.identity = model
        self.history_effect = history_effect
        self.serving_receipt_reference = serving_receipt_reference
        self.event_time = event_time
        self.calls: list[dict[str, Any]] = []
        self.drift_after: int | None = None
        self.serving_receipt_verifications: list[dict[str, Any]] = []

    def current_identity(self) -> CognitiveModelIdentity:
        if self.drift_after is not None and len(self.calls) >= self.drift_after:
            return identity(self.identity.model_id + "-drift")
        return self.identity

    def infer(self, **kwargs: Any) -> Mapping[str, Any]:
        self.calls.append(kwargs)
        prompt = json.loads(kwargs["prompt"])
        history = bool(prompt["developmental_history"])
        semantic = {"model": self.identity.model_id,
                    "history": history if self.history_effect else "ignored"}
        number = len(self.calls)
        receipt = {"status": "admitted_completed", "fallback_occurred": False,
                "request_id": f"request-{self.identity.model_id}-{number}",
                "request_digest": digest({"request": self.identity.model_id, "number": number}),
                "inference_receipt_id": f"receipt-{self.identity.model_id}-{number}",
                "inference_receipt_digest": digest({"receipt": self.identity.model_id, "number": number}),
                "output_digest": digest(semantic),
                "actual_generation_parameters": {"temperature": 0, "max_new_tokens": 512}}
        if self.event_time is not None:
            receipt["observed_at"] = self.event_time
        if self.serving_receipt_reference:
            receipt.update({"model_serving_receipt_id": "experimental-serving-receipt-" + self.identity.model_id.ljust(24, "x")[:24],
                "model_serving_receipt_digest": digest({"serving": self.identity.model_id})[7:],
                "model_serving_lifetime_id": "experimental-serving-lifetime-" + self.identity.model_id})
        return receipt

    def verify_persisted_observation_receipts(self, observation: Mapping[str, Any], **kwargs: Any) -> None:
        if not self.serving_receipt_reference:
            raise AssertionError("unexpected serving receipt verifier call")
        assert observation["model_serving_receipt_posture"] == (
            "endpoint_receipt_reference_only_not_independently_reverified")
        assert kwargs["expected"] == self.identity
        self.serving_receipt_verifications.append(dict(kwargs))


def experiment(tmp_path: Path, *, a_effect: bool = True, b_effect: bool = True,
               provenance_a: ModelDevelopmentProvenance | None = None,
               provenance_b: ModelDevelopmentProvenance | None = None,
               serving_receipt_reference: bool = False):
    a, b = FakeEndpoint(identity("a"), history_effect=a_effect,
        serving_receipt_reference=serving_receipt_reference), FakeEndpoint(identity("b"),
        history_effect=b_effect, serving_receipt_reference=serving_receipt_reference)
    exp = DevelopmentalModelReplacementExperiment(context=context(), model_a=a, model_b=b,
        artifact_root=tmp_path, model_a_provenance=provenance_a,
        model_b_provenance=provenance_b)
    return exp, a, b


def test_serving_receipt_references_survive_controlled_run_recovery(tmp_path: Path) -> None:
    exp, a, b = experiment(tmp_path, serving_receipt_reference=True)
    run = exp.run()
    assert (len(a.serving_receipt_verifications), len(b.serving_receipt_verifications)) == (3, 2)
    call_counts = (len(a.calls), len(b.calls))
    recovered = exp.run()
    assert (len(a.calls), len(b.calls)) == call_counts
    assert (len(a.serving_receipt_verifications), len(b.serving_receipt_verifications)) == (6, 4)
    assert recovered["observations"] == run["observations"]
    assert [row["model_serving_lifetime_id"] for row in recovered["observations"]] == [
        "experimental-serving-lifetime-a", "experimental-serving-lifetime-a",
        "experimental-serving-lifetime-b", "experimental-serving-lifetime-b",
        "experimental-serving-lifetime-a"]
    assert all(row["model_serving_receipt_posture"] ==
        "endpoint_receipt_reference_only_not_independently_reverified"
        for row in recovered["observations"])
    records = exp.store.world_state_records(run_refs=((run["run_id"], run["run_digest"]),))
    projected = records[0]["payload"]["observations"]
    assert [row["model_serving_receipt_id"] for row in projected] == [
        row["model_serving_receipt_id"] for row in recovered["observations"]]
    assert all(row["model_serving_receipt_posture"] ==
        "endpoint_receipt_reference_only_not_independently_reverified" for row in projected)


def test_recovered_model_replacement_preserves_event_time_without_reconstruction_freshness(
        tmp_path: Path) -> None:
    a_time = "2035-01-03T00:00:00+00:00"
    b_time = "2035-01-03T00:00:01+00:00"
    a, b = FakeEndpoint(identity("a"), event_time=a_time), FakeEndpoint(identity("b"), event_time=b_time)
    exp = DevelopmentalModelReplacementExperiment(
        context=context(), model_a=a, model_b=b, artifact_root=tmp_path)
    run = exp.run()
    refs = ((run["run_id"], run["run_digest"]),)
    first = exp.store.world_state_records(run_refs=refs)[0]
    second = exp.store.world_state_records(run_refs=refs)[0]
    observations = first["payload"]["observations"]
    assert [row["inference_event_time"] for row in observations] == [
        a_time, a_time, b_time, b_time, a_time]
    assert all(row["inference_event_time_posture"] == "invocation_receipt_metadata_unverified"
        for row in observations)
    assert "observed_at" not in first
    assert first["digest"] == second["digest"]
    assert first["payload"]["continuity_assessment"]["output_relation"][
        "improvement_posture"] == "not_assessed"


def test_world_state_projection_preserves_declared_software_generation_without_claiming_observation(
        tmp_path: Path) -> None:
    exp, _, _ = experiment(tmp_path)
    run = exp.run()
    record = exp.store.world_state_records(
        run_refs=((run["run_id"], run["run_digest"]),))[0]
    payload = record["payload"]
    assert payload["declared_repository_generation_identity"] == "test-sha"
    assert payload["software_generation_identity"] == "test-sha"
    assert payload["software_generation_posture"] == (
        "frozen_context_declaration_not_running_observation")


@pytest.mark.parametrize("generation_identity", ["", "x" * 513, {"commit": "abc"}])
def test_frozen_context_rejects_unbounded_or_nonstring_repository_generation_identity(
        generation_identity: object) -> None:
    payload = asdict(context())
    payload.pop("context_id")
    payload.pop("context_digest")
    payload["repository_generation_identity"] = generation_identity
    malformed = FrozenCausalContext.create(**payload)
    with pytest.raises(DevelopmentalModelReplacementError,
                       match="repository_generation_identity_invalid"):
        malformed.verify()


def test_model_replacement_event_time_rejects_unzoned_or_malformed_metadata() -> None:
    with pytest.raises(DevelopmentalModelReplacementError, match="timezone_required"):
        _inference_event_time("2035-01-03T00:00:00")
    with pytest.raises(DevelopmentalModelReplacementError, match="event_time_invalid"):
        _inference_event_time("not-a-timestamp")
    with pytest.raises(DevelopmentalModelReplacementError, match="event_time_offset_unknown"):
        _inference_event_time("2035-01-03T00:00:00-00:00")


def test_preregistered_five_condition_model_replacement_experiment(tmp_path: Path) -> None:
    exp, a, b = experiment(tmp_path)
    result = exp.run()
    assert [o["condition_id"] for o in result["observations"]] == list(CONDITION_ORDER)
    assert len(a.calls) == 3 and len(b.calls) == 2
    protocol_path = exp.store.protocols / f"{exp.protocol.protocol_id}.json"
    assert protocol_path.exists() and protocol_path.stat().st_mtime_ns <= exp.store.runs.joinpath(result["run_id"] + ".json").stat().st_mtime_ns
    assert result["validity"] == "valid_controlled_observation"
    call_counts = (len(a.calls), len(b.calls))
    reconstructed = exp.run()
    assert reconstructed["run_id"] == result["run_id"]
    assert (len(a.calls), len(b.calls)) == call_counts


def test_exact_shared_current_and_history_state_across_models(tmp_path: Path) -> None:
    exp, a, b = experiment(tmp_path)
    history_before = json.dumps(exp.context.history_projection_payload, sort_keys=True)
    result = exp.run()
    calls = a.calls[:2] + b.calls
    current_payloads = [json.loads(call["prompt"])["current_evidence"] for call in calls]
    assert all(value == current_payloads[0] for value in current_payloads)
    assert a.calls[0]["prompt"] == b.calls[0]["prompt"]
    assert a.calls[1]["prompt"] == b.calls[1]["prompt"]
    assert a.calls[0]["upstream_evidence"]["record_ids"] == b.calls[0]["upstream_evidence"]["record_ids"]
    assert a.calls[1]["upstream_evidence"]["record_ids"] == b.calls[1]["upstream_evidence"]["record_ids"] == []
    assert json.dumps(exp.context.history_projection_payload, sort_keys=True) == history_before
    assert all(o["current_projection_digest"] == exp.context.current_projection_digest for o in result["observations"])
    assert "model_a" not in a.calls[0]["prompt"] and "teacher" not in a.calls[0]["prompt"]


def test_history_association_measured_independently_under_both_models(tmp_path: Path) -> None:
    result = experiment(tmp_path)[0].run()
    assert result["differences"] == {
        "history_effect_model_a": True, "history_effect_model_b": True,
        "model_difference_with_history": True, "model_difference_without_history": True,
        "model_a_restoration": True}
    assert result["classification"] == "history_association_observed_under_both_cognitive_models"
    forbidden = {"learning", "selfhood", "identity_persistence", "consciousness", "sentience", "causal_closure"}
    assert not forbidden.intersection(result)


@pytest.mark.parametrize(("a_effect", "b_effect", "classification"), [
    (True, False, "history_association_observed_model_a_only"),
    (False, True, "history_association_observed_model_b_only"),
    (False, False, "no_observable_history_effect_either_model"),
])
def test_bounded_history_classifications(tmp_path: Path, a_effect: bool, b_effect: bool, classification: str) -> None:
    assert experiment(tmp_path, a_effect=a_effect, b_effect=b_effect)[0].run()["classification"] == classification


def test_exact_model_a_restoration(tmp_path: Path) -> None:
    exp, a, _ = experiment(tmp_path)
    result = exp.run()
    assert result["differences"]["model_a_restoration"]
    assert result["observations"][0]["model_identity_digest"] == result["observations"][4]["model_identity_digest"]
    assert a.calls[0]["prompt"] == a.calls[2]["prompt"]


def test_semantic_epistemic_projection_v2_and_legacy_v1_identity_are_accepted(tmp_path: Path):
    owner = PersistentEpistemicStateOwner(tmp_path, allowed_namespaces=["embodiment"])
    proposition = make_proposition(namespace="embodiment", subject="system:g1",
        predicate="has_prior_position", object_value="unknown", polarity="positive",
        qualifiers={"bounded": True}, temporal_scope={"window": "prior"},
        context_scope={"source": "fixture"}, proposition_class="system_hypothesis")
    owner.register_proposition(proposition)
    state, _ = owner.commit_update(proposition_id=proposition.proposition_id,
        expected_predecessor_digest=None, stance="unknown", reason="initialization",
        active_binding_ids=[], correlation_id="fixture", tick=1,
        recorded_at="2026-01-01T00:00:00Z")
    semantic = owner.cognitive_projection(max_states=1, current_tick=3)
    legacy = make_cognitive_projection([state], source_tick=1, current_tick=3)
    semantic_binding = _prior_cognition_bindings({"prior_epistemic_state": asdict(semantic),
        "tick_id": "tick-3", "current_tick": 3})
    legacy_binding = _prior_cognition_bindings({"prior_epistemic_state": asdict(legacy),
        "tick_id": "tick-3", "current_tick": 3})
    assert semantic_binding["prior_epistemic_projection_id"] == semantic.projection_id
    assert semantic_binding["prior_epistemic_state_ids"] == [state.state_id]
    assert legacy_binding["prior_epistemic_projection_id"] == legacy.projection_id
    assert legacy_binding["prior_epistemic_state_digests"] == [state.state_digest]


def test_provenance_claim_remains_source_bound_non_truth_metadata(tmp_path: Path) -> None:
    subject = identity("a")
    claim = ModelDevelopmentClaim.create(subject_identity_digest=subject.identity_digest,
        relation_type="reported_teacher_student", claimed_parent_or_teacher="external-label",
        evidence_kind="operator_supplied_manifest", source_reference="manifest:1",
        evidence_digest=digest({"manifest": 1}), epistemic_posture="source_bound_reported_claim")
    provenance = ModelDevelopmentProvenance.create(subject, (claim,))
    a, b = FakeEndpoint(subject), FakeEndpoint(identity("b"))
    exp = DevelopmentalModelReplacementExperiment(context=context(), model_a=a, model_b=b,
        artifact_root=tmp_path, model_a_provenance=provenance)
    result = exp.run()
    assert provenance.grants_authority is False
    assert provenance.claims[0].epistemic_posture == "source_bound_reported_claim"
    assert provenance.claims[0].relation_type == "reported_teacher_student"
    assert "external-label" not in a.calls[0]["prompt"]
    assert result["protocol"]["model_a_identity"]["identity_digest"] == subject.identity_digest


def test_absent_provenance_is_unknown_not_inferred_from_name(tmp_path: Path) -> None:
    exp, _, _ = experiment(tmp_path)
    assert exp.provenance_a.availability == "unknown" and exp.provenance_a.claims == ()
    assert exp.provenance_b.availability == "unknown" and exp.provenance_b.claims == ()


def test_same_model_supplied_as_a_and_b_is_rejected(tmp_path: Path) -> None:
    same = identity("same")
    with pytest.raises(DevelopmentalModelReplacementError, match="not_distinct"):
        DevelopmentalModelReplacementExperiment(context=context(), model_a=FakeEndpoint(same),
            model_b=FakeEndpoint(same), artifact_root=tmp_path)


def test_crossed_or_tampered_provenance_is_rejected(tmp_path: Path) -> None:
    a, b = identity("a"), identity("b")
    crossed = ModelDevelopmentProvenance.create(b)
    with pytest.raises(DevelopmentalModelReplacementError, match="subject_mismatch"):
        DevelopmentalModelReplacementExperiment(context=context(), model_a=FakeEndpoint(a),
            model_b=FakeEndpoint(b), artifact_root=tmp_path, model_a_provenance=crossed)
    tampered = replace(ModelDevelopmentProvenance.create(a), availability="reported")
    with pytest.raises(DevelopmentalModelReplacementError, match="digest_mismatch"):
        DevelopmentalModelReplacementExperiment(context=context(), model_a=FakeEndpoint(a),
            model_b=FakeEndpoint(b), artifact_root=tmp_path, model_a_provenance=tampered)


def test_model_identity_drift_and_a_restoration_mismatch_fail_closed(tmp_path: Path) -> None:
    exp, a, _ = experiment(tmp_path); a.drift_after = 1
    first = exp.run()
    assert first["validity"] == "execution_incomplete"
    assert first["classification"] == "experiment_contradictory"
    assert first["failure_posture"] == "contradictory_execution_evidence"
    assert len(first["condition_statuses"]) == 1
    incomplete_records = exp.store.world_state_records(
        run_refs=((first["run_id"], first["run_digest"]),))
    incomplete_assessment = incomplete_records[0]["payload"]["continuity_assessment"]
    assert incomplete_assessment["input_delivery"]["posture"] == "incomplete_or_contradictory"
    assert incomplete_assessment["output_relation"]["posture"] == (
        "not_assessed_incomplete_or_contradictory")
    assert incomplete_assessment["output_relation"]["improvement_posture"] == "not_assessed"
    assert incomplete_assessment["output_relation"]["classification"] == "experiment_contradictory"
    # A reconstructed run reads the terminal contradictory condition and never
    # calls the endpoint again.
    call_count = len(a.calls)
    replayed = exp.run()
    assert replayed["run_id"] == first["run_id"]
    assert len(a.calls) == call_count
    exp2, a2, _ = experiment(tmp_path / "second"); a2.drift_after = 2
    second = exp2.run()
    assert second["validity"] == "execution_incomplete"
    assert second["classification"] == "experiment_contradictory"
    assert len(second["condition_statuses"]) == 2


def test_orphan_condition_terminal_is_not_recovered_as_unstarted(tmp_path: Path) -> None:
    exp, _, _ = experiment(tmp_path)
    exp.store.persist_provenance(exp.provenance_a)
    exp.store.persist_provenance(exp.provenance_b)
    exp.store.persist_context(exp.context)
    exp.store.persist_protocol(exp.protocol)
    condition = exp.inspect_trial_custody(trial_id="interrupted")["conditions"][0]
    condition_id = condition["condition_id"]
    exp.store._write(exp.store.condition_results / f"{condition_id}.json",
        {"condition_id": condition_id, "orphaned_terminal": True})
    with pytest.raises(DevelopmentalModelReplacementError,
                       match="condition_terminal_without_start"):
        exp.inspect_trial_custody(trial_id="interrupted")


def test_nonproduction_fallback_and_identity_tampering_are_rejected(tmp_path: Path) -> None:
    valid = identity("a")
    for invalid in (replace(valid, active_production=False), replace(valid, fallback=True),
                    replace(valid, configuration_digest="sha256:changed")):
        with pytest.raises(DevelopmentalModelReplacementError):
            DevelopmentalModelReplacementExperiment(context=context(), model_a=FakeEndpoint(invalid),
                model_b=FakeEndpoint(identity("b")), artifact_root=tmp_path)


def test_protocol_provenance_and_run_custody_detect_tampering(tmp_path: Path) -> None:
    exp, _, _ = experiment(tmp_path); result = exp.run()
    protocol = exp.store.protocols / f"{exp.protocol.protocol_id}.json"
    protocol.write_text("{}", encoding="utf-8")
    with pytest.raises(DevelopmentalModelReplacementError, match="artifact_identity_collision"):
        exp.run()
    run_path = exp.store.runs / f"{result['run_id']}.json"
    run_path.write_text("{}", encoding="utf-8")
    with pytest.raises(DevelopmentalModelReplacementError, match="artifact_identity_collision"):
        exp.store.persist_run({k: v for k, v in result.items() if k not in {"run_id", "run_digest"}})


def test_developmental_history_mutation_attempt_is_detected_before_inference(tmp_path: Path) -> None:
    exp, _, _ = experiment(tmp_path)
    exp.context = replace(exp.context, history_projection_payload=({"changed": True},))
    with pytest.raises(DevelopmentalModelReplacementError, match="causal_context_digest_mismatch"):
        exp.run()


def test_generation_posture_and_purpose_are_fixed(tmp_path: Path) -> None:
    exp, a, b = experiment(tmp_path); exp.run()
    for call in a.calls + b.calls:
        assert call["purpose"] == PURPOSE
        assert call["generation_posture"] == {"temperature": 0, "hardware_determinism_claimed": False}
        assert call["budget"]["max_new_tokens"] == 512



def test_family_task_descriptor_states_rule_without_leaking_transfer_parameters() -> None:
    acquisition = ObjectivePredictionTask(3, 9, 5,
        additional_probe_inputs=(7, 9),
        task_family_id="rootless_integer_affine_transfer")
    acquisition_descriptor = acquisition.public_descriptor()
    acquisition_question = acquisition_descriptor["question"]
    assert "fixed integer affine mapping" in acquisition_question
    assert "output = m * input + b" in acquisition_question
    assert "Verified examples from this mapping" in acquisition_question
    assert len(acquisition_question) < 400

    transfer = ObjectivePredictionTask(3, 9, 15,
        additional_probe_inputs=(17, 19),
        task_family_id="rootless_integer_affine_transfer",
        requires_task_family_history=True)
    transfer_descriptor = transfer.public_descriptor()
    transfer_question = transfer_descriptor["question"]
    assert "fixed integer affine mapping" in transfer_question
    assert "Parameters are hidden" in transfer_question
    assert "same-family evaluator-scored history" in transfer_question
    assert "evaluator_correct=true" in transfer_question
    assert "If there are fewer than two distinct correct inputs, abstain." in transfer_question
    assert "Check that formula against every correct row." in transfer_question
    assert "Calculate outputs" in transfer_question
    assert "synthetic_training_observations" not in transfer_descriptor
    assert "Verified examples from this mapping" not in transfer_question
    assert len(transfer_question) < 900
    assert transfer_descriptor["task_digest_posture"] == (
        "salted_private_oracle_commitment:v1")
