from __future__ import annotations

import copy

import pytest

from work.negative_guidance_intervention import digest
from work.typed_developmental_candidate import (
    SCHEMA_VERSION,
    create_typed_development_candidate,
    verify_typed_development_candidate,
)

pytestmark = pytest.mark.no_legacy_skip


def _evidence(*, outcome: str = "correct", record_id: str = "devrec-source") -> dict[str, str]:
    return {
        "record_id": record_id,
        "record_digest": "sha256:" + "1" * 64,
        "score_digest": "sha256:" + "2" * 64,
        "evidence_digest": "sha256:" + "3" * 64,
        "source_task_digest": "sha256:" + "4" * 64,
        "outcome": outcome,
    }


def _create(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "kind": "proposition",
        "task_family_id": "registered.family:v1",
        "proposition": "The observed response followed the recorded rule.",
        "prescription": None,
        "conflict_policy": None,
        "conflict_disposition": None,
        "applicability_predicates": [],
        "required_disposition": None,
        "supporting_evidence": [_evidence()],
        "opposing_evidence": [],
        "invalidation_conditions": "A disjoint replication contradicts the relation.",
        "induction_method": "contrastive_extraction",
    }
    values.update(overrides)
    return create_typed_development_candidate(**values)  # type: ignore[arg-type]


def test_proposition_can_be_descriptive_without_prescriptive_content() -> None:
    candidate = _create()

    verify_typed_development_candidate(candidate)

    assert candidate["kind"] == "proposition"
    assert candidate["proposition"]
    assert candidate["prescription"] is None
    assert candidate["conflict_policy"] is None
    assert candidate["authority"] is False
    assert candidate["resident_integration"] is False


def test_prescription_requires_a_disposition() -> None:
    candidate = _create(
        kind="prescription",
        prescription="Use the rule only when the applicability predicate holds.",
        required_disposition="answer",
    )

    verify_typed_development_candidate(candidate)

    with pytest.raises(ValueError, match="typed_candidate_disposition_content_mismatch"):
        _create(
            kind="prescription",
            prescription="Use the rule only when the applicability predicate holds.",
        )


def test_conflict_policy_requires_a_conflict_disposition() -> None:
    candidate = _create(
        kind="conflict_policy",
        conflict_policy="Defer when verified records disagree.",
        conflict_disposition="surface_conflict",
    )

    verify_typed_development_candidate(candidate)


def test_candidate_digest_covers_claim_and_authority_fields() -> None:
    candidate = _create()
    tampered = copy.deepcopy(candidate)
    tampered["proposition"] = "A different claim."

    with pytest.raises(ValueError, match="typed_candidate_digest_mismatch"):
        verify_typed_development_candidate(tampered)

    tampered = copy.deepcopy(candidate)
    tampered["authority"] = True

    with pytest.raises(ValueError, match="typed_candidate_shape_invalid"):
        verify_typed_development_candidate(tampered)


def test_evidence_outcome_must_match_support_or_opposition_role() -> None:
    with pytest.raises(ValueError, match="typed_candidate_supporting_evidence_invalid"):
        _create(supporting_evidence=[_evidence(outcome="wrong")])

    with pytest.raises(ValueError, match="typed_candidate_opposing_evidence_invalid"):
        _create(opposing_evidence=[_evidence(outcome="correct", record_id="devrec-other")])


def test_copy_errors_and_invalid_outputs_remain_distinct_opposing_evidence() -> None:
    candidate = _create(opposing_evidence=[
        _evidence(outcome="wrong_copied_input", record_id="devrec-copy"),
        _evidence(outcome="invalid_output", record_id="devrec-invalid"),
    ])

    verify_typed_development_candidate(candidate)

    assert candidate["schema_version"] == SCHEMA_VERSION
    assert [row["outcome"] for row in candidate["opposing_evidence"]] == [
        "wrong_copied_input", "invalid_output"]


def test_v2_candidate_remains_verifiable_without_new_outcome_labels() -> None:
    candidate = _create()
    candidate["schema_version"] = "sentientos.typed_developmental_candidate:v2"
    candidate["candidate_digest"] = digest({key: value
        for key, value in candidate.items() if key != "candidate_digest"})

    verify_typed_development_candidate(candidate)
