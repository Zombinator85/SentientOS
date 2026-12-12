from __future__ import annotations

import pytest

from sentientos.local_model_authority import digest_payload
from work.context_bound_history_v8_protocol import SESSION_CALL_LIMIT
from work.context_bound_history_v8_scoring import ARMS
from work.score_context_bound_history_v8 import (
    _history_selected_from_pair,
    _model_authority_id,
    _paired_tasks_per_shard,
)

pytestmark = pytest.mark.no_legacy_skip


def test_model_authority_id_uses_the_bound_identity_seed() -> None:
    identity = {
        "engine": "ollama",
        "semantic_artifact_identity": "sha256:" + "a" * 64,
        "configuration_digest": "b" * 64,
        "sidecar_metadata_digest": "c" * 64,
    }
    expected = "lma-" + digest_payload({
        "engine": identity["engine"],
        "semantic_artifact_identity": identity["semantic_artifact_identity"],
        "configuration_digest": identity["configuration_digest"],
        "sidecar_metadata_digest": identity["sidecar_metadata_digest"],
    })[:24]

    assert _model_authority_id(identity) == expected


def test_model_authority_id_rejects_incomplete_identity() -> None:
    assert _model_authority_id({"engine": "ollama"}) is None


def test_shard_contains_one_paired_task_per_two_calls() -> None:
    assert len(ARMS) == 2
    assert _paired_tasks_per_shard() == SESSION_CALL_LIMIT // 2 == 16
    assert _paired_tasks_per_shard() * 4 == 64


def test_history_selection_is_read_from_pair_manifest_row() -> None:
    target_plan_row = {"task_digest": "sha256:" + "d" * 64}
    pair_row = {"context_condition": "recurring", "history_selected": True}

    assert "history_selected" not in target_plan_row
    assert _history_selected_from_pair(pair_row) is True
    assert _history_selected_from_pair(target_plan_row) is False
