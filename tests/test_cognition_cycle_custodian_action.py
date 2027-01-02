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


def test_custodian_action_validates_and_passes_source_profile_schedule(
        monkeypatch):
    request = {"action": "prepare_source",
        "source_design_digest": "sha256:" + "a" * 64,
        "protocol_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "operator_profile_ids_by_generation": [None,
            "conditional-modulo3", "double-conditional-modulo3"]}
    assert _check_request(request=request) == "prepare_source"

    observed = {}
    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False}
    from tools import prepare_cognition_cycle_frozen_cohorts
    monkeypatch.setattr(prepare_cognition_cycle_frozen_cohorts,
        "prepare_and_freeze_source_cycle_cohort", prepare)
    assert _execute(request=request, action="prepare_source") == {
        "authority": False}
    assert observed["operator_profile_ids_by_generation"] == request[
        "operator_profile_ids_by_generation"]

    for schedule in ([None, "double-conditional-modulo3",
            "double-conditional-modulo3"],
            [None, "conditional-modulo3"]):
        with pytest.raises(CognitionCycleCustodianActionError,
                match="cycle_custodian_source_profile_schedule_invalid"):
            _check_request(request={**request,
                "operator_profile_ids_by_generation": schedule})


def test_custodian_action_bounds_v2_generation_material_inputs():
    request = {"action": "build_procedure_history_generation_material",
        "generation_index": 0,
        "cohort_digest": "sha256:" + "a" * 64,
        "source_archive_digest": "sha256:" + "b" * 64,
        "prior_cumulative_archive_digest": "sha256:" + "b" * 64,
        "prior_archive_name": "qualified-source-archive.json",
        "close_result_name":
            "cycle-score-procedure-history-v2-g0-close.result.json",
        "protocol_digest": "sha256:" + "c" * 64,
        "scorer_software_digest": "sha256:" + "d" * 64,
        "signing_key_id": "cycle-oracle-test",
        "oracle_public_key_hex": "e" * 64,
        "runner_packets": {"sha256:" + "f" * 64: {
            "schema_version": "sentientos.boolean_procedure_cycle_"
                "treatment_output:v1"}}}
    assert _check_request(request=request) == (
        "build_procedure_history_generation_material")
    packets = {"sha256:" + f"{index:064x}": {
        "schema_version": "sentientos.boolean_procedure_cycle_"
            "treatment_output:v1"} for index in range(134)}
    assert _check_request(request={**request,
        "runner_packets": packets}) == (
            "build_procedure_history_generation_material")
    with pytest.raises(ValueError,
            match="cycle_custodian_procedure_history_material_invalid"):
        _check_request(request={**request, "runner_packets": {
            **packets, "sha256:" + "f" * 64: {
                "schema_version": "sentientos.boolean_procedure_cycle_"
                    "treatment_output:v1"}}})
    with pytest.raises(ValueError,
            match="cycle_custodian_procedure_history_material_invalid"):
        _check_request(request={**request, "generation_index": 3})
    with pytest.raises(ValueError,
            match="cycle_custodian_procedure_history_material_invalid"):
        _check_request(request={**request,
            "close_result_name": "answers.json"})
    with pytest.raises(ValueError,
            match="cycle_custodian_procedure_history_material_invalid"):
        _check_request(request={**request,
            "prior_archive_name": "../qualified-source-archive.json"})


def test_custodian_action_projects_and_persists_v2_generation_material(
        monkeypatch, tmp_path):
    import sentientos.experimental_procedural_skill_archive as archive_module
    import tools.cognition_cycle_custodian_action as action_module
    import tools.prepare_boolean_procedure_cycle_treatment_archive as material_module
    import tools.score_boolean_procedure_cycle_packets as oracle_module

    cohort = {"cohort_id": "fixture-cohort"}
    source_digest = "sha256:" + "a" * 64
    cumulative_digest = "sha256:" + "b" * 64
    receipt_semantic = {"schema_version":
            "sentientos.boolean_procedure_cycle_generation_material:v1",
        "generation_index": 0,
        "seed_archive_digest": source_digest,
        "prior_cumulative_archive_digest": source_digest,
        "cumulative_archive_digest": cumulative_digest,
        "inventory_pair_digest": "sha256:" + "c" * 64,
        "qualified_procedure_count": 1,
        "archive_advanced": True, "candidate_growth": 1,
        "answer_values_recorded": False, "authority": False}
    material_receipt = {**receipt_semantic,
        "material_digest": action_module._digest(receipt_semantic)}
    inventory_static = {"procedure_archive_digest": cumulative_digest,
        "inventory_digest": "sha256:" + "d" * 64,
        "input_type": "text", "output_type": "boolean", "candidates": []}
    inventory_cumulative = {**inventory_static,
        "inventory_digest": "sha256:" + "e" * 64}
    seed_archive = {"archive_digest": source_digest}
    cumulative_archive = {"archive_digest": cumulative_digest}
    persisted = []

    monkeypatch.setattr(action_module, "PRIVATE", tmp_path)
    monkeypatch.setattr(oracle_module, "SCORES", tmp_path)
    monkeypatch.setattr(oracle_module, "_read_json",
        lambda **kwargs: {"cohort_id": cohort["cohort_id"]}
            if kwargs["path"].name == "cohort.json" else {
                "generation_index": 0,
                "cohort_digest": action_module._digest(cohort),
                "protocol_digest": "sha256:" + "f" * 64,
                "scorer_software_digest": "sha256:" + "1" * 64,
                "signing_key_id": "cycle-oracle-test",
                "oracle_public_key_hex": "2" * 64})
    monkeypatch.setattr(archive_module,
        "load_experimental_procedure_archive",
        lambda path: (seed_archive, {"archive_digest": source_digest}))
    monkeypatch.setattr(archive_module,
        "persist_experimental_procedure_archive",
        lambda path, archive: (persisted.append((path.name, archive)) or {
            "archive_digest": archive["archive_digest"],
            "resident_writeback_performed": False}))
    monkeypatch.setattr(material_module,
        "build_cycle_cumulative_generation_material",
        lambda **kwargs: (cumulative_archive, inventory_static,
            inventory_cumulative, material_receipt))
    request = {"action": "build_procedure_history_generation_material",
        "generation_index": 0,
        "cohort_digest": action_module._digest(cohort),
        "source_archive_digest": source_digest,
        "prior_cumulative_archive_digest": source_digest,
        "prior_archive_name": "qualified-source-archive.json",
        "close_result_name":
            "cycle-score-procedure-history-v2-g0-close.result.json",
        "protocol_digest": "sha256:" + "f" * 64,
        "scorer_software_digest": "sha256:" + "1" * 64,
        "signing_key_id": "cycle-oracle-test",
        "oracle_public_key_hex": "2" * 64,
        "runner_packets": {"sha256:" + "3" * 64: {"fixture": True}}}

    result = action_module._execute(request=request,
        action="build_procedure_history_generation_material")

    assert result["material_receipt"] == material_receipt
    assert result["static_inventory"] == inventory_static
    assert result["cumulative_inventory"] == inventory_cumulative
    assert result["archive_name"] == (
        "cycle-procedure-history-v2-g0-" + "b" * 64 + ".json")
    assert persisted == [(result["archive_name"], cumulative_archive)]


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
    assert _check_request(request={**request,
        "target_tasks_per_generation": 134}) == "prepare_confirmatory"

    for count in (1, 135, True, 2.0):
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

    balanced = {**request, "target_tasks_per_generation": 6,
        "target_depths_by_generation": [[1, 1, 2, 2, 3, 3] for _ in range(3)]}
    assert _check_request(request=balanced) == "prepare_confirmatory"
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_target_depth_schedule_invalid"):
        _check_request(request={**balanced,
            "target_depths_by_generation": [[1, 2, 3] for _ in range(3)]})


def test_custodian_validates_and_passes_profile_schedule(monkeypatch):
    request = {"action": "prepare_confirmatory",
        "cycle_design_digest": "sha256:" + "a" * 64,
        "seed_design_digest": "sha256:" + "b" * 64,
        "protocol_digest": "sha256:" + "c" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "oracle_public_key_hex": "d" * 64,
        "target_tasks_per_generation": 2,
        "target_family": "text-procedure-v1",
        "target_profile_ids_by_generation": [
            ["conditional-modulo3"] * 2,
            ["double-conditional-modulo3"] * 2,
            ["double-conditional-modulo3"] * 2]}
    assert _check_request(request=request) == "prepare_confirmatory"
    observed = {}
    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False}
    from tools import prepare_cognition_cycle_frozen_cohorts
    monkeypatch.setattr(prepare_cognition_cycle_frozen_cohorts,
        "prepare_and_freeze_cycle_cohorts", prepare)
    assert _execute(request=request,
        action=_check_request(request=request)) == {"authority": False}
    assert observed["target_profile_ids_by_generation"] == request[
        "target_profile_ids_by_generation"]
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_target_profile_schedule_invalid"):
        _check_request(request={**request,
            "target_profile_ids_by_generation": [
                ["unknown"] * 2, ["unknown"] * 2, ["unknown"] * 2]})
    invalid_schedule = [[[] for _ in range(2)] for _ in range(3)]
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_target_profile_schedule_invalid"):
        _check_request(request={**request,
            "target_profile_ids_by_generation": invalid_schedule})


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
        "target_depths_by_generation": [
            [1, 1, 2, 2, 3, 3] for _ in range(3)]}

    assert _execute(request=request,
        action=_check_request(request=request)) == {"authority": False}
    assert observed["target_tasks_per_generation"] == 6
    assert observed["target_family"] == "text-procedure-v1"
    assert observed["target_depths_by_generation"] == [
        [1, 1, 2, 2, 3, 3] for _ in range(3)]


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


def test_custodian_action_binds_and_routes_failure_conflict_freeze(monkeypatch):
    from tools import prepare_cognition_cycle_frozen_cohorts as frozen
    import tools.cognition_cycle_custodian_action as custodian_action

    plan = frozen.failure_conflict_pilot_protocol_plan(repository_root=".")
    request = {"action": "prepare_failure_conflict_pilot",
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": "cycle-oracle-0123456789abcdef"}
    assert _check_request(request=request) == "prepare_failure_conflict_pilot"

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_failure_conflict_protocol_digest_mismatch"):
        _check_request(request={**request,
            "seed_design_digest": "sha256:" + "f" * 64})

    observed = {}

    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False, "answer_values_recorded": False}

    monkeypatch.setattr(frozen, "prepare_and_freeze_failure_conflict_pilot",
        prepare)
    assert _execute(request=request,
        action="prepare_failure_conflict_pilot")["authority"] is False
    assert observed == {
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "repository_root": __import__("pathlib").Path(
            custodian_action.__file__).resolve().parents[1],
    }


def test_custodian_action_binds_and_routes_cache_ablation_freeze(monkeypatch):
    from tools import prepare_cognition_cycle_frozen_cohorts as frozen

    plan = frozen.failure_conflict_cache_ablation_pilot_protocol_plan(
        repository_root=".")
    request = {"action": "prepare_failure_conflict_cache_ablation_pilot",
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": "cycle-oracle-0123456789abcdef"}
    assert _check_request(request=request) == request["action"]
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_failure_conflict_cache_ablation_protocol_digest_mismatch"):
        _check_request(request={**request,
            "protocol_digest": "sha256:" + "f" * 64})

    observed = {}
    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False, "answer_values_recorded": False}
    monkeypatch.setattr(frozen,
        "prepare_and_freeze_failure_conflict_cache_ablation_pilot", prepare)
    assert _execute(request=request,
        action=request["action"])["authority"] is False
    assert observed == {
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": request["signing_key_id"],
    }


def test_custodian_action_binds_and_routes_fail_fast_support_freeze(monkeypatch):
    from tools import prepare_cognition_cycle_frozen_cohorts as frozen
    import tools.cognition_cycle_custodian_action as custodian_action

    plan = frozen.fail_fast_support_pilot_protocol_plan(repository_root=".")
    request = {"action": "prepare_fail_fast_support_pilot",
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": "cycle-oracle-0123456789abcdef"}
    assert _check_request(request=request) == "prepare_fail_fast_support_pilot"

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_fail_fast_support_protocol_digest_mismatch"):
        _check_request(request={**request,
            "cycle_design_digest": "sha256:" + "f" * 64})

    observed = {}

    def prepare(**kwargs):
        observed.update(kwargs)
        return {"authority": False, "answer_values_recorded": False}

    monkeypatch.setattr(frozen,
        "prepare_and_freeze_fail_fast_support_pilot", prepare)
    assert _execute(request=request,
        action="prepare_fail_fast_support_pilot")["authority"] is False
    assert observed == {
        "cycle_design_digest": plan["cycle_design_digest"],
        "seed_design_digest": plan["seed_design_digest"],
        "protocol_digest": plan["protocol_digest"],
        "signing_key_id": "cycle-oracle-0123456789abcdef",
        "repository_root": __import__("pathlib").Path(
            custodian_action.__file__).resolve().parents[1],
    }
