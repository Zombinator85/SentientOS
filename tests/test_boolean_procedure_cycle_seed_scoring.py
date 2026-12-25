from __future__ import annotations

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from tools import score_boolean_procedure_cycle_independent as scorer
from tools.boolean_procedure_cycle_strategy_policy import (
    build_cycle_strategy_seed_policy,
    create_cycle_strategy_policy_attestation,
)
from tools.prepare_cognition_cycle_cohort import (
    cycle_task_profile_digest,
    prepare_cycle_seed_cohort,
)
from tools.prepare_boolean_procedure_cycle_seed_archive import (
    CycleSeedArchiveError,
    build_cycle_seed_procedure_archive,
    _set_private_archive_access,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


pytestmark = pytest.mark.no_legacy_skip

SEED_DESIGN_DIGEST = "sha256:" + "a" * 64
ARCHIVE_DIGEST = "sha256:" + "b" * 64
PROTOCOL_DIGEST = "sha256:" + "c" * 64
SCORER_DIGEST = "sha256:" + "d" * 64
KEY_ID = "seed-score-test"
PROFILE_DIGEST = "sha256:" + "e" * 64
REVISIONS = {strategy: "sha256:" + format(index + 2, "064x")
    for index, strategy in enumerate(DEFAULT_STRATEGY_ORDER)}


def _signed_seed_packets(cohort, key):
    responses = {}
    bindings = {}
    for entry in cohort["tasks"]:
        task = entry["task"]
        task_digest = scorer.boolean_procedure_task_digest(task=task)
        policy = build_cycle_strategy_seed_policy(
            task_digest=task_digest,
            task_profile_digest=cycle_task_profile_digest(task=task),
            generation_index=entry["generation_index"],
            seed_design_digest=cohort["seed_design_digest"],
            seed_task_index=entry["seed_task_index"],
            strategy_priority_id=entry["strategy_priority_id"],
            strategy_revision_digests=REVISIONS,
            procedure_archive_digest=ARCHIVE_DIGEST)
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            policy=policy, signer=key.sign)
        response = {
            "schema_version": scorer.PROGRAM_RESPONSE_SCHEMA,
            "task_digest": task_digest,
            "status": "candidate",
            "candidate_program": task["program"],
        }
        packet = {
            "schema_version":
                "sentientos.boolean_procedure_cycle_runner_output:v4",
            "action": "retained_candidate",
            "arm_condition": "no-library-no-history",
            "task_digest": task_digest,
            "strategy_policy_digest": policy["policy_digest"],
            "source_skill_id": None,
            "source_skill_digest": None,
            "library_inventory_digest": None,
            "state_digest": "sha256:" + "f" * 64,
            "status": "qualified",
            "program_response": response,
            "search_work": {
                "search_calls": 2,
                "candidate_programs_enumerated": 5,
                "candidate_evaluations": 5,
                "candidate_example_evaluations": 15,
                "library_candidates_scanned": 0,
                "library_candidates_proposed": 0,
            },
            "search_event_payload": None,
        }
        responses[task_digest] = packet
        bindings[task_digest] = {"policy": policy,
            "attestation": attestation}
    return responses, bindings


def test_seed_close_scores_only_after_all_18_candidates_qualify(monkeypatch):
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    responses, bindings = _signed_seed_packets(cohort, key)
    original_score = scorer.score_boolean_procedure_cycle_program
    scored = []

    def count_score(**kwargs):
        scored.append(kwargs["task"])
        return original_score(**kwargs)

    monkeypatch.setattr(scorer, "score_boolean_procedure_cycle_program",
        count_score)
    receipt = scorer.close_boolean_procedure_cycle_seed_cohort(
        cohort=cohort, accepted_responses=responses,
        policy_bindings=bindings, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    assert len(scored) == 18
    assert receipt["task_count"] == 18
    assert receipt["all_seed_candidates_qualified_before_heldout_scoring"]
    assert receipt["heldout_scoring_complete"]
    assert receipt["answer_values_revealed"] is False
    assert receipt["strategy_priority_counts"] == {
        strategy: 6 for strategy in DEFAULT_STRATEGY_ORDER}
    assert all(scorer.verify_boolean_procedure_score_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, score=row["score"], attestation=row["attestation"])
        for row in receipt["scores"])
    assert scorer.verify_boolean_procedure_cycle_seed_close_attestation(
        receipt=receipt, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)
    changed = dict(receipt)
    changed["scores"] = list(receipt["scores"][:-1])
    assert not scorer.verify_boolean_procedure_cycle_seed_close_attestation(
        receipt=changed, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public)


def test_seed_close_emits_no_scores_when_one_candidate_fails(monkeypatch):
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    responses, bindings = _signed_seed_packets(cohort, key)
    task_digest = next(iter(responses))
    bad_packet = dict(responses[task_digest])
    bad_response = dict(bad_packet["program_response"])
    bad_response["candidate_program"] = [{"op": "boolean_not"}]
    bad_packet["program_response"] = bad_response
    responses[task_digest] = bad_packet
    scored = []

    def count_score(**kwargs):
        scored.append(kwargs["task"])
        raise AssertionError("held-out scoring crossed an incomplete barrier")

    monkeypatch.setattr(scorer, "score_boolean_procedure_cycle_program",
        count_score)
    with pytest.raises(ValueError,
            match="boolean_cycle_seed_qualification_incomplete"):
        scorer.close_boolean_procedure_cycle_seed_cohort(
            cohort=cohort, accepted_responses=responses,
            policy_bindings=bindings, protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, signer=key.sign)
    assert scored == []


def test_seed_close_rejects_caller_profile_not_bound_to_task():
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    responses, bindings = _signed_seed_packets(cohort, key)
    entry = cohort["tasks"][0]
    task = entry["task"]
    task_digest = scorer.boolean_procedure_task_digest(task=task)
    policy = build_cycle_strategy_seed_policy(
        task_digest=task_digest, task_profile_digest=PROFILE_DIGEST,
        generation_index=entry["generation_index"],
        seed_design_digest=cohort["seed_design_digest"],
        seed_task_index=entry["seed_task_index"],
        strategy_priority_id=entry["strategy_priority_id"],
        strategy_revision_digests=REVISIONS,
        procedure_archive_digest=ARCHIVE_DIGEST)
    attestation = create_cycle_strategy_policy_attestation(
        protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        policy=policy, signer=key.sign)
    bindings[task_digest] = {"policy": policy, "attestation": attestation}
    packet = dict(responses[task_digest])
    packet["strategy_policy_digest"] = policy["policy_digest"]
    responses[task_digest] = packet

    with pytest.raises(ValueError,
            match="boolean_cycle_seed_policy_binding_invalid"):
        scorer.close_boolean_procedure_cycle_seed_cohort(
            cohort=cohort, accepted_responses=responses,
            policy_bindings=bindings, protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
            public_key=public, signer=key.sign)


def test_seed_archive_uses_only_signed_acquisition_and_qualification_rows():
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    responses, bindings = _signed_seed_packets(cohort, key)
    close = scorer.close_boolean_procedure_cycle_seed_cohort(
        cohort=cohort, accepted_responses=responses,
        policy_bindings=bindings, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        public_key=public, signer=key.sign)

    archive = build_cycle_seed_procedure_archive(
        seed_cohort=cohort, seed_close_receipt=close,
        runner_packets=responses, protocol_digest=PROTOCOL_DIGEST,
        scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, oracle_public_key=public)

    assert len(archive["procedures"]) == 18
    assert {row["input_type"] for row in archive["procedures"]} == {"text"}
    assert {row["output_type"] for row in archive["procedures"]} == {"boolean"}
    assert close["close_digest"] in archive["source_artifact_digests"]
    assert PROTOCOL_DIGEST in archive["source_artifact_digests"]
    assert scorer._digest(cohort) in archive["source_artifact_digests"]
    assert all(row["qualification_status"] == "target_validated"
        for row in archive["procedures"])
    assert all(receipt["validation_count"] == 2
        for row in archive["procedures"]
        for receipt in row["qualification_receipts"])

    with pytest.raises(CycleSeedArchiveError,
            match="cycle_seed_archive_close_invalid"):
        build_cycle_seed_procedure_archive(
            seed_cohort=cohort, seed_close_receipt=close,
            runner_packets=responses, protocol_digest=PROTOCOL_DIGEST,
            scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, oracle_public_key=b"x" * 32)


def test_private_cycle_archive_is_readable_only_by_sealed_group(monkeypatch,
        tmp_path):
    from tools import prepare_boolean_procedure_cycle_seed_archive as archive

    calls = []
    monkeypatch.setattr(archive.os, "chown",
        lambda path, uid, gid: calls.append(("chown", path, uid, gid)),
        raising=False)
    monkeypatch.setattr(archive.os, "chmod",
        lambda path, mode: calls.append(("chmod", path, mode)))

    target = tmp_path / "qualified-source-archive.json"
    _set_private_archive_access(target, sealed_gid=417)

    assert calls == [("chown", target, -1, 417), ("chmod", target, 0o440)]
