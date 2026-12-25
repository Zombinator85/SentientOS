from __future__ import annotations

from pathlib import Path

import pytest

from tools.boolean_procedure_cycle_strategy_policy import (
    SOURCE_BOOTSTRAP_ARCHIVE_DIGEST,
)
from tools.prepare_cognition_cycle_cohort import (
    CYCLE_CONDITIONS,
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)
from tools.cognition_cycle_lifecycle_supervisor import (
    CognitionCycleLifecycleError,
    LIFECYCLE_STAGES,
    advance_lifecycle_checkpoint,
    build_lifecycle_protocol_plan,
    build_policy_attestation_request,
    build_seed_policy,
    build_target_policy,
    new_lifecycle_checkpoint,
    load_lifecycle_checkpoint,
    strategy_revision_digests,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


pytestmark = pytest.mark.no_legacy_skip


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
            "peak_memory_bytes": 100},
            {"wall_clock_ns": 15, "cpu_time_ns": None,
                "peak_memory_bytes": None}])

    assert checkpoint["completed_stages"] == [LIFECYCLE_STAGES[0]]
    assert checkpoint["process_cost"] == {"process_count": 2,
        "wall_clock_ns": 25, "cpu_time_ns": 7,
        "cpu_measurement_count": 1, "peak_memory_bytes": 100,
        "peak_memory_measurement_count": 1}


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


def test_persistent_lifecycle_checkpoint_requires_root_wsl():
    with pytest.raises(CognitionCycleLifecycleError,
            match="cycle_supervisor_root_wsl_required"):
        load_lifecycle_checkpoint()
