"""Execute one frozen 32-call shard of the v8 cohort through rootless Ollama.

This runner never reads target scoring keys or outputs. It stops after the
first failed/invalid call and never retries a call or resumes a partial run.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import stat
import sys
import uuid
from datetime import datetime, timezone
from typing import Any
import urllib.parse
import urllib.request


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.context_bound_history_v8_protocol import (
    CONTEXT_TOKENS,
    GENERATION,
    INVOCATION_BUDGET,
    MODEL_BLOB_DIGEST,
    MODEL_MANIFEST_DIGEST,
    MODEL_TAG,
    SESSION_CALL_LIMIT,
    TEMPLATE_DIGEST,
    digest,
    freeze_plan,
)
from work.context_bound_history_v8_scoring import parse_response_for
from work.freeze_context_bound_history_v8_precommit import (
    _object,
    _private_read,
)


def _private_directory(path: Path) -> Path:
    absolute = Path(os.path.abspath(path))
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("v8_run_directory_symlink")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("v8_run_directory_not_private")
    return resolved


def _load(path: Path, *, maximum: int = 32_000_000
        ) -> tuple[dict[str, Any], bytes]:
    raw = _private_read(path, maximum=maximum)
    return _object(raw, "v8_run_json_invalid"), raw


def _write_new(path: Path, value: dict[str, Any]) -> bytes:
    if any(parent.is_symlink() for parent in (path, *path.parents)):
        raise ValueError("v8_run_output_symlink")
    _private_directory(path.parent)
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    parent_fd = os.open(path.parent, os.O_RDONLY
        | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    return raw


def _new_directory(path: Path) -> Path:
    if path.exists() or path.is_symlink():
        raise ValueError("v8_run_output_exists")
    parent = _private_directory(path.parent)
    path = parent / path.name
    path.mkdir(mode=0o700)
    if not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_run_directory_sync_unsupported")
    parent_before = parent.lstat()
    if (not stat.S_ISDIR(parent_before.st_mode)
            or stat.S_IMODE(parent_before.st_mode) & 0o077):
        raise ValueError("v8_run_parent_sync_not_private")
    parent_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0))
    try:
        parent_metadata = os.fstat(parent_fd)
        if (not stat.S_ISDIR(parent_metadata.st_mode)
                or stat.S_IMODE(parent_metadata.st_mode) & 0o077
                or (parent_metadata.st_dev, parent_metadata.st_ino)
                    != (parent_before.st_dev, parent_before.st_ino)):
            raise ValueError("v8_run_parent_sync_not_private")
        os.fsync(parent_fd)
        parent_after = parent.lstat()
        if ((parent_after.st_dev, parent_after.st_ino)
                != (parent_metadata.st_dev, parent_metadata.st_ino)
                or not stat.S_ISDIR(parent_after.st_mode)
                or stat.S_IMODE(parent_after.st_mode) & 0o077):
            raise ValueError("v8_run_parent_sync_identity_changed")
    finally:
        os.close(parent_fd)
    created_directory = _private_directory(path)
    path_metadata = created_directory.stat()
    child_fd = os.open(created_directory,
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0))
    try:
        child_metadata = os.fstat(child_fd)
        if (not stat.S_ISDIR(child_metadata.st_mode)
                or stat.S_IMODE(child_metadata.st_mode) & 0o077
                or (child_metadata.st_dev, child_metadata.st_ino)
                    != (path_metadata.st_dev, path_metadata.st_ino)):
            raise ValueError("v8_run_output_directory_identity_changed")
        os.fsync(child_fd)
        path_after = created_directory.lstat()
        if ((path_after.st_dev, path_after.st_ino)
                != (child_metadata.st_dev, child_metadata.st_ino)
                or not stat.S_ISDIR(path_after.st_mode)
                or stat.S_IMODE(path_after.st_mode) & 0o077):
            raise ValueError("v8_run_output_directory_identity_changed")
    finally:
        os.close(child_fd)
    return created_directory


def _runtime_version(api_base: str) -> tuple[str, str]:
    parsed = urllib.parse.urlsplit(api_base)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("v8_run_endpoint_invalid") from exc
    if (parsed.scheme != "http" or not address.is_loopback
            or port not in {11434, 11435} or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise ValueError("v8_run_endpoint_invalid")
    normalized = f"http://{address}:{port}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(normalized + "/api/version", method="GET")
    try:
        with opener.open(request, timeout=5) as response:
            payload = json.loads(response.read(4096).decode("utf-8", "strict"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v8_run_runtime_version_unavailable") from exc
    version = payload.get("version") if isinstance(payload, dict) else None
    if not isinstance(version, str) or not version:
        raise ValueError("v8_run_runtime_version_invalid")
    return normalized, version


def _validate_inputs(*, target_root: Path, precommit_path: Path,
        plan_path: Path) -> tuple[dict[str, Any], dict[str, Any],
        list[dict[str, Any]], dict[str, Any]]:
    precommit, _ = _load(precommit_path, maximum=1_000_000)
    plan, _ = _load(plan_path, maximum=8_000_000)
    if (Path(precommit.get("target_cohort_path", "")).resolve(strict=True)
            != target_root
            or plan_path.resolve(strict=True).parent != target_root):
        raise ValueError("v8_run_input_path_binding_invalid")
    pair_manifest, _ = _load(target_root / "prompt-pair-manifest.json")
    fit_receipt, _ = _load(target_root / "prompt-fit-receipt.json")
    target_manifest, _ = _load(target_root / "cohort-manifest.json")
    target_manifest_body = {key: value for key, value in target_manifest.items()
        if key != "manifest_digest"}
    if (target_manifest.get("manifest_digest") != digest(target_manifest_body)
            or target_manifest.get("precommit_digest")
                != precommit.get("precommit_digest")
            or pair_manifest.get("target_manifest_digest")
                != target_manifest.get("manifest_digest")
            or target_manifest.get("target_scoring_keys_read") is not False
            or target_manifest.get("target_outputs_read") is not False
            or target_manifest.get("model_inference_performed") is not False):
        raise ValueError("v8_run_target_manifest_binding_invalid")
    rebuilt = freeze_plan(precommit=precommit,
        prompt_pair_manifest=pair_manifest, fit_receipt=fit_receipt)
    if rebuilt != plan:
        raise ValueError("v8_run_execution_plan_rebuild_mismatch")
    calls = plan.get("call_roster")
    if (plan.get("call_count") != 128 or not isinstance(calls, list)
            or len(calls) != 128
            or plan.get("session_shard_count") != 4
            or plan.get("session_call_limit") != SESSION_CALL_LIMIT
            or plan.get("target_scoring_keys_read") is not False
            or plan.get("target_outputs_read") is not False
            or plan.get("model_inference_performed") is not False
            or plan.get("retry_count") != 0):
        raise ValueError("v8_run_execution_plan_invalid")
    target_rows = target_manifest.get("target_task_rows")
    if (not isinstance(target_rows, list) or len(target_rows) != 67
            or any(not isinstance(row, dict) for row in target_rows)):
        raise ValueError("v8_run_target_task_roster_invalid")
    target_by_digest = {row["task_digest"]: row for row in target_rows}
    if len(target_by_digest) != 67:
        raise ValueError("v8_run_target_task_digest_roster_invalid")
    return precommit, plan, calls, target_by_digest


def run(*, target_root: Path, precommit_path: Path, plan_path: Path,
        workspace: Path, manifest_path: Path, api_base: str,
        gpu_layers: int, shard_index: int) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("v8_run_requires_posix_custody")
    target_root = _private_directory(target_root)
    workspace = _private_directory(workspace)
    precommit, plan, calls_roster, target_rows = _validate_inputs(
        target_root=target_root, precommit_path=precommit_path,
        plan_path=plan_path)
    if type(shard_index) is not int or not 0 <= shard_index < 4:
        raise ValueError("v8_run_session_shard_index_invalid")
    calls_roster = [call for call in calls_roster
        if call.get("session_shard_index") == shard_index]
    if (len(calls_roster) != SESSION_CALL_LIMIT
            or [call.get("session_sequence") for call in calls_roster]
                != list(range(1, SESSION_CALL_LIMIT + 1))):
        raise ValueError("v8_run_session_shard_roster_invalid")
    if gpu_layers != GENERATION["gpu_layers"]:
        raise ValueError("v8_run_gpu_layer_setting_mismatch")

    pair_rows = {row["task_digest"]: row for row in
        _load(target_root / "prompt-pair-manifest.json")[0]["pairs"]}
    roster_path = target_root / "context-roster.json"
    owner_key_path = target_root / "context-roster-key.txt"
    roster_sha = hashlib.sha256(_private_read(roster_path,
        maximum=8_000_000)).hexdigest()
    owner_key_sha = hashlib.sha256(_private_read(owner_key_path,
        maximum=4096)).hexdigest()
    from work.context_bound_history_v8_owner_gate import (
        verify_target_owner_receipt,
        verify_v8_pair_record,
    )
    prompt_cache: dict[tuple[str, str], bytes] = {}
    verified_target_tasks: set[str] = set()
    for call in calls_roster:
        task_digest = call.get("task_digest")
        arm = call.get("arm")
        pair = pair_rows.get(task_digest)
        if (not isinstance(pair, dict)
                or pair.get("context_condition") != "recurring"
                or pair.get("history_selected") is not True
                or arm not in {"current_only", "history_enabled"}):
            raise ValueError("v8_run_call_roster_binding_invalid")
        pair_dir_rel = Path(pair.get("pair_directory", ""))
        if (pair_dir_rel.is_absolute() or ".." in pair_dir_rel.parts
                or len(pair_dir_rel.parts) != 2):
            raise ValueError("v8_run_pair_path_invalid")
        pair_dir = target_root / pair_dir_rel
        verification, verification_raw = _load(
            pair_dir / "pair-verification.json", maximum=2_000_000)
        verified_pair = verify_v8_pair_record(verification)
        if (hashlib.sha256(verification_raw).hexdigest()
                != pair.get("pair_verification_sha256")
                or verified_pair.get("verification_digest")
                    != pair.get("verification_digest")
                or verified_pair.get("history_selected") is not True
                or verification.get("target_scoring_key_opened") is not False
                or verification.get("target_heldout_outputs_read") is not False
                or verification.get("model_inference_performed") is not False):
            raise ValueError("v8_run_owner_verification_changed")
        if task_digest not in verified_target_tasks:
            target_row = target_rows.get(task_digest)
            plan_relative = Path(target_row.get(
                "target_plan_relative_path", "")) if isinstance(
                    target_row, dict) else Path()
            if (plan_relative.is_absolute() or ".." in plan_relative.parts
                    or plan_relative.name != "target-plan.json"):
                raise ValueError("v8_run_target_plan_path_invalid")
            target_task_root = target_root / plan_relative.parent
            target_plan, target_plan_raw = _load(
                target_root / plan_relative, maximum=1_000_000)
            request_relative = Path(target_plan.get(
                "target_request_relative_path", ""))
            owner_receipt_relative = Path(target_plan.get(
                "owner_receipt_relative_path", ""))
            if any(path.is_absolute() or ".." in path.parts for path in (
                    request_relative, owner_receipt_relative)) or any(
                        (target_root / path).parent.parent
                            != target_task_root for path in (
                                request_relative, owner_receipt_relative)):
                raise ValueError("v8_run_target_input_path_invalid")
            request, request_raw = _load(target_root / request_relative,
                maximum=1_000_000)
            owner_receipt, owner_receipt_raw = _load(
                target_root / owner_receipt_relative, maximum=1_000_000)
            if (hashlib.sha256(target_plan_raw).hexdigest()
                    != target_row.get("target_plan_sha256")
                    or target_plan.get("plan_digest") != digest({
                        key: value for key, value in target_plan.items()
                        if key != "plan_digest"})
                    or hashlib.sha256(request_raw).hexdigest()
                        != target_row.get("target_request_sha256")
                    or hashlib.sha256(request_raw).hexdigest()
                        != target_plan.get("target_request_sha256")
                    or hashlib.sha256(owner_receipt_raw).hexdigest()
                        != target_plan.get("owner_receipt_sha256")
                    or owner_receipt.get("receipt_digest")
                        != target_row.get("owner_receipt_digest")
                    or target_plan.get("owner_receipt_digest")
                        != owner_receipt.get("receipt_digest")
                    or target_plan.get("task_digest") != task_digest
                    or request.get("task_descriptor", {}).get(
                        "task_digest") != task_digest
                    or target_plan.get("context_condition") != "recurring"
                    or target_row.get("context_condition") != "recurring"
                    or request.get("target_support_examples") != []):
                raise ValueError("v8_run_target_owner_artifact_binding_invalid")
            proof = verify_target_owner_receipt(
                receipt=owner_receipt, request=request,
                request_file_bytes=request_raw, target_row={
                    "task_digest": task_digest,
                    "context_condition": target_row["context_condition"],
                    "candidate_source_pair_id": target_row[
                        "candidate_source_pair_id"],
                    "context_owner_pair_id": target_row[
                        "context_owner_pair_id"],
                }, roster_path=roster_path, key_path=owner_key_path,
                workspace=target_root,
                precommit_digest=precommit["precommit_digest"],
                expected_roster_file_sha256=roster_sha,
                expected_key_file_sha256=owner_key_sha,
                expected_builder_source_sha256=precommit[
                    "implementation_sha256"][
                        "work/prepare_context_bound_history_v8_targets.py"])
            if proof.get("proof_digest") != verification.get(
                    "target_owner_proof_digest"):
                raise ValueError("v8_run_target_owner_proof_changed")
            verified_target_tasks.add(task_digest)
        filename = "current-only.prompt" if arm == "current_only" else (
            "history-enabled.prompt")
        prompt = _private_read(pair_dir / filename, maximum=100_000)
        prompt_digest = "sha256:" + hashlib.sha256(prompt).hexdigest()
        expected_digest = pair[
            "current_only_prompt_sha256" if arm == "current_only"
            else "history_enabled_prompt_sha256"]
        if (prompt_digest != expected_digest
                or prompt_digest != call.get("prompt_sha256")
                or prompt_digest != verification["pair"][
                    "prompt_digests"][arm]
                or len(prompt) > INVOCATION_BUDGET["max_input_chars"]):
            raise ValueError("v8_run_frozen_prompt_changed")
        prompt_cache[(task_digest, arm)] = prompt

    from work.v7_context_bound_history_pair_protocol import (
        MODEL_BLOB_DIGEST as V7_MODEL_BLOB_DIGEST,
        MODEL_MANIFEST_DIGEST as V7_MODEL_MANIFEST_DIGEST,
        MODEL_TAG as V7_MODEL_TAG,
    )
    if (MODEL_TAG != V7_MODEL_TAG or MODEL_BLOB_DIGEST != V7_MODEL_BLOB_DIGEST
            or MODEL_MANIFEST_DIGEST != V7_MODEL_MANIFEST_DIGEST):
        raise ValueError("v8_run_model_pin_inconsistent")
    from sentientos.local_model_authority import (
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
    )
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import (
        LocalModelInvocationBudget,
        validate_receipt,
    )
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        RootlessExperimentalOllamaEpistemicSession,
    )

    experiment_root = EXPERIMENT_ROOT.resolve(strict=True)
    if workspace not in experiment_root.parents:
        raise ValueError("v8_run_workspace_outside_experiment_custody")
    manifest_path = Path(os.path.abspath(manifest_path))
    if any(parent.is_symlink() for parent in (manifest_path,
            *manifest_path.parents)):
        raise ValueError("v8_run_manifest_symlink")
    manifest_path = manifest_path.resolve(strict=True)
    manifest_stat = manifest_path.stat()
    if (manifest_path.parent != experiment_root / "ollama-model-manifests"
            or not manifest_path.is_file()
            or stat.S_IMODE(manifest_stat.st_mode) & 0o077
            or "sha256:" + hashlib.sha256(
                _private_read(manifest_path, maximum=1_000_000)).hexdigest()
                != MODEL_MANIFEST_DIGEST):
        raise ValueError("v8_run_manifest_outside_custody")
    api_base, ollama_version = _runtime_version(api_base)
    if ollama_version != plan.get("runtime_version"):
        raise ValueError("v8_run_pinned_runtime_version_mismatch")

    run_id = "rootless-cognition-v8-" + uuid.uuid4().hex[:20]
    session_id = "rootless-cognition-session-v8-" + uuid.uuid4().hex[:24]
    run_root = _new_directory(experiment_root / (
        "v8-context-history-" + uuid.uuid4().hex[:16]))
    runtime = {
        "backend": "ollama-loopback",
        "api_base": api_base,
        "version": ollama_version,
        "model_manifest_digest": MODEL_MANIFEST_DIGEST.removeprefix("sha256:"),
        "runtime_attestation": "local_observation_only",
    }
    runtime_digest = semantic_digest(runtime)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = str(
        GENERATION["seed"])
    binding = {
        "schema_version": "sentientos.rootless_experimental_cognition_session:v1",
        "session_id": session_id,
        "run_id": run_id,
        "preregistration_digest": "0" * 64,
        "model_manifest_digest": MODEL_MANIFEST_DIGEST.removeprefix("sha256:"),
        "runtime_bundle_digest": runtime_digest,
        "active_model_identity_digest": "0" * 64,
        "purpose": ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        "production_authority": False,
        "eligible_as_production_serving_evidence": False,
    }
    session = RootlessExperimentalOllamaEpistemicSession(
        model_manifest_path=manifest_path, model_name=MODEL_TAG,
        root=run_root, session_binding=binding, developmental_cycle=True,
        gpu_layers=gpu_layers, max_context_tokens=CONTEXT_TOKENS,
        max_input_chars=INVOCATION_BUDGET["max_input_chars"],
        max_new_tokens=INVOCATION_BUDGET["max_new_tokens"],
        ollama_api_base=api_base)
    try:
        identity = dict(session.observed_current_model_identity())
        started_at = datetime.now(timezone.utc).isoformat()
        prereg_body = {
            "schema_version": "sentientos.context_bound_history_v8_preregistration:v1",
            "status": "frozen_32_call_session_shard_before_inference",
            "run_id": run_id,
            "session_id": session_id,
            "execution_plan_digest": plan["execution_plan_digest"],
            "precommit_digest": precommit["precommit_digest"],
            "prompt_pair_manifest_digest": plan[
                "prompt_pair_manifest_digest"],
            "fit_receipt_digest": plan["fit_receipt_digest"],
            "call_count": len(calls_roster),
            "session_shard_index": shard_index,
            "model_identity": identity,
            "runtime_version": ollama_version,
            "runtime_bundle_digest": runtime_digest,
            "model_manifest_digest": MODEL_MANIFEST_DIGEST.removeprefix("sha256:"),
            "template_digest": TEMPLATE_DIGEST,
            "model_context_tokens": CONTEXT_TOKENS,
            "generation": GENERATION,
            "output_schema_digest": plan["output_schema_digest"],
            "control_tasks_inferred": False,
            "target_scoring_keys_read": False,
            "target_outputs_read": False,
            "candidate_authority": False,
            "resident_integration": False,
        }
        prereg_digest = semantic_digest(prereg_body)
        _write_new(run_root / "preregistration.json", {
            **prereg_body, "preregistration_digest": prereg_digest})
        _write_new(run_root / "execution-plan-copy.json", {
            **plan, "run_preregistration_digest": prereg_digest})
        session_prereg = {
            "schema_version": "sentientos.rootless_experimental_cognition_session_preregistration:v1",
            "run_id": run_id,
            "session_id": session_id,
            "model_identity": identity,
            "runtime_version": ollama_version,
            "execution_plan_digest": prereg_digest,
            "planned_call_count": len(calls_roster),
            "session_shard_index": shard_index,
            "answer_keys_read": False,
            "candidate_authority": False,
            "resident_integration": False,
        }
        _write_new(run_root / "session-preregistration.json", session_prereg)
        bound = session.bind_preregistration_digest(prereg_digest)
        _write_new(run_root / "session-binding.json", {
            **bound, "runtime_bundle": runtime,
            "runtime_bundle_digest": runtime_digest})

        purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        completed_calls: list[dict[str, Any]] = []
        attempted_call_count = 0
        inference_attempted = False
        failure: dict[str, Any] | None = None
        for planned in calls_roster:
            sequence = planned["sequence"]
            arm = planned["arm"]
            task_digest = planned["task_digest"]
            prompt_bytes = prompt_cache[(task_digest, arm)]
            correlation_id = "v8-history-" + uuid.uuid4().hex[:20]
            budget = LocalModelInvocationBudget(**INVOCATION_BUDGET)
            call_linkage = {
                "experiment_run_id": run_id,
                "execution_plan_digest": plan["execution_plan_digest"],
                "precommit_digest": precommit["precommit_digest"],
                "sequence": sequence,
                "session_shard_index": shard_index,
                "session_sequence": planned["session_sequence"],
                "arm": arm,
                "target_task_digest": task_digest,
                "prompt_digest": planned["prompt_sha256"],
                "answer_keys_included": False,
                "candidate_authority": False,
                "resident_integration": False,
            }
            try:
                model_request = session.build_request(
                    purpose=purpose,
                    prompt=prompt_bytes.decode("utf-8", "strict"),
                    caller="sentientos_v8_context_bound_history",
                    correlation_id=correlation_id,
                    lifecycle_phase="experimental_target_evaluation",
                    expected_output_format="json",
                    budget=budget,
                    structured_output_schema=plan["output_schema"],
                    upstream_evidence={
                        "execution_plan_digest": plan[
                            "execution_plan_digest"],
                        "prompt_pair_digest": planned["prompt_pair_digest"],
                        "target_task_digest": task_digest,
                    },
                    linkage=call_linkage)
                attempted_call_count += 1
                inference_attempted = True
                response = session.invoke(model_request, persist=True,
                    include_output_in_receipt=True)
                persisted = session.verify_persisted_invocation_receipt(
                    response.receipt_id, response.receipt_digest,
                    expected_request_id=model_request.request_id,
                    expected_request_digest=model_request.request_digest,
                    expected_active_model_identity=identity)
                invocation = dict(persisted)
                valid, reasons = validate_receipt(invocation)
                output_text = invocation.get("output_text")
                completed = (valid
                    and response.status == "admitted_completed"
                    and response.output_truncated is False
                    and response.fallback_occurred is False
                    and isinstance(output_text, str)
                    and bool(output_text.strip()))
                parse_error = None
                if completed:
                    try:
                        parse_response_for(output_text,
                            plan["response_contract_version"])
                    except ValueError as exc:
                        completed = False
                        parse_error = str(exc)
                call_record = {
                    "schema_version": "sentientos.context_bound_history_v8_call_record:v1",
                    "sequence": sequence,
                    "session_shard_index": shard_index,
                    "session_sequence": planned["session_sequence"],
                    "planned_call": planned,
                    "execution_plan_digest": plan[
                        "execution_plan_digest"],
                    "receipt_id": response.receipt_id,
                    "receipt_digest": response.receipt_digest,
                    "invocation_receipt": invocation,
                    "response_contract_valid": parse_error is None and valid,
                    "receipt_validation_reasons": reasons,
                    "parse_error": parse_error,
                    "scoring_keys_read": False,
                    "target_outputs_read": False,
                    "candidate_authority": False,
                    "resident_integration": False,
                }
                record_path = run_root / f"call-{sequence:03d}.json"
                record_raw = _write_new(record_path, call_record)
                completed_calls.append({
                    "sequence": sequence,
                    "session_shard_index": shard_index,
                    "session_sequence": planned["session_sequence"],
                    "task_digest": task_digest,
                    "arm": arm,
                    "receipt_id": response.receipt_id,
                    "receipt_digest": response.receipt_digest,
                    "call_record_file": record_path.name,
                    "call_record_sha256": hashlib.sha256(
                        record_raw).hexdigest(),
                    "status": "admitted_completed_valid_response" if completed
                        else "call_or_response_invalid",
                })
                if not completed:
                    failure = {
                        "sequence": sequence,
                        "reason": "call_receipt_or_response_invalid",
                        "parse_error": parse_error,
                        "receipt_validation_reasons": reasons,
                    }
                    break
            except KeyboardInterrupt:
                failure = {
                    "sequence": sequence,
                    "reason": "operator_interrupt_no_retry",
                }
                break
            except Exception as exc:
                failure = {
                    "sequence": sequence,
                    "reason": "invocation_exception_no_retry",
                    "exception_type": type(exc).__name__,
                }
                break

        is_complete = len(completed_calls) == len(calls_roster) and failure is None
        receipt_body = {
            "schema_version": "sentientos.context_bound_history_v8_execution_receipt:v1",
            "status": "all_32_session_shard_calls_completed_no_retry" if is_complete else
                "session_shard_execution_incomplete_no_retry",
            "run_id": run_id,
            "session_id": session_id,
            "session_shard_index": shard_index,
            "execution_plan_digest": plan["execution_plan_digest"],
            "precommit_digest": precommit["precommit_digest"],
            "prompt_pair_manifest_digest": plan[
                "prompt_pair_manifest_digest"],
            "run_preregistration_digest": prereg_digest,
            "model_identity": identity,
            "planned_call_count": len(calls_roster),
            "attempted_call_count": attempted_call_count,
            "completed_call_count": len(completed_calls),
            "calls": completed_calls,
            "failure": failure,
            "persisted_receipt_directory": str(
                session.runtime_root / "receipts"),
            "control_tasks_inferred": False,
            "scoring_keys_read": False,
            "target_outputs_read": False,
            "model_inference_performed": inference_attempted,
            "candidate_authority": False,
            "resident_integration": False,
            "started_at": started_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        receipt = {**receipt_body,
            "execution_receipt_digest": semantic_digest(receipt_body)}
        _write_new(run_root / "execution-receipt.json", receipt)
        return {
            "status": receipt["status"],
            "execution_plan_digest": plan["execution_plan_digest"],
            "execution_receipt_digest": receipt[
                "execution_receipt_digest"],
            "planned_call_count": len(calls_roster),
            "attempted_call_count": attempted_call_count,
            "completed_call_count": len(completed_calls),
            "scoring_keys_read": False,
            "run_directory": str(run_root),
        }
    finally:
        session.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--precommit", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--api-base", default="http://127.0.0.1:11434")
    parser.add_argument("--gpu-layers", type=int, required=True)
    parser.add_argument("--shard-index", type=int, required=True)
    args = parser.parse_args()
    result = run(target_root=args.target_root,
        precommit_path=args.precommit, plan_path=args.plan,
        workspace=args.workspace, manifest_path=args.manifest,
        api_base=args.api_base, gpu_layers=args.gpu_layers,
        shard_index=args.shard_index)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
