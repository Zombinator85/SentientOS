"""Source-bound migration between frozen and current Ollama identities.

The old identity hashed the manifest file; the current identity hashes the
model layer declared by that manifest. The bridge binds both manifest copies,
the runtime target path, the source receipt, and the model configuration.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model import (
    ActiveModelIdentity, candidate_configuration_digest_from_payload)
from sentientos.local_model_authority import digest_payload


SCHEMA = "sentientos.ollama_identity_migration:v2"
RUNTIME_CONFIGURATION_MIGRATION_SCHEMA = (
    "sentientos.ollama_identity_migration:v3")


def _read_manifest(path: Path) -> tuple[bytes, dict[str, Any]]:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as handle:
        before = os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > 1_000_000:
            raise ValueError("ollama_identity_migration_manifest_invalid")
        raw = handle.read(1_000_001)
        after = os.fstat(handle.fileno())
    if (len(raw) != before.st_size or before.st_size != after.st_size
            or before.st_mtime_ns != after.st_mtime_ns
            or before.st_ctime_ns != after.st_ctime_ns
            or before.st_ino != after.st_ino or before.st_dev != after.st_dev):
        raise ValueError("ollama_identity_migration_manifest_changed")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(
                    "ollama_identity_migration_duplicate_manifest_key")
            result[key] = value
        return result

    try:
        manifest = json.loads(raw.decode("utf-8", "strict"),
            object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("ollama_identity_migration_manifest_invalid") from exc
    if not isinstance(manifest, dict) or manifest.get("schemaVersion") != 2:
        raise ValueError("ollama_identity_migration_manifest_invalid")
    return raw, manifest


def build_migration(*, source_identity: Mapping[str, Any],
        target_identity: Mapping[str, Any], manifest_path: Path,
        configuration_payload: Mapping[str, Any], source_receipt_id: str,
        source_receipt_digest: str,
        source_manifest_path: Path | None = None,
        target_configuration_payload: Mapping[str, Any] | None = None,
        schema_version: str = SCHEMA) -> dict[str, Any]:
    """Build a non-authoritative bridge after verifying both manifest copies."""
    source = ActiveModelIdentity(**dict(source_identity)).to_dict()
    target = ActiveModelIdentity(**dict(target_identity)).to_dict()
    if (not isinstance(source_receipt_id, str)
            or not source_receipt_id.startswith("lmrec-")
            or not isinstance(source_receipt_digest, str)
            or len(source_receipt_digest) != 64
            or any(char not in "0123456789abcdef"
                for char in source_receipt_digest)):
        raise ValueError("ollama_identity_migration_source_receipt_invalid")
    source_path = (source_manifest_path or Path(
        str(source.get("resolved_artifact_path", "")))).resolve(strict=True)
    target_path = manifest_path.resolve(strict=True)
    if (str(source_path) != source.get("resolved_artifact_path")
            or str(target_path) != target.get("resolved_artifact_path")):
        raise ValueError("ollama_identity_migration_manifest_path_mismatch")
    source_raw, _source_manifest = _read_manifest(source_path)
    target_raw, manifest = _read_manifest(manifest_path)
    source_digest = hashlib.sha256(source_raw).hexdigest()
    target_digest = hashlib.sha256(target_raw).hexdigest()
    if source_raw != target_raw:
        raise ValueError("ollama_identity_migration_manifest_bytes_mismatch")
    layers = manifest.get("layers")
    model_layers = [layer for layer in layers or () if isinstance(layer, dict)
        and layer.get("mediaType") == "application/vnd.ollama.image.model"]
    if len(model_layers) != 1:
        raise ValueError("ollama_identity_migration_model_layer_invalid")
    layer = model_layers[0]
    if (not isinstance(layer.get("digest"), str)
            or len(layer["digest"]) != 71
            or not layer["digest"].startswith("sha256:")
            or any(character not in "0123456789abcdef"
                for character in layer["digest"][7:])
            or type(layer.get("size")) is not int or layer["size"] <= 0):
        raise ValueError("ollama_identity_migration_model_layer_invalid")
    if schema_version == SCHEMA:
        if source["configuration_digest"] != target["configuration_digest"]:
            raise ValueError("ollama_identity_migration_identity_mismatch")
        configuration_fields = {
            "configuration_digest": source["configuration_digest"],
            "configuration_payload_digest": "sha256:" + digest_payload(
                dict(configuration_payload)),
        }
    elif schema_version == RUNTIME_CONFIGURATION_MIGRATION_SCHEMA:
        if (not isinstance(target_configuration_payload, Mapping)
                or candidate_configuration_digest_from_payload(
                    configuration_payload) != source["configuration_digest"]
                or candidate_configuration_digest_from_payload(
                    target_configuration_payload) != target["configuration_digest"]):
            raise ValueError(
                "ollama_identity_migration_configuration_binding_mismatch")
        configuration_fields = {
            "source_configuration_digest": source["configuration_digest"],
            "target_configuration_digest": target["configuration_digest"],
            "source_configuration_payload_digest": "sha256:" +
                digest_payload(dict(configuration_payload)),
            "target_configuration_payload_digest": "sha256:" +
                digest_payload(dict(target_configuration_payload)),
        }
    else:
        raise ValueError("ollama_identity_migration_schema_unsupported")
    if (source["engine"] != "ollama" or target["engine"] != "ollama"
            or source["semantic_artifact_identity"] != "sha256:" + source_digest
            or source["model_content_sha256"] != source_digest
            or source["artifact_size_bytes"] != len(source_raw)
            or target["semantic_artifact_identity"] != "sha256:" + target_digest
            or target["model_content_sha256"] !=
                layer["digest"].removeprefix("sha256:")
            or target["artifact_size_bytes"] != layer["size"]):
        raise ValueError("ollama_identity_migration_identity_mismatch")
    semantic = {
        "schema_version": schema_version,
        "source_receipt_id": source_receipt_id,
        "source_receipt_digest": source_receipt_digest,
        "source_identity_digest": "sha256:" + digest_payload(source),
        "target_identity_digest": "sha256:" + digest_payload(target),
        "source_manifest_sha256": source_digest,
        "source_manifest_size_bytes": len(source_raw),
        "target_manifest_sha256": target_digest,
        "target_manifest_size_bytes": len(target_raw),
        "target_resolved_artifact_path": str(target_path),
        "model_layer_sha256": layer["digest"],
        "model_layer_size_bytes": layer["size"],
        **configuration_fields,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "migration_digest": "sha256:" + digest_payload(semantic)}


def verify_migration(*, migration: Mapping[str, Any],
        source_identity: Mapping[str, Any], target_identity: Mapping[str, Any],
        manifest_path: Path, configuration_payload: Mapping[str, Any],
        source_receipt_id: str, source_receipt_digest: str,
        source_manifest_path: Path | None = None,
        target_configuration_payload: Mapping[str, Any] | None = None) -> None:
    schema_version = migration.get("schema_version")
    expected = build_migration(source_identity=source_identity,
        target_identity=target_identity, manifest_path=manifest_path,
        configuration_payload=configuration_payload,
        source_receipt_id=source_receipt_id,
        source_receipt_digest=source_receipt_digest,
        source_manifest_path=source_manifest_path,
        target_configuration_payload=target_configuration_payload,
        schema_version=(schema_version if isinstance(schema_version, str)
            else SCHEMA))
    if dict(migration) != expected:
        raise ValueError("ollama_identity_migration_digest_mismatch")
