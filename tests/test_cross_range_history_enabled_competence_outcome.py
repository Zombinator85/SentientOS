import pytest

from work.verify_cross_range_history_enabled_competence_outcome import (
    CONDITIONS,
    _verified_process_restart_digest,
)


def _source_bindings():
    return [
        {"record_id": "devrec-" + "1" * 24,
            "source_run_id": "rootless-cognition-cycle-" + "1" * 20,
            "process_instance_digest": "a" * 64},
        {"record_id": "devrec-" + "2" * 24,
            "source_run_id": "rootless-cognition-cycle-" + "2" * 20,
            "process_instance_digest": "b" * 64},
    ]


def test_process_restart_verification_requires_distinct_source_and_target():
    target = {condition: "c" * 64 for condition in CONDITIONS}
    assert _verified_process_restart_digest(_source_bindings(), target) == "c" * 64


@pytest.mark.parametrize("target_digest", ["a" * 64, "b" * 64])
def test_process_restart_verification_rejects_source_process_reuse(target_digest):
    target = {condition: target_digest for condition in CONDITIONS}
    with pytest.raises(ValueError, match="cross_range_process_restart_boundary_invalid"):
        _verified_process_restart_digest(_source_bindings(), target)


def test_process_restart_verification_rejects_condition_process_mismatch():
    target = {condition: "c" * 64 for condition in CONDITIONS}
    target["history_restored"] = "d" * 64
    with pytest.raises(ValueError, match="cross_range_process_restart_boundary_invalid"):
        _verified_process_restart_digest(_source_bindings(), target)
