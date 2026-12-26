from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from sentientos.experimental_binary_feedback_acquisition import (
    select_binary_output_match_query,
)
from tools.score_boolean_procedure_cycle_packets import (
    CycleOraclePacketError,
    _process_binary_history_feedback,
)
from work.binary_policy_history_baseline_scorer import (
    build_binary_policy_history_empty_history_selection,
    verify_binary_policy_history_feedback_receipt,
)
from tools import prepare_binary_policy_history_baseline as freezer


pytestmark = pytest.mark.no_legacy_skip


def _fixture_bundle(monkeypatch) -> dict[str, Any]:
    payloads = {}
    monkeypatch.setattr(freezer, "_verify_private_directory",
        lambda: (1, 2))
    monkeypatch.setattr(freezer, "_publish_bundle",
        lambda *, payloads, owner, group: payloads_out.update(payloads))
    payloads_out = payloads
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    freezer.prepare_and_freeze_binary_history_baseline(
        protocol_digest="sha256:" + "a" * 64, signing_key_id=key_id)
    return json.loads(payloads[freezer.FREEZE_NAME][0])


def _request_for_source_task(bundle: dict[str, Any]) -> dict[str, Any]:
    from tools.score_boolean_procedure_cycle_independent import (
        boolean_procedure_task_digest,
    )

    freeze = bundle["freeze"]
    task = bundle["source_roster"]["tasks"][0]
    candidates = [row for row in bundle["candidate_archive"]["candidates"]
        if row["task_family_id"] == task["task_family_id"]]
    probes = [{"probe_id": row["probe_id"], "input": row["input"]}
        for row in task["probe_rows"] if row["role"] == "acquisition"]
    policy_id = "maximum_entropy:v1"
    selection, _, _, _ = build_binary_policy_history_empty_history_selection(
        candidates=candidates, acquisition_probe_pool=probes, task=task,
        freeze_digest=freeze["freeze_digest"],
        default_strategy_id=policy_id)
    query = select_binary_output_match_query(candidates=candidates,
        probe_pool=probes, query_policy_id=policy_id)
    return {"schema_version":
            "sentientos.binary_policy_history_baseline_oracle_request:v1",
        "action": "binary_history_feedback",
        "freeze_digest": freeze["freeze_digest"],
        "task_digest": boolean_procedure_task_digest(task=task),
        "task_family_id": task["task_family_id"],
        "selected_query_policy_id": policy_id,
        "policy_selection_receipt_digest": selection[
            "selection_receipt_digest"],
        "sequence_index": 0, "query": query}


def test_oracle_replays_sealed_empty_history_query_and_signs_one_bit(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    request = _request_for_source_task(bundle)
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    freeze_semantic = {key: value for key, value in bundle["freeze"].items()
        if key != "freeze_digest"}
    bundle["freeze"]["freeze_digest"] = hashlib.sha256(json.dumps(
        freeze_semantic, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    bundle["freeze"]["freeze_digest"] = "sha256:" + bundle["freeze"][
        "freeze_digest"]
    request["freeze_digest"] = bundle["freeze"]["freeze_digest"]
    request = _request_for_source_task(bundle)

    packet = _process_binary_history_feedback(request=request, bundle=bundle,
        key=key, signing_key_id=key_id)

    assert packet["action"] == "binary_history_feedback"
    assert packet["feedback_packet"]["raw_target_output_released"] is False
    assert '"target_output":' not in json.dumps(packet)
    receipt = packet["feedback_packet"]["receipt"]
    evidence_ref = packet["feedback_packet"]["feedback"]["evidence_ref"]
    verified = verify_binary_policy_history_feedback_receipt(
        evidence_ref=evidence_ref, expected_bindings=receipt["bindings"],
        receipt=receipt, protocol_digest=bundle["freeze"]["protocol_digest"],
        scorer_software_digest=bundle["freeze"]["scorer_software_digest"],
        signing_key_id=key_id, public_key=public)
    assert verified["verified"] is True


def test_oracle_rejects_selection_digest_changed_after_runner_selection(
        monkeypatch):
    bundle = _fixture_bundle(monkeypatch)
    request = _request_for_source_task(bundle)
    request["policy_selection_receipt_digest"] = "sha256:" + "f" * 64
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    bundle["freeze"]["signing_key_id"] = key_id
    semantic = {key: value for key, value in bundle["freeze"].items()
        if key != "freeze_digest"}
    digest = hashlib.sha256(json.dumps(semantic, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode(
            "utf-8")).hexdigest()
    bundle["freeze"]["freeze_digest"] = "sha256:" + digest
    request["freeze_digest"] = "sha256:" + digest

    with pytest.raises(CycleOraclePacketError,
            match="cycle_oracle_binary_history_feedback_invalid"):
        _process_binary_history_feedback(request=request, bundle=bundle,
            key=key, signing_key_id=key_id)
