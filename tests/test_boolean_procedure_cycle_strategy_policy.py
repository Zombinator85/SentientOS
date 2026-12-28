from __future__ import annotations

import hashlib
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools.run_boolean_procedure_cycle_acquisition import (
    CycleAcquisitionRunnerError,
    _validate_library_inventory_policy,
    _validate_proposal_policy,
)
from tools.boolean_procedure_cycle_strategy_policy import (
    CycleStrategyPolicyError,
    build_cycle_strategy_policy,
    build_cycle_strategy_seed_policy,
    create_cycle_strategy_policy_attestation,
    verify_cycle_strategy_policy,
    verify_cycle_strategy_policy_attestation,
)
from tools.search_boolean_procedure_cycle_candidates import DEFAULT_STRATEGY_ORDER

pytestmark = pytest.mark.no_legacy_skip


ARCHIVE_DIGEST = "sha256:" + "a" * 64
TASK_DIGEST = "sha256:" + "b" * 64
PROFILE_DIGEST = "sha256:" + "c" * 64
PROTOCOL_DIGEST = "sha256:" + "d" * 64
SCORER_DIGEST = "sha256:" + "e" * 64
KEY_ID = "cycle-oracle-key"
REVISIONS = {item: "sha256:" + format(index + 1, "064x")
    for index, item in enumerate(DEFAULT_STRATEGY_ORDER)}
SEED_DESIGN_DIGEST = "sha256:" + "9" * 64


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _reseal(policy):
    semantic = {key: value for key, value in policy.items()
        if key != "policy_digest"}
    return {**semantic, "policy_digest": _digest(semantic)}


def _selection(*, selected=DEFAULT_STRATEGY_ORDER[1]):
    semantic = {
        "schema_version": "sentientos.acquisition_strategy_history_selection:v4",
        "task_profile_digest": PROFILE_DIGEST,
        "procedure_archive_digest": ARCHIVE_DIGEST,
        "history_inventory_digest": "sha256:" + "f" * 64,
        "selected_strategy_id": selected,
        "strategy_revision_digests": {
            item: "sha256:" + format(index + 1, "064x")
            for index, item in enumerate(DEFAULT_STRATEGY_ORDER)},
        "outcome_evidence_reverified": True,
        "history_inventory_reverified": True,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "selection_digest": _digest(semantic)}


def test_history_policy_uses_selected_strategy_first_and_exact_closed_prefix():
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-cumulative-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=2,
        history_source_ids=("seed", "generation-0", "generation-1"),
        history_closure_digests=("sha256:" + "1" * 64,
            "sha256:" + "2" * 64, "sha256:" + "3" * 64),
        strategy_revision_digests=REVISIONS, selection_record=_selection(),
        procedure_archive_digest=ARCHIVE_DIGEST)

    assert policy["history_policy"] == "cumulative_closed_generations"
    assert policy["history_source_ids"] == [
        "seed", "generation-0", "generation-1"]
    assert policy["selected_strategy_id"] == DEFAULT_STRATEGY_ORDER[1]
    assert policy["strategy_order"] == [
        DEFAULT_STRATEGY_ORDER[1], DEFAULT_STRATEGY_ORDER[0],
        DEFAULT_STRATEGY_ORDER[2]]
    assert verify_cycle_strategy_policy(policy=policy) == policy


def test_static_history_cannot_include_new_closed_generations():
    with pytest.raises(CycleStrategyPolicyError,
            match="cycle_strategy_history_prefix_invalid"):
        build_cycle_strategy_policy(
            arm_condition="no-library-static-history", task_digest=TASK_DIGEST,
            task_profile_digest=PROFILE_DIGEST, generation_index=2,
            history_source_ids=("seed", "generation-0"),
            history_closure_digests=("sha256:" + "1" * 64,
                "sha256:" + "2" * 64),
            strategy_revision_digests=REVISIONS, selection_record=_selection(),
            procedure_archive_digest=ARCHIVE_DIGEST)


def test_cumulative_history_requires_complete_prior_generation_prefix():
    with pytest.raises(CycleStrategyPolicyError,
            match="cycle_strategy_history_prefix_invalid"):
        build_cycle_strategy_policy(
            arm_condition="no-library-cumulative-history", task_digest=TASK_DIGEST,
            task_profile_digest=PROFILE_DIGEST, generation_index=2,
            history_source_ids=("seed", "generation-1"),
            history_closure_digests=("sha256:" + "1" * 64,
                "sha256:" + "2" * 64),
            strategy_revision_digests=REVISIONS, selection_record=_selection(),
            procedure_archive_digest=ARCHIVE_DIGEST)


def test_no_history_policy_rejects_selection_and_sources():
    with pytest.raises(CycleStrategyPolicyError,
            match="cycle_strategy_unexpected_history"):
        build_cycle_strategy_policy(
            arm_condition="no-library-no-history", task_digest=TASK_DIGEST,
            task_profile_digest=PROFILE_DIGEST, generation_index=1,
            history_source_ids=(), history_closure_digests=(),
            strategy_revision_digests=REVISIONS,
            selection_record=_selection(),
            procedure_archive_digest=ARCHIVE_DIGEST)


def test_seed_policy_is_answer_free_and_binds_fixed_priority():
    policy = build_cycle_strategy_seed_policy(
        task_digest=TASK_DIGEST, task_profile_digest=PROFILE_DIGEST,
        generation_index=0, seed_design_digest=SEED_DESIGN_DIGEST,
        seed_task_index=7, strategy_priority_id=DEFAULT_STRATEGY_ORDER[1],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)

    assert policy["history_policy"] == "seed_bootstrap"
    assert policy["history_source_ids"] == []
    assert policy["history_closure_digests"] == []
    assert policy["selected_strategy_id"] == DEFAULT_STRATEGY_ORDER[1]
    assert policy["strategy_order"][0] == DEFAULT_STRATEGY_ORDER[1]
    assert policy["answer_values_recorded"] is False
    assert policy["heldout_answers_accessed"] is False
    assert verify_cycle_strategy_policy(policy=policy) == policy


@pytest.mark.parametrize("change", [
    {"seed_task_index": 18},
    {"library_available": True},
    {"selected_strategy_id": DEFAULT_STRATEGY_ORDER[0]},
    {"history_source_ids": ["generation-0"]},
    {"heldout_answers_accessed": True},
])
def test_seed_policy_rejects_scope_or_answer_access_tampering(change):
    policy = build_cycle_strategy_seed_policy(
        task_digest=TASK_DIGEST, task_profile_digest=PROFILE_DIGEST,
        generation_index=0, seed_design_digest=SEED_DESIGN_DIGEST,
        seed_task_index=7, strategy_priority_id=DEFAULT_STRATEGY_ORDER[1],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    malformed = _reseal({**policy, **change})

    with pytest.raises(CycleStrategyPolicyError):
        verify_cycle_strategy_policy(policy=malformed)


def test_seed_policy_rejects_malformed_design_digest():
    policy = build_cycle_strategy_seed_policy(
        task_digest=TASK_DIGEST, task_profile_digest=PROFILE_DIGEST,
        generation_index=0, seed_design_digest=SEED_DESIGN_DIGEST,
        seed_task_index=7, strategy_priority_id=DEFAULT_STRATEGY_ORDER[1],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)

    with pytest.raises(CycleStrategyPolicyError):
        build_cycle_strategy_seed_policy(
            task_digest=TASK_DIGEST, task_profile_digest=PROFILE_DIGEST,
            generation_index=0, seed_design_digest="not-a-digest",
            seed_task_index=7, strategy_priority_id=DEFAULT_STRATEGY_ORDER[1],
            strategy_revision_digests=REVISIONS,
            procedure_archive_digest=ARCHIVE_DIGEST)


def test_policy_verifier_rejects_unhashable_strategy_order_values():
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-no-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=(), history_closure_digests=(),
        strategy_revision_digests=REVISIONS, selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    malformed = {**policy, "strategy_order": [[], *policy["strategy_order"][1:]]}

    with pytest.raises(CycleStrategyPolicyError,
            match="cycle_strategy_policy_invalid"):
        verify_cycle_strategy_policy(policy=malformed)


def test_policy_attestation_binds_protocol_arm_task_and_policy():
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-static-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=1,
        history_source_ids=("seed",),
        history_closure_digests=("sha256:" + "1" * 64,),
        strategy_revision_digests=REVISIONS,
        selection_record=_selection(),
        procedure_archive_digest=ARCHIVE_DIGEST)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, policy=policy, signer=key.sign,
        selection_record=_selection(), selection_inputs={},
        selection_reverifier=_selection_reverifier)

    assert verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=policy, attestation=attestation)
    changed = {**policy, "arm_condition": "no-library-no-history"}
    assert not verify_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, policy=changed, attestation=attestation)


def test_library_policy_is_distinct_and_runner_must_not_fake_library_use():
    policy = build_cycle_strategy_policy(
        arm_condition="library-no-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=(), history_closure_digests=(),
        strategy_revision_digests=REVISIONS,
        selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    assert policy["library_available"] is True
    assert verify_cycle_strategy_policy(policy=policy) == policy


def test_v2_library_policy_binds_exact_inventory_and_runner_checks_it():
    inventory_digest = "sha256:" + "7" * 64
    policy = build_cycle_strategy_policy(
        arm_condition="library-no-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=(), history_closure_digests=(),
        strategy_revision_digests=REVISIONS, selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST,
        library_inventory_digest=inventory_digest)

    assert policy["schema_version"] == "sentientos.boolean_cycle_strategy_policy:v2"
    assert verify_cycle_strategy_policy(policy=policy) == policy
    _validate_library_inventory_policy(policy=policy,
        inventory={"inventory_digest": inventory_digest})
    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_library_inventory_policy_mismatch"):
        _validate_library_inventory_policy(policy=policy,
            inventory={"inventory_digest": "sha256:" + "8" * 64})


def test_inventory_pin_is_rejected_for_non_library_policy():
    with pytest.raises(CycleStrategyPolicyError,
            match="cycle_strategy_library_inventory_binding_invalid"):
        build_cycle_strategy_policy(
            arm_condition="no-library-no-history", task_digest=TASK_DIGEST,
            task_profile_digest=PROFILE_DIGEST, generation_index=0,
            history_source_ids=(), history_closure_digests=(),
            strategy_revision_digests=REVISIONS, selection_record=None,
            procedure_archive_digest=ARCHIVE_DIGEST,
            library_inventory_digest="sha256:" + "7" * 64)

def _selection_reverifier(*, selection_record, **selection_inputs):
    return {"selection_digest": selection_record["selection_digest"],
        "outcome_receipts_reverified": True,
        "history_inventory_reverified": True, "authority": False}


def _runner_request(policy, *, key, protocol=PROTOCOL_DIGEST,
        scorer=SCORER_DIGEST):
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_strategy_policy_attestation(
        protocol_digest=protocol, scorer_software_digest=scorer,
        signing_key_id=KEY_ID, policy=policy, signer=key.sign,
        selection_record=(_selection() if policy["selection_digest"] else None),
        selection_inputs=({} if policy["selection_digest"] else None),
        selection_reverifier=(_selection_reverifier
            if policy["selection_digest"] else None))
    return {
        "max_candidate_evaluations": 100,
        "strategy_policy": policy,
        "strategy_policy_attestation": attestation,
        "strategy_policy_digest": policy["policy_digest"],
        "oracle_public_key_hex": public.hex(),
        "protocol_digest": protocol,
        "scorer_software_digest": scorer,
        "signing_key_id": KEY_ID,
        "acquisition_release": {"task_digest": policy["task_digest"]},
    }


def test_runner_consumes_signed_history_selection_as_search_order():
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-static-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=1,
        history_source_ids=("seed",),
        history_closure_digests=("sha256:" + "1" * 64,),
        strategy_revision_digests=REVISIONS,
        selection_record=_selection(),
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = _runner_request(policy, key=Ed25519PrivateKey.generate())

    checked = _validate_proposal_policy(request,
        arm_condition="no-library-static-history")

    assert checked["strategy_order"] == policy["strategy_order"]
    assert checked["strategy_order"][0] == DEFAULT_STRATEGY_ORDER[1]


def test_no_history_policy_is_accepted_without_selection_inputs():
    policy = build_cycle_strategy_policy(
        arm_condition="no-library-no-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=(), history_closure_digests=(),
        strategy_revision_digests=REVISIONS, selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = _runner_request(policy, key=Ed25519PrivateKey.generate())

    checked = _validate_proposal_policy(request,
        arm_condition="no-library-no-history")

    assert checked["history_source_ids"] == []
    assert checked["selection_digest"] is None
    assert checked["strategy_order"] == list(DEFAULT_STRATEGY_ORDER)


def test_runner_accepts_attested_seed_policy_as_no_history_source_work():
    policy = build_cycle_strategy_seed_policy(
        task_digest=TASK_DIGEST, task_profile_digest=PROFILE_DIGEST,
        generation_index=0, seed_design_digest=SEED_DESIGN_DIGEST,
        seed_task_index=7, strategy_priority_id=DEFAULT_STRATEGY_ORDER[2],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = _runner_request(policy, key=Ed25519PrivateKey.generate())

    checked = _validate_proposal_policy(request,
        arm_condition="no-library-no-history")

    assert checked["history_policy"] == "seed_bootstrap"
    assert checked["strategy_order"][0] == DEFAULT_STRATEGY_ORDER[2]


def test_library_policy_is_bound_and_runner_accepts_candidate_adapter():
    policy = build_cycle_strategy_policy(
        arm_condition="library-no-history", task_digest=TASK_DIGEST,
        task_profile_digest=PROFILE_DIGEST, generation_index=0,
        history_source_ids=(), history_closure_digests=(),
        strategy_revision_digests=REVISIONS,
        selection_record=None,
        procedure_archive_digest=ARCHIVE_DIGEST)
    request = _runner_request(policy, key=Ed25519PrivateKey.generate())

    checked = _validate_proposal_policy(request,
        arm_condition="library-no-history")

    assert checked["library_available"] is True
