from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from tools import prepare_binary_policy_history_baseline as freezer


pytestmark = pytest.mark.no_legacy_skip


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def test_freeze_binds_generated_rosters_archive_and_implementation(
        monkeypatch):
    target = {"cohort_id": "target-fixture", "tasks": [{
        "input_type": "text", "program": [{
            "op": "text_contains_literal", "value": "target-marker"}]}]}
    target_audit = {"audit_digest": "sha256:" + "a" * 64}
    source = {"source_roster_id": "source-fixture",
        "target_cohort_id": "target-fixture", "tasks": [{
            "input_type": "text", "program": [{
                "op": "text_starts_with_literal", "value": "source-marker"}]}]}
    source_audit = {"audit_digest": "sha256:" + "b" * 64,
        "cross_source_and_target_inputs_disjoint": True}
    archive = {"archive_digest": "sha256:" + "c" * 64,
        "source_program_coverage_verified": True,
        "target_program_coverage_verified": True}
    writes = {}
    monkeypatch.setattr(freezer, "_verify_private_directory", lambda: (1, 2))
    preserved = [{"input_type": "text", "program": [{
        "op": "text_ends_with_literal", "value": f"old-marker-{index}"}]}
        for index in range(4)]
    bundle_digests = ["sha256:" + f"{index + 1:064x}"
        for index in range(4)]
    monkeypatch.setattr(freezer, "load_preserved_programs",
        lambda **kwargs: (preserved, bundle_digests))
    monkeypatch.setattr(freezer, "_publish_bundle",
        lambda *, payloads, owner, group: writes.update(payloads))
    from tools import score_boolean_procedure_cycle_packets as scorer
    from work import binary_policy_history_candidate_library as library
    from work import prepare_binary_policy_history_baseline_cohort as prep
    monkeypatch.setattr(prep, "prepare_binary_policy_history_baseline_cohort",
        lambda **kwargs: (target, target_audit))
    monkeypatch.setattr(prep, "prepare_binary_policy_history_source_roster",
        lambda **kwargs: (source, source_audit))
    monkeypatch.setattr(library, "build_binary_policy_history_candidate_library",
        lambda **kwargs: archive)
    monkeypatch.setattr(scorer, "current_implementation_file_digests",
        lambda: {"fixture.py": "sha256:" + "d" * 64})
    monkeypatch.setattr(scorer, "current_scorer_software_digest",
        lambda: "sha256:" + "e" * 64)

    bundle_name = "binary-history-baseline-bundle-0123456789abcdef.json"
    summary = freezer.prepare_and_freeze_binary_history_baseline(
        protocol_digest="sha256:" + "f" * 64,
        signing_key_id="oracle-fixture-v1", bundle_name=bundle_name)

    assert set(writes) == {bundle_name}
    assert writes[bundle_name][1] == 0o440
    bundle = json.loads(writes[bundle_name][0])
    assert bundle["schema_version"] == freezer.BUNDLE_SCHEMA
    assert bundle["target_cohort"] == target
    assert bundle["source_roster"] == source
    freeze = bundle["freeze"]
    assert freeze["target_cohort_digest"] == _digest(target)
    assert freeze["source_roster_digest"] == _digest(source)
    assert freeze["candidate_archive_digest"] == archive["archive_digest"]
    assert freeze["implementation_file_digests"] == {
        "fixture.py": "sha256:" + "d" * 64}
    assert summary["authority"] is False
    assert summary["answer_values_recorded"] is False
    assert summary["bundle_name"] == bundle_name
    assert "tasks" not in summary


def test_freeze_rejects_cross_roster_or_archive_audit_failure(monkeypatch):
    target = {"cohort_id": "target-fixture", "tasks": []}
    source = {"target_cohort_id": "other-target", "tasks": []}
    monkeypatch.setattr(freezer, "_verify_private_directory", lambda: (1, 2))
    monkeypatch.setattr(freezer, "load_preserved_programs",
        lambda **kwargs: ([], ["sha256:" + f"{index + 1:064x}"
            for index in range(4)]))
    from work import prepare_binary_policy_history_baseline_cohort as prep
    from work import binary_policy_history_candidate_library as library
    monkeypatch.setattr(prep, "prepare_binary_policy_history_baseline_cohort",
        lambda **kwargs: (target, {"audit_digest": "sha256:" + "a" * 64}))
    monkeypatch.setattr(prep, "prepare_binary_policy_history_source_roster",
        lambda **kwargs: (source, {"audit_digest": "sha256:" + "b" * 64,
            "cross_source_and_target_inputs_disjoint": True}))
    monkeypatch.setattr(library, "build_binary_policy_history_candidate_library",
        lambda **kwargs: {"archive_digest": "sha256:" + "c" * 64,
            "source_program_coverage_verified": True,
            "target_program_coverage_verified": True})

    with pytest.raises(freezer.BinaryHistoryFreezeError,
            match="binary_history_freeze_audit_failed"):
        freezer.prepare_and_freeze_binary_history_baseline(
            protocol_digest="sha256:" + "f" * 64,
            signing_key_id="oracle-fixture-v1")
