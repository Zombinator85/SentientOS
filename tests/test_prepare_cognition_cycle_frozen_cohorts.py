from __future__ import annotations

import json

import pytest

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.prepare_cognition_cycle_cohort import (
    cycle_task_profile_digest,
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
    SEQUENCE_COHORT_FAMILY,
)
from tools import prepare_cognition_cycle_frozen_cohorts as frozen_cohorts
from tools.prepare_cognition_cycle_frozen_cohorts import (
    _audit_confirmatory_nonoverlap,
    build_cycle_freeze_record,
    build_failure_conflict_pilot_freeze_record,
    build_fail_fast_support_pilot_freeze_record,
    build_shared_prefix_support_pilot_freeze_record,
    build_source_cycle_freeze_record,
    fail_fast_support_pilot_protocol_plan,
    failure_conflict_pilot_protocol_plan,
    failure_conflict_cache_ablation_pilot_protocol_plan,
    shared_prefix_support_pilot_protocol_plan,
    prepare_and_freeze_cycle_cohorts,
)
from tools.score_boolean_procedure_cycle_independent import (
    release_boolean_procedure_acquisition_examples,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER, propose_next_cycle_candidate,
)
from tools.score_boolean_procedure_cycle_packets import (
    CycleOraclePacketError,
    FREEZE_SCHEMA,
    SEQUENCE_FREEZE_SCHEMA,
    EXTERNAL_SEQUENCE_FREEZE_SCHEMA,
    FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA,
    FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA,
    SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA,
    _check_freeze,
    _check_source_freeze,
    _cycle_history_profile_scope,
    _digest,
)


pytestmark = pytest.mark.no_legacy_skip

PROTOCOL_DIGEST = "sha256:" + "a" * 64
SIGNING_KEY_ID = "freeze-test-key"


def test_cycle_freeze_binds_both_answer_bearing_rosters_and_implementation():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)

    freeze = build_cycle_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=PROTOCOL_DIGEST,
        signing_key_id=SIGNING_KEY_ID,
        source_archive_digest="sha256:" + "d" * 64,
        source_close_digest="sha256:" + "e" * 64)
    request = {"protocol_digest": PROTOCOL_DIGEST,
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}

    assert freeze["schema_version"] == FREEZE_SCHEMA
    assert freeze["cohort_digest"] == _digest(cohort)
    assert freeze["seed_cohort_digest"] == _digest(seed_cohort)
    assert freeze["source_archive_digest"] == "sha256:" + "d" * 64
    assert freeze["source_close_digest"] == "sha256:" + "e" * 64
    assert "tools/prepare_cognition_cycle_frozen_cohorts.py" in (
        freeze["implementation_file_digests"])
    _check_freeze(freeze=freeze, cohort=cohort,
        seed_cohort=seed_cohort, request=request)

    changed_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)
    with pytest.raises(ValueError,
            match="cycle_oracle_freeze_binding_invalid"):
        _check_freeze(freeze=freeze, cohort=cohort,
            seed_cohort=changed_seed, request={**request,
                "seed_cohort_digest": _digest(changed_seed)})


def test_failure_conflict_cache_ablation_protocol_is_distinct_and_matched():
    plan = failure_conflict_cache_ablation_pilot_protocol_plan(
        repository_root=".")
    manifest = plan["manifest"]
    assert manifest["treatment_ids"] == ["primitive",
        "failure_conflict_cached", "failure_conflict_uncached"]
    assert manifest["failure_conflict_noop_cache_modes"] == {
        "primitive": "not_applicable",
        "failure_conflict_cached": "cached",
        "failure_conflict_uncached": "uncached"}
    assert manifest["matched_condition"] == "no-library-no-history"
    assert manifest["history_transfer_between_tasks_or_generations"] is False
    assert manifest["model_inference"] is False
    assert manifest["gpu"] is False
    assert plan["protocol_digest"] != failure_conflict_pilot_protocol_plan(
        repository_root=".")["protocol_digest"]


def test_failure_conflict_freeze_binds_empty_archive_and_fresh_matched_roster():
    plan = failure_conflict_pilot_protocol_plan(repository_root=".")
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=4,
        target_depths_by_generation=[[1, 2, 3, 3]] * 3)
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    freeze = build_failure_conflict_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=plan["protocol_digest"],
        signing_key_id=SIGNING_KEY_ID)
    request = {"protocol_digest": plan["protocol_digest"],
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}

    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 12
    assert freeze["schema_version"] == FAILURE_CONFLICT_PILOT_FREEZE_SCHEMA
    assert freeze["source_close_digest"] is None
    assert freeze["source_mode"] == "empty_procedure_archive"
    _check_freeze(freeze=freeze, cohort=cohort,
        seed_cohort=seed_cohort, request=request)

    changed = {**freeze, "source_archive_digest": "sha256:" + "d" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_freeze_binding_invalid"):
        _check_freeze(freeze=changed, cohort=cohort,
            seed_cohort=seed_cohort, request=request)


def test_fail_fast_freeze_binds_matched_full_and_partial_support_search():
    plan = fail_fast_support_pilot_protocol_plan(repository_root=".")
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=4,
        target_depths_by_generation=[[1, 2, 3, 3]] * 3)
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    freeze = build_fail_fast_support_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=plan["protocol_digest"],
        signing_key_id=SIGNING_KEY_ID)
    request = {"protocol_digest": plan["protocol_digest"],
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}

    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 12
    assert plan["manifest"]["support_evaluation_modes"] == {
        "primitive": "full", "fail_fast": "stop-after-first-mismatch"}
    assert freeze["schema_version"] == FAIL_FAST_SUPPORT_PILOT_FREEZE_SCHEMA
    assert freeze["source_close_digest"] is None
    assert freeze["source_mode"] == "empty_procedure_archive"
    _check_freeze(freeze=freeze, cohort=cohort,
        seed_cohort=seed_cohort, request=request)

    changed = {**freeze, "source_archive_digest": "sha256:" + "d" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_freeze_binding_invalid"):
        _check_freeze(freeze=changed, cohort=cohort,
            seed_cohort=seed_cohort, request=request)


def test_shared_prefix_freeze_binds_matched_three_arm_search():
    plan = shared_prefix_support_pilot_protocol_plan(repository_root=".")
    cohort, audit = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=4,
        target_depths_by_generation=[[1, 2, 3, 3]] * 3)
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    freeze = build_shared_prefix_support_pilot_freeze_record(cohort=cohort,
        seed_cohort=seed_cohort, protocol_digest=plan["protocol_digest"],
        signing_key_id=SIGNING_KEY_ID)
    request = {"protocol_digest": plan["protocol_digest"],
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}

    assert audit["generation_count"] == 3
    assert audit["unique_task_count"] == 12
    assert plan["manifest"]["treatment_ids"] == [
        "primitive", "fail_fast", "shared_prefix"]
    assert plan["manifest"]["shared_prefix_cache_capacity"] == 8192
    assert freeze["schema_version"] == SHARED_PREFIX_SUPPORT_PILOT_FREEZE_SCHEMA
    assert freeze["source_close_digest"] is None
    assert freeze["source_mode"] == "empty_procedure_archive"
    _check_freeze(freeze=freeze, cohort=cohort,
        seed_cohort=seed_cohort, request=request)

    changed = {**freeze, "source_archive_digest": "sha256:" + "d" * 64}
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_freeze_binding_invalid"):
        _check_freeze(freeze=changed, cohort=cohort,
            seed_cohort=seed_cohort, request=request)


def test_source_freeze_binds_the_separate_archive_bootstrap_cohort():
    source_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "f" * 64)
    freeze = build_source_cycle_freeze_record(
        source_seed_cohort=source_seed, protocol_digest=PROTOCOL_DIGEST,
        signing_key_id=SIGNING_KEY_ID)
    request = {"protocol_digest": PROTOCOL_DIGEST,
        "cohort_digest": _digest(source_seed),
        "seed_cohort_digest": _digest(source_seed),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}
    _check_source_freeze(freeze=freeze,
        source_seed_cohort=source_seed, request=request)

    changed_source, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "1" * 64)
    with pytest.raises(ValueError, match="cycle_oracle_source_freeze_invalid"):
        _check_source_freeze(freeze=freeze,
            source_seed_cohort=changed_source,
            request={**request,
                "cohort_digest": _digest(changed_source),
                "seed_cohort_digest": _digest(changed_source)})


def test_source_seed_strategy_seed_and_target_rosters_are_disjoint():
    source_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "2" * 64)
    strategy_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "3" * 64)
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "4" * 64)
    audit = _audit_confirmatory_nonoverlap(source_seed_cohort=source_seed,
        seed_cohort=strategy_seed, cohort=cohort)
    assert audit == {
        "source_seed_task_count": 18,
        "strategy_seed_task_count": 18,
        "target_task_count": 6,
        "cross_stage_task_overlap_count": 0,
        "cross_stage_context_overlap_count": 0,
        "cross_stage_input_overlap_count": 0,
    }


def test_typed_sequence_roster_flows_through_custodian_freeze_boundary(
        monkeypatch):
    source_context = "ctx_" + "7" * 64
    simple = build_experimental_procedure(
        skill_id="freeze-sequence-source-simple",
        task_family_id="freeze-sequence-source",
        input_type="text", output_type="text",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "prior", "target_token": "alpha",
            "replacement": "xray"}],
        source_bindings=[{"source_id": "simple-seed",
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id=source_context)
    simple_receipt = validate_experimental_procedure(skill=simple,
        acquisition_examples=[{"input": "prior alpha",
            "expected_output": "prior xray",
            "recurrence_context_id": source_context}],
        validation_examples=[
            {"input": "prior  alpha", "expected_output": "prior  xray",
                "recurrence_context_id": source_context},
            {"input": "prior tail alpha",
                "expected_output": "prior tail alpha",
                "recurrence_context_id": source_context},
        ])
    qualified_simple = build_target_validated_procedure_from_skill(
        skill=simple, validation_receipt=simple_receipt,
        skill_id="freeze-sequence-source-simple-qualified")

    double_context = "ctx_" + "8" * 64
    double = build_experimental_procedure(
        skill_id="freeze-sequence-source-double",
        task_family_id="freeze-sequence-source",
        input_type="text", output_type="text",
        program=[{"op": "text_replace_after_token",
            "preceding_token": "before", "target_token": "beta",
            "replacement": "cobalt"},
            {"op": "text_suffix", "value": "signal"}],
        source_bindings=[{"source_id": "double-seed",
            "source_digest": "sha256:" + "2" * 64}],
        recurrence_context_id=double_context)
    double_receipt = validate_experimental_procedure(skill=double,
        acquisition_examples=[{"input": "before beta",
            "expected_output": "before cobaltsignal",
            "recurrence_context_id": double_context}],
        validation_examples=[
            {"input": "before  beta",
                "expected_output": "before  cobaltsignal",
                "recurrence_context_id": double_context},
            {"input": "before tail beta",
                "expected_output": "before tail betasignal",
                "recurrence_context_id": double_context},
        ])
    qualified_double = build_target_validated_procedure_from_skill(
        skill=double, validation_receipt=double_receipt,
        skill_id="freeze-sequence-source-double-qualified")
    archive = build_experimental_procedure_archive(
        archive_id="freeze-sequence-source-archive",
        procedures=[qualified_simple, qualified_double],
        source_protocol_digest="sha256:" + "3" * 64)
    source_seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "4" * 64)
    published = {}
    monkeypatch.setattr(frozen_cohorts, "_verify_private_directory",
        lambda: (1000, 1000))
    monkeypatch.setattr(frozen_cohorts, "_read_source_seed_cohort",
        lambda **kwargs: source_seed)
    monkeypatch.setattr(frozen_cohorts, "_verify_source_archive_close",
        lambda **kwargs: (archive, "sha256:" + "5" * 64))
    monkeypatch.setattr(frozen_cohorts, "_publish_bundle",
        lambda **kwargs: published.update(kwargs["payloads"]))

    result = prepare_and_freeze_cycle_cohorts(
        cycle_design_digest="sha256:" + "6" * 64,
        seed_design_digest="sha256:" + "7" * 64,
        protocol_digest=PROTOCOL_DIGEST,
        signing_key_id=SIGNING_KEY_ID,
        oracle_public_key_hex="a" * 64,
        target_tasks_per_generation=2,
        target_family=SEQUENCE_COHORT_FAMILY)

    frozen_cohort = json.loads(published["cohort.json"][0])
    frozen_seed_cohort = json.loads(published["seed-cohort.json"][0])
    freeze = json.loads(published["cycle-freeze.json"][0])
    assert result["target_family"] == SEQUENCE_COHORT_FAMILY
    assert result["sequence_prefreeze_audit_digest"].startswith("sha256:")
    sequence_depth_audit = freeze["sequence_depth_audit"]
    assert freeze["schema_version"] == SEQUENCE_FREEZE_SCHEMA
    assert result["sequence_depth_audit_digest"] == (
        sequence_depth_audit["audit_digest"])
    assert sequence_depth_audit["schema_version"] == (
        "sentientos.sequence_cycle_minimum_depth_audit:v1")
    assert sequence_depth_audit["cohort_digest"] == _digest(frozen_cohort)
    assert sequence_depth_audit["source_procedure_archive_digest"] == (
        archive["archive_digest"])
    assert sequence_depth_audit["generation_depth_verified"] is True
    assert sequence_depth_audit["answer_values_recorded"] is False
    assert len(sequence_depth_audit["task_certificates"]) == 6
    assert all(row["certificate"]["heldout_answers_accessed"] is False
        for row in sequence_depth_audit["task_certificates"])
    request = {"protocol_digest": PROTOCOL_DIGEST,
        "seed_cohort_digest": _digest(frozen_seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}
    _check_freeze(freeze=freeze, cohort=frozen_cohort,
        seed_cohort=frozen_seed_cohort, request=request,
        source_archive=archive)
    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_sequence_depth_archive_unavailable"):
        _check_freeze(freeze=freeze, cohort=frozen_cohort,
            seed_cohort=frozen_seed_cohort, request=request)
    assert frozen_cohort["target_tasks_per_generation"] == 2
    assert all(task["input_type"] == "sequence_text"
        for generation in frozen_cohort["generations"]
        for task in generation["tasks_by_condition"][
            frozen_cohort["conditions"][0]])
    assert result["stage_separation"]["cross_stage_input_overlap_count"] == 0

    external_evidence_digest = "sha256:" + "9" * 64
    evidence_summary = {"evidence_digest": external_evidence_digest,
        "archive_digest": archive["archive_digest"],
        "production_eligible": False,
        "fresh_target_qualification_required": True,
        "historical_process_cost_complete": False}
    monkeypatch.setattr(frozen_cohorts, "_verify_external_source_archive",
        lambda **kwargs: (archive, evidence_summary))
    published.clear()
    external_result = prepare_and_freeze_cycle_cohorts(
        cycle_design_digest="sha256:" + "a" * 64,
        seed_design_digest="sha256:" + "b" * 64,
        protocol_digest=PROTOCOL_DIGEST,
        signing_key_id=SIGNING_KEY_ID,
        oracle_public_key_hex="a" * 64,
        target_tasks_per_generation=2,
        target_family=SEQUENCE_COHORT_FAMILY,
        external_source_evidence_digest=external_evidence_digest)
    external_cohort = json.loads(published["cohort.json"][0])
    external_seed = json.loads(published["seed-cohort.json"][0])
    external_freeze = json.loads(published["cycle-freeze.json"][0])
    assert external_result["source_close_digest"] is None
    assert external_result["external_source_evidence_digest"] == (
        external_evidence_digest)
    assert external_freeze["schema_version"] == EXTERNAL_SEQUENCE_FREEZE_SCHEMA
    assert external_freeze["source_mode"] == "external_retained_archive"
    assert external_freeze["source_close_digest"] is None
    assert external_freeze["external_source_evidence_digest"] == (
        external_evidence_digest)
    assert external_result["seed_task_count"] == 12
    target_profiles = {cycle_task_profile_digest(task=task)
        for task in external_cohort["generations"][0]["tasks_by_condition"][
            external_cohort["conditions"][0]]}
    seed_counts = {}
    for entry in external_seed["tasks"]:
        profile = cycle_task_profile_digest(task=entry["task"])
        strategy = entry["strategy_priority_id"]
        seed_counts.setdefault(profile, {}).setdefault(strategy, 0)
        seed_counts[profile][strategy] += 1
    assert set(seed_counts) == target_profiles
    assert all(count == 2 for counts in seed_counts.values()
        for count in counts.values())
    for entry in external_seed["tasks"]:
        strategy = entry["strategy_priority_id"]
        strategy_order = [strategy, *(item for item in DEFAULT_STRATEGY_ORDER
            if item != strategy)]
        proposal = propose_next_cycle_candidate(
            acquisition_release=release_boolean_procedure_acquisition_examples(
                task=entry["task"]), strategy_order=strategy_order,
            max_candidate_evaluations=8192)
        assert proposal["status"] == "candidate_found"
    profiles_by_seed_generation = {
        index: {cycle_task_profile_digest(task=entry["task"])
            for entry in external_seed["tasks"]
            if entry["generation_index"] == index}
        for index in (0,)}
    assert len(profiles_by_seed_generation[0]) == 2
    for generation_index in (1, 2):
        prior_profiles = set().union(*(
            {cycle_task_profile_digest(task=task)
                for task in external_cohort["generations"][index][
                    "tasks_by_condition"][external_cohort["conditions"][0]]}
            for index in range(generation_index)))
        prior_profiles.update(profiles_by_seed_generation[0])
        target_generation_profiles = {
            cycle_task_profile_digest(task=task)
            for task in external_cohort["generations"][generation_index][
                "tasks_by_condition"][external_cohort["conditions"][0]]}
        assert all(_cycle_history_profile_scope(
            seed_cohort=external_seed,
            target_generation_index=generation_index,
            task_profile_digest=profile, cohort=external_cohort,
            arm_condition="no-library-cumulative-history")
            == sorted(prior_profiles)
            for profile in target_generation_profiles)
    external_request = {"protocol_digest": PROTOCOL_DIGEST,
        "seed_cohort_digest": _digest(external_seed),
        "scorer_software_digest": external_freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}
    _check_freeze(freeze=external_freeze, cohort=external_cohort,
        seed_cohort=external_seed, request=external_request,
        source_archive=archive)
