#!/usr/bin/env python3
"""Rebuild a v3 model-replacement context from externally supplied source rows."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    CONTEXT_BINDING_SCHEMA_V3,
    FrozenCausalContext,
    ModelReplacementArtifactStore,
    _current_fact_bindings,
    _current_projection_refs_match,
    _digest,
    _history_projection_refs_match,
)

MAX_INPUT_BYTES = 8 * 1024 * 1024


def _read_json(path: Path) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("context_reconstruction_input_unsafe")
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if json.dumps(value, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True).encode("utf-8") != raw:
        raise ValueError("context_reconstruction_input_noncanonical")
    return value


def reconstruct(*, context_root: Path, context_id: str, context_digest: str,
        current_projection_path: Path, history_projection_path: Path,
        instruction_path: Path) -> dict[str, Any]:
    store = ModelReplacementArtifactStore(context_root)
    manifest = store.load_verified_context(context_id, context_digest)
    if manifest.get("schema_version") != CONTEXT_BINDING_SCHEMA_V3:
        raise ValueError("context_reconstruction_requires_v3")
    current = _read_json(current_projection_path)
    history = _read_json(history_projection_path)
    if instruction_path.is_symlink() or not instruction_path.is_file():
        raise ValueError("context_reconstruction_instruction_unsafe")
    instruction_raw = instruction_path.read_bytes()
    if (len(instruction_raw) > MAX_INPUT_BYTES
            or not instruction_raw):
        raise ValueError("context_reconstruction_instruction_unsafe")
    instruction = instruction_raw.decode("utf-8")
    if (not isinstance(current, Mapping) or not isinstance(history, list)
            or any(not isinstance(row, Mapping) for row in history)):
        raise ValueError("context_reconstruction_source_shape_invalid")

    fact_ids = manifest.get("current_fact_ids")
    history_ids = manifest.get("history_record_ids")
    history_digests = manifest.get("history_record_digests")
    projection_payload_digest = _digest(dict(current))
    if (projection_payload_digest != manifest.get("projected_content_digest")
            or projection_payload_digest != manifest.get("current_projection_digest")
            or current.get("snapshot_id") != manifest.get("snapshot_id")
            or current.get("snapshot_digest") != manifest.get("snapshot_digest")
            or current.get("fact_ids") != fact_ids
            or not _current_projection_refs_match(fact_ids, current)
            or _current_fact_bindings(fact_ids, current) !=
                manifest.get("current_fact_bindings")
            or not _history_projection_refs_match(history_ids, history_digests, history)
            or _digest({"instruction": instruction}) !=
                manifest.get("instruction_template_digest")):
        raise ValueError("context_reconstruction_source_mismatch")

    context = FrozenCausalContext.create(
        snapshot_id=manifest["snapshot_id"],
        snapshot_digest=manifest["snapshot_digest"],
        current_projection_id=manifest["current_projection_id"],
        current_projection_digest=manifest["current_projection_digest"],
        current_fact_ids=tuple(fact_ids),
        projected_content_digest=manifest["projected_content_digest"],
        current_projection_payload=dict(current),
        history_record_ids=tuple(history_ids),
        history_record_digests=tuple(history_digests),
        history_record_set_digest=manifest["history_record_set_digest"],
        history_projection_payload=tuple(dict(row) for row in history),
        instruction_template=instruction,
        instruction_template_digest=manifest["instruction_template_digest"],
        inference_budget=dict(manifest["inference_budget"]),
        generation_posture=dict(manifest["generation_posture"]),
        repository_generation_identity=manifest.get("repository_generation_identity"),
        schema_version=manifest["schema_version"])
    context.verify()
    rebuilt = context.identity_manifest()
    if rebuilt != manifest:
        raise ValueError("context_reconstruction_manifest_mismatch")
    return {
        "schema_version": "sentientos.model_replacement_context_reconstruction:v1",
        "status": "verified",
        "context_id": context.context_id,
        "context_digest": context.context_digest,
        "context_manifest_digest": manifest["context_manifest_digest"],
        "current_projection_id": manifest["current_projection_id"],
        "current_projection_digest": manifest["current_projection_digest"],
        "projection_payload_digest": projection_payload_digest,
        "history_projection_payload_digest": _digest(history),
        "current_fact_binding_count": len(fact_ids),
        "history_record_count": len(history_ids),
        "instruction_template_digest": manifest["instruction_template_digest"],
        "reconstructed_manifest_matches": True,
        "source_authority_verified": False,
        "inference_performed": False,
        "model_loaded": False,
        "gpu_accessed": False,
        "learning_established": False,
        "authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context-root", required=True, type=Path)
    parser.add_argument("--context-id", required=True)
    parser.add_argument("--context-digest", required=True)
    parser.add_argument("--current-projection", required=True, type=Path,
        help="canonical semantic payload reconstructed from its source store")
    parser.add_argument("--history-projection", required=True, type=Path,
        help="canonical JSON array reconstructed from admitted history records")
    parser.add_argument("--instruction", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = reconstruct(context_root=args.context_root,
        context_id=args.context_id, context_digest=args.context_digest,
        current_projection_path=args.current_projection,
        history_projection_path=args.history_projection,
        instruction_path=args.instruction)
    args.output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        encoded = json.dumps(report, sort_keys=True, separators=(",", ":"),
            ensure_ascii=True).encode("utf-8") + b"\n"
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    mode = stat.S_IMODE(args.output.stat().st_mode)
    if mode != 0o600:
        raise ValueError("context_reconstruction_report_permissions_invalid")
    print(json.dumps({"status": report["status"],
        "report": str(args.output),
        "report_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "source_authority_verified": False,
        "inference_performed": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

