from __future__ import annotations

import pytest

from tools.prepare_cognition_cycle_cohort import (
    prepare_cognition_cycle_cohort,
    prepare_cycle_seed_cohort,
)
from tools.prepare_cognition_cycle_frozen_cohorts import (
    build_cycle_freeze_record,
)
from tools.score_boolean_procedure_cycle_packets import (
    FREEZE_SCHEMA,
    _check_freeze,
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
        signing_key_id=SIGNING_KEY_ID)
    request = {"protocol_digest": PROTOCOL_DIGEST,
        "seed_cohort_digest": _digest(seed_cohort),
        "scorer_software_digest": freeze["scorer_software_digest"],
        "signing_key_id": SIGNING_KEY_ID}

    assert freeze["schema_version"] == FREEZE_SCHEMA
    assert freeze["cohort_digest"] == _digest(cohort)
    assert freeze["seed_cohort_digest"] == _digest(seed_cohort)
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
