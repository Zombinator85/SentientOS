from __future__ import annotations

import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import tools.score_boolean_procedure_cycle_packets as cycle_packets
from tools.boolean_procedure_cycle_strategy_policy import (
    build_cycle_strategy_policy,
    build_cycle_strategy_seed_policy,
    create_cycle_strategy_policy_attestation,
    verify_cycle_strategy_policy_attestation,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    TREATMENT_BINDING_SCHEMA_V5,
    TREATMENT_BINDING_SCHEMA_V6,
    TREATMENT_BINDING_SCHEMA_V2,
    build_cycle_treatment_binding,
    create_cycle_treatment_attestation,
    verify_cycle_treatment_attestation,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    current_treatment_search_implementation_digest,
)
from tools.prepare_cognition_cycle_cohort import (
    cycle_task_profile_digest,
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
    release_boolean_procedure_acquisition_examples,
    verify_boolean_procedure_score_attestation,
)
from tools.score_boolean_procedure_cycle_packets import (
    FREEZE_SCHEMA,
    RUNNER_OUTPUT_SCHEMA,
    CycleOraclePacketError,
    _check_freeze,
    _digest,
    _process_request,
    _valid_oracle_request_name,
    close_generation_packet,
    current_implementation_file_digests,
    current_scorer_software_digest,
    score_qualification_packet,
    verify_generation_close_attestation,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
    CycleSearchEventCapture,
    as_program_response,
    propose_next_cycle_candidate,
)

pytestmark = pytest.mark.no_legacy_skip


def test_oracle_request_name_allowlist_includes_only_fixed_source_close():
    assert _valid_oracle_request_name("cycle-score-source-seed-close.json")
    assert _valid_oracle_request_name("source-seed-close.json")
    assert not _valid_oracle_request_name("source-seed-close-copy.json")
    assert not _valid_oracle_request_name("../source-seed-close.json")


@pytest.mark.parametrize(("treatment_id", "slug"), [
    ("retained_static", "treat-static-v2"),
    ("retained_cumulative", "treat-cumulative-v2"),
])
def test_oracle_reads_v2_treatment_response_from_its_bound_identity(
        monkeypatch, treatment_id, slug):
    observed = {}

    def check_directory(*, path, owner, group, mode):
        observed["directory"] = path
        observed["owner"] = owner
        observed["group"] = group
        observed["mode"] = mode

    def read_json(*, path, owner, group, mode):
        observed["response"] = path
        observed["read_owner"] = owner
        observed["read_group"] = group
        observed["read_mode"] = mode
        return {"response_name": "task.response.json"}

    monkeypatch.setattr(cycle_packets, "_check_directory", check_directory)
    monkeypatch.setattr(cycle_packets, "_read_json", read_json)
    response = cycle_packets._read_treatment_runner_response(
        treatment_id=treatment_id, response_name="task.response.json")

    assert response == {"response_name": "task.response.json"}
    assert observed == {
        "directory": cycle_packets.RESPONSES / slug,
        "owner": "sc-runner-" + slug,
        "group": "sc-out-" + slug,
        "mode": 0o2770,
        "response": cycle_packets.RESPONSES / slug / "task.response.json",
        "read_owner": "sc-runner-" + slug,
        "read_group": "sc-out-" + slug,
        "read_mode": 0o640,
    }


def test_cycle_history_profile_scope_uses_only_prior_composition_depths():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "f" * 64)
    target = cohort["generations"][2]["tasks_by_condition"][
        "no-library-cumulative-history"][0]
    target_profile = cycle_task_profile_digest(task=target)
    scope = cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=2,
        task_profile_digest=target_profile)
    expected = sorted({cycle_task_profile_digest(task=entry["task"])
        for entry in seed_cohort["tasks"]
        if entry["generation_index"] < 2})
    future = {cycle_task_profile_digest(task=entry["task"])
        for entry in seed_cohort["tasks"]
        if entry["generation_index"] == 2}
    assert scope == expected
    assert target_profile not in scope
    assert not (set(scope) & future)


def test_cycle_history_profile_scope_allows_same_shape_from_prior_generation():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    prior_task = seed_cohort["tasks"][0]["task"]
    target_task = {**prior_task,
        "task_id": prior_task["task_id"] + "-fresh",
        "recurrence_context_id": "ctx_" + "a" * 64,
        "custody_nonce": "b" * 64}
    target_profile = cycle_task_profile_digest(task=target_task)
    assert target_profile == cycle_task_profile_digest(task=prior_task)
    assert cycle_packets.boolean_procedure_task_digest(
        task=target_task) != cycle_packets.boolean_procedure_task_digest(
            task=prior_task)
    cohort = {"generations": [
        {"generation_index": 0, "tasks_by_condition": {
            "library-cumulative-history": [target_task]}},
        {"generation_index": 1, "tasks_by_condition": {
            "library-cumulative-history": []}},
        {"generation_index": 2, "tasks_by_condition": {
            "library-cumulative-history": []}}]}

    scope = cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=1,
        task_profile_digest=target_profile, cohort=cohort,
        arm_condition="library-cumulative-history")
    assert target_profile in scope
    assert cycle_packets._filter_cycle_history_records(
        records=[{"task_profile_digest": target_profile}],
        task_profile_digest=target_profile,
        history_profile_scope=scope) == [
            {"task_profile_digest": target_profile}]


def test_later_static_history_prefers_exact_seed_profile():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    target_profile = cycle_task_profile_digest(
        task=seed_cohort["tasks"][0]["task"])
    scope = cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=2,
        task_profile_digest=target_profile)
    revisions = {strategy: _digest({"strategy": strategy})
        for strategy in DEFAULT_STRATEGY_ORDER}

    assert target_profile in scope
    records = [{"task_profile_digest": target_profile,
        "strategy_id": strategy,
        "strategy_revision_digest": revisions[strategy]}
        for strategy in revisions for _ in range(2)]
    assert cycle_packets._prefer_exact_history_profile_scope(
        records=records, task_profile_digest=target_profile,
        history_profile_scope=scope,
        strategy_revision_digests=revisions) == [target_profile]


def test_later_history_falls_back_to_prior_profiles_when_exact_is_absent():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    target_profile = "sha256:" + "a" * 64
    expected = sorted({cycle_task_profile_digest(task=entry["task"])
        for entry in seed_cohort["tasks"]
        if entry["generation_index"] < 2})

    assert target_profile not in expected
    assert cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=2,
        task_profile_digest=target_profile) == expected


def test_exact_profile_history_falls_back_when_a_strategy_is_under_observed():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    target_profile = cycle_task_profile_digest(
        task=seed_cohort["tasks"][0]["task"])
    broad_scope = cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=2,
        task_profile_digest=target_profile)
    revisions = {strategy: _digest({"strategy": strategy})
        for strategy in DEFAULT_STRATEGY_ORDER}
    records = [{"task_profile_digest": target_profile,
        "strategy_id": strategy,
        "strategy_revision_digest": revisions[strategy]}
        for strategy in revisions for _ in range(2)
        if strategy != DEFAULT_STRATEGY_ORDER[-1]]

    assert cycle_packets._prefer_exact_history_profile_scope(
        records=records, task_profile_digest=target_profile,
        history_profile_scope=broad_scope,
        strategy_revision_digests=revisions) == broad_scope


def test_generation_zero_unmatched_profile_uses_frozen_seed_profiles():
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    seed_profiles = sorted({cycle_task_profile_digest(task=entry["task"])
        for entry in seed_cohort["tasks"]})
    assert len(seed_profiles) == 3
    assert cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=0,
        task_profile_digest=seed_profiles[0]) is None
    deeper_profile = "sha256:" + "a" * 64
    scope = cycle_packets._cycle_history_profile_scope(
        seed_cohort=seed_cohort, target_generation_index=0,
        task_profile_digest=deeper_profile, target_program_depth=4)
    expected_lower_depth_profiles = sorted({
        cycle_task_profile_digest(task=entry["task"])
        for entry in seed_cohort["tasks"]
        if cycle_packets.cycle_scorer._recursive_program_cost(
            entry["task"]["program"]) < 4})
    assert scope == expected_lower_depth_profiles
    assert deeper_profile not in scope
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_history_profile_scope_invalid"):
        cycle_packets._cycle_history_profile_scope(
            seed_cohort=seed_cohort, target_generation_index=0,
            task_profile_digest=deeper_profile, target_program_depth=1)


def test_ensure_oracle_key_initializes_once_and_returns_only_public_identity(
        monkeypatch, tmp_path):
    key_path = tmp_path / "oracle-ed25519.pem"
    monkeypatch.setattr(cycle_packets, "SIGNING_KEY_PATH", key_path)
    initialized = {"signing_key_id": KEY_ID,
        "oracle_public_key_hex": "a" * 64, "authority": False}
    monkeypatch.setattr(cycle_packets, "_initialize_key", lambda: initialized)
    monkeypatch.setattr(cycle_packets, "_show_key", lambda: initialized)

    assert cycle_packets._ensure_key() == initialized
    key_path.write_bytes(b"private key is not returned")
    assert cycle_packets._ensure_key() == initialized


ARCHIVE_DIGEST = "sha256:" + "a" * 64
PROTOCOL_DIGEST = "sha256:" + "b" * 64
SCORER_DIGEST = "sha256:" + "c" * 64
KEY_ID = "cycle-oracle-test"
STATE_DIGEST = "sha256:" + "e" * 64
PROFILE_DIGEST = "sha256:" + "1" * 64
REVISIONS = {strategy: "sha256:" + format(index + 2, "064x")
    for index, strategy in enumerate(DEFAULT_STRATEGY_ORDER)}


def test_cycle_freeze_pins_full_implementation_surface():
    cohort = {"schema_version": "fixture", "tasks": []}
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    cohort_digest = _digest(cohort)
    file_digests = current_implementation_file_digests()
    assert "tools/cognition_cycle_runner_process.py" in file_digests
    assert "tools/cognition_cycle_os_boundary_contract.py" \
        in cycle_packets._SCORER_FILES
    request = {"protocol_digest": PROTOCOL_DIGEST,
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": current_scorer_software_digest(),
        "signing_key_id": KEY_ID}
    freeze = {"schema_version": FREEZE_SCHEMA,
        "cohort_digest": cohort_digest,
        "seed_cohort_digest": _digest(seed_cohort),
        "source_archive_digest": ARCHIVE_DIGEST,
        "source_close_digest": "sha256:" + "f" * 64,
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": request["scorer_software_digest"],
        "signing_key_id": KEY_ID,
        "implementation_file_digests": file_digests,
        "authority": False}

    _check_freeze(freeze=freeze, cohort=cohort, seed_cohort=seed_cohort,
        request=request)

    incomplete = {**freeze, "implementation_file_digests": {
        key: value for key, value in file_digests.items()
        if key != "tools/run_boolean_procedure_cycle_acquisition.py"}}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_freeze_binding_invalid"):
        _check_freeze(freeze=incomplete, cohort=cohort,
            seed_cohort=seed_cohort, request=request)

    tampered = {**file_digests,
        "tools/run_boolean_procedure_cycle_acquisition.py": "sha256:" + "0" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_implementation_pin_mismatch"):
        _check_freeze(freeze={**freeze,
            "implementation_file_digests": tampered},
            cohort=cohort, seed_cohort=seed_cohort, request=request)


def test_v6_failure_conflict_cache_freeze_binds_orchestration_digests():
    from tools.prepare_cognition_cycle_frozen_cohorts import (
        FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA,
        build_failure_conflict_pilot_freeze_record,
        failure_conflict_cache_ablation_pilot_protocol_plan,
    )

    plan = failure_conflict_cache_ablation_pilot_protocol_plan(
        repository_root=".")
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=plan["manifest"][
            "target_tasks_per_generation"],
        target_depths_by_generation=plan["manifest"][
            "target_depths_by_generation"])
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    freeze = build_failure_conflict_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=plan["protocol_digest"],
        signing_key_id=KEY_ID)
    freeze["schema_version"] = FAILURE_CONFLICT_CACHE_ABLATION_FREEZE_SCHEMA
    freeze["orchestration_file_digests"] = plan[
        "orchestration_file_digests"]
    request = {"protocol_digest": plan["protocol_digest"],
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": plan["scorer_software_digest"],
        "signing_key_id": KEY_ID}

    _check_freeze(freeze=freeze, cohort=cohort, seed_cohort=seed_cohort,
        request=request)

    orchestration = dict(freeze["orchestration_file_digests"])
    first_file = sorted(orchestration)[0]
    orchestration[first_file] = "sha256:" + "0" * 64
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_implementation_pin_mismatch"):
        _check_freeze(freeze={**freeze,
            "orchestration_file_digests": orchestration},
            cohort=cohort, seed_cohort=seed_cohort, request=request)


def _selection(*, task_profile_digest=PROFILE_DIGEST):
    import hashlib
    import json

    semantic = {
        "schema_version": "sentientos.acquisition_strategy_history_selection:v4",
        "task_profile_digest": task_profile_digest,
        "procedure_archive_digest": ARCHIVE_DIGEST,
        "history_inventory_digest": "sha256:" + "2" * 64,
        "selected_strategy_id": DEFAULT_STRATEGY_ORDER[0],
        "strategy_revision_digests": REVISIONS,
        "outcome_evidence_reverified": True,
        "history_inventory_reverified": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    encoded = json.dumps(semantic, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return {**semantic, "selection_digest": "sha256:" +
        hashlib.sha256(encoded).hexdigest()}


def _selection_reverifier(*, selection_record, **selection_inputs):
    del selection_inputs
    return {"selection_digest": selection_record["selection_digest"],
        "outcome_receipts_reverified": True,
        "history_inventory_reverified": True, "authority": False}


def _policy_binding(*, cohort, task, condition, key):
    task_digest = boolean_procedure_task_digest(task=task)
    profile_digest = cycle_task_profile_digest(task=task)
    use_history = condition in {
        "no-library-static-history", "library-static-history",
        "no-library-cumulative-history", "library-cumulative-history"}
    policy = build_cycle_strategy_policy(
        arm_condition=condition, task_digest=task_digest,
        task_profile_digest=profile_digest, generation_index=0,
        history_source_ids=(("seed",) if use_history else ()),
        history_closure_digests=(("sha256:" + "3" * 64,)
            if use_history else ()),
        strategy_revision_digests=REVISIONS,
        selection_record=(_selection(task_profile_digest=profile_digest)
            if use_history else None),
        procedure_archive_digest=ARCHIVE_DIGEST)
    attestation = create_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        policy=policy, signer=key.sign,
        selection_record=(_selection(task_profile_digest=profile_digest)
            if use_history else None),
        selection_inputs=({} if use_history else None),
        selection_reverifier=(_selection_reverifier if use_history else None))
    return {"policy": policy, "attestation": attestation}


@pytest.fixture
def signed_cohort():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "f" * 64)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return cohort, key, public


def test_oracle_attests_roster_bound_no_history_policy(signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort = {"fixture": "seed"}
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    policy = build_cycle_strategy_policy(
        arm_condition=condition,
        task_digest=boolean_procedure_task_digest(task=task),
        task_profile_digest=cycle_task_profile_digest(task=task),
        generation_index=0,
        history_source_ids=[], history_closure_digests=[],
        strategy_revision_digests=REVISIONS, selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "policy_attestation", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": 0, "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "strategy_policy": policy}

    packet = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=key,
        public_key=public, key_id=KEY_ID,
        expected_source_archive_digest=ARCHIVE_DIGEST)

    assert packet["action"] == "policy_attestation"
    assert packet["strategy_policy"] == policy
    assert packet["answer_values_revealed"] is False
    assert verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=policy,
        attestation=packet["attestation"])

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_source_archive_binding_invalid"):
        _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key,
            public_key=public, key_id=KEY_ID,
            expected_source_archive_digest="sha256:" + "0" * 64)


def test_oracle_attests_treatment_binding_only_for_frozen_roster_task(
        signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort = {"fixture": "seed"}
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    binding = build_cycle_treatment_binding(
        treatment_id="primitive",
        task_digest=boolean_procedure_task_digest(task=task),
        protocol_digest=PROTOCOL_DIGEST,
        source_archive_digest=ARCHIVE_DIGEST,
        search_implementation_digest=SCORER_DIGEST,
        max_candidate_evaluations=100)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "treatment_binding_attestation",
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": 0, "arm_condition": condition,
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "treatment_binding": binding}
    packet = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)
    assert packet["action"] == "treatment_binding_attestation"
    assert packet["treatment_binding"] == binding
    assert packet["answer_values_revealed"] is False
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, public_key=public,
        attestation=packet["attestation"])

    request["treatment_binding"] = {**binding,
        "task_digest": "sha256:" + "0" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_treatment_binding_invalid"):
        _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)


def test_oracle_rejects_no_history_policy_with_wrong_task_profile(signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort = {"fixture": "seed"}
    task = cohort["generations"][0]["tasks_by_condition"][
        "no-library-no-history"][0]
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-no-history",
        task_digest=boolean_procedure_task_digest(task=task),
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=[], history_closure_digests=[],
        strategy_revision_digests=REVISIONS, selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "policy_attestation", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": 0, "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "strategy_policy": policy}

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_policy_task_profile_mismatch"):
        _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key,
            public_key=public, key_id=KEY_ID)


def test_oracle_refuses_history_policy_without_protected_replay(signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort = {"fixture": "seed"}
    task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-static-history"][0]
    profile_digest = cycle_task_profile_digest(task=task)
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-static-history",
        task_digest=boolean_procedure_task_digest(task=task),
        task_profile_digest=profile_digest, generation_index=1,
        history_source_ids=["seed"],
        history_closure_digests=["sha256:" + "3" * 64],
        strategy_revision_digests=REVISIONS,
        selection_record=_selection(task_profile_digest=profile_digest),
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "policy_attestation", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": 1, "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "strategy_policy": policy}

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_policy_history_reverification_required"):
        _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key,
            public_key=public, key_id=KEY_ID)


def test_oracle_attests_seed_policy_against_private_seed_roster(signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    entry = seed_cohort["tasks"][0]
    policy = build_cycle_strategy_seed_policy(
        task_digest=boolean_procedure_task_digest(task=entry["task"]),
        task_profile_digest=cycle_task_profile_digest(task=entry["task"]),
        generation_index=entry["generation_index"],
        seed_design_digest=seed_cohort["seed_design_digest"],
        seed_task_index=entry["seed_task_index"],
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "seed_policy_attestation", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "seed_task_index": 0,
        "strategy_policy": policy}

    packet = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)

    assert packet["action"] == "seed_policy_attestation"
    assert packet["seed_cohort_digest"] == _digest(seed_cohort)
    assert verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=policy,
        attestation=packet["attestation"])


def test_source_seed_policy_is_bound_to_empty_library_bootstrap_identity(
        signed_cohort):
    from tools.boolean_procedure_cycle_strategy_policy import (
        SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
    )

    _, key, public = signed_cohort
    source_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    entry = source_seed["tasks"][0]
    policy = build_cycle_strategy_seed_policy(
        task_digest=boolean_procedure_task_digest(task=entry["task"]),
        task_profile_digest=cycle_task_profile_digest(task=entry["task"]),
        generation_index=entry["generation_index"],
        seed_design_digest=source_seed["seed_design_digest"],
        seed_task_index=entry["seed_task_index"],
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=SOURCE_BOOTSTRAP_ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "seed_policy_attestation",
        "cohort_digest": _digest(source_seed),
        "seed_cohort_digest": _digest(source_seed),
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "seed_task_index": 0,
        "strategy_policy": policy}
    _process_request(request=request, cohort=source_seed,
        seed_cohort=source_seed, key=key, public_key=public, key_id=KEY_ID,
        expected_source_archive_digest=SOURCE_BOOTSTRAP_ARCHIVE_DIGEST)

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_source_archive_binding_invalid"):
        _process_request(request=request, cohort=source_seed,
            seed_cohort=source_seed, key=key, public_key=public,
            key_id=KEY_ID,
            expected_source_archive_digest="sha256:" + "0" * 64)


def test_oracle_rejects_seed_policy_with_wrong_task_profile(signed_cohort):
    cohort, key, public = signed_cohort
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    entry = seed_cohort["tasks"][0]
    policy = build_cycle_strategy_seed_policy(
        task_digest=boolean_procedure_task_digest(task=entry["task"]),
        task_profile_digest=PROFILE_DIGEST,
        generation_index=entry["generation_index"],
        seed_design_digest=seed_cohort["seed_design_digest"],
        seed_task_index=entry["seed_task_index"],
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "seed_policy_attestation", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "seed_task_index": 0,
        "strategy_policy": policy}

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_seed_policy_binding_invalid"):
        _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key,
            public_key=public, key_id=KEY_ID)


def test_oracle_seed_qualification_returns_no_heldout_answers(
        signed_cohort, monkeypatch):
    import tools.score_boolean_procedure_cycle_packets as packets

    cohort, key, public = signed_cohort
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    entry = seed_cohort["tasks"][0]
    task = entry["task"]
    task_digest = boolean_procedure_task_digest(task=task)
    policy = build_cycle_strategy_seed_policy(
        task_digest=task_digest,
        task_profile_digest=cycle_task_profile_digest(task=task),
        generation_index=entry["generation_index"],
        seed_design_digest=seed_cohort["seed_design_digest"],
        seed_task_index=entry["seed_task_index"],
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    attestation = create_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        policy=policy, signer=key.sign)
    runner_packet = _runner_packet(task=task,
        condition="no-library-no-history",
        policy_digest=policy["policy_digest"])
    runner_packet["history_policy"] = "seed_bootstrap"
    runner_packet["strategy_order"] = policy["strategy_order"]
    monkeypatch.setattr(packets, "_read_runner_response",
        lambda **kwargs: runner_packet)
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "seed_qualification", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": entry["generation_index"],
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "seed_task_index": 0,
        "arm_condition": "no-library-no-history", "task_digest": task_digest,
        "response_name": "seed.response.json", "strategy_policy": policy,
        "strategy_policy_attestation": attestation}

    packet = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)

    assert packet["action"] == "seed_qualification_feedback"
    assert packet["score"]["candidate_qualified"] is True
    assert packet["score"]["heldout_evaluated"] is False
    assert packet["score"]["heldout_answers_accessed"] is False
    assert packet["seed_task_index"] == 0


def test_oracle_seed_close_routes_full_answer_free_receipt(
        signed_cohort, monkeypatch):
    import tools.score_boolean_procedure_cycle_packets as packets
    from tools.score_boolean_procedure_cycle_independent import (
        verify_boolean_procedure_cycle_seed_close_attestation,
    )

    cohort, key, public = signed_cohort
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "9" * 64)
    response_refs = {}
    policy_bindings = {}
    runner_packets = {}
    for entry in seed_cohort["tasks"]:
        task = entry["task"]
        task_digest = boolean_procedure_task_digest(task=task)
        policy = build_cycle_strategy_seed_policy(
            task_digest=task_digest,
            task_profile_digest=cycle_task_profile_digest(task=task),
            generation_index=entry["generation_index"],
            seed_design_digest=seed_cohort["seed_design_digest"],
            seed_task_index=entry["seed_task_index"],
            strategy_priority_id=entry["strategy_priority_id"],
            strategy_revision_digests=REVISIONS,
            procedure_archive_digest=ARCHIVE_DIGEST)
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            policy=policy, signer=key.sign)
        response_name = f"seed-{entry['seed_task_index']}.response.json"
        response_refs[task_digest] = response_name
        policy_bindings[task_digest] = {
            "strategy_policy": policy,
            "strategy_policy_attestation": attestation}
        runner_packets[response_name] = {
            "schema_version": RUNNER_OUTPUT_SCHEMA,
            "action": "retained_candidate",
            "arm_condition": "no-library-no-history",
            "task_digest": task_digest,
            "strategy_policy_digest": policy["policy_digest"],
            "source_skill_id": None,
            "source_skill_digest": None,
            "library_inventory_digest": None,
            "state_digest": STATE_DIGEST,
            "status": "qualified",
            "program_response": {
                "schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "candidate",
                "candidate_program": task["program"]},
            "search_work": {
                "search_calls": 1,
                "candidate_programs_enumerated": 1,
                "candidate_evaluations": 1,
                "candidate_example_evaluations": 3,
                "library_candidates_scanned": 0,
                "library_candidates_proposed": 0},
            "search_event_payload": None}
    monkeypatch.setattr(packets, "_read_runner_response",
        lambda *, arm_condition, response_name:
            runner_packets[response_name])
    request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "seed_close", "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID, "responses": response_refs,
        "policy_bindings": policy_bindings}

    receipt = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)

    assert receipt["task_count"] == 18
    assert receipt["answer_values_revealed"] is False
    assert verify_boolean_procedure_cycle_seed_close_attestation(
        receipt=receipt, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)

    # The oracle replays the protected close receipt before attesting a
    # static-history policy. The request carries only its
    # basename; the receipt itself is supplied by the protected oracle store.
    target = cohort["generations"][1]["tasks_by_condition"][
        "no-library-static-history"][0]
    target_digest = boolean_procedure_task_digest(task=target)
    profile_digest = cycle_task_profile_digest(task=target)
    selection = packets._select_seed_history(receipt=receipt,
        seed_cohort=seed_cohort, task_profile_digest=profile_digest,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=REVISIONS,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, target_generation_index=1)
    reordered_selection = packets._select_seed_history(receipt=receipt,
        seed_cohort=seed_cohort, task_profile_digest=profile_digest,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=dict(reversed(list(REVISIONS.items()))),
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, target_generation_index=1)
    assert reordered_selection == selection
    history_policy = build_cycle_strategy_policy(
        arm_condition="no-library-static-history",
        task_digest=target_digest, task_profile_digest=profile_digest,
        generation_index=1, history_source_ids=["seed"],
        history_closure_digests=[receipt["close_digest"]],
        strategy_revision_digests=REVISIONS, selection_record=selection,
        procedure_archive_digest=ARCHIVE_DIGEST)
    assert history_policy["history_policy"] == "static_seed"
    monkeypatch.setattr(packets, "_read_seed_close_result",
        lambda *, result_name: receipt)
    history_request = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
        "action": "history_policy_attestation",
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "generation_index": 1, "protocol_digest": PROTOCOL_DIGEST,
        "scorer_software_digest": SCORER_DIGEST,
        "signing_key_id": KEY_ID,
        "seed_close_result_name": "cycle-score-seed.result.json",
        "strategy_policy": history_policy}
    assert history_request["generation_index"] == history_policy["generation_index"]
    serialized_history_request = json.loads(json.dumps(history_request,
        sort_keys=True))
    attested = _process_request(request=serialized_history_request,
        cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)
    assert attested["action"] == "history_policy_attestation"
    assert attested["strategy_policy"] == history_policy
    assert verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=history_policy,
        attestation=attested["attestation"])

    second_target = cohort["generations"][1]["tasks_by_condition"][
        "no-library-static-history"][1]
    second_policy = build_cycle_strategy_policy(
        arm_condition="no-library-static-history",
        task_digest=boolean_procedure_task_digest(task=second_target),
        task_profile_digest=profile_digest, generation_index=1,
        history_source_ids=["seed"],
        history_closure_digests=[receipt["close_digest"]],
        strategy_revision_digests=REVISIONS, selection_record=selection,
        procedure_archive_digest=ARCHIVE_DIGEST)
    original_select = packets._select_seed_history
    selection_call_count = 0

    def count_selection_replays(**kwargs):
        nonlocal selection_call_count
        selection_call_count += 1
        return original_select(**kwargs)

    monkeypatch.setattr(packets, "_select_seed_history",
        count_selection_replays)
    batch_request = {key: value for key, value in history_request.items()
        if key != "strategy_policy"}
    batch_request.update({"action": "history_policy_attestation_batch",
        "strategy_policies": [history_policy, second_policy]})
    batch = _process_request(request=json.loads(json.dumps(batch_request,
        sort_keys=True)), cohort=cohort, seed_cohort=seed_cohort, key=key,
        public_key=public, key_id=KEY_ID)
    assert batch["action"] == "history_policy_attestation_batch"
    assert batch["history_profile_count"] == 1
    assert batch["history_selection_build_count"] == 1
    assert selection_call_count == 1
    assert [entry["strategy_policy"] for entry
        in batch["policy_attestations"]] == [history_policy, second_policy]
    for policy_entry in batch["policy_attestations"]:
        assert verify_cycle_strategy_policy_attestation(
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public,
            policy=policy_entry["strategy_policy"],
            attestation=policy_entry["attestation"])

    duplicate_batch = {**batch_request,
        "strategy_policies": [history_policy, history_policy]}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_history_policy_batch_invalid"):
        _process_request(request=duplicate_batch, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public,
            key_id=KEY_ID)

    import copy
    tampered_receipt = copy.deepcopy(receipt)
    tampered_receipt["scores"][0]["search_work"][
        "candidate_example_evaluations"] += 1
    monkeypatch.setattr(packets, "_read_seed_close_result",
        lambda *, result_name: tampered_receipt)
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_seed_history_receipt_invalid"):
        _process_request(request=history_request, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public,
            key_id=KEY_ID)

    monkeypatch.setattr(packets, "_read_seed_close_result",
        lambda *, result_name: receipt)
    cumulative_target = cohort["generations"][0]["tasks_by_condition"][
        "no-library-cumulative-history"][0]
    cumulative_profile = cycle_task_profile_digest(task=cumulative_target)
    cumulative_selection = packets._select_seed_history(receipt=receipt,
        seed_cohort=seed_cohort, task_profile_digest=cumulative_profile,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=REVISIONS,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)
    cumulative_policy = build_cycle_strategy_policy(
        arm_condition="no-library-cumulative-history",
        task_digest=boolean_procedure_task_digest(task=cumulative_target),
        task_profile_digest=cumulative_profile, generation_index=0,
        history_source_ids=["seed"],
        history_closure_digests=[receipt["close_digest"]],
        strategy_revision_digests=REVISIONS,
        selection_record=cumulative_selection,
        procedure_archive_digest=ARCHIVE_DIGEST)
    cumulative_request = {**history_request,
        "generation_index": 0,
        "generation_close_result_names": [],
        "strategy_policy": cumulative_policy}
    cumulative_attested = _process_request(request=cumulative_request,
        cohort=cohort, seed_cohort=seed_cohort, key=key,
        public_key=public, key_id=KEY_ID)
    assert cumulative_attested["strategy_policy"] == cumulative_policy

    # Library-backed policies bind the inventory digest. The oracle must
    # include that binding when it independently replays both single and
    # batched policy attestations.
    inventory_digest = "sha256:" + "d" * 64
    library_tasks = cohort["generations"][0]["tasks_by_condition"][
        "library-static-history"]
    library_policies = []
    for task in library_tasks:
        task_profile = cycle_task_profile_digest(task=task)
        task_selection = packets._select_seed_history(receipt=receipt,
            seed_cohort=seed_cohort, task_profile_digest=task_profile,
            procedure_archive_digest=ARCHIVE_DIGEST,
            strategy_revision_digests=REVISIONS,
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, target_generation_index=0)
        library_policies.append(build_cycle_strategy_policy(
            arm_condition="library-static-history",
            task_digest=boolean_procedure_task_digest(task=task),
            task_profile_digest=task_profile, generation_index=0,
            history_source_ids=["seed"],
            history_closure_digests=[receipt["close_digest"]],
            strategy_revision_digests=REVISIONS,
            selection_record=task_selection,
            procedure_archive_digest=ARCHIVE_DIGEST,
            library_inventory_digest=inventory_digest))
    library_request = {**history_request,
        "generation_index": 0, "strategy_policy": library_policies[0]}
    library_attested = _process_request(request=library_request,
        cohort=cohort, seed_cohort=seed_cohort, key=key,
        public_key=public, key_id=KEY_ID)
    assert library_attested["strategy_policy"] == library_policies[0]
    library_batch_request = {key: value
        for key, value in library_request.items()
        if key != "strategy_policy"}
    library_batch_request.update({
        "action": "history_policy_attestation_batch",
        "strategy_policies": library_policies})
    library_batch = _process_request(request=library_batch_request,
        cohort=cohort, seed_cohort=seed_cohort, key=key,
        public_key=public, key_id=KEY_ID)
    assert [entry["strategy_policy"]
        for entry in library_batch["policy_attestations"]] == library_policies

    generation_close_results = {}
    for condition in cohort["conditions"]:
        generation_close_results[condition] = {}
        for task_index, task in enumerate(cohort["generations"][0][
                "tasks_by_condition"][condition]):
            task_digest = boolean_procedure_task_digest(task=task)
            if condition in {"no-library-cumulative-history",
                    "library-cumulative-history"}:
                profile = cycle_task_profile_digest(task=task)
                selection = packets._select_seed_history(receipt=receipt,
                    seed_cohort=seed_cohort, task_profile_digest=profile,
                    procedure_archive_digest=ARCHIVE_DIGEST,
                    strategy_revision_digests=REVISIONS,
                    protocol_digest=PROTOCOL_DIGEST,
                    scorer_software_digest=SCORER_DIGEST,
                    signing_key_id=KEY_ID, public_key=public)
                policy = build_cycle_strategy_policy(
                    arm_condition=condition, task_digest=task_digest,
                    task_profile_digest=profile, generation_index=0,
                    history_source_ids=["seed"],
                    history_closure_digests=[receipt["close_digest"]],
                    strategy_revision_digests=REVISIONS,
                    selection_record=selection,
                    procedure_archive_digest=ARCHIVE_DIGEST)
                attestation = create_cycle_strategy_policy_attestation(
                    protocol_digest=PROTOCOL_DIGEST,
                    scorer_software_digest=SCORER_DIGEST,
                    signing_key_id=KEY_ID, policy=policy, signer=key.sign,
                    selection_record=selection, selection_inputs={},
                    selection_reverifier=_selection_reverifier)
                binding = {"policy": policy, "attestation": attestation}
            else:
                binding = _policy_binding(cohort=cohort, task=task,
                    condition=condition, key=key)
            runner_packet = _runner_packet(task=task, condition=condition,
                    policy_digest=binding["policy"]["policy_digest"],
                    action="retained_candidate")
            if (condition == "no-library-cumulative-history"
                    and task_index == 0):
                runner_packet = _terminal_runner_packet(task=task,
                    condition=condition,
                    policy_digest=binding["policy"]["policy_digest"],
                    strategy_policy=binding["policy"])
            generation_close_results[condition][task_digest] = {
                "packet": runner_packet,
                "binding": binding}
    prior_runner_packets = {
        condition: {task_digest: row["packet"] for task_digest, row in rows.items()}
        for condition, rows in generation_close_results.items()}
    prior_policy_bindings = {
        condition: {task_digest: row["binding"]
            for task_digest, row in rows.items()}
        for condition, rows in generation_close_results.items()}
    prior_result = close_generation_packet(cohort=cohort,
        generation_index=0, runner_packets=prior_runner_packets,
        policy_bindings=prior_policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)
    prior_result["oracle_public_key_hex"] = public.hex()

    next_task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-cumulative-history"][0]
    next_profile = cycle_task_profile_digest(task=next_task)
    next_selection = packets._select_cumulative_history(
        seed_receipt=receipt, seed_cohort=seed_cohort, cohort=cohort,
        arm_condition="no-library-cumulative-history",
        target_generation_index=1, generation_close_results=[prior_result],
        task_profile_digest=next_profile,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=REVISIONS,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, public_key=public)
    reordered_cumulative_selection = packets._select_cumulative_history(
        seed_receipt=receipt, seed_cohort=seed_cohort, cohort=cohort,
        arm_condition="no-library-cumulative-history",
        target_generation_index=1, generation_close_results=[prior_result],
        task_profile_digest=next_profile,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=dict(reversed(list(REVISIONS.items()))),
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, public_key=public)
    assert reordered_cumulative_selection == next_selection
    static_selection = packets._select_seed_history(receipt=receipt,
        seed_cohort=seed_cohort, task_profile_digest=next_profile,
        procedure_archive_digest=ARCHIVE_DIGEST,
        strategy_revision_digests=REVISIONS,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, target_generation_index=1)
    assert next_selection["history_task_profile_digests"] == \
        static_selection["history_task_profile_digests"]
    assert next_selection["history_record_count"] == \
        static_selection["history_record_count"] + 2
    assert next_selection["matching_history_record_count"] == \
        static_selection["matching_history_record_count"] + 2
    assert next_selection["matching_history_record_count"] == \
        next_selection["history_record_count"]
    assert static_selection["matching_history_record_count"] == \
        static_selection["history_record_count"]
    assert next_selection["history_task_profile_digests"] == [
        cycle_task_profile_digest(task=cohort["generations"][0][
            "tasks_by_condition"]["no-library-cumulative-history"][0])]
    next_policy = build_cycle_strategy_policy(
        arm_condition="no-library-cumulative-history",
        task_digest=boolean_procedure_task_digest(task=next_task),
        task_profile_digest=next_profile, generation_index=1,
        history_source_ids=["seed", "generation-0"],
        history_closure_digests=[receipt["close_digest"],
            prior_result["close_receipt"]["close_digest"]],
        strategy_revision_digests=REVISIONS,
        selection_record=next_selection,
        procedure_archive_digest=ARCHIVE_DIGEST)
    monkeypatch.setattr(packets, "_read_generation_close_result",
        lambda *, result_name: prior_result)
    next_request = {**cumulative_request, "generation_index": 1,
        "generation_close_result_names": ["cycle-score-generation-0.result.json"],
        "strategy_policy": next_policy}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_generation_history_prefix_invalid"):
        _process_request(request={**next_request,
            "generation_close_result_names": []}, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public,
            key_id=KEY_ID)
    next_attested = _process_request(request=next_request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)
    assert next_attested["strategy_policy"] == next_policy
    assert verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=next_policy,
        attestation=next_attested["attestation"])

    second_next_task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-cumulative-history"][1]
    second_next_policy = build_cycle_strategy_policy(
        arm_condition="no-library-cumulative-history",
        task_digest=boolean_procedure_task_digest(task=second_next_task),
        task_profile_digest=next_profile, generation_index=1,
        history_source_ids=["seed", "generation-0"],
        history_closure_digests=[receipt["close_digest"],
            prior_result["close_receipt"]["close_digest"]],
        strategy_revision_digests=REVISIONS,
        selection_record=next_selection,
        procedure_archive_digest=ARCHIVE_DIGEST)
    original_cumulative_select = packets._select_cumulative_history
    cumulative_selection_call_count = 0
    generation_zero_replay_depths = []

    def count_cumulative_selection_replays(**kwargs):
        nonlocal cumulative_selection_call_count
        cumulative_selection_call_count += 1
        if kwargs.get("target_generation_index") == 0:
            generation_zero_replay_depths.append(
                kwargs.get("target_program_depth"))
        return original_cumulative_select(**kwargs)

    monkeypatch.setattr(packets, "_select_cumulative_history",
        count_cumulative_selection_replays)
    cumulative_batch_request = {
        key: value for key, value in next_request.items()
        if key != "strategy_policy"}
    cumulative_batch_request.update({
        "action": "history_policy_attestation_batch",
        "strategy_policies": [next_policy, second_next_policy]})
    cumulative_batch = _process_request(
        request=cumulative_batch_request, cohort=cohort,
        seed_cohort=seed_cohort, key=key, public_key=public, key_id=KEY_ID)
    assert cumulative_batch["history_profile_count"] == 1
    assert cumulative_batch["history_selection_build_count"] == 1
    # One outer selection and one nested replay for prior-generation outcomes.
    assert cumulative_selection_call_count == 2
    generation_zero_task = cohort["generations"][0]["tasks_by_condition"][
        "no-library-cumulative-history"][0]
    assert generation_zero_replay_depths == [
        packets.cycle_scorer._recursive_program_cost(
            generation_zero_task["program"])]
    assert [entry["strategy_policy"] for entry
        in cumulative_batch["policy_attestations"]] == [
            next_policy, second_next_policy]

    import copy
    tampered_generation = copy.deepcopy(prior_result)
    close_receipt = tampered_generation["close_receipt"]
    close_receipt["condition_strategy_outcomes"][
        "no-library-cumulative-history"][0]["score"][
            "candidate_program_digest"] = "sha256:" + "0" * 64
    close_receipt["close_digest"] = _digest({key: value
        for key, value in close_receipt.items() if key != "close_digest"})
    tampered_generation["packet_digest"] = _digest({key: value
        for key, value in tampered_generation.items()
        if key not in {"packet_digest", "oracle_public_key_hex"}})
    monkeypatch.setattr(packets, "_read_generation_close_result",
        lambda *, result_name: tampered_generation)
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_generation_history_close_invalid"):
        _process_request(request=next_request, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public,
            key_id=KEY_ID)


def _runner_packet(*, task, condition, policy_digest,
        action="propose", program=None):
    task_digest = boolean_procedure_task_digest(task=task)
    response = {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": task_digest,
        "status": "candidate",
        "candidate_program": task["program"] if program is None else program,
    }
    packet = {
        "schema_version": RUNNER_OUTPUT_SCHEMA,
        "action": action,
        "arm_condition": condition,
        "task_digest": task_digest,
        "strategy_policy_digest": policy_digest,
        "source_skill_id": None,
        "source_skill_digest": None,
        "library_inventory_digest": None,
        "state_digest": STATE_DIGEST,
        "status": "proposal_pending" if action == "propose" else "qualified",
        "program_response": response,
        "search_work": {
            "search_calls": 0,
            "candidate_programs_enumerated": 0,
            "candidate_evaluations": 0,
            "candidate_example_evaluations": 0,
            "library_candidates_scanned": 0,
            "library_candidates_proposed": 0},
        "search_event_payload": None,
    }
    if action == "propose":
        support_count = sum(row["role"] == "acquisition"
            for row in task["probe_rows"])
        acquisition_release = release_boolean_procedure_acquisition_examples(
            task=task)
        event_capture = CycleSearchEventCapture(
            task_digest=response["task_digest"],
            acquisition_release_digest=acquisition_release["release_digest"],
            strategy_policy_digest=policy_digest,
            support_example_count=support_count)
        for feedback_index in range(support_count):
            event_capture("candidate_example_evaluation", {
                "candidate_digest": _digest(response["candidate_program"]),
                "feedback_index": feedback_index})
        packet.update({
            "history_policy": "none",
            "history_source_ids": [],
            "selection_digest": None,
            "strategy_order": list(DEFAULT_STRATEGY_ORDER),
            "search_call_work": {"candidate_programs_enumerated": 1,
                "candidate_evaluations": 1,
                "candidate_example_evaluations": support_count},
            "search_event_payload": event_capture.evidence_payload(),
            "search_work": {"search_calls": 1,
                "candidate_programs_enumerated": 1,
                "candidate_evaluations": 1,
                "candidate_example_evaluations": support_count,
                "library_candidates_scanned": 0,
                "library_candidates_proposed": 0},
        })
    return packet


def _terminal_runner_packet(*, task, condition, policy_digest,
        strategy_policy=None, status="search_exhausted"):
    task_digest = boolean_procedure_task_digest(task=task)
    acquisition = release_boolean_procedure_acquisition_examples(task=task)
    support_count = len(acquisition["examples"])
    capture = CycleSearchEventCapture(task_digest=task_digest,
        acquisition_release_digest=acquisition["release_digest"],
        strategy_policy_digest=policy_digest,
        support_example_count=support_count)
    policy = strategy_policy or {"history_policy": "none",
        "history_source_ids": [], "selection_digest": None,
        "strategy_order": list(DEFAULT_STRATEGY_ORDER)}
    return {
        "schema_version": RUNNER_OUTPUT_SCHEMA,
        "action": "propose",
        "arm_condition": condition,
        "task_digest": task_digest,
        "strategy_policy_digest": policy_digest,
        "source_skill_id": None,
        "source_skill_digest": None,
        "library_inventory_digest": None,
        "state_digest": STATE_DIGEST,
        "status": status,
        "program_response": {"status": status,
            "task_digest": task_digest,
            "proposal_digest": "sha256:" + "d" * 64,
            "search_work": {"candidate_evaluations": 0,
                "candidate_example_evaluations": 0}},
        "search_work": {"search_calls": 1,
            "candidate_programs_enumerated": 0,
            "candidate_evaluations": 0,
            "candidate_example_evaluations": 0,
            "library_candidates_scanned": 0,
            "library_candidates_proposed": 0},
        "search_event_payload": capture.evidence_payload(),
        "history_policy": policy["history_policy"],
        "history_source_ids": policy["history_source_ids"],
        "selection_digest": policy["selection_digest"],
        "strategy_order": policy["strategy_order"],
        "search_call_work": {"candidate_programs_enumerated": 0,
            "candidate_evaluations": 0,
            "candidate_example_evaluations": 0}}


def test_qualification_packet_is_signed_and_withholds_heldout_results(
        signed_cohort):
    cohort, key, public = signed_cohort
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    task_digest = boolean_procedure_task_digest(task=task)
    binding = _policy_binding(cohort=cohort, task=task, condition=condition,
        key=key)
    runner_packet = _runner_packet(task=task, condition=condition,
        policy_digest=binding["policy"]["policy_digest"])

    packet = score_qualification_packet(cohort=cohort,
        generation_index=0, arm_condition=condition,
        task_digest=task_digest, runner_packet=runner_packet,
        strategy_policy=binding["policy"],
        strategy_policy_attestation=binding["attestation"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    assert packet["action"] == "qualification_feedback"
    assert packet["score"]["candidate_qualified"] is True
    assert packet["score"]["heldout_evaluated"] is False
    assert packet["score"]["heldout_answers_accessed"] is False
    assert "heldout_accuracy_denominator" not in packet["score"]
    assert verify_boolean_procedure_score_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, public_key=public,
        score=packet["score"], attestation=packet["attestation"])


def test_qualification_rejects_search_trace_cost_mismatch(signed_cohort):
    cohort, key, public = signed_cohort
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    task_digest = boolean_procedure_task_digest(task=task)
    binding = _policy_binding(cohort=cohort, task=task, condition=condition,
        key=key)
    runner_packet = _runner_packet(task=task, condition=condition,
        policy_digest=binding["policy"]["policy_digest"])
    runner_packet["search_call_work"]["candidate_example_evaluations"] += 1

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_runner_event_capture_mismatch"):
        score_qualification_packet(cohort=cohort, generation_index=0,
            arm_condition=condition, task_digest=task_digest,
            runner_packet=runner_packet,
            strategy_policy=binding["policy"],
            strategy_policy_attestation=binding["attestation"],
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, signer=key.sign)


def test_qualification_packet_rejects_wrong_task_or_arm(signed_cohort):
    cohort, key, public = signed_cohort
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    task_digest = boolean_procedure_task_digest(task=task)
    binding = _policy_binding(cohort=cohort, task=task, condition=condition,
        key=key)
    packet = _runner_packet(task=task, condition=condition,
        policy_digest=binding["policy"]["policy_digest"])

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_runner_packet_invalid"):
        score_qualification_packet(cohort=cohort, generation_index=0,
            arm_condition="library-no-history", task_digest=task_digest,
            runner_packet=packet, strategy_policy=binding["policy"],
            strategy_policy_attestation=binding["attestation"],
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, signer=key.sign)


def test_qualification_packet_rejects_runner_order_outside_signed_policy(
        signed_cohort):
    cohort, key, public = signed_cohort
    condition = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][condition][0]
    task_digest = boolean_procedure_task_digest(task=task)
    binding = _policy_binding(cohort=cohort, task=task, condition=condition,
        key=key)
    runner_packet = _runner_packet(task=task, condition=condition,
        policy_digest=binding["policy"]["policy_digest"])
    runner_packet["strategy_order"] = list(reversed(DEFAULT_STRATEGY_ORDER))

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_policy_binding_invalid"):
        score_qualification_packet(cohort=cohort, generation_index=0,
            arm_condition=condition, task_digest=task_digest,
            runner_packet=runner_packet,
            strategy_policy=binding["policy"],
            strategy_policy_attestation=binding["attestation"],
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, signer=key.sign)


def test_generation_close_scores_only_complete_qualified_matched_packets(
        signed_cohort):
    cohort, key, public = signed_cohort
    generation = cohort["generations"][0]
    packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packets[condition][task_digest] = _runner_packet(
                task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            policy_bindings[condition][task_digest] = binding

    result = close_generation_packet(cohort=cohort, generation_index=0,
        runner_packets=packets, policy_bindings=policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    assert result["close_receipt"][
        "all_candidates_qualified_before_heldout_scoring"] is True
    assert result["oracle_public_key_hex"] == public.hex()
    packet_semantic = {key: value for key, value in result.items()
        if key not in {"packet_digest", "oracle_public_key_hex"}}
    assert result["packet_digest"] == _digest(packet_semantic)
    assert result["close_receipt"]["heldout_scoring_complete"] is True
    assert len(result["final_score_packets"]) == 7
    assert all(len(rows) == 2
        for rows in result["final_score_packets"].values())
    outcome_rows = result["close_receipt"]["condition_strategy_outcomes"]
    assert set(outcome_rows) == set(cohort["conditions"])
    assert all(len(rows) == 2 for rows in outcome_rows.values())
    for condition, rows in outcome_rows.items():
        for row in rows:
            assert row["strategy_policy"]["arm_condition"] == condition
            assert row["strategy_policy"]["task_digest"] == row["task_digest"]
            assert row["search_work"] == packets[condition][
                row["task_digest"]]["search_work"]
            assert row["score"]["score_digest"] == result[
                "final_score_packets"][condition][row["task_digest"]][
                    "score"]["score_digest"]
    assert verify_generation_close_attestation(
        attestation=result["close_attestation"],
        close_receipt=result["close_receipt"],
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)
    for condition_packets in result["final_score_packets"].values():
        for final in condition_packets.values():
            assert verify_boolean_procedure_score_attestation(
                protocol_digest=PROTOCOL_DIGEST,
                scorer_software_digest=SCORER_DIGEST,
                signing_key_id=KEY_ID, public_key=public,
                score=final["score"], attestation=final["attestation"])


def test_generation_close_aborts_before_emitting_scores_if_one_task_fails(
        signed_cohort):
    cohort, key, _ = signed_cohort
    generation = cohort["generations"][0]
    packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for index, task in enumerate(generation["tasks_by_condition"][condition]):
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packet = _runner_packet(task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            if condition == "library-cumulative-history" and index == 0:
                packet["program_response"]["candidate_program"] = []
            packets[condition][task_digest] = packet
            policy_bindings[condition][task_digest] = binding

    with pytest.raises(ValueError,
            match="boolean_cycle_generation_qualification_incomplete"):
        close_generation_packet(cohort=cohort, generation_index=0,
            runner_packets=packets, policy_bindings=policy_bindings,
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw),
            signer=key.sign)


def test_generation_close_scores_resolved_search_abstention_as_zero(
        signed_cohort):
    cohort, key, public = signed_cohort
    packets = {}
    policy_bindings = {}
    abstained_digest = None
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for index, task in enumerate(cohort["generations"][0][
                "tasks_by_condition"][condition]):
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packet = _runner_packet(task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            if condition == "no-library-no-history" and index == 0:
                packet = _terminal_runner_packet(task=task,
                    condition=condition,
                    policy_digest=binding["policy"]["policy_digest"],
                    strategy_policy=binding["policy"])
                abstained_digest = task_digest
            packets[condition][task_digest] = packet
            policy_bindings[condition][task_digest] = binding

    result = close_generation_packet(cohort=cohort, generation_index=0,
        runner_packets=packets, policy_bindings=policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    receipt = result["close_receipt"]
    assert receipt["schema_version"] == cycle_packets.GENERATION_CLOSE_SCHEMA_V3
    assert receipt["all_candidates_qualified_before_heldout_scoring"] is False
    assert receipt[
        "all_acquisition_attempts_resolved_before_heldout_scoring"] is True
    score = result["final_score_packets"]["no-library-no-history"][
        abstained_digest]["score"]
    assert score["candidate_qualified"] is False
    assert score["candidate_program_digest"] is None
    assert score["heldout_accuracy_numerator"] == 0
    assert score["heldout_accuracy_denominator"] > 0
    assert verify_generation_close_attestation(
        attestation=result["close_attestation"], close_receipt=receipt,
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)


def test_generation_close_attestation_rejects_out_of_range_score_even_if_redigested(
        signed_cohort):
    cohort, key, public = signed_cohort
    generation = cohort["generations"][0]
    packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packets[condition][task_digest] = _runner_packet(
                task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            policy_bindings[condition][task_digest] = binding
    result = close_generation_packet(cohort=cohort, generation_index=0,
        runner_packets=packets, policy_bindings=policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    receipt = result["close_receipt"]
    receipt["condition_scores"]["library-cumulative-history"][0][
        "heldout_accuracy_numerator"] = 99
    receipt["close_digest"] = _digest({
        name: value for name, value in receipt.items()
        if name != "close_digest"})

    assert not verify_generation_close_attestation(
        attestation=result["close_attestation"], close_receipt=receipt,
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)


def test_generation_close_attestation_rejects_changed_strategy_work_even_if_redigested(
        signed_cohort):
    import copy

    cohort, key, public = signed_cohort
    generation = cohort["generations"][0]
    packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packets[condition][task_digest] = _runner_packet(
                task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            policy_bindings[condition][task_digest] = binding
    result = close_generation_packet(cohort=cohort, generation_index=0,
        runner_packets=packets, policy_bindings=policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    receipt = copy.deepcopy(result["close_receipt"])
    receipt["condition_strategy_outcomes"]["no-library-no-history"][0][
        "search_work"]["candidate_example_evaluations"] += 1
    receipt["close_digest"] = _digest({key: value
        for key, value in receipt.items() if key != "close_digest"})
    assert not verify_generation_close_attestation(
        attestation=result["close_attestation"], close_receipt=receipt,
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)


def test_generation_close_attestation_keeps_legacy_v1_receipts_verifiable(
        signed_cohort):
    import tools.score_boolean_procedure_cycle_packets as packets

    cohort, key, public = signed_cohort
    generation = cohort["generations"][0]
    runner_packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        runner_packets[condition] = {}
        policy_bindings[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            runner_packets[condition][task_digest] = _runner_packet(
                task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            policy_bindings[condition][task_digest] = binding
    result = close_generation_packet(cohort=cohort, generation_index=0,
        runner_packets=runner_packets, policy_bindings=policy_bindings,
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)
    receipt = {key: value for key, value in result["close_receipt"].items()
        if key not in {"condition_strategy_outcomes",
            "all_acquisition_attempts_resolved_before_heldout_scoring"}}
    receipt["schema_version"] = packets.GENERATION_CLOSE_SCHEMA_V1
    receipt["close_digest"] = _digest({key: value
        for key, value in receipt.items() if key != "close_digest"})
    attestation = packets._close_attestation(close_receipt=receipt,
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        signer=key.sign)

    assert verify_generation_close_attestation(
        attestation=attestation, close_receipt=receipt,
        cohort_digest=result["cohort_digest"],
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)


def test_generation_close_rejects_missing_matched_arm_response(signed_cohort):
    cohort, key, _ = signed_cohort
    generation = cohort["generations"][0]
    packets = {}
    policy_bindings = {}
    for condition in cohort["conditions"]:
        packets[condition] = {}
        policy_bindings[condition] = {}
        for task in generation["tasks_by_condition"][condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            binding = _policy_binding(cohort=cohort, task=task,
                condition=condition, key=key)
            packets[condition][task_digest] = _runner_packet(
                task=task, condition=condition,
                policy_digest=binding["policy"]["policy_digest"],
                action="retained_candidate")
            policy_bindings[condition][task_digest] = binding
    packets.pop("ordinary-exposure")

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_generation_incomplete"):
        close_generation_packet(cohort=cohort, generation_index=0,
            runner_packets=packets, policy_bindings=policy_bindings,
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw),
            signer=key.sign)


def test_oracle_scores_treatment_response_under_its_bound_frozen_task():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "7" * 64)
    arm = "no-library-no-history"
    task = cohort["generations"][0]["tasks_by_condition"][arm][0]
    task_digest = boolean_procedure_task_digest(task=task)
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "8" * 64
    scorer_digest = "sha256:" + "9" * 64
    key_id = "cycle-oracle-treatment-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="primitive", task_digest=task_digest,
        protocol_digest=protocol_digest,
        source_archive_digest="sha256:" + "a" * 64,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=private_key.sign)
    search = propose_next_cycle_candidate(acquisition_release=release,
        max_candidate_evaluations=500)
    response = as_program_response(search_result=search)
    runner_packet = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_treatment_output:v1",
        "action": "propose", "treatment_id": "primitive",
        "task_digest": task_digest, "state_digest": "sha256:" + "b" * 64,
        "status": "qualification_pending", "search_status": search["status"],
        "program_response": response,
        "proposal_digest": search["search_digest"],
        "candidate_program_digest": search["candidate_program_digest"],
        "candidate_evaluations": search["candidate_evaluations"],
        "candidate_example_evaluations": search[
            "candidate_example_evaluations"], "authority": False,
    }
    packet = cycle_packets.score_treatment_qualification_packet(
        cohort=cohort, generation_index=0, arm_condition=arm,
        task_digest=task_digest, treatment_binding=binding,
        treatment_binding_attestation=binding_attestation,
        runner_packet=runner_packet, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign)
    assert packet["action"] == "treatment_qualification_feedback"
    assert packet["treatment_binding_digest"] == binding["binding_digest"]
    assert packet["score"]["heldout_evaluated"] is False
    assert packet["score"]["heldout_answers_accessed"] is False
    assert packet["answer_values_revealed"] is False

    budget_packet = {**runner_packet,
        "search_status": "search_budget_exceeded",
        "program_response": {
            "schema_version":
                "sentientos.boolean_procedure_cycle_program_response:v1",
            "task_digest": task_digest, "status": "abstained",
            "candidate_program": None},
        "proposal_digest": "sha256:" + "c" * 64,
        "candidate_program_digest": None}
    budget_score = cycle_packets.score_treatment_qualification_packet(
        cohort=cohort, generation_index=0, arm_condition=arm,
        task_digest=task_digest, treatment_binding=binding,
        treatment_binding_attestation=binding_attestation,
        runner_packet=budget_packet, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign)
    assert budget_score["score"]["candidate_qualified"] is False
    assert budget_score["score"]["heldout_evaluated"] is False

    altered_packet = {**runner_packet, "candidate_program_digest":
        "sha256:" + "c" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_treatment_candidate_digest_invalid"):
        cycle_packets.score_treatment_qualification_packet(
            cohort=cohort, generation_index=0, arm_condition=arm,
            task_digest=task_digest, treatment_binding=binding,
            treatment_binding_attestation=binding_attestation,
            runner_packet=altered_packet, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            public_key=public_key, signer=private_key.sign)


def test_treatment_generation_close_scores_only_after_complete_qualification(
        monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "7" * 64)
    protocol_digest = "sha256:" + "8" * 64
    scorer_digest = "sha256:" + "9" * 64
    key_id = "cycle-oracle-treatment-close-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    runner_packets = {}
    treatment_bindings = {}
    treatment_attestations = {}
    for treatment_id, arm in (
            ("primitive", "no-library-no-history"),
            ("retained_procedure", "library-no-history"),
            ("stitch_abstraction", "ordinary-exposure")):
        runner_packets[treatment_id] = {}
        treatment_bindings[treatment_id] = {}
        treatment_attestations[treatment_id] = {}
        for task in cohort["generations"][0]["tasks_by_condition"][arm]:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            search = propose_next_cycle_candidate(acquisition_release=release,
                max_candidate_evaluations=500)
            response = as_program_response(search_result=search)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "a" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                authorized_material_digest=(_digest({"treatment_id":
                    treatment_id}) if treatment_id != "primitive" else None),
                max_candidate_evaluations=500)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            packet = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "b" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"], "authority": False,
            }
            runner_packets[treatment_id][task_digest] = packet
            treatment_bindings[treatment_id][task_digest] = binding
            treatment_attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=treatment_bindings,
        treatment_binding_attestations=treatment_attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign)
    assert close["action"] == "treatment_generation_close"
    assert close["close_receipt"]["heldout_scoring_complete"] is True
    assert cycle_packets.verify_treatment_generation_close_attestation(
        attestation=close["close_attestation"],
        close_receipt=close["close_receipt"],
        cohort_digest=_digest(cohort), protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key)

    close_semantic = {key: value for key, value in close.items()
        if key not in {"packet_digest", "oracle_public_key_hex"}}
    assert close["packet_digest"] == _digest(close_semantic)
    assert set(close["final_score_packets"]) == {
        "primitive", "retained_procedure", "stitch_abstraction"}
    for treatment_scores in close["final_score_packets"].values():
        for scores in treatment_scores.values():
            score = scores["heldout_score"]
            assert score["heldout_accuracy_denominator"] > 0
            assert score["answer_values_revealed"] is False

    runner_lookup = {}
    treatment_results = {}
    for treatment_id, packets in runner_packets.items():
        treatment_results[treatment_id] = {}
        for task_digest, packet in packets.items():
            response_name = (treatment_id + "-" + task_digest[-8:]
                + ".response.json")
            runner_lookup[(treatment_id, response_name)] = packet
            treatment_results[treatment_id][task_digest] = {
                "response_name": response_name,
                "treatment_binding": treatment_bindings[
                    treatment_id][task_digest],
                "treatment_binding_attestation": treatment_attestations[
                    treatment_id][task_digest],
            }
    monkeypatch.setattr(cycle_packets, "_read_treatment_runner_response",
        lambda *, treatment_id, response_name: runner_lookup[
            (treatment_id, response_name)])
    seed_cohort = {}
    request = {
        "schema_version": cycle_packets.REQUEST_SCHEMA,
        "action": "treatment_generation_close",
        "cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed_cohort),
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_digest,
        "signing_key_id": key_id,
        "generation_index": 0,
        "treatment_results": treatment_results,
    }
    oracle_close = _process_request(request=request, cohort=cohort,
        seed_cohort=seed_cohort, key=private_key, public_key=public_key,
        key_id=key_id)
    assert oracle_close["action"] == "treatment_generation_close"

    broken_packets = {key: dict(value) for key, value in runner_packets.items()}
    broken_packets["stitch_abstraction"] = {}
    original_score = cycle_packets.score_boolean_procedure_cycle_program
    def unexpected_heldout_score(**kwargs):
        pytest.fail("held-out scorer ran before the qualification barrier")
    cycle_packets.score_boolean_procedure_cycle_program = unexpected_heldout_score
    try:
        with pytest.raises(CycleOraclePacketError,
                match="cycle_oracle_treatment_generation_incomplete"):
            cycle_packets.close_treatment_generation_packet(
                cohort=cohort, generation_index=0,
                runner_packets=broken_packets,
                treatment_bindings=treatment_bindings,
                treatment_binding_attestations=treatment_attestations,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_digest, signing_key_id=key_id,
                public_key=public_key, signer=private_key.sign)
    finally:
        cycle_packets.score_boolean_procedure_cycle_program = original_score


def test_v2_treatment_generation_close_scores_static_and_cumulative_arms(
        monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "4" * 64)
    protocol_digest = "sha256:" + "5" * 64
    scorer_digest = "sha256:" + "6" * 64
    key_id = "cycle-oracle-treatment-v2-close-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    arm_conditions = {
        "primitive": "no-library-no-history",
        "retained_static": "library-no-history",
        "retained_cumulative": "ordinary-exposure",
    }
    runner_packets = {}
    bindings = {}
    attestations = {}
    for treatment_id, arm in arm_conditions.items():
        runner_packets[treatment_id] = {}
        bindings[treatment_id] = {}
        attestations[treatment_id] = {}
        for task in cohort["generations"][0]["tasks_by_condition"][arm]:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            search = propose_next_cycle_candidate(
                acquisition_release=release, max_candidate_evaluations=500)
            response = as_program_response(search_result=search)
            material_digest = (_digest({"treatment_id": treatment_id})
                if treatment_id != "primitive" else None)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "a" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                authorized_material_digest=material_digest,
                max_candidate_evaluations=500,
                schema_version=TREATMENT_BINDING_SCHEMA_V2)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            runner_packets[treatment_id][task_digest] = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "b" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"],
                "authority": False,
            }
            bindings[treatment_id][task_digest] = binding
            attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=bindings,
        treatment_binding_attestations=attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign,
        treatment_version="v2")
    assert close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V2)
    assert close["close_receipt"]["treatment_ids"] == [
        "primitive", "retained_static", "retained_cumulative"]
    assert set(close["final_score_packets"]) == set(arm_conditions)
    assert cycle_packets.verify_treatment_generation_close_attestation(
        attestation=close["close_attestation"],
        close_receipt=close["close_receipt"],
        cohort_digest=_digest(cohort), protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key)

    runner_lookup = {}
    treatment_results = {}
    for treatment_id, packets in runner_packets.items():
        treatment_results[treatment_id] = {}
        for task_digest, packet in packets.items():
            response_name = f"{treatment_id}-{task_digest[-8:]}.response.json"
            runner_lookup[(treatment_id, response_name)] = packet
            treatment_results[treatment_id][task_digest] = {
                "response_name": response_name,
                "treatment_binding": bindings[treatment_id][task_digest],
                "treatment_binding_attestation":
                    attestations[treatment_id][task_digest]}
    monkeypatch.setattr(cycle_packets, "_read_treatment_runner_response",
        lambda *, treatment_id, response_name: runner_lookup[
            (treatment_id, response_name)])
    oracle_close = cycle_packets._process_request(
        request={"schema_version": cycle_packets.REQUEST_SCHEMA,
            "action": "procedure_history_generation_close_v2",
            "cohort_digest": _digest(cohort),
            "seed_cohort_digest": _digest({}),
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_digest,
            "signing_key_id": key_id, "generation_index": 0,
            "treatment_results": treatment_results},
        cohort=cohort, seed_cohort={}, key=private_key,
        public_key=public_key, key_id=key_id)
    assert oracle_close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V2)


def test_v3_failure_conflict_close_scores_matched_primitive_and_pruned_arms(
        monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "7" * 64)
    protocol_digest = "sha256:" + "8" * 64
    scorer_digest = "sha256:" + "9" * 64
    key_id = "cycle-oracle-failure-conflict-v3-close-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    arm_conditions = {
        "primitive": "no-library-no-history",
        "failure_conflict": "no-library-no-history",
    }
    runner_packets = {}
    bindings = {}
    attestations = {}
    for treatment_id in arm_conditions:
        runner_packets[treatment_id] = {}
        bindings[treatment_id] = {}
        attestations[treatment_id] = {}
        for task in cohort["generations"][0]["tasks_by_condition"][
                arm_conditions[treatment_id]]:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            search = propose_next_cycle_candidate(
                acquisition_release=release, max_candidate_evaluations=500,
                enable_failure_conflict_pruning=(
                    treatment_id == "failure_conflict"))
            response = as_program_response(search_result=search)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "a" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                max_candidate_evaluations=500,
                schema_version=TREATMENT_BINDING_SCHEMA_V3)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            packet = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "b" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"],
                "authority": False}
            if treatment_id == "failure_conflict":
                packet["failure_conflict_work"] = {
                    "enabled": True,
                    "explanations_derived": search.get(
                        "failure_conflict_explanations_derived", 0),
                    "applicability_checks": search.get(
                        "failure_conflict_applicability_checks", 0),
                    "candidate_programs_pruned": search.get(
                        "failure_conflict_candidate_programs_pruned", 0),
                    "partial_operator_applications": search.get(
                        "failure_conflict_partial_operator_applications", 0),
                    "partial_operator_application_budget": search.get(
                        "failure_conflict_partial_operator_application_budget", 0),
                    "noop_cache_entries": search.get(
                        "failure_conflict_noop_cache_entries", 0),
                    "noop_cache_hits": search.get(
                        "failure_conflict_noop_cache_hits", 0),
                    "noop_cache_misses": search.get(
                        "failure_conflict_noop_cache_misses", 0),
                    "noop_cache_capacity_bypasses": search.get(
                        "failure_conflict_noop_cache_capacity_bypasses", 0),
                    "noop_cache_capacity": search.get(
                        "failure_conflict_noop_cache_capacity", 0),
                    "budget_exhausted": search.get(
                        "failure_conflict_budget_exhausted", False)}
            runner_packets[treatment_id][task_digest] = packet
            bindings[treatment_id][task_digest] = binding
            attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=bindings,
        treatment_binding_attestations=attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign,
        treatment_version="v3")
    assert close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V3)
    assert close["close_receipt"]["treatment_ids"] == [
        "primitive", "failure_conflict"]

    runner_lookup = {}
    treatment_results = {}
    for treatment_id, packets in runner_packets.items():
        treatment_results[treatment_id] = {}
        for task_digest, packet in packets.items():
            response_name = f"{treatment_id}-{task_digest[-8:]}.response.json"
            runner_lookup[(treatment_id, response_name)] = packet
            treatment_results[treatment_id][task_digest] = {
                "response_name": response_name,
                "treatment_binding": bindings[treatment_id][task_digest],
                "treatment_binding_attestation":
                    attestations[treatment_id][task_digest]}
    monkeypatch.setattr(cycle_packets, "_read_treatment_runner_response",
        lambda *, treatment_id, response_name: runner_lookup[
            (treatment_id, response_name)])
    oracle_close = cycle_packets._process_request(
        request={"schema_version": cycle_packets.REQUEST_SCHEMA,
            "action": "failure_conflict_generation_close_v3",
            "cohort_digest": _digest(cohort),
            "seed_cohort_digest": _digest({}),
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_digest,
            "signing_key_id": key_id, "generation_index": 0,
            "treatment_results": treatment_results},
        cohort=cohort, seed_cohort={}, key=private_key,
        public_key=public_key, key_id=key_id)
    assert oracle_close["close_receipt"]["treatment_ids"] == [
        "primitive", "failure_conflict"]


def test_v6_cache_ablation_generation_close_scores_all_three_arms(monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "7" * 64,
        target_tasks_per_generation=2,
        target_depths_by_generation=[1, 1, 1])
    protocol_digest = "sha256:" + "8" * 64
    scorer_digest = "sha256:" + "9" * 64
    key_id = "cycle-oracle-cache-ablation-v6-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    arm_conditions = {
        "primitive": "no-library-no-history",
        "failure_conflict_cached": "no-library-no-history",
        "failure_conflict_uncached": "no-library-no-history",
    }
    runner_packets, bindings, attestations = {}, {}, {}
    for treatment_id in arm_conditions:
        runner_packets[treatment_id] = {}
        bindings[treatment_id] = {}
        attestations[treatment_id] = {}
        for task in cohort["generations"][0]["tasks_by_condition"][
                arm_conditions[treatment_id]]:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            conflict = treatment_id != "primitive"
            cache_enabled = treatment_id == "failure_conflict_cached"
            search = propose_next_cycle_candidate(
                acquisition_release=release, max_candidate_evaluations=500,
                enable_failure_conflict_pruning=conflict,
                enable_failure_conflict_noop_cache=cache_enabled)
            response = as_program_response(search_result=search)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "a" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                max_candidate_evaluations=500,
                schema_version=TREATMENT_BINDING_SCHEMA_V6)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            packet = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "b" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"],
                "authority": False}
            if conflict:
                packet["failure_conflict_work"] = {
                    "enabled": True,
                    "explanations_derived": search.get(
                        "failure_conflict_explanations_derived", 0),
                    "applicability_checks": search.get(
                        "failure_conflict_applicability_checks", 0),
                    "candidate_programs_pruned": search.get(
                        "failure_conflict_candidate_programs_pruned", 0),
                    "partial_operator_applications": search.get(
                        "failure_conflict_partial_operator_applications", 0),
                    "partial_operator_application_budget": search.get(
                        "failure_conflict_partial_operator_application_budget", 0),
                    "noop_cache_entries": search.get(
                        "failure_conflict_noop_cache_entries", 0),
                    "noop_cache_hits": search.get(
                        "failure_conflict_noop_cache_hits", 0),
                    "noop_cache_misses": search.get(
                        "failure_conflict_noop_cache_misses", 0),
                    "noop_cache_capacity_bypasses": search.get(
                        "failure_conflict_noop_cache_capacity_bypasses", 0),
                    "noop_cache_capacity": search.get(
                        "failure_conflict_noop_cache_capacity", 0),
                    "budget_exhausted": search.get(
                        "failure_conflict_budget_exhausted", False),
                    "noop_cache_enabled": cache_enabled}
            runner_packets[treatment_id][task_digest] = packet
            bindings[treatment_id][task_digest] = binding
            attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=bindings,
        treatment_binding_attestations=attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign,
        treatment_version="v6")
    assert close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V6)
    assert close["close_receipt"]["treatment_ids"] == [
        "primitive", "failure_conflict_cached", "failure_conflict_uncached"]

    runner_lookup, treatment_results = {}, {}
    for treatment_id, packets in runner_packets.items():
        treatment_results[treatment_id] = {}
        for task_digest, packet in packets.items():
            response_name = f"{treatment_id}-{task_digest[-8:]}.response.json"
            runner_lookup[(treatment_id, response_name)] = packet
            treatment_results[treatment_id][task_digest] = {
                "response_name": response_name,
                "treatment_binding": bindings[treatment_id][task_digest],
                "treatment_binding_attestation":
                    attestations[treatment_id][task_digest]}
    monkeypatch.setattr(cycle_packets, "_read_treatment_runner_response",
        lambda *, treatment_id, response_name: runner_lookup[
            (treatment_id, response_name)])
    oracle_close = cycle_packets._process_request(
        request={"schema_version": cycle_packets.REQUEST_SCHEMA,
            "action": "failure_conflict_cache_ablation_generation_close_v6",
            "cohort_digest": _digest(cohort),
            "seed_cohort_digest": _digest({}),
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_digest,
            "signing_key_id": key_id, "generation_index": 0,
            "treatment_results": treatment_results},
        cohort=cohort, seed_cohort={}, key=private_key,
        public_key=public_key, key_id=key_id)
    assert oracle_close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V6)
    assert cycle_packets.verify_treatment_generation_close_attestation(
        attestation=oracle_close["close_attestation"],
        close_receipt=oracle_close["close_receipt"],
        cohort_digest=_digest(cohort), protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key)


def test_v4_fail_fast_treatment_reaches_independent_qualification_scorer():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        "no-library-no-history"][0]
    task_digest = boolean_procedure_task_digest(task=task)
    release = release_boolean_procedure_acquisition_examples(task=task)
    search = propose_next_cycle_candidate(acquisition_release=release,
        enable_fail_fast_support_evaluation=True, max_candidate_evaluations=500)
    response = as_program_response(search_result=search)
    protocol_digest = "sha256:" + "b" * 64
    scorer_digest = "sha256:" + "c" * 64
    key_id = "cycle-oracle-fail-fast-v4-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="fail_fast", task_digest=task_digest,
        protocol_digest=protocol_digest,
        source_archive_digest="sha256:" + "d" * 64,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500,
        schema_version=TREATMENT_BINDING_SCHEMA_V4)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=private_key.sign)
    packet = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_treatment_output:v1",
        "action": "propose", "treatment_id": "fail_fast",
        "task_digest": task_digest,
        "state_digest": "sha256:" + "e" * 64,
        "status": "qualification_pending",
        "search_status": search["status"],
        "program_response": response,
        "proposal_digest": search["search_digest"],
        "candidate_program_digest": search["candidate_program_digest"],
        "candidate_evaluations": search["candidate_evaluations"],
        "candidate_example_evaluations": search[
            "candidate_example_evaluations"],
        "authority": False}

    feedback = cycle_packets.score_treatment_qualification_packet(
        cohort=cohort, generation_index=0,
        arm_condition="no-library-no-history", task_digest=task_digest,
        treatment_binding=binding,
        treatment_binding_attestation=binding_attestation,
        runner_packet=packet, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign)

    assert feedback["treatment_id"] == "fail_fast"
    assert feedback["score"]["heldout_evaluated"] is False
    assert feedback["score"]["candidate_qualified"] in {True, False}


def test_v5_shared_prefix_treatment_reaches_independent_qualification_scorer():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        "no-library-no-history"][0]
    task_digest = boolean_procedure_task_digest(task=task)
    release = release_boolean_procedure_acquisition_examples(task=task)
    search = propose_next_cycle_candidate(acquisition_release=release,
        enable_fail_fast_support_evaluation=True,
        enable_shared_prefix_execution=True, max_candidate_evaluations=500)
    response = as_program_response(search_result=search)
    protocol_digest = "sha256:" + "b" * 64
    scorer_digest = "sha256:" + "c" * 64
    key_id = "cycle-oracle-shared-prefix-v5-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="shared_prefix", task_digest=task_digest,
        protocol_digest=protocol_digest,
        source_archive_digest="sha256:" + "d" * 64,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500,
        schema_version=TREATMENT_BINDING_SCHEMA_V5)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=private_key.sign)
    prefix = search
    packet = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_treatment_output:v1",
        "action": "propose", "treatment_id": "shared_prefix",
        "task_digest": task_digest,
        "state_digest": "sha256:" + "e" * 64,
        "status": "qualification_pending",
        "search_status": search["status"],
        "program_response": response,
        "proposal_digest": search["search_digest"],
        "candidate_program_digest": search["candidate_program_digest"],
        "candidate_evaluations": search["candidate_evaluations"],
        "candidate_example_evaluations": search[
            "candidate_example_evaluations"],
        "shared_prefix_work": {
            "enabled": True,
            "cache_capacity": prefix["prefix_cache_capacity"],
            "cache_entries": prefix["prefix_cache_entries"],
            "cache_hits": prefix["prefix_cache_hits"],
            "cache_misses": prefix["prefix_cache_misses"],
            "capacity_bypasses": prefix[
                "prefix_cache_capacity_bypasses"],
            "operator_applications": prefix[
                "prefix_operator_applications"],
            "operator_applications_avoided": prefix[
                "prefix_operator_applications_avoided"],
            "operator_applications_without_cache": prefix[
                "prefix_operator_applications_without_cache"]},
        "authority": False}

    feedback = cycle_packets.score_treatment_qualification_packet(
        cohort=cohort, generation_index=0,
        arm_condition="no-library-no-history", task_digest=task_digest,
        treatment_binding=binding,
        treatment_binding_attestation=binding_attestation,
        runner_packet=packet, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign)

    assert feedback["treatment_id"] == "shared_prefix"
    assert feedback["score"]["heldout_evaluated"] is False
    assert feedback["score"]["candidate_qualified"] in {True, False}


def test_v4_generation_close_scores_matched_full_and_fail_fast_arms():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "f" * 64)
    protocol_digest = "sha256:" + "1" * 64
    scorer_digest = "sha256:" + "2" * 64
    key_id = "cycle-oracle-fail-fast-v4-close-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    treatment_ids = ("primitive", "fail_fast")
    runner_packets = {treatment_id: {} for treatment_id in treatment_ids}
    bindings = {treatment_id: {} for treatment_id in treatment_ids}
    attestations = {treatment_id: {} for treatment_id in treatment_ids}
    tasks = cohort["generations"][0]["tasks_by_condition"][
        "no-library-no-history"]
    for treatment_id in treatment_ids:
        for task in tasks:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            search = propose_next_cycle_candidate(
                acquisition_release=release, max_candidate_evaluations=500,
                enable_fail_fast_support_evaluation=(
                    treatment_id == "fail_fast"))
            response = as_program_response(search_result=search)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "3" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                max_candidate_evaluations=500,
                schema_version=TREATMENT_BINDING_SCHEMA_V4)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            runner_packets[treatment_id][task_digest] = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "4" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"],
                "authority": False}
            bindings[treatment_id][task_digest] = binding
            attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=bindings,
        treatment_binding_attestations=attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign,
        treatment_version="v4")

    assert close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V4)
    assert close["close_receipt"]["treatment_ids"] == list(treatment_ids)
    assert set(close["final_score_packets"]) == set(treatment_ids)


def test_v5_generation_close_scores_all_three_search_arms():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "5" * 64)
    protocol_digest = "sha256:" + "6" * 64
    scorer_digest = "sha256:" + "7" * 64
    key_id = "cycle-oracle-shared-prefix-v5-close-test"
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    treatment_ids = ("primitive", "fail_fast", "shared_prefix")
    runner_packets = {treatment_id: {} for treatment_id in treatment_ids}
    bindings = {treatment_id: {} for treatment_id in treatment_ids}
    attestations = {treatment_id: {} for treatment_id in treatment_ids}
    tasks = cohort["generations"][0]["tasks_by_condition"][
        "no-library-no-history"]
    for treatment_id in treatment_ids:
        for task in tasks:
            task_digest = boolean_procedure_task_digest(task=task)
            release = release_boolean_procedure_acquisition_examples(task=task)
            use_prefix = treatment_id == "shared_prefix"
            search = propose_next_cycle_candidate(
                acquisition_release=release, max_candidate_evaluations=500,
                enable_fail_fast_support_evaluation=(treatment_id != "primitive"),
                enable_shared_prefix_execution=use_prefix)
            response = as_program_response(search_result=search)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=protocol_digest,
                source_archive_digest="sha256:" + "8" * 64,
                search_implementation_digest=(
                    current_treatment_search_implementation_digest()),
                max_candidate_evaluations=500,
                schema_version=TREATMENT_BINDING_SCHEMA_V5)
            attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=private_key.sign)
            runner_packet = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": "sha256:" + "9" * 64,
                "status": "qualification_pending",
                "search_status": search["status"],
                "program_response": response,
                "proposal_digest": search["search_digest"],
                "candidate_program_digest": search[
                    "candidate_program_digest"],
                "candidate_evaluations": search["candidate_evaluations"],
                "candidate_example_evaluations": search[
                    "candidate_example_evaluations"],
                "authority": False}
            if use_prefix:
                runner_packet["shared_prefix_work"] = {
                    "enabled": True,
                    "cache_capacity": search["prefix_cache_capacity"],
                    "cache_entries": search["prefix_cache_entries"],
                    "cache_hits": search["prefix_cache_hits"],
                    "cache_misses": search["prefix_cache_misses"],
                    "capacity_bypasses": search[
                        "prefix_cache_capacity_bypasses"],
                    "operator_applications": search[
                        "prefix_operator_applications"],
                    "operator_applications_avoided": search[
                        "prefix_operator_applications_avoided"],
                    "operator_applications_without_cache": search[
                        "prefix_operator_applications_without_cache"]}
            runner_packets[treatment_id][task_digest] = runner_packet
            bindings[treatment_id][task_digest] = binding
            attestations[treatment_id][task_digest] = attestation

    close = cycle_packets.close_treatment_generation_packet(
        cohort=cohort, generation_index=0, runner_packets=runner_packets,
        treatment_bindings=bindings,
        treatment_binding_attestations=attestations,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public_key, signer=private_key.sign,
        treatment_version="v5")

    assert close["close_receipt"]["schema_version"] == (
        cycle_packets.TREATMENT_GENERATION_CLOSE_SCHEMA_V5)
    assert close["close_receipt"]["treatment_ids"] == list(treatment_ids)
    assert set(close["final_score_packets"]) == set(treatment_ids)
