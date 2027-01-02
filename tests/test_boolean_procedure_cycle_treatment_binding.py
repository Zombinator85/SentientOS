from __future__ import annotations

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    TREATMENT_BINDING_SCHEMA_V5,
    TREATMENT_BINDING_SCHEMA_V6,
    TREATMENT_BINDING_SCHEMA_V2,
    CycleTreatmentBindingError,
    build_cycle_treatment_binding,
    create_cycle_treatment_attestation,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)

DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64


def _binding(treatment_id: str, material: str | None = None,
        schema_version: str | None = None):
    return build_cycle_treatment_binding(
        treatment_id=treatment_id,
        task_digest=DIGEST_A,
        protocol_digest=DIGEST_B,
        source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        authorized_material_digest=material,
        **({"schema_version": schema_version}
            if schema_version is not None else {}))


@pytest.mark.parametrize("treatment,material", [
    ("primitive", None),
    ("retained_procedure", DIGEST_A),
    ("stitch_abstraction", DIGEST_B),
])
def test_treatment_binding_round_trips_closed_packet(treatment, material):
    binding = _binding(treatment, material)
    assert verify_cycle_treatment_binding(binding=binding) == binding
    assert binding["answer_values_recorded"] is False
    assert binding["heldout_answers_accessed"] is False
    assert binding["authority"] is False


@pytest.mark.parametrize("treatment,material", [
    ("primitive", DIGEST_A),
    ("retained_procedure", None),
    ("stitch_abstraction", None),
])
def test_treatment_requires_exact_authorized_material_pair(treatment, material):
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_input_invalid"):
        _binding(treatment, material)




@pytest.mark.parametrize("treatment,cache_mode", [
    ("primitive", "not_applicable"),
    ("failure_conflict_cached", "cached"),
    ("failure_conflict_uncached", "uncached"),
])
def test_v6_cache_ablation_binding_pins_cache_mode(treatment, cache_mode):
    binding = _binding(treatment, schema_version=TREATMENT_BINDING_SCHEMA_V6)
    assert binding["failure_conflict_noop_cache_mode"] == cache_mode
    assert verify_cycle_treatment_binding(binding=binding) == binding
    changed = {**binding, "failure_conflict_noop_cache_mode": "cached"}
    if cache_mode != "cached":
        with pytest.raises(CycleTreatmentBindingError,
                match="cycle_treatment_binding_invalid"):
            verify_cycle_treatment_binding(binding=changed)

def test_treatment_binding_rejects_tampering_and_extra_fields():
    binding = _binding("stitch_abstraction", DIGEST_C)
    changed = {**binding, "authorized_material_digest": DIGEST_A}
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_invalid"):
        verify_cycle_treatment_binding(binding=changed)
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_invalid"):
        verify_cycle_treatment_binding(binding={**binding, "answers": []})


def test_treatment_binding_rejects_non_string_treatment_id():
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_input_invalid"):
        build_cycle_treatment_binding(
            treatment_id=[], task_digest=DIGEST_A,
            protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
            search_implementation_digest=DIGEST_A,
            max_candidate_evaluations=100)


@pytest.mark.parametrize("budget", [True, 0, 5_000_001])
def test_treatment_binding_rejects_invalid_candidate_budget(budget):
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_input_invalid"):
        build_cycle_treatment_binding(
            treatment_id="primitive", task_digest=DIGEST_A,
            protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
            search_implementation_digest=DIGEST_A,
            max_candidate_evaluations=budget)


def test_custodian_attestation_binds_exact_treatment_packet():
    binding = _binding("stitch_abstraction", DIGEST_C)
    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="pilot-custodian", signer=key.sign)
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="pilot-custodian", public_key=public_key,
        attestation=attestation)
    other_treatment = _binding("retained_procedure", DIGEST_C)
    assert not verify_cycle_treatment_attestation(
        binding=other_treatment, scorer_software_digest=DIGEST_B,
        signing_key_id="pilot-custodian", public_key=public_key,
        attestation=attestation)
    assert not verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_A,
        signing_key_id="pilot-custodian", public_key=public_key,
        attestation=attestation)


@pytest.mark.parametrize("treatment,material", [
    ("primitive", None),
    ("retained_static", DIGEST_A),
    ("retained_cumulative", DIGEST_B),
])
def test_v2_binding_and_attestation_are_versioned_and_isolated(
        treatment, material):
    binding = build_cycle_treatment_binding(
        treatment_id=treatment, task_digest=DIGEST_A,
        protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        authorized_material_digest=material,
        schema_version=TREATMENT_BINDING_SCHEMA_V2)
    assert binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V2
    assert verify_cycle_treatment_binding(binding=binding) == binding

    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="pilot-v2-custodian", signer=key.sign)
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="pilot-v2-custodian", public_key=public_key,
        attestation=attestation)


def test_v1_binding_contract_does_not_accept_v2_treatment_ids():
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_input_invalid"):
        _binding("retained_cumulative", DIGEST_A)


@pytest.mark.parametrize("treatment", ["primitive", "failure_conflict"])
def test_v3_failure_conflict_binding_is_signed_and_has_no_extra_material(
        treatment):
    binding = build_cycle_treatment_binding(
        treatment_id=treatment, task_digest=DIGEST_A,
        protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        schema_version=TREATMENT_BINDING_SCHEMA_V3)
    assert binding["schema_version"] == TREATMENT_BINDING_SCHEMA_V3
    assert binding["authorized_material_digest"] is None
    assert verify_cycle_treatment_binding(binding=binding) == binding

    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="failure-conflict-custodian", signer=key.sign)
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="failure-conflict-custodian", public_key=public_key,
        attestation=attestation)


def test_v3_binding_rejects_library_material():
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_input_invalid"):
        build_cycle_treatment_binding(
            treatment_id="failure_conflict", task_digest=DIGEST_A,
            protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
            search_implementation_digest=DIGEST_A,
            max_candidate_evaluations=100,
            authorized_material_digest=DIGEST_C,
            schema_version=TREATMENT_BINDING_SCHEMA_V3)


def test_v4_fail_fast_mode_is_signed_and_cannot_be_relabelled():
    binding = build_cycle_treatment_binding(
        treatment_id="fail_fast", task_digest=DIGEST_A,
        protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        schema_version=TREATMENT_BINDING_SCHEMA_V4)
    assert binding["support_evaluation_mode"] == "fail_fast"
    assert verify_cycle_treatment_binding(binding=binding) == binding
    relabelled = {**binding, "support_evaluation_mode": "full"}
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_invalid"):
        verify_cycle_treatment_binding(binding=relabelled)

    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="fail-fast-custodian", signer=key.sign)
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="fail-fast-custodian", public_key=public_key,
        attestation=attestation)


@pytest.mark.parametrize("treatment,expected_support,expected_prefix", [
    ("primitive", "full", "none"),
    ("fail_fast", "fail_fast", "none"),
    ("shared_prefix", "fail_fast", "shared_exact_prefix"),
])
def test_v5_binding_signs_exact_support_and_prefix_modes(
        treatment, expected_support, expected_prefix):
    binding = build_cycle_treatment_binding(
        treatment_id=treatment, task_digest=DIGEST_A,
        protocol_digest=DIGEST_B, source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        schema_version=TREATMENT_BINDING_SCHEMA_V5)
    assert binding["support_evaluation_mode"] == expected_support
    assert binding["prefix_execution_mode"] == expected_prefix
    assert verify_cycle_treatment_binding(binding=binding) == binding
    changed = {**binding, "prefix_execution_mode": (
        "none" if expected_prefix == "shared_exact_prefix" else
        "shared_exact_prefix")}
    with pytest.raises(CycleTreatmentBindingError,
            match="cycle_treatment_binding_invalid"):
        verify_cycle_treatment_binding(binding=changed)

    key = Ed25519PrivateKey.generate()
    public_key = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="shared-prefix-custodian", signer=key.sign)
    assert verify_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=DIGEST_B,
        signing_key_id="shared-prefix-custodian", public_key=public_key,
        attestation=attestation)
