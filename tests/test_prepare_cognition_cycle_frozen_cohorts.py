from __future__ import annotations

import pytest

from tools.prepare_cognition_cycle_cohort import (
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)
from tools.prepare_cognition_cycle_frozen_cohorts import (
    _audit_confirmatory_nonoverlap,
    build_cycle_freeze_record,
    build_source_cycle_freeze_record,
)
from tools.score_boolean_procedure_cycle_packets import (
    FREEZE_SCHEMA,
    _check_freeze,
    _check_source_freeze,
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
