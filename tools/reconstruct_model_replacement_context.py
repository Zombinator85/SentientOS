#!/usr/bin/env python3
"""Rebuild a v3 model-replacement context from projection and history sources."""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, replace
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
from sentientos.resident_developmental_writeback import (
    DevelopmentalHistoryStore,
    ResidentDevelopmentalWritebackController,
    WritebackReceipt,
    _identity,
)
from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.runtime_admission import AdmissionLedger, RuntimeAdmissionVerifier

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


def _admission_ledger_digest(ledger: AdmissionLedger) -> str:
    admissions, revocations = ledger.load()
    return _digest({
        "schema_version": "sentientos.runtime_admission_snapshot:v1",
        "admissions": [asdict(item) for item in admissions],
        "revocations": [asdict(item) for item in revocations],
    })


def _history_rows_from_store(history_root: Path, record_ids: Any,
        record_digests: Any, *, admission_ledger_path: Path | None = None
        ) -> tuple[list[dict[str, Any]], int | None, str | None]:
    if (not isinstance(record_ids, list) or not isinstance(record_digests, list)
            or len(record_ids) != len(record_digests)
            or len(record_ids) > 64):
        raise ValueError("context_reconstruction_history_bindings_invalid")
    store = DevelopmentalHistoryStore(history_root)
    verified_admission_ids: set[str] | None = None
    verified_admission_count: int | None = None
    verified_admission_digest: str | None = None
    if admission_ledger_path is not None:
        if admission_ledger_path.is_symlink() or not admission_ledger_path.is_file():
            raise ValueError("context_reconstruction_admission_ledger_unsafe")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        admission_ledger = AdmissionLedger(admission_ledger_path)
        verifier = RuntimeAdmissionVerifier(definitions=definitions,
            ledger=admission_ledger)
        admission_digest_before = _admission_ledger_digest(admission_ledger)
        # inspect_completed_records is read-only and verifies the complete
        # store's record, receipt, candidate, and admission lineage.
        controller = ResidentDevelopmentalWritebackController(
            history_root=history_root, admission_verifier=verifier,
            current_sequence=admission_ledger.current_sequence)
        admitted_pairs = controller.inspect_completed_records()
        admission_digest_after = _admission_ledger_digest(admission_ledger)
        if admission_digest_after != admission_digest_before:
            raise ValueError("context_reconstruction_admission_ledger_changed")
        verified_admission_ids = {record.record_id for record, _receipt in admitted_pairs}
        verified_admission_count = len(verified_admission_ids)
        verified_admission_digest = admission_digest_after
    rows: list[dict[str, Any]] = []
    for record_id, record_digest in zip(record_ids, record_digests):
        record = store.get(record_id)
        if not isinstance(record.candidate, Mapping):
            raise ValueError("context_reconstruction_history_candidate_invalid")
        if record.record_digest != record_digest:
            raise ValueError("context_reconstruction_history_record_mismatch")
        if (verified_admission_ids is not None
                and record.record_id not in verified_admission_ids):
            raise ValueError("context_reconstruction_history_admission_missing")
        candidate_id = record.candidate.get("candidate_id")
        candidate_digest = record.candidate.get("candidate_digest")
        if (not isinstance(candidate_id, str) or not isinstance(candidate_digest, str)):
            raise ValueError("context_reconstruction_history_candidate_identity_invalid")
        receipt_payload = WritebackReceipt("", "", record.record_id,
            record.record_digest, candidate_id, candidate_digest,
            record.admission_id, record.admission_binding_digest,
            record.principal, record.operation_id, True)
        receipt_id, receipt_digest = _identity(
            "devreceipt", receipt_payload.semantic_payload())
        expected_receipt = replace(receipt_payload,
            receipt_id=receipt_id, receipt_digest=receipt_digest)
        if store.get_receipt(receipt_id) != expected_receipt:
            raise ValueError("context_reconstruction_history_receipt_mismatch")
        rows.append(asdict(record))
    return rows, verified_admission_count, verified_admission_digest


def reconstruct(*, context_root: Path, context_id: str, context_digest: str,
        current_projection_path: Path, history_projection_path: Path | None,
        history_root: Path | None, instruction_path: Path,
        admission_ledger_path: Path | None = None) -> dict[str, Any]:
    store = ModelReplacementArtifactStore(context_root)
    manifest = store.load_verified_context(context_id, context_digest)
    if manifest.get("schema_version") != CONTEXT_BINDING_SCHEMA_V3:
        raise ValueError("context_reconstruction_requires_v3")
    if (history_projection_path is None) == (history_root is None):
        raise ValueError("context_reconstruction_history_source_invalid")
    if admission_ledger_path is not None and history_root is None:
        raise ValueError("context_reconstruction_admission_source_invalid")
    current = _read_json(current_projection_path)
    history_ids = manifest.get("history_record_ids")
    history_digests = manifest.get("history_record_digests")
    history_store_verified = history_root is not None
    history_admission_record_count: int | None = None
    history_admission_ledger_digest: str | None = None
    if history_root is not None:
        (history, history_admission_record_count,
            history_admission_ledger_digest) = _history_rows_from_store(
            history_root, history_ids, history_digests,
            admission_ledger_path=admission_ledger_path)
    else:
        assert history_projection_path is not None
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
        "schema_version": "sentientos.model_replacement_context_reconstruction:v2",
        "status": "verified",
        "context_id": context.context_id,
        "context_digest": context.context_digest,
        "context_manifest_digest": manifest["context_manifest_digest"],
        "current_projection_id": manifest["current_projection_id"],
        "current_projection_digest": manifest["current_projection_digest"],
        "projection_payload_digest": projection_payload_digest,
        "history_projection_payload_digest": _digest(history),
        "history_source_mode": ("durable_history_store" if history_store_verified
            else "caller_supplied_payload"),
        "history_record_receipts_verified": history_store_verified,
        "history_admission_lineage_verified": history_admission_ledger_digest is not None,
        "history_admission_lineage_scope": (
            "complete_history_store_inventory" if admission_ledger_path is not None
            else "not_verified"),
        "history_admission_record_count": history_admission_record_count,
        "history_admission_ledger_digest": history_admission_ledger_digest,
        "current_projection_source_verified": False,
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
    history_source = parser.add_mutually_exclusive_group(required=True)
    history_source.add_argument("--history-projection", type=Path,
        help="canonical JSON array supplied by the caller")
    history_source.add_argument("--history-root", type=Path,
        help="durable developmental-history store; verifies selected record/receipt pairs")
    parser.add_argument("--admission-ledger", type=Path,
        help="optional runtime admission ledger; with --history-root, verifies the full store's admission lineage")
    parser.add_argument("--instruction", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    report = reconstruct(context_root=args.context_root,
        context_id=args.context_id, context_digest=args.context_digest,
        current_projection_path=args.current_projection,
        history_projection_path=args.history_projection,
        history_root=args.history_root,
        instruction_path=args.instruction,
        admission_ledger_path=args.admission_ledger)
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

