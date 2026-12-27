from __future__ import annotations

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_sequence_map_text_operation,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_library import (
    build_cycle_library_candidate_inventory,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_sequence_task_prefreeze_identifiability,
    bind_sequence_task_to_verified_procedure_archive,
    prepare_cognition_cycle_cohort,
)
from tools.run_boolean_procedure_cycle_acquisition import (
    CycleAcquisitionRunnerError,
    apply_cycle_qualification_receipt,
    load_cycle_acquisition_runner_state,
    new_cycle_acquisition_runner_state,
    propose_cycle_acquisition_candidate,
    retained_cycle_program_response,
    save_cycle_acquisition_runner_state,
    _digest,
    _validate_proposal_policy,
)
from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_qualification,
    score_boolean_procedure_cycle_qualification,
)
from tools.search_boolean_procedure_cycle_candidates import DEFAULT_STRATEGY_ORDER


pytestmark = pytest.mark.no_legacy_skip


@pytest.mark.parametrize("budget", [True, 0, 5_000_001])
def test_runner_request_rejects_invalid_search_budget(budget):
    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_search_budget_invalid"):
        _validate_proposal_policy({"max_candidate_evaluations": budget},
            arm_condition=CYCLE_CONDITIONS[0])


def test_runner_persists_search_budget_and_rejects_change():
    cohort = _cohort()
    task = cohort["generations"][0]["tasks_by_condition"][CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    state = new_cycle_acquisition_runner_state(
        arm_condition=CYCLE_CONDITIONS[0], acquisition_release=release,
        protocol_digest="sha256:" + "b" * 64,
        scorer_software_digest="sha256:" + "c" * 64,
        signing_key_id="fixture-oracle-key",
        strategy_policy_digest="sha256:" + "9" * 64,
        max_candidate_evaluations=100)
    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_search_budget_changed"):
        propose_cycle_acquisition_candidate(state=state,
            acquisition_release=release, max_candidate_evaluations=101)


def test_runner_search_event_trace_matches_candidate_example_work():
    cohort = _cohort()
    task = cohort["generations"][0]["tasks_by_condition"][CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    state = new_cycle_acquisition_runner_state(
        arm_condition=CYCLE_CONDITIONS[0], acquisition_release=release,
        protocol_digest="sha256:" + "b" * 64,
        scorer_software_digest="sha256:" + "c" * 64,
        signing_key_id="fixture-oracle-key",
        strategy_policy_digest="sha256:" + "9" * 64,
        max_candidate_evaluations=100)
    events = []

    state, response = propose_cycle_acquisition_candidate(state=state,
        acquisition_release=release,
        event_observer=lambda kind, details: events.append(
            {"event_kind": kind, **dict(details)}))

    assert state["status"] == "proposal_pending"
    assert len(events) == state["pending_candidate"]["search_work"][
        "candidate_example_evaluations"]
    assert state["pending_candidate"]["candidate_program_digest"] == _digest(
        response["candidate_program"])
    assert all(event["event_kind"] == "candidate_example_evaluation"
        for event in events)


def test_sequence_library_arm_routes_qualified_source_through_composition_search():
    source_context = "ctx_" + "f" * 64
    source = build_experimental_procedure(
        skill_id="sequence-source-rule", task_family_id="text-source-family",
        input_type="text", output_type="text",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "prior", "target_token": "alpha",
            "replacement": "xray"}],
        source_bindings=[{"source_id": "sequence-source-example",
            "source_digest": "sha256:" + "e" * 64}],
        recurrence_context_id=source_context)
    receipt = validate_experimental_procedure(skill=source,
        acquisition_examples=[{"input": "prior alpha",
            "expected_output": "prior xray",
            "recurrence_context_id": source_context}],
        validation_examples=[
            {"input": "prior  alpha", "expected_output": "prior  xray",
                "recurrence_context_id": source_context},
            {"input": "prior tail alpha", "expected_output": "prior tail alpha",
                "recurrence_context_id": source_context},
        ])
    qualified = build_target_validated_procedure_from_skill(skill=source,
        validation_receipt=receipt, skill_id="sequence-source-rule-qualified")
    archive = build_experimental_procedure_archive(
        archive_id="sequence-runner-source-archive", procedures=[qualified],
        source_protocol_digest="sha256:" + "d" * 64)
    map_operation = build_sequence_map_text_operation(qualified)
    task = {
        "schema_version": "sentientos.boolean_procedure_cycle_task:v1",
        "task_id": "sequence-runner-map-task",
        "task_family_id": "sequence-runner-target-family",
        "input_type": "sequence_text",
        "program": [map_operation,
            {"op": "sequence_contains_literal", "value": "xray"}],
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "custody_nonce": "b" * 64,
        "probe_rows": [
            {"probe_id": "a1", "role": "acquisition",
                "input": ["buffer", "prior alpha", "spare"]},
            {"probe_id": "a2", "role": "acquisition",
                "input": ["prior  alpha", "buffer"]},
            {"probe_id": "a3", "role": "acquisition",
                "input": ["buffer", "prior tail alpha", "spare"]},
            {"probe_id": "a4", "role": "acquisition",
                "input": ["prior  tail alpha", "buffer"]},
            {"probe_id": "q1", "role": "qualification",
                "input": ["alpha prior"]},
            {"probe_id": "h1", "role": "heldout",
                "input": ["pad", "prior alpha tail", "spare"]},
        ],
    }
    task = bind_sequence_task_to_verified_procedure_archive(task=task,
        archive=archive,
        eligible_source_skill_ids=[qualified["skill_id"]])
    release = release_boolean_procedure_acquisition_examples(task=task)
    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="text")
    preflight = audit_sequence_task_prefreeze_identifiability(
        task=task, library_inventory=inventory)
    assert preflight["prefreeze_status"] == "search_exhausted"
    assert preflight["target_program_is_unique_in_declared_grammar"] is True
    state = new_cycle_acquisition_runner_state(
        arm_condition="library-no-history", acquisition_release=release,
        protocol_digest="sha256:" + "b" * 64,
        scorer_software_digest="sha256:" + "c" * 64,
        signing_key_id="fixture-oracle-key",
        strategy_policy_digest="sha256:" + "9" * 64,
        max_candidate_evaluations=5_000)

    state, response = propose_cycle_acquisition_candidate(state=state,
        acquisition_release=release, library_inventory=inventory,
        expected_library_archive_digest=archive["archive_digest"])

    assert state["status"] == "proposal_pending"
    assert state["pending_candidate"]["source_skill_id"] == qualified["skill_id"]
    assert state["pending_candidate"]["library_inventory_digest"] == inventory[
        "inventory_digest"]
    score = score_boolean_procedure_cycle_qualification(
        task=task, response=response)
    assert score["candidate_qualified"] is True


def _cohort():
    return prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)[0]


def test_qualified_candidate_survives_runner_restart_and_feedback_is_bound(
        tmp_path):
    cohort = _cohort()
    task = cohort["generations"][2]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "b" * 64
    scorer_digest = "sha256:" + "c" * 64
    key_id = "fixture-oracle-key"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    state = new_cycle_acquisition_runner_state(
        arm_condition=CYCLE_CONDITIONS[0], acquisition_release=release,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        strategy_policy_digest="sha256:" + "9" * 64)
    state_path = tmp_path / f"{state['task_digest'][7:]}.json"

    saw_rejection = False
    for _ in range(100):
        state, response = propose_cycle_acquisition_candidate(
            state=state, acquisition_release=release)
        save_cycle_acquisition_runner_state(path=state_path, state=state)

        # A new runner process can reload and replay the pending response
        # idempotently without searching or changing its recorded work.
        restarted = load_cycle_acquisition_runner_state(
            path=state_path, expected_task_digest=state["task_digest"],
            expected_arm_condition=CYCLE_CONDITIONS[0],
            expected_acquisition_release_digest=release["release_digest"],
            expected_protocol_digest=protocol_digest,
            expected_scorer_software_digest=scorer_digest,
            expected_signing_key_id=key_id,
            expected_strategy_policy_digest="sha256:" + "9" * 64)
        with pytest.raises(CycleAcquisitionRunnerError,
                match="cycle_runner_state_task_mismatch"):
            load_cycle_acquisition_runner_state(
                path=state_path, expected_task_digest=state["task_digest"],
                expected_arm_condition=CYCLE_CONDITIONS[0],
                expected_acquisition_release_digest=release["release_digest"],
                expected_protocol_digest=protocol_digest,
                expected_scorer_software_digest="sha256:" + "f" * 64,
                expected_signing_key_id=key_id,
                expected_strategy_policy_digest="sha256:" + "9" * 64)
        with pytest.raises(CycleAcquisitionRunnerError,
                match="cycle_runner_state_task_mismatch"):
            load_cycle_acquisition_runner_state(
                path=state_path, expected_task_digest=state["task_digest"],
                expected_arm_condition=CYCLE_CONDITIONS[0],
                expected_acquisition_release_digest=release["release_digest"],
                expected_protocol_digest=protocol_digest,
                expected_scorer_software_digest=scorer_digest,
                expected_signing_key_id=key_id,
                expected_strategy_policy_digest="sha256:" + "8" * 64)
        repeated, repeated_response = propose_cycle_acquisition_candidate(
            state=restarted, acquisition_release=release)
        assert repeated == restarted
        assert repeated_response == response

        score = score_boolean_procedure_cycle_qualification(
            task=task, response=response)
        attestation = create_boolean_procedure_score_attestation(
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest,
            signing_key_id=key_id, score=score, signer=private_key.sign)
        state, result = apply_cycle_qualification_receipt(state=restarted,
            score=score, attestation=attestation, public_key=public_key)
        save_cycle_acquisition_runner_state(path=state_path, state=state)
        state = load_cycle_acquisition_runner_state(
            path=state_path, expected_task_digest=state["task_digest"],
            expected_arm_condition=CYCLE_CONDITIONS[0],
            expected_acquisition_release_digest=release["release_digest"],
            expected_protocol_digest=protocol_digest,
            expected_scorer_software_digest=scorer_digest,
            expected_signing_key_id=key_id,
            expected_strategy_policy_digest="sha256:" + "9" * 64)
        if result["status"] == "qualified":
            break
        saw_rejection = True
        assert result["status"] == "rejected_and_excluded"
        assert state["excluded_candidate_digests"][-1] == result[
            "candidate_program_digest"]
    else:
        pytest.fail("bounded candidate search did not find a qualified program")

    assert state["status"] == "qualified"
    assert saw_rejection
    assert state["search_work"]["search_calls"] == (
        len(state["rejected_candidates"]) + 1)
    assert state["search_work"]["candidate_evaluations"] > 0
    assert retained_cycle_program_response(state=state) == response
    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_candidate_already_qualified"):
        propose_cycle_acquisition_candidate(state=state,
            acquisition_release=release)


def test_runner_rejects_receipts_for_another_pending_response():
    cohort = _cohort()
    task = cohort["generations"][0]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "d" * 64
    scorer_digest = "sha256:" + "e" * 64
    key_id = "fixture-oracle-key"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    state = new_cycle_acquisition_runner_state(
        arm_condition=CYCLE_CONDITIONS[0], acquisition_release=release,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        strategy_policy_digest="sha256:" + "9" * 64)
    state, response = propose_cycle_acquisition_candidate(
        state=state, acquisition_release=release)
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        score=score, signer=private_key.sign)
    tampered = {**score, "response_digest": "sha256:" + "f" * 64}
    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_qualification_binding_invalid"):
        apply_cycle_qualification_receipt(state=state, score=tampered,
            attestation=attestation, public_key=public_key)
