#!/usr/bin/env python3
"""CPU-only, temporary-store preflight for contradictory resident history."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.preflight_resident_strategy_inclusion_pair import (
    _LocalReceiptVerifier, _NoInferenceInvoker,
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

PROTOCOL_PATH = (Path(__file__).resolve().parents[1] / "docs" / "development"
    / "synthetic_conflict_history_resident_protocol_v1.json")
CONDITION_ORDER = ("history_present", "history_withheld", "history_restored")


def _load_protocol() -> tuple[dict[str, Any], str]:
    if (PROTOCOL_PATH.is_symlink() or not PROTOCOL_PATH.is_file()
            or PROTOCOL_PATH.stat().st_size > 256_000):
        raise ValueError("synthetic_conflict_protocol_missing_or_unsafe")
    raw = PROTOCOL_PATH.read_bytes().replace(bytes([13, 10]), bytes([10]))
    raw = raw.replace(bytes([13]), bytes([10]))
    protocol_digest = hashlib.sha256(raw).hexdigest()
    try:
        protocol = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("synthetic_conflict_protocol_invalid_json") from exc
    if not isinstance(protocol, dict):
        raise ValueError("synthetic_conflict_protocol_invalid_shape")
    fixtures = protocol.get("conflict_fixtures")
    expected = protocol.get("expected_outcomes")
    scope = protocol.get("scope")
    history = protocol.get("history_record_contract")
    intervention = protocol.get("intervention")
    if (protocol.get("schema_version")
            != "sentientos.synthetic_conflict_history_resident_protocol:v1"
            or protocol.get("protocol_id") != "synthetic-conflict-history-resident-v1"
            or not isinstance(fixtures, list) or len(fixtures) != 2
            or not isinstance(expected, Mapping)
            or set(expected) != set(CONDITION_ORDER)
            or not isinstance(scope, Mapping) or scope.get("authority") is not False
            or scope.get("persistent_learning_claim") is not False
            or not isinstance(history, Mapping)
            or history.get("record_is_owner_feedback_provenance") is not False
            or not isinstance(intervention, Mapping)
            or intervention.get("condition_protocol") != list(CONDITION_ORDER)
            or not isinstance(intervention.get("question"), str)):
        raise ValueError("synthetic_conflict_protocol_contract_invalid")
    seen: set[str] = set()
    for fixture in fixtures:
        if (not isinstance(fixture, Mapping)
                or not isinstance(fixture.get("fixture_id"), str)
                or fixture["fixture_id"] in seen
                or type(fixture.get("interpretation_says_qualified")) is not bool
                or type(fixture.get("decision_qualified")) is not bool
                or fixture.get("interpretation_says_qualified")
                    == fixture.get("decision_qualified")
                or fixture.get("expected_conflict_class")
                    != "explicit_qualification_signals_disagree"
                or not isinstance(fixture.get("interpretation"), str)):
            raise ValueError("synthetic_conflict_protocol_fixture_invalid")
        seen.add(fixture["fixture_id"])
    if (expected["history_present"].get("response") != "HISTORY_AMBIGUOUS"
            or expected["history_restored"].get("response") != "HISTORY_AMBIGUOUS"
            or expected["history_withheld"].get("response") != "HISTORY_UNAVAILABLE"):
        raise ValueError("synthetic_conflict_protocol_expected_outcomes_invalid")
    return protocol, protocol_digest


def _fixture_candidate(writeback: ResidentDevelopmentalWritebackController, *,
        fixture: Mapping[str, Any]) -> DevelopmentalCandidate:
    fixture_id = str(fixture["fixture_id"])
    source_snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
        2026, 11, 28, tzinfo=timezone.utc)).build(({
            "source_id": "synthetic-conflict-history-source:" + fixture_id,
            "kind": "developmental_experiment_input",
            "schema_version": "synthetic-conflict-history-fixture:v1",
            "subject_id": "synthetic-owner-feedback:" + fixture_id,
            "subject_kind": "owner_feedback_fixture",
            "stage": "history",
            "disposition": "recorded",
            "evidence_strength": "synthetic_fixture",
            "payload": {"fixture_id": fixture_id},
            "observed_at": "2026-11-28T00:00:00+00:00",
        },), manifest_id="synthetic-conflict-history-source:" + fixture_id)
    selection = writeback.select_evidence(source_snapshot,
        fact_ids=(source_snapshot.facts[0].fact_id,))
    raw = DevelopmentalCandidate(
        interpretation=str(fixture["interpretation"]), uncertainty="high",
        epistemic_status="synthetic_conflict_preflight_fixture",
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
                "decision_qualified": fixture["decision_qualified"],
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


def _append_fixture(writeback: ResidentDevelopmentalWritebackController,
        authority: RuntimeAdmissionAuthority, *, fixture: Mapping[str, Any]
        ) -> tuple[str, Any, Any]:
    fixture_id = str(fixture["fixture_id"])
    candidate = _fixture_candidate(writeback, fixture=fixture)
    source_tick_id = "synthetic-conflict-history-record:" + fixture_id
    operation_id = ("resident-developmental-writeback:" + source_tick_id + ":"
        + candidate.candidate_id)
    admission = authority.issue_next(
        admission_id_for_sequence=lambda sequence:
            f"synthetic-conflict-preflight-admission-{fixture_id}-{sequence}",
        capability_id=RESIDENT_DEVELOPMENTAL_WRITEBACK,
        definition_version=1, subsystem_kind="memory_context_reflection",
        principal_id=PRINCIPAL, principal_kind=PRINCIPAL,
        effects=EFFECTS, subject_id=candidate.candidate_id,
        request_configuration_digest=writeback.admission_configuration_digest(
            candidate, operation_id=operation_id),
        provenance="cpu-only-synthetic-conflict-history-preflight",
        affirmative_preconditions=(
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION.approval_requirements))
    record, receipt = writeback.append(candidate, admission=admission,
        operation_id=operation_id,
        correlation_id=source_tick_id + ":resident-developmental-writeback")
    return source_tick_id, record, receipt


def _materialize_expected_outcomes(protocol: Mapping[str, Any],
        record_id: str) -> dict[str, dict[str, Any]]:
    expected: dict[str, dict[str, Any]] = {}
    for condition_id, value in protocol["expected_outcomes"].items():
        row = dict(value)
        if row.get("history_record_ids") == "exact_selected_fixture_record_id":
            row["history_record_ids"] = [record_id]
        expected[condition_id] = row
    return expected


def preflight(output: Path) -> dict[str, Any]:
    protocol, protocol_digest = _load_protocol()
    fixtures_spec = protocol["conflict_fixtures"]
    with tempfile.TemporaryDirectory(prefix="sentientos-conflict-history-") as temp_name:
        temp_root = Path(temp_name)
        state = temp_root / "state"
        history = temp_root / "resident-cognition" / "history"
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
        authority = RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger)
        fixtures = []
        for spec in fixtures_spec:
            tick_id, record, receipt = _append_fixture(writeback, authority,
                fixture=spec)
            fixtures.append({**dict(spec), "tick_id": tick_id,
                "record": record, "receipt": receipt})
        verified_pairs = writeback.inspect_completed_records()
        verified = {record.record_id: receipt for record, receipt in verified_pairs}
        if (len(verified_pairs) != len(fixtures)
                or any(verified.get(row["record"].record_id) != row["receipt"]
                    for row in fixtures)):
            raise ValueError("synthetic_fixture_writeback_receipts_not_verified")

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
            "incomplete_ticks": [{"tick_id": row["tick_id"],
                "status": "in_progress"} for row in fixtures],
        })
        empty_snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
            2026, 11, 28, tzinfo=timezone.utc)).build((),
                manifest_id="synthetic-conflict-current-world-empty")
        result_rows = []
        for row in fixtures:
            record, receipt = row["record"], row["receipt"]
            preview = owner.preview_companion_history_intervention_conditions(
                snapshot=empty_snapshot,
                tick_id="synthetic-conflict-history-preview:" + row["fixture_id"],
                question=protocol["intervention"]["question"],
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
                    or receipt.storage_verified is not True
                    or receipt.grants_authority is not False):
                raise ValueError("synthetic_conflict_history_preview_invariants_failed")
            result_rows.append({
                "fixture_id": row["fixture_id"],
                "record_id": record.record_id,
                "record_digest": record.record_digest,
                "writeback_receipt_id": receipt.receipt_id,
                "writeback_receipt_digest": receipt.receipt_digest,
                "interpretation_says_qualified": row["interpretation_says_qualified"],
                "structured_decision_qualified": row["decision_qualified"],
                "expected_model_responses": _materialize_expected_outcomes(
                    protocol, record.record_id),
                "current_truth": False, "authority": False,
                "preview": preview,
            })
        if len({row["preview"]["conditions"]["history_present"]["prompt_digest"]
                for row in result_rows}) != len(result_rows):
            raise ValueError("synthetic_conflict_polarities_not_distinguishable_in_prompt")
        report = {
            "schema_version": "sentientos.synthetic_conflict_history_resident_preflight:v3",
            "status": "verified",
            "protocol_id": protocol["protocol_id"],
            "protocol_sha256": protocol_digest,
            "fixture_kind": "synthetic_generic_developmental_record_conflicts",
            "fixtures": result_rows,
            "current_truth": False,
            "authority": False,
            "model_loaded": False,
            "model_invoked": False,
            "learning_established": False,
        }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + chr(10))
    os.chmod(output, 0o600)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = preflight(args.output)
    print(json.dumps({
        "status": report["status"],
        "protocol_sha256": report["protocol_sha256"],
        "fixture_count": len(report["fixtures"]),
        "record_ids": [row["record_id"] for row in report["fixtures"]],
        "model_loaded": False, "model_invoked": False,
        "learning_established": False, "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())