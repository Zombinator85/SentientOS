from __future__ import annotations

import hashlib
import json

import pytest

from work.acquisition_strategy_history_ablation import (
    build_acquisition_strategy_outcome_record,
)
from work.qualified_procedure_history_selection import (
    reverify_qualified_procedure_history_selection,
    select_qualified_procedure_by_acquisition_history,
)


pytestmark = pytest.mark.no_legacy_skip


def _digest(value: object) -> str:
    body = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(body).hexdigest()


def _proof(*, evidence_ref, expected_bindings):
    return {"evidence_id": evidence_ref["evidence_id"],
        "evidence_digest": evidence_ref["evidence_digest"],
        "verified": True, "bindings": expected_bindings}


def _permission_proof(*, evidence_ref, expected_bindings):
    if evidence_ref["evidence_digest"] != _digest(expected_bindings):
        return {"evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": False, "bindings": {}}
    return _proof(evidence_ref=evidence_ref,
        expected_bindings=expected_bindings)


def _outcome(*, source: str, index: int, qualified: bool,
        pair_evaluations: int, profile: str, archive: str) -> dict:
    return build_acquisition_strategy_outcome_record(
        record_id=f"source-{index}", strategy_id=source,
        strategy_revision_digest=source,
        source_task_digest=_digest({"source_task": index}),
        task_profile_digest=profile,
        procedure_archive_digest=archive,
        termination_status="qualified" if qualified else "failed",
        pair_evaluations=pair_evaluations,
        candidate_example_evaluations=pair_evaluations // 2,
        feedback_label_count=2, selection_work_units=1,
        elapsed_ns=pair_evaluations * 100,
        peak_memory_bytes=pair_evaluations * 8,
        evidence_ref={"evidence_id": f"score-{index}",
            "evidence_digest": _digest({"score": index}),
            "evidence_type": "independently_scored_strategy_outcome"},
        evidence_verifier=_proof)


def _inputs(*, sources: list[str], records: list[dict],
        permission_digest: str, profile: str, archive: str,
        history_task_profile_digests: list[str] | None = None):
    permission_bindings = {
        "permission_inventory_digest": permission_digest,
        "eligible_source_candidate_digests": sorted(sources),
        "task_profile_digest": profile,
        "procedure_archive_digest": archive,
        "authority": False,
        "execution_authority": False,
    }
    result = {
        "eligible_source_candidate_digests": sources,
        "permission_inventory_digest": permission_digest,
        "permission_inventory_evidence_ref": {
            "evidence_id": "procedure-permission-inventory-v1",
            "evidence_digest": _digest(permission_bindings),
            "evidence_type": "qualified_procedure_permission_inventory"},
        "permission_inventory_verifier": _permission_proof,
        "default_source_candidate_digest": sources[0],
        "task_profile_digest": profile,
        "procedure_archive_digest": archive,
        "history_records": records,
        "history_inventory_evidence_ref": {
            "evidence_id": "history-inventory-v1",
            "evidence_digest": _digest({"history_inventory": 1}),
            "evidence_type": "frozen_strategy_outcome_inventory"},
        "history_inventory_verifier": _proof,
        "outcome_evidence_verifier": _proof,
    }
    if history_task_profile_digests is not None:
        result["history_task_profile_digests"] = history_task_profile_digests
    return result


def test_same_permission_inventory_with_history_changes_selected_source():
    source_a = _digest({"qualified_source": "a"})
    source_b = _digest({"qualified_source": "b"})
    sources = [source_a, source_b]
    profile = _digest({"task_profile": "same-typed-family"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    permission = _digest({"permission_inventory": sources})
    records = [
        _outcome(source=source_a, index=1, qualified=False,
            pair_evaluations=20, profile=profile, archive=archive),
        _outcome(source=source_a, index=2, qualified=False,
            pair_evaluations=18, profile=profile, archive=archive),
        _outcome(source=source_b, index=3, qualified=True,
            pair_evaluations=30, profile=profile, archive=archive),
        _outcome(source=source_b, index=4, qualified=True,
            pair_evaluations=28, profile=profile, archive=archive),
    ]

    treatment = select_qualified_procedure_by_acquisition_history(
        **_inputs(sources=sources, records=records,
            permission_digest=permission, profile=profile, archive=archive))
    control = select_qualified_procedure_by_acquisition_history(
        **_inputs(sources=sources, records=[],
            permission_digest=permission, profile=profile, archive=archive))

    assert treatment["selected_source_candidate_digest"] == source_b
    assert control["selected_source_candidate_digest"] == source_a
    assert treatment["permission_inventory_digest"] == permission
    assert control["permission_inventory_digest"] == permission
    assert treatment["permission_inventory_reverified"] is True
    assert control["permission_inventory_reverified"] is True
    assert treatment["permission_inventory_verification_count"] == 1
    assert control["permission_inventory_verification_count"] == 1
    assert treatment["eligible_source_candidate_digests"] == (
        control["eligible_source_candidate_digests"])
    assert treatment["history_records_scanned"] == 4
    assert treatment["outcome_receipt_rechecks"] == 4
    assert treatment["history_inventory_receipt_rechecks"] == 1
    assert treatment["permission_inventory_receipt_rechecks"] == 1
    assert treatment["evidence_receipt_rechecks"] == 6
    assert control["history_records_scanned"] == 0
    replay = reverify_qualified_procedure_history_selection(
        selection_record=treatment,
        **_inputs(sources=sources, records=records,
            permission_digest=permission, profile=profile, archive=archive))
    assert replay["same_eligible_source_set_reverified"] is True
    assert replay["history_reverified"] is True
    assert replay["outcome_receipt_rechecks"] == 8
    assert replay["history_inventory_receipt_rechecks"] == 2
    assert replay["permission_inventory_receipt_rechecks"] == 1
    assert replay["evidence_receipt_rechecks"] == 11
    assert replay["selection_work_units"] == 13


def test_legacy_history_selection_receipts_replay():
    source_a = _digest({"qualified_source": "a"})
    source_b = _digest({"qualified_source": "b"})
    profile = _digest({"task_profile": "same-typed-family"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    permission = _digest({"permission_inventory": [source_a, source_b]})
    records = [_outcome(source=source_b, index=index, qualified=True,
        pair_evaluations=20, profile=profile, archive=archive)
        for index in (1, 2)]
    inputs = _inputs(sources=[source_a, source_b], records=records,
        permission_digest=permission, profile=profile, archive=archive)
    current = select_qualified_procedure_by_acquisition_history(**inputs)

    legacy_records = []
    for outer_schema, inner_schema in (
            ("sentientos.qualified_procedure_history_selection:v2",
                "sentientos.acquisition_strategy_history_selection:v3"),
            ("sentientos.qualified_procedure_history_selection:v1",
                "sentientos.acquisition_strategy_history_selection:v2")):
        inner = {key: value for key, value
            in current["history_selection_record"].items()
            if key not in {"outcome_receipt_rechecks",
                "history_inventory_receipt_rechecks", "selection_digest"}}
        if inner_schema.endswith(":v2"):
            inner.pop("minimum_observations_per_strategy", None)
            inner.pop("strategy_observation_counts", None)
        inner["schema_version"] = inner_schema
        inner["selection_digest"] = _digest(inner)
        outer = dict(current)
        outer["schema_version"] = outer_schema
        outer["history_selection_record"] = inner
        outer["history_selection_digest"] = inner["selection_digest"]
        for key in ("outcome_receipt_rechecks",
                "history_inventory_receipt_rechecks",
                "permission_inventory_receipt_rechecks"):
            outer.pop(key, None)
        if outer_schema.endswith(":v1"):
            outer.pop("evidence_receipt_rechecks")
        outer["selection_digest"] = _digest({
            key: value for key, value in outer.items()
            if key != "selection_digest"})
        legacy_records.append(outer)

    for legacy in legacy_records:
        replay = reverify_qualified_procedure_history_selection(
            selection_record=legacy, **inputs)
        assert replay["selection_digest"] == legacy["selection_digest"]


def test_selection_rejects_history_for_different_archive_or_profile():
    source_a = _digest({"qualified_source": "a"})
    source_b = _digest({"qualified_source": "b"})
    profile = _digest({"task_profile": "same-typed-family"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    records = [_outcome(source=source_b, index=index, qualified=True,
        pair_evaluations=20, profile=profile, archive=archive)
        for index in (1, 2)]
    wrong_profile = _digest({"task_profile": "unrelated"})

    selection = select_qualified_procedure_by_acquisition_history(**_inputs(
        sources=[source_a, source_b], records=records,
        permission_digest=_digest({"permission": 1}),
        profile=wrong_profile, archive=archive))

    assert selection["selected_source_candidate_digest"] == source_a
    assert selection["history_selection_record"]["fallback_reason"] == (
        "insufficient_matching_history")

    wrong_archive = _digest({"archive": "another-frozen-procedure-library"})
    archive_scoped = select_qualified_procedure_by_acquisition_history(
        **_inputs(sources=[source_a, source_b], records=records,
            permission_digest=_digest({"permission": 1}),
            profile=profile, archive=wrong_archive))

    assert archive_scoped["selected_source_candidate_digest"] == source_a
    assert archive_scoped["history_selection_record"]["fallback_reason"] == (
        "insufficient_matching_history")


def test_explicit_profile_scope_uses_history_from_prior_profile():
    source_a = _digest({"qualified_source": "default"})
    source_b = _digest({"qualified_source": "successful-history"})
    training_profile = _digest({"task_profile": "prior-profile"})
    target_profile = _digest({"task_profile": "new-profile"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    records = [_outcome(source=source_b, index=index, qualified=True,
        pair_evaluations=20, profile=training_profile, archive=archive)
        for index in (1, 2)]

    selection = select_qualified_procedure_by_acquisition_history(**_inputs(
        sources=[source_a, source_b], records=records,
        permission_digest=_digest({"permission": "frozen"}),
        profile=target_profile, archive=archive,
        history_task_profile_digests=[training_profile]))

    assert selection["selected_source_candidate_digest"] == source_b
    assert selection["history_selection_record"][
        "history_task_profile_digests"] == [training_profile]
    assert selection["history_selection_record"][
        "matching_history_record_count"] == 2


def test_permission_inventory_is_bound_to_replay():
    source_a = _digest({"qualified_source": "a"})
    source_b = _digest({"qualified_source": "b"})
    profile = _digest({"task_profile": "same-typed-family"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    inputs = _inputs(sources=[source_a, source_b], records=[],
        permission_digest=_digest({"permission": "frozen"}),
        profile=profile, archive=archive)
    selection = select_qualified_procedure_by_acquisition_history(**inputs)

    changed = dict(inputs)
    changed["permission_inventory_digest"] = _digest({
        "permission": "changed"})
    with pytest.raises(ValueError,
            match="qualified_procedure_history_permission_inventory_unverified"):
        reverify_qualified_procedure_history_selection(
            selection_record=selection, **changed)


def test_permission_evidence_binds_exact_candidate_roster():
    source_a = _digest({"qualified_source": "a"})
    source_b = _digest({"qualified_source": "b"})
    profile = _digest({"task_profile": "same-typed-family"})
    archive = _digest({"archive": "same-frozen-procedure-library"})
    inputs = _inputs(sources=[source_a, source_b], records=[],
        permission_digest=_digest({"permission": "frozen"}),
        profile=profile, archive=archive)

    changed = dict(inputs)
    changed["eligible_source_candidate_digests"] = [source_a]
    with pytest.raises(ValueError,
            match="qualified_procedure_history_permission_inventory_unverified"):
        select_qualified_procedure_by_acquisition_history(**changed)
