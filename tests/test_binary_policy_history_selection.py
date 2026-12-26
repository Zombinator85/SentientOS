from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from typing import Any

import pytest

from sentientos.experimental_binary_feedback_acquisition import (
    QUERY_POLICY_FIRST_SPLIT,
    QUERY_POLICY_MAX_ENTROPY,
    select_binary_output_match_query,
)
from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    compose_experimental_procedures,
)
from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.binary_policy_history_selection import (
    binary_policy_procedure_archive_digest,
    select_binary_query_policy_from_verified_history,
    verify_binary_query_policy_history_selection,
)

pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _proof(*, evidence_ref: Mapping[str, Any],
        expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _candidates() -> list[dict[str, Any]]:
    suffix = build_experimental_procedure(
        skill_id="suffix", task_family_id="binary-policy-fixture",
        input_type="text", output_type="text",
        program=[{"op": "text_suffix", "value": "!"}],
        source_bindings=[{"source_id": "suffix-source",
            "source_digest": "sha256:" + "1" * 64}],
        recurrence_context_id="ctx_" + "a" * 64)
    prefixes = [build_experimental_procedure(
        skill_id=f"prefix-{letter}", task_family_id="binary-policy-fixture",
        input_type="text", output_type="text",
        program=[{"op": "text_prefix", "value": f"{letter}:"}],
        source_bindings=[{"source_id": f"prefix-{letter}-source",
            "source_digest": "sha256:" + "2" * 64}],
        recurrence_context_id="ctx_" + "a" * 64)
        for letter in ("A", "B", "C")]
    return [compose_experimental_procedures(first=prefix, second=suffix,
        candidate_id=f"candidate-{index}")
        for index, prefix in enumerate(prefixes)]


def _policy_revisions() -> dict[str, str]:
    return {policy: _digest({"query_policy": policy}) for policy in (
        QUERY_POLICY_MAX_ENTROPY, QUERY_POLICY_FIRST_SPLIT)}


def _archive_digest() -> str:
    return binary_policy_procedure_archive_digest(_candidates())


def _outcome(*, policy: str, record_id: str, profile: str,
        archive: str, work: int, revision: str | None = None
        ) -> dict[str, Any]:
    return build_acquisition_strategy_outcome_record(
        record_id=record_id,
        strategy_id=policy,
        strategy_revision_digest=(revision or _policy_revisions()[policy]),
        source_task_digest=_digest({"source_task": record_id}),
        task_profile_digest=profile,
        procedure_archive_digest=archive,
        termination_status="qualified",
        pair_evaluations=0,
        candidate_example_evaluations=work,
        feedback_label_count=2,
        selection_work_units=1,
        elapsed_ns=work * 100,
        peak_memory_bytes=work * 8,
        evidence_ref={"evidence_id": "score-" + record_id,
            "evidence_digest": _digest({"score": record_id}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=_proof)


def _inputs(*, records: list[dict[str, Any]], source_profile: str,
        target_profile: str,
        inventory_verifier: Any = _proof) -> dict[str, Any]:
    return dict(
        candidates=_candidates(),
        probe_pool=[{"probe_id": "short", "input": "x"},
            {"probe_id": "long", "input": "x y z"}],
        task_profile_digest=target_profile,
        strategy_revision_digests=_policy_revisions(),
        history_records=records,
        history_task_profile_digests=[source_profile],
        history_inventory_evidence_ref={"evidence_id": "inventory-1",
            "evidence_digest": _digest({"inventory": 1}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        history_inventory_verifier=inventory_verifier,
        outcome_evidence_verifier=_proof)


def _run(*, records: list[dict[str, Any]], source_profile: str,
        target_profile: str,
        inventory_verifier: Any = _proof) -> dict[str, Any]:
    return select_binary_query_policy_from_verified_history(**_inputs(
        records=records, source_profile=source_profile,
        target_profile=target_profile,
        inventory_verifier=inventory_verifier))


def test_verified_history_selects_exact_query_policy_and_executes_it() -> None:
    source_profile = _digest({"profile": "source-family"})
    target_profile = _digest({"profile": "heldout-family"})
    archive = _archive_digest()
    records = [
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="entropy-a",
            profile=source_profile, archive=archive, work=80),
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="entropy-b",
            profile=source_profile, archive=archive, work=90),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="split-a",
            profile=source_profile, archive=archive, work=40),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="split-b",
            profile=source_profile, archive=archive, work=50),
    ]

    result = _run(records=records, source_profile=source_profile,
        target_profile=target_profile)

    expected_query = select_binary_output_match_query(
        candidates=_candidates(),
        probe_pool=[{"probe_id": "short", "input": "x"},
            {"probe_id": "long", "input": "x y z"}],
        query_policy_id=QUERY_POLICY_FIRST_SPLIT)
    assert result["selected_strategy_id"] == QUERY_POLICY_FIRST_SPLIT
    assert result["query"] == expected_query
    assert result["procedure_archive_digest"] == archive
    assert result["query"]["candidate_digest_set_digest"] == archive
    assert result["history_selection_record"]["matching_history_record_count"] == 4
    assert result["candidate_probe_evaluations"] == 6
    assert result["answer_values_recorded"] is False
    assert result["heldout_answers_accessed"] is False
    assert result["feedback_applied"] is False
    assert result["qualification_performed"] is False
    assert result["persistent_write_performed"] is False
    replay = verify_binary_query_policy_history_selection(
        selection_receipt=result, **_inputs(records=records,
            source_profile=source_profile, target_profile=target_profile))
    assert replay["query_policy_binding_replayed"] is True
    tampered = {**result, "selected_strategy_id": QUERY_POLICY_MAX_ENTROPY}
    with pytest.raises(ValueError,
            match="binary_policy_history_selection_replay_mismatch"):
        verify_binary_query_policy_history_selection(
            selection_receipt=tampered, **_inputs(records=records,
                source_profile=source_profile, target_profile=target_profile))


def test_same_profile_history_can_transfer_across_explicit_archive_scope() -> None:
    profile = _digest({"profile": "shared-query-profile"})
    source_archive = _digest({"archive": "qualified-source-family"})
    records = [
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="same-entropy-a",
            profile=profile, archive=source_archive, work=80),
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="same-entropy-b",
            profile=profile, archive=source_archive, work=90),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="same-split-a",
            profile=profile, archive=source_archive, work=40),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="same-split-b",
            profile=profile, archive=source_archive, work=50),
    ]
    inputs = {
        "candidates": _candidates(),
        "probe_pool": [{"probe_id": "short", "input": "x"},
            {"probe_id": "long", "input": "x y z"}],
        "task_profile_digest": profile,
        "strategy_revision_digests": _policy_revisions(),
        "history_records": records,
        "history_inventory_evidence_ref": {
            "evidence_id": "same-profile-source-inventory",
            "evidence_digest": _digest({"inventory": "same-profile"}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "history_inventory_verifier": _proof,
        "outcome_evidence_verifier": _proof,
        "history_procedure_archive_digests": [source_archive],
    }

    selected = select_binary_query_policy_from_verified_history(**inputs)
    replay = verify_binary_query_policy_history_selection(
        selection_receipt=selected, **inputs)

    assert selected["selected_strategy_id"] == QUERY_POLICY_FIRST_SPLIT
    assert selected["history_selection_record"][
        "matching_history_record_count"] == 4
    assert selected["history_selection_record"][
        "history_task_profile_digests"] == [profile]
    assert selected["history_procedure_archive_digests"] == [source_archive]
    assert replay["history_selection_replayed"] is True


def test_empty_verified_inventory_uses_fixed_max_entropy_fallback() -> None:
    source_profile = _digest({"profile": "unseen-source-bank"})
    target_profile = _digest({"profile": "target"})

    result = _run(records=[], source_profile=source_profile,
        target_profile=target_profile)

    assert result["selected_strategy_id"] == QUERY_POLICY_MAX_ENTROPY
    assert result["history_selection_record"]["fallback_reason"] == (
        "insufficient_matching_history")
    assert result["history_records_scanned"] == 0


def test_outcomes_from_another_policy_revision_cannot_change_selection() -> None:
    source_profile = _digest({"profile": "source-family"})
    target_profile = _digest({"profile": "target-family"})
    archive = _archive_digest()
    stale_revision = _digest({"query_policy": "older-first-split"})
    records = [
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="entropy-a",
            profile=source_profile, archive=archive, work=80),
        _outcome(policy=QUERY_POLICY_MAX_ENTROPY, record_id="entropy-b",
            profile=source_profile, archive=archive, work=90),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="split-old-a",
            profile=source_profile, archive=archive, work=1,
            revision=stale_revision),
        _outcome(policy=QUERY_POLICY_FIRST_SPLIT, record_id="split-old-b",
            profile=source_profile, archive=archive, work=1,
            revision=stale_revision),
    ]

    result = _run(records=records, source_profile=source_profile,
        target_profile=target_profile)

    assert result["selected_strategy_id"] == QUERY_POLICY_MAX_ENTROPY
    assert result["history_selection_record"]["matching_history_record_count"] == 2
    assert result["history_selection_record"]["strategy_observation_counts"][
        QUERY_POLICY_FIRST_SPLIT] == 0


def test_target_profile_cannot_enter_history_scope() -> None:
    profile = _digest({"profile": "target"})

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_profile_scope_includes_target"):
        _run(records=[], source_profile=profile, target_profile=profile)


def test_history_inventory_must_be_independently_verified() -> None:
    source_profile = _digest({"profile": "source"})
    target_profile = _digest({"profile": "target"})

    def reject_inventory(*, evidence_ref: Mapping[str, Any],
            expected_bindings: Mapping[str, Any]) -> dict[str, Any]:
        proof = _proof(evidence_ref=evidence_ref,
            expected_bindings=expected_bindings)
        proof["bindings"] = {**expected_bindings,
            "history_record_count": 1}
        return proof

    with pytest.raises(ValueError,
            match="acquisition_strategy_history_inventory_unverified"):
        _run(records=[], source_profile=source_profile,
            target_profile=target_profile,
            inventory_verifier=reject_inventory)


def test_adapter_rejects_extra_strategy_in_registry_binding() -> None:
    with pytest.raises(ValueError,
            match="binary_policy_history_selection_input_invalid"):
        select_binary_query_policy_from_verified_history(
            candidates=_candidates(), probe_pool=[{"probe_id": "p",
                "input": "x"}],
            task_profile_digest=_digest({"profile": "target"}),
            strategy_revision_digests={**_policy_revisions(),
                "third-method:v1": _digest({"third": "method"})},
            history_records=[],
            history_task_profile_digests=[_digest({"profile": "source"})],
            history_inventory_evidence_ref={"evidence_id": "empty-inventory",
                "evidence_digest": _digest({"inventory": "empty"}),
                "evidence_type": "frozen_strategy_outcome_inventory"},
            history_inventory_verifier=_proof,
            outcome_evidence_verifier=_proof)
