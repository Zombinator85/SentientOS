from __future__ import annotations

import pytest

from tools.cognition_cycle_custodian_action import (
    CognitionCycleCustodianActionError,
    _execute,
    _check_request,
)


pytestmark = pytest.mark.no_legacy_skip


def test_custodian_action_accepts_only_exact_source_preparation_fields():
    request = {
        "action": "prepare_source",
        "source_design_digest": "sha256:" + "a" * 64,
        "protocol_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
    }

    assert _check_request(request=request) == "prepare_source"

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_fields_invalid"):
        _check_request(request={**request, "private_answer_path": "/tmp/key"})


def test_custodian_action_rejects_invalid_public_key_material():
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_public_key_invalid"):
        _check_request(request={"action": "build_archive",
            "oracle_public_key_hex": "not-a-public-key"})


def test_custodian_action_binds_bounded_confirmatory_task_count():
    request = {
        "action": "prepare_confirmatory",
        "cycle_design_digest": "sha256:" + "a" * 64,
        "seed_design_digest": "sha256:" + "b" * 64,
        "protocol_digest": "sha256:" + "c" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "oracle_public_key_hex": "d" * 64,
        "target_tasks_per_generation": 6,
        "target_family": "text-procedure-v1",
    }

    assert _check_request(request=request) == "prepare_confirmatory"

    for count in (1, 17, True, 2.0):
        with pytest.raises(CognitionCycleCustodianActionError,
                match="cycle_custodian_target_task_count_invalid"):
            _check_request(request={**request,
                "target_tasks_per_generation": count})


def test_custodian_action_passes_frozen_task_count_to_cohort_builder(
        monkeypatch):
    observed = {}

    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False}

    from tools import prepare_cognition_cycle_frozen_cohorts
    monkeypatch.setattr(prepare_cognition_cycle_frozen_cohorts,
        "prepare_and_freeze_cycle_cohorts", prepare)
    request = {"action": "prepare_confirmatory",
        "cycle_design_digest": "sha256:" + "a" * 64,
        "seed_design_digest": "sha256:" + "b" * 64,
        "protocol_digest": "sha256:" + "c" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "oracle_public_key_hex": "d" * 64,
        "target_tasks_per_generation": 6,
        "target_family": "text-procedure-v1"}

    assert _execute(request=request,
        action=_check_request(request=request)) == {"authority": False}
    assert observed["target_tasks_per_generation"] == 6
    assert observed["target_family"] == "text-procedure-v1"


def test_custodian_action_accepts_typed_sequence_family_only_at_fixed_size():
    request = {
        "action": "prepare_confirmatory",
        "cycle_design_digest": "sha256:" + "a" * 64,
        "seed_design_digest": "sha256:" + "b" * 64,
        "protocol_digest": "sha256:" + "c" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "oracle_public_key_hex": "d" * 64,
        "target_tasks_per_generation": 2,
        "target_family": "sequence-procedure-typed-v1",
    }

    assert _check_request(request=request) == "prepare_confirmatory"
    for invalid in ("unknown-family", "sequence-procedure-typed-v1-v2"):
        with pytest.raises(CognitionCycleCustodianActionError,
                match="cycle_custodian_target_family_invalid"):
            _check_request(request={**request, "target_family": invalid})
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_target_family_invalid"):
        _check_request(request={**request, "target_tasks_per_generation": 3})


def test_custodian_action_rejects_unknown_action_and_wrong_digest():
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_fields_invalid"):
        _check_request(request={"action": "execute_shell"})

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_digest_invalid"):
        _check_request(request={"action": "prepare_source",
            "source_design_digest": "sha256:short",
            "protocol_digest": "sha256:" + "b" * 64,
            "signing_key_id": "cycle-oracle-0123456789abcdef"})


def test_custodian_action_routes_binary_history_baseline_freeze(monkeypatch):
    observed = {}

    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False, "answer_values_recorded": False}

    from tools import prepare_binary_policy_history_baseline
    monkeypatch.setattr(prepare_binary_policy_history_baseline,
        "prepare_and_freeze_binary_history_baseline", prepare)
    request = {"action": "prepare_binary_history_baseline",
        "protocol_digest": "sha256:" + "a" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "bundle_name": "binary-history-baseline-bundle-0123456789abcdef.json"}

    assert _check_request(request=request) == "prepare_binary_history_baseline"
    assert _execute(request=request,
        action="prepare_binary_history_baseline")["authority"] is False
    assert observed == {"protocol_digest": "sha256:" + "a" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "bundle_name": "binary-history-baseline-bundle-0123456789abcdef.json"}
