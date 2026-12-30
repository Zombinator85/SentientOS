from __future__ import annotations

import copy

import pytest

from tools.prepare_cognition_cycle_cohort import (
    TEXT_PROFILE_CONDITIONAL_MODULO3,
    TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3,
    audit_cycle_seed_cohort,
    cycle_task_profile_digest,
    prepare_cycle_seed_cohort,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
)


pytestmark = pytest.mark.no_legacy_skip

SEED_DESIGN_DIGEST = "sha256:" + "a" * 64


def test_cycle_seed_cohort_is_balanced_and_audit_withholds_answers():
    cohort, audit = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)

    assert len(cohort["tasks"]) == 18
    assert audit["task_count"] == 18
    assert audit["task_depth_counts"] == {"1": 6, "2": 6, "3": 6}
    assert audit["strategy_priority_counts"] == {
        strategy: 6 for strategy in DEFAULT_STRATEGY_ORDER}
    assert audit["strategy_priority_counts_by_depth"] == {
        str(depth): {strategy: 2 for strategy in DEFAULT_STRATEGY_ORDER}
        for depth in (1, 2, 3)}
    assert audit["cross_task_input_overlap_count"] == 0
    assert audit["unique_recurrence_context_count"] == 18
    assert audit["minimum_depth_grammar_verified"] is True
    assert audit["answer_values_recorded"] is False
    assert audit["reference_answers_evaluated"] is False
    assert all("program" not in entry and "probe_rows" not in entry
        for entry in audit.values() if isinstance(entry, list))
    assert audit_cycle_seed_cohort(cohort=cohort) == audit


def test_task_profile_digest_matches_structure_not_private_parameters():
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    tasks_by_depth = {}
    for entry in cohort["tasks"]:
        task = entry["task"]
        digest = cycle_task_profile_digest(task=task)
        depth = entry["generation_index"]
        tasks_by_depth.setdefault(depth, set()).add(digest)
    assert all(len(profiles) == 1 for profiles in tasks_by_depth.values())
    assert len({next(iter(profiles)) for profiles in tasks_by_depth.values()}) == 3


def test_profile_scheduled_source_seed_is_balanced_bound_and_auditable():
    schedule = [None, TEXT_PROFILE_CONDITIONAL_MODULO3,
        TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3]
    cohort, audit = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST,
        operator_profile_ids_by_generation=schedule)

    assert cohort["schema_version"] == (
        "sentientos.boolean_procedure_cycle_seed_roster:v2")
    assert cohort["operator_profile_ids_by_generation"] == schedule
    assert audit["operator_profile_ids_by_generation"] == schedule
    assert audit["task_depth_counts"] == {"1": 6, "2": 6, "3": 6}
    assert audit["strategy_priority_counts_by_depth"] == {
        str(depth): {strategy: 2 for strategy in DEFAULT_STRATEGY_ORDER}
        for depth in (1, 2, 3)}
    for entry in cohort["tasks"]:
        if entry["generation_index"] == 0:
            continue
        profile_id = schedule[entry["generation_index"]]
        assert tuple(operation["op"] for operation in
            entry["task"]["program"]) == {
                TEXT_PROFILE_CONDITIONAL_MODULO3: (
                    "text_replace_after_token", "text_length_modulo"),
                TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3: (
                    "text_replace_after_token", "text_replace_after_token",
                    "text_length_modulo"),
            }[profile_id]
    assert audit_cycle_seed_cohort(cohort=cohort) == audit

    tampered = copy.deepcopy(cohort)
    tampered["operator_profile_ids_by_generation"][1] = None
    with pytest.raises(ValueError,
            match="boolean_cycle_seed_profile_schedule_mismatch"):
        audit_cycle_seed_cohort(cohort=tampered)


@pytest.mark.parametrize("schedule", [
    [None, TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3,
        TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3],
    [None, TEXT_PROFILE_CONDITIONAL_MODULO3],
    [None, "unknown", TEXT_PROFILE_DOUBLE_CONDITIONAL_MODULO3],
])
def test_profile_scheduled_source_seed_rejects_invalid_depth_binding(schedule):
    with pytest.raises(ValueError,
            match="boolean_cycle_seed_profile_schedule_invalid"):
        prepare_cycle_seed_cohort(seed_design_digest=SEED_DESIGN_DIGEST,
            operator_profile_ids_by_generation=schedule)


def test_cycle_seed_audit_rejects_unbalanced_priority_with_resigned_plan():
    cohort, _ = prepare_cycle_seed_cohort(
        seed_design_digest=SEED_DESIGN_DIGEST)
    changed = copy.deepcopy(cohort)
    original_priority = changed["tasks"][0]["strategy_priority_id"]
    changed["tasks"][0]["strategy_priority_id"] = next(
        strategy for strategy in DEFAULT_STRATEGY_ORDER
        if strategy != original_priority)

    with pytest.raises(ValueError,
            match="boolean_cycle_seed_priority_balance_invalid"):
        audit_cycle_seed_cohort(cohort=changed)
