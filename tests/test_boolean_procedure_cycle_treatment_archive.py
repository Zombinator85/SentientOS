from __future__ import annotations

import hashlib
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_library import (
    verify_cycle_library_candidate_inventory,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_BINDING_SCHEMA_V2,
    build_cycle_treatment_binding,
    create_cycle_treatment_attestation,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    TREATMENT_ARM_CONDITION,
    current_treatment_search_implementation_digest,
)
from tools.prepare_boolean_procedure_cycle_treatment_archive import (
    CycleTreatmentArchiveError,
    build_cycle_cumulative_generation_material,
    build_cycle_procedure_inventory_pair,
    build_cycle_treatment_procedure_archive,
    extend_cycle_procedure_archive,
)
from tools.prepare_cognition_cycle_cohort import (
    boolean_procedure_task_digest,
    prepare_cognition_cycle_cohort,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
)
from tools.score_boolean_procedure_cycle_packets import (
    close_treatment_generation_packet,
)

pytestmark = pytest.mark.no_legacy_skip

PROTOCOL = "sha256:" + "a" * 64
SOURCE_ARCHIVE = "sha256:" + "b" * 64
SCORER = "sha256:" + "c" * 64
KEY_ID = "treatment-archive-test"


def _digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _closed_generation(generation_index=1,
        source_archive_digest=SOURCE_ARCHIVE, treatment_version="v1"):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "d" * 64,
        target_tasks_per_generation=6)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    search_digest = current_treatment_search_implementation_digest()
    all_runner_packets = {}
    all_bindings = {}
    all_attestations = {}

    treatment_arm_map = (TREATMENT_ARM_CONDITION_V2
        if treatment_version == "v2" else TREATMENT_ARM_CONDITION)
    for treatment_id, arm_condition in treatment_arm_map.items():
        all_runner_packets[treatment_id] = {}
        all_bindings[treatment_id] = {}
        all_attestations[treatment_id] = {}
        for task in cohort["generations"][generation_index][
                "tasks_by_condition"][arm_condition]:
            task_digest = boolean_procedure_task_digest(task=task)
            material = (None if treatment_id == "primitive" else
                "sha256:" + "e" * 64)
            binding = build_cycle_treatment_binding(
                treatment_id=treatment_id, task_digest=task_digest,
                protocol_digest=PROTOCOL,
                source_archive_digest=source_archive_digest,
                search_implementation_digest=search_digest,
                max_candidate_evaluations=100,
                authorized_material_digest=material,
                **({"schema_version": TREATMENT_BINDING_SCHEMA_V2}
                    if treatment_version == "v2" else {}))
            binding_attestation = create_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=SCORER,
                signing_key_id=KEY_ID, signer=key.sign)
            response = {"schema_version": PROGRAM_RESPONSE_SCHEMA,
                "task_digest": task_digest, "status": "candidate",
                "candidate_program": task["program"]}
            runner = {
                "schema_version":
                    "sentientos.boolean_procedure_cycle_treatment_output:v1",
                "action": "propose", "treatment_id": treatment_id,
                "task_digest": task_digest,
                "state_digest": _digest([treatment_id, task_digest, "state"]),
                "status": "qualification_pending",
                "search_status": "candidate_found",
                "program_response": response,
                "proposal_digest": _digest([treatment_id, task_digest, "proposal"]),
                "candidate_program_digest": _digest(task["program"]),
                "candidate_evaluations": 2,
                "candidate_example_evaluations": 4,
                "authority": False,
            }
            all_runner_packets[treatment_id][task_digest] = runner
            all_bindings[treatment_id][task_digest] = binding
            all_attestations[treatment_id][task_digest] = binding_attestation

    close = close_treatment_generation_packet(
        cohort=cohort, generation_index=generation_index,
        runner_packets=all_runner_packets,
        treatment_bindings=all_bindings,
        treatment_binding_attestations=all_attestations,
        protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
        signing_key_id=KEY_ID, public_key=public, signer=key.sign,
        treatment_version=treatment_version)
    return cohort, generation_index, key, public, all_runner_packets, close


def test_treatment_archive_uses_signed_qualification_and_only_qualification_rows():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    archive = build_cycle_treatment_procedure_archive(
        cohort=cohort, generation_index=generation_index,
        treatment_id="stitch_abstraction", close_packet=close,
        runner_packets=runner_packets["stitch_abstraction"],
        protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
        signing_key_id=KEY_ID, oracle_public_key=public)

    assert len(archive["procedures"]) == 6
    assert all(skill["qualification_status"] == "target_validated"
        for skill in archive["procedures"])
    assert close["close_receipt"]["close_digest"] in \
        archive["source_artifact_digests"]
    assert close["packet_digest"] in archive["source_artifact_digests"]
    assert all(receipt["validation_count"] == 2
        for skill in archive["procedures"]
        for receipt in skill["qualification_receipts"])

    tasks = cohort["generations"][generation_index][
        "tasks_by_condition"][TREATMENT_ARM_CONDITION["stitch_abstraction"]]
    qualification_inputs = {task["recurrence_context_id"]: {
        probe["input"] for probe in task["probe_rows"]
        if probe["role"] == "qualification"} for task in tasks}
    for skill in archive["procedures"]:
        receipt = skill["qualification_receipts"][0]
        assert {receipt["validation_rows"][index]["input"]
            for index in range(receipt["validation_count"])} == \
            qualification_inputs[skill["recurrence_context_id"]]


def test_treatment_archive_rejects_response_changed_after_signed_close():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    responses = dict(runner_packets["stitch_abstraction"])
    task_digest = next(iter(responses))
    changed = dict(responses[task_digest])
    response = dict(changed["program_response"])
    response["candidate_program"] = [{"op": "boolean_not"}]
    changed["program_response"] = response
    responses[task_digest] = changed

    with pytest.raises(CycleTreatmentArchiveError,
            match="cycle_treatment_archive_runner_packet_invalid"):
        build_cycle_treatment_procedure_archive(
            cohort=cohort, generation_index=generation_index,
            treatment_id="stitch_abstraction", close_packet=close,
            runner_packets=responses, protocol_digest=PROTOCOL,
            scorer_software_digest=SCORER, signing_key_id=KEY_ID,
            oracle_public_key=public)


def test_generation_archive_extension_retains_old_procedures_and_lineage():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    generation_archive = build_cycle_treatment_procedure_archive(
        cohort=cohort, generation_index=generation_index,
        treatment_id="stitch_abstraction", close_packet=close,
        runner_packets=runner_packets["stitch_abstraction"],
        protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
        signing_key_id=KEY_ID, oracle_public_key=public)
    context = "ctx_" + "9" * 64
    candidate = build_experimental_procedure(
        skill_id="seed-source-qualified", task_family_id="seed-family",
        input_type="text", output_type="boolean",
        program=[{"op": "text_contains_literal", "value": "seed-marker"}],
        source_bindings=[{"source_id": "seed-source-score",
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=context)
    receipt = validate_experimental_procedure(skill=candidate,
        acquisition_examples=[{"input": "seed-marker", "expected_output": True,
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "prefix seed-marker", "expected_output": True,
                "recurrence_context_id": context},
            {"input": "unrelated", "expected_output": False,
                "recurrence_context_id": context},
        ])
    seed = build_target_validated_procedure_from_skill(
        skill=candidate, validation_receipt=receipt,
        skill_id="seed-source-qualified-v1")
    prior_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[seed],
        source_protocol_digest=PROTOCOL)

    extended, extension = extend_cycle_procedure_archive(
        prior_archive=prior_archive, generation_archive=generation_archive,
        source_protocol_digest=PROTOCOL)

    assert extended["version"] == 2
    assert len(extended["procedures"]) == 7
    assert seed["skill_digest"] in {
        skill["skill_digest"] for skill in extended["procedures"]}
    assert prior_archive["archive_digest"] in extended[
        "source_artifact_digests"]
    assert generation_archive["archive_digest"] in extended[
        "source_artifact_digests"]
    assert extension["retained_skill_digests"] == [seed["skill_digest"]]
    assert extension["added_skill_digests"] == sorted(
        skill["skill_digest"] for skill in generation_archive["procedures"])


def test_static_and_cumulative_inventories_share_archive_but_not_candidates():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    generation_archive = build_cycle_treatment_procedure_archive(
        cohort=cohort, generation_index=generation_index,
        treatment_id="retained_procedure", close_packet=close,
        runner_packets=runner_packets["retained_procedure"],
        protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
        signing_key_id=KEY_ID, oracle_public_key=public)
    seed_skill = _qualified_seed_procedure()
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[seed_skill],
        source_protocol_digest=PROTOCOL)
    cumulative_archive, _ = extend_cycle_procedure_archive(
        prior_archive=seed_archive, generation_archive=generation_archive,
        source_protocol_digest=PROTOCOL)

    static_inventory, cumulative_inventory, pair = (
        build_cycle_procedure_inventory_pair(seed_archive=seed_archive,
            cumulative_archive=cumulative_archive, input_type="text",
            output_type="boolean"))

    static_checked = verify_cycle_library_candidate_inventory(
        inventory=static_inventory,
        expected_archive_digest=cumulative_archive["archive_digest"],
        input_type="text", output_type="boolean")
    cumulative_checked = verify_cycle_library_candidate_inventory(
        inventory=cumulative_inventory,
        expected_archive_digest=cumulative_archive["archive_digest"],
        input_type="text", output_type="boolean")
    seed_ids = [seed_skill["skill_id"]]
    assert static_checked["procedure_archive_digest"] == \
        cumulative_checked["procedure_archive_digest"] == \
        cumulative_archive["archive_digest"]
    assert [row["source_skill_id"] for row in static_checked["candidates"]] == \
        seed_ids
    assert len(cumulative_checked["candidates"]) == 7
    assert pair["static_source_skill_ids"] == seed_ids
    assert pair["cumulative_source_skill_ids"] == sorted(
        row["source_skill_id"] for row in cumulative_checked["candidates"])
    assert pair["qualification_inherited"] is False
    assert pair["answer_values_recorded"] is False
    assert pair["authority"] is False
    assert pair["archive_advanced"] is True
    assert pair["procedures_added"] == 6
    assert pair["candidate_growth"] == 6
    assert pair["growth_observed"] is True
    assert pair["pair_digest"] == _digest({key: value
        for key, value in pair.items() if key != "pair_digest"})


def test_inventory_pair_rejects_archive_without_seed_lineage():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    generation_archive = build_cycle_treatment_procedure_archive(
        cohort=cohort, generation_index=generation_index,
        treatment_id="retained_procedure", close_packet=close,
        runner_packets=runner_packets["retained_procedure"],
        protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
        signing_key_id=KEY_ID, oracle_public_key=public)
    seed_skill = _qualified_seed_procedure()
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[seed_skill],
        source_protocol_digest=PROTOCOL)

    with pytest.raises(CycleTreatmentArchiveError,
            match="cycle_treatment_archive_inventory_pair_lineage_invalid"):
        build_cycle_procedure_inventory_pair(seed_archive=seed_archive,
            cumulative_archive=generation_archive, input_type="text",
            output_type="boolean")


def test_inventory_pair_preserves_zero_growth_as_matched_null_result():
    seed_skill = _qualified_seed_procedure()
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[seed_skill],
        source_protocol_digest=PROTOCOL)

    static_inventory, cumulative_inventory, pair = (
        build_cycle_procedure_inventory_pair(seed_archive=seed_archive,
            cumulative_archive=seed_archive, input_type="text",
            output_type="boolean"))

    assert [row["source_skill_id"] for row in static_inventory[
        "candidates"]] == [seed_skill["skill_id"]]
    assert [row["source_skill_id"] for row in cumulative_inventory[
        "candidates"]] == [seed_skill["skill_id"]]
    assert pair["archive_advanced"] is False
    assert pair["procedures_added"] == 0
    assert pair["candidate_growth"] == 0
    assert pair["growth_observed"] is False


def test_cumulative_generation_material_chains_two_closed_generations():
    seed_skill = _qualified_seed_procedure()
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[seed_skill],
        source_protocol_digest=PROTOCOL)
    cumulative = seed_archive
    receipts = []

    for generation_index in (1, 2):
        cohort, _, _, public, runner_packets, close = _closed_generation(
            generation_index, cumulative["archive_digest"], "v2")
        cumulative, static_inventory, cumulative_inventory, receipt = (
            build_cycle_cumulative_generation_material(
                seed_archive=seed_archive,
                prior_cumulative_archive=cumulative, cohort=cohort,
                generation_index=generation_index, close_packet=close,
                runner_packets=runner_packets["retained_cumulative"],
                protocol_digest=PROTOCOL,
                scorer_software_digest=SCORER, signing_key_id=KEY_ID,
                oracle_public_key=public, treatment_version="v2"))
        assert static_inventory["procedure_archive_digest"] == \
            cumulative_inventory["procedure_archive_digest"] == \
            cumulative["archive_digest"]
        assert [row["source_skill_id"] for row in
            static_inventory["candidates"]] == [seed_skill["skill_id"]]
        assert len(cumulative_inventory["candidates"]) == \
            1 + 6 * (len(receipts) + 1)
        assert receipt["generation_index"] == generation_index
        assert receipt["qualified_procedure_count"] == 6
        assert receipt["archive_advanced"] is True
        assert receipt["candidate_growth"] == 6 * (len(receipts) + 1)
        assert receipt["answer_values_recorded"] is False
        assert receipt["authority"] is False
        assert receipt["material_digest"] == _digest({
            key: value for key, value in receipt.items()
            if key != "material_digest"})
        receipts.append(receipt)

    assert receipts[1]["prior_cumulative_archive_digest"] == \
        receipts[0]["cumulative_archive_digest"]


def test_cumulative_generation_material_rejects_unbound_prior_archive():
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation())
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[_qualified_seed_procedure()],
        source_protocol_digest=PROTOCOL)

    with pytest.raises(CycleTreatmentArchiveError,
            match="cycle_treatment_archive_generation_binding_invalid"):
        build_cycle_cumulative_generation_material(
            seed_archive=seed_archive, prior_cumulative_archive=seed_archive,
            cohort=cohort, generation_index=generation_index,
            close_packet=close,
            runner_packets=runner_packets["retained_procedure"],
            protocol_digest=PROTOCOL,
            scorer_software_digest=SCORER, signing_key_id=KEY_ID,
            oracle_public_key=public)


def test_cumulative_generation_material_preserves_no_qualified_null(
        monkeypatch):
    seed_archive = build_experimental_procedure_archive(
        archive_id="seed-archive", procedures=[_qualified_seed_procedure()],
        source_protocol_digest=PROTOCOL)
    cohort, generation_index, _, public, runner_packets, close = (
        _closed_generation(1, seed_archive["archive_digest"]))

    def no_qualified_generation(**_kwargs):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_no_qualified_candidates")

    monkeypatch.setattr(
        "tools.prepare_boolean_procedure_cycle_treatment_archive."
        "build_cycle_treatment_procedure_archive", no_qualified_generation)
    cumulative, static_inventory, cumulative_inventory, receipt = (
        build_cycle_cumulative_generation_material(
            seed_archive=seed_archive, prior_cumulative_archive=seed_archive,
            cohort=cohort, generation_index=generation_index,
            close_packet=close,
            runner_packets=runner_packets["retained_procedure"],
            protocol_digest=PROTOCOL, scorer_software_digest=SCORER,
            signing_key_id=KEY_ID, oracle_public_key=public))

    assert cumulative["archive_digest"] == seed_archive["archive_digest"]
    assert [row["source_skill_id"] for row in
        static_inventory["candidates"]] == [row["source_skill_id"] for row in
            cumulative_inventory["candidates"]]
    assert receipt["generation_archive_digest"] is None
    assert receipt["extension_digest"] is None
    assert receipt["qualified_procedure_count"] == 0
    assert receipt["archive_advanced"] is False
    assert receipt["candidate_growth"] == 0


def _qualified_seed_procedure():
    context = "ctx_" + "8" * 64
    candidate = build_experimental_procedure(
        skill_id="seed-source-qualified", task_family_id="seed-family",
        input_type="text", output_type="boolean",
        program=[{"op": "text_contains_literal", "value": "seed-marker"}],
        source_bindings=[{"source_id": "seed-source-score",
            "source_digest": "sha256:" + "f" * 64}],
        recurrence_context_id=context)
    receipt = validate_experimental_procedure(skill=candidate,
        acquisition_examples=[{"input": "seed-marker", "expected_output": True,
            "recurrence_context_id": context}],
        validation_examples=[
            {"input": "prefix seed-marker", "expected_output": True,
                "recurrence_context_id": context},
            {"input": "unrelated", "expected_output": False,
                "recurrence_context_id": context},
        ])
    return build_target_validated_procedure_from_skill(
        skill=candidate, validation_receipt=receipt,
        skill_id="seed-source-qualified-v1")
