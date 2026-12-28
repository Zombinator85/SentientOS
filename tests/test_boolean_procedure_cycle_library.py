from __future__ import annotations

import hashlib
import json

import pytest

from sentientos.experimental_procedural_skill import (
    build_target_validated_procedure,
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    compose_experimental_procedures,
    validate_experimental_candidate,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_library import (
    CycleLibraryCandidateError,
    build_cycle_library_candidate_inventory,
    load_cycle_library_candidate_inventory,
    verify_cycle_library_candidate_inventory,
    write_cycle_library_candidate_inventory,
)
from tools.run_boolean_procedure_cycle_acquisition import (
    CycleAcquisitionRunnerError,
    load_cycle_acquisition_runner_state,
    new_cycle_acquisition_runner_state,
    propose_cycle_acquisition_candidate,
    save_cycle_acquisition_runner_state,
    _seal_state,
)

pytestmark = pytest.mark.no_legacy_skip


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _qualified_skill(*, skill_id: str, family: str, marker: str,
        context_char: str):
    context = "ctx_" + context_char * 64
    skill = build_experimental_procedure(
        skill_id=skill_id, task_family_id=family, input_type="text",
        output_type="boolean",
        program=[{"op": "text_contains_literal", "value": marker}],
        source_bindings=[{"source_id": "fixture-source-" + skill_id,
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=context)
    receipt = validate_experimental_procedure(skill=skill,
        acquisition_examples=[{"input": marker, "expected_output": True,
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "prefix " + marker, "expected_output": True,
                "recurrence_context_id": context},
            {"input": "unrelated", "expected_output": False,
                "recurrence_context_id": context},
        ])
    return build_target_validated_procedure_from_skill(skill=skill,
        validation_receipt=receipt, skill_id=skill_id + "-qualified")


def _archive():
    first = _qualified_skill(skill_id="source-a", family="other-text-family",
        marker="fixture-a", context_char="a")
    second = _qualified_skill(skill_id="source-b", family="other-text-family",
        marker="fixture-b", context_char="b")
    integer = _qualified_skill(skill_id="source-c", family="other-text-family",
        marker="fixture-c", context_char="c")
    context = "ctx_" + "d" * 64
    identity = build_experimental_procedure(
        skill_id="source-d-identity", task_family_id="other-text-family",
        input_type="text", output_type="text",
        program=[{"op": "text_replace_literal", "target": "__absent__",
            "replacement": "changed"}],
        source_bindings=[{"source_id": "identity-source",
            "source_digest": "sha256:" + "e" * 64}],
        recurrence_context_id=context)
    identity_receipt = validate_experimental_procedure(
        skill=identity,
        acquisition_examples=[{"input": "alpha", "expected_output": "alpha",
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "beta", "expected_output": "beta",
                "recurrence_context_id": context},
            {"input": "gamma", "expected_output": "gamma",
                "recurrence_context_id": context},
        ])
    qualified_identity = build_target_validated_procedure_from_skill(
        skill=identity, validation_receipt=identity_receipt,
        skill_id="source-d-identity-qualified")
    contains = _qualified_skill(skill_id="source-d-contains",
        family="other-text-family", marker="fixture-d", context_char="d")
    composite = compose_experimental_procedures(first=qualified_identity,
        second=contains, candidate_id="source-d-composite-candidate",
        preserve_components=True)
    composite_receipt = validate_experimental_candidate(
        candidate=composite,
        acquisition_examples=[{"input": "fixture-d", "expected_output": True,
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "prefix fixture-d", "expected_output": True,
                "recurrence_context_id": context},
            {"input": "unrelated", "expected_output": False,
                "recurrence_context_id": context},
        ])
    qualified_composite = build_target_validated_procedure(
        candidate=composite, validation_receipt=composite_receipt,
        skill_id="source-d-composite-qualified")
    return build_experimental_procedure_archive(
        archive_id="cycle-library-fixture",
        procedures=[first, second, integer, qualified_composite],
        source_protocol_digest="sha256:" + "d" * 64)


def test_inventory_exposes_only_typed_programs_without_source_receipts():
    archive = _archive()

    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")
    checked = verify_cycle_library_candidate_inventory(
        inventory=inventory,
        expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")

    assert checked["candidate_count"] == 4
    assert [row["source_skill_id"] for row in checked["candidates"]] == [
        "source-a-qualified", "source-b-qualified", "source-c-qualified",
        "source-d-composite-qualified"]
    assert {row["source_task_family_id"] for row in checked["candidates"]} == {
        "other-text-family"}
    assert all(row["source_qualification_status"] == "target_validated"
        and row["target_applicability_established"] is False
        for row in checked["candidates"])
    assert checked["source_receipts_included"] is False
    assert "qualification_receipts" not in str(checked)
    composite_row = checked["candidates"][-1]
    assert all(operation["op"] != "procedure_call"
        for operation in composite_row["candidate_program"])


def test_inventory_rejects_archive_digest_mismatch():
    archive = _archive()

    with pytest.raises(CycleLibraryCandidateError,
            match="cycle_library_archive_digest_mismatch"):
        build_cycle_library_candidate_inventory(
            archive=archive, expected_archive_digest="sha256:" + "0" * 64,
            input_type="text", output_type="boolean")


def test_v2_inventory_binds_static_source_skill_allowlist():
    archive = _archive()
    allowed = ["source-b-qualified", "source-d-composite-qualified"]

    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean",
        source_skill_id_allowlist=allowed)
    checked = verify_cycle_library_candidate_inventory(
        inventory=inventory,
        expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")

    assert checked["schema_version"].endswith(":v2")
    assert checked["source_skill_id_allowlist"] == sorted(allowed)
    assert checked["procedure_archive_digest"] == archive["archive_digest"]
    assert [row["source_skill_id"] for row in checked["candidates"]] == sorted(
        allowed)
    assert checked["inventory_digest"] != build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")["inventory_digest"]


def test_v2_inventory_rejects_candidate_outside_bound_allowlist():
    archive = _archive()
    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean",
        source_skill_id_allowlist=["source-a-qualified"])
    altered = {**inventory, "candidates": [{
        **inventory["candidates"][0], "source_skill_id": "source-b-qualified"}]}
    semantic = {key: value for key, value in altered.items()
        if key != "inventory_digest"}
    altered["inventory_digest"] = _digest(semantic)

    with pytest.raises(CycleLibraryCandidateError,
            match="cycle_library_inventory_candidate_invalid"):
        verify_cycle_library_candidate_inventory(
            inventory=altered,
            expected_archive_digest=archive["archive_digest"],
            input_type="text", output_type="boolean")


def test_verifier_rejects_candidate_program_tampering():
    archive = _archive()
    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")
    altered = {**inventory, "candidates": [
        {**inventory["candidates"][0],
            "candidate_program": [{"op": "boolean_not"}]},
        *inventory["candidates"][1:]]}

    with pytest.raises(CycleLibraryCandidateError,
            match="cycle_library_inventory_candidate_invalid"):
        verify_cycle_library_candidate_inventory(
            inventory=altered,
            expected_archive_digest=archive["archive_digest"],
            input_type="text", output_type="boolean")


def test_persisted_inventory_contains_no_qualification_rows_and_is_exclusive(
        tmp_path):
    archive = _archive()
    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")
    path = tmp_path / "cycle-library-candidates.json"

    write_cycle_library_candidate_inventory(inventory=inventory, path=path)
    loaded = load_cycle_library_candidate_inventory(path=path,
        expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")

    assert loaded == inventory
    serialized = path.read_text(encoding="utf-8")
    assert "qualification_receipts" not in serialized
    assert "validation_rows" not in serialized
    with pytest.raises(CycleLibraryCandidateError,
            match="cycle_library_inventory_already_exists"):
        write_cycle_library_candidate_inventory(inventory=inventory, path=path)


def test_runner_proposes_library_candidates_then_advances_after_exclusion(
        tmp_path):
    archive = _archive()
    inventory = build_cycle_library_candidate_inventory(
        archive=archive, expected_archive_digest=archive["archive_digest"],
        input_type="text", output_type="boolean")
    release_semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "1" * 64,
        "examples": [{"probe_id": "acq-1", "input": "fixture-a",
            "expected_output": True}],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    release = {**release_semantic,
        "release_digest": _digest(release_semantic)}
    state = new_cycle_acquisition_runner_state(
        arm_condition="library-no-history", acquisition_release=release,
        protocol_digest="sha256:" + "2" * 64,
        scorer_software_digest="sha256:" + "3" * 64,
        signing_key_id="fixture-oracle-key",
        strategy_policy_digest="sha256:" + "4" * 64)

    state, response = propose_cycle_acquisition_candidate(state=state,
        acquisition_release=release, library_inventory=inventory,
        expected_library_archive_digest=archive["archive_digest"])

    assert response["candidate_program"] == inventory["candidates"][0][
        "candidate_program"]
    assert state["pending_candidate"]["source_skill_id"] == "source-a-qualified"
    assert state["pending_candidate"]["library_inventory_digest"] == inventory[
        "inventory_digest"]
    assert state["search_work"]["library_candidates_scanned"] == 1
    assert state["search_work"]["library_candidates_proposed"] == 1
    state_path = tmp_path / f"{state['task_digest'][7:]}.json"
    save_cycle_acquisition_runner_state(path=state_path, state=state)
    restarted = load_cycle_acquisition_runner_state(
        path=state_path, expected_task_digest=state["task_digest"],
        expected_arm_condition="library-no-history",
        expected_acquisition_release_digest=release["release_digest"],
        expected_protocol_digest="sha256:" + "2" * 64,
        expected_scorer_software_digest="sha256:" + "3" * 64,
        expected_signing_key_id="fixture-oracle-key",
        expected_strategy_policy_digest="sha256:" + "4" * 64)
    repeated, repeated_response = propose_cycle_acquisition_candidate(
        state=restarted, acquisition_release=release,
        library_inventory=inventory,
        expected_library_archive_digest=archive["archive_digest"])
    assert repeated == restarted
    assert repeated_response == response

    restarted_search = _seal_state({**state, "status": "searching",
        "pending_candidate": None,
        "excluded_candidate_digests": [
            inventory["candidates"][0]["candidate_program_digest"]]})
    advanced, next_response = propose_cycle_acquisition_candidate(
        state=restarted_search, acquisition_release=release,
        library_inventory=inventory,
        expected_library_archive_digest=archive["archive_digest"])
    assert next_response["candidate_program"] == inventory["candidates"][1][
        "candidate_program"]
    assert advanced["pending_candidate"]["source_skill_id"] == "source-b-qualified"


def test_runner_rejects_archive_for_no_library_arm():
    archive = _archive()
    release_semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "5" * 64,
        "examples": [{"probe_id": "acq-1", "input": "fixture-a",
            "expected_output": True}],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    release = {**release_semantic,
        "release_digest": _digest(release_semantic)}
    state = new_cycle_acquisition_runner_state(
        arm_condition="no-library-no-history", acquisition_release=release,
        protocol_digest="sha256:" + "6" * 64,
        scorer_software_digest="sha256:" + "7" * 64,
        signing_key_id="fixture-oracle-key",
        strategy_policy_digest="sha256:" + "8" * 64)

    with pytest.raises(CycleAcquisitionRunnerError,
            match="cycle_runner_library_inventory_arm_mismatch"):
        propose_cycle_acquisition_candidate(state=state,
            acquisition_release=release, library_inventory={},
            expected_library_archive_digest=archive["archive_digest"])
