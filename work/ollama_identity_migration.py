"""Source-bound migration between frozen and current Ollama identities.

The old identity hashed the manifest file; the current identity hashes the
model layer declared by that manifest.  This module records both identities
and the immutable artifact/configuration facts that connect them.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model import ActiveModelIdentity
from sentientos.local_model_authority import digest_payload


SCHEMA = "sentientos.ollama_identity_migration:v1"


def build_migration(*, source_identity: Mapping[str, Any],
        target_identity: Mapping[str, Any], manifest_path: Path,
        configuration_payload: Mapping[str, Any], source_receipt_id: str,
        source_receipt_digest: str) -> dict[str, Any]:
    """Build a non-authoritative bridge after validating manifest/layer facts."""
    source = ActiveModelIdentity(**dict(source_identity)).to_dict()
    target = ActiveModelIdentity(**dict(target_identity)).to_dict()
    if (not isinstance(source_receipt_id, str)
            or not source_receipt_id.startswith("lmrec-")
            or not isinstance(source_receipt_digest, str)
            or len(source_receipt_digest) != 64
            or any(char not in "0123456789abcdef"
                for char in source_receipt_digest)):
        raise ValueError("ollama_identity_migration_source_receipt_invalid")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = os.open(manifest_path, flags)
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
                raise ValueError("ollama_identity_migration_duplicate_manifest_key")
            result[key] = value
        return result

    manifest_digest = hashlib.sha256(raw).hexdigest()
    try:
        manifest = json.loads(raw.decode("utf-8", "strict"),
            object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("ollama_identity_migration_manifest_invalid") from exc
    layers = (manifest.get("layers") if isinstance(manifest, dict)
        and manifest.get("schemaVersion") == 2 else None)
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
            or type(layer.get("size")) is not int
            or layer["size"] <= 0):
        raise ValueError("ollama_identity_migration_model_layer_invalid")
    if (source["engine"] != "ollama" or target["engine"] != "ollama"
            or source["semantic_artifact_identity"] != "sha256:" + manifest_digest
            or source["model_content_sha256"] != manifest_digest
            or source["artifact_size_bytes"] != len(raw)
            or target["model_content_sha256"] != layer.get("digest", "").removeprefix("sha256:")
            or target["artifact_size_bytes"] != layer.get("size")
            or source["configuration_digest"] != target["configuration_digest"]):
        raise ValueError("ollama_identity_migration_identity_mismatch")
    semantic = {
        "schema_version": SCHEMA,
        "source_receipt_id": source_receipt_id,
        "source_receipt_digest": source_receipt_digest,
        "source_identity_digest": "sha256:" + digest_payload(source),
        "target_identity_digest": "sha256:" + digest_payload(target),
        "manifest_sha256": manifest_digest,
        "manifest_size_bytes": len(raw),
        "model_layer_sha256": layer["digest"],
        "model_layer_size_bytes": layer["size"],
        "configuration_digest": source["configuration_digest"],
        "configuration_payload_digest": "sha256:" + digest_payload(
            dict(configuration_payload)),
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "migration_digest": "sha256:" + digest_payload(semantic)}


def verify_migration(*, migration: Mapping[str, Any],
        source_identity: Mapping[str, Any], target_identity: Mapping[str, Any],
        manifest_path: Path, configuration_payload: Mapping[str, Any],
        source_receipt_id: str, source_receipt_digest: str) -> None:
    expected = build_migration(source_identity=source_identity,
        target_identity=target_identity, manifest_path=manifest_path,
        configuration_payload=configuration_payload,
        source_receipt_id=source_receipt_id,
        source_receipt_digest=source_receipt_digest)
    if dict(migration) != expected:
        raise ValueError("ollama_identity_migration_digest_mismatch")
