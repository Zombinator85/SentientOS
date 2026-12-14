from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from sentientos.local_model_authority import digest_payload
from work import collect_ordinary_chat_prior_probe_exposure_inventory as collector
from work.build_ordinary_chat_independent_transfer_plan import (
    build_plan, validate_prior_exposure_inventory,
)

pytestmark = pytest.mark.no_legacy_skip


def _resident_inventory(probes: list[int]) -> dict[str, Any]:
    body = {
        "schema_version": "sentientos.resident_history_probe_input_inventory:v1",
        "history_state_digest": "a" * 64,
        "record_count": 3,
        "record_refs_digest": "b" * 64,
        "probe_inputs": probes,
        "probe_inputs_digest": digest_payload({"probe_inputs": probes}),
        "owner_verified": True,
        "authority": False,
    }
    return {**body, "inventory_digest": digest_payload(body)}


def _prior_target_inventory(probes: list[int], *,
        task_family_id: str = collector.TASK_FAMILY_ID) -> dict[str, Any]:
    return collector.build_prior_target_exposure_inventory(
        probe_inputs=probes, task_family_id=task_family_id,
        source_artifacts=[{
            "source_id": "completed-target-cohort-20261201",
            "source_artifact_sha256": "c" * 64,
            "completion_artifact_sha256": "d" * 64,
            "completion_plan_digest": "sha256:" + "e" * 64,
            "probe_inputs": probes,
        }])


def test_prior_exposure_inventory_can_scope_a_second_registered_family(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    v7_family = "rootless_integer_affine_transfer_wide_range_v7"
    raw = json.dumps({"records": [
        {"task_family_id": collector.TASK_FAMILY_ID, "probe_inputs": [100]},
        {"task_family_id": v7_family, "probe_inputs": [200, 300]},
    ]}, sort_keys=True).encode("utf-8")
    monkeypatch.setattr(collector, "_committed_json_artifacts",
        lambda _root: ("1" * 40, [("artifacts/experiments/prior.json", raw)]))
    prior_targets = _prior_target_inventory([400], task_family_id=v7_family)

    result = collector.collect_inventory(tmp_path,
        prior_target_inventory=prior_targets, task_family_id=v7_family)

    assert result["task_family_id"] == v7_family
    assert result["published_unique_prior_probe_inputs"] == [200, 300]
    assert result["prior_target_probe_inputs"] == [400]
    assert result["unique_prior_probe_inputs"] == [200, 300, 400]
    assert result["source_manifest"]["task_family_id"] == v7_family

    with pytest.raises(ValueError, match="prior target exposure inventory binding"):
        collector.collect_inventory(tmp_path, prior_target_inventory=prior_targets)


def _stub_committed_artifact(monkeypatch: pytest.MonkeyPatch,
        document: dict[str, Any]) -> None:
    raw = json.dumps(document, sort_keys=True).encode("utf-8")
    monkeypatch.setattr(collector, "_committed_json_artifacts",
        lambda _root: ("1" * 40, [("artifacts/experiments/prior.json", raw)]))


def test_prior_exposure_inventory_combines_owner_history_and_published_inputs(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_committed_artifact(monkeypatch, {
        "task_family_id": collector.TASK_FAMILY_ID,
        "probe_inputs": [100, 200],
    })

    owner_inventory = _resident_inventory([200, 300])
    result = collector.collect_inventory(tmp_path,
        resident_history_inventory=owner_inventory)

    assert result["status"] == "committed_artifacts_and_retained_history_digest_bound"
    assert result["published_unique_prior_probe_inputs"] == [100, 200]
    assert result["resident_history_probe_inputs"] == [200, 300]
    assert result["unique_prior_probe_inputs"] == [100, 200, 300]
    assert result["unique_prior_probe_input_count"] == 3
    assert result["published_distinct_probe_input_count"] == 2
    history_source = result["source_manifest"]["resident_history_inventory"]
    assert history_source["status"] == (
        "owner_inventory_digest_validated_not_independently_authenticated")
    assert history_source["inventory_digest"] == owner_inventory["inventory_digest"]
    assert result["source_manifest"][
        "recognized_probe_input_value_count_definition"] == (
            "published_occurrences_plus_one_per_distinct_external_input_source:v1")
    assert result["source_manifest_digest"] == collector._canonical_digest(
        result["source_manifest"])
    assert result["source_manifest"]["unique_prior_probe_inputs_digest"] == (
        collector._canonical_digest([100, 200, 300]))
    prior_target_inventory = _prior_target_inventory([100, 400])
    result = collector.collect_inventory(tmp_path,
        resident_history_inventory=owner_inventory,
        prior_target_inventory=prior_target_inventory)
    assert result["status"] == (
        "committed_artifacts_retained_history_and_prior_targets_bound")
    assert result["prior_target_probe_inputs"] == [100, 400]
    assert result["unique_prior_probe_inputs"] == [100, 200, 300, 400]
    assert result["source_manifest"]["prior_target_inventory"][
        "inventory_digest"] == prior_target_inventory["inventory_digest"]
    assert result["source_manifest"]["prior_target_inventory"]["status"] == (
        "caller_asserted_source_artifact_digests_not_independently_authenticated")
    target_bindings = result["source_manifest"]["prior_target_inventory"][
        "source_artifact_bindings"]
    assert target_bindings == [{
        "source_id": "completed-target-cohort-20261201",
        "source_artifact_sha256": "c" * 64,
        "completion_artifact_sha256": "d" * 64,
        "completion_plan_digest": "sha256:" + "e" * 64,
        "distinct_probe_input_count": 2,
        "probe_input_values_digest": collector._canonical_digest([100, 400]),
    }]
    plan, _ = build_plan(20261130,
        prior_exposure_inputs=result["unique_prior_probe_inputs"],
        prior_exposure_source_manifest=result["source_manifest"])
    assert validate_prior_exposure_inventory(plan, require_supplied=True) == [
        100, 200, 300, 400]
    planned = {probe for task in plan["tasks"]
        for session in task["probe_inputs"].values()
        for tier in session.values() for probe in tier}
    assert not planned.intersection({100, 200, 300, 400})


def test_prior_exposure_inventory_preserves_artifact_only_scope_without_owner_data(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_committed_artifact(monkeypatch, {
        "task_family_id": collector.TASK_FAMILY_ID,
        "probe_inputs": [100, 200],
    })

    result = collector.collect_inventory(tmp_path)

    assert result["status"] == (
        "committed_repository_artifacts_only_resident_history_not_scanned")
    assert result["unique_prior_probe_inputs"] == [100, 200]
    assert result["source_manifest"]["resident_history_inventory"]["status"] == (
        "not_supplied")


def test_prior_exposure_inventory_rejects_tampered_owner_digest(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_committed_artifact(monkeypatch, {
        "task_family_id": collector.TASK_FAMILY_ID,
        "probe_inputs": [100],
    })
    inventory = _resident_inventory([300])
    inventory["probe_inputs"] = [301]

    with pytest.raises(ValueError, match="resident history probe inventory binding"):
        collector.collect_inventory(tmp_path,
            resident_history_inventory=copy.deepcopy(inventory))


def test_prior_exposure_inventory_rejects_tampered_unretained_target_inventory(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_committed_artifact(monkeypatch, {
        "task_family_id": collector.TASK_FAMILY_ID,
        "probe_inputs": [100],
    })
    inventory = _prior_target_inventory([300])
    inventory["probe_inputs"] = [301]

    with pytest.raises(ValueError, match="prior target exposure inventory binding"):
        collector.collect_inventory(tmp_path, prior_target_inventory=inventory)


def test_prior_target_inventory_requires_union_of_bound_artifact_inputs() -> None:
    with pytest.raises(ValueError, match="source artifact union"):
        collector.build_prior_target_exposure_inventory(
            probe_inputs=[300], source_artifacts=[{
                "source_id": "completed-target-cohort-20261201",
                "source_artifact_sha256": "c" * 64,
                "completion_artifact_sha256": "d" * 64,
                "completion_plan_digest": "sha256:" + "e" * 64,
                "probe_inputs": [301],
            }])


def test_prior_target_inventory_requires_plan_and_completion_fingerprints() -> None:
    with pytest.raises(ValueError, match="prior target exposure inventory binding"):
        collector.build_prior_target_exposure_inventory(
            probe_inputs=[300], source_artifacts=[{
                "source_id": "completed-target-cohort-20261201",
                "source_artifact_sha256": "c" * 64,
                "completion_artifact_sha256": "invalid",
                "completion_plan_digest": "sha256:" + "e" * 64,
                "probe_inputs": [300],
            }])
