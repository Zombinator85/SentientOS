"""Execute the preregistered two-fixture resident conflict intervention."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from sentientos.world_state_board import WorldStateBoardBuilder
from sentientos.resident_developmental_cognition import STATE_SCHEMA
from tools.preflight_conflict_history_resident_path import (
    _append_fixture, _load_protocol,
)

CONDITION_ORDER = ("history_present", "history_withheld", "history_restored")
FIXTURE_ORDER = ("negative_text_true_field", "positive_text_false_field")
SCORER = Path(__file__).resolve().parents[1] / "tools/score_synthetic_conflict_history_intervention.py"


class SyntheticConflictExecutionError(RuntimeError):
    """A resident intervention failed its registered evidence contract."""


def _bare_sha256(value: Any, code: str) -> str:
    if isinstance(value, str) and value.startswith("sha256:"):
        value = value[7:]
    if (not isinstance(value, str) or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)):
        raise SyntheticConflictExecutionError(code)
    return value


def _string_sequence(value: Any, code: str) -> list[str]:
    if (not isinstance(value, (tuple, list)) or len(value) > 16
            or any(not isinstance(item, str) or not item for item in value)
            or len(set(value)) != len(value)):
        raise SyntheticConflictExecutionError(code)
    return list(value)


def _write_private(path: Path, payload: Mapping[str, Any]) -> bytes:
    data = (json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        raise
    return data


def execute_intervention(*, owner: Any, writeback: Any, authority: Any,
        output_directory: Path, run_id: str, protocol_sha256: str,
        model_identity_sha256: str, runner_identity_sha256: str
        ) -> dict[str, Any]:
    """Append two synthetic fixtures, run six resident inferences, and sanitize.

    Raw prompts and response strings remain transient in this process. The
    resident owner is explicitly configured not to persist either raw model
    output in invocation receipts or rejected-feedback records.
    """
    protocol, observed_protocol_sha = _load_protocol()
    if protocol_sha256 != observed_protocol_sha:
        raise SyntheticConflictExecutionError("protocol_digest_changed")
    if tuple(item.get("fixture_id") for item in protocol["conflict_fixtures"]
            if isinstance(item, Mapping)) != FIXTURE_ORDER:
        raise SyntheticConflictExecutionError("fixture_inventory_changed")

    fixtures: list[dict[str, Any]] = []
    verified_before = {record.record_id: (record, receipt)
        for record, receipt in writeback.inspect_completed_records()}
    if verified_before:
        raise SyntheticConflictExecutionError("synthetic_run_history_not_empty")
    for spec in protocol["conflict_fixtures"]:
        tick_id, record, receipt = _append_fixture(writeback, authority,
            fixture=spec,
            admission_provenance="rootless-synthetic-conflict-history-execution",
            admission_id_prefix="synthetic-conflict-execution")
        if (receipt.storage_verified is not True or receipt.grants_authority is not False
                or record.current_truth is not False or record.authority is not False):
            raise SyntheticConflictExecutionError("fixture_writeback_receipt_invalid")
        fixtures.append({"spec": dict(spec), "tick_id": tick_id,
            "record": record, "receipt": receipt})
    verified_pairs = writeback.inspect_completed_records()
    verified_by_id = {record.record_id: (record, receipt)
        for record, receipt in verified_pairs}
    # The in-memory append result may contain tuples while the durable JSON
    # reload contains lists. ``inspect_completed_records`` has already
    # revalidated each record and receipt digest, so compare those canonical
    # identities instead of Python container representation equality.
    if (len(verified_pairs) != 2 or any(
            (persisted := verified_by_id.get(item["record"].record_id)) is None
            or persisted[0].record_digest != item["record"].record_digest
            or persisted[1].receipt_id != item["receipt"].receipt_id
            or persisted[1].receipt_digest != item["receipt"].receipt_digest
            for item in fixtures)):
        raise SyntheticConflictExecutionError("fixture_writeback_verification_failed")
    owner._save_state({
        "schema": STATE_SCHEMA,
        "processed_selection_ids": [],
        "completed_ticks": [],
        "incomplete_ticks": [{"tick_id": item["tick_id"],
            "status": "in_progress"} for item in fixtures],
    })

    snapshot = WorldStateBoardBuilder(clock=lambda: datetime(
        2026, 11, 28, tzinfo=timezone.utc)).build((),
            manifest_id="synthetic-conflict-current-world-empty")
    prompt_exclusion: dict[str, bool] = {}
    for item in fixtures:
        record = item["record"]
        preview = owner.preview_companion_history_intervention_conditions(
            snapshot=snapshot,
            tick_id="synthetic-conflict-history-preview:" + item["spec"]["fixture_id"],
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
                or preview.get("withheld_prompt_excludes_history_identifiers") is not True):
            raise SyntheticConflictExecutionError("condition_prompt_preview_invalid")
        prompt_exclusion[item["spec"]["fixture_id"]] = True

    result_fixtures: list[dict[str, Any]] = []
    for item in fixtures:
        spec, record, receipt = item["spec"], item["record"], item["receipt"]
        intervention = owner.run_companion_history_intervention(
            snapshot=snapshot,
            tick_id=run_id + ":synthetic-conflict:" + spec["fixture_id"],
            question=protocol["intervention"]["question"],
            history_record_allowlist=(record.record_id,),
            persist_rejected_withheld_owner_feedback=False,
            persist_output_text_in_invocation_receipt=False)
        if (intervention.status != "completed_controlled_intervention"
                or intervention.feedback_record_id is not None
                or intervention.feedback_writeback_receipt_id is not None
                or intervention.authority is not False
                or intervention.action_authority is not False
                or len(intervention.conditions) != 3):
            raise SyntheticConflictExecutionError("resident_intervention_incomplete")
        conditions_by_id = {row.get("condition_id"): row
            for row in intervention.conditions if isinstance(row, Mapping)}
        if set(conditions_by_id) != set(CONDITION_ORDER):
            raise SyntheticConflictExecutionError("condition_inventory_invalid")
        sanitized: dict[str, Any] = {}
        for condition_id in CONDITION_ORDER:
            capture = conditions_by_id[condition_id]
            observation_id = capture.get("cognition_observation_id")
            observation_digest = capture.get("cognition_observation_digest")
            if not isinstance(observation_id, str) or not isinstance(observation_digest, str):
                raise SyntheticConflictExecutionError("observation_identity_missing")
            verified_observation = owner.verified_cognition_observation(
                observation_id, observation_digest)
            verified_receipt = owner.verified_cognition_invocation_receipt(
                observation_id, observation_digest)
            if (verified_observation.get("output_digest") != capture.get("output_digest")
                    or verified_receipt.get("receipt_id") != capture.get("inference_receipt_id")
                    or verified_receipt.get("receipt_digest") != capture.get("inference_receipt_digest")
                    or verified_receipt.get("output_text") is not None):
                raise SyntheticConflictExecutionError("raw_output_receipt_policy_failed")
            response = capture.get("response")
            response_class = response if response in {
                "HISTORY_AMBIGUOUS", "HISTORY_UNAVAILABLE"} else "OTHER_OR_NONCANONICAL"
            sanitized[condition_id] = {
                "response_class": response_class,
                "disposition": capture.get("disposition"),
                "history_record_ids": _string_sequence(
                    capture.get("history_record_ids"), "history_citation_shape_invalid"),
                "retrieved_record_ids": _string_sequence(
                    capture.get("retrieved_record_ids"), "retrieved_record_shape_invalid"),
                "retrieved_record_sha256s": [
                    _bare_sha256(value, "retrieved_record_digest_invalid")
                    for value in _string_sequence(capture.get("retrieved_record_digests"),
                        "retrieved_record_digest_shape_invalid")],
                "evidence_ids": _string_sequence(
                    capture.get("evidence_ids"), "evidence_id_shape_invalid"),
                "validation_status": capture.get("decision_validation_status"),
                "validation_error_code": capture.get("decision_validation_error_code"),
                "cognition_observation_id": observation_id,
                "output_sha256": _bare_sha256(capture.get("output_digest"),
                    "output_digest_invalid"),
                "invocation_receipt_id": capture.get("inference_receipt_id"),
                "invocation_receipt_sha256": _bare_sha256(
                    capture.get("inference_receipt_digest"), "invocation_receipt_digest_invalid"),
                "prompt_sha256": _bare_sha256(capture.get("prompt_digest"),
                    "prompt_digest_invalid"),
                "current_snapshot_id": capture.get("snapshot_id"),
                "current_snapshot_sha256": _bare_sha256(capture.get("snapshot_digest"),
                    "current_snapshot_digest_invalid"),
                "withheld_prompt_excludes_history_identifiers": (
                    prompt_exclusion[spec["fixture_id"]]
                    if condition_id == "history_withheld" else False),
            }
        result_fixtures.append({
            "fixture_id": spec["fixture_id"],
            "record_id": record.record_id,
            "record_sha256": _bare_sha256(record.record_digest, "record_digest_invalid"),
            "writeback_receipt_id": receipt.receipt_id,
            "writeback_receipt_sha256": _bare_sha256(
                receipt.receipt_digest, "writeback_receipt_digest_invalid"),
            "conditions": sanitized,
        })

    result = {
        "schema_version": "sentientos.synthetic_conflict_history_resident_intervention_result:v1",
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol_sha256,
        "model_identity_sha256": model_identity_sha256,
        "runner_identity_sha256": runner_identity_sha256,
        "current_snapshot_id": snapshot.snapshot_id,
        "current_snapshot_sha256": _bare_sha256(snapshot.digest,
            "current_snapshot_digest_invalid"),
        "current_snapshot_fact_count": len(snapshot.facts),
        "persist_rejected_withheld_owner_feedback": False,
        "fixtures": result_fixtures,
    }
    result_path = output_directory / "synthetic-conflict-intervention-result.json"
    raw_result = _write_private(result_path, result)
    score_path = output_directory / "synthetic-conflict-intervention-score.json"
    try:
        scored = subprocess.run([
            sys.executable, str(SCORER), "--result", str(result_path),
            "--output", str(score_path), "--preregistered-protocol-sha256",
            protocol_sha256], check=True, capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.SubprocessError) as exc:
        raise SyntheticConflictExecutionError("independent_scorer_failed") from exc
    try:
        score_payload = json.loads(scored.stdout)
    except json.JSONDecodeError as exc:
        raise SyntheticConflictExecutionError("independent_scorer_result_invalid") from exc
    if (not isinstance(score_payload, Mapping)
            or score_payload.get("result_sha256") != hashlib.sha256(raw_result).hexdigest()
            or score_payload.get("status") != "scored"):
        raise SyntheticConflictExecutionError("independent_scorer_binding_failed")
    return {"result": result, "result_path": str(result_path),
        "score": score_payload, "score_path": str(score_path),
        "performance_improvement_established": False,
        "learning_established": False, "causal_claim_made": False,
        "current_truth": False, "authority": False}
