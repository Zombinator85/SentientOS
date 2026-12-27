from __future__ import annotations

import pytest

from tools.boolean_procedure_cycle_treatment_binding import (
    CycleTreatmentBindingError,
    build_cycle_treatment_binding,
    verify_cycle_treatment_binding,
)

DIGEST_A = "sha256:" + "a" * 64
DIGEST_B = "sha256:" + "b" * 64
DIGEST_C = "sha256:" + "c" * 64


def _binding(treatment_id: str, material: str | None = None):
    return build_cycle_treatment_binding(
        treatment_id=treatment_id,
        task_digest=DIGEST_A,
        protocol_digest=DIGEST_B,
        source_archive_digest=DIGEST_C,
        search_implementation_digest=DIGEST_A,
        max_candidate_evaluations=100,
        authorized_material_digest=material)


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
