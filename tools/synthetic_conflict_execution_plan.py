"""Fail-closed verifier for the externally timestamped synthetic-conflict launch."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model_authority import digest_payload
from tools.verify_rfc3161_attestation import verify_timestamp_bytes

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / "docs/development/synthetic_conflict_history_resident_protocol_v1.json"
PREREGISTRATION = ROOT / "docs/development/evidence/synthetic_conflict_protocol_preregistration_v1.json"
PREREGISTRATION_TSR = ROOT / "docs/development/evidence/synthetic_conflict_protocol_preregistration_v1.tsr"
RESULT_SCHEMA = ROOT / "docs/development/synthetic_conflict_history_resident_intervention_result_v1.schema.json"
EXECUTION_PLAN_SCHEMA = ROOT / (
    "docs/development/synthetic_conflict_execution_plan_v1.schema.json")
EXECUTION_PLAN_SCHEMA_SHA256 = "cb16302542b21b5f4a66a1d83f7b79f667e7782c7c3e674712daa5c012f17fe7"
SCORER = ROOT / "tools/score_synthetic_conflict_history_intervention.py"
HEX64 = re.compile(r"[0-9a-f]{64}", re.ASCII)
RUN_ID = re.compile(r"rootless-cognition-cycle-[0-9a-f]{20}", re.ASCII)


class ExecutionPlanError(ValueError):
    """The preregistered execution binding is absent, stale, or malformed."""


def _safe_bytes(path: Path, *, limit: int = 1_000_000) -> bytes:
    try:
        if path.is_symlink() or not path.is_file():
            raise ExecutionPlanError("execution_binding_file_missing_or_unsafe")
        resolved = path.resolve(strict=True)
        if resolved != path.absolute() or path.stat().st_size > limit:
            raise ExecutionPlanError("execution_binding_file_missing_or_unsafe")
        return path.read_bytes()
    except OSError as exc:
        raise ExecutionPlanError("execution_binding_file_unreadable") from exc


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_external_plan_files(plan_path: Path, timestamp_path: Path) -> None:
    """Keep launch authorization artifacts outside the hashed source worktree."""
    try:
        root = ROOT.resolve(strict=True)
        plan = plan_path.resolve(strict=True)
        timestamp = timestamp_path.resolve(strict=True)
        if (plan == timestamp or plan.is_relative_to(root)
                or timestamp.is_relative_to(root)):
            raise ExecutionPlanError("execution_plan_artifacts_must_be_external")
    except OSError as exc:
        raise ExecutionPlanError("execution_plan_artifact_path_invalid") from exc


def _normalized_digest(path: Path) -> str:
    data = _safe_bytes(path)
    return _sha256(data.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))


def _normalized_bytes(path: Path) -> bytes:
    data = _safe_bytes(path)
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ExecutionPlanError("execution_binding_json_duplicate_key")
        value[key] = item
    return value


def _json_object_bytes(data: bytes) -> dict[str, Any]:
    try:
        value = json.loads(data.decode("utf-8"),
            object_pairs_hook=_unique_json_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ExecutionPlanError("execution_binding_json_invalid") from exc
    if not isinstance(value, dict):
        raise ExecutionPlanError("execution_binding_json_shape_invalid")
    return value


def _digest_field(value: Any) -> bool:
    return isinstance(value, str) and HEX64.fullmatch(value) is not None


def verify_inference_resource_guard_evidence(*, artifact_path: Path,
        expected_run_id: str,
        expected_source_provenance: Mapping[str, Any]) -> dict[str, Any]:
    """Reload and bind all six pre-inference gates to the signed source tree."""
    raw = _safe_bytes(artifact_path)
    artifact = _json_object_bytes(raw)
    fields = {"schema_version", "run_id", "source_provenance_digest",
        "source_provenance_snapshot_digest", "invocation_gates", "authority",
        "resource_guard_evidence_digest"}
    if set(artifact) != fields:
        raise ExecutionPlanError("resource_guard_evidence_fields_invalid")
    semantic = {key: value for key, value in artifact.items()
        if key != "resource_guard_evidence_digest"}
    expected_snapshot_digest = "sha256:" + digest_payload(
        dict(expected_source_provenance))
    expected_content_digest = expected_source_provenance.get(
        "worktree_content_digest")
    gates = artifact.get("invocation_gates")
    if (artifact.get("schema_version")
            != "sentientos.rootless_inference_resource_guard_evidence:v1"
            or artifact.get("run_id") != expected_run_id
            or artifact.get("source_provenance_snapshot_digest")
                != expected_snapshot_digest
            or artifact.get("source_provenance_digest") != expected_content_digest
            or artifact.get("authority") is not False
            or not isinstance(gates, list) or len(gates) != 6
            or expected_source_provenance.get("observation_status") != "observed"
            or expected_source_provenance.get("worktree_content_status") != "complete"
            or not _digest_field(expected_content_digest)):
        raise ExecutionPlanError("resource_guard_evidence_binding_invalid")
    for sequence, gate in enumerate(gates, start=1):
        source = (gate.get("source_provenance_preinference")
            if isinstance(gate, Mapping) else None)
        if (not isinstance(gate, Mapping)
                or gate.get("inference_sequence") != sequence
                or gate.get("gate_status") != "passed"
                or not isinstance(gate.get("invocation_started_at"), str)
                or not isinstance(gate.get("invocation_finished_at"), str)
                or not isinstance(source, Mapping)
                or set(source) != {"status", "worktree_content_status",
                    "worktree_content_digest", "run_start_provenance_digest",
                    "observed_provenance_digest", "matches_run_start"}
                or source.get("status") != "observed"
                or source.get("worktree_content_status") != "complete"
                or source.get("worktree_content_digest") != expected_content_digest
                or source.get("run_start_provenance_digest")
                    != expected_snapshot_digest
                or source.get("observed_provenance_digest")
                    != expected_snapshot_digest
                or source.get("matches_run_start") is not True):
            raise ExecutionPlanError("resource_guard_invocation_gate_invalid")
    expected_digest = "sha256:" + digest_payload(semantic)
    if artifact.get("resource_guard_evidence_digest") != expected_digest:
        raise ExecutionPlanError("resource_guard_evidence_digest_invalid")
    return {"schema_version":
                "sentientos.synthetic_conflict_resource_guard_verification:v1",
        "run_id": expected_run_id,
        "resource_guard_evidence_digest": expected_digest,
        "source_provenance_snapshot_digest": expected_snapshot_digest,
        "inference_gate_count": len(gates), "verified": True,
        "authority": False}


def verify_execution_plan(*, plan_path: Path, timestamp_path: Path, run_id: str,
        model_name: str, model_manifest_sha256: str, source_tree_sha256: str,
        repository_revision: str, gpu_layers: int) -> dict[str, Any]:
    """Verify both RFC3161 records and every immutable launch binding.

    This verifies authorization evidence; the caller must still compare the
    loaded model identity and require a live, run-bound operator GPU assertion.
    """
    _require_external_plan_files(plan_path, timestamp_path)
    if RUN_ID.fullmatch(run_id) is None:
        raise ExecutionPlanError("execution_plan_run_id_invalid")
    if (not isinstance(model_name, str) or not 1 <= len(model_name) <= 256
            or not _digest_field(model_manifest_sha256)
            or not _digest_field(source_tree_sha256)
            or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", repository_revision)
            or type(gpu_layers) is not int or not 1 <= gpu_layers <= 128):
        raise ExecutionPlanError("execution_plan_runtime_binding_invalid")

    # The timestamp covers the committed LF form. Windows Git checkouts may
    # expand tracked text files to CRLF, so verify a temporary canonical copy.
    preregistration_bytes = _normalized_bytes(PREREGISTRATION)
    preregistration = _json_object_bytes(preregistration_bytes)
    preregistration_timestamp_bytes = _safe_bytes(PREREGISTRATION_TSR)
    execution_plan_schema_sha256 = _normalized_digest(EXECUTION_PLAN_SCHEMA)
    if execution_plan_schema_sha256 != EXECUTION_PLAN_SCHEMA_SHA256:
        raise ExecutionPlanError("execution_plan_schema_changed")
    prereg_execution = preregistration.get("execution_binding")
    if (preregistration.get("status")
            != "protocol_preregistered_launch_not_authorized"
            or not isinstance(prereg_execution, Mapping)
            or prereg_execution.get("launch_authorized") is not False):
        raise ExecutionPlanError("protocol_preregistration_state_invalid")
    prereg_attestation = verify_timestamp_bytes(
        plan_bytes=preregistration_bytes,
        response_bytes=preregistration_timestamp_bytes)
    if (prereg_attestation.get("verified") is not True
            or prereg_attestation.get("plan_sha256")
                != _sha256(preregistration_bytes)):
        raise ExecutionPlanError("protocol_preregistration_timestamp_invalid")

    plan_bytes = _safe_bytes(plan_path)
    timestamp_bytes = _safe_bytes(timestamp_path)
    plan = _json_object_bytes(plan_bytes)
    timestamp = verify_timestamp_bytes(plan_bytes=plan_bytes,
        response_bytes=timestamp_bytes)
    if (timestamp.get("verified") is not True
            or timestamp.get("plan_sha256") != _sha256(plan_bytes)):
        raise ExecutionPlanError("execution_plan_timestamp_invalid")

    prereg_binding = plan.get("protocol_preregistration")
    protocol = plan.get("protocol")
    model = plan.get("model")
    runner = plan.get("runner")
    gpu = plan.get("gpu")
    claims = plan.get("claims")
    if not all(isinstance(item, Mapping) for item in
            (prereg_binding, protocol, model, runner, gpu, claims)):
        raise ExecutionPlanError("execution_plan_binding_shape_invalid")
    expected_keys = {
        "plan": {"schema_version", "plan_id", "launch_authorized", "run_id",
            "protocol_preregistration", "protocol", "model", "runner", "gpu",
            "claims"},
        "protocol_preregistration": {"plan_sha256", "timestamp_response_sha256"},
        "protocol": {"protocol_id", "sha256"},
        "model": {"name", "manifest_sha256", "identity_sha256"},
        "runner": {"source_tree_sha256", "repository_revision"},
        "gpu": {"layers", "operator_available", "owner_confirmation_run_id"},
        "claims": {"current_truth", "authority", "persistent_learning_established",
            "performance_improvement_established", "causal_effect_established",
            "transfer_established", "model_independent_continuity_established"},
    }
    if (set(plan) != expected_keys["plan"]
            or any(set(value) != expected_keys[key] for key, value in (
                ("protocol_preregistration", prereg_binding), ("protocol", protocol),
                ("model", model), ("runner", runner), ("gpu", gpu),
                ("claims", claims)))):
        raise ExecutionPlanError("execution_plan_unexpected_fields")

    required_false_claims = (
        "current_truth", "authority", "persistent_learning_established",
        "performance_improvement_established", "causal_effect_established",
        "transfer_established", "model_independent_continuity_established")
    if (plan.get("schema_version")
            != "sentientos.synthetic_conflict_execution_plan:v1"
            or not isinstance(plan.get("plan_id"), str)
            or re.fullmatch(r"synthetic-conflict-execution-[A-Za-z0-9._-]{1,80}",
                plan["plan_id"], flags=re.ASCII) is None
            or plan.get("launch_authorized") is not True
            or any(claims.get(key) is not False for key in required_false_claims)
            or plan.get("run_id") != run_id):
        raise ExecutionPlanError("execution_plan_authorization_or_claims_invalid")

    expected_prereg = {
        "plan_sha256": _sha256(preregistration_bytes),
        "timestamp_response_sha256": _sha256(preregistration_timestamp_bytes),
    }
    if any(prereg_binding.get(key) != value
            for key, value in expected_prereg.items()):
        raise ExecutionPlanError("execution_plan_preregistration_binding_mismatch")

    expected_protocol = {
        "protocol_id": "synthetic-conflict-history-resident-v1",
        "sha256": _normalized_digest(PROTOCOL),
    }
    if any(protocol.get(key) != value for key, value in expected_protocol.items()):
        raise ExecutionPlanError("execution_plan_protocol_binding_mismatch")
    prereg_protocol = preregistration.get("protocol")
    if (not isinstance(prereg_protocol, Mapping)
            or prereg_protocol.get("protocol_sha256") != protocol["sha256"]):
        raise ExecutionPlanError("protocol_preregistration_digest_mismatch")

    score_binding = preregistration.get("scoring")
    if (not isinstance(score_binding, Mapping)
            or score_binding.get("result_schema_sha256")
                != _normalized_digest(RESULT_SCHEMA)
            or score_binding.get("scorer_source_sha256")
                != _normalized_digest(SCORER)):
        raise ExecutionPlanError("preregistered_scorer_or_schema_changed")

    expected_model = {
        "name": model_name,
        "manifest_sha256": model_manifest_sha256,
    }
    expected_runner = {
        "source_tree_sha256": source_tree_sha256,
        "repository_revision": repository_revision,
    }
    expected_gpu = {"layers": gpu_layers, "operator_available": True,
        "owner_confirmation_run_id": run_id}
    if (any(model.get(key) != value for key, value in expected_model.items())
            or not _digest_field(model.get("identity_sha256"))
            or any(runner.get(key) != value for key, value in expected_runner.items())
            or type(gpu.get("layers")) is not int
            or gpu.get("layers") != gpu_layers
            or gpu.get("operator_available") is not True
            or gpu.get("owner_confirmation_run_id") != run_id):
        raise ExecutionPlanError("execution_plan_runtime_binding_mismatch")

    return {
        "schema_version": "sentientos.synthetic_conflict_execution_plan_verification:v1",
        "plan_id": plan["plan_id"],
        "plan_sha256": _sha256(plan_bytes),
        "timestamp_response_sha256": _sha256(timestamp_bytes),
        "preregistration_plan_sha256": expected_prereg["plan_sha256"],
        "protocol_sha256": protocol["sha256"],
        "execution_plan_schema_sha256": execution_plan_schema_sha256,
        "expected_model_identity_sha256": model["identity_sha256"],
        "source_tree_sha256": source_tree_sha256,
        "repository_revision": repository_revision,
        "run_id": run_id,
        "gpu_layers": gpu_layers,
        "verified": True,
        "launch_authorized": True,
    }


def verify_active_model_identity(binding: Mapping[str, Any],
        active_model_identity: Mapping[str, Any], digest_payload: Any) -> str:
    expected = binding.get("expected_model_identity_sha256")
    observed = digest_payload({"identity": dict(active_model_identity)})
    if not _digest_field(expected) or observed != expected:
        raise ExecutionPlanError("execution_plan_active_model_identity_mismatch")
    return observed
