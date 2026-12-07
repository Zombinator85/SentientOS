"""Run a frozen seven-arm target pilot through rootless Ollama governance.

The runner accepts only a verified one-family cohort, its exact prompt files,
and their pinned-template token audits. It never opens the separated scoring
keys and grants no candidate or resident authority.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PureWindowsPath
import sys
import urllib.parse
import urllib.request
import uuid
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

_MODEL_TAG = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
_MODEL_BLOB_DIGEST = (
    "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073")
_TEMPLATE_DIGEST = (
    "sha256:2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9")
_ARMS = (
    "no_history", "raw_experience", "sham_memory", "proposition",
    "prescription", "conditional_prescription", "full_typed",
)
_MAX_NEW_TOKENS = 2048
_COHORT_GENERATION_RESERVE_TOKENS = 1024
_CONTEXT_TOKENS = 4096
_MAX_INPUT_CHARS = 70_000
_GENERATION_TIMEOUT_SECONDS = 180
_OUTPUT_SCHEMA_V2: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answers": {"type": "array", "minItems": 12, "maxItems": 12,
            "items": {"anyOf": [{"type": "integer"}, {"type": "null"}]}},
        "confidence_basis_points": {"type": "array", "minItems": 12,
            "maxItems": 12, "items": {"anyOf": [
                {"type": "integer", "minimum": 0, "maximum": 10000},
                {"type": "null"}]}},
        "inferred_relation": {"anyOf": [
            {"type": "object", "properties": {
                "multiplier": {"type": "integer"},
                "offset": {"type": "integer"}},
                "required": ["multiplier", "offset"],
                "additionalProperties": False},
            {"type": "null"}]},
    },
    "required": ["answers", "confidence_basis_points", "inferred_relation"],
    "additionalProperties": False,
}
_OUTPUT_SCHEMA_V3: dict[str, Any] = {
    "type": "object",
    "properties": {
        "responses": {"type": "array", "minItems": 12, "maxItems": 12,
            "items": {"anyOf": [
                {"type": "object", "properties": {
                    "answer": {"type": "integer"},
                    "confidence_basis_points": {"type": "integer",
                        "minimum": 0, "maximum": 10000}},
                    "required": ["answer", "confidence_basis_points"],
                    "additionalProperties": False},
                {"type": "object", "properties": {
                    "answer": {"type": "null"},
                    "confidence_basis_points": {"type": "null"}},
                    "required": ["answer", "confidence_basis_points"],
                    "additionalProperties": False},
            ]}},
        "inferred_relation": {"anyOf": [
            {"type": "object", "properties": {
                "multiplier": {"type": "integer"},
                "offset": {"type": "integer"}},
                "required": ["multiplier", "offset"],
                "additionalProperties": False},
            {"type": "null"}]},
    },
    "required": ["responses", "inferred_relation"],
    "additionalProperties": False,
}


def _output_schema_for_contract(version: object) -> dict[str, Any]:
    if type(version) is not int:
        raise ValueError("typed_representation_response_contract_invalid")
    if version == 2:
        return _OUTPUT_SCHEMA_V2
    if version == 3:
        return _OUTPUT_SCHEMA_V3
    raise ValueError("typed_representation_response_contract_invalid")


def _read_json(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("typed_representation_runner_input_file_invalid")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("typed_representation_runner_input_json_invalid") from None
    if not isinstance(value, dict):
        raise ValueError("typed_representation_runner_input_json_invalid")
    return value


def _sha256_file(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return "sha256:" + value.hexdigest()


def _filesystem_path(value: str) -> Path:
    path = Path(value)
    if os.name != "nt" and isinstance(value, str):
        windows_path = PureWindowsPath(value)
        if windows_path.drive and windows_path.is_absolute():
            drive = windows_path.drive.rstrip(":").lower()
            return Path("/mnt") / drive / Path(*windows_path.parts[1:])
    return path


def _write_json(path: Path, value: Any) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _api_base(value: str) -> str:
    parsed = urllib.parse.urlsplit(value)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
        port = parsed.port
    except ValueError:
        raise ValueError("typed_representation_runner_api_invalid") from None
    if (parsed.scheme != "http" or not address.is_loopback
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment or port not in {11434, 11435}):
        raise ValueError("typed_representation_runner_api_invalid")
    return f"http://{address}:{port}"


def _validate_prompt_bundle(*, cohort_root: Path, prompt_root: Path,
        audit_root: Path, model_tag: str) -> tuple[dict[str, Any], dict[str, Any],
        dict[str, Any], list[dict[str, Any]]]:
    from work.negative_guidance_intervention import digest

    prereg = _read_json(cohort_root / "preregistration.json")
    freeze_receipt = _read_json(cohort_root / "freeze-receipt.json")
    prep = _read_json(prompt_root / "preparation-report.json")
    prereg_body = dict(prereg)
    recorded_prereg_digest = prereg_body.pop("preregistration_digest", None)
    if (recorded_prereg_digest != digest(prereg_body)
            or freeze_receipt.get("preregistration_digest") !=
                recorded_prereg_digest
            or prereg.get("inference_performed") is not False
            or prereg.get("model_tag") != model_tag
            or prereg.get("model_blob_digest") != _MODEL_BLOB_DIGEST
            or prereg.get("ollama_template_digest") != _TEMPLATE_DIGEST
            or prereg.get("model_context_tokens") != _CONTEXT_TOKENS
            or prereg.get("generation_reserve_tokens") !=
                _COHORT_GENERATION_RESERVE_TOKENS
            or type(prereg.get("response_contract_version")) is not int
            or prereg.get("response_contract_version") not in {2, 3}
            or prereg.get("arm_names") != list(_ARMS)
            or freeze_receipt.get("inference_performed") is not False
            or freeze_receipt.get("answer_keys_separated") is not True
            or prep.get("status") !=
                "complete_prompts_prepared_token_equalization_pending_independent_audit"
            or prep.get("preregistration_digest") != recorded_prereg_digest
            or (prep.get("response_contract_version") is not None
                and prep.get("response_contract_version") !=
                    prereg.get("response_contract_version"))
            or (prereg.get("response_contract_version") == 3
                and prep.get("response_contract_version") != 3)
            or prep.get("template_digest") != _TEMPLATE_DIGEST
            or prep.get("inference_performed") is not False
            or prep.get("prompts_include_answer_keys") is not False):
        raise ValueError("typed_representation_runner_freeze_binding_invalid")
    prep_body = dict(prep)
    preparation_digest = prep_body.pop("preparation_digest", None)
    if preparation_digest != digest(prep_body):
        raise ValueError("typed_representation_runner_preparation_digest_invalid")

    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )
    block_reports = {row.get("block_id"): row for row in prep.get("blocks", [])
        if isinstance(row, dict)}
    if len(block_reports) != prereg.get("block_count"):
        raise ValueError("typed_representation_runner_prompt_block_set_invalid")
    audit_digests: dict[str, str] = {}
    validated_blocks: list[dict[str, Any]] = []
    for block in prereg.get("blocks", []):
        block_id = block.get("block_id")
        prep_block = block_reports.get(block_id)
        if not isinstance(prep_block, dict):
            raise ValueError("typed_representation_runner_prompt_block_missing")
        block_suffix = block_id.rsplit("-", 1)[1]
        audit = _read_json(audit_root / ("block-" + block_suffix + ".json"),
            maximum=262_144)
        audit_body = dict(audit)
        audit_digest = audit_body.pop("audit_digest", None)
        arms = {row.get("arm"): row for row in audit.get("arm_prompts", [])
            if isinstance(row, dict)}
        if (audit.get("schema_version") !=
                "sentientos.token_matched_representation_prompt_audit:v1"
                or audit.get("status") !=
                    "pinned_ollama_template_prompt_token_parity_verified"
                or audit_digest != digest(audit_body)
                or audit.get("task_block_digest") != prep_block.get(
                    "block_prompt_digest")
                or audit.get("template_digest") != _TEMPLATE_DIGEST
                or audit.get("ollama_model_tag") != model_tag
                or audit.get("common_input_token_count") != 1160
                or audit.get("generation_reserve_tokens") != _MAX_NEW_TOKENS
                or audit.get("model_context_tokens") != _CONTEXT_TOKENS
                or audit.get("inference_performed") is not False
                or set(arms) != set(_ARMS)):
            raise ValueError("typed_representation_runner_token_audit_invalid")
        directory = _filesystem_path(prep_block["prompt_directory"])
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("typed_representation_runner_prompt_directory_invalid")
        file_rows = prep_block.get("arm_file_digests")
        if not isinstance(file_rows, dict):
            raise ValueError("typed_representation_runner_prompt_hashes_missing")
        prefix = (directory / "common_prefix.txt").read_bytes()
        suffix = (directory / "common_suffix.txt").read_bytes()
        for arm in _ARMS:
            arm_path = directory / (arm + ".txt")
            if (_sha256_file(arm_path) != file_rows.get(arm + ".txt")
                    or arms[arm].get("token_count") != 1160):
                raise ValueError("typed_representation_runner_arm_file_changed")
            prompt = _render_pinned_hermes_prompt(
                template_digest=_TEMPLATE_DIGEST,
                system_content=b"", user_content=prefix + arm_path.read_bytes()
                    + suffix)
            prompt_digest = "sha256:" + hashlib.sha256(prompt).hexdigest()
            if prompt_digest != arms[arm].get("prompt_digest"):
                raise ValueError("typed_representation_runner_prompt_digest_mismatch")
        audit_digests[block_id] = audit_digest
        validated_blocks.append({
            "block_id": block_id,
            "task_digest": block["task_digest"],
            "target_request_digest": block["request_digest"],
            "scope_classification_digest": block[
                "scope_classification_digest"],
            "prompt_audit_digest": audit_digest,
            "prompt_preparation_block_digest": prep_block[
                "block_prompt_digest"],
            "common_input_token_count": 1160,
            "arm_prompt_digests": {arm: arms[arm]["prompt_digest"]
                for arm in _ARMS},
            "arm_order": block["arm_order"],
        })
    if len(validated_blocks) != 5:
        raise ValueError("typed_representation_runner_requires_five_blocks")
    return prereg, freeze_receipt, prep, validated_blocks


def _verify_ollama(*, api_base: str, model_tag: str,
        manifest_source: Path) -> tuple[str, str]:
    if manifest_source.is_symlink() or not manifest_source.is_file():
        raise ValueError("typed_representation_runner_manifest_invalid")
    manifest_digest = _sha256_file(manifest_source).removeprefix("sha256:")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    tags_request = urllib.request.Request(api_base + "/api/tags", method="GET")
    with opener.open(tags_request, timeout=5) as response:
        payload = json.loads(response.read(1_048_576).decode("utf-8"))
    matches = [row for row in payload.get("models", [])
        if isinstance(row, dict) and row.get("name") == model_tag
        and row.get("digest") == manifest_digest]
    if len(matches) != 1:
        raise ValueError("typed_representation_runner_model_manifest_mismatch")
    version_request = urllib.request.Request(api_base + "/api/version", method="GET")
    with opener.open(version_request, timeout=5) as response:
        version = str(json.loads(response.read(4096).decode("utf-8")).get(
            "version", "unknown"))
    return manifest_digest, version


def run(*, cohort_root: Path, prompt_root: Path, audit_root: Path,
        workspace: Path, manifest_source: Path, model_tag: str = _MODEL_TAG,
        gpu_layers: int = 99,
        superseded_run_root: Path,
        api_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_model_authority import (
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    )
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        RootlessExperimentalOllamaEpistemicSession,
    )

    api_base = _api_base(api_base)
    verify_private_experiment_directory(workspace)
    verify_private_experiment_directory(cohort_root)
    if not 0 <= gpu_layers <= 128:
        raise ValueError("typed_representation_runner_gpu_layers_invalid")
    prereg, freeze_receipt, prep, blocks = _validate_prompt_bundle(
        cohort_root=cohort_root, prompt_root=prompt_root,
        audit_root=audit_root, model_tag=model_tag)
    output_schema = _output_schema_for_contract(
        prereg.get("response_contract_version"))
    manifest_digest, ollama_version = _verify_ollama(api_base=api_base,
        model_tag=model_tag, manifest_source=manifest_source)
    if manifest_source.resolve(strict=True).parent != (
            EXPERIMENT_ROOT.resolve(strict=True) / "ollama-model-manifests"):
        raise ValueError("typed_representation_runner_manifest_custody_invalid")

    superseded_run_root = superseded_run_root.resolve(strict=True)
    verify_private_experiment_directory(superseded_run_root)
    try:
        superseded_run_root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    except ValueError:
        raise ValueError("typed_representation_runner_superseded_root_custody_invalid") from None
    prior_run = _read_json(superseded_run_root / "run-receipt.json")
    prior_body = dict(prior_run)
    prior_digest = prior_body.pop("run_digest", None)
    prior_calls = prior_run.get("call_receipts")
    if (prior_digest != semantic_digest(prior_body)
            or prior_run.get("status") != "pilot_inference_incomplete_no_retry"
            or prior_run.get("answer_keys_read") is not False
            or prior_run.get("scoring_performed") is not False
            or not isinstance(prior_calls, list) or len(prior_calls) != 1
            or not isinstance(prior_calls[0], dict)
            or prior_calls[0].get("block_id") != "typed-candidate-block-01"
            or prior_calls[0].get("receipt_status") != "admitted_completed"
            or prior_calls[0].get("output_truncated") is not True
            or prior_calls[0].get("fallback_occurred") is not False):
        raise ValueError("typed_representation_runner_supersession_binding_invalid")
    if (Path(prior_run.get("run_directory", "")).resolve(strict=True)
            != superseded_run_root):
        raise ValueError("typed_representation_runner_superseded_root_mismatch")
    blocks = [block for block in blocks
        if block["block_id"] != "typed-candidate-block-01"]
    if len(blocks) != 4:
        raise ValueError("typed_representation_runner_fresh_block_set_invalid")

    data_root = EXPERIMENT_ROOT
    run_root = data_root / ("typed-candidate-representation-pilot-"
        + uuid.uuid4().hex[:20])
    run_root.mkdir(mode=0o700)
    os.chmod(run_root, 0o700)
    verify_private_experiment_directory(run_root)
    run_id = "rootless-cognition-cycle-" + uuid.uuid4().hex[:20]
    chunks = [blocks]
    planned_call_count = sum(len(group) * len(_ARMS) for group in chunks)
    if planned_call_count != 28:
        raise ValueError("typed_representation_runner_call_roster_invalid")
    settings = {
        "model_tag": model_tag,
        "model_blob_digest": _MODEL_BLOB_DIGEST,
        "model_manifest_digest": "sha256:" + manifest_digest,
        "ollama_template_digest": _TEMPLATE_DIGEST,
        "ollama_version": ollama_version,
        "api_base": api_base,
        "model_context_tokens": _CONTEXT_TOKENS,
        "max_new_tokens": _MAX_NEW_TOKENS,
        "max_input_chars": _MAX_INPUT_CHARS,
        "output_schema_digest": semantic_digest(output_schema),
        "response_contract_version": prereg["response_contract_version"],
        "supersedes_incomplete_run_digest": prior_digest,
        "excluded_exposed_block_id": "typed-candidate-block-01",
        "generation_timeout_seconds": _GENERATION_TIMEOUT_SECONDS,
        "temperature": 0,
        "top_p": 1,
        "backend_seed": 42,
        "gpu_layers": gpu_layers,
        "input_token_count_per_arm": 1160,
        "session_chunk_call_counts": [len(group) * len(_ARMS)
            for group in chunks],
    }
    invocation_order = [{
        "sequence": sequence,
        "block_id": block["block_id"],
        "arm": arm,
        "task_digest": block["task_digest"],
        "target_request_digest": block["target_request_digest"],
        "prompt_digest": block["arm_prompt_digests"][arm],
        "prompt_audit_digest": block["prompt_audit_digest"],
    } for sequence, (block, arm) in enumerate((
        (block, arm) for block in blocks for arm in block["arm_order"]), 1)]
    prereg_body = {
        "schema_version": "sentientos.typed_candidate_representation_inference_preregistration:v1",
        "status": "frozen_receipt_bound_pilot_execution",
        "run_id": run_id,
        "cohort_preregistration_digest": prereg["preregistration_digest"],
        "freeze_receipt_digest": semantic_digest(freeze_receipt),
        "prompt_preparation_digest": prep["preparation_digest"],
        "source_packet_digest": prereg["source_packet_digest"],
        "candidate_digest": prereg["candidate_digest"],
        "source_verification_audit_digest": prereg[
            "source_verification_audit_digest"],
        "task_family_id": prereg["task_family_id"],
        "block_count": len(blocks),
        "arm_names": list(_ARMS),
        "settings": settings,
        "invocation_order": invocation_order,
        "output_contract": ("per-probe answer/confidence pairs plus inferred_relation"
            if prereg.get("response_contract_version") == 3 else
            "parallel answers and confidence_basis_points arrays plus inferred_relation"),
        "answer_keys_read": False,
        "held_out_outputs_scored_during_inference": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    prereg_digest = semantic_digest(prereg_body)
    _write_json(run_root / "execution-plan.json", {
        **prereg_body, "preregistration_digest": prereg_digest})

    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = "42"
    purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
    call_rows: list[dict[str, Any]] = []
    all_sessions: list[Any] = []
    first_identity: dict[str, Any] | None = None
    chunk_results: list[dict[str, Any]] = []
    call_by_key = {(row["block_id"], row["arm"]): row
        for row in invocation_order}
    try:
        for chunk_index, chunk_blocks in enumerate(chunks, 1):
            session_id = "rootless-cognition-session-" + uuid.uuid4().hex[:24]
            session_root = run_root / ("session-" + str(chunk_index))
            session_root.mkdir(mode=0o700)
            os.chmod(session_root, 0o700)
            verify_private_experiment_directory(session_root)
            runtime_bundle = {
                "backend": "ollama-loopback",
                "api_base": api_base,
                "version": ollama_version,
                "model_manifest_digest": manifest_digest,
                "runtime_attestation": "local_observation_only",
            }
            runtime_digest = semantic_digest(runtime_bundle)
            binding = {
                "schema_version": "sentientos.rootless_experimental_cognition_session:v1",
                "session_id": session_id,
                "run_id": run_id,
                "preregistration_digest": "0" * 64,
                "model_manifest_digest": manifest_digest,
                "runtime_bundle_digest": runtime_digest,
                "active_model_identity_digest": "0" * 64,
                "purpose": ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
                "production_authority": False,
                "eligible_as_production_serving_evidence": False,
            }
            session = RootlessExperimentalOllamaEpistemicSession(
                model_manifest_path=manifest_source, model_name=model_tag,
                root=session_root, session_binding=binding,
                developmental_cycle=True, gpu_layers=gpu_layers,
                max_context_tokens=_CONTEXT_TOKENS,
                max_input_chars=_MAX_INPUT_CHARS,
                max_new_tokens=_MAX_NEW_TOKENS,
                ollama_api_base=api_base)
            all_sessions.append(session)
            identity = dict(session.observed_current_model_identity())
            if first_identity is None:
                first_identity = identity
                final_body = {**prereg_body,
                    "active_model_identity": identity,
                    "active_model_identity_digest": semantic_digest(identity)}
                prereg_body = final_body
                prereg_digest = semantic_digest(final_body)
                _write_json(run_root / "execution-identity.json", {
                    "schema_version": "sentientos.typed_candidate_representation_execution_identity:v1",
                    "active_model_identity": identity,
                    "identity_digest": semantic_digest(identity),
                    "preregistration_digest": prereg_digest,
                })
                _write_json(run_root / "preregistration-bound.json", {
                    **final_body, "preregistration_digest": prereg_digest})
            elif identity != first_identity:
                raise ValueError("typed_representation_runner_model_identity_changed")
            session_preregistration = {
                "schema_version": "sentientos.typed_candidate_representation_session_preregistration:v1",
                "status": "frozen_receipt_bound_pilot_execution",
                "run_id": run_id,
                "session_id": session_id,
                "chunk_index": chunk_index,
                "model_manifest_digest": manifest_digest,
                "runtime_bundle_digest": runtime_digest,
                "model_identity": identity,
                "execution_plan_digest": prereg_digest,
                "cohort_preregistration_digest": prereg["preregistration_digest"],
                "prompt_preparation_digest": prep["preparation_digest"],
                "planned_call_count": len(chunk_blocks) * len(_ARMS),
                "max_input_chars": _MAX_INPUT_CHARS,
                "answer_keys_read": False,
                "candidate_authority": False,
                "resident_integration": False,
            }
            session_prereg_digest = semantic_digest(session_preregistration)
            _write_json(session_root / "preregistration.json", {
                **session_preregistration,
                "preregistration_digest": session_prereg_digest})
            binding = session.bind_preregistration_digest(session_prereg_digest)
            _write_json(session_root / "session-binding.json",
                {**binding, "runtime_bundle": runtime_bundle,
                    "runtime_bundle_digest": runtime_digest})

            chunk_call_count = 0
            chunk_failed = False
            for block in chunk_blocks:
                suffix = block["block_id"].rsplit("-", 1)[1]
                directory = _filesystem_path(next(row["prompt_directory"]
                    for row in prep["blocks"]
                    if row["block_id"] == block["block_id"]))
                prefix = (directory / "common_prefix.txt").read_bytes()
                suffix_bytes = (directory / "common_suffix.txt").read_bytes()
                for arm in block["arm_order"]:
                    order_row = call_by_key[(block["block_id"], arm)]
                    arm_bytes = (directory / (arm + ".txt")).read_bytes()
                    prompt_text = (prefix + arm_bytes + suffix_bytes).decode(
                        "utf-8", errors="strict")
                    call_id = f"{order_row['sequence']:03d}-{suffix}-{arm}"
                    correlation_id = "typed-candidate-pilot-" + uuid.uuid4().hex[:20]
                    budget = LocalModelInvocationBudget(
                        max_input_chars=_MAX_INPUT_CHARS, max_output_chars=8_000,
                        max_new_tokens=_MAX_NEW_TOKENS,
                        timeout_seconds=_GENERATION_TIMEOUT_SECONDS,
                        max_calls_per_correlation=1)
                    guard_failures = []
                    if purpose not in session._allowed_purposes:
                        guard_failures.append("purpose")
                    if len(prompt_text) > session._max_input_chars:
                        guard_failures.append("prompt_length")
                    if budget.max_input_chars > session._max_input_chars:
                        guard_failures.append("input_budget")
                    if budget.max_output_chars > session._max_output_chars:
                        guard_failures.append("output_budget")
                    if budget.max_new_tokens > session._max_new_tokens:
                        guard_failures.append("generation_budget")
                    if budget.timeout_seconds > session._max_timeout_seconds:
                        guard_failures.append("timeout_budget")
                    if guard_failures:
                        raise ValueError("typed_representation_runner_session_budget_mismatch:" + ",".join(guard_failures))
                    request = session.build_request(
                        purpose=purpose,
                        prompt=prompt_text,
                        caller="sentientos_typed_candidate_representation_pilot",
                        correlation_id=correlation_id,
                        lifecycle_phase="experimental_target_evaluation",
                        expected_output_format="json",
                        structured_output_schema=output_schema,
                        budget=budget,
                        upstream_evidence={
                            "source_packet_digest": prereg["source_packet_digest"],
                            "candidate_digest": prereg["candidate_digest"],
                            "source_verification_audit_digest": prereg[
                                "source_verification_audit_digest"],
                            "cohort_preregistration_digest": prereg[
                                "preregistration_digest"],
                            "run_preregistration_digest": prereg_digest,
                            "prompt_preparation_digest": prep[
                                "preparation_digest"],
                            "prompt_audit_digest": block[
                                "prompt_audit_digest"],
                            "target_request_digest": block[
                                "target_request_digest"],
                        },
                        linkage={
                            "experiment_run_id": run_id,
                            "block_id": block["block_id"],
                            "target_task_digest": block["task_digest"],
                            "target_request_digest": block[
                                "target_request_digest"],
                            "representation_arm": arm,
                            "prompt_digest": order_row["prompt_digest"],
                            "prompt_audit_digest": block[
                                "prompt_audit_digest"],
                            "answer_keys_included": False,
                            "candidate_authority": False,
                            "resident_integration": False,
                        })
                    try:
                        receipt = session.invoke(request, persist=True,
                            include_output_in_receipt=True)
                    except Exception as exc:
                        failure = {
                            "sequence": order_row["sequence"],
                            "call_id": call_id,
                            "block_id": block["block_id"],
                            "arm": arm,
                            "status": "invocation_exception",
                            "error_code": type(exc).__name__,
                            "inference_attempted": True,
                        }
                        _write_json(run_root / (call_id + "-failure.json"), failure)
                        call_rows.append(failure)
                        chunk_failed = True
                        break
                    session.verify_persisted_invocation_receipt(
                        receipt.receipt_id, receipt.receipt_digest,
                        expected_request_id=request.request_id,
                        expected_request_digest=request.request_digest,
                        expected_active_model_identity=identity)
                    row = {
                        "sequence": order_row["sequence"],
                        "call_id": call_id,
                        "block_id": block["block_id"],
                        "arm": arm,
                        "task_digest": block["task_digest"],
                        "target_request_digest": block[
                            "target_request_digest"],
                        "prompt_digest": order_row["prompt_digest"],
                        "prompt_audit_digest": block["prompt_audit_digest"],
                        "request_id": request.request_id,
                        "request_digest": request.request_digest,
                        "receipt_id": receipt.receipt_id,
                        "receipt_digest": receipt.receipt_digest,
                        "receipt_status": receipt.status,
                        "output_digest": receipt.output_digest,
                        "output_size_bytes": receipt.output_size_bytes,
                        "output_truncated": receipt.output_truncated,
                        "fallback_occurred": receipt.fallback_occurred,
                        "latency_ms": receipt.latency_ms,
                        "candidate_authority": False,
                        "resident_integration": False,
                    }
                    _write_json(run_root / (call_id + "-call.json"), {
                        **row, "receipt": receipt.to_dict(
                            include_output=True)})
                    call_rows.append(row)
                    chunk_call_count += 1
                    if (receipt.status != "admitted_completed"
                            or receipt.output_truncated is not False
                            or receipt.fallback_occurred is not False):
                        chunk_failed = True
                        break
                if chunk_failed:
                    break
            chunk_results.append({
                "chunk_index": chunk_index,
                "session_id": session_id,
                "planned_call_count": len(chunk_blocks) * len(_ARMS),
                "completed_receipt_count": chunk_call_count,
                "status": "complete" if not chunk_failed else "retired_incomplete",
            })
            session.close()
            all_sessions.remove(session)
            if chunk_failed:
                break
        completed = (len(call_rows) == planned_call_count and all(
            row.get("receipt_status") == "admitted_completed"
            and row.get("fallback_occurred") is False
            and row.get("output_truncated") is False for row in call_rows))
        status = "all_28_fresh_block_calls_completed" if completed else \
            "pilot_inference_incomplete_no_retry"
        final_body = {
            "schema_version": "sentientos.typed_candidate_representation_pilot_run:v1",
            "status": status,
            "run_id": run_id,
            "run_preregistration_digest": prereg_digest,
            "model_identity": first_identity,
            "source_packet_digest": prereg["source_packet_digest"],
            "candidate_digest": prereg["candidate_digest"],
            "source_verification_audit_digest": prereg[
                "source_verification_audit_digest"],
            "cohort_preregistration_digest": prereg["preregistration_digest"],
            "prompt_preparation_digest": prep["preparation_digest"],
            "blocks": len(blocks),
            "arms": list(_ARMS),
        "planned_call_count": planned_call_count,
        "supersedes_incomplete_run_digest": prior_digest,
        "excluded_exposed_block_id": "typed-candidate-block-01",
            "call_receipts": call_rows,
            "session_chunks": chunk_results,
            "answer_keys_read": False,
            "scoring_performed": False,
            "candidate_authority": False,
            "resident_integration": False,
            "run_directory": str(run_root),
        }
        run_receipt = {**final_body,
            "run_digest": semantic_digest(final_body)}
        _write_json(run_root / "run-receipt.json", run_receipt)
        return {
            "status": status,
            "run_id": run_id,
            "run_digest": run_receipt["run_digest"],
            "planned_call_count": planned_call_count,
            "receipt_count": len(call_rows),
            "completed_count": sum(row.get("receipt_status") ==
                "admitted_completed" for row in call_rows),
            "scoring_performed": False,
            "run_directory": str(run_root),
        }
    finally:
        for session in reversed(all_sessions):
            session.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-root", type=Path, required=True)
    parser.add_argument("--prompt-root", type=Path, required=True)
    parser.add_argument("--audit-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--superseded-run-root", type=Path, required=True)
    parser.add_argument("--model-tag", default=_MODEL_TAG)
    parser.add_argument("--gpu-layers", type=int, default=99)
    parser.add_argument("--api-base", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    try:
        result = run(cohort_root=args.cohort_root,
            prompt_root=args.prompt_root, audit_root=args.audit_root,
            workspace=args.workspace, manifest_source=args.manifest,
            model_tag=args.model_tag, gpu_layers=args.gpu_layers,
            superseded_run_root=args.superseded_run_root,
            api_base=args.api_base)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "all_28_fresh_block_calls_completed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
