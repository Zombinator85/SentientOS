from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from work.prepare_binary_policy_history_baseline_cohort import (
    prepare_binary_policy_history_baseline_cohort,
    prepare_binary_policy_history_source_roster,
)
from sentientos.experimental_procedural_skill import (
    execute_experimental_candidate,
)
from work.binary_policy_history_candidate_library import (
    SOURCE_FAMILY_BY_KIND,
    build_binary_policy_history_candidate_library,
    verify_binary_policy_history_candidate_library,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
    select_binary_query_policy_from_verified_history,
    verify_binary_query_policy_history_selection,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    RESPONSE_SCHEMA,
    boolean_procedure_task_digest,
)
from tools.audit_binary_policy_history_roster_overlap import _digest
from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    apply_binary_output_match_feedback,
    select_binary_output_match_query,
)
import work.binary_policy_history_baseline_scorer as baseline_scorer
from work.binary_policy_history_baseline_scorer import (
    ARMS,
    TARGET_FAMILY_BY_GENERATION,
    BaselineScoreError,
    close_baseline_generation,
    close_binary_policy_history_source_roster,
    baseline_query_task_profile_digest,
    baseline_source_family_definitions,
    build_binary_policy_history_empty_history_selection,
    build_binary_policy_history_source_outcome_records,
    create_binary_policy_history_feedback_response,
    score_baseline,
    verify_binary_policy_history_feedback_receipt,
    verify_binary_policy_history_source_close,
    verify_baseline_generation_close,
)


pytestmark = pytest.mark.no_legacy_skip


def _evidence_proof(*, evidence_ref: dict[str, Any],
        expected_bindings: dict[str, Any]) -> dict[str, Any]:
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": dict(expected_bindings)}


def _feedback_selection(*, candidates: list[dict[str, Any]],
        probe_pool: list[dict[str, Any]],
        history_archive_digest: str | None = None) -> tuple[
            dict[str, Any], dict[str, Any]]:
    task_profile = "sha256:" + "e" * 64
    revisions = {policy: "sha256:" + ("a" if policy ==
        QUERY_POLICY_MAX_ENTROPY else "b") * 64 for policy in (
            QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)}
    archive_digest = binary_policy_procedure_archive_digest(candidates)
    outcome_archive_digest = history_archive_digest or archive_digest
    records = []
    for policy, work in ((QUERY_POLICY_MAX_ENTROPY, 90),
            (QUERY_POLICY_MAX_ENTROPY, 80),
            (QUERY_POLICY_FIRST_SPLIT, 50),
            (QUERY_POLICY_FIRST_SPLIT, 40)):
        index = len(records)
        records.append(build_acquisition_strategy_outcome_record(
            record_id=f"history-{index}", strategy_id=policy,
            strategy_revision_digest=revisions[policy],
            source_task_digest="sha256:" + str(index + 1) * 64,
            task_profile_digest="sha256:" + "f" * 64,
            procedure_archive_digest=outcome_archive_digest,
            termination_status="qualified", pair_evaluations=0,
            candidate_example_evaluations=work, feedback_label_count=2,
            selection_work_units=1, elapsed_ns=work * 100,
            peak_memory_bytes=work * 16,
            evidence_ref={"evidence_id": f"history-score-{index}",
                "evidence_digest": "sha256:" + str(index + 5) * 64,
                "evidence_type": "independently_scored_strategy_outcome"},
            evidence_verifier=_evidence_proof))
    inputs = {"candidates": candidates, "probe_pool": probe_pool,
        "task_profile_digest": task_profile,
        "strategy_revision_digests": revisions,
        "history_records": records,
        "history_task_profile_digests": ["sha256:" + "f" * 64],
        "history_inventory_evidence_ref": {
            "evidence_id": "history-inventory",
            "evidence_digest": "sha256:" + "c" * 64,
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "default_strategy_id": QUERY_POLICY_MAX_ENTROPY}
    if history_archive_digest is not None:
        inputs["history_procedure_archive_digests"] = [
            history_archive_digest]
    receipt = select_binary_query_policy_from_verified_history(
        **inputs, history_inventory_verifier=_evidence_proof,
        outcome_evidence_verifier=_evidence_proof)
    return receipt, inputs


def test_history_from_another_task_archive_requires_explicit_scope() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    task = cohort["tasks"][0]
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    other_archive = "sha256:" + "9" * 64

    selected, inputs = _feedback_selection(candidates=candidates,
        probe_pool=probes, history_archive_digest=other_archive)
    assert selected["selected_strategy_id"] == QUERY_POLICY_FIRST_SPLIT
    assert selected["history_procedure_archive_digests"] == [other_archive]
    assert verify_binary_query_policy_history_selection(
        selection_receipt=selected, **inputs,
        history_inventory_verifier=_evidence_proof,
        outcome_evidence_verifier=_evidence_proof)[
            "history_selection_replayed"] is True

    inputs_without_scope = {key: value for key, value in inputs.items()
        if key != "history_procedure_archive_digests"}
    fallback = select_binary_query_policy_from_verified_history(
        **inputs_without_scope, history_inventory_verifier=_evidence_proof,
        outcome_evidence_verifier=_evidence_proof)
    assert fallback["selected_strategy_id"] == QUERY_POLICY_MAX_ENTROPY
    assert fallback["history_selection_record"]["fallback_reason"] == (
        "insufficient_matching_history")


def _cohort_and_responses() -> tuple[
        dict[str, Any], dict[str, list[dict[str, Any]]]]:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    balanced = cohort["tasks"]
    responses = {}
    for arm in ARMS:
        arm_responses = []
        for task in balanced:
            arm_responses.append({
                "schema_version": RESPONSE_SCHEMA,
                "task_digest": boolean_procedure_task_digest(task=task),
                "predictions": [{"probe_id": row["probe_id"],
                    "status": "abstained"}
                    for row in task["probe_rows"]
                    if row["role"] in {"qualification", "heldout"}],
            })
        responses[arm] = arm_responses
    return cohort, responses


def test_scores_four_arms_on_identical_depth_balanced_tasks() -> None:
    cohort, responses = _cohort_and_responses()

    report = score_baseline(cohort=cohort, responses_by_arm=responses)

    assert report["arm_ids"] == list(ARMS)
    assert len(report["task_scores"]) == 4 * 18
    assert report["depths_per_generation"] == {
        str(generation): {"1": 2, "2": 2, "3": 2}
        for generation in range(3)}
    assert report["target_family_ids_by_generation"] == {
        str(generation): family_id for generation, (family_id, _, _)
        in enumerate(TARGET_FAMILY_BY_GENERATION)}
    assert report["target_family_semantic_distinctness_verified"] is True
    assert report["target_family_pairwise_witness_count"] == 3
    assert all(row["heldout_outcomes"]["abstained"] > 0
        for row in report["task_scores"])
    assert report["answer_values_revealed"] is False
    assert report["authority"] is False


def test_private_roster_generator_certifies_semantic_families_and_depths() -> None:
    cohort, audit = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "c" * 64)

    assert len(cohort["tasks"]) == 18
    assert audit["minimum_depth_certificates_verified"] is True
    assert audit["target_families_semantically_distinct"] is True
    assert audit["pairwise_family_witnesses_verified"] == 3
    assert audit["cross_task_inputs_disjoint"] is True
    assert audit["task_depths_by_family"] == {
        family_id: {"1": 2, "2": 2, "3": 2}
        for family_id, _, _ in TARGET_FAMILY_BY_GENERATION}
    assert audit["answer_values_recorded"] is False
    assert audit["authority"] is False


def test_v4_source_families_have_distinct_answer_free_witness_vectors() -> None:
    definitions = baseline_source_family_definitions()
    assert [row["task_family_id"] for row in definitions] == [
        family_id for family_id, _, _ in SOURCE_FAMILY_BY_KIND]
    text_witnesses = tuple("x" * length for length in range(42))
    text_families = [
        {"op": "text_length_parity", "parity": parity}
        for parity in (0, 1)]
    text_families.extend(
        {"op": "text_length_modulo", "modulus": modulus,
            "residue": 0} for modulus in range(3, 17))
    text_vectors = [tuple(baseline_scorer._reference_answer(
        {"program": [operation]}, value) for value in text_witnesses)
        for operation in text_families]
    assert len(set(text_vectors)) == len(text_vectors)

    sequence_witnesses = ([], ["m"], ["x"], ["x", "x"],
        ["m", "x"], ["x", "m"], ["x", "x", "m"],
        ["m", "x", "x"], ["x", "m", "x"], ["x", "x", "x"],
        [baseline_scorer._FAMILY_WITNESS_LITERAL],
        [baseline_scorer._FAMILY_WITNESS_LITERAL, "x"],
        ["x", baseline_scorer._FAMILY_WITNESS_LITERAL],
        [baseline_scorer._FAMILY_WITNESS_LITERAL, "x", "x"],
        ["x", baseline_scorer._FAMILY_WITNESS_LITERAL, "x"],
        ["x", "x", baseline_scorer._FAMILY_WITNESS_LITERAL])
    sequence_families = [
        {"op": "sequence_first_contains_literal", "value": "m"},
        {"op": "sequence_last_contains_literal", "value": "m"},
        {"op": "sequence_length_parity", "parity": 0},
        {"op": "sequence_length_parity", "parity": 1},
        {"op": "sequence_rotate_left", "amount": -1},
        {"op": "sequence_reverse"},
    ]
    sequence_programs = [[operation] if operation["op"] not in {
        "sequence_rotate_left", "sequence_reverse"} else [operation,
            {"op": "sequence_first_contains_literal",
                "value": baseline_scorer._FAMILY_WITNESS_LITERAL}]
        for operation in sequence_families]
    sequence_programs.append([
        {"op": "sequence_rotate_left", "amount": 1},
        {"op": "sequence_first_contains_literal",
            "value": baseline_scorer._FAMILY_WITNESS_LITERAL},
    ])
    sequence_vectors = [tuple(baseline_scorer._reference_answer(
        {"program": program}, value) for value in sequence_witnesses)
        for program in sequence_programs]
    assert sequence_vectors[-1] not in sequence_vectors[:-1]


def test_oracle_replays_history_and_query_before_signing_one_feedback_bit() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    task = cohort["tasks"][0]
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    selection_receipt, selection_inputs = _feedback_selection(
        candidates=candidates, probe_pool=probes)
    assert json.loads(json.dumps(selection_inputs)) == selection_inputs
    selected_policy = selection_receipt["selected_strategy_id"]
    assert selected_policy == QUERY_POLICY_FIRST_SPLIT
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=selected_policy)
    key = Ed25519PrivateKey.generate()
    protocol_digest = cohort["protocol_digest"]
    scorer_digest = "sha256:" + "d" * 64
    key_id = "baseline-oracle-v1"

    packet = create_binary_policy_history_feedback_response(
        task=task, task_digest=boolean_procedure_task_digest(task=task),
        task_family_id=task["task_family_id"], candidates=candidates,
        acquisition_probe_pool=probes, query=query,
        selected_query_policy_id=selected_policy,
        policy_selection_receipt_digest=selection_receipt[
            "selection_receipt_digest"], sequence_index=0,
        selection_receipt=selection_receipt,
        selection_inputs=selection_inputs,
        history_inventory_verifier=_evidence_proof,
        outcome_evidence_verifier=_evidence_proof,
        protocol_digest=protocol_digest, scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=key.sign)

    assert packet["raw_target_output_released"] is False
    assert '"target_output":' not in json.dumps(packet)
    feedback = packet["feedback"]
    proof = verify_binary_policy_history_feedback_receipt(
        evidence_ref=feedback["evidence_ref"],
        expected_bindings=packet["receipt"]["bindings"],
        receipt=packet["receipt"], protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw))
    assert proof["verified"] is True
    assert feedback["target_output_matches_prediction"] is (
        packet["receipt"]["bindings"]["target_output_matches_prediction"])

    bad_signature = copy.deepcopy(packet["receipt"])
    bad_signature["attestation"]["signature"] = "A" * 88
    with pytest.raises(BaselineScoreError,
            match="baseline_feedback_receipt_unverified"):
        verify_binary_policy_history_feedback_receipt(
            evidence_ref=feedback["evidence_ref"],
            expected_bindings=packet["receipt"]["bindings"],
            receipt=bad_signature, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            public_key=key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw))

    tampered = copy.deepcopy(packet["receipt"])
    tampered["bindings"]["sequence_index"] = 1
    with pytest.raises(BaselineScoreError):
        verify_binary_policy_history_feedback_receipt(
            evidence_ref=feedback["evidence_ref"],
            expected_bindings=packet["receipt"]["bindings"],
            receipt=tampered, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            public_key=key.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw))


def test_oracle_replays_signed_feedback_sequence_before_second_query() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol_digest = cohort["protocol_digest"]
    scorer_digest = "sha256:" + "d" * 64
    key_id = "baseline-oracle-v1"

    for task in cohort["tasks"]:
        candidates = [row for row in archive["candidates"]
            if row["task_family_id"] == task["task_family_id"]]
        probes = [{"probe_id": row["probe_id"], "input": row["input"]}
            for row in task["probe_rows"] if row["role"] == "acquisition"]
        selection_receipt, selection_inputs = _feedback_selection(
            candidates=candidates, probe_pool=probes)
        selected_policy = selection_receipt["selected_strategy_id"]
        first_query = select_binary_output_match_query(candidates=candidates,
            probe_pool=probes, query_policy_id=selected_policy)
        if first_query.get("status") != "query_selected":
            continue
        first_packet = create_binary_policy_history_feedback_response(
            task=task, task_digest=boolean_procedure_task_digest(task=task),
            task_family_id=task["task_family_id"], candidates=candidates,
            acquisition_probe_pool=probes, query=first_query,
            selected_query_policy_id=selected_policy,
            policy_selection_receipt_digest=selection_receipt[
                "selection_receipt_digest"], sequence_index=0,
            selection_receipt=selection_receipt,
            selection_inputs=selection_inputs,
            history_inventory_verifier=_evidence_proof,
            outcome_evidence_verifier=_evidence_proof,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            signer=key.sign)
        response = first_packet["feedback"][
            "target_output_matches_prediction"]
        update = apply_binary_output_match_feedback(query=first_query,
            candidates=candidates, probe_pool=probes,
            target_output_matches_prediction=response)
        survivors = set(update["survivor_candidate_digests"])
        remaining_candidates = [row for row in candidates
            if row["candidate_digest"] in survivors]
        remaining_probes = [row for row in probes
            if row["probe_id"] != first_query["selected_probe_id"]]
        second_query = select_binary_output_match_query(
            candidates=remaining_candidates, probe_pool=remaining_probes,
            query_policy_id=selected_policy)
        if second_query.get("status") != "query_selected":
            continue

        second_packet = create_binary_policy_history_feedback_response(
            task=task, task_digest=boolean_procedure_task_digest(task=task),
            task_family_id=task["task_family_id"], candidates=candidates,
            acquisition_probe_pool=probes, query=second_query,
            selected_query_policy_id=selected_policy,
            policy_selection_receipt_digest=selection_receipt[
                "selection_receipt_digest"], sequence_index=1,
            selection_receipt=selection_receipt,
            selection_inputs=selection_inputs,
            history_inventory_verifier=_evidence_proof,
            outcome_evidence_verifier=_evidence_proof,
            protocol_digest=protocol_digest,
            scorer_software_digest=scorer_digest, signing_key_id=key_id,
            signer=key.sign, prior_feedback_packets=[first_packet],
            public_key=public_key)
        assert second_packet["receipt"]["bindings"]["sequence_index"] == 1
        assert second_packet["receipt"]["bindings"]["query_digest"] == (
            second_query["query_digest"])

        stale_query = select_binary_output_match_query(candidates=candidates,
            probe_pool=probes, query_policy_id=selected_policy)
        with pytest.raises(BaselineScoreError,
                match="baseline_feedback_query_replay_mismatch"):
            create_binary_policy_history_feedback_response(
                task=task,
                task_digest=boolean_procedure_task_digest(task=task),
                task_family_id=task["task_family_id"], candidates=candidates,
                acquisition_probe_pool=probes, query=stale_query,
                selected_query_policy_id=selected_policy,
                policy_selection_receipt_digest=selection_receipt[
                    "selection_receipt_digest"], sequence_index=1,
                selection_receipt=selection_receipt,
                selection_inputs=selection_inputs,
                history_inventory_verifier=_evidence_proof,
                outcome_evidence_verifier=_evidence_proof,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_digest,
                signing_key_id=key_id, signer=key.sign,
                prior_feedback_packets=[first_packet],
                public_key=public_key)
        return
    pytest.fail("fixture has no task requiring a second binary feedback query")

def test_empty_history_selection_is_profile_scoped_and_uses_fixed_fallback():
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    left, right = cohort["tasks"][0], cohort["tasks"][12]
    assert left["task_family_id"] != right["task_family_id"]
    assert baseline_query_task_profile_digest(task=left) == (
        baseline_query_task_profile_digest(task=right))
    candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == left["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in left["probe_rows"] if row["role"] == "acquisition"]

    selection, inputs, verify_inventory, verify_outcome = (
        build_binary_policy_history_empty_history_selection(
            candidates=candidates, acquisition_probe_pool=probes, task=left,
            freeze_digest="sha256:" + "e" * 64,
            default_strategy_id=QUERY_POLICY_FIRST_SPLIT))

    assert selection["selected_strategy_id"] == QUERY_POLICY_FIRST_SPLIT
    assert selection["history_selection_record"]["fallback_reason"] == (
        "insufficient_matching_history")
    assert inputs["history_records"] == []
    assert inputs["history_task_profile_digests"] != [
        baseline_query_task_profile_digest(task=left)]
    assert callable(verify_inventory) and callable(verify_outcome)

def test_oracle_rejects_selection_history_changed_after_selection() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    task = cohort["tasks"][0]
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    selection_receipt, selection_inputs = _feedback_selection(
        candidates=candidates, probe_pool=probes)
    selected_policy = selection_receipt["selected_strategy_id"]
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=selected_policy)
    changed_inputs = copy.deepcopy(selection_inputs)
    changed_inputs["history_records"][0]["candidate_example_evaluations"] += 1
    key = Ed25519PrivateKey.generate()

    with pytest.raises(BaselineScoreError,
            match="baseline_feedback_selection_replay_failed"):
        create_binary_policy_history_feedback_response(
            task=task, task_digest=boolean_procedure_task_digest(task=task),
            task_family_id=task["task_family_id"], candidates=candidates,
            acquisition_probe_pool=probes, query=query,
            selected_query_policy_id=selected_policy,
            policy_selection_receipt_digest=selection_receipt[
                "selection_receipt_digest"], sequence_index=0,
            selection_receipt=selection_receipt,
            selection_inputs=changed_inputs,
            history_inventory_verifier=_evidence_proof,
            outcome_evidence_verifier=_evidence_proof,
            protocol_digest=cohort["protocol_digest"],
            scorer_software_digest="sha256:" + "d" * 64,
            signing_key_id="baseline-oracle-v1", signer=key.sign)


def test_candidate_archive_is_shared_bounded_and_covers_every_task_program() -> None:
    cohort, audit = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "d" * 64)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    replay = verify_binary_policy_history_candidate_library(
        cohort=cohort, archive=archive)

    assert archive["candidate_archive_digest"] == audit[
        "candidate_archive_digest"]
    assert binary_policy_procedure_archive_digest(archive["candidates"]) == (
        archive["candidate_archive_digest"])
    compatible_candidates = [row for row in archive["candidates"]
        if row["task_family_id"] == TARGET_FAMILY_BY_GENERATION[0][0]]
    query = select_binary_output_match_query(
        candidates=compatible_candidates,
        probe_pool=[{"probe_id": "shared-library-probe",
            "input": "baseline probe text"}],
        max_program_evaluations=2048,
    )
    assert query["candidate_digest_set_digest"] == (
        binary_policy_procedure_archive_digest(compatible_candidates))
    assert archive["candidate_count"] <= 4096
    assert archive["candidate_count"] == 194
    assert {depth: sum(len(row["program"]) == depth
        for row in archive["candidates"]) for depth in (1, 2, 3)} == {
            1: 58, 2: 94, 3: 42,
        }
    assert archive["source_family_candidate_counts"] == {
        "baseline-source-text-length-modulo-16-v1": 16,
        "baseline-source-sequence-second-token-contains-v1": 10,
    }
    for family_id, source_op, role in SOURCE_FAMILY_BY_KIND:
        family_candidates = [row for row in archive["candidates"]
            if row["task_family_id"] == family_id]
        assert family_candidates
        if source_op == "sequence_second_token_contains_literal":
            assert all(row["program"] == [
                {"op": "sequence_rotate_left", "amount": 1},
                {"op": "sequence_first_contains_literal",
                    "value": row["program"][-1]["value"]},
            ] for row in family_candidates)
        else:
            assert all(row["program"][-1]["op"] == source_op
                for row in family_candidates)
        assert (role == "negative_control") == (
            source_op == "sequence_second_token_contains_literal")
    assert archive["target_task_count"] == 18
    assert archive["target_program_coverage_verified"] is True
    assert replay["target_program_coverage_verified"] is True
    assert len({row["candidate_digest"] for row in archive["candidates"]}) == (
        archive["candidate_count"])
    assert len({row["target_recurrence_context_id"]
        for row in archive["candidates"]}) == 1
    assert "tasks" not in archive
    assert "probe_rows" not in archive
    assert "custody_nonce" not in json.dumps(archive, sort_keys=True)


def test_generated_target_acquisition_probes_identify_exact_archive_candidate() -> None:
    cohort, audit = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "d" * 64)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)

    assert audit["candidate_target_identifiability_verified"] is True
    assert audit["candidate_target_identifiability_task_count"] == 18
    assert audit["candidate_target_identifiability_max_archive_size"] == 60
    assert audit["candidate_target_identifiability_max_probe_replacements"] <= 1
    for task in cohort["tasks"]:
        candidates = [candidate for candidate in archive["candidates"]
            if candidate["task_family_id"] == task["task_family_id"]]
        target_candidate = next(candidate for candidate in candidates
            if candidate["program"] == task["program"])
        acquisition_inputs = [row["input"] for row in task["probe_rows"]
            if row["role"] == "acquisition"]
        target_output = [execute_experimental_candidate(target_candidate,
            value) for value in acquisition_inputs]
        matching = [candidate for candidate in candidates
            if [execute_experimental_candidate(candidate, value)
                for value in acquisition_inputs] == target_output]
        assert len(acquisition_inputs) == 8
        assert len(matching) == 1


def test_shared_candidate_archive_rejects_a_changed_task_program() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "e" * 64)
    archive = build_binary_policy_history_candidate_library(cohort=cohort)
    cohort["tasks"][0]["program"][0]["residue"] = 99

    with pytest.raises(ValueError,
            match="baseline_candidate_archive_target_coverage_failed"):
        build_binary_policy_history_candidate_library(cohort=cohort)


def test_candidate_archive_can_verify_proposed_source_program_coverage() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "f" * 64)
    base_archive = build_binary_policy_history_candidate_library(cohort=cohort)
    source_tasks = []
    for family_id, _, _ in SOURCE_FAMILY_BY_KIND:
        candidate = next(row for row in base_archive["candidates"]
            if row["task_family_id"] == family_id)
        source_tasks.append({"task_family_id": family_id,
            "program": copy.deepcopy(candidate["program"])})

    archive = build_binary_policy_history_candidate_library(
        cohort=cohort, source_tasks=source_tasks)
    replay = verify_binary_policy_history_candidate_library(
        cohort=cohort, source_tasks=source_tasks, archive=archive)

    assert archive["candidate_archive_digest"] == base_archive[
        "candidate_archive_digest"]
    assert archive["source_task_count"] == 2
    assert archive["source_program_coverage_verified"] is True
    assert replay["source_program_coverage_verified"] is True

    source_tasks[0]["program"] = [{"op": "unknown"}]
    with pytest.raises(ValueError,
            match="baseline_candidate_archive_source_coverage_failed"):
        build_binary_policy_history_candidate_library(
            cohort=cohort, source_tasks=source_tasks)


def test_source_roster_is_paired_disjoint_and_covered_by_fixed_archive() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "a" * 64)
    source_roster, audit = prepare_binary_policy_history_source_roster(
        target_cohort=cohort)
    archive = build_binary_policy_history_candidate_library(
        cohort=cohort, source_tasks=source_roster["tasks"])
    expected_counts = {
        "baseline-source-text-length-modulo-16-v1": 4,
        "baseline-source-sequence-second-token-contains-v1": 10,
    }

    assert audit["source_tasks_by_family"] == expected_counts
    assert audit["planned_paired_task_counts_by_query_policy"] == {
        "maximum_entropy:v1": {"relevant": 4,
            "negative_control": 10, "total": 14},
        "first_discriminating_split:v1": {"relevant": 4,
            "negative_control": 10, "total": 14},
    }
    assert audit["source_program_coverage_verified"] is True
    assert audit["source_roster_digest"].startswith("sha256:")
    assert audit["target_cohort_id"] == cohort["cohort_id"]
    assert audit["candidate_archive_digest"] == archive[
        "candidate_archive_digest"]
    assert audit["source_task_manifest_digest"] == archive[
        "source_task_manifest_digest"]
    assert audit["distinct_source_recurrence_contexts"] is True
    assert audit["cross_source_and_target_inputs_disjoint"] is True

    for task in source_roster["tasks"]:
        assert boolean_procedure_task_digest(task=task).startswith("sha256:")
        assert task["task_family_id"] in expected_counts
        assert len(task["probe_rows"]) == 13
        assert {row["role"] for row in task["probe_rows"]} == {
            "acquisition", "qualification", "heldout"}
        candidate = next(row for row in archive["candidates"]
            if row["task_family_id"] == task["task_family_id"]
            and row["program"] == task["program"])
        outputs = {execute_experimental_candidate(candidate, row["input"])
            for row in task["probe_rows"]}
        assert outputs == {False, True}


def test_fresh_roster_avoids_excluded_direct_target_programs() -> None:
    excluded = []
    for modulus in (13, 14, 15):
        for residue in (0, 1):
            excluded.append(_digest({"input_type": "text", "program": [{
                "op": "text_length_modulo", "modulus": modulus,
                "residue": residue}]}))

    cohort, audit = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "c" * 64,
        excluded_program_digests=excluded)

    direct = [task for task in cohort["tasks"]
        if len(task["program"]) == 1]
    assert len(direct) == 6
    assert all(task["program"][0]["residue"] not in {0, 1}
        for task in direct)
    assert audit["minimum_depth_certificates_verified"] is True


def test_fresh_source_literals_are_included_in_shared_candidate_archive() -> None:
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "d" * 64)
    excluded = [_digest({"input_type": "text", "program": [{
        "op": "text_length_modulo", "modulus": 16,
        "residue": residue}]}) for residue in range(4)]
    source_roster, audit = prepare_binary_policy_history_source_roster(
        target_cohort=cohort, excluded_program_digests=excluded)
    archive = build_binary_policy_history_candidate_library(
        cohort=cohort, source_tasks=source_roster["tasks"])

    literal_programs = [task["program"] for task in source_roster["tasks"]
        if task["input_type"] == "sequence_text"]
    assert len(literal_programs) == 10
    assert len({program[1]["value"] for program in literal_programs}) == 10
    modulo_residues = [task["program"][0]["residue"]
        for task in source_roster["tasks"]
        if task["task_family_id"]
            == "baseline-source-text-length-modulo-16-v1"]
    assert len(modulo_residues) == 4
    assert not (set(modulo_residues) & set(range(4)))
    for task in source_roster["tasks"]:
        assert any(candidate["program"] == task["program"]
            and candidate["task_family_id"] == task["task_family_id"]
            for candidate in archive["candidates"])
    assert audit["source_program_coverage_verified"] is True


def _source_close_inputs():
    cohort, _ = prepare_binary_policy_history_baseline_cohort(
        protocol_digest="sha256:" + "b" * 64)
    source_roster, _ = prepare_binary_policy_history_source_roster(
        target_cohort=cohort)
    archive = build_binary_policy_history_candidate_library(cohort=cohort,
        source_tasks=source_roster["tasks"])
    policy_ids = (QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)
    responses = {policy_id: {} for policy_id in policy_ids}
    selection_digests = {policy_id: {} for policy_id in policy_ids}
    acquisition_receipts = {policy_id: {} for policy_id in policy_ids}
    freeze_digest = "sha256:" + "e" * 64
    for task in source_roster["tasks"]:
        task_digest = boolean_procedure_task_digest(task=task)
        candidates = [row for row in archive["candidates"]
            if row["task_family_id"] == task["task_family_id"]]
        probes = [{"probe_id": row["probe_id"], "input": row["input"]}
            for row in task["probe_rows"] if row["role"] == "acquisition"]
        for policy_id in policy_ids:
            selection, _, _, _ = (
                build_binary_policy_history_empty_history_selection(
                    candidates=candidates, acquisition_probe_pool=probes,
                    task=task, freeze_digest=freeze_digest,
                    default_strategy_id=policy_id))
            selection_digests[policy_id][task_digest] = selection[
                "selection_receipt_digest"]
            responses[policy_id][task_digest] = {
                "schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "candidate",
                "candidate_program": task["program"]}
            receipt_semantic = {"schema_version":
                    "sentientos.binary_policy_history_task_acquisition:v1",
                "task_digest": task_digest,
                "task_family_id": task["task_family_id"],
                "procedure_archive_digest": binary_policy_procedure_archive_digest(
                    candidates),
                "policy_selection_receipt_digest": selection[
                    "selection_receipt_digest"],
                "selected_query_policy_id": policy_id,
                "initial_candidate_count": len(candidates),
                "final_candidate_count": 1, "feedback_label_count": 0,
                "query_selection_program_probe_evaluations": 0,
                "feedback_filter_program_evaluations": 0,
                "remaining_probe_count": 0, "feedback_records": [],
                "response_digest": baseline_scorer._digest(
                    responses[policy_id][task_digest]),
                "candidate_program_digest": baseline_scorer._digest(
                    task["program"]),
                "qualification_performed": False,
                "heldout_answers_accessed": False,
                "target_output_values_accessed": False,
                "persistent_write_performed": False, "authority": False}
            acquisition_receipts[policy_id][task_digest] = {
                **receipt_semantic,
                "acquisition_digest": baseline_scorer._digest(receipt_semantic)}
    return (cohort, source_roster, archive, freeze_digest, responses,
        selection_digests, acquisition_receipts)


def test_source_close_replays_paired_policies_and_scores_qualified_tasks() -> None:
    cohort, source_roster, archive, freeze_digest, responses, selections, receipts = (
        _source_close_inputs())
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "baseline-oracle-v1"
    packet = close_binary_policy_history_source_roster(
        source_roster=source_roster, candidate_archive=archive,
        freeze_digest=freeze_digest, program_responses_by_policy=responses,
        selection_receipt_digests_by_policy=selections,
        acquisition_receipts_by_policy=receipts,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest="sha256:" + "d" * 64,
        signing_key_id=key_id, signer=key.sign)

    close = packet["close_receipt"]
    assert close["qualification_barrier_complete"] is True
    assert close["heldout_scoring_complete_for_qualified"] is True
    assert close["qualified_task_count_by_policy"] == {
        QUERY_POLICY_MAX_ENTROPY: 14,
        QUERY_POLICY_FIRST_SPLIT: 14}
    assert all(packet["score_packets_by_policy"][policy][task_digest][
        "score"] is not None for policy in close["strategy_policy_ids"]
        for task_digest in close["task_digests"])
    assert packet["answer_values_revealed"] is False
    assert packet["authority"] is False
    verification = verify_binary_policy_history_source_close(
        close_packet=packet, source_roster=source_roster,
        freeze_digest=freeze_digest,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest="sha256:" + "d" * 64,
        signing_key_id=key_id, public_key=public)
    assert verification["paired_policy_outcomes_verified"] is True
    assert verification["qualified_score_attestations_verified"] is True


def test_source_close_derives_verifiable_history_outcome_records() -> None:
    from work.acquisition_strategy_history_ablation import (
        verify_acquisition_strategy_outcome_record,
    )

    cohort, source_roster, archive, freeze_digest, responses, selections, receipts = (
        _source_close_inputs())
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "baseline-oracle-v1"
    scorer_digest = "sha256:" + "d" * 64
    packet = close_binary_policy_history_source_roster(
        source_roster=source_roster, candidate_archive=archive,
        freeze_digest=freeze_digest, program_responses_by_policy=responses,
        selection_receipt_digests_by_policy=selections,
        acquisition_receipts_by_policy=receipts,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=key.sign)

    records, verify_evidence = build_binary_policy_history_source_outcome_records(
        close_packet=packet, source_roster=source_roster,
        candidate_archive=archive, freeze_digest=freeze_digest,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        public_key=public)

    assert len(records) == 28
    assert {record["evidence_ref"]["evidence_digest"] for record in records} == {
        packet["close_receipt"]["source_close_digest"]}
    assert all(verify_acquisition_strategy_outcome_record(
        record=record, evidence_verifier=verify_evidence)[
            "scorer_receipt_reverified"]
        for record in records)
    changed = dict(records[0])
    changed["feedback_label_count"] += 1
    changed["record_digest"] = baseline_scorer._digest({
        field: value for field, value in changed.items()
        if field != "record_digest"})
    with pytest.raises(ValueError, match="acquisition_strategy_outcome_unverified"):
        verify_acquisition_strategy_outcome_record(
            record=changed, evidence_verifier=verify_evidence)


def test_source_close_rejects_changed_selection_receipt_digest() -> None:
    cohort, source_roster, archive, freeze_digest, responses, selections, receipts = (
        _source_close_inputs())
    policy_id = QUERY_POLICY_FIRST_SPLIT
    task_digest = next(iter(selections[policy_id]))
    selections[policy_id][task_digest] = "sha256:" + "f" * 64
    key = Ed25519PrivateKey.generate()

    with pytest.raises(BaselineScoreError,
            match="baseline_source_close_selection_binding_invalid"):
        close_binary_policy_history_source_roster(
            source_roster=source_roster, candidate_archive=archive,
            freeze_digest=freeze_digest,
            program_responses_by_policy=responses,
            selection_receipt_digests_by_policy=selections,
            acquisition_receipts_by_policy=receipts,
            protocol_digest=cohort["protocol_digest"],
            scorer_software_digest="sha256:" + "d" * 64,
            signing_key_id="baseline-oracle-v1", signer=key.sign)


def test_rejects_mixed_target_families_within_a_generation() -> None:
    cohort, responses = _cohort_and_responses()
    cohort["tasks"][1]["task_family_id"] = "other-target-family"

    with pytest.raises(BaselineScoreError,
            match="baseline_score_target_family_semantics_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_reusing_target_family_across_generations() -> None:
    cohort, responses = _cohort_and_responses()
    for task in cohort["tasks"][12:18]:
        task["task_family_id"] = "baseline-target-family-0"

    with pytest.raises(BaselineScoreError,
            match="baseline_score_target_family_semantics_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_family_id_with_another_terminal_semantics() -> None:
    cohort, responses = _cohort_and_responses()
    task = cohort["tasks"][0]
    task["program"][-1]["modulus"] = 4
    task["program"][-1]["residue"] = 0

    with pytest.raises(BaselineScoreError,
            match="baseline_score_target_family_semantics_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_changed_family_witness_binding() -> None:
    cohort, responses = _cohort_and_responses()
    cohort["target_family_definitions"][0]["witness_digest"] = (
        "sha256:" + "f" * 64)

    with pytest.raises(BaselineScoreError,
            match="baseline_score_input_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_a_depth_shortcut_in_the_frozen_task_roster() -> None:
    cohort, responses = _cohort_and_responses()
    task = cohort["tasks"][2]
    task["program"] = [{"op": "text_reverse"},
        {"op": "text_contains_literal", "value": "abc"}]
    next_index = {"acquisition": 0, "qualification": 0}
    for row in task["probe_rows"]:
        if row["role"] in next_index:
            index = next_index[row["role"]]
            row["input"] = ("cba " if index % 2 == 0 else "abc ") \
                + row["role"] + str(index)
            next_index[row["role"]] += 1

    with pytest.raises(BaselineScoreError,
            match="baseline_score_task_depth_or_identity_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def test_rejects_response_bound_to_another_task() -> None:
    cohort, responses = _cohort_and_responses()
    responses[ARMS[0]][0]["task_digest"] = "sha256:" + "f" * 64

    with pytest.raises(BaselineScoreError,
            match="baseline_score_response_invalid"):
        score_baseline(cohort=cohort, responses_by_arm=responses)


def _program_responses(*, cohort: dict[str, Any], generation: int
        ) -> dict[str, dict[str, dict[str, Any]]]:
    start = generation * 6
    tasks = cohort["tasks"][start:start + 6]
    return {arm: {boolean_procedure_task_digest(task=task): {
        "schema_version": PROGRAM_RESPONSE_SCHEMA,
        "task_digest": boolean_procedure_task_digest(task=task),
        "status": "candidate", "candidate_program": task["program"],
    } for task in tasks} for arm in ARMS}


def _selection_bindings(*, cohort: dict[str, Any], generation: int):
    tasks = cohort["tasks"][generation * 6:generation * 6 + 6]
    task_digests = [boolean_procedure_task_digest(task=task) for task in tasks]
    receipt_digests = {arm: {task_digest: "sha256:" + hashlib.sha256(
        f"{arm}:{task_digest}".encode()).hexdigest()
        for task_digest in task_digests} for arm in ARMS}
    acquisition_digests = {arm: {task_digest: "sha256:" + hashlib.sha256(
        f"acquisition:{arm}:{task_digest}".encode()).hexdigest()
        for task_digest in task_digests} for arm in ARMS}
    selected_policies = {arm: {task_digest: (
        "first_discriminating_split:v1" if arm == "static-relevant"
        else "maximum_entropy:v1") for task_digest in task_digests}
        for arm in ARMS}
    return receipt_digests, acquisition_digests, selected_policies


def test_generation_close_qualifies_all_arms_before_signed_heldout_scoring(
        ) -> None:
    cohort, _ = _cohort_and_responses()
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    protocol_digest = cohort["protocol_digest"]
    scorer_digest = "sha256:" + "c" * 64
    selection_digests, acquisition_digests, selected_policies = _selection_bindings(
        cohort=cohort, generation=0)

    packet = close_baseline_generation(cohort=cohort, generation_index=0,
        program_responses_by_arm=_program_responses(cohort=cohort,
            generation=0),
        policy_selection_receipt_digests_by_arm=selection_digests,
        acquisition_receipt_digests_by_arm=acquisition_digests,
        selected_query_policy_ids_by_arm=selected_policies,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id="oracle-test",
        signer=key.sign)

    close = packet["close_receipt"]
    assert close["qualification_barrier_complete"] is True
    assert close["all_candidates_qualified"] is True
    assert close["heldout_scoring_complete"] is True
    assert close["answer_values_revealed"] is False
    assert close["policy_selection_receipt_digests_by_arm"] == selection_digests
    assert close["acquisition_receipt_digests_by_arm"] == acquisition_digests
    assert close["selected_query_policy_ids_by_arm"] == selected_policies
    assert set(packet["score_packets_by_arm"]) == set(ARMS)
    assert verify_baseline_generation_close(close_packet=packet,
        cohort_digest=close["cohort_digest"], protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id="oracle-test",
        public_key=public)["generation_close_attestation_verified"] is True


def test_generation_close_preserves_failed_task_and_skips_its_heldout_score(
        monkeypatch: pytest.MonkeyPatch) -> None:
    cohort, _ = _cohort_and_responses()
    responses = _program_responses(cohort=cohort, generation=0)
    task_digest = next(iter(responses[ARMS[0]]))
    responses[ARMS[0]][task_digest]["candidate_program"] = []
    failed_response_digest = baseline_scorer._digest(
        responses[ARMS[0]][task_digest])
    original_score = baseline_scorer.score_boolean_procedure_cycle_program
    scored_response_digests = []
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    scorer_digest = "sha256:" + "c" * 64
    selection_digests, acquisition_digests, selected_policies = _selection_bindings(
        cohort=cohort, generation=0)

    def track_score(*, task, response):
        scored_response_digests.append(baseline_scorer._digest(response))
        return original_score(task=task, response=response)

    monkeypatch.setattr(baseline_scorer,
        "score_boolean_procedure_cycle_program", track_score)

    packet = close_baseline_generation(cohort=cohort, generation_index=0,
        program_responses_by_arm=responses,
        policy_selection_receipt_digests_by_arm=selection_digests,
        acquisition_receipt_digests_by_arm=acquisition_digests,
        selected_query_policy_ids_by_arm=selected_policies,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest,
        signing_key_id="oracle-test", signer=key.sign)

    close = packet["close_receipt"]
    task_packet = packet["score_packets_by_arm"][ARMS[0]][task_digest]
    assert close["qualification_barrier_complete"] is True
    assert close["all_candidates_qualified"] is False
    assert close["qualified_task_count_by_arm"][ARMS[0]] == 5
    assert close["score_digests_by_arm"][ARMS[0]][task_digest] is None
    assert task_packet["candidate_qualified"] is False
    assert task_packet["score"] is None
    assert task_packet["score_attestation"] is None
    assert task_packet["qualification"]["outcomes_by_role"][
        "qualification"]["invalid"] > 0
    assert task_packet["qualification"]["heldout_evaluated"] is False
    assert failed_response_digest not in scored_response_digests
    assert len(scored_response_digests) == len(ARMS) * 6 - 1
    verified = verify_baseline_generation_close(close_packet=packet,
        cohort_digest=close["cohort_digest"],
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest,
        signing_key_id="oracle-test", public_key=public)
    assert verified["qualification_results_verified"] == len(ARMS) * 6
    assert verified["score_attestations_verified"] == len(ARMS) * 6 - 1
    assert verified["all_candidates_qualified"] is False


def test_generation_close_verifier_rejects_tampered_score_packet() -> None:
    cohort, _ = _cohort_and_responses()
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    scorer_digest = "sha256:" + "c" * 64
    selection_digests, acquisition_digests, selected_policies = _selection_bindings(
        cohort=cohort, generation=0)
    packet = close_baseline_generation(cohort=cohort, generation_index=0,
        program_responses_by_arm=_program_responses(cohort=cohort,
            generation=0),
        policy_selection_receipt_digests_by_arm=selection_digests,
        acquisition_receipt_digests_by_arm=acquisition_digests,
        selected_query_policy_ids_by_arm=selected_policies,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest, signing_key_id="oracle-test",
        signer=key.sign)
    arm = ARMS[0]
    task_digest = next(iter(packet["score_packets_by_arm"][arm]))
    packet["score_packets_by_arm"][arm][task_digest]["score"][
        "heldout_accuracy_numerator"] += 1
    packet["packet_digest"] = baseline_scorer._digest({
        key: value for key, value in packet.items() if key != "packet_digest"})

    with pytest.raises(BaselineScoreError,
            match="baseline_generation_close_score_attestation_invalid"):
        verify_baseline_generation_close(close_packet=packet,
            cohort_digest=packet["close_receipt"]["cohort_digest"],
            protocol_digest=cohort["protocol_digest"],
            scorer_software_digest=scorer_digest,
            signing_key_id="oracle-test", public_key=public)


def test_generation_close_signs_selector_bindings() -> None:
    cohort, _ = _cohort_and_responses()
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    scorer_digest = "sha256:" + "c" * 64
    selection_digests, acquisition_digests, selected_policies = _selection_bindings(
        cohort=cohort, generation=0)
    packet = close_baseline_generation(cohort=cohort, generation_index=0,
        program_responses_by_arm=_program_responses(cohort=cohort,
            generation=0),
        policy_selection_receipt_digests_by_arm=selection_digests,
        acquisition_receipt_digests_by_arm=acquisition_digests,
        selected_query_policy_ids_by_arm=selected_policies,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest, signing_key_id="oracle-test",
        signer=key.sign)
    close = packet["close_receipt"]
    arm = ARMS[0]
    task_digest = close["task_digests_by_arm"][arm][0]
    close["selected_query_policy_ids_by_arm"][arm][task_digest] = (
        "first_discriminating_split:v1")
    close_semantic = {name: value for name, value in close.items()
        if name != "close_digest"}
    close["close_digest"] = baseline_scorer._digest(close_semantic)
    packet_semantic = {name: value for name, value in packet.items()
        if name != "packet_digest"}
    packet["packet_digest"] = baseline_scorer._digest(packet_semantic)

    with pytest.raises(BaselineScoreError,
            match="baseline_generation_close_attestation_invalid"):
        verify_baseline_generation_close(close_packet=packet,
            cohort_digest=close["cohort_digest"],
            protocol_digest=cohort["protocol_digest"],
            scorer_software_digest=scorer_digest,
            signing_key_id="oracle-test", public_key=public)


def test_generation_close_verifier_rejects_tampered_qualification_summary():
    cohort, _ = _cohort_and_responses()
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    scorer_digest = "sha256:" + "c" * 64
    selection_digests, acquisition_digests, selected_policies = _selection_bindings(
        cohort=cohort, generation=0)
    packet = close_baseline_generation(cohort=cohort, generation_index=0,
        program_responses_by_arm=_program_responses(cohort=cohort,
            generation=0),
        policy_selection_receipt_digests_by_arm=selection_digests,
        acquisition_receipt_digests_by_arm=acquisition_digests,
        selected_query_policy_ids_by_arm=selected_policies,
        protocol_digest=cohort["protocol_digest"],
        scorer_software_digest=scorer_digest, signing_key_id="oracle-test",
        signer=key.sign)
    arm = ARMS[0]
    task_digest = next(iter(packet["score_packets_by_arm"][arm]))
    qualification = packet["score_packets_by_arm"][arm][task_digest][
        "qualification"]
    qualification["outcomes_by_role"]["qualification"]["invalid"] = 1
    packet["packet_digest"] = baseline_scorer._digest({
        key: value for key, value in packet.items() if key != "packet_digest"})

    with pytest.raises(BaselineScoreError,
            match="baseline_generation_close_score_attestation_invalid"):
        verify_baseline_generation_close(close_packet=packet,
            cohort_digest=packet["close_receipt"]["cohort_digest"],
            protocol_digest=cohort["protocol_digest"],
            scorer_software_digest=scorer_digest,
            signing_key_id="oracle-test", public_key=public)
