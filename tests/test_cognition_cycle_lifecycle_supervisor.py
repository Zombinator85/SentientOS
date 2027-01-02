from __future__ import annotations

import ast
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tools import cognition_cycle_lifecycle_supervisor as supervisor

from tools.boolean_procedure_cycle_strategy_policy import (
    SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    build_cycle_treatment_binding,
    create_cycle_treatment_attestation,
)
from tools.prepare_cognition_cycle_cohort import (
    CYCLE_CONDITIONS,
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)
from tools.cognition_cycle_lifecycle_supervisor import (
    CognitionCycleLifecycleError,
    LIFECYCLE_STAGES,
    EXTERNAL_SOURCE_LIFECYCLE_STAGES,
    PROCEDURE_HISTORY_LIFECYCLE_STAGES,
    TREATMENT_LIFECYCLE_STAGES,
    advance_lifecycle_checkpoint,
    acquire_target_generation,
    acquire_treatment_generation,
    build_lifecycle_protocol_plan,
    build_policy_attestation_request,
    build_policy_attestation_batch_request,
    build_seed_policy,
    build_target_policy,
    new_lifecycle_checkpoint,
    load_lifecycle_checkpoint,
    strategy_revision_digests,
    _valid_runtime_request_name,
    _validate_runner_request_payload,
    _validate_treatment_runner_request_payload,
    _validate_binary_runner_output_packet,
    CycleLifecycleRuntime,
    acquire_seed_roster,
    summarize_process_costs,
    _confirmatory_roster_counts_match,
    _record_lifecycle_stage,
    run_cumulative_acquisition_lifecycle,
    _digest,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


pytestmark = pytest.mark.no_legacy_skip


def _namespace_test_runtime(*, tmp_path, monkeypatch, run_id):
    import grp
    import pwd

    base = tmp_path / "sentient-cycle"
    base.mkdir(mode=0o711)
    base.chmod(0o711)
    os.chown(base, 0, 0)
    root = base / "runs" / run_id
    monkeypatch.setattr(supervisor, "BASE_ROOT", base)
    monkeypatch.setattr(supervisor, "ROOT", root)
    monkeypatch.setattr(supervisor, "PRIVATE", root / "private")
    monkeypatch.setenv("SENTIENT_CYCLE_RUN_ID", run_id)
    runtime = object.__new__(CycleLifecycleRuntime)
    runtime._uid = {supervisor.CUSTODIAN:
        pwd.getpwnam(supervisor.CUSTODIAN).pw_uid}
    runtime._gid = {supervisor.SEALED_GROUP:
        grp.getgrnam(supervisor.SEALED_GROUP).gr_gid}
    return runtime, root


def test_run_namespace_bootstrap_creates_and_revalidates_private_root(
        tmp_path, monkeypatch):
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        pytest.skip("root-owned WSL namespace contract")
    import grp
    import pwd
    import stat

    runtime, root = _namespace_test_runtime(tmp_path=tmp_path,
        monkeypatch=monkeypatch, run_id="namespace-test")
    previous_umask = os.umask(0o077)
    try:
        runtime.ensure_run_namespace()
        runtime.ensure_run_namespace()
    finally:
        os.umask(previous_umask)

    owner = pwd.getpwnam(supervisor.CUSTODIAN).pw_uid
    group = grp.getgrnam(supervisor.SEALED_GROUP).gr_gid
    for path, expected_owner, expected_group, expected_mode in (
            (root.parent, 0, 0, 0o711), (root, 0, 0, 0o711),
            (root / "private", owner, group, 0o750)):
        info = path.lstat()
        assert stat.S_ISDIR(info.st_mode)
        assert (info.st_uid, info.st_gid) == (expected_owner, expected_group)
        assert stat.S_IMODE(info.st_mode) == expected_mode


def test_run_namespace_bootstrap_rejects_existing_incomplete_namespace(
        tmp_path, monkeypatch):
    if os.name != "posix" or not hasattr(os, "geteuid") or os.geteuid() != 0:
        pytest.skip("root-owned WSL namespace contract")

    runtime, root = _namespace_test_runtime(tmp_path=tmp_path,
        monkeypatch=monkeypatch, run_id="namespace-incomplete")
    root.parent.mkdir(mode=0o711)
    root.mkdir(mode=0o711)

    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_run_namespace_incomplete"):
        runtime.ensure_run_namespace()
    assert not (root / "private").exists()


def test_protocol_plan_pins_all_stages_and_seven_conditions():
    root = Path(__file__).resolve().parents[1]
    plan = build_lifecycle_protocol_plan(repository_root=root)

    assert plan["manifest"]["conditions"] == list(CYCLE_CONDITIONS)
    assert plan["manifest"]["source_acquisition_task_count"] == 18
    assert plan["manifest"]["strategy_history_seed_task_count"] == 18
    assert plan["manifest"]["target_generation_count"] == 3
    assert plan["manifest"]["target_tasks_per_condition_generation"] == 2
    assert tuple(plan["strategy_revision_digests"]) == DEFAULT_STRATEGY_ORDER
    assert plan["protocol_digest"].startswith("sha256:")
    assert plan["authority"] is False


def test_protocol_plan_binds_configured_target_cohort_size():
    root = Path(__file__).resolve().parents[1]
    default = build_lifecycle_protocol_plan(repository_root=root)
    larger = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=134,
        include_procedure_history_treatment=True)

    assert larger["manifest"]["target_tasks_per_condition_generation"] == 134
    assert (larger["manifest"]["target_generation_count"]
        * larger["manifest"]["target_tasks_per_condition_generation"]
        == 402)
    assert larger["manifest"]["source_acquisition_task_count"] == 18
    assert larger["manifest"]["historical_source_process_cost_complete"] is True
    assert larger["manifest"]["procedure_history_treatment"]["treatment_ids"] == [
        "primitive", "retained_static", "retained_cumulative"]
    assert larger["manifest"]["model_inference"] is False
    assert larger["manifest"]["gpu"] is False
    assert larger["protocol_digest"] != default["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_task_count_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_tasks_per_generation=1)


def test_protocol_plan_binds_same_depth_schedule():
    root = Path(__file__).resolve().parents[1]
    default = build_lifecycle_protocol_plan(repository_root=root)
    balanced = build_lifecycle_protocol_plan(repository_root=root,
        target_depths_by_generation=[2, 2, 2])
    assert default["manifest"]["target_task_depth_counts_by_generation"] == [
        [{"depth": 1, "count": 2}],
        [{"depth": 2, "count": 2}],
        [{"depth": 3, "count": 2}]]
    assert balanced["manifest"]["target_depths_by_generation"] == [2, 2, 2]
    assert balanced["manifest"][
        "target_task_depth_counts_by_generation"] == [
            [{"depth": 2, "count": 2}]] * 3
    assert balanced["protocol_digest"] != default["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_depth_schedule_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_depths_by_generation=[1, 2])


def test_protocol_plan_binds_per_task_depth_distribution():
    root = Path(__file__).resolve().parents[1]
    schedule = [[1, 1, 2, 2, 3, 3] for _ in range(3)]
    balanced = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=6,
        target_depths_by_generation=schedule,
        include_procedure_history_treatment=True)

    assert balanced["manifest"]["target_depths_by_generation"] == schedule
    assert balanced["manifest"][
        "target_task_depth_counts_by_generation"] == [
            [{"depth": 1, "count": 2}, {"depth": 2, "count": 2},
                {"depth": 3, "count": 2}]] * 3
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_depth_schedule_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_tasks_per_generation=6,
            target_depths_by_generation=[[1, 2, 3]] * 3)


def test_protocol_plan_binds_novel_related_operator_profile_schedule():
    root = Path(__file__).resolve().parents[1]
    from tools.prepare_cognition_cycle_cohort import (
        TEXT_PROFILE_CONDITIONAL_MODULO3 as profile2,
        TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3 as profile3,
    )
    schedule = [[profile2, profile2], [profile3, profile3],
        [profile3, profile3]]
    plan = build_lifecycle_protocol_plan(repository_root=root,
        target_profile_ids_by_generation=schedule,
        include_procedure_history_treatment=True)
    assert plan["manifest"]["target_profile_ids_by_generation"] == schedule
    assert plan["manifest"]["target_depths_by_generation"] == [
        [2, 2], [3, 3], [3, 3]]
    ordinary = build_lifecycle_protocol_plan(repository_root=root)
    assert plan["protocol_digest"] != ordinary["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_profile_schedule_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_profile_ids_by_generation=[[profile2], [profile3],
                [profile3]])
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_profile_schedule_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_depths_by_generation=[2, 3, 3],
            target_profile_ids_by_generation=schedule)
    invalid_schedule = [[[] for _ in range(2)] for _ in range(3)]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_profile_schedule_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_tasks_per_generation=2,
            target_profile_ids_by_generation=invalid_schedule)


def test_stitch_treatment_protocol_is_opt_in_and_has_bound_close_stages():
    root = Path(__file__).resolve().parents[1]
    ordinary = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=2,
        target_depths_by_generation=[1, 2, 3])
    treatment = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=2,
        target_depths_by_generation=[1, 2, 3],
        include_stitch_treatment_comparison=True)

    assert "stitch_treatment_comparison" not in ordinary["manifest"]
    assert tuple(ordinary["lifecycle_stage_plan"]) == LIFECYCLE_STAGES
    assert tuple(treatment["lifecycle_stage_plan"]) == TREATMENT_LIFECYCLE_STAGES
    assert treatment["manifest"]["stitch_treatment_comparison"][
        "treatment_ids"] == ["primitive", "retained_procedure",
            "stitch_abstraction"]
    assert treatment["manifest"]["stitch_treatment_comparison"][
        "maximum_candidate_evaluations_per_task"] == 100_000
    assert treatment["protocol_digest"] != ordinary["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stitch_treatment_protocol_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_family="sequence-procedure-typed-v1",
            external_source_evidence_digest="sha256:" + "f" * 64,
            include_stitch_treatment_comparison=True)


def test_procedure_history_protocol_binds_sequential_material_stages():
    root = Path(__file__).resolve().parents[1]
    ordinary = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=2,
        target_depths_by_generation=[1, 2, 3])
    history = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=2,
        target_depths_by_generation=[1, 2, 3],
        include_procedure_history_treatment=True)

    assert tuple(history["lifecycle_stage_plan"])
    assert "procedure_history_generation_0_closed" in (
        history["lifecycle_stage_plan"])
    assert "procedure_history_generation_2_closed" in (
        history["lifecycle_stage_plan"])
    assert history["manifest"]["procedure_history_treatment"][
        "treatment_ids"] == ["primitive", "retained_static",
            "retained_cumulative"]
    assert history["manifest"]["procedure_history_treatment"][
        "candidate_evaluations_per_attempt"] == 4_096
    assert history["manifest"]["procedure_history_treatment"][
        "maximum_candidate_evaluations_per_task"] == 409_600
    assert history["protocol_digest"] != ordinary["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_treatment_protocol_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            include_stitch_treatment_comparison=True,
            include_procedure_history_treatment=True)


def test_protocol_plan_binds_typed_sequence_target_family():
    root = Path(__file__).resolve().parents[1]
    default = build_lifecycle_protocol_plan(repository_root=root)
    sequence = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest="sha256:" + "f" * 64)
    balanced_sequence = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        target_tasks_per_generation=6,
        external_source_evidence_digest="sha256:" + "f" * 64)

    assert sequence["manifest"]["target_family"] == (
        "sequence-procedure-typed-v1")
    assert sequence["manifest"]["target_depths_by_generation"] == [2, 3, 4]
    assert sequence["manifest"][
        "target_task_depth_counts_by_generation"] == [
            [{"depth": 2, "count": 2}],
            [{"depth": 3, "count": 2}],
            [{"depth": 4, "count": 2}]]
    assert balanced_sequence["manifest"][
        "target_tasks_per_condition_generation"] == 6
    assert balanced_sequence["manifest"][
        "target_depths_by_generation"] == [2, 3, 4]
    assert balanced_sequence["manifest"][
        "target_task_depth_counts_by_generation"] == [
            [{"depth": 2, "count": 2}, {"depth": 3, "count": 2},
                {"depth": 4, "count": 2}]] * 3
    assert balanced_sequence["protocol_digest"] != sequence["protocol_digest"]
    assert sequence["protocol_digest"] != default["protocol_digest"]
    assert sequence["manifest"]["source_mode"] == "external_retained_archive"
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_sequence_external_source_required"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_family="sequence-procedure-typed-v1")
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_sequence_external_source_required"):
        run_cumulative_acquisition_lifecycle(
            target_family="sequence-procedure-typed-v1")
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_family_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_family="unknown-family")
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_family_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            target_family="sequence-procedure-typed-v1",
            target_tasks_per_generation=3)


def test_library_inventory_type_matches_target_family():
    assert supervisor._library_inventory_output_type("text-procedure-v1") \
        == "boolean"
    assert supervisor._library_inventory_output_type(
        "sequence-procedure-typed-v1") == "text"
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_target_family_invalid"):
        supervisor._library_inventory_output_type("unknown-family")


def test_protocol_plan_binds_verified_external_sequence_evidence():
    root = Path(__file__).resolve().parents[1]
    evidence_digest = "sha256:" + "a" * 64
    external = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest=evidence_digest)
    different_external = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest="sha256:" + "b" * 64)

    assert external["manifest"]["source_mode"] == "external_retained_archive"
    assert external["manifest"]["source_acquisition_task_count"] == 0
    assert external["lifecycle_stage_plan"] == list(
        EXTERNAL_SOURCE_LIFECYCLE_STAGES)
    assert external["manifest"]["external_source_evidence_digest"] == (
        evidence_digest)
    assert external["manifest"]["historical_source_process_cost_complete"] is False
    assert external["protocol_digest"] != different_external["protocol_digest"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_external_source_evidence_invalid"):
        build_lifecycle_protocol_plan(repository_root=root,
            external_source_evidence_digest=evidence_digest)


def test_external_checkpoint_uses_its_protocol_bound_stage_plan():
    checkpoint = new_lifecycle_checkpoint(
        protocol_digest="sha256:" + "a" * 64,
        stage_plan=EXTERNAL_SOURCE_LIFECYCLE_STAGES)

    assert checkpoint["schema_version"] == (
        "sentientos.boolean_cycle_lifecycle_checkpoint:v3")
    assert checkpoint["stage_plan"] == list(EXTERNAL_SOURCE_LIFECYCLE_STAGES)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stage_order_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64)

    first = advance_lifecycle_checkpoint(checkpoint=checkpoint,
        stage=EXTERNAL_SOURCE_LIFECYCLE_STAGES[0],
        evidence_digest="sha256:" + "b" * 64)
    second = advance_lifecycle_checkpoint(checkpoint=first,
        stage=EXTERNAL_SOURCE_LIFECYCLE_STAGES[1],
        evidence_digest="sha256:" + "c" * 64)
    assert second["completed_stages"] == list(
        EXTERNAL_SOURCE_LIFECYCLE_STAGES[:2])
    assert second["stage_plan"] == checkpoint["stage_plan"]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stage_plan_invalid"):
        new_lifecycle_checkpoint(protocol_digest="sha256:" + "a" * 64,
            stage_plan=("source_cohort_prepared", "lifecycle_reduced"))


def test_protocol_plan_binds_cycle_run_namespace(monkeypatch):
    from tools.cognition_cycle_paths import RUN_ID_ENV

    root = Path(__file__).resolve().parents[1]
    evidence_digest = "sha256:" + "f" * 64
    monkeypatch.delenv(RUN_ID_ENV, raising=False)
    legacy = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest=evidence_digest)
    monkeypatch.setenv(RUN_ID_ENV, "sequence-grammar-20261227")
    namespaced = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest=evidence_digest)

    assert legacy["manifest"]["run_namespace_id"] is None
    assert namespaced["manifest"]["run_namespace_id"] == (
        "sequence-grammar-20261227")
    assert namespaced["protocol_digest"] != legacy["protocol_digest"]


def test_module_entrypoint_runs_after_all_coordinator_definitions():
    source = Path(__file__).resolve().parents[1] / (
        "tools/cognition_cycle_lifecycle_supervisor.py")
    tree = ast.parse(source.read_text(encoding="utf-8"))
    definitions = {node.name: node.lineno for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    entrypoint_lines = [node.lineno for node in tree.body
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "__name__"]

    assert len(entrypoint_lines) == 1
    assert entrypoint_lines[0] > definitions["build_lifecycle_protocol_plan"]
    assert entrypoint_lines[0] > definitions["main"]


def test_seed_policy_is_bound_to_the_exact_private_roster_row():
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "a" * 64)
    revisions = strategy_revision_digests(
        repository_root=Path(__file__).resolve().parents[1])

    policy = build_seed_policy(cohort=seed, task_index=0,
        procedure_archive_digest=SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
        strategy_revisions=revisions)

    assert policy["seed_task_index"] == 0
    assert policy["seed_design_digest"] == seed["seed_design_digest"]
    assert policy["procedure_archive_digest"] == (
        SOURCE_BOOTSTRAP_ARCHIVE_DIGEST)


def test_target_policy_refuses_a_missing_cumulative_close_prefix():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)
    revisions = strategy_revision_digests(
        repository_root=Path(__file__).resolve().parents[1])
    task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-cumulative-history"][0]

    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_generation_prefix_incomplete"):
        build_target_policy(cohort=cohort, seed_cohort=seed, task=task,
            arm_condition="no-library-cumulative-history", generation_index=1,
            seed_close_receipt={"close_digest": "sha256:" + "d" * 64},
            generation_close_results=[], procedure_archive_digest=(
                "sha256:" + "e" * 64), strategy_revisions=revisions,
            protocol_digest="sha256:" + "f" * 64,
            scorer_software_digest="sha256:" + "1" * 64,
            signing_key_id="cycle-oracle-test",
            oracle_public_key=b"x" * 32)


def test_static_target_policy_replays_seed_scope_for_its_generation(monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)
    task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-static-history"][0]
    revisions = strategy_revision_digests(
        repository_root=Path(__file__).resolve().parents[1])
    observed = {}

    def capture_selection(**kwargs):
        observed.update(kwargs)
        return {"fixture_selection": True}

    monkeypatch.setattr(supervisor, "_select_seed_history", capture_selection)
    monkeypatch.setattr(supervisor, "build_cycle_strategy_policy",
        lambda **kwargs: kwargs)

    policy = build_target_policy(cohort=cohort, seed_cohort=seed, task=task,
        arm_condition="no-library-static-history", generation_index=1,
        seed_close_receipt={"close_digest": "sha256:" + "d" * 64},
        generation_close_results=[], procedure_archive_digest=(
            SOURCE_BOOTSTRAP_ARCHIVE_DIGEST), strategy_revisions=revisions,
        protocol_digest="sha256:" + "f" * 64,
        scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"x" * 32)

    assert observed["target_generation_index"] == 1
    assert observed["target_program_depth"] == (
        supervisor.cycle_scorer._recursive_program_cost(task["program"]))
    assert policy["generation_index"] == 1


def test_generation_zero_target_policy_passes_program_depth_to_seed_selector(
        monkeypatch):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        "no-library-static-history"][0]
    revisions = strategy_revision_digests(
        repository_root=Path(__file__).resolve().parents[1])
    observed = {}

    def capture_selection(**kwargs):
        observed.update(kwargs)
        return {"fixture_selection": True}

    monkeypatch.setattr(supervisor, "_select_seed_history", capture_selection)
    monkeypatch.setattr(supervisor, "build_cycle_strategy_policy",
        lambda **kwargs: kwargs)

    build_target_policy(cohort=cohort, seed_cohort=seed, task=task,
        arm_condition="no-library-static-history", generation_index=0,
        seed_close_receipt={"close_digest": "sha256:" + "d" * 64},
        generation_close_results=[], procedure_archive_digest=(
            SOURCE_BOOTSTRAP_ARCHIVE_DIGEST), strategy_revisions=revisions,
        protocol_digest="sha256:" + "f" * 64,
        scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"x" * 32)

    assert observed["target_generation_index"] == 0
    assert observed["target_program_depth"] == (
        supervisor.cycle_scorer._recursive_program_cost(task["program"]))


def test_confirmatory_roster_count_distinguishes_unique_tasks_from_exposures():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)

    assert _confirmatory_roster_counts_match(
        summary={"cycle_task_count": 6,
            "target_tasks_per_generation": 2}, cohort=cohort)
    assert not _confirmatory_roster_counts_match(
        summary={"cycle_task_count": 42,
            "target_tasks_per_generation": 2}, cohort=cohort)
    assert not _confirmatory_roster_counts_match(
        summary={"cycle_task_count": 6,
            "target_tasks_per_generation": 2}, cohort=cohort,
        target_family="sequence-procedure-typed-v1")


def test_confirmatory_roster_count_accepts_configured_size():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64,
        target_tasks_per_generation=6)

    assert _confirmatory_roster_counts_match(
        summary={"cycle_task_count": 18,
            "target_tasks_per_generation": 6}, cohort=cohort)
    assert not _confirmatory_roster_counts_match(
        summary={"cycle_task_count": 18,
            "target_tasks_per_generation": 2}, cohort=cohort)


def test_non_cumulative_target_policy_ignores_prior_generation_receipts():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "b" * 64)
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "c" * 64)
    revisions = strategy_revision_digests(
        repository_root=Path(__file__).resolve().parents[1])
    task = cohort["generations"][1]["tasks_by_condition"][
        "no-library-no-history"][0]

    policy = build_target_policy(cohort=cohort, seed_cohort=seed, task=task,
        arm_condition="no-library-no-history", generation_index=1,
        seed_close_receipt={"close_digest": "sha256:" + "d" * 64},
        generation_close_results=[{"close_receipt": {"generation_index": 0}}],
        procedure_archive_digest="sha256:" + "e" * 64,
        strategy_revisions=revisions, protocol_digest="sha256:" + "f" * 64,
        scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"x" * 32)

    assert policy["history_policy"] == "none"
    assert policy["history_source_ids"] == []


def test_stage_replay_ignores_process_cost_variation_but_checks_evidence(
        monkeypatch):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    monkeypatch.setattr(supervisor, "save_lifecycle_checkpoint",
        lambda *, checkpoint: checkpoint["state_digest"])
    initial = new_lifecycle_checkpoint(protocol_digest="sha256:" + "a" * 64)
    measurements = [{"wall_clock_ns": 11, "cpu_time_ns": 7,
        "peak_memory_bytes": 100, "receipt_ref": {
            "request_digest": "sha256:" + "1" * 64,
            "record_digest": "sha256:" + "2" * 64}}]
    first = _record_lifecycle_stage(checkpoint=initial,
        stage="source_cohort_prepared", evidence={
            "source_digest": "sha256:" + "b" * 64,
            "nested": [{"process_cost": {"cpu_time_ns": 7}}]},
        process_measurements=measurements)
    replay = _record_lifecycle_stage(checkpoint=first,
        stage="source_cohort_prepared", evidence={
            "source_digest": "sha256:" + "b" * 64,
            "nested": [{"process_cost": {"cpu_time_ns": 19}}]},
        process_measurements=[])

    assert replay == first
    assert first["stage_process_cost_receipts"]["source_cohort_prepared"] == [
        measurements[0]["receipt_ref"]]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stage_replay_mismatch"):
        _record_lifecycle_stage(checkpoint=first,
            stage="source_cohort_prepared", evidence={
                "source_digest": "sha256:" + "c" * 64},
            process_measurements=[])


def test_history_policy_request_requires_exact_named_closed_prefix():
    policy = {"history_policy": "cumulative_closed_generations",
        "generation_index": 2}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_generation_close_references_invalid"):
        build_policy_attestation_request(policy=policy,
            cohort_digest="sha256:" + "a" * 64,
            seed_cohort_digest="sha256:" + "b" * 64,
            protocol_digest="sha256:" + "c" * 64,
            scorer_software_digest="sha256:" + "d" * 64,
            signing_key_id="cycle-oracle-test",
            seed_close_result_name="cycle-score-seed-close.result.json",
            generation_close_result_names=[
                "cycle-score-generation-0-close.result.json"])


def test_no_history_policy_attestation_does_not_include_private_receipt_refs():
    request = build_policy_attestation_request(
        policy={"history_policy": "none", "generation_index": 0},
        cohort_digest="sha256:" + "a" * 64,
        seed_cohort_digest="sha256:" + "b" * 64,
        protocol_digest="sha256:" + "c" * 64,
        scorer_software_digest="sha256:" + "d" * 64,
        signing_key_id="cycle-oracle-test")

    assert request["action"] == "policy_attestation"
    assert "seed_close_result_name" not in request
    assert "generation_close_result_names" not in request


def test_history_policy_batch_request_binds_exact_arm_and_close_prefix():
    policies = [
        {"arm_condition": "library-cumulative-history",
            "history_policy": "cumulative_closed_generations",
            "generation_index": 2, "task_digest": "sha256:" + "1" * 64},
        {"arm_condition": "library-cumulative-history",
            "history_policy": "cumulative_closed_generations",
            "generation_index": 2, "task_digest": "sha256:" + "2" * 64},
    ]
    request = build_policy_attestation_batch_request(
        policies=policies, cohort_digest="sha256:" + "a" * 64,
        seed_cohort_digest="sha256:" + "b" * 64,
        protocol_digest="sha256:" + "c" * 64,
        scorer_software_digest="sha256:" + "d" * 64,
        signing_key_id="cycle-oracle-test",
        seed_close_result_name="cycle-score-seed-close.result.json",
        generation_close_result_names=[
            "cycle-score-generation-0-close.result.json",
            "cycle-score-generation-1-close.result.json"])

    assert request["action"] == "history_policy_attestation_batch"
    assert request["strategy_policies"] == policies
    assert request["generation_close_result_names"] == [
        "cycle-score-generation-0-close.result.json",
        "cycle-score-generation-1-close.result.json"]


def test_history_policy_batch_runtime_binds_every_task_attestation(monkeypatch):
    policies = [
        {"arm_condition": "library-static-history",
            "history_policy": "static_seed", "generation_index": 1,
            "task_digest": "sha256:" + "1" * 64,
            "task_profile_digest": "sha256:" + "3" * 64,
            "policy_digest": "sha256:" + "5" * 64},
        {"arm_condition": "library-static-history",
            "history_policy": "static_seed", "generation_index": 1,
            "task_digest": "sha256:" + "2" * 64,
            "task_profile_digest": "sha256:" + "3" * 64,
            "policy_digest": "sha256:" + "6" * 64},
    ]
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_packet:v1",
        "action": "history_policy_attestation_batch",
        "cohort_digest": "sha256:" + "a" * 64,
        "seed_cohort_digest": "sha256:" + "b" * 64,
        "generation_index": 1,
        "protocol_digest": "sha256:" + "c" * 64,
        "scorer_software_digest": "sha256:" + "d" * 64,
        "signing_key_id": "cycle-oracle-test",
        "policy_attestations": [{
            "strategy_policy": policy,
            "attestation": {"policy_digest": policy["policy_digest"],
                "task_digest": policy["task_digest"],
                "arm_condition": policy["arm_condition"]}}
            for policy in policies],
        "history_profile_count": 1,
        "history_selection_build_count": 1,
        "answer_values_revealed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    packet = {**semantic, "packet_digest": _digest(semantic),
        "oracle_public_key_hex": "e" * 64}
    monkeypatch.setattr(CycleLifecycleRuntime, "oracle_request",
        lambda self, *, request_name, payload: (packet, None))
    runtime = object.__new__(CycleLifecycleRuntime)
    results, measurement = runtime.attest_target_policy_batch(
        request_name="cycle-score-test-policy-batch.json",
        policies=policies, cohort_digest=semantic["cohort_digest"],
        seed_cohort_digest=semantic["seed_cohort_digest"],
        protocol_digest=semantic["protocol_digest"],
        scorer_software_digest=semantic["scorer_software_digest"],
        signing_key_id=semantic["signing_key_id"],
        seed_close_result_name="cycle-score-seed-close.result.json")

    assert [entry["strategy_policy"] for entry in results] == policies
    assert measurement is None
    tampered = {**packet, "history_selection_build_count": 2}
    monkeypatch.setattr(CycleLifecycleRuntime, "oracle_request",
        lambda self, *, request_name, payload: (tampered, None))
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_history_policy_batch_invalid"):
        runtime.attest_target_policy_batch(
            request_name="cycle-score-test-policy-batch.json",
            policies=policies, cohort_digest=semantic["cohort_digest"],
            seed_cohort_digest=semantic["seed_cohort_digest"],
            protocol_digest=semantic["protocol_digest"],
            scorer_software_digest=semantic["scorer_software_digest"],
            signing_key_id=semantic["signing_key_id"],
            seed_close_result_name="cycle-score-seed-close.result.json")


def test_runtime_verifies_treatment_attestation_packet(monkeypatch):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    treatment_binding = build_cycle_treatment_binding(
        treatment_id="primitive", task_digest="sha256:" + "1" * 64,
        protocol_digest="sha256:" + "c" * 64,
        source_archive_digest="sha256:" + "d" * 64,
        search_implementation_digest="sha256:" + "e" * 64,
        max_candidate_evaluations=100)
    attestation = create_cycle_treatment_attestation(
        binding=treatment_binding, scorer_software_digest="sha256:" + "f" * 64,
        signing_key_id="cycle-oracle-test", signer=key.sign)
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_oracle_packet:v1",
        "action": "treatment_binding_attestation",
        "cohort_digest": "sha256:" + "a" * 64,
        "seed_cohort_digest": "sha256:" + "b" * 64,
        "generation_index": 0,
        "arm_condition": "no-library-no-history",
        "protocol_digest": treatment_binding["protocol_digest"],
        "scorer_software_digest": "sha256:" + "f" * 64,
        "signing_key_id": "cycle-oracle-test",
        "task_digest": treatment_binding["task_digest"],
        "treatment_binding": treatment_binding,
        "attestation": attestation,
        "answer_values_revealed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    packet = {**semantic, "packet_digest": _digest(semantic),
        "oracle_public_key_hex": public.hex()}
    monkeypatch.setattr(CycleLifecycleRuntime, "oracle_request",
        lambda self, *, request_name, payload: (packet, None))
    runtime = object.__new__(CycleLifecycleRuntime)
    checked, measurement = runtime.attest_treatment_binding(
        request_name="cycle-score-test-treatment.json",
        treatment_binding=treatment_binding,
        cohort_digest=semantic["cohort_digest"],
        seed_cohort_digest=semantic["seed_cohort_digest"],
        generation_index=0, arm_condition=semantic["arm_condition"],
        protocol_digest=semantic["protocol_digest"],
        scorer_software_digest=semantic["scorer_software_digest"],
        signing_key_id=semantic["signing_key_id"], oracle_public_key=public)
    assert checked["treatment_binding"] == treatment_binding
    assert measurement is None

    tampered = {**packet, "task_digest": "sha256:" + "2" * 64}
    monkeypatch.setattr(CycleLifecycleRuntime, "oracle_request",
        lambda self, *, request_name, payload: (tampered, None))
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_treatment_attestation_invalid"):
        runtime.attest_treatment_binding(
            request_name="cycle-score-test-treatment.json",
            treatment_binding=treatment_binding,
            cohort_digest=semantic["cohort_digest"],
            seed_cohort_digest=semantic["seed_cohort_digest"],
            generation_index=0, arm_condition=semantic["arm_condition"],
            protocol_digest=semantic["protocol_digest"],
            scorer_software_digest=semantic["scorer_software_digest"],
            signing_key_id=semantic["signing_key_id"], oracle_public_key=public)


def test_lifecycle_checkpoint_rejects_skipped_or_out_of_order_closes():
    checkpoint = new_lifecycle_checkpoint(
        protocol_digest="sha256:" + "a" * 64)

    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stage_order_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage="generation_0_closed", evidence_digest="sha256:" + "b" * 64)

    checkpoint = advance_lifecycle_checkpoint(checkpoint=checkpoint,
        stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stage_order_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage=LIFECYCLE_STAGES[2], evidence_digest="sha256:" + "c" * 64)


def test_lifecycle_checkpoint_accumulates_bounded_process_costs():
    checkpoint = new_lifecycle_checkpoint(
        protocol_digest="sha256:" + "a" * 64)
    checkpoint = advance_lifecycle_checkpoint(checkpoint=checkpoint,
        stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
        process_measurements=[{"wall_clock_ns": 10, "cpu_time_ns": 7,
            "peak_memory_bytes": 100, "receipt_ref": {
                "request_digest": "sha256:" + "1" * 64,
                "record_digest": "sha256:" + "2" * 64}},
            {"wall_clock_ns": 15, "cpu_time_ns": None,
                "peak_memory_bytes": None, "receipt_ref": {
                    "request_digest": "sha256:" + "3" * 64,
                    "record_digest": "sha256:" + "4" * 64}}])

    assert checkpoint["completed_stages"] == [LIFECYCLE_STAGES[0]]
    assert checkpoint["process_cost"] == {"process_count": 2,
        "wall_clock_ns": 25, "cpu_time_ns": 7,
        "cpu_measurement_count": 1, "peak_memory_bytes": 100,
        "peak_memory_measurement_count": 1}
    assert len(checkpoint["stage_process_cost_receipts"][
        LIFECYCLE_STAGES[0]]) == 2
    assert checkpoint["legacy_unbound_process_count"] == 0


def test_checkpoint_binds_cost_receipts_and_marks_legacy_costs_unbound():
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    old = supervisor._seal_checkpoint({
        "schema_version": "sentientos.boolean_cycle_lifecycle_checkpoint:v1",
        "protocol_digest": "sha256:" + "a" * 64,
        "completed_stages": [LIFECYCLE_STAGES[0]],
        "stage_evidence_digests": {LIFECYCLE_STAGES[0]:
            "sha256:" + "b" * 64},
        "process_cost": {"process_count": 2, "wall_clock_ns": 30,
            "cpu_time_ns": 20, "cpu_measurement_count": 2,
            "peak_memory_bytes": 100, "peak_memory_measurement_count": 2},
        "authority": False,
    })
    receipt_ref = {"request_digest": "sha256:" + "c" * 64,
        "record_digest": "sha256:" + "d" * 64}
    current = advance_lifecycle_checkpoint(checkpoint=old,
        stage=LIFECYCLE_STAGES[1], evidence_digest="sha256:" + "e" * 64,
        process_measurements=[{"wall_clock_ns": 9, "cpu_time_ns": 4,
            "peak_memory_bytes": 55, "receipt_ref": receipt_ref}])

    assert current["schema_version"] == (
        "sentientos.boolean_cycle_lifecycle_checkpoint:v2")
    assert current["legacy_unbound_process_count"] == 2
    assert current["stage_process_cost_receipts"] == {
        LIFECYCLE_STAGES[0]: [], LIFECYCLE_STAGES[1]: [receipt_ref]}
    assert current["process_cost"]["process_count"] == 3


def test_checkpoint_rejects_unbound_or_duplicate_cost_receipts():
    checkpoint = new_lifecycle_checkpoint(protocol_digest="sha256:" + "a" * 64)
    base = {"wall_clock_ns": 10, "cpu_time_ns": 7,
        "peak_memory_bytes": 100}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_process_cost_receipt_binding_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
            process_measurements=[base])

    receipt_ref = {"request_digest": "sha256:" + "1" * 64,
        "record_digest": "sha256:" + "2" * 64}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_process_cost_receipt_binding_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
            process_measurements=[{**base, "receipt_ref": receipt_ref},
                {**base, "receipt_ref": receipt_ref}])


def test_cost_receipt_audit_separates_bound_receipts_from_stale_extras():
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt:v1",
        "role": "runner", "arm_condition": "library-no-history",
        "request_name": "target-g0-lib-none-t0-p0.json",
        "payload_digest": "sha256:" + "3" * 64,
        "response": {"response_digest": "sha256:" + "4" * 64},
        "wall_clock_ns": 11, "cpu_time_ns": 7,
        "peak_memory_bytes": 100}
    semantic["request_digest"] = supervisor._digest({
        "role": semantic["role"], "arm_condition": semantic["arm_condition"],
        "request_name": semantic["request_name"],
        "payload_digest": semantic["payload_digest"]})
    record_digest = supervisor._digest(semantic)
    receipt_ref = {"request_digest": semantic["request_digest"],
        "record_digest": record_digest}
    checkpoint = advance_lifecycle_checkpoint(
        checkpoint=new_lifecycle_checkpoint(protocol_digest="sha256:" + "a" * 64),
        stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
        process_measurements=[{"wall_clock_ns": 11, "cpu_time_ns": 7,
            "peak_memory_bytes": 100, "receipt_ref": receipt_ref}])
    record = {**semantic, "record_digest": record_digest}
    extra = {**record, "request_digest": "sha256:" + "5" * 64,
        "record_digest": "sha256:" + "6" * 64}
    report = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=[record, extra])

    assert report["complete"] is True
    assert report["scope"] == (
        "checkpoint-referenced-receipts-with-runtime-observation-check")
    assert report["complete_process_costs_validated"] is False
    assert report["runtime_observed_calls_all_checkpoint_bound"] is False
    assert report["audit_digest"] == supervisor._digest({
        key: value for key, value in report.items() if key != "audit_digest"})
    assert report["bound_receipt_count"] == 1
    assert report["unbound_extra_receipt_count"] == 1
    assert report["bound_totals_match_checkpoint"] is True

    observed = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=[record, extra],
        observed_process_cost_receipt_refs=[receipt_ref])
    assert observed["runtime_observed_process_call_count"] == 1
    assert observed["runtime_observed_calls_all_checkpoint_bound"] is True
    assert observed["runtime_observed_calls_missing_checkpoint_binding_count"] == 0
    assert observed["checkpoint_refs_not_runtime_observed_count"] == 0
    assert observed["runtime_observed_record_digest_mismatch_count"] == 0

    digest_mismatch = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=[record],
        observed_process_cost_receipt_refs=[{
            "request_digest": receipt_ref["request_digest"],
            "record_digest": "sha256:" + "6" * 64}])
    assert digest_mismatch["complete"] is False
    assert digest_mismatch["runtime_observed_record_digest_mismatch_count"] == 1

    omitted = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=[record],
        observed_process_cost_receipt_refs=[{
            "request_digest": "sha256:" + "5" * 64,
            "record_digest": "sha256:" + "6" * 64}])
    assert omitted["complete"] is False
    assert omitted["runtime_observed_calls_all_checkpoint_bound"] is False
    assert omitted["runtime_observed_calls_missing_checkpoint_binding_count"] == 1
    assert omitted["checkpoint_refs_not_runtime_observed_count"] == 1

    missing = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=[extra])
    assert missing["complete"] is False
    assert missing["missing_receipt_count"] == 1


def test_runtime_tracks_each_observed_process_cost_receipt():
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    runtime = object.__new__(supervisor.CycleLifecycleRuntime)
    receipt_ref = {"request_digest": "sha256:" + "7" * 64,
        "record_digest": "sha256:" + "8" * 64}

    runtime._record_observed_process_cost_receipt({
        "wall_clock_ns": 10, "cpu_time_ns": 4,
        "peak_memory_bytes": 20, "receipt_ref": receipt_ref})

    assert runtime.observed_process_cost_receipt_refs() == [receipt_ref]


def test_runtime_reloads_only_checkpoint_bound_cost_receipts(tmp_path,
        monkeypatch):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt:v1",
        "role": "runner", "arm_condition": "library-no-history",
        "request_name": "target-g0-lib-none-t0-p0.json",
        "payload_digest": "sha256:" + "3" * 64,
        "response": {"response_digest": "sha256:" + "4" * 64},
        "wall_clock_ns": 11, "cpu_time_ns": 7,
        "peak_memory_bytes": 100}
    semantic["request_digest"] = supervisor._digest({
        "role": semantic["role"], "arm_condition": semantic["arm_condition"],
        "request_name": semantic["request_name"],
        "payload_digest": semantic["payload_digest"]})
    record = {**semantic, "record_digest": supervisor._digest(semantic)}
    receipt_ref = {"request_digest": record["request_digest"],
        "record_digest": record["record_digest"]}
    checkpoint = advance_lifecycle_checkpoint(
        checkpoint=new_lifecycle_checkpoint(protocol_digest="sha256:" + "a" * 64),
        stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
        process_measurements=[{"wall_clock_ns": 11, "cpu_time_ns": 7,
            "peak_memory_bytes": 100, "receipt_ref": receipt_ref}])
    runtime = object.__new__(supervisor.CycleLifecycleRuntime)
    monkeypatch.setattr(supervisor, "PROCESS_COSTS", tmp_path)
    monkeypatch.setattr(runtime, "_process_cost_directory", lambda: None)
    monkeypatch.setattr(runtime, "_read_json", lambda **kwargs: record)

    records = runtime.load_checkpoint_process_cost_receipts(
        checkpoint=checkpoint)

    assert records == [record]
    report = supervisor.audit_lifecycle_process_cost_receipts(
        checkpoint=checkpoint, receipt_records=records)
    assert report["complete"] is True
    assert report["bound_process_cost"] == checkpoint["process_cost"]


def test_lifecycle_checkpoint_rejects_tampering_and_invalid_costs():
    checkpoint = new_lifecycle_checkpoint(
        protocol_digest="sha256:" + "a" * 64)
    tampered = {**checkpoint, "protocol_digest": "sha256:" + "b" * 64}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_checkpoint_invalid"):
        advance_lifecycle_checkpoint(checkpoint=tampered,
            stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "c" * 64)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_process_measurement_invalid"):
        advance_lifecycle_checkpoint(checkpoint=checkpoint,
            stage=LIFECYCLE_STAGES[0], evidence_digest="sha256:" + "b" * 64,
            process_measurements=[{"wall_clock_ns": -1,
                "cpu_time_ns": None, "peak_memory_bytes": None}])


def test_private_stitch_template_inventory_loader_binds_archive_and_path(
        tmp_path, monkeypatch):
    from tools.stitch_program_candidate_search import (
        TEMPLATE_INVENTORY_SCHEMA,
    )
    from tools.prepare_stitch_program_template_inventory import (
        stitch_inventory_name,
    )

    archive_digest = "sha256:" + "1" * 64
    semantic = {
        "schema_version": TEMPLATE_INVENTORY_SCHEMA,
        "source_archive_digest": archive_digest,
        "source_result_digest": "sha256:" + "2" * 64,
        "source_input_type": "text",
        "source_output_type": "boolean",
        "source_skill_digests": ["sha256:" + "3" * 64,
            "sha256:" + "4" * 64],
        "stitch_version": "0.1.29",
        "iterations_requested": 1,
        "max_arity": 3,
        "all_source_round_trips_verified": True,
        "template_count": 0,
        "templates": [],
        "qualification_inherited": False,
        "target_qualification_status": "unqualified",
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    inventory = {**semantic, "inventory_digest": _digest(semantic)}
    runtime = object.__new__(CycleLifecycleRuntime)
    monkeypatch.setattr(supervisor, "PRIVATE", tmp_path / "private")
    runtime._uid = {supervisor.CUSTODIAN: 101}
    runtime._gid = {supervisor.SEALED_GROUP: 202}
    calls = []

    def read_json(**kwargs):
        calls.append(kwargs)
        return inventory

    monkeypatch.setattr(runtime, "_read_json", read_json)

    assert runtime.load_private_stitch_template_inventory(
        expected_archive_digest=archive_digest) == inventory
    assert calls == [{
        "path": tmp_path / "private" / stitch_inventory_name(
            archive_digest=archive_digest),
        "owner": 101,
        "group": 202,
        "mode": 0o440,
    }]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_stitch_template_inventory_invalid"):
        runtime.load_private_stitch_template_inventory(
            expected_archive_digest="sha256:" + "5" * 64)


@pytest.mark.parametrize("target_count", [2, 6])
def test_full_lifecycle_coordinator_orders_all_stages_without_real_children(
        monkeypatch, target_count):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    root = Path(__file__).resolve().parents[1]
    plan = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=target_count)
    source, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["source_design_digest"])
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=target_count)
    state = {"checkpoint": None, "stages": []}
    monkeypatch.setattr(supervisor, "load_lifecycle_checkpoint",
        lambda: state["checkpoint"])
    def save(checkpoint):
        state["checkpoint"] = checkpoint
        return checkpoint["state_digest"]
    monkeypatch.setattr(supervisor, "save_lifecycle_checkpoint", save)

    class FakeRuntime:
        repository_root = root

        @staticmethod
        def process_cost_record(measurement):
            return measurement

        def run_os_boundary_preflight(self, *,
                target_tasks_per_generation=2,
                target_family="text-procedure-v1",
                target_depths_by_generation=None,
                target_profile_ids_by_generation=None,
                external_source_evidence_digest=None,
                include_stitch_treatment_comparison=False,
                include_procedure_history_treatment=False):
            preflight_plan = build_lifecycle_protocol_plan(
                repository_root=root,
                target_tasks_per_generation=target_tasks_per_generation,
                target_family=target_family,
                target_depths_by_generation=target_depths_by_generation,
                target_profile_ids_by_generation=(
                    target_profile_ids_by_generation),
                external_source_evidence_digest=(
                    external_source_evidence_digest),
                include_stitch_treatment_comparison=(
                    include_stitch_treatment_comparison),
                include_procedure_history_treatment=(
                    include_procedure_history_treatment))
            return {"status": "passed", "authority": False,
                "protocol_digest": preflight_plan["protocol_digest"]}

        def oracle_public_identity(self):
            return ({"signing_key_id": "cycle-oracle-0123456789abcdef",
                "oracle_public_key_hex": "a" * 64, "authority": False}, None)

        def load_private_roster(self, *, roster_kind):
            return {"source": source, "seed": seed,
                "target": cohort}[roster_kind]

        def load_checkpoint_process_cost_receipts(self, *, checkpoint):
            return []

        def custodian_action(self, *, request_name, payload):
            action = payload["action"]
            if action == "prepare_source":
                summary = {"source_seed_cohort_digest": _digest(source),
                    "protocol_digest": plan["protocol_digest"],
                    "source_task_count": 18, "answer_values_recorded": False}
            elif action == "build_archive":
                summary = {"status": "scored_cycle_seed_archive_published",
                    "archive_digest": "sha256:" + "b" * 64,
                    "source_close_digest": "sha256:" + "c" * 64,
                    "answer_values_recorded": False,
                    "heldout_answers_accessed": False}
            elif action == "publish_library_inventory":
                summary = {"status": "answer_free_library_inventory_published",
                    "procedure_archive_digest": "sha256:" + "b" * 64,
                    "answer_values_recorded": False}
            else:
                summary = {"cohort_digest": _digest(cohort),
                    "seed_cohort_digest": _digest(seed),
                    "protocol_digest": plan["protocol_digest"],
                    "cycle_task_count": target_count * 3,
                    "seed_task_count": 18,
                    "target_tasks_per_generation": target_count,
                    "target_family": "text-procedure-v1",
                    "answer_values_recorded": False}
            semantic = {"action": action, "result_summary": summary,
                "authority": False}
            state["stages"].append(action)
            return {**semantic, "result_digest": _digest(semantic)} , None

    close_count = {"seed": 0, "generation": 0}
    def fake_seed(**kwargs):
        close_count["seed"] += 1
        digest = "sha256:" + ("c" if kwargs.get("source") else "d") * 64
        return ({"close_digest": digest}, [], [])
    monkeypatch.setattr(supervisor, "acquire_seed_roster", fake_seed)
    def fake_generation(**kwargs):
        index = kwargs["generation_index"]
        close_count["generation"] += 1
        receipt = {"generation_index": index,
            "close_digest": "sha256:" + str(index + 1) * 64,
            "condition_scores": {condition: [{
                "task_digest": "sha256:" + str(index + 1) * 64,
                "heldout_accuracy_numerator": 1,
                "heldout_accuracy_denominator": 2}
                for index in range(target_count)]
                for condition in CYCLE_CONDITIONS}}
        tasks = {condition: [{"acquisition_status": "qualified",
            "task_digest": "sha256:" + str(index + 1) * 64,
            "task_depth": 1,
            "search_work": {"candidate_evaluations": 4},
            "acquisition_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "per_task_policy_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "shared_policy_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "process_cost": {"wall_clock_ns": 1, "cpu_time_ns": 1,
                "peak_memory_bytes": 1}}
            for index in range(target_count)]
            for condition in CYCLE_CONDITIONS}
        return ({"close_receipt": receipt}, tasks, [], None)
    monkeypatch.setattr(supervisor, "acquire_target_generation", fake_generation)

    runtime = FakeRuntime()
    result = run_cumulative_acquisition_lifecycle(
        runtime=runtime, target_tasks_per_generation=target_count)
    replayed = run_cumulative_acquisition_lifecycle(
        runtime=runtime, target_tasks_per_generation=target_count)

    assert replayed == result
    assert result["completed_stages"] == list(LIFECYCLE_STAGES)
    assert result["model_inference"] is False
    assert result["gpu"] is False
    assert result["target_tasks_per_generation"] == target_count
    assert result["target_family"] == "text-procedure-v1"
    assert result["process_cost_receipt_audit"]["complete"] is True
    assert result["process_cost_receipt_audit"]["bound_receipt_count"] == 0
    assert result["process_cost_receipt_audit"]["scope"] == (
        "checkpoint-referenced-receipts-with-runtime-observation-check")
    assert result["process_cost_receipt_audit"][
        "complete_process_costs_validated"] is False
    assert close_count == {"seed": 4, "generation": 6}
    assert state["stages"] == ["prepare_source", "build_archive",
        "publish_library_inventory", "prepare_confirmatory"] * 2
    assert all(row["answer_values_revealed"] is False
        for row in result["generations"])


def test_procedure_history_lifecycle_feeds_each_closed_archive_forward(
        monkeypatch):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    root = Path(__file__).resolve().parents[1]
    plan = build_lifecycle_protocol_plan(repository_root=root,
        target_tasks_per_generation=2, include_procedure_history_treatment=True)
    source, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["source_design_digest"])
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest=plan["cycle_design_digest"],
        target_tasks_per_generation=2)
    state = {"checkpoint": None, "history_calls": []}
    monkeypatch.setattr(supervisor, "load_lifecycle_checkpoint",
        lambda: state["checkpoint"])

    def save(checkpoint):
        state["checkpoint"] = checkpoint
        return checkpoint["state_digest"]

    monkeypatch.setattr(supervisor, "save_lifecycle_checkpoint", save)

    class FakeRuntime:
        repository_root = root

        @staticmethod
        def process_cost_record(measurement):
            return measurement

        def run_os_boundary_preflight(self, *,
                target_tasks_per_generation=2, target_family="text-procedure-v1",
                target_depths_by_generation=None,
                target_profile_ids_by_generation=None,
                external_source_evidence_digest=None,
                include_stitch_treatment_comparison=False,
                include_procedure_history_treatment=False):
            bound = build_lifecycle_protocol_plan(
                repository_root=root,
                target_tasks_per_generation=target_tasks_per_generation,
                target_family=target_family,
                target_depths_by_generation=target_depths_by_generation,
                target_profile_ids_by_generation=(
                    target_profile_ids_by_generation),
                external_source_evidence_digest=(
                    external_source_evidence_digest),
                include_stitch_treatment_comparison=(
                    include_stitch_treatment_comparison),
                include_procedure_history_treatment=(
                    include_procedure_history_treatment))
            return {"status": "passed", "authority": False,
                "protocol_digest": bound["protocol_digest"]}

        def oracle_public_identity(self):
            return ({"signing_key_id": "cycle-oracle-test",
                "oracle_public_key_hex": "a" * 64, "authority": False}, None)

        def load_private_roster(self, *, roster_kind):
            return {"source": source, "seed": seed,
                "target": cohort}[roster_kind]

        def load_private_cycle_library_inventory(self, *,
                expected_archive_digest, output_type="boolean"):
            return {"procedure_archive_digest": expected_archive_digest,
                "inventory_digest": "sha256:" + "b" * 64,
                "input_type": "text", "output_type": output_type,
                "candidates": [{"source_skill_id": "seed-procedure"}]}

        def load_checkpoint_process_cost_receipts(self, *, checkpoint):
            return []

        def custodian_action(self, *, request_name, payload):
            action = payload["action"]
            if action == "prepare_source":
                summary = {"source_seed_cohort_digest": _digest(source),
                    "protocol_digest": plan["protocol_digest"],
                    "source_task_count": 18,
                    "answer_values_recorded": False}
            elif action == "build_archive":
                summary = {"status": "scored_cycle_seed_archive_published",
                    "archive_digest": "sha256:" + "1" * 64,
                    "source_close_digest": "sha256:" + "7" * 64,
                    "answer_values_recorded": False,
                    "heldout_answers_accessed": False}
            elif action == "publish_library_inventory":
                summary = {"status": "answer_free_library_inventory_published",
                    "procedure_archive_digest": "sha256:" + "1" * 64,
                    "answer_values_recorded": False}
            elif action == "build_procedure_history_generation_material":
                generation = payload["generation_index"]
                prior_digest = payload[
                    "prior_cumulative_archive_digest"]
                archive_digest = (prior_digest if generation == 1 else
                    "sha256:" + ("3" if generation == 0 else "5") * 64)
                qualified_count = 0 if generation == 1 else 1
                candidate_growth = 1 if generation < 2 else 2
                archive_advanced = archive_digest != (
                    "sha256:" + "1" * 64)
                receipt = {"schema_version":
                        "sentientos.boolean_procedure_cycle_generation_material:v1",
                    "treatment_version": "v2",
                    "generation_treatment_id": "retained_cumulative",
                    "generation_index": generation,
                    "seed_archive_digest": "sha256:" + "1" * 64,
                    "prior_cumulative_archive_digest": prior_digest,
                    "cumulative_archive_digest": archive_digest,
                    "inventory_pair_digest": "sha256:" + "4" * 64,
                    "qualified_procedure_count": qualified_count,
                    "archive_advanced": archive_advanced,
                    "candidate_growth": candidate_growth,
                    "answer_values_recorded": False, "authority": False}
                receipt["material_digest"] = _digest(receipt)
                archive_name = (f"cycle-procedure-history-v2-g{generation}-"
                    f"{archive_digest[7:]}.json")
                inventory = {"procedure_archive_digest": archive_digest,
                    "inventory_digest": "sha256:" + (
                        "5" if archive_digest.endswith("3" * 64)
                        else "6") * 64,
                    "input_type": "text", "output_type": "boolean",
                    "candidates": [{"source_skill_id": "seed-procedure"}]}
                cumulative_candidates = [*inventory["candidates"],
                    {"source_skill_id": "qualified-g0"}]
                if generation == 2:
                    cumulative_candidates.append({
                        "source_skill_id": "qualified-g2"})
                summary = {"schema_version": receipt["schema_version"],
                    "generation_index": generation,
                    "prior_archive_digest": prior_digest,
                    "cumulative_archive_digest": archive_digest,
                    "archive_name": archive_name,
                    "material_receipt": receipt,
                    "static_inventory": inventory,
                    "cumulative_inventory": {**inventory,
                        "inventory_digest": "sha256:" + (
                            "6" if archive_digest.endswith("3" * 64)
                            else "7") * 64,
                        "candidates": cumulative_candidates},
                    "answer_values_recorded": False, "authority": False}
                state["history_calls"].append((generation, payload))
            else:
                summary = {"cohort_digest": _digest(cohort),
                    "seed_cohort_digest": _digest(seed),
                    "protocol_digest": plan["protocol_digest"],
                    "cycle_task_count": 6, "seed_task_count": 18,
                    "target_tasks_per_generation": 2,
                    "target_family": "text-procedure-v1",
                    "answer_values_recorded": False}
            semantic = {"action": action, "result_summary": summary,
                "authority": False}
            return {**semantic, "result_digest": _digest(semantic)}, None

    monkeypatch.setattr(supervisor, "acquire_seed_roster",
        lambda **kwargs: ({"close_digest": "sha256:" + "7" * 64}, [], []))
    monkeypatch.setattr(supervisor, "acquire_target_generation",
        lambda **kwargs: ({"close_receipt": {
            "generation_index": kwargs["generation_index"],
            "close_digest": "sha256:" + str(
                kwargs["generation_index"] + 8) * 64,
            "condition_scores": {condition: [{
                "task_digest": "sha256:" + str(index + 1) * 64,
                "heldout_accuracy_numerator": 1,
                "heldout_accuracy_denominator": 2}
                for index in range(2)]
                for condition in CYCLE_CONDITIONS}}},
            {condition: [{"acquisition_status": "qualified",
                "task_digest": "sha256:" + str(index + 1) * 64,
                "task_depth": 1,
                "search_work": {"candidate_evaluations": 4},
                "acquisition_process_cost": {"wall_clock_ns": 1,
                    "cpu_time_ns": 1, "peak_memory_bytes": 1},
                "per_task_policy_process_cost": {"wall_clock_ns": 1,
                    "cpu_time_ns": 1, "peak_memory_bytes": 1},
                "shared_policy_process_cost": {"wall_clock_ns": 1,
                    "cpu_time_ns": 1, "peak_memory_bytes": 1},
                "process_cost": {"wall_clock_ns": 1,
                    "cpu_time_ns": 1, "peak_memory_bytes": 1}}
                for index in range(2)] for condition in CYCLE_CONDITIONS},
            [], None))

    def fake_treatment(**kwargs):
        index = kwargs["generation_index"]
        state.setdefault("treatment_inputs", []).append((index,
            kwargs["treatment_inventories"]))
        ids = ["primitive", "retained_static", "retained_cumulative"]
        task_results = {}
        final_scores = {}
        for treatment in ids:
            task_results[treatment] = []
            final_scores[treatment] = {}
            for task_index in range(2):
                task_digest = "sha256:" + str(task_index + 1) * 64
                task_results[treatment].append({
                    "task_digest": task_digest,
                    "task_depth": 1,
                    "acquisition_status": "qualified",
                    "candidate_evaluations": 5,
                    "candidate_example_evaluations": 10,
                    "process_cost": {"wall_clock_ns": 1,
                        "cpu_time_ns": 1, "peak_memory_bytes": 1},
                    "_runner_packet": {"schema_version":
                        "sentientos.boolean_procedure_cycle_treatment_output:v1",
                        "fixture": treatment}})
                final_scores[treatment][task_digest] = {
                    "qualification_score": {"candidate_qualified": True},
                    "heldout_score": {
                        "heldout_accuracy_numerator": 1,
                        "heldout_accuracy_denominator": 1}}
        return ({"close_receipt": {"generation_index": index,
            "close_digest": "sha256:" + str(index + 3) * 64,
            "source_archive_digest": kwargs["procedure_archive_digest"],
            "qualification_complete_before_heldout_scoring": True},
            "final_score_packets": final_scores}, task_results, [], None)

    monkeypatch.setattr(supervisor, "acquire_treatment_generation",
        fake_treatment)
    monkeypatch.setattr(
        "tools.boolean_procedure_cycle_library.verify_cycle_library_candidate_inventory",
        lambda **kwargs: dict(kwargs["inventory"]))

    result = run_cumulative_acquisition_lifecycle(runtime=FakeRuntime(),
        target_tasks_per_generation=2,
        include_procedure_history_treatment=True)
    replayed = run_cumulative_acquisition_lifecycle(runtime=FakeRuntime(),
        target_tasks_per_generation=2,
        include_procedure_history_treatment=True)

    assert replayed == result
    assert result["completed_stages"] == list(
        PROCEDURE_HISTORY_LIFECYCLE_STAGES)
    treatment = result["procedure_history_treatment"]
    assert treatment["next_generation_inventory_handoffs"] == 2
    assert len(treatment["generations"]) == 3
    assert [index for index, _ in state["history_calls"]] == [
        0, 1, 2, 0, 1, 2]
    assert state["history_calls"][1][1]["prior_archive_name"] == (
        "cycle-procedure-history-v2-g0-" + "3" * 64 + ".json")
    assert state["history_calls"][2][1]["source_archive_digest"] == (
        "sha256:" + "1" * 64)
    treatment_inputs = [material for _, material in state["treatment_inputs"]]
    assert treatment_inputs[1]["retained_static"][
        "procedure_archive_digest"] == "sha256:" + "3" * 64
    assert treatment_inputs[1]["retained_static"]["inventory_digest"] == (
        "sha256:" + "5" * 64)
    assert treatment_inputs[1]["retained_cumulative"]["inventory_digest"] == (
        "sha256:" + "6" * 64)
    assert treatment_inputs[2]["retained_static"][
        "procedure_archive_digest"] == "sha256:" + "3" * 64
    assert treatment_inputs[2]["retained_cumulative"]["inventory_digest"] == (
        "sha256:" + "6" * 64)
    assert treatment["generations"][1]["generation_material"][
        "qualified_procedure_count"] == 0
    assert treatment["generations"][1]["generation_material"][
        "candidate_growth"] == 1
    assert treatment["generations"][1]["generation_material"][
        "archive_advanced"] is True


def test_external_source_lifecycle_uses_mode_specific_stages_and_keeps_cost_gap(
        monkeypatch):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor
    import tools.cognition_cycle_custodian_action as custodian_action

    root = Path(__file__).resolve().parents[1]
    evidence_digest = "sha256:" + "e" * 64
    plan = build_lifecycle_protocol_plan(repository_root=root,
        target_family="sequence-procedure-typed-v1",
        external_source_evidence_digest=evidence_digest)
    seed, _ = prepare_cycle_seed_cohort(
        seed_design_digest=plan["seed_design_digest"])
    cohort = {"generations": [{"tasks_by_condition": {
        condition: [{"input_type": "sequence_text",
            "fixture_task_digest": f"g{generation}-t{task_index}"}
            for task_index in range(2)] for condition in CYCLE_CONDITIONS}}
        for generation in range(3)], "target_tasks_per_generation": 2}
    depth_audit_digest = "sha256:" + "c" * 64
    freeze = {"cohort_digest": _digest(cohort),
        "seed_cohort_digest": _digest(seed),
        "protocol_digest": plan["protocol_digest"],
        "sequence_depth_audit": {"audit_digest": depth_audit_digest,
            "cohort_digest": _digest(cohort),
            "generation_depth_verified": True,
            "answer_values_recorded": False,
            "task_certificates": []}}
    monkeypatch.setattr(supervisor, "boolean_procedure_task_digest",
        lambda *, task: "sha256:" + supervisor.hashlib.sha256(
            task["fixture_task_digest"].encode()).hexdigest())
    staged = {"bundle_digest": "sha256:" + "f" * 64, "file_count": 4,
        "authority": False}
    monkeypatch.setattr(custodian_action, "stage_external_source_evidence",
        lambda *, source_directory: staged)
    state = {"checkpoint": None, "actions": []}
    monkeypatch.setattr(supervisor, "load_lifecycle_checkpoint",
        lambda: state["checkpoint"])

    def save(checkpoint):
        state["checkpoint"] = checkpoint
        return checkpoint["state_digest"]

    monkeypatch.setattr(supervisor, "save_lifecycle_checkpoint", save)

    class FakeRuntime:
        repository_root = root

        def run_os_boundary_preflight(self, *,
                target_tasks_per_generation=2,
                target_family="sequence-procedure-typed-v1",
                target_depths_by_generation=None,
                target_profile_ids_by_generation=None,
                external_source_evidence_digest=None,
                include_stitch_treatment_comparison=False,
                include_procedure_history_treatment=False):
            bound = build_lifecycle_protocol_plan(repository_root=root,
                target_tasks_per_generation=target_tasks_per_generation,
                target_family=target_family,
                target_depths_by_generation=target_depths_by_generation,
                target_profile_ids_by_generation=(
                    target_profile_ids_by_generation),
                external_source_evidence_digest=(
                    external_source_evidence_digest),
                include_stitch_treatment_comparison=(
                    include_stitch_treatment_comparison),
                include_procedure_history_treatment=(
                    include_procedure_history_treatment))
            return {"status": "passed", "authority": False,
                "protocol_digest": bound["protocol_digest"]}

        def oracle_public_identity(self):
            return ({"signing_key_id": "cycle-oracle-0123456789abcdef",
                "oracle_public_key_hex": "a" * 64, "authority": False}, None)

        def load_private_roster(self, *, roster_kind):
            return {"seed": seed, "target": cohort}[roster_kind]

        def load_private_freeze(self):
            return freeze

        def load_checkpoint_process_cost_receipts(self, *, checkpoint):
            return []

        def custodian_action(self, *, request_name, payload):
            action = payload["action"]
            state["actions"].append(action)
            if action == "verify_external_source":
                summary = {"schema_version":
                    "sentientos.typed_sequence_external_source_evidence:v1",
                    "evidence_digest": evidence_digest,
                    "archive_digest": "sha256:" + "b" * 64,
                    "candidate_count": 16, "production_eligible": False,
                    "source_task_count": 8,
                    "authority": False}
            elif action == "import_external_source":
                summary = {"status":
                    "verified_external_source_archive_published",
                    "archive_digest": "sha256:" + "b" * 64,
                    "evidence_digest": evidence_digest,
                    "candidate_count": 16,
                    "fresh_target_qualification_required": True,
                    "historical_process_cost_complete": False,
                    "authority": False}
            elif action == "publish_library_inventory":
                summary = {"status": "answer_free_library_inventory_published",
                    "procedure_archive_digest": "sha256:" + "b" * 64,
                    "output_type": payload.get("output_type", "boolean"),
                    "answer_values_recorded": False}
            else:
                summary = {"cohort_digest": _digest(cohort),
                    "seed_cohort_digest": _digest(seed),
                    "protocol_digest": plan["protocol_digest"],
                    "cycle_task_count": 6, "seed_task_count": 12,
                    "target_tasks_per_generation": 2,
                    "target_family": "sequence-procedure-typed-v1",
                    "sequence_depth_audit_digest": depth_audit_digest,
                    "source_close_digest": None,
                    "external_source_evidence_digest": evidence_digest,
                    "answer_values_recorded": False}
            semantic = {"action": action, "result_summary": summary,
                "authority": False}
            return {**semantic, "result_digest": _digest(semantic)}, None

    monkeypatch.setattr(supervisor, "acquire_seed_roster",
        lambda **kwargs: ({"close_digest": "sha256:" + "d" * 64}, [], []))

    def fake_generation(**kwargs):
        index = kwargs["generation_index"]
        tasks = {condition: [{
            "task_digest": f"task-g{index}-{condition_index}-{task_index}",
            "task_depth": 1,
            "acquisition_status": "qualified",
            "search_work": {"candidate_evaluations": 4},
            "acquisition_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "per_task_policy_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "shared_policy_process_cost": {"wall_clock_ns": 1,
                "cpu_time_ns": 1, "peak_memory_bytes": 1},
            "process_cost": {"wall_clock_ns": 1, "cpu_time_ns": 1,
                "peak_memory_bytes": 1}}
            for task_index in range(2)]
            for condition_index, condition in enumerate(CYCLE_CONDITIONS)}
        receipt = {"generation_index": index,
            "close_digest": "sha256:" + str(index + 1) * 64,
            "condition_scores": {condition: [{
                "task_digest": f"task-g{index}-{condition_index}-{task_index}",
                "heldout_accuracy_numerator": 1,
                "heldout_accuracy_denominator": 2}
                for task_index in range(2)]
            for condition_index, condition in enumerate(CYCLE_CONDITIONS)}}
        return {"close_receipt": receipt}, tasks, [], None

    monkeypatch.setattr(supervisor, "acquire_target_generation",
        fake_generation)
    result = run_cumulative_acquisition_lifecycle(runtime=FakeRuntime(),
        target_family="sequence-procedure-typed-v1", external_source=True,
        external_source_directory="<private test directory>")

    assert result["completed_stages"] == list(EXTERNAL_SOURCE_LIFECYCLE_STAGES)
    assert result["source_close_digest"] is None
    assert result["source_mode"] == "external_retained_archive"
    assert result["external_source_evidence_digest"] == evidence_digest
    assert result["historical_source_process_cost_complete"] is False
    assert state["actions"] == ["verify_external_source",
        "import_external_source", "publish_library_inventory",
        "prepare_confirmatory"]


def test_persistent_lifecycle_checkpoint_requires_root_wsl():
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_root_wsl_required"):
        load_lifecycle_checkpoint()


def test_checkpoint_size_bound_admits_full_cycle_accounting():
    observed_checkpoint_size = 1_203_934
    assert supervisor._checkpoint_file_size_allowed(observed_checkpoint_size)
    assert supervisor._checkpoint_file_size_allowed(
        supervisor.MAX_LIFECYCLE_CHECKPOINT_FILE_BYTES)
    assert not supervisor._checkpoint_file_size_allowed(
        supervisor.MAX_LIFECYCLE_CHECKPOINT_FILE_BYTES + 1)
    assert not supervisor._checkpoint_file_size_allowed(-1)
    assert not supervisor._checkpoint_file_size_allowed(True)


def test_runtime_request_names_are_role_specific_and_path_safe():
    assert _valid_runtime_request_name(role="oracle",
        request_name="cycle-score-seed-close.json")
    assert _valid_runtime_request_name(role="oracle",
        request_name="source-seed-close.json")
    assert not _valid_runtime_request_name(role="oracle",
        request_name="../source-seed-close.json")
    assert not _valid_runtime_request_name(role="oracle",
        request_name="runner-request.json")
    assert _valid_runtime_request_name(role="runner",
        request_name="task-0-attempt-0.json")
    assert _valid_runtime_request_name(role="treatment-runner",
        request_name="treatment-task.json")
    assert not _valid_runtime_request_name(role="runner",
        request_name="../task.json")


@pytest.mark.parametrize(("treatment_id", "material_field"), [
    ("primitive", None),
    ("retained_procedure", "library_inventory"),
    ("stitch_abstraction", "stitch_template"),
])
def test_treatment_runner_boundary_accepts_only_bound_packet_shape(
        treatment_id, material_field):
    payload = {"schema_version":
            "sentientos.boolean_procedure_cycle_treatment_request:v1",
        "action": "propose", "treatment_id": treatment_id,
        "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-test",
        "acquisition_release_digest": "sha256:" + "c" * 64,
        "treatment_binding": {}, "treatment_attestation": {},
        "oracle_public_key_hex": "d" * 64,
        "acquisition_release": {}, "max_candidate_evaluations": 100}
    if material_field is not None:
        payload[material_field] = {}
    _validate_treatment_runner_request_payload(treatment_id=treatment_id,
        payload=payload)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_treatment_runner_request_fields_invalid"):
        _validate_treatment_runner_request_payload(
            treatment_id=treatment_id,
            payload={**payload, "unexpected": "answer-material"})


def test_runtime_launches_treatment_request_and_binds_response_digest(
        tmp_path, monkeypatch):
    import tools.cognition_cycle_runner_process as process_adapter

    payload = {"schema_version":
            "sentientos.boolean_procedure_cycle_treatment_request:v1",
        "action": "propose", "treatment_id": "primitive",
        "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-test",
        "acquisition_release_digest": "sha256:" + "c" * 64,
        "treatment_binding": {}, "treatment_attestation": {},
        "oracle_public_key_hex": "d" * 64,
        "acquisition_release": {}, "max_candidate_evaluations": 100}
    response_name = "treat-p0.response.json"
    packet = {"schema_version":
            "sentientos.boolean_procedure_cycle_treatment_output:v1",
        "action": "propose", "treatment_id": "primitive",
        "task_digest": "sha256:" + "e" * 64,
        "state_digest": "sha256:" + "f" * 64,
        "status": "qualification_pending", "search_status": "search_exhausted",
        "program_response": {},
        "proposal_digest": "sha256:" + "1" * 64,
        "candidate_program_digest": None, "candidate_evaluations": 0,
        "candidate_example_evaluations": 0, "authority": False}
    digest = _digest(packet)
    response = {"response_name": response_name,
        "response_digest": digest, "status": "qualification_pending"}
    from tools.cognition_cycle_runner_process import CycleProcessMeasurement
    measurement = CycleProcessMeasurement(role="treatment-runner",
        identity="sc-runner-treat-primitive", termination_status="completed",
        return_code=0, wall_clock_ns=10, cpu_time_ns=8,
        peak_memory_bytes=1000, stdout_digest="sha256:" + "2" * 64,
        stderr_digest="sha256:" + "3" * 64, response=response)
    monkeypatch.setattr(process_adapter, "run_cycle_request",
        lambda **kwargs: measurement)
    monkeypatch.setattr(CycleLifecycleRuntime, "_publish_request",
        lambda *args, **kwargs: "sha256:" + "4" * 64)
    monkeypatch.setattr(CycleLifecycleRuntime, "_process_cost_record",
        lambda *args, **kwargs: None)
    monkeypatch.setattr(CycleLifecycleRuntime, "_read_existing_json",
        lambda *args, **kwargs: None)
    monkeypatch.setattr(CycleLifecycleRuntime, "_raise_for_prior_process_failure",
        lambda *args, **kwargs: None)
    monkeypatch.setattr(CycleLifecycleRuntime, "_complete_child_process",
        lambda self, **kwargs: kwargs["measurement"].response)
    monkeypatch.setattr(CycleLifecycleRuntime, "_read_json",
        lambda *args, **kwargs: packet)
    monkeypatch.setattr(CycleLifecycleRuntime, "_save_process_cost_record",
        lambda *args, **kwargs: {"wall_clock_ns": 10})
    monkeypatch.setattr(CycleLifecycleRuntime,
        "_record_observed_process_cost_receipt", lambda *args: None)

    runtime = object.__new__(CycleLifecycleRuntime)
    runtime._treatment_slugs = {"primitive": "treat-primitive"}
    runtime._uid = {"sentient-custodian": 11, "primitive": 12}
    runtime._gid = {"sc-in-treat-primitive": 21,
        "sc-out-treat-primitive": 22}
    runtime.repository_root = tmp_path
    actual, cost = runtime.treatment_runner_request(
        treatment_id="primitive", request_name="treat-p0.json",
        payload=payload)
    assert actual == packet
    assert cost["wall_clock_ns"] == 10


@pytest.mark.parametrize(("request_name", "expected_timeout"), [
    ("cycle-confirmatory-prepare.json", 1800),
    ("cycle-other-action.json", 900),
])
def test_runtime_uses_bounded_confirmatory_prepare_timeout(
        tmp_path, monkeypatch, request_name, expected_timeout):
    import tools.cognition_cycle_runner_process as process_adapter
    from tools.cognition_cycle_runner_process import CycleProcessMeasurement

    assert expected_timeout <= process_adapter._MAX_TIMEOUT_SECONDS
    response = {"authority": False}
    measurement = CycleProcessMeasurement(role="custodian",
        identity="sentient-custodian", termination_status="completed",
        return_code=0, wall_clock_ns=10, cpu_time_ns=8,
        peak_memory_bytes=1000, stdout_digest="sha256:" + "2" * 64,
        stderr_digest="sha256:" + "3" * 64, response=response)
    observed = {}

    def run_cycle_request(**kwargs):
        observed.update(kwargs)
        return measurement

    monkeypatch.setattr(process_adapter, "run_cycle_request",
        run_cycle_request)
    monkeypatch.setattr(CycleLifecycleRuntime, "_publish_request",
        lambda *args, **kwargs: "sha256:" + "4" * 64)
    monkeypatch.setattr(CycleLifecycleRuntime, "_process_cost_record",
        lambda *args, **kwargs: None)
    monkeypatch.setattr(CycleLifecycleRuntime,
        "_raise_for_prior_process_failure", lambda *args, **kwargs: None)
    monkeypatch.setattr(CycleLifecycleRuntime, "_complete_child_process",
        lambda self, **kwargs: kwargs["measurement"].response)
    monkeypatch.setattr(CycleLifecycleRuntime, "_save_process_cost_record",
        lambda *args, **kwargs: {"wall_clock_ns": 10})
    monkeypatch.setattr(CycleLifecycleRuntime,
        "_record_observed_process_cost_receipt", lambda *args: None)

    runtime = object.__new__(CycleLifecycleRuntime)
    runtime._uid = {supervisor.CUSTODIAN: 11}
    runtime._gid = {supervisor.SEALED_GROUP: 21}
    runtime.repository_root = tmp_path
    actual, cost = runtime.custodian_action(request_name=request_name,
        payload={"action": "test"})

    assert actual == response
    assert cost["wall_clock_ns"] == 10
    assert observed["timeout_seconds"] == expected_timeout


@pytest.mark.parametrize(("treatment_id", "arm_condition", "schema_version"), [
    ("primitive", "no-library-no-history", None),
    ("failure_conflict", "no-library-no-history",
        "sentientos.boolean_procedure_cycle_treatment_binding:v3"),
    ("shared_prefix", "no-library-no-history",
        "sentientos.boolean_procedure_cycle_treatment_binding:v5"),
])
@pytest.mark.parametrize(("search_status", "response_status",
        "candidate_qualified", "feedback_status", "result_status",
        "max_attempts"), [
    ("candidate_found", "candidate", True, "qualified", "qualified", 2),
    ("search_budget_exceeded", "abstained", False,
        "rejected_and_excluded", "search_budget_exceeded", 2),
    ("candidate_found", "candidate", False, "rejected_and_excluded",
        "attempt_limit_reached", 2),
    ("candidate_found", "candidate", (False, True),
        ("rejected_and_excluded", "qualified"), "qualified", 2),
])
def test_runtime_runs_one_treatment_proposal_score_feedback_cycle(monkeypatch,
        treatment_id, arm_condition, schema_version, search_status,
        response_status, candidate_qualified, feedback_status, result_status,
        max_attempts):
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    protocol_digest = "sha256:" + "a" * 64
    scorer_digest = "sha256:" + "b" * 64
    key_id = "cycle-oracle-test"
    task_digest = "sha256:" + "c" * 64
    release_semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": task_digest,
        "examples": [{"probe_id": "p1", "input": ["a"],
            "expected_output": True}],
        "qualification_answers_released": False,
        "heldout_answers_released": False, "authority": False}
    release = {**release_semantic,
        "release_digest": _digest(release_semantic)}
    binding_kwargs = {"treatment_id": treatment_id,
        "task_digest": task_digest, "protocol_digest": protocol_digest,
        "source_archive_digest": "sha256:" + "d" * 64,
        "search_implementation_digest": "sha256:" + "e" * 64,
        "max_candidate_evaluations": 100}
    if schema_version is not None:
        binding_kwargs["schema_version"] = schema_version
    binding = build_cycle_treatment_binding(**binding_kwargs)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=scorer_digest,
        signing_key_id=key_id, signer=key.sign)
    candidate = {"schema_version":
            "sentientos.boolean_procedure_cycle_program_response:v1",
        "task_digest": task_digest, "status": response_status,
        "candidate_program": ([] if response_status == "candidate" else None)}
    proposal = {"action": "propose", "treatment_id": treatment_id,
        "task_digest": task_digest, "status": "qualification_pending",
        "search_status": search_status, "program_response": candidate,
        "candidate_evaluations": 7,
        "candidate_example_evaluations": 14}
    failure_work = {
        "enabled": True, "explanations_derived": 2,
        "applicability_checks": 3, "candidate_programs_pruned": 4,
        "partial_operator_applications": 5,
        "partial_operator_application_budget": 100,
        "noop_cache_entries": 2, "noop_cache_hits": 1,
        "noop_cache_misses": 2, "noop_cache_capacity_bypasses": 0,
        "noop_cache_capacity": 65536,
        "budget_exhausted": False}
    if treatment_id == "failure_conflict":
        proposal["failure_conflict_work"] = failure_work
    if treatment_id == "shared_prefix":
        proposal["shared_prefix_work"] = {"enabled": True,
            "cache_capacity": 8192, "cache_entries": 4,
            "cache_hits": 7, "cache_misses": 7,
            "capacity_bypasses": 0, "operator_applications": 10,
            "operator_applications_avoided": 4,
            "operator_applications_without_cache": 14}
    qualification_results = (candidate_qualified if isinstance(
        candidate_qualified, tuple) else (candidate_qualified,))
    feedback_statuses = (feedback_status if isinstance(
        feedback_status, tuple) else (feedback_status,))
    score_packets = [{"score": {"candidate_qualified": qualified},
        "attestation": {"signature": "synthetic"}}
        for qualified in qualification_results]
    feedback_packets = [{"action": "qualification_feedback",
        "treatment_id": treatment_id, "task_digest": task_digest,
        "status": status} for status in feedback_statuses]
    requests = []
    score_count = 0

    def runner_request(self, *, treatment_id, request_name, payload):
        requests.append((treatment_id, request_name, payload))
        feedback = feedback_packets[min(
            score_count - 1, len(feedback_packets) - 1)]
        return ((proposal if payload["action"] == "propose" else feedback),
            {"wall_clock_ns": 1, "cpu_time_ns": 1,
                "peak_memory_bytes": 100})

    def score_request(self, **kwargs):
        nonlocal score_count
        assert kwargs["response_name"].startswith("treat-p")
        assert kwargs["response_name"].endswith(".response.json")
        assert kwargs["seed_cohort_digest"] == "sha256:" + "f" * 64
        score_packet = score_packets[min(score_count, len(score_packets) - 1)]
        score_count += 1
        return score_packet, {"wall_clock_ns": 2, "cpu_time_ns": 2,
            "peak_memory_bytes": 200}

    monkeypatch.setattr(CycleLifecycleRuntime, "treatment_runner_request",
        runner_request)
    monkeypatch.setattr(CycleLifecycleRuntime, "score_treatment_proposal",
        score_request)
    runtime = object.__new__(CycleLifecycleRuntime)
    runtime._treatment_slugs = {"primitive": "treat-primitive",
        "failure_conflict": "fail-conflict-v3",
        "shared_prefix": "shared-prefix-v5"}
    result, costs = runtime.acquire_treatment_task(
        request_prefix="treat", cohort_digest="sha256:" + "1" * 64,
        seed_cohort_digest="sha256:" + "f" * 64, generation_index=0,
        arm_condition=arm_condition, treatment_binding=binding,
        treatment_binding_attestation=binding_attestation,
        acquisition_release=release, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_digest, signing_key_id=key_id,
        oracle_public_key=public, max_attempts=max_attempts)
    expected_attempts = (max_attempts if result_status == "attempt_limit_reached"
        else len(qualification_results))
    assert result["status"] == result_status
    assert result["runner_response_name"] == (
        f"treat-p{expected_attempts - 1}"
        ".response.json")
    assert [item[2]["action"] for item in requests] == [
        action for _ in range(expected_attempts)
        for action in ("propose", "qualification_feedback")]
    assert len(costs) == 3 * expected_attempts
    multiplier = expected_attempts if treatment_id == "failure_conflict" else 0
    expected_work = {
        "proposal_attempt_count": expected_attempts,
        "candidate_evaluations": 7 * expected_attempts,
        "candidate_example_evaluations": 14 * expected_attempts,
        "failure_conflict_work": {
            "explanations_derived": 2 * multiplier,
            "applicability_checks": 3 * multiplier,
            "candidate_programs_pruned": 4 * multiplier,
            "partial_operator_applications": 5 * multiplier,
            "partial_operator_application_budget": 100 * multiplier,
            "noop_cache_entries": 2 * multiplier,
            "noop_cache_hits": multiplier,
            "noop_cache_misses": 2 * multiplier,
            "noop_cache_capacity_bypasses": 0,
            "noop_cache_capacity": 65536 if multiplier else 0,
            "budget_exhausted": False}}
    if treatment_id == "shared_prefix":
        expected_work["shared_prefix_work"] = {
            "cache_capacity": 8192, "cache_entries": 4,
            "cache_hits": 7 * expected_attempts,
            "cache_misses": 7 * expected_attempts,
            "capacity_bypasses": 0,
            "operator_applications": 10 * expected_attempts,
            "operator_applications_avoided": 4 * expected_attempts,
            "operator_applications_without_cache": 14 * expected_attempts}
    else:
        expected_work["shared_prefix_work"] = {
            "cache_capacity": 0, "cache_entries": 0, "cache_hits": 0,
            "cache_misses": 0, "capacity_bypasses": 0,
            "operator_applications": 0, "operator_applications_avoided": 0,
            "operator_applications_without_cache": 0}
    assert result["cumulative_search_work"] == expected_work, (
        result["cumulative_search_work"])
    if result_status == "attempt_limit_reached":
        assert result["runner_packet"] == proposal
        assert result["qualification_packet"] == score_packets[-1]
        assert result["feedback_packet"] == feedback_packets[-1]


def test_treatment_generation_orchestrator_closes_all_matched_arms(
        monkeypatch):
    import tools.boolean_procedure_cycle_library as cycle_library
    import tools.prepare_cognition_cycle_cohort as cohort_module
    import tools.score_boolean_procedure_cycle_independent as cycle_scorer
    import tools.stitch_program_candidate_search as stitch_search

    protocol = "sha256:" + "a" * 64
    archive = "sha256:" + "b" * 64
    library_digest = "sha256:" + "c" * 64
    template_digest = "sha256:" + "d" * 64
    conditions = {"primitive": "no-library-no-history",
        "retained_procedure": "library-no-history",
        "stitch_abstraction": "ordinary-exposure"}
    cohort = {"generations": [{"tasks_by_condition": {
        condition: [{"fixture_task_digest": f"g{generation}-t{task_index}",
            "program": []}
            for task_index in range(2)] for condition in CYCLE_CONDITIONS}}
        for generation in range(3)]}
    seed = {"fixture": "seed"}
    library = {"procedure_archive_digest": archive,
        "inventory_digest": library_digest, "input_type": "text",
        "output_type": "boolean", "candidates": []}
    template = {"source_archive_digest": archive,
        "template_digest": template_digest, "source_input_type": "text",
        "source_output_type": "boolean", "source_use_count": 4}
    monkeypatch.setattr(cohort_module,
        "audit_boolean_procedure_cycle_roster", lambda **kwargs: {})
    monkeypatch.setattr(cohort_module,
        "audit_cycle_seed_cohort", lambda **kwargs: {})
    monkeypatch.setattr(cycle_library,
        "verify_cycle_library_candidate_inventory",
        lambda **kwargs: dict(kwargs["inventory"]))
    monkeypatch.setattr(stitch_search, "verify_stitch_program_template",
        lambda **kwargs: dict(kwargs["template"]))
    monkeypatch.setattr(supervisor, "boolean_procedure_task_digest",
        lambda *, task: "sha256:" + task["fixture_task_digest"].encode()
            .hex().ljust(64, "0")[:64])
    monkeypatch.setattr(cycle_scorer,
        "release_boolean_procedure_acquisition_examples",
        lambda *, task: {"task_digest": supervisor.boolean_procedure_task_digest(
            task=task), "release_digest": "sha256:" + "e" * 64})

    class FakeRuntime:
        calls = []

        @staticmethod
        def process_cost_record(measurement):
            return measurement

        def attest_treatment_binding(self, **kwargs):
            self.calls.append(("attest", kwargs["treatment_binding"]))
            return {"attestation": {"binding_digest":
                kwargs["treatment_binding"]["binding_digest"]}}, {
                    "wall_clock_ns": 1, "cpu_time_ns": 1,
                    "peak_memory_bytes": 1}

        def acquire_treatment_task(self, **kwargs):
            treatment_id = kwargs["treatment_binding"]["treatment_id"]
            self.calls.append(("acquire", treatment_id, kwargs))
            response_name = kwargs["request_prefix"] + "-p0.response.json"
            packet = {"candidate_evaluations": 9,
                "candidate_example_evaluations": 18}
            status = ("attempt_limit_reached" if len([
                call for call in self.calls if call[0] == "acquire"]) == 1
                else "qualified")
            return {"status": status,
                "runner_response_name": response_name,
                "runner_packet": packet}, [{
                    "wall_clock_ns": 2, "cpu_time_ns": 1,
                    "peak_memory_bytes": 2}]

        def close_treatment_generation(self, **kwargs):
            self.calls.append(("close", kwargs["treatment_results"]))
            assert set(kwargs["treatment_results"]) == set(conditions)
            assert all(len(rows) == 2
                for rows in kwargs["treatment_results"].values())
            return {"close_receipt": {"generation_index": 1,
                "source_archive_digest": archive,
                "close_digest": "sha256:" + "f" * 64}}, {
                    "wall_clock_ns": 3, "cpu_time_ns": 2,
                    "peak_memory_bytes": 3}

    runtime = FakeRuntime()
    packet, results, costs, close_cost = acquire_treatment_generation(
        runtime=runtime, cohort=cohort, seed_cohort=seed,
        generation_index=1, procedure_archive_digest=archive,
        library_inventory=library, stitch_template=template,
        protocol_digest=protocol, scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"k" * 32,
        request_prefix="stitch-treatment")

    assert packet["close_receipt"]["generation_index"] == 1
    assert set(results) == set(conditions)
    assert all(len(rows) == 2 for rows in results.values())
    assert sum(row["acquisition_status"] == "attempt_limit_reached"
        for rows in results.values() for row in rows) == 1
    assert len(costs) == 13
    assert close_cost == {"wall_clock_ns": 3, "cpu_time_ns": 2,
        "peak_memory_bytes": 3}
    acquired = [call for call in runtime.calls if call[0] == "acquire"]
    assert len(acquired) == 6
    by_treatment = {call[1]: call[2] for call in acquired}
    assert by_treatment["primitive"]["library_inventory"] is None
    assert by_treatment["primitive"]["stitch_template"] is None
    assert by_treatment["retained_procedure"]["library_inventory"] == library
    assert by_treatment["stitch_abstraction"]["stitch_template"] == template
    assert all(call[2]["max_attempts"] == 100 for call in acquired)
    assert all(call[2]["treatment_binding"]["max_candidate_evaluations"]
        == 1_000 for call in acquired)


def test_v2_generation_orchestrator_binds_static_and_cumulative_inventories(
        monkeypatch):
    import tools.boolean_procedure_cycle_library as cycle_library
    import tools.prepare_cognition_cycle_cohort as cohort_module
    import tools.score_boolean_procedure_cycle_independent as cycle_scorer

    archive = "sha256:" + "b" * 64
    conditions = {"primitive": "no-library-no-history",
        "retained_static": "library-no-history",
        "retained_cumulative": "ordinary-exposure"}
    cohort = {"generations": [{"tasks_by_condition": {
        condition: [{"fixture_task_digest": f"g{generation}-t{task_index}",
            "program": []}
            for task_index in range(2)] for condition in CYCLE_CONDITIONS}}
        for generation in range(3)]}
    inventories = {
        "retained_static": {"procedure_archive_digest": archive,
            "inventory_digest": "sha256:" + "c" * 64,
            "input_type": "text", "output_type": "boolean",
            "candidates": [{"source_skill_id": "seed-procedure"}]},
        "retained_cumulative": {"procedure_archive_digest": archive,
            "inventory_digest": "sha256:" + "d" * 64,
            "input_type": "text", "output_type": "boolean",
            "candidates": [{"source_skill_id": "seed-procedure"},
                {"source_skill_id": "generation-0-procedure"}]}}
    monkeypatch.setattr(cohort_module,
        "audit_boolean_procedure_cycle_roster", lambda **kwargs: {})
    monkeypatch.setattr(cohort_module,
        "audit_cycle_seed_cohort", lambda **kwargs: {})
    monkeypatch.setattr(cycle_library,
        "verify_cycle_library_candidate_inventory",
        lambda **kwargs: dict(kwargs["inventory"]))
    monkeypatch.setattr(supervisor, "boolean_procedure_task_digest",
        lambda *, task: "sha256:" + task["fixture_task_digest"].encode()
            .hex().ljust(64, "0")[:64])
    monkeypatch.setattr(cycle_scorer,
        "release_boolean_procedure_acquisition_examples",
        lambda *, task: {"task_digest": supervisor.boolean_procedure_task_digest(
            task=task), "release_digest": "sha256:" + "e" * 64})

    class FakeRuntime:
        calls = []

        @staticmethod
        def process_cost_record(measurement):
            return measurement

        def attest_treatment_binding(self, **kwargs):
            self.calls.append(("attest", kwargs["treatment_binding"]))
            return {"attestation": {"binding_digest":
                kwargs["treatment_binding"]["binding_digest"]}}, {
                    "wall_clock_ns": 1, "cpu_time_ns": 1,
                    "peak_memory_bytes": 1}

        def acquire_treatment_task(self, **kwargs):
            treatment_id = kwargs["treatment_binding"]["treatment_id"]
            self.calls.append(("acquire", treatment_id, kwargs))
            response_name = kwargs["request_prefix"] + "-p0.response.json"
            return {"status": "qualified",
                "runner_response_name": response_name,
                "runner_packet": {"candidate_evaluations": 4,
                    "candidate_example_evaluations": 8}}, [{
                        "wall_clock_ns": 2, "cpu_time_ns": 1,
                        "peak_memory_bytes": 2}]

        def close_treatment_generation(self, **kwargs):
            self.calls.append(("close", kwargs))
            assert kwargs["treatment_version"] == "v2"
            assert set(kwargs["treatment_results"]) == set(conditions)
            return {"close_receipt": {"generation_index": 1,
                "source_archive_digest": archive,
                "close_digest": "sha256:" + "f" * 64}}, {
                    "wall_clock_ns": 3, "cpu_time_ns": 2,
                    "peak_memory_bytes": 3}

    runtime = FakeRuntime()
    packet, results, costs, _ = acquire_treatment_generation(
        runtime=runtime, cohort=cohort, seed_cohort={"fixture": "seed"},
        generation_index=1, procedure_archive_digest=archive,
        library_inventory=None, stitch_template=None,
        treatment_version="v2", treatment_inventories=inventories,
        protocol_digest="sha256:" + "a" * 64,
        scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"k" * 32,
        request_prefix="history-treatment")

    assert packet["close_receipt"]["generation_index"] == 1
    assert set(results) == set(conditions)
    assert len(costs) == 13
    acquired = [call for call in runtime.calls if call[0] == "acquire"]
    by_treatment = {call[1]: call[2] for call in acquired}
    assert by_treatment["primitive"]["library_inventory"] is None
    assert by_treatment["retained_static"]["library_inventory"] == (
        inventories["retained_static"])
    assert by_treatment["retained_cumulative"]["library_inventory"] == (
        inventories["retained_cumulative"])
    bound = {call[1]["treatment_id"]: call[1]
        for call in runtime.calls if call[0] == "attest"}
    assert bound["retained_static"]["authorized_material_digest"] == (
        inventories["retained_static"]["inventory_digest"])
    assert bound["retained_cumulative"]["authorized_material_digest"] == (
        inventories["retained_cumulative"]["inventory_digest"])
    assert all(binding["max_candidate_evaluations"] == 4_096
        for binding in bound.values())
    close = next(call[1] for call in runtime.calls if call[0] == "close")
    assert close["treatment_version"] == "v2"


@pytest.mark.parametrize("treatment_version", ["v3", "v4", "v5", "v6"])
def test_no_library_search_generation_binds_matched_native_pair(monkeypatch,
        treatment_version):
    import tools.prepare_cognition_cycle_cohort as cohort_module
    import tools.score_boolean_procedure_cycle_independent as cycle_scorer
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_BINDING_SCHEMA_V3,
        TREATMENT_BINDING_SCHEMA_V4,
        TREATMENT_BINDING_SCHEMA_V5,
        TREATMENT_BINDING_SCHEMA_V6,
    )

    archive = "sha256:" + "b" * 64
    protocol = "sha256:" + "a" * 64
    fail_fast = treatment_version == "v4"
    shared_prefix = treatment_version == "v5"
    cache_ablation = treatment_version == "v6"
    treatment_ids = (("primitive", "failure_conflict_cached",
        "failure_conflict_uncached") if cache_ablation else
        ("primitive", "fail_fast", "shared_prefix") if shared_prefix else
        ("primitive", "fail_fast") if fail_fast else
        ("primitive", "failure_conflict"))
    conditions = {
        treatment_id: "no-library-no-history" for treatment_id in treatment_ids
    }
    cohort = {"generations": [{"tasks_by_condition": {
        condition: [{"fixture_task_digest": f"t{index}", "program": []}
            for index in range(2)] for condition in CYCLE_CONDITIONS}}
        for _ in range(3)]}
    monkeypatch.setattr(cohort_module,
        "audit_boolean_procedure_cycle_roster", lambda **kwargs: {})
    monkeypatch.setattr(cohort_module,
        "audit_cycle_seed_cohort", lambda **kwargs: {})
    monkeypatch.setattr(supervisor, "boolean_procedure_task_digest",
        lambda *, task: "sha256:" + task["fixture_task_digest"].encode()
            .hex().ljust(64, "0")[:64])
    monkeypatch.setattr(cycle_scorer,
        "release_boolean_procedure_acquisition_examples",
        lambda *, task: {"task_digest": supervisor.boolean_procedure_task_digest(
            task=task), "release_digest": "sha256:" + "e" * 64})

    failure_work = {
        "enabled": True, "explanations_derived": 2,
        "applicability_checks": 5, "candidate_programs_pruned": 3,
        "partial_operator_applications": 7,
        "partial_operator_application_budget": 128,
        "noop_cache_entries": 4, "noop_cache_hits": 2,
        "noop_cache_misses": 3, "noop_cache_capacity_bypasses": 0,
        "noop_cache_capacity": 65536,
        "budget_exhausted": False}

    class FakeRuntime:
        def __init__(self):
            self.bindings = []
            self.arm_conditions = []
            self.acquisitions = []
            self.close = None

        @staticmethod
        def process_cost_record(measurement):
            return measurement

        def attest_treatment_binding(self, **kwargs):
            binding = kwargs["treatment_binding"]
            self.bindings.append(binding)
            self.arm_conditions.append(kwargs["arm_condition"])
            return {"attestation": {"binding_digest":
                binding["binding_digest"]}}, None

        def acquire_treatment_task(self, **kwargs):
            treatment_id = kwargs["treatment_binding"]["treatment_id"]
            self.acquisitions.append((treatment_id, kwargs))
            packet = {"candidate_evaluations": 9,
                "candidate_example_evaluations": 27}
            if treatment_id in {"failure_conflict", "failure_conflict_cached",
                    "failure_conflict_uncached"}:
                packet["failure_conflict_work"] = dict(failure_work)
                if cache_ablation:
                    packet["failure_conflict_work"]["noop_cache_enabled"] = (
                        treatment_id == "failure_conflict_cached")
                    if treatment_id == "failure_conflict_uncached":
                        packet["failure_conflict_work"].update({
                            "noop_cache_entries": 0, "noop_cache_hits": 0,
                            "noop_cache_misses": 0,
                            "noop_cache_capacity_bypasses": 0,
                            "noop_cache_capacity": 0})
            if treatment_id == "shared_prefix":
                packet["shared_prefix_work"] = {"enabled": True,
                    "cache_capacity": 8192, "cache_entries": 4,
                    "cache_hits": 7, "cache_misses": 20,
                    "capacity_bypasses": 0, "operator_applications": 25,
                    "operator_applications_avoided": 2,
                    "operator_applications_without_cache": 27}
            acquired = {"status": "qualified",
                "runner_response_name": kwargs["request_prefix"]
                    + "-p0.response.json", "runner_packet": packet}
            if treatment_id == "shared_prefix":
                acquired["cumulative_search_work"] = {
                    "proposal_attempt_count": 1,
                    "candidate_evaluations": 9,
                    "candidate_example_evaluations": 27,
                    "failure_conflict_work": {},
                    "shared_prefix_work": {key: value for key, value in
                        packet["shared_prefix_work"].items()
                        if key != "enabled"}}
            return acquired, []

        def close_treatment_generation(self, **kwargs):
            self.close = kwargs
            return {"close_receipt": {"generation_index": 0,
                "source_archive_digest": archive,
                "close_digest": "sha256:" + "f" * 64}}, None

    runtime = FakeRuntime()
    packet, results, costs, close_cost = acquire_treatment_generation(
        runtime=runtime, cohort=cohort, seed_cohort={"fixture": "seed"},
        generation_index=0, procedure_archive_digest=archive,
        library_inventory=None, stitch_template=None,
        treatment_version=treatment_version, protocol_digest=protocol,
        scorer_software_digest="sha256:" + "1" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"k" * 32,
        request_prefix="failure-conflict")

    assert packet["close_receipt"]["generation_index"] == 0
    assert set(results) == set(conditions)
    assert all(len(rows) == 2 for rows in results.values())
    assert len(runtime.bindings) == 2 * len(treatment_ids)
    expected_schema = (TREATMENT_BINDING_SCHEMA_V6 if cache_ablation else
        TREATMENT_BINDING_SCHEMA_V5 if shared_prefix else
        TREATMENT_BINDING_SCHEMA_V4 if fail_fast else
        TREATMENT_BINDING_SCHEMA_V3)
    assert all(binding["schema_version"] == expected_schema
        for binding in runtime.bindings)
    assert runtime.arm_conditions == ["no-library-no-history"] * (
        2 * len(treatment_ids))
    assert all(binding["authorized_material_digest"] is None
        for binding in runtime.bindings)
    assert all(kwargs["library_inventory"] is None
        and kwargs["stitch_template"] is None
        for _, kwargs in runtime.acquisitions)
    if cache_ablation:
        assert all(row["failure_conflict_work"]["noop_cache_enabled"] is True
            for row in results["failure_conflict_cached"])
        assert all(row["failure_conflict_work"]["noop_cache_enabled"] is False
            and row["failure_conflict_work"]["noop_cache_capacity"] == 0
            for row in results["failure_conflict_uncached"])
    elif not fail_fast and not shared_prefix:
        assert all(row["failure_conflict_work"] == failure_work
            for row in results["failure_conflict"])
    if shared_prefix:
        assert all(row["shared_prefix_work"]["operator_applications_avoided"] == 2
            for row in results["shared_prefix"])
        assert all(row["shared_prefix_work"]["enabled"] is True
            for row in results["shared_prefix"])
    assert runtime.close["treatment_version"] == treatment_version
    assert set(runtime.close["treatment_results"]) == set(conditions)
    assert close_cost is None


@pytest.mark.parametrize("pilot_mode", ["failure_conflict",
    "failure_conflict_cache_ablation", "fail_fast_support",
    "shared_prefix_support"])
def test_native_search_pilots_reuse_frozen_generation_path(monkeypatch,
        pilot_mode):
    import tools.prepare_cognition_cycle_frozen_cohorts as frozen
    import tools.prepare_cognition_cycle_cohort as cohort_module

    protocol = "sha256:" + "a" * 64
    archive = "sha256:" + "b" * 64
    cohort = {"fixture": "private-cohort",
        "cycle_design_digest": "sha256:" + "c" * 64,
        "target_tasks_per_generation": 4,
        "target_depths_by_generation": [[1, 2, 3, 3]] * 3}
    seed_cohort = {"fixture": "private-seed",
        "seed_design_digest": "sha256:" + "d" * 64}
    cohort_digest = supervisor._digest(cohort)
    seed_digest = supervisor._digest(seed_cohort)
    orchestration_digests = {"tools/cognition_cycle_lifecycle_supervisor.py":
        "sha256:" + "6" * 64}
    plan = {"protocol_digest": protocol, "source_archive_digest": archive,
        "cycle_design_digest": "sha256:" + "c" * 64,
        "seed_design_digest": "sha256:" + "d" * 64,
        "scorer_software_digest": "sha256:" + "e" * 64,
        "implementation_file_digests": {"tools/example.py":
            "sha256:" + "f" * 64},
        "orchestration_file_digests": orchestration_digests}
    cache_ablation = pilot_mode == "failure_conflict_cache_ablation"
    fail_fast = pilot_mode == "fail_fast_support"
    shared_prefix = pilot_mode == "shared_prefix_support"
    support_pilot = fail_fast or shared_prefix
    plan_name = ("shared_prefix_support_pilot_protocol_plan" if shared_prefix
        else "fail_fast_support_pilot_protocol_plan" if fail_fast else
        "failure_conflict_cache_ablation_pilot_protocol_plan"
        if cache_ablation else "failure_conflict_pilot_protocol_plan")
    monkeypatch.setattr(frozen, plan_name, lambda **kwargs: plan)
    monkeypatch.setattr(supervisor, "cycle_run_id", lambda: "failure-pilot-test")
    monkeypatch.setattr(supervisor, "load_lifecycle_checkpoint", lambda: None)
    monkeypatch.setattr(supervisor, "save_lifecycle_checkpoint",
        lambda **kwargs: kwargs["checkpoint"]["state_digest"])
    monkeypatch.setattr(cohort_module,
        "audit_boolean_procedure_cycle_roster",
        lambda **kwargs: {"generation_count": 3, "unique_task_count": 12,
            "matched_task_rosters_verified": True,
            "cross_task_input_overlap_count": 0,
            "cross_generation_program_reuse_count": 0,
            "authority": False})
    monkeypatch.setattr(cohort_module, "audit_cycle_seed_cohort",
        lambda **kwargs: {"task_count": 18,
            "cross_task_input_overlap_count": 0, "authority": False})

    close_version = ("v6" if cache_ablation else "v5" if shared_prefix
        else "v4" if fail_fast else "v3")
    pilot_stem = ("failure_conflict_cache_ablation" if cache_ablation else
        "shared_prefix_support" if shared_prefix else
        "fail_fast_support" if fail_fast else "failure_conflict")
    pilot_slug = ("fc-cache-v6" if cache_ablation else
        pilot_stem.replace("_", "-"))
    summary = {"schema_version": (
            "sentientos.native_failure_conflict_cache_ablation_freeze_summary:v1"
            if cache_ablation else
            f"sentientos.native_{pilot_stem}_pilot_freeze_summary:v1"),
        "cohort_digest": cohort_digest, "seed_cohort_digest": seed_digest,
        "protocol_digest": protocol, "source_archive_digest": archive,
        "generation_count": 3, "task_count": 12,
        "tasks_per_generation": 4,
        "target_depths_by_generation": [[1, 2, 3, 3]] * 3,
        "seed_task_count": 18,
        "cross_stage_task_overlap_count": 0,
        "cross_stage_context_overlap_count": 0,
        "cross_stage_input_overlap_count": 0,
        "answer_values_recorded": False, "heldout_answers_accessed": False,
        "model_inference": False, "gpu": False, "authority": False}
    freeze = {"cohort_digest": cohort_digest,
        "seed_cohort_digest": seed_digest, "protocol_digest": protocol,
        "schema_version": ("sentientos.boolean_procedure_cycle_"
            f"{pilot_stem}_freeze:v1"),
        "source_archive_digest": archive, "source_close_digest": None,
        "source_mode": "empty_procedure_archive",
        "signing_key_id": "fixture-key", "authority": False,
        "implementation_file_digests": plan["implementation_file_digests"],
        "orchestration_file_digests": plan["orchestration_file_digests"],
        "scorer_software_digest": plan["scorer_software_digest"]}

    from tools import cognition_cycle_public_progress as public_progress
    progress_updates = []
    monkeypatch.setattr(public_progress, "read_public_progress", lambda: None)
    monkeypatch.setattr(public_progress, "publish_progress",
        lambda **kwargs: progress_updates.append(kwargs))

    class FakeRuntime(supervisor.CycleLifecycleRuntime):
        repository_root = Path(".").resolve()

        def __init__(self):
            self.generations = []

        def ensure_run_namespace(self):
            return None

        def run_os_boundary_preflight(self, **kwargs):
            expected_flag = ("shared_prefix_support_pilot" if shared_prefix else
                "fail_fast_support_pilot" if fail_fast else
                "failure_conflict_cache_ablation_pilot" if cache_ablation else
                "failure_conflict_pilot")
            assert kwargs == {expected_flag: True}
            return {"status": "passed", "protocol_digest": protocol,
                "output_digest": "sha256:" + "1" * 64,
                "preflight_source_digest": "sha256:" + "2" * 64,
                "sentinel_check_count": 1, "authority": False}

        def oracle_public_identity(self):
            return ({"signing_key_id": "fixture-key",
                "oracle_public_key_hex": "12" * 32, "authority": False}, None)

        def custodian_action(self, **kwargs):
            expected_action = ("prepare_shared_prefix_support_pilot"
                if shared_prefix else "prepare_fail_fast_support_pilot" if fail_fast
                else "prepare_failure_conflict_cache_ablation_pilot"
                if cache_ablation else "prepare_failure_conflict_pilot")
            assert kwargs["request_name"] == (
                f"{pilot_slug}-pilot-freeze.json")
            assert kwargs["payload"]["action"] == expected_action
            semantic = {"action": expected_action,
                "result_summary": summary, "authority": False}
            return ({**semantic, "result_digest": supervisor._digest(semantic)}, None)

        def load_private_roster(self, *, roster_kind):
            return {"target": cohort, "seed": seed_cohort}[roster_kind]

        def load_private_freeze(self):
            return freeze

    runtime = FakeRuntime()

    def acquire_generation(**kwargs):
        assert kwargs["treatment_version"] == close_version
        assert kwargs["request_prefix"] == (
            f"{pilot_slug}-{close_version}")
        assert kwargs["library_inventory"] is None
        assert kwargs["stitch_template"] is None
        runtime.generations.append(kwargs["generation_index"])
        callback = kwargs.get("progress_callback")
        if callback is not None:
            for treatment_id in ("primitive", "failure_conflict_cached",
                    "failure_conflict_uncached") if cache_ablation else (
                    "primitive", "failure_conflict"):
                for completed in range(5):
                    callback(kwargs["generation_index"],
                        "no-library-no-history", completed, 4,
                        f"treatment_{treatment_id}_target_resolved")
        return ({"fixture": kwargs["generation_index"]},
            {"primitive": [], "failure_conflict_cached": [],
                "failure_conflict_uncached": []} if cache_ablation else
            {"primitive": [], "failure_conflict": []}, [], None)

    monkeypatch.setattr(supervisor, "acquire_treatment_generation",
        acquire_generation)
    monkeypatch.setattr(supervisor, "_treatment_generation_public_summary",
        lambda **kwargs: {"generation_index":
            kwargs["packet"]["fixture"], "answer_values_revealed": False,
            "authority": False})

    run_pilot = (supervisor.run_shared_prefix_support_pilot_lifecycle
        if shared_prefix else supervisor.run_fail_fast_support_pilot_lifecycle
        if fail_fast else
        supervisor.run_failure_conflict_cache_ablation_pilot_lifecycle
        if cache_ablation else supervisor.run_failure_conflict_pilot_lifecycle)
    result = run_pilot(runtime=runtime)

    assert runtime.generations == [0, 1, 2]
    assert result["protocol_digest"] == protocol
    assert result["task_count"] == 12
    assert [row["generation_index"] for row in result["generations"]] == [0, 1, 2]
    assert result["model_inference"] is False and result["gpu"] is False
    assert progress_updates[0]["last_successful_stage_transition"] == (
        "lifecycle_started")
    assert any(update["generation_index"] == 1
        and update["completed_targets_in_arm"] == 4
        and update["target_count_in_arm"] == 4
        for update in progress_updates)
    if cache_ablation:
        assert any(update["last_successful_stage_transition"] ==
            "treatment_failure_conflict_uncached_target_resolved"
            for update in progress_updates)
    assert progress_updates[-1]["status"] == "completed"
    assert progress_updates[-1]["last_successful_stage_transition"] == (
        "lifecycle_completed")
    assert result["schema_version"] == (
        f"sentientos.native_{pilot_stem}_pilot_lifecycle_result:v1")
    assert result["completed_stages"] == [
        f"{pilot_stem}_preflight_passed", f"{pilot_stem}_cohort_frozen",
        "generation_0_closed", "generation_1_closed", "generation_2_closed",
        "lifecycle_reduced"]


def test_failure_conflict_preflight_uses_v3_isolation_identities(monkeypatch):
    import sys
    from types import SimpleNamespace
    import tools.prepare_cognition_cycle_frozen_cohorts as frozen

    protocol = "sha256:" + "a" * 64
    monkeypatch.setattr(supervisor, "_require_root_wsl", lambda: (1, 2))
    monkeypatch.setattr(frozen, "failure_conflict_pilot_protocol_plan",
        lambda **kwargs: {"protocol_digest": protocol})
    observed = []

    def fake_preflight(arms):
        observed.append(dict(arms))
        print("PASS:preflight-sentinels-removed")

    boundary = SimpleNamespace(RUNNER_ARMS={
        "primitive": "treat-primitive",
        "failure_conflict": "fail-conflict-v3"}, preflight=fake_preflight)
    monkeypatch.setitem(sys.modules,
        "tools.preflight_cognition_cycle_os_boundary", boundary)
    runtime = object.__new__(CycleLifecycleRuntime)
    runtime.repository_root = Path(".").resolve()
    result = runtime.run_os_boundary_preflight(failure_conflict_pilot=True)

    assert result["status"] == "passed"
    assert result["protocol_digest"] == protocol
    assert result["authority"] is False
    assert observed == [boundary.RUNNER_ARMS]
    assert observed[0]["failure_conflict"] == "fail-conflict-v3"


def test_failure_conflict_cache_preflight_uses_v6_isolation_identities(
        monkeypatch):
    import sys
    from types import SimpleNamespace
    import tools.prepare_cognition_cycle_frozen_cohorts as frozen
    from tools.cognition_cycle_os_boundary_contract import (
        FAILURE_CONFLICT_CACHE_V6_ARMS)

    protocol = "sha256:" + "a" * 64
    monkeypatch.setattr(supervisor, "_require_root_wsl", lambda: (1, 2))
    monkeypatch.setattr(frozen,
        "failure_conflict_cache_ablation_pilot_protocol_plan",
        lambda **kwargs: {"protocol_digest": protocol})
    observed = []

    def fake_preflight(arms):
        observed.append(dict(arms))
        print("PASS:preflight-sentinels-removed")

    boundary = SimpleNamespace(RUNNER_ARMS={
        "primitive": "treat-primitive", **FAILURE_CONFLICT_CACHE_V6_ARMS},
        preflight=fake_preflight)
    monkeypatch.setitem(sys.modules,
        "tools.preflight_cognition_cycle_os_boundary", boundary)
    runtime = object.__new__(CycleLifecycleRuntime)
    runtime.repository_root = Path(".").resolve()
    result = runtime.run_os_boundary_preflight(
        failure_conflict_cache_ablation_pilot=True)
    assert result["protocol_digest"] == protocol
    assert observed == [{"primitive": "treat-primitive",
        "failure_conflict_cached": "fail-conflict-cache-v6",
        "failure_conflict_uncached": "fail-conflict-uncached-v6"}]


def test_fail_fast_preflight_uses_v4_isolation_identity(monkeypatch):
    import sys
    from types import SimpleNamespace
    import tools.prepare_cognition_cycle_frozen_cohorts as frozen

    protocol = "sha256:" + "a" * 64
    monkeypatch.setattr(supervisor, "_require_root_wsl", lambda: (1, 2))
    monkeypatch.setattr(frozen, "fail_fast_support_pilot_protocol_plan",
        lambda **kwargs: {"protocol_digest": protocol})
    observed = []

    def fake_preflight(arms):
        observed.append(dict(arms))
        print("PASS:preflight-sentinels-removed")

    boundary = SimpleNamespace(RUNNER_ARMS={
        "primitive": "treat-primitive", "fail_fast": "fail-fast-v4"},
        preflight=fake_preflight)
    monkeypatch.setitem(sys.modules,
        "tools.preflight_cognition_cycle_os_boundary", boundary)
    runtime = object.__new__(CycleLifecycleRuntime)
    runtime.repository_root = Path(".").resolve()
    result = runtime.run_os_boundary_preflight(fail_fast_support_pilot=True)

    assert result["status"] == "passed"
    assert result["protocol_digest"] == protocol
    assert result["authority"] is False
    assert observed == [boundary.RUNNER_ARMS]
    assert observed[0]["fail_fast"] == "fail-fast-v4"


def test_runner_boundary_accepts_only_fixed_answer_free_request_shapes():
    common = {"schema_version":
        "sentientos.boolean_procedure_cycle_runner_request:v2",
        "action": "retained_candidate", "arm_condition":
        "library-cumulative-history", "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-test",
        "acquisition_release_digest": "sha256:" + "c" * 64,
        "strategy_policy_digest": "sha256:" + "d" * 64,
        "task_digest": "sha256:" + "e" * 64}

    _validate_runner_request_payload(arm_condition="library-cumulative-history",
        payload=common)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_runner_request_fields_invalid"):
        _validate_runner_request_payload(
            arm_condition="library-cumulative-history",
            payload={**common, "qualification_answer": "private"})
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_runner_request_fields_invalid"):
        _validate_runner_request_payload(arm_condition="library-no-history",
            payload=common)


def test_binary_runner_boundary_binds_step_packet_and_rejects_raw_answers():
    request = {"schema_version":
            "sentientos.binary_policy_history_runner_request:v1",
        "action": "begin", "arm_condition": "cumulative-relevant",
        "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "baseline-oracle-v1",
        "task_digest": "sha256:" + "c" * 64,
        "task_family_id": "baseline-target-contains-v1",
        "policy_selection_receipt_digest": "sha256:" + "d" * 64,
        "oracle_public_key_hex": "e" * 64,
        "candidates": [{"task_family_id": "baseline-target-contains-v1"}],
        "acquisition_probe_pool": [{"probe_id": "probe-1", "input": "x"}],
        "selected_query_policy_id": "maximum_entropy:v1",
        "max_feedback_labels": 1}
    _validate_runner_request_payload(arm_condition="cumulative-relevant",
        payload=request)
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_runner_request_fields_invalid"):
        _validate_runner_request_payload(
            arm_condition="cumulative-relevant",
            payload={**request, "max_feedback_labels": True})

    semantic = {"schema_version":
            "sentientos.binary_policy_history_runner_output:v1",
        "action": "begin", "arm_condition": "cumulative-relevant",
        "task_digest": request["task_digest"],
        "protocol_digest": request["protocol_digest"],
        "scorer_software_digest": request["scorer_software_digest"],
        "signing_key_id": request["signing_key_id"],
        "policy_selection_receipt_digest": request[
            "policy_selection_receipt_digest"],
        "status": "feedback_pending", "session": {"state_digest":
            "sha256:" + "f" * 64}, "feedback_request": {"query": {}},
        "response": None, "acquisition_receipt": None,
        "target_output_value_accessed": False, "authority": False}
    packet = {**semantic, "packet_digest": supervisor._digest(semantic)}
    _validate_binary_runner_output_packet(packet=packet,
        arm_condition="cumulative-relevant", request=request)

    leaked_semantic = {**semantic, "feedback_request": {
        "query": {}, "target_output": True}}
    leaked_packet = {**leaked_semantic,
        "packet_digest": supervisor._digest(leaked_semantic)}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_binary_runner_packet_invalid"):
        _validate_binary_runner_output_packet(packet=leaked_packet,
            arm_condition="cumulative-relevant", request=request)


def test_runtime_acquisition_loop_retries_signed_rejection_then_retains():
    task_digest = "sha256:" + "e" * 64
    policy = {"policy_digest": "sha256:" + "f" * 64,
        "task_digest": task_digest,
        "arm_condition": "library-cumulative-history"}
    key_hex = "a" * 64

    class FakeRuntime(CycleLifecycleRuntime):
        def __init__(self):
            self.runner_calls = []
            self.oracle_calls = []
            self.proposals = 0

        def runner_request(self, *, arm_condition, request_name, payload):
            self.runner_calls.append((request_name, dict(payload)))
            action = payload["action"]
            if action == "propose":
                self.proposals += 1
                return ({"action": "propose", "arm_condition": arm_condition,
                    "task_digest": task_digest,
                    "strategy_policy_digest": policy["policy_digest"],
                    "status": "proposal_pending",
                    "program_response": {"status": "candidate"}}, None)
            if action == "qualification_feedback":
                status = ("rejected_and_excluded" if self.proposals == 1
                    else "qualified")
                return ({"action": action, "arm_condition": arm_condition,
                    "task_digest": task_digest,
                    "strategy_policy_digest": policy["policy_digest"],
                    "status": status}, None)
            return ({"action": action, "arm_condition": arm_condition,
                "task_digest": task_digest,
                "status": "qualified", "search_work": {},
                "program_response": {"status": "candidate"}}, None)

        def oracle_request(self, *, request_name, payload):
            self.oracle_calls.append((request_name, dict(payload)))
            qualified = "-p1.response.json" in payload["response_name"]
            return ({"action": "qualification_feedback",
                "task_digest": task_digest,
                "strategy_policy_digest": policy["policy_digest"],
                "oracle_public_key_hex": key_hex,
                "score": {"candidate_qualified": qualified},
                "attestation": {"signature": "signed"}}, None)

    runtime = FakeRuntime()
    protocol = "sha256:" + "a" * 64
    scorer = "sha256:" + "b" * 64
    result, costs = runtime.acquire_one(
        arm_condition="library-cumulative-history",
        request_prefix="g0-library-cumulative-task0",
        acquisition_release={"task_digest": task_digest,
            "release_digest": "sha256:" + "c" * 64},
        strategy_policy=policy,
        strategy_policy_attestation={"policy_digest": policy["policy_digest"]},
        oracle_public_key_hex=key_hex, protocol_digest=protocol,
        scorer_software_digest=scorer, signing_key_id="cycle-oracle-test",
        qualification_context={"schema_version":
            "sentientos.boolean_procedure_cycle_oracle_request:v1",
            "action": "qualification", "cohort_digest": "sha256:" + "1" * 64,
            "seed_cohort_digest": "sha256:" + "2" * 64,
            "protocol_digest": protocol, "scorer_software_digest": scorer,
            "signing_key_id": "cycle-oracle-test", "generation_index": 0,
            "arm_condition": "library-cumulative-history",
            "task_digest": task_digest})

    assert result["status"] == "qualified"
    assert costs == []
    assert len(runtime.oracle_calls) == 2
    assert [call[1]["score"]["candidate_qualified"]
        for call in runtime.runner_calls
        if call[1]["action"] == "qualification_feedback"] == [False, True]
    assert all("answer" not in str(payload).lower()
        for _, payload in runtime.runner_calls)
    for _, payload in runtime.runner_calls:
        _validate_runner_request_payload(
            arm_condition="library-cumulative-history", payload=payload)


def test_runtime_rejects_published_responses_without_cost_receipts(monkeypatch,
        tmp_path):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor
    import tools.cognition_cycle_runner_process as process_adapter

    oracle_semantic = {"schema_version": "sentientos.test:v1",
        "authority": False, "result": "closed"}
    oracle_packet = {**oracle_semantic,
        "packet_digest": supervisor._digest(oracle_semantic)}
    runner_packet = {"schema_version":
        "sentientos.boolean_procedure_cycle_runner_output:v4",
        "action": "retained_candidate", "arm_condition":
        "library-cumulative-history", "task_digest": "sha256:" + "e" * 64,
        "strategy_policy_digest": "sha256:" + "f" * 64}

    class CachedRuntime(CycleLifecycleRuntime):
        def __init__(self):
            self._uid = {"sentient-custodian": 11,
                "sentient-oracle": 12,
                "library-cumulative-history": 13}
            self._gid = {"sentient-cycle-sealed": 21,
                "sc-in-lib-cum": 22, "sc-out-lib-cum": 23}
            self._arm_slugs = {"library-cumulative-history": "lib-cum"}

        def _publish_request(self, **kwargs):
            return "sha256:" + "a" * 64

        def _process_cost_record(self, **kwargs):
            return None

        def _read_existing_json(self, **kwargs):
            return oracle_packet if kwargs["path"].name.endswith(".result.json") \
                else runner_packet

    def unexpected_process(**kwargs):
        raise AssertionError("cached response launched a child process")

    monkeypatch.setattr(supervisor, "SCORES", tmp_path)
    monkeypatch.setattr(supervisor, "RESPONSES", tmp_path)
    monkeypatch.setattr(process_adapter, "run_cycle_request", unexpected_process)
    runtime = CachedRuntime()
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_oracle_cached_cost_receipt_missing"):
        runtime.oracle_request(request_name="cycle-score-cached.json",
            payload={"action": "qualification"})

    task_digest = "sha256:" + "e" * 64
    policy_digest = "sha256:" + "f" * 64
    payload = {"schema_version":
        "sentientos.boolean_procedure_cycle_runner_request:v2",
        "action": "retained_candidate",
        "arm_condition": "library-cumulative-history",
        "protocol_digest": "sha256:" + "a" * 64,
        "scorer_software_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-test",
        "acquisition_release_digest": "sha256:" + "c" * 64,
        "strategy_policy_digest": policy_digest,
        "task_digest": task_digest}
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_runner_cached_cost_receipt_missing"):
        runtime.runner_request(arm_condition="library-cumulative-history",
            request_name="cached-retained.json", payload=payload)


def test_runtime_process_cost_record_matches_checkpoint_measurement_schema():
    from tools.cognition_cycle_runner_process import CycleProcessMeasurement

    measurement = CycleProcessMeasurement(role="runner", identity="sc-runner-test",
        termination_status="completed", return_code=0, wall_clock_ns=11,
        cpu_time_ns=7, peak_memory_bytes=100,
        stdout_digest="sha256:" + "a" * 64,
        stderr_digest="sha256:" + "b" * 64, response={})
    assert CycleLifecycleRuntime.process_cost_record(measurement) == {
        "wall_clock_ns": 11, "cpu_time_ns": 7, "peak_memory_bytes": 100}
    assert CycleLifecycleRuntime.process_cost_record(None) is None
    assert summarize_process_costs([
        {"wall_clock_ns": 11, "cpu_time_ns": 7, "peak_memory_bytes": 100},
        {"wall_clock_ns": 15, "cpu_time_ns": None, "peak_memory_bytes": None},
    ]) == {"process_count": 2, "wall_clock_ns": 26, "cpu_time_ns": 7,
        "cpu_measurement_count": 1, "peak_memory_bytes": 100,
        "peak_memory_measurement_count": 1}

    ref = {"request_digest": "sha256:" + "a" * 64,
        "record_digest": "sha256:" + "b" * 64}
    assert summarize_process_costs([{"wall_clock_ns": 11,
        "cpu_time_ns": 7, "peak_memory_bytes": 100,
        "receipt_ref": ref}])["process_count"] == 1


def test_generation_cost_summary_combines_task_level_process_summaries():
    records = [
        {"process_count": 2, "wall_clock_ns": 11, "cpu_time_ns": 7,
            "cpu_measurement_count": 1, "peak_memory_bytes": 100,
            "peak_memory_measurement_count": 1},
        {"process_count": 3, "wall_clock_ns": 19, "cpu_time_ns": 12,
            "cpu_measurement_count": 3, "peak_memory_bytes": 80,
            "peak_memory_measurement_count": 2},
    ]

    assert summarize_process_costs(records) == {
        "process_count": 5, "wall_clock_ns": 30, "cpu_time_ns": 19,
        "cpu_measurement_count": 4, "peak_memory_bytes": 100,
        "peak_memory_measurement_count": 3}

    invalid = [{**records[0], "cpu_measurement_count": 3}]
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_process_measurement_invalid"):
        summarize_process_costs(invalid)


def test_generation_public_summary_reports_certified_depth_costs():
    condition = "library-cumulative-history"
    task_digests = ["sha256:" + "a" * 64, "sha256:" + "b" * 64]
    rows = [{"task_digest": task_digests[0],
            "heldout_accuracy_numerator": 3,
            "heldout_accuracy_denominator": 8},
        {"task_digest": task_digests[1],
            "heldout_accuracy_numerator": 6,
            "heldout_accuracy_denominator": 8}]
    empty_cost = summarize_process_costs([])
    task_costs = [summarize_process_costs([{
        "wall_clock_ns": 10, "cpu_time_ns": 5, "peak_memory_bytes": 20}]),
        summarize_process_costs([{
            "wall_clock_ns": 20, "cpu_time_ns": 9, "peak_memory_bytes": 30}])]
    task_results = {arm: [] for arm in CYCLE_CONDITIONS}
    task_results[condition] = [
        {"task_digest": task_digests[0], "task_depth": 1,
            "acquisition_status": "qualified",
            "search_work": {"candidate_evaluations": 6},
            "acquisition_process_cost": task_costs[0],
            "per_task_policy_process_cost": empty_cost,
            "shared_policy_process_cost": empty_cost,
            "process_cost": task_costs[0]},
        {"task_digest": task_digests[1], "task_depth": 2,
            "acquisition_status": "qualified",
            "search_work": {"candidate_evaluations": 9},
            "acquisition_process_cost": task_costs[1],
            "per_task_policy_process_cost": empty_cost,
            "shared_policy_process_cost": empty_cost,
            "process_cost": task_costs[1]}]
    packet = {"close_receipt": {"generation_index": 0,
        "close_digest": "sha256:" + "c" * 64,
        "all_candidates_qualified_before_heldout_scoring": True,
        "all_acquisition_attempts_resolved_before_heldout_scoring": True,
        "condition_scores": {arm: (rows if arm == condition else [])
            for arm in CYCLE_CONDITIONS}}}
    shared_close_cost = summarize_process_costs([{
        "wall_clock_ns": 30, "cpu_time_ns": 11, "peak_memory_bytes": 40}])

    summary = supervisor._generation_public_summary(
        packet=packet, task_results=task_results,
        shared_close_process_cost=shared_close_cost)
    by_depth = summary["condition_summary"][condition]["depth_summary"]
    assert set(by_depth) == {"1", "2"}
    assert (by_depth["1"]["heldout_accuracy_numerator"],
        by_depth["1"]["heldout_accuracy_denominator"]) == (3, 8)
    assert by_depth["1"]["search_work"]["candidate_evaluations"] == 6
    assert by_depth["1"]["acquisition_process_cost"]["cpu_time_ns"] == 5
    assert (by_depth["2"]["heldout_accuracy_numerator"],
        by_depth["2"]["heldout_accuracy_denominator"]) == (6, 8)
    assert by_depth["2"]["search_work"]["candidate_evaluations"] == 9
    assert by_depth["2"]["acquisition_process_cost"]["cpu_time_ns"] == 9
    assert summary["shared_close_process_cost"] == shared_close_cost


def test_treatment_public_summary_reports_depth_qualification_and_costs():
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V2,
    )

    treatment = "retained_cumulative"
    digests = ["sha256:" + "d" * 64, "sha256:" + "e" * 64]
    cost = summarize_process_costs([{
        "wall_clock_ns": 10, "cpu_time_ns": 5, "peak_memory_bytes": 20}])
    rows = {arm: [] for arm in TREATMENT_ARM_CONDITION_V2}
    rows[treatment] = [
        {"task_digest": digests[0], "task_depth": 1,
            "acquisition_status": "qualified", "candidate_evaluations": 4,
            "candidate_example_evaluations": 12, "process_cost": cost},
        {"task_digest": digests[1], "task_depth": 2,
            "acquisition_status": "search_budget_exceeded",
            "candidate_evaluations": 2000,
            "candidate_example_evaluations": 6000, "process_cost": cost}]
    final = {arm: {} for arm in TREATMENT_ARM_CONDITION_V2}
    final[treatment] = {
        digests[0]: {"qualification_score": {
            "candidate_qualified": True}, "heldout_score": {
                "heldout_accuracy_numerator": 6,
                "heldout_accuracy_denominator": 8}},
        digests[1]: {"qualification_score": {
            "candidate_qualified": False}, "heldout_score": None}}
    packet = {"close_receipt": {
        "generation_index": 1, "close_digest": "sha256:" + "f" * 64,
        "source_archive_digest": "sha256:" + "a" * 64,
        "qualification_complete_before_heldout_scoring": True},
        "final_score_packets": final}

    summary = supervisor._treatment_generation_public_summary(
        packet=packet, task_results=rows, shared_close_process_cost=None,
        treatment_version="v2")
    by_depth = summary["treatment_summary"][treatment]["depth_summary"]
    assert by_depth["1"]["qualified_task_count"] == 1
    assert (by_depth["1"]["heldout_accuracy_numerator"],
        by_depth["1"]["heldout_accuracy_denominator"]) == (6, 8)
    assert by_depth["1"]["candidate_evaluations"] == 4
    assert by_depth["1"]["process_cost"]["cpu_time_ns"] == 5
    assert by_depth["2"]["qualified_task_count"] == 0
    assert by_depth["2"]["heldout_accuracy_denominator"] == 0
    assert by_depth["2"]["candidate_evaluations"] == 2000


def test_v6_treatment_summary_separates_cached_and_uncached_work():
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V6,
    )

    task_digest = "sha256:" + "a" * 64
    cost = summarize_process_costs([{
        "wall_clock_ns": 25, "cpu_time_ns": 19, "peak_memory_bytes": 40}])
    common = {
        "explanations_derived": 2, "applicability_checks": 5,
        "candidate_programs_pruned": 3,
        "partial_operator_applications": 7,
        "partial_operator_application_budget": 128,
        "noop_cache_entries": 4, "noop_cache_hits": 2,
        "noop_cache_misses": 3, "noop_cache_capacity_bypasses": 0,
        "budget_exhausted": False}
    cached = {**common, "noop_cache_capacity": 65536,
        "noop_cache_enabled": True}
    uncached = {**common, "noop_cache_entries": 0,
        "noop_cache_hits": 0, "noop_cache_misses": 0,
        "noop_cache_capacity_bypasses": 0, "noop_cache_capacity": 0,
        "noop_cache_enabled": False}
    rows = {arm: [] for arm in TREATMENT_ARM_CONDITION_V6}
    for treatment, work in (("failure_conflict_cached", cached),
            ("failure_conflict_uncached", uncached)):
        rows[treatment] = [{
            "task_digest": task_digest, "task_depth": 2,
            "acquisition_status": "qualified", "candidate_evaluations": 9,
            "candidate_example_evaluations": 27,
            "failure_conflict_work": work, "process_cost": cost}]
    final = {arm: {} for arm in TREATMENT_ARM_CONDITION_V6}
    for treatment in ("failure_conflict_cached", "failure_conflict_uncached"):
        final[treatment] = {task_digest: {
            "qualification_score": {"candidate_qualified": True},
            "heldout_score": {"heldout_accuracy_numerator": 8,
                "heldout_accuracy_denominator": 8}}}
    packet = {"close_receipt": {
        "generation_index": 0, "close_digest": "sha256:" + "b" * 64,
        "source_archive_digest": "sha256:" + "c" * 64,
        "qualification_complete_before_heldout_scoring": True},
        "final_score_packets": final}
    summary = supervisor._treatment_generation_public_summary(
        packet=packet, task_results=rows, shared_close_process_cost=None,
        treatment_version="v6")
    arms = summary["treatment_summary"]
    assert arms["failure_conflict_cached"]["failure_conflict_work"][
        "noop_cache_enabled"] is True
    assert arms["failure_conflict_uncached"]["failure_conflict_work"][
        "noop_cache_enabled"] is False
    assert arms["failure_conflict_uncached"]["failure_conflict_work"][
        "noop_cache_capacity"] == 0


def test_v3_treatment_summary_accounts_failure_conflict_work_and_process_cost():
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V3,
    )

    treatment = "failure_conflict"
    task_digest = "sha256:" + "a" * 64
    cost = summarize_process_costs([{
        "wall_clock_ns": 25, "cpu_time_ns": 19, "peak_memory_bytes": 40}])
    failure_work = {
        "explanations_derived": 3, "applicability_checks": 11,
        "candidate_programs_pruned": 7,
        "partial_operator_applications": 18,
        "partial_operator_application_budget": 100,
        "noop_cache_entries": 5, "noop_cache_hits": 8,
        "noop_cache_misses": 3, "noop_cache_capacity_bypasses": 0,
        "noop_cache_capacity": 65536,
        "budget_exhausted": False}
    rows = {arm: [] for arm in TREATMENT_ARM_CONDITION_V3}
    rows[treatment] = [{
        "task_digest": task_digest, "task_depth": 2,
        "acquisition_status": "qualified", "candidate_evaluations": 9,
        "candidate_example_evaluations": 27,
        "failure_conflict_work": failure_work, "process_cost": cost}]
    final = {arm: {} for arm in TREATMENT_ARM_CONDITION_V3}
    final[treatment] = {task_digest: {
        "qualification_score": {"candidate_qualified": True},
        "heldout_score": {"heldout_accuracy_numerator": 8,
            "heldout_accuracy_denominator": 8}}}
    packet = {"close_receipt": {
        "generation_index": 0, "close_digest": "sha256:" + "b" * 64,
        "source_archive_digest": "sha256:" + "c" * 64,
        "qualification_complete_before_heldout_scoring": True},
        "final_score_packets": final}

    summary = supervisor._treatment_generation_public_summary(
        packet=packet, task_results=rows, shared_close_process_cost=None,
        treatment_version="v3")
    arm = summary["treatment_summary"][treatment]
    assert arm["failure_conflict_work"] == {
        **{key: value for key, value in failure_work.items()
            if key != "budget_exhausted"},
        "budget_exhausted_task_count": 0}
    assert arm["candidate_evaluations"] == 9
    assert arm["process_cost"]["cpu_time_ns"] == 19
    assert arm["heldout_accuracy_numerator"] == 8


def test_v4_treatment_summary_reports_matched_full_and_fail_fast_arms():
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V4,
    )

    task_digest = "sha256:" + "a" * 64
    cost = summarize_process_costs([{
        "wall_clock_ns": 25, "cpu_time_ns": 19, "peak_memory_bytes": 40}])
    rows = {arm: [] for arm in TREATMENT_ARM_CONDITION_V4}
    final = {arm: {} for arm in TREATMENT_ARM_CONDITION_V4}
    for arm in TREATMENT_ARM_CONDITION_V4:
        rows[arm] = [{"task_digest": task_digest, "task_depth": 2,
            "acquisition_status": "qualified", "candidate_evaluations": 9,
            "candidate_example_evaluations": (27 if arm == "primitive" else 15),
            "process_cost": cost}]
        final[arm] = {task_digest: {
            "qualification_score": {"candidate_qualified": True},
            "heldout_score": {"heldout_accuracy_numerator": 8,
                "heldout_accuracy_denominator": 8}}}
    packet = {"close_receipt": {
        "generation_index": 0, "close_digest": "sha256:" + "b" * 64,
        "source_archive_digest": "sha256:" + "c" * 64,
        "qualification_complete_before_heldout_scoring": True},
        "final_score_packets": final}

    summary = supervisor._treatment_generation_public_summary(
        packet=packet, task_results=rows, shared_close_process_cost=None,
        treatment_version="v4")
    assert set(summary["treatment_summary"]) == {"primitive", "fail_fast"}
    assert summary["treatment_summary"]["primitive"][
        "candidate_example_evaluations"] == 27
    assert summary["treatment_summary"]["fail_fast"][
        "candidate_example_evaluations"] == 15
    assert summary["treatment_summary"]["fail_fast"][
        "heldout_accuracy_numerator"] == 8


def test_v5_treatment_summary_accounts_shared_prefix_work_and_cost():
    from tools.boolean_procedure_cycle_treatment_binding import (
        TREATMENT_ARM_CONDITION_V5,
    )

    task_digest = "sha256:" + "a" * 64
    cost = summarize_process_costs([{
        "wall_clock_ns": 25, "cpu_time_ns": 19, "peak_memory_bytes": 40}])
    rows = {}
    final = {}
    for arm in TREATMENT_ARM_CONDITION_V5:
        row = {"task_digest": task_digest, "task_depth": 2,
            "acquisition_status": "qualified", "candidate_evaluations": 9,
            "candidate_example_evaluations": 6, "process_cost": cost}
        if arm == "shared_prefix":
            row["shared_prefix_work"] = {"enabled": True,
                "cache_capacity": 8192, "cache_entries": 3,
                "cache_hits": 2, "cache_misses": 4,
                "capacity_bypasses": 0, "operator_applications": 4,
                "operator_applications_avoided": 2,
                "operator_applications_without_cache": 6}
        rows[arm] = [row]
        final[arm] = {task_digest: {
            "qualification_score": {"candidate_qualified": True},
            "heldout_score": {"heldout_accuracy_numerator": 8,
                "heldout_accuracy_denominator": 8}}}
    packet = {"close_receipt": {
        "generation_index": 0, "close_digest": "sha256:" + "b" * 64,
        "source_archive_digest": "sha256:" + "c" * 64,
        "qualification_complete_before_heldout_scoring": True},
        "final_score_packets": final}

    summary = supervisor._treatment_generation_public_summary(
        packet=packet, task_results=rows, shared_close_process_cost=None,
        treatment_version="v5")
    assert set(summary["treatment_summary"]) == {
        "primitive", "fail_fast", "shared_prefix"}
    shared = summary["treatment_summary"]["shared_prefix"]
    assert shared["shared_prefix_work"]["operator_applications_avoided"] == 2
    assert shared["shared_prefix_work"]["cache_hits"] == 2
    assert shared["process_cost"]["cpu_time_ns"] == 19


def test_runtime_saved_process_cost_is_payload_bound_and_reusable():
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    payload = {"action": "retained_candidate", "task_digest":
        "sha256:" + "a" * 64}
    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt:v1",
        "role": "runner", "arm_condition": "library-cumulative-history",
        "request_name": "retained.json",
        "payload_digest": supervisor._digest(payload),
        "response": {"response_name": "retained.response.json"},
        "wall_clock_ns": 17, "cpu_time_ns": 12, "peak_memory_bytes": 256}
    semantic["request_digest"] = supervisor._digest({"role": "runner",
        "arm_condition": "library-cumulative-history",
        "request_name": "retained.json",
        "payload_digest": semantic["payload_digest"]})
    record = {**semantic, "record_digest": supervisor._digest(semantic)}
    response, cost = CycleLifecycleRuntime._validated_saved_process_cost(
        record=record, role="runner",
        arm_condition="library-cumulative-history",
        request_name="retained.json", payload=payload)
    assert response == semantic["response"]
    assert CycleLifecycleRuntime.process_cost_record(cost) == {
        "wall_clock_ns": 17, "cpu_time_ns": 12, "peak_memory_bytes": 256,
        "receipt_ref": {"request_digest": record["request_digest"],
            "record_digest": record["record_digest"]}}


def test_runtime_cost_audit_exposes_only_verified_runner_receipt_binding(
        monkeypatch):
    runtime = object.__new__(CycleLifecycleRuntime)
    monkeypatch.setattr(runtime, "_process_cost_directory", lambda: None)
    payload = {"schema_version":
            "sentientos.binary_policy_history_runner_request:v1",
        "action": "advance", "task_digest": "sha256:" + "a" * 64}
    acquisition = {"acquisition_digest": "sha256:" + "b" * 64,
        "feedback_label_count": 2}
    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt:v1",
        "role": "runner", "arm_condition": "no-history",
        "request_name": "bhr-fixture-begin.json",
        "payload_digest": supervisor._digest(payload),
        "response": {"response_name":
                "bhr-fixture-begin.response.json",
            "response_digest": supervisor._digest({
                "acquisition_receipt": acquisition, "status": "candidate"}),
            "status": "candidate"},
        "wall_clock_ns": 17, "cpu_time_ns": 12,
        "peak_memory_bytes": 256}
    semantic["request_digest"] = supervisor._digest({"role": "runner",
        "arm_condition": "no-history",
        "request_name": "bhr-fixture-begin.json",
        "payload_digest": semantic["payload_digest"]})
    record = {**semantic, "record_digest": supervisor._digest(semantic)}
    monkeypatch.setattr(runtime, "_read_json",
        lambda **kwargs: (record if kwargs["path"].parent ==
            supervisor.PROCESS_COSTS else {
                "acquisition_receipt": acquisition, "status": "candidate"}))
    runtime._arm_slugs = {"no-history": "nohist"}
    runtime._uid = {"no-history": 1001}
    runtime._gid = {"sc-out-nohist": 1002}

    result = runtime.audit_process_cost_receipt(role="runner",
        arm_condition="no-history", request_name="bhr-fixture-begin.json",
        payload_digest=supervisor._digest(payload), receipt_ref={
            "request_digest": record["request_digest"],
            "record_digest": record["record_digest"]})

    assert result["response_acquisition_receipt_digest"] == (
        acquisition["acquisition_digest"])
    assert result["response_feedback_label_count"] == 2
    assert "response" not in result


def test_runtime_cost_audit_binds_oracle_close_result_packet_by_two_digests(
        monkeypatch):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    runtime = object.__new__(CycleLifecycleRuntime)
    monkeypatch.setattr(runtime, "_process_cost_directory", lambda: None)
    payload = {"action": "binary_generation_close",
        "generation_index": 0}
    result_semantic = {"schema_version":
            "sentientos.binary_policy_history_baseline_generation_result:v3",
        "authority": False, "generation_index": 0}
    result_packet = {**result_semantic,
        "packet_digest": supervisor._digest(result_semantic)}
    request_name = "cycle-score-bhr-fixture-g0-close.json"
    response = {"authority": False,
        "result_name": request_name[:-5] + ".result.json",
        "packet_digest": supervisor._digest(result_packet)}
    semantic = {"schema_version":
            "sentientos.boolean_cycle_process_cost_receipt:v1",
        "role": "oracle", "arm_condition": None,
        "request_name": request_name,
        "payload_digest": supervisor._digest(payload),
        "response": response,
        "wall_clock_ns": 19, "cpu_time_ns": 14,
        "peak_memory_bytes": 512}
    semantic["request_digest"] = supervisor._digest({"role": "oracle",
        "arm_condition": None, "request_name": request_name,
        "payload_digest": semantic["payload_digest"]})
    record = {**semantic, "record_digest": supervisor._digest(semantic)}
    monkeypatch.setattr(runtime, "_read_json", lambda **kwargs:
        record if kwargs["path"].parent == supervisor.PROCESS_COSTS
        else result_packet)
    runtime._uid = {supervisor.ORACLE: 1001}
    runtime._gid = {supervisor.SEALED_GROUP: 1002}

    result = runtime.audit_process_cost_receipt(role="oracle",
        arm_condition=None, request_name=request_name,
        payload_digest=supervisor._digest(payload), receipt_ref={
            "request_digest": record["request_digest"],
            "record_digest": record["record_digest"]})

    assert result["response_packet_digest"] == result_packet["packet_digest"]
    assert "response" not in result


def test_runtime_records_payload_bound_failure_without_child_output(
        tmp_path, monkeypatch):
    import json
    from tools.cognition_cycle_runner_process import CycleProcessMeasurement

    failure_dir = tmp_path / "runtime-process-failures"
    failure_dir.mkdir(mode=0o700)
    monkeypatch.setattr(supervisor, "PROCESS_FAILURES", failure_dir)
    monkeypatch.setattr(supervisor.os, "fchown", lambda *_: None,
        raising=False)
    original_open = supervisor.os.open
    original_fsync = supervisor.os.fsync
    original_close = supervisor.os.close
    directory_fd = 987654321

    def open_path(path, flags, *args, **kwargs):
        if str(path) == str(failure_dir):
            return directory_fd
        return original_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(supervisor.os, "open", open_path)
    monkeypatch.setattr(supervisor.os, "fsync", lambda descriptor:
        None if descriptor == directory_fd else original_fsync(descriptor))
    monkeypatch.setattr(supervisor.os, "close", lambda descriptor:
        None if descriptor == directory_fd else original_close(descriptor))
    runtime = object.__new__(CycleLifecycleRuntime)
    monkeypatch.setattr(runtime, "_process_failure_directory", lambda: None)
    monkeypatch.setattr(runtime, "_directory", lambda *_args, **_kwargs: None)

    def read_existing(*, path, **_):
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    monkeypatch.setattr(runtime, "_read_existing_json", read_existing)
    payload = {"action": "binary_history_feedback",
        "task_digest": "sha256:" + "a" * 64}
    measurement = CycleProcessMeasurement(role="oracle",
        identity="sentient-oracle", termination_status="failed",
        return_code=2, wall_clock_ns=23, cpu_time_ns=17,
        peak_memory_bytes=1024, stdout_digest="sha256:" + "b" * 64,
        stderr_digest="sha256:" + "c" * 64, response={},
        failure_code=("binary_history_overlap_audit_failed:sha256:"
            + "d" * 64))

    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_child_process_failed:"
                "binary_history_overlap_audit_failed:sha256:" + "d" * 64):
        runtime._complete_child_process(role="oracle", arm_condition=None,
            request_name="cycle-score-feedback.json", payload=payload,
            measurement=measurement)

    records = list(failure_dir.glob("*.failure.json"))
    assert len(records) == 1
    record = json.loads(records[0].read_text(encoding="utf-8"))
    assert record["failure_code"] == (
        "binary_history_overlap_audit_failed:sha256:" + "d" * 64)
    assert record["stdout_digest"] == "sha256:" + "b" * 64
    assert record["stderr_digest"] == "sha256:" + "c" * 64
    assert "stdout" not in record and "stderr" not in record
    assert "hidden input value" not in records[0].read_text(encoding="utf-8")

    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_child_process_failure_receipt_present:"
                "binary_history_overlap_audit_failed:sha256:"
                + "d" * 64 + ":sha256:"):
        runtime._raise_for_prior_process_failure(role="oracle",
            arm_condition=None, request_name="cycle-score-feedback.json",
            payload=payload)


@pytest.mark.parametrize("source", [False, True])
def test_seed_roster_coordinator_closes_only_after_all_tasks(source):
    from tools.cognition_cycle_lifecycle_supervisor import _digest

    roster, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "a" * 64)
    roster_digest = _digest(roster)
    target_digest = "sha256:" + "b" * 64

    class FakeRuntime:
        def __init__(self):
            self.attested = []
            self.acquired = []
            self.closed = None

        def attest_seed_policy(self, **kwargs):
            self.attested.append(kwargs)
            return ({"action": "seed_policy_attestation",
                "strategy_policy": kwargs["strategy_policy"],
                "attestation": {"policy_digest":
                    kwargs["strategy_policy"]["policy_digest"]},
                "authority": False, "answer_values_revealed": False,
                "heldout_answers_accessed": False}, None)

        def acquire_one(self, **kwargs):
            self.acquired.append(kwargs)
            index = int(kwargs["request_prefix"].rsplit("t", 1)[1])
            return ({"status": "qualified",
                "runner_response_name": f"seed-{index}.response.json",
                "runner_packet": {"status": "qualified"},
                "search_work": {"candidate_evaluations": 3}}, [])

        def close_cohort(self, **kwargs):
            self.closed = kwargs
            return ({"action": "seed_close", "authority": False}, None)

    runtime = FakeRuntime()
    close_packet, task_results, costs = acquire_seed_roster(
        runtime=runtime, roster=roster,
        cohort_digest=(roster_digest if source else target_digest),
        seed_cohort_digest=roster_digest,
        protocol_digest="sha256:" + "c" * 64,
        scorer_software_digest="sha256:" + "d" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key_hex="e" * 64,
        procedure_archive_digest="sha256:" + "f" * 64,
        strategy_revisions={strategy: "sha256:" + "1" * 64
            for strategy in DEFAULT_STRATEGY_ORDER},
        request_prefix=("source" if source else "seed"), source=source)

    assert len(runtime.attested) == len(roster["tasks"]) == 18
    assert len(runtime.acquired) == len(task_results) == 18
    assert runtime.closed["action"] == (
        "source_seed_close" if source else "seed_close")
    assert len(runtime.closed["responses"]) == 18
    assert close_packet["action"] == "seed_close"
    assert costs == []


@pytest.mark.parametrize("generation_index", [0, 1, 2])
def test_target_generation_coordinator_preserves_seven_arm_closed_prefix(
        monkeypatch, generation_index):
    import tools.cognition_cycle_lifecycle_supervisor as supervisor

    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    seed_cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest="sha256:" + "b" * 64)

    def policy_builder(**kwargs):
        task_digest = supervisor.boolean_procedure_task_digest(task=kwargs["task"])
        history_policy = {
            "no-library-no-history": "none",
            "library-no-history": "none",
            "no-library-static-history": "static_seed",
            "library-static-history": "static_seed",
            "no-library-cumulative-history":
                "cumulative_closed_generations",
            "library-cumulative-history":
                "cumulative_closed_generations",
            "ordinary-exposure": "ordinary_exposure",
        }[kwargs["arm_condition"]]
        return {"policy_digest": "sha256:" + "c" * 64,
            "task_digest": task_digest,
            "arm_condition": kwargs["arm_condition"],
            "generation_index": kwargs["generation_index"],
            "history_policy": history_policy}

    monkeypatch.setattr(supervisor, "build_target_policy", policy_builder)

    class FakeRuntime:
        def __init__(self):
            self.policies = []
            self.policy_batches = []
            self.acquisitions = []
            self.close = None
            self.cost_index = 0
            self.inventory_loads = []

        def load_private_cycle_library_inventory(self, **kwargs):
            self.inventory_loads.append(kwargs)
            return {"inventory_digest": "sha256:" + "f" * 64}

        def attest_target_policy(self, **kwargs):
            self.policies.append(kwargs)
            return ({"attestation": {"policy_digest":
                kwargs["policy"]["policy_digest"]}},
                {"wall_clock_ns": 13, "cpu_time_ns": 17,
                    "peak_memory_bytes": 103})

        def attest_target_policy_batch(self, **kwargs):
            self.policy_batches.append(kwargs)
            return ([{"strategy_policy": dict(policy),
                "attestation": {"policy_digest": policy["policy_digest"],
                    "task_digest": policy["task_digest"],
                    "arm_condition": policy["arm_condition"]}}
                for policy in kwargs["policies"]],
                {"wall_clock_ns": 11, "cpu_time_ns": 7,
                    "peak_memory_bytes": 101})

        def process_cost_record(self, measurement):
            self.cost_index += 1
            return {**measurement, "receipt_ref": {
                "request_digest": "sha256:" + f"{self.cost_index:064x}",
                "record_digest": "sha256:" + f"{self.cost_index + 1000:064x}"}}

        def acquire_one(self, **kwargs):
            self.acquisitions.append(kwargs)
            status = ("search_exhausted" if len(self.acquisitions) == 1
                else "qualified")
            return ({"status": status,
                "runner_response_name":
                    f"{kwargs['request_prefix']}.response.json",
                "runner_packet": {"action": "propose" if status !=
                    "qualified" else "retained_candidate"},
                "search_work": {}}, [])

        def close_cohort(self, **kwargs):
            self.close = kwargs
            return ({"action": "generation_close"}, None)

    previous = [{"close_receipt": {"generation_index": index}}
        for index in range(generation_index)]
    runtime = FakeRuntime()
    progress_events = []
    close_packet, task_results, costs, close_cost = acquire_target_generation(
        runtime=runtime, cohort=cohort, seed_cohort=seed_cohort,
        generation_index=generation_index,
        seed_close_receipt={"close_digest": "sha256:" + "d" * 64},
        generation_close_results=previous,
        procedure_archive_digest="sha256:" + "e" * 64,
        strategy_revisions={strategy: "sha256:" + "1" * 64
            for strategy in DEFAULT_STRATEGY_ORDER},
        protocol_digest="sha256:" + "2" * 64,
        scorer_software_digest="sha256:" + "3" * 64,
        signing_key_id="cycle-oracle-test", oracle_public_key=b"x" * 32,
        oracle_public_key_hex=(b"x" * 32).hex(), request_prefix="pilot",
        progress_callback=lambda *event: progress_events.append(event))

    expected_progress_events = []
    for condition in CYCLE_CONDITIONS:
        expected_progress_events.extend([
            (generation_index, condition, 0, 2, "generation_arm_started"),
            (generation_index, condition, 1, 2, "target_attempt_resolved"),
            (generation_index, condition, 2, 2, "target_attempt_resolved"),
        ])
    assert progress_events == expected_progress_events

    expected_count = len(CYCLE_CONDITIONS) * 2
    history_conditions = sum(condition in {
        "no-library-static-history", "library-static-history",
        "no-library-cumulative-history", "library-cumulative-history"}
        for condition in CYCLE_CONDITIONS)
    assert len(runtime.policies) == (
        len(CYCLE_CONDITIONS) - history_conditions) * 2
    assert len(runtime.policy_batches) == history_conditions
    assert sum(len(call["policies"]) for call in runtime.policy_batches) == (
        history_conditions * 2)
    assert len(runtime.acquisitions) == expected_count
    assert [item["arm_condition"] for item in runtime.inventory_loads] == [
        "library-no-history", "library-static-history",
        "library-cumulative-history"]
    assert all(call["generation_close_result_names"] == [
        f"cycle-score-generation-{index}-close.result.json"
        for index in range(generation_index)] for call in runtime.policies)
    assert all(call["generation_close_result_names"] == [
        f"cycle-score-generation-{index}-close.result.json"
        for index in range(generation_index)]
        for call in runtime.policy_batches)
    assert set(runtime.close["responses"]) == set(CYCLE_CONDITIONS)
    assert all(len(runtime.close["responses"][condition]) == 2
        for condition in CYCLE_CONDITIONS)
    assert all(len(task_results[condition]) == 2
        for condition in CYCLE_CONDITIONS)
    assert sum(result["acquisition_status"] == "search_exhausted"
        for rows in task_results.values() for result in rows) == 1
    assert sum(result["acquisition_status"] == "qualified"
        for rows in task_results.values() for result in rows) == expected_count - 1
    assert close_packet["action"] == "generation_close"
    assert close_cost is None
    non_batched_conditions = len(CYCLE_CONDITIONS) - history_conditions
    assert len(costs) == history_conditions + non_batched_conditions * 2
    for condition in CYCLE_CONDITIONS:
        batched = condition in {
                "no-library-static-history", "library-static-history",
                "no-library-cumulative-history",
                "library-cumulative-history"}
        expected_process_count = int(batched)
        if not batched:
            expected_process_count = 2
        condition_process_count = sum(result["process_cost"]["process_count"]
            for result in task_results[condition])
        assert condition_process_count == expected_process_count
        expected_cpu_by_task = [7, 0] if batched else [17, 17]
        expected_wall_by_task = [11, 0] if batched else [13, 13]
        assert [result["process_cost"]["cpu_time_ns"]
            for result in task_results[condition]] == expected_cpu_by_task
        assert [result["process_cost"]["wall_clock_ns"]
            for result in task_results[condition]] == expected_wall_by_task


def test_public_lifecycle_error_message_preserves_bounded_child_failure_code():
    digest = "sha256:" + "a" * 64
    failure_code = "cycle_oracle_generation_close_binding_invalid"
    message = ("cycle_supervisor_child_process_failed:" + failure_code
        + ":" + digest + ":" + digest)

    assert supervisor._public_lifecycle_error_message(message) == (
        "cycle_supervisor_child_process_failed:" + failure_code)


def test_public_lifecycle_error_message_redacts_unclassified_and_unsafe_text():
    digest = "sha256:" + "b" * 64

    assert supervisor._public_lifecycle_error_message(
        "cycle_supervisor_child_process_failure_receipt_present:unclassified:"
        + digest) == (
            "cycle_supervisor_child_process_failure_receipt_present:"
            "unclassified")
    assert supervisor._public_lifecycle_error_message(
        "cycle_supervisor_child_process_failed:/private/path/task.json") == (
            "cycle_supervisor_lifecycle_failed")
