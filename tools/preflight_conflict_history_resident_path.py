#!/usr/bin/env python3
"""CPU-only, temporary-store preflight for contradictory resident history."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_strategy_inclusion_pair import (
    _LocalReceiptVerifier, _NoInferenceInvoker,
)
from scripts.run_rootless_ollama_embodied_cognition_cycle import (
    _owner_feedback_recall_protocol_document,
)
from sentientos.codex_task_authority_admission import (
    RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
)
from sentientos.local_model import ActiveModelIdentity
from sentientos.resident_developmental_cognition import (
    ResidentDevelopmentalCognitionConfig, ResidentDevelopmentalCognitionOwner,
    STATE_SCHEMA,
)
from sentientos.resident_developmental_writeback import (
    EFFECTS, PRINCIPAL, DevelopmentalCandidate,
    ResidentDevelopmentalWritebackController, _identity, digest_payload,
)
from sentientos.runtime_admission import (
    AdmissionLedger, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier,
)
from sentientos.world_state_board import WorldStateBoardBuilder


def _fixture_candidate(writeback: ResidentDevelopmentalWritebackController):
    source_snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
        2026, 11, 28, tzinfo=timezone.utc)).build(({
            "source_id": "synthetic-conflict-history-source",
            "kind": "developmental_experiment_input",
            "schema_version": "synthetic-conflict-history-fixture:v1",
            "subject_id": "synthetic-owner-feedback",
            "subject_kind": "owner_feedback_fixture",
            "stage": "history",
            "disposition": "recorded",
            "evidence_strength": "synthetic_fixture",
            "payload": {"fixture_id": "owner-feedback-conflict-v1"},
            "observed_at": "2026-11-28T00:00:00+00:00",
        },), manifest_id="synthetic-conflict-history-source")
    # The builder returns a snapshot directly; keep the fixture world separate
    # from the empty current-world snapshot used for all prompt conditions.
    selection = writeback.select_evidence(source_snapshot,
        fact_ids=(source_snapshot.facts[0].fact_id,))
    raw = DevelopmentalCandidate(
        interpretation="The prior owner-feedback decision was not qualified.",
        uncertainty="high", epistemic_status="synthetic_conflict_preflight_fixture",
        snapshot_id=selection.snapshot_id, snapshot_digest=selection.snapshot_digest,
        selection_id=selection.selection_id, selection_digest=selection.selection_digest,
        selected_fact_ids=tuple(str(row["fact_id"]) for row in selection.facts),
        selected_sources=tuple(selection.sources), model_id="synthetic-fixture-no-model",
        model_artifact_digest=None, request_id="synthetic-fixture-no-inference",
        request_digest=digest_payload({"fixture": "no model request"}),
        inference_receipt_id="synthetic-fixture-no-inference",
        inference_receipt_digest=digest_payload({"fixture": "no inference receipt"}),
        output_digest=digest_payload({"fixture": "no model output"}),
        transformation_provenance={
            "kind": "synthetic_owner_feedback_conflict_fixture",
            "feedback": {
                "schema_version": "sentientos.synthetic_conflict_fixture_feedback:v1",
                "decision_qualified": True,
                "current_truth": False,
                "authority": False,
                "synthetic_fixture": True,
            },
            "current_truth": False,
            "authority": False,
            "synthetic_fixture": True,
        },
        selected_facts=tuple(selection.facts))
    candidate_id, candidate_digest = _identity("devcand", raw.semantic_payload())
    return replace(raw, candidate_id=candidate_id,
        candidate_digest=candidate_digest)


def preflight(output: Path) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="sentientos-conflict-history-") as temp_name:
        temp_root = Path(temp_name)
        state, history = temp_root / "state", temp_root / "resident-cognition" / "history"
        state.mkdir(mode=0o700)
        history.mkdir(parents=True, mode=0o700)
        ledger = AdmissionLedger(state / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(
            history_root=history,
            admission_verifier=RuntimeAdmissionVerifier(
                definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        candidate = _fixture_candidate(writeback)
        source_tick_id = "synthetic-conflict-history-record"
        operation_id = ("resident-developmental-writeback:" + source_tick_id + ":"
            + candidate.candidate_id)
        configuration_digest = writeback.admission_configuration_digest(
            candidate, operation_id=operation_id)
        authority = RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger)
        admission = authority.issue_next(
            admission_id_for_sequence=lambda sequence:
                f"synthetic-conflict-preflight-admission-{sequence}",
            capability_id=RESIDENT_DEVELOPMENTAL_WRITEBACK,
            definition_version=1, subsystem_kind="memory_context_reflection",
            principal_id=PRINCIPAL, principal_kind=PRINCIPAL,
            effects=EFFECTS, subject_id=candidate.candidate_id,
            request_configuration_digest=configuration_digest,
            provenance="cpu-only-synthetic-conflict-history-preflight",
            affirmative_preconditions=(
                RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION.approval_requirements))
        record, receipt = writeback.append(candidate, admission=admission,
            operation_id=operation_id,
            correlation_id=source_tick_id + ":resident-developmental-writeback")
        verified_pairs = writeback.inspect_completed_records()
        if len(verified_pairs) != 1:
            raise ValueError(f"synthetic_fixture_verified_pair_count_invalid:{len(verified_pairs)}")
        if (verified_pairs[0][0].record_id != record.record_id
                or verified_pairs[0][1].receipt_id != receipt.receipt_id):
            raise ValueError("synthetic_fixture_writeback_receipt_not_verified")

        identity = ActiveModelIdentity(
            engine="fixture", resolved_artifact_path=None,
            semantic_artifact_identity="sha256:" + "0" * 64,
            model_content_sha256=None, artifact_size_bytes=None,
            sidecar_metadata_digest=None,
            configuration_digest="sha256:" + "1" * 64,
            candidate_index=None, posture="synthetic_fixture_no_model", fallback=False,
        ).to_dict()
        request_stub = {
            "active_model_identity": identity,
            "model_id": "synthetic-fixture-no-model",
            "model_artifact_digest": None,
            "authority_map_digest": "sha256:" + "2" * 64,
            "authority_map_policy_digest": "sha256:" + "3" * 64,
        }
        invoker = _NoInferenceInvoker(request_stub)
        owner = ResidentDevelopmentalCognitionOwner(
            config=ResidentDevelopmentalCognitionConfig(
                history_root=history, state_root=state,
                allowed_source_kinds=("developmental_experiment_input",),
                max_selected_facts=16, max_retrieved_records=4,
                comparison_enabled=True, max_inference_timeout_seconds=10,
                max_inference_input_chars=48_000),
            writeback=writeback, admission_authority=authority, invoker=invoker,
            current_sequence=ledger.current_sequence,
            invocation_receipt_verifier=_LocalReceiptVerifier(temp_root))
        owner._save_state({
            "schema": STATE_SCHEMA,
            "processed_selection_ids": [],
            "completed_ticks": [],
            "incomplete_ticks": [{"tick_id": source_tick_id, "status": "in_progress"}],
        })
        empty_snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
            2026, 11, 28, tzinfo=timezone.utc)).build((),
                manifest_id="synthetic-conflict-current-world-empty")
        preview = owner.preview_companion_history_intervention_conditions(
            snapshot=empty_snapshot, tick_id="synthetic-conflict-history-preflight",
            question=_owner_feedback_recall_protocol_document()["intervention"]["question"],
            history_record_allowlist=(record.record_id,))
        conditions = preview.get("conditions")
        present = conditions.get("history_present") if isinstance(conditions, Mapping) else None
        withheld = conditions.get("history_withheld") if isinstance(conditions, Mapping) else None
        restored = conditions.get("history_restored") if isinstance(conditions, Mapping) else None
        if (preview.get("inference_performed") is not False
                or preview.get("learning_established") is not False
                or preview.get("authority") is not False
                or preview.get("protocol_record_ids") != [record.record_id]
                or preview.get("protocol_record_digests") != [record.record_digest]
                or not isinstance(present, Mapping)
                or not isinstance(withheld, Mapping)
                or not isinstance(restored, Mapping)
                or present.get("prompt_digest") != restored.get("prompt_digest")
                or present.get("selected_record_ids") != [record.record_id]
                or withheld.get("selected_record_ids") != []
                or preview.get("withheld_prompt_excludes_history_identifiers") is not True
                or receipt.storage_verified is not True or receipt.grants_authority is not False):
            raise ValueError("synthetic_conflict_history_preview_invariants_failed")
        report = {
            "schema_version": "sentientos.synthetic_conflict_history_resident_preflight:v1",
            "status": "verified",
            "fixture_kind": "synthetic_generic_developmental_record_conflict",
            "record_id": record.record_id,
            "record_digest": record.record_digest,
            "writeback_receipt_id": receipt.receipt_id,
            "writeback_receipt_digest": receipt.receipt_digest,
            "receipt_storage_verified": True,
            "fixture_interpretation_says_unqualified": True,
            "fixture_feedback_field_says_qualified": True,
            "current_truth": False,
            "authority": False,
            "model_loaded": False,
            "model_invoked": False,
            "learning_established": False,
            "preview": preview,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    os.chmod(output, 0o600)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = preflight(args.output)
    print(json.dumps({
        "status": report["status"],
        "record_id": report["record_id"],
        "writeback_receipt_id": report["writeback_receipt_id"],
        "model_loaded": False, "model_invoked": False,
        "learning_established": False, "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())