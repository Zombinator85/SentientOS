from __future__ import annotations

import hashlib
import json

import pytest

from sentientos.local_model_authority import digest_payload
from work import ordinary_chat_transfer_model_identity as identity_bridge

pytestmark = pytest.mark.no_legacy_skip


def _write_bridge_audit(tmp_path, monkeypatch):
    manifest_sha256 = "a" * 64
    model_sha256 = "b" * 64
    monkeypatch.setattr(identity_bridge, "MODEL_MANIFEST_SHA256", manifest_sha256)
    monkeypatch.setattr(identity_bridge, "MODEL_CONTENT_SHA256", model_sha256)
    monkeypatch.setattr(identity_bridge, "LEGACY_MANIFEST_SIZE_BYTES", 709)
    monkeypatch.setattr(identity_bridge, "MODEL_ARTIFACT_SIZE_BYTES", 9001)
    monkeypatch.setattr(identity_bridge, "_MANIFEST_IDENTITY",
        "sha256:" + manifest_sha256)

    source = {
        "engine": "ollama",
        "configuration_digest": "c" * 64,
        "semantic_artifact_identity": "sha256:" + manifest_sha256,
        "model_content_sha256": manifest_sha256,
        "artifact_size_bytes": 709,
        "candidate_index": 0,
        "fallback": False,
        "posture": "development_only",
    }
    target = {
        "engine": "ollama",
        "semantic_artifact_identity": "sha256:" + manifest_sha256,
        "model_content_sha256": model_sha256,
        "artifact_size_bytes": 9001,
        "candidate_index": 0,
        "fallback": False,
        "posture": "development_only",
    }
    audit = {
        "schema_version": "sentientos.g4_ollama_model_identity_transition:v1",
        "authority": False,
        "inference_performed": False,
        "model_invoked": False,
        "model_loaded": False,
        "verified_manifest_to_layer_bridge": True,
        "source_manifest_sha256": manifest_sha256,
        "source_manifest_size_bytes": 709,
        "manifest_model_layer_digest": "sha256:" + model_sha256,
        "manifest_model_layer_size_bytes": 9001,
        "verified_model_blob_sha256": model_sha256,
        "verified_model_blob_size_bytes": 9001,
        "source_model_identity": source,
        "source_model_identity_digest": "sha256:" + digest_payload(source),
        "target_model_identity": target,
        "target_model_identity_digest": "sha256:" + digest_payload(target),
    }
    audit["transition_digest"] = "sha256:" + digest_payload(audit)
    raw = json.dumps(audit, sort_keys=True, separators=(",", ":")).encode()
    audit_sha256 = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(identity_bridge, "MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256",
        audit_sha256)
    path = tmp_path / "model-identity-bridge-audit.json"
    path.write_bytes(raw)
    return path, source, audit_sha256


def test_bridge_receipt_verifies_and_normalizes_only_the_pinned_transition(
        tmp_path, monkeypatch):
    path, source, audit_sha256 = _write_bridge_audit(tmp_path, monkeypatch)

    verified_digest = identity_bridge.verify_model_artifact_identity_bridge_audit(path)
    normalized = identity_bridge.normalize_source_model_identity(source,
        verified_bridge_audit_sha256=verified_digest)

    assert verified_digest == "sha256:" + audit_sha256
    assert normalized["source_manifest_sha256"] == "sha256:" + "a" * 64
    assert normalized["source_model_content_sha256"] == "sha256:" + "b" * 64
    assert normalized["source_model_identity_normalization"] == (
        identity_bridge.LEGACY_IDENTITY_NORMALIZATION)


def test_bridge_receipt_rejects_changed_file_bytes(tmp_path, monkeypatch):
    path, _, _ = _write_bridge_audit(tmp_path, monkeypatch)
    path.write_bytes(path.read_bytes() + b" ")

    with pytest.raises(ValueError, match="file hash is not pinned"):
        identity_bridge.verify_model_artifact_identity_bridge_audit(path)


def test_bridge_receipt_rejects_pinned_hash_with_unapproved_transition(
        tmp_path, monkeypatch):
    path, _, _ = _write_bridge_audit(tmp_path, monkeypatch)
    audit = json.loads(path.read_text(encoding="utf-8"))
    audit["verified_manifest_to_layer_bridge"] = False
    audit.pop("transition_digest")
    audit["transition_digest"] = "sha256:" + digest_payload(audit)
    raw = json.dumps(audit, sort_keys=True, separators=(",", ":")).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(identity_bridge, "MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256",
        hashlib.sha256(raw).hexdigest())

    with pytest.raises(ValueError, match="content is not the pinned transition"):
        identity_bridge.verify_model_artifact_identity_bridge_audit(path)


def test_source_normalization_requires_verified_bridge_digest(
        tmp_path, monkeypatch):
    _, source, _ = _write_bridge_audit(tmp_path, monkeypatch)

    with pytest.raises(ValueError, match="not the audited legacy Ollama identity"):
        identity_bridge.normalize_source_model_identity(source,
            verified_bridge_audit_sha256="sha256:" + "0" * 64)
