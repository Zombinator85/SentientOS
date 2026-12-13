from __future__ import annotations

import json

import pytest

from sentientos.local_model import (
    ActiveModelIdentity,
    GenerationConfig,
    ModelCandidate,
    ModelConfig,
    candidate_artifact_identity,
    candidate_configuration_digest,
    candidate_configuration_payload,
    legacy_candidate_artifact_identity,
)
from work.ollama_identity_migration import build_migration, verify_migration


def _identities(manifest_path):
    candidate = ModelCandidate(manifest_path, "ollama", "test:model", {
        "model": "test:model", "seed": 42})
    config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=4096, generation=GenerationConfig())

    def active(values):
        return ActiveModelIdentity(engine="ollama",
            resolved_artifact_path=values[0],
            semantic_artifact_identity=values[1],
            model_content_sha256=values[2],
            artifact_size_bytes=values[3],
            sidecar_metadata_digest=values[4],
            configuration_digest=candidate_configuration_digest(
                candidate, config, "ollama"),
            candidate_index=0, posture="development_only",
            fallback=False).to_dict()

    return (candidate, config,
        active(legacy_candidate_artifact_identity(candidate, {})),
        active(candidate_artifact_identity(candidate, {}, "ollama")))


def test_legacy_to_layer_identity_migration_is_source_and_manifest_bound(
        tmp_path):
    layer_digest = "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "schemaVersion": 2,
        "layers": [{
            "mediaType": "application/vnd.ollama.image.model",
            "digest": "sha256:" + layer_digest,
            "size": 9001,
        }],
    }, separators=(",", ":")), encoding="utf-8")
    candidate, config, source, target = _identities(manifest)
    kwargs = {
        "source_identity": source,
        "target_identity": target,
        "manifest_path": manifest,
        "configuration_payload": candidate_configuration_payload(
            candidate, config, "ollama"),
        "source_receipt_id": "lmrec-0123456789abcdef01234567",
        "source_receipt_digest": "a" * 64,
    }

    migration = build_migration(**kwargs)
    verify_migration(migration=migration, **kwargs)

    assert migration["model_layer_sha256"] == "sha256:" + layer_digest
    assert migration["source_receipt_digest"] == "a" * 64


def test_identity_migration_rejects_changed_source_receipt_or_manifest(
        tmp_path):
    layer_digest = "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "schemaVersion": 2,
        "layers": [{
            "mediaType": "application/vnd.ollama.image.model",
            "digest": "sha256:" + layer_digest,
            "size": 9001,
        }],
    }, separators=(",", ":")), encoding="utf-8")
    candidate, config, source, target = _identities(manifest)
    kwargs = {
        "source_identity": source,
        "target_identity": target,
        "manifest_path": manifest,
        "configuration_payload": candidate_configuration_payload(
            candidate, config, "ollama"),
        "source_receipt_id": "lmrec-0123456789abcdef01234567",
        "source_receipt_digest": "a" * 64,
    }
    migration = build_migration(**kwargs)

    with pytest.raises(ValueError, match="migration_digest_mismatch"):
        verify_migration(migration=migration, **{
            **kwargs, "source_receipt_digest": "b" * 64})

    manifest.write_text(manifest.read_text(encoding="utf-8") + " ",
        encoding="utf-8")
    with pytest.raises(ValueError, match="identity_mismatch"):
        verify_migration(migration=migration, **kwargs)
