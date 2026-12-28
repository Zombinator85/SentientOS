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


def test_custodian_validates_optional_text_depth_schedule():
    request = {"action": "prepare_confirmatory",
        "cycle_design_digest": "sha256:" + "a" * 64,
        "seed_design_digest": "sha256:" + "b" * 64,
        "protocol_digest": "sha256:" + "c" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "oracle_public_key_hex": "d" * 64,
        "target_tasks_per_generation": 2,
        "target_family": "text-procedure-v1",
        "target_depths_by_generation": [2, 2, 2]}
    assert _check_request(request=request) == "prepare_confirmatory"
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_target_depth_schedule_invalid"):
        _check_request(request={**request,
            "target_depths_by_generation": [1, 2]})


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
        "target_family": "text-procedure-v1",
        "target_depths_by_generation": [2, 2, 2]}

    assert _execute(request=request,
        action=_check_request(request=request)) == {"authority": False}
    assert observed["target_tasks_per_generation"] == 6
    assert observed["target_family"] == "text-procedure-v1"
    assert observed["target_depths_by_generation"] == [2, 2, 2]


def test_custodian_binds_external_evidence_to_sequence_freeze(monkeypatch):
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
        "target_tasks_per_generation": 2,
        "target_family": "sequence-procedure-typed-v1",
        "external_source_evidence_digest": "sha256:" + "e" * 64}

    assert _check_request(request=request) == "prepare_confirmatory"
    assert _execute(request=request,
        action="prepare_confirmatory") == {"authority": False}
    assert observed["external_source_evidence_digest"] == (
        request["external_source_evidence_digest"])
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_external_source_target_family_invalid"):
        _check_request(request={**request, "target_family": "text-procedure-v1"})


def test_custodian_action_accepts_supported_typed_sequence_sizes():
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
    assert _check_request(request={**request,
        "target_tasks_per_generation": 6}) == "prepare_confirmatory"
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


def test_custodian_action_allows_only_fixed_external_source_verification(
        monkeypatch):
    import tools.cognition_cycle_custodian_action as custodian_action

    expected = {"schema_version": "sentientos.typed_sequence_external_source_evidence:v1",
        "evidence_digest": "sha256:" + "a" * 64,
        "candidate_count": 16, "authority": False}
    monkeypatch.setattr(custodian_action, "_verify_external_source",
        lambda: expected)
    request = {"action": "verify_external_source"}

    assert _check_request(request=request) == "verify_external_source"
    assert _execute(request=request,
        action="verify_external_source") == expected
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_fields_invalid"):
        _check_request(request={**request, "bundle_path": "/tmp/source"})


def test_external_source_import_is_bound_to_evidence_and_sequence_family(
        monkeypatch):
    import tools.cognition_cycle_custodian_action as custodian_action

    request = {"action": "import_external_source",
        "expected_evidence_digest": "sha256:" + "e" * 64,
        "target_family": "sequence-procedure-typed-v1"}
    expected = {"status": "verified_external_source_archive_published",
        "evidence_digest": request["expected_evidence_digest"],
        "authority": False}
    observed = {}

    def import_source(*, request):
        observed.update(request)
        return expected

    monkeypatch.setattr(custodian_action, "_import_external_source",
        import_source)
    assert _check_request(request=request) == "import_external_source"
    assert _execute(request=request,
        action="import_external_source") == expected
    assert observed == request

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_external_source_target_family_invalid"):
        _check_request(request={**request, "target_family": "text-procedure-v1"})


def test_custodian_publishes_only_requested_typed_inventory(monkeypatch):
    import tools.cognition_cycle_custodian_action as custodian_action

    observed = {}

    def prepare(*, output_type):
        observed["output_type"] = output_type
        return {"status": "answer_free_library_inventory_published",
            "output_type": output_type, "authority": False}

    monkeypatch.setattr(custodian_action, "_prepare_library_inventory",
        prepare)
    request = {"action": "publish_library_inventory", "output_type": "text"}
    assert _check_request(request=request) == "publish_library_inventory"
    assert _execute(request=request,
        action="publish_library_inventory")["output_type"] == "text"
    assert observed == {"output_type": "text"}


def test_custodian_routes_stitch_template_publication_without_template_data(
        monkeypatch, capsys):
    import json
    from tools import prepare_stitch_program_template_inventory

    expected = {"status": "stitch_template_inventory_published",
        "source_archive_digest": "sha256:" + "a" * 64,
        "source_result_digest": "sha256:" + "b" * 64,
        "inventory_digest": "sha256:" + "c" * 64,
        "source_procedure_count": 6, "template_count": 2,
        "stitch_version": "0.1.29", "iterations_requested": 1,
        "max_arity": 3, "all_source_round_trips_verified": True,
        "qualification_inherited": False,
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "inventory_file_published": "stitch-template-inventory-"
            + "a" * 64 + ".json", "model_inference": False,
        "cuda_used": False, "authority": False}

    def publish(args):
        assert args == ["--publish"]
        print(json.dumps(expected))
        return 0

    monkeypatch.setattr(prepare_stitch_program_template_inventory,
        "main", publish)
    request = {"action": "publish_stitch_templates"}

    assert _check_request(request=request) == "publish_stitch_templates"
    assert _execute(request=request,
        action="publish_stitch_templates") == expected
    assert capsys.readouterr().out == ""


def test_stitch_inventory_private_name_binds_exact_archive_digest():
    from tools.prepare_stitch_program_template_inventory import (
        stitch_inventory_name,
    )

    digest = "sha256:" + "a" * 64
    assert stitch_inventory_name(archive_digest=digest) == (
        "stitch-template-inventory-" + "a" * 64 + ".json")
    with pytest.raises(ValueError,
            match="stitch_template_inventory_archive_digest_invalid"):
        stitch_inventory_name(archive_digest="sha256:short")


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
