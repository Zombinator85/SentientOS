from __future__ import annotations

import pytest

from work.context_bound_experimental_execution import (
    PLAN_SCHEMA,
    PROBE_COUNT,
    SCOPE,
    _validate_plan,
    _probe_vector,
)

pytestmark = pytest.mark.no_legacy_skip


def test_probe_vector_accepts_unique_integer_inputs() -> None:
    probes = list(range(PROBE_COUNT))

    assert _probe_vector(probes, label="invalid") == probes


@pytest.mark.parametrize("probes", [
    "012345678901",
    b"012345678901",
    tuple(range(PROBE_COUNT - 1)),
    tuple(range(PROBE_COUNT + 1)),
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10),
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, True),
])
def test_probe_vector_rejects_malformed_or_duplicate_inputs(probes: object) -> None:
    with pytest.raises(ValueError, match="probe_vector_invalid"):
        _probe_vector(probes, label="probe_vector_invalid")


def _minimal_plan_posture() -> dict[str, object]:
    return {
        "schema_version": PLAN_SCHEMA,
        "status": "owner_reverified_target_execution_plan_issued",
        "scope": SCOPE,
        "candidate_authority": False,
        "resident_integration": False,
        "production_execution_authority": False,
        "target_scoring_keys_read": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
    }


@pytest.mark.parametrize("field,value", [
    ("schema_version", "unknown"),
    ("status", "issued_without_owner_reverification"),
    ("scope", "resident_execution"),
    ("candidate_authority", True),
    ("resident_integration", True),
    ("production_execution_authority", True),
    ("target_scoring_keys_read", True),
    ("target_heldout_outputs_read", True),
    ("model_inference_performed", True),
])
def test_plan_validator_rejects_invalid_scope_or_authority_posture(
        field: str, value: object) -> None:
    plan = _minimal_plan_posture()
    plan[field] = value

    with pytest.raises(ValueError, match="experimental_execution_plan_invalid"):
        _validate_plan(plan=plan, candidate={}, target_request={},
            executor_source_sha256="0" * 64,
            interpreter_source_sha256="0" * 64)
