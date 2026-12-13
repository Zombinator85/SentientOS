"""Pinned Ollama identity semantics for the ordinary-chat transfer study.

The source cohort predates the current Ollama identity schema: its legacy
``model_content_sha256`` field contains the manifest digest.  Current
identities separate the manifest (semantic artifact) digest from the model
layer digest.  This module permits only the audited, exact legacy transition.
Source configuration digests remain bound per source record; they are not
collapsed to one digest.  The target configuration is frozen in its owner
preflight and checked again by the execution runner.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model_authority import digest_payload


MODEL_MANIFEST_SHA256 = (
    "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989")
MODEL_CONTENT_SHA256 = (
    "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073")
MODEL_ARTIFACT_SIZE_BYTES = 9_001_753_536
LEGACY_MANIFEST_SIZE_BYTES = 709
MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256 = (
    "18463f2eca390718791668222cbe8542246d8fad82805c6e57195f35d4ad4beb")
LEGACY_IDENTITY_NORMALIZATION = (
    "sentientos.ollama_legacy_manifest_to_layer_identity:v1")
_MANIFEST_IDENTITY = "sha256:" + MODEL_MANIFEST_SHA256


def verify_model_artifact_identity_bridge_audit(audit_path: Path) -> str:
    """Verify the exact private transition receipt before normalizing a source.

    The receipt is a separately retained private input. Pinning its expected
    hash in this module is not a substitute for reading and checking that file.
    """
    if audit_path.is_symlink() or not audit_path.is_file():
        raise ValueError("model identity bridge audit must be a regular file")
    resolved = audit_path.resolve(strict=True)
    if audit_path.absolute() != resolved:
        raise ValueError("model identity bridge audit path traverses a symlink")
    raw = resolved.read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError("model identity bridge audit is too large")
    audit_sha256 = hashlib.sha256(raw).hexdigest()
    if audit_sha256 != MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256:
        raise ValueError("model identity bridge audit file hash is not pinned")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("model identity bridge audit has duplicate keys")
            result[key] = value
        return result

    audit = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda item: (_ for _ in ()).throw(
            ValueError("model identity bridge audit has invalid JSON constants")))
    if not isinstance(audit, Mapping):
        raise ValueError("model identity bridge audit must be an object")
    transition = audit.get("transition_digest")
    body = {key: value for key, value in audit.items()
        if key != "transition_digest"}
    if (audit.get("schema_version") != "sentientos.g4_ollama_model_identity_transition:v1"
            or transition != "sha256:" + digest_payload(body)
            or audit.get("authority") is not False
            or audit.get("inference_performed") is not False
            or audit.get("model_invoked") is not False
            or audit.get("model_loaded") is not False
            or audit.get("verified_manifest_to_layer_bridge") is not True
            or audit.get("source_manifest_sha256") != MODEL_MANIFEST_SHA256
            or audit.get("source_manifest_size_bytes") != LEGACY_MANIFEST_SIZE_BYTES
            or audit.get("manifest_model_layer_digest")
                != "sha256:" + MODEL_CONTENT_SHA256
            or audit.get("manifest_model_layer_size_bytes") != MODEL_ARTIFACT_SIZE_BYTES
            or audit.get("verified_model_blob_sha256") != MODEL_CONTENT_SHA256
            or audit.get("verified_model_blob_size_bytes") != MODEL_ARTIFACT_SIZE_BYTES):
        raise ValueError("model identity bridge audit content is not the pinned transition")
    source = audit.get("source_model_identity")
    target = audit.get("target_model_identity")
    if not isinstance(source, Mapping) or not isinstance(target, Mapping):
        raise ValueError("model identity bridge audit identities are absent")
    if (audit.get("source_model_identity_digest")
            != "sha256:" + digest_payload(dict(source))
            or audit.get("target_model_identity_digest")
                != "sha256:" + digest_payload(dict(target))
            or source.get("engine") != "ollama"
            or source.get("semantic_artifact_identity") != _MANIFEST_IDENTITY
            or source.get("model_content_sha256") != MODEL_MANIFEST_SHA256
            or source.get("artifact_size_bytes") != LEGACY_MANIFEST_SIZE_BYTES
            or source.get("candidate_index") != 0
            or source.get("fallback") is not False
            or source.get("posture") != "development_only"
            or target.get("engine") != "ollama"
            or target.get("semantic_artifact_identity") != _MANIFEST_IDENTITY
            or target.get("model_content_sha256") != MODEL_CONTENT_SHA256
            or target.get("artifact_size_bytes") != MODEL_ARTIFACT_SIZE_BYTES
            or target.get("candidate_index") != 0
            or target.get("fallback") is not False
            or target.get("posture") != "development_only"):
        raise ValueError("model identity bridge audit does not bind the pinned identities")
    return "sha256:" + audit_sha256


def validate_target_model_identity(identity: Mapping[str, Any]) -> None:
    """Require separately pinned manifest and model-layer identities."""
    if (not isinstance(identity, Mapping)
            or identity.get("engine") != "ollama"
            or identity.get("semantic_artifact_identity") != _MANIFEST_IDENTITY
            or identity.get("model_content_sha256") != MODEL_CONTENT_SHA256
            or identity.get("artifact_size_bytes") != MODEL_ARTIFACT_SIZE_BYTES
            or identity.get("candidate_index") != 0
            or identity.get("fallback") is not False
            or identity.get("posture") != "development_only"):
        raise ValueError("reviewed model identity does not match pinned Hermes artifact")


def normalize_source_model_identity(identity: Mapping[str, Any], *,
        verified_bridge_audit_sha256: str) -> dict[str, str]:
    """Normalize only the audited legacy source identity, retaining its evidence."""
    if (verified_bridge_audit_sha256
                != "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256
            or not isinstance(identity, Mapping)
            or identity.get("engine") != "ollama"
            or identity.get("semantic_artifact_identity") != _MANIFEST_IDENTITY
            or identity.get("model_content_sha256") != MODEL_MANIFEST_SHA256
            or identity.get("artifact_size_bytes") != LEGACY_MANIFEST_SIZE_BYTES
            or identity.get("candidate_index") != 0
            or identity.get("fallback") is not False
            or identity.get("posture") != "development_only"):
        raise ValueError("source model identity is not the audited legacy Ollama identity")
    configuration_digest = identity.get("configuration_digest")
    if (not isinstance(configuration_digest, str) or len(configuration_digest) != 64
            or any(char not in "0123456789abcdef" for char in configuration_digest)):
        raise ValueError("source model configuration digest is invalid")
    return {
        "source_manifest_sha256": _MANIFEST_IDENTITY,
        "source_semantic_artifact_identity": _MANIFEST_IDENTITY,
        "source_legacy_model_content_sha256": _MANIFEST_IDENTITY,
        "source_model_content_sha256": "sha256:" + MODEL_CONTENT_SHA256,
        "source_configuration_digest": configuration_digest,
        "source_legacy_artifact_size_bytes": LEGACY_MANIFEST_SIZE_BYTES,
        "source_model_artifact_size_bytes": MODEL_ARTIFACT_SIZE_BYTES,
        "source_model_identity_normalization": LEGACY_IDENTITY_NORMALIZATION,
        "model_artifact_identity_bridge_audit_sha256": (
            "sha256:" + MODEL_ARTIFACT_BRIDGE_AUDIT_SHA256),
    }
