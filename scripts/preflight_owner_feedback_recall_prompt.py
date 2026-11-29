#!/usr/bin/env python3
"""CPU-only preview of the v5 owner-feedback recall conditions."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_strategy_inclusion_pair import (
    _LocalReceiptVerifier, _NoInferenceInvoker, _copy_without_symlinks,
    _source_kinds_from_history,
)
from scripts.run_rootless_ollama_embodied_cognition_cycle import (
    _owner_feedback_recall_protocol_digest,
    _owner_feedback_recall_protocol_document,
)
from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.resident_developmental_cognition import (
    ResidentDevelopmentalCognitionConfig, ResidentDevelopmentalCognitionOwner,
)
from sentientos.resident_developmental_writeback import (
    ResidentDevelopmentalWritebackController,
)
from sentientos.runtime_admission import (
    AdmissionLedger, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier,
)
from sentientos.world_state_board import WorldStateBoardBuilder


def read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("preflight_input_missing_or_unsafe")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("preflight_input_invalid")
    return value


def preflight(cycle_root: Path, record_id: str, receipt_id: str,
        tick_id: str) -> dict[str, Any]:
    if (cycle_root.is_symlink() or not cycle_root.is_dir()
            or re.fullmatch(r"devrec-[a-z0-9-]{8,64}", record_id) is None
            or re.fullmatch(r"devreceipt-[a-z0-9-]{8,64}", receipt_id) is None
            or not tick_id or len(tick_id) > 190):
        raise ValueError("preflight_identity_invalid")
    resident = cycle_root / "resident-cognition"
    record = read_json(resident / "history" / "records" / f"{record_id}.json")
    receipt = read_json(resident / "history" / "receipts" / f"{receipt_id}.json")
    if (record.get("record_id") != record_id or receipt.get("receipt_id") != receipt_id
            or receipt.get("record_id") != record_id
            or receipt.get("record_digest") != record.get("record_digest")):
        raise ValueError("feedback_record_receipt_binding_invalid")
    candidate = record.get("candidate")
    provenance = candidate.get("transformation_provenance") if isinstance(candidate, Mapping) else None
    feedback = provenance.get("feedback") if isinstance(provenance, Mapping) else None
    source = feedback.get("source_observation") if isinstance(feedback, Mapping) else None
    if (not isinstance(feedback, Mapping) or feedback.get("decision_qualified") is not False
            or feedback.get("authority") is not False or feedback.get("current_truth") is not False
            or not isinstance(source, Mapping)
            or re.fullmatch(r"lmrec-[a-z0-9-]{8,64}",
                str(source.get("inference_receipt_id", ""))) is None):
        raise ValueError("feedback_record_semantics_invalid")
    custody = cycle_root / "inference-custody"
    model_receipt = read_json(custody / "receipts" / f"{source['inference_receipt_id']}.json")
    request = model_receipt.get("request")
    generation = model_receipt.get("generation_config")
    if (not isinstance(request, dict) or model_receipt.get("receipt_digest") != source.get("inference_receipt_digest")
            or request.get("request_digest") != source.get("request_digest")
            or not isinstance(generation, Mapping)):
        raise ValueError("source_inference_receipt_binding_invalid")
    timeout, max_chars = generation.get("timeout_seconds"), generation.get("max_input_chars")
    if type(timeout) is not int or type(max_chars) is not int:
        raise ValueError("source_generation_bounds_missing")
    with tempfile.TemporaryDirectory(prefix="sentientos-feedback-preview-") as temp:
        copied = Path(temp) / "resident-cognition"
        _copy_without_symlinks(resident, copied)
        history, state = copied / "history", copied / "state"
        ledger = AdmissionLedger(state / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK: RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(history_root=history,
            admission_verifier=RuntimeAdmissionVerifier(definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        owner = ResidentDevelopmentalCognitionOwner(
            config=ResidentDevelopmentalCognitionConfig(history_root=history, state_root=state,
                allowed_source_kinds=_source_kinds_from_history(history), max_selected_facts=16,
                max_retrieved_records=4, comparison_enabled=True,
                max_inference_timeout_seconds=timeout, max_inference_input_chars=max_chars),
            writeback=writeback,
            admission_authority=RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger),
            invoker=_NoInferenceInvoker(request), current_sequence=ledger.current_sequence,
            invocation_receipt_verifier=_LocalReceiptVerifier(cycle_root))
        snapshot = WorldStateBoardBuilder(clock=lambda: datetime(2026, 11, 28,
            tzinfo=timezone.utc)).build((), manifest_id="owner-feedback-cpu-preview")
        preview = owner.preview_companion_history_intervention_conditions(snapshot=snapshot,
            tick_id=tick_id, question=_owner_feedback_recall_protocol_document()["intervention"]["question"],
            history_record_allowlist=(record_id,))
    if (preview.get("inference_performed") is not False
            or preview.get("protocol_record_ids") != [record_id]
            or preview.get("history_restoration_exact") is not True
            or preview.get("history_withheld_empty") is not True
            or preview.get("withheld_prompt_excludes_history_identifiers") is not True):
        raise ValueError("owner_feedback_preview_invariants_failed")
    return {"schema_version": "sentientos.owner_feedback_v5_prompt_preflight:v1",
        "status": "verified", "cycle_id": cycle_root.name,
        "record_id": record_id, "record_digest": record.get("record_digest"),
        "writeback_receipt_id": receipt_id, "writeback_receipt_digest": receipt.get("receipt_digest"),
        "feedback_decision_qualified": False, "feedback_authority": False,
        "feedback_current_truth": False, "protocol_digest": _owner_feedback_recall_protocol_digest(),
        "preview": preview, "model_loaded": False, "model_invoked": False,
        "learning_established": False, "authority": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycle-root", type=Path, required=True)
    parser.add_argument("--record-id", required=True)
    parser.add_argument("--receipt-id", required=True)
    parser.add_argument("--tick-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = preflight(args.cycle_root, args.record_id, args.receipt_id, args.tick_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    os.chmod(args.output, 0o600)
    print(json.dumps({"status": report["status"], "output": str(args.output),
        "preview_digest": report["preview"]["preview_digest"],
        "conditions": report["preview"]["conditions"], "model_loaded": False,
        "model_invoked": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

