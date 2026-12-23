"""Rootless governed runner for frozen actionability diagnostic packets."""
from __future__ import annotations

import ipaddress
import json
import os
import re
from copy import deepcopy
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model import _ollama_manifest_identity
from sentientos.local_model_authority import (
    ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE, digest_payload,
)
from sentientos.local_runtime_provisioning import semantic_digest
from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
from sentientos.rootless_experimental_ollama_epistemic_session import (
    ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS,
    ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
    RootlessExperimentalOllamaEpistemicSession,
    rootless_process_instance_digest,
)
from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
from work.actionability_diagnostic_scoring import (
    ActionabilityGovernedModelInvoker, ActionabilityScoringError,
    rebuild_actionability_condition_request,
    verify_actionability_candidate_preparation, _digest,
)
from sentientos.governed_local_model_invocation import validate_receipt


def _private_directory(path: Path, *, create: bool) -> Path:
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=False)
        os.chmod(path, 0o700)
    if path.is_symlink() or not path.is_dir():
        raise ActionabilityScoringError(
            "actionability_runner_private_directory_invalid")
    try:
        path.resolve(strict=True).relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    except (OSError, ValueError) as exc:
        raise ActionabilityScoringError(
            "actionability_runner_private_directory_outside_root") from exc
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise ActionabilityScoringError(
            "actionability_runner_private_directory_not_private")
    return path.resolve(strict=True)


def _validate_api_base(api_base: str) -> str:
    parsed = urllib.parse.urlsplit(api_base)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
        port = parsed.port
    except ValueError as exc:
        raise ActionabilityScoringError(
            "actionability_runner_endpoint_invalid") from exc
    if (parsed.scheme != "http" or not address.is_loopback
            or port != 11434 or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise ActionabilityScoringError(
            "actionability_runner_endpoint_invalid")
    return f"http://{address}:{port}"


def prepare_rootless_actionability_invokers(*, packet: Mapping[str, Any],
        runtime_root: Path, model_manifest_path: Path, model_name: str,
        api_base: str, gpu_layers: int = 32,
        max_context_tokens: int = 8192,
        max_new_tokens: int = ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
        preserved_requests_by_context: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None,
        preserved_receipts_by_context: Mapping[str, Mapping[str, Mapping[str, Any]]] | None = None
        ) -> tuple[dict[str, ActionabilityGovernedModelInvoker],
            dict[str, RootlessExperimentalOllamaEpistemicSession],
            dict[str, Any], dict[str, Any]]:
    """Build and verify the two bounded invokers without model inference."""
    if (not isinstance(packet, Mapping)
            or not isinstance(packet.get("plan"), Mapping)
            or not isinstance(packet.get("contexts"), Mapping)
            or len(packet["contexts"]) != 2
            or packet.get("inference_performed") is not False
            or type(gpu_layers) is not int or not 0 <= gpu_layers <= 128
            or max_context_tokens != 8192
            or max_new_tokens != ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS):
        raise ActionabilityScoringError(
            "actionability_runner_packet_or_budget_invalid")
    api_base = _validate_api_base(api_base)
    preserved_requests_by_context = (preserved_requests_by_context or {})
    preserved_receipts_by_context = (preserved_receipts_by_context or {})
    if (not isinstance(preserved_requests_by_context, Mapping)
            or not isinstance(preserved_receipts_by_context, Mapping)
            or set(preserved_requests_by_context) - set(packet["contexts"])
            or set(preserved_receipts_by_context) - set(packet["contexts"])):
        raise ActionabilityScoringError(
            "actionability_runner_preserved_evidence_roster_invalid")
    manifest = Path(model_manifest_path)
    if manifest.is_symlink() or not manifest.is_file():
        raise ActionabilityScoringError(
            "actionability_runner_model_manifest_invalid")
    manifest_digest = _ollama_manifest_identity(manifest.resolve(strict=True))[0]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(urllib.request.Request(api_base + "/api/version"),
                timeout=5) as response:
            version = str(json.loads(response.read(4096).decode("utf-8")).get(
                "version", "unknown"))
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_runner_runtime_unavailable") from exc
    runtime = {"backend": "ollama-loopback", "api_base": api_base,
        "version": version, "model_manifest_digest": manifest_digest,
        "runtime_attestation": "local_observation_only"}
    runtime_digest = semantic_digest(runtime)
    experiment_root = EXPERIMENT_ROOT.resolve(strict=True)
    parent = _private_directory(Path(runtime_root), create=True)
    parent.relative_to(experiment_root)
    context_invokers: dict[str, ActionabilityGovernedModelInvoker] = {}
    sessions: dict[str, RootlessExperimentalOllamaEpistemicSession] = {}
    request_digests: dict[str, list[str]] = {}
    rebound_contexts: dict[str, Any] = {}
    old_request_digests: dict[str, list[str]] = {}
    new_request_digests: dict[str, list[str]] = {}
    expected_identity_digests: set[str] = set()
    process_digest = rootless_process_instance_digest()
    try:
        for context_id, context in packet["contexts"].items():
            if (not isinstance(context_id, str)
                    or not isinstance(context, Mapping)
                    or not isinstance(context.get("preparation"), Mapping)):
                raise ActionabilityScoringError(
                    "actionability_runner_context_invalid")
            preparation = context["preparation"]
            target_identity_digest = preparation.get(
                "target_model_identity_digest")
            if (not isinstance(target_identity_digest, str)
                    or not target_identity_digest.startswith("sha256:")):
                raise ActionabilityScoringError(
                    "actionability_runner_model_binding_missing")
            session_root = parent / context_id
            session_root.mkdir(mode=0o700, exist_ok=False)
            os.chmod(session_root, 0o700)
            run_id = "rootless-cognition-cycle-" + uuid.uuid4().hex[:20]
            binding = {
                "schema_version": "sentientos.rootless_experimental_cognition_session:v2",
                "session_id": "rootless-cognition-session-" + uuid.uuid4().hex[:24],
                "run_id": run_id,
                "preregistration_digest": "0" * 64,
                "model_manifest_digest": manifest_digest,
                "runtime_bundle_digest": runtime_digest,
                "active_model_identity_digest": "0" * 64,
                "purpose": ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
                "production_authority": False,
                "eligible_as_production_serving_evidence": False,
                "process_instance_digest": process_digest,
            }
            session = RootlessExperimentalOllamaEpistemicSession(
                model_manifest_path=manifest.resolve(strict=True),
                model_name=model_name, root=session_root,
                session_binding=binding, developmental_cycle=True,
                gpu_layers=gpu_layers,
                max_context_tokens=max_context_tokens,
                max_input_chars=ROOTLESS_DEVELOPMENTAL_MAX_INPUT_CHARS,
                max_new_tokens=max_new_tokens, ollama_api_base=api_base)
            sessions[context_id] = session
            session.runtime_root.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.chmod(session.runtime_root, 0o700)
            identity = dict(session.active_model_identity)
            identity_digest = "sha256:" + digest_payload(identity)
            if identity_digest != target_identity_digest:
                session.close()
                raise ActionabilityScoringError(
                    "actionability_runner_target_model_identity_mismatch")
            condition_order = preparation.get("condition_order")
            condition_rows = preparation.get("conditions")
            if (not isinstance(condition_order, list)
                    or len(condition_order) != 4
                    or not isinstance(condition_rows, Mapping)):
                session.close()
                raise ActionabilityScoringError(
                    "actionability_runner_condition_roster_invalid")
            # Authority-map observations are timestamped, so a fresh governed
            # session necessarily has a new request envelope. Preserve each
            # frozen prompt and task linkage while rebinding only that envelope.
            rebound_preparation = deepcopy(dict(preparation))
            old_digests: list[str] = []
            new_digests: list[str] = []
            expected_requests: list[Mapping[str, Any]] = []
            preserved_conditions = preserved_requests_by_context.get(
                context_id, {})
            preserved_receipts = preserved_receipts_by_context.get(
                context_id, {})
            if (not isinstance(preserved_conditions, Mapping)
                    or not isinstance(preserved_receipts, Mapping)
                    or set(preserved_conditions) != set(preserved_receipts)
                    or set(preserved_conditions) - set(condition_order)):
                session.close()
                raise ActionabilityScoringError(
                    "actionability_runner_preserved_evidence_invalid")
            for condition in condition_order:
                row = rebound_preparation["conditions"].get(condition)
                original = preparation["conditions"].get(condition)
                if not isinstance(row, dict) or not isinstance(original, Mapping):
                    session.close()
                    raise ActionabilityScoringError(
                        "actionability_runner_request_roster_invalid")
                old = original.get("request")
                if not isinstance(old, Mapping):
                    session.close()
                    raise ActionabilityScoringError(
                        "actionability_runner_request_roster_invalid")
                preserved = preserved_conditions.get(condition)
                if preserved is not None:
                    receipt = preserved_receipts.get(condition)
                    if (not isinstance(preserved, Mapping)
                            or dict(preserved) != dict(old)
                            or not isinstance(receipt, Mapping)
                            or receipt.get("request") != dict(preserved)
                            or receipt.get("active_model_identity") not in (None, identity)
                            or receipt.get("request", {}).get(
                                "active_model_identity") != identity
                            or receipt.get("request", {}).get(
                                "prompt_digest") != row.get(
                                    "prompt_digest", "").removeprefix(
                                        "sha256:")):
                        session.close()
                        raise ActionabilityScoringError(
                            "actionability_runner_preserved_receipt_binding_invalid")
                    valid, _reasons = validate_receipt(receipt)
                    if (valid is not True
                            or receipt.get("status") != "admitted_completed"
                            or receipt.get("fallback_occurred") is not False
                            or receipt.get("output_truncated") is not False
                            or not isinstance(receipt.get("output_text"), str)
                            or not isinstance(receipt.get("effects"), Mapping)
                            or receipt["effects"].get(
                                "local_model_inference") is not True):
                        session.close()
                        raise ActionabilityScoringError(
                            "actionability_runner_preserved_receipt_invalid")
                    row["request"] = dict(preserved)
                    row["request_digest"] = "sha256:" + preserved[
                        "request_digest"]
                    rebound_preparation["condition_request_digests"][
                        condition] = row["request_digest"]
                    old_digests.append(old["request_digest"])
                    new_digests.append(row["request_digest"])
                    expected_requests.append(dict(preserved))
                    receipt_id = receipt.get("receipt_id")
                    receipt_digest = receipt.get("receipt_digest")
                    if (not isinstance(receipt_id, str)
                            or not re.fullmatch(r"lmrec-[0-9a-f]{24}", receipt_id)
                            or not isinstance(receipt_digest, str)
                            or len(receipt_digest) != 64):
                        session.close()
                        raise ActionabilityScoringError(
                            "actionability_runner_preserved_receipt_identity_invalid")
                    receipt_dir = session.runtime_root / "receipts"
                    receipt_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
                    os.chmod(receipt_dir, 0o700)
                    receipt_path = receipt_dir / f"{receipt_id}.json"
                    receipt_bytes = (json.dumps(dict(receipt), sort_keys=True,
                        indent=2, ensure_ascii=True) + "\n").encode("utf-8")
                    if receipt_path.exists() or receipt_path.is_symlink():
                        session.close()
                        raise ActionabilityScoringError(
                            "actionability_runner_preserved_receipt_collision")
                    flags = (os.O_WRONLY | os.O_CREAT | os.O_EXCL
                        | getattr(os, "O_NOFOLLOW", 0))
                    fd = os.open(receipt_path, flags, 0o600)
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(receipt_bytes)
                        stream.flush()
                        os.fsync(stream.fileno())
                    continue
                try:
                    rebuilt = session.invoker.build_request(
                        purpose=old.get("purpose"), prompt=original.get("prompt"),
                        caller=old.get("caller"),
                        correlation_id=old.get("correlation_id"),
                        lifecycle_phase=old.get("lifecycle_phase"),
                        expected_output_format=old.get("expected_output_format"),
                        budget=LocalModelInvocationBudget(**dict(old["budget"])),
                        upstream_evidence=old.get("upstream_evidence"),
                        linkage=old.get("linkage"),
                        structured_output_schema=old.get("structured_output_schema"))
                except (KeyError, TypeError, ValueError) as exc:
                    session.close()
                    raise ActionabilityScoringError(
                        "actionability_runner_request_rebind_failed") from exc
                payload = rebuilt.to_receipt_request_dict()
                if (payload.get("prompt_digest") != old.get("prompt_digest")
                        or payload.get("active_model_identity") != identity
                        or payload.get("model_id") != old.get("model_id")
                        or payload.get("purpose") != old.get("purpose")
                        or payload.get("caller") != old.get("caller")
                        or payload.get("correlation_id") != old.get("correlation_id")
                        or payload.get("lifecycle_phase") != old.get("lifecycle_phase")
                        or payload.get("expected_output_format") != old.get("expected_output_format")
                        or payload.get("budget") != old.get("budget")
                        or payload.get("upstream_evidence") != old.get("upstream_evidence")
                        or payload.get("linkage") != old.get("linkage")
                        or payload.get("structured_output_schema") != old.get("structured_output_schema")):
                    session.close()
                    raise ActionabilityScoringError(
                        "actionability_runner_request_semantics_changed")
                row["request"] = payload
                row["request_digest"] = "sha256:" + payload["request_digest"]
                rebound_preparation["condition_request_digests"][condition] = row[
                    "request_digest"]
                old_digests.append(old["request_digest"])
                new_digests.append(row["request_digest"])
                expected_requests.append(payload)
            semantic_preparation = {key: value for key, value in
                rebound_preparation.items() if key != "preparation_digest"}
            rebound_preparation["preparation_digest"] = _digest(semantic_preparation)
            verify_actionability_candidate_preparation(rebound_preparation,
                expected_owner_pair_preview_digest=context[
                    "expected_owner_pair_preview_digest"],
                expected_task_digest=context["expected_task_digest"])
            rebound_context = dict(context)
            rebound_context["preparation"] = rebound_preparation
            case_set = deepcopy(dict(context["case_set"]))
            case_set["preparation_digest"] = rebound_preparation["preparation_digest"]
            case_semantic = {key: value for key, value in case_set.items()
                if key != "case_set_digest"}
            case_set["case_set_digest"] = _digest(case_semantic)
            rebound_context["case_set"] = case_set
            rebound_contexts[context_id] = rebound_context
            old_request_digests[context_id] = old_digests
            new_request_digests[context_id] = new_digests
            if len(expected_requests) != 4 or any(
                    not isinstance(row, Mapping) for row in expected_requests):
                session.close()
                raise ActionabilityScoringError(
                    "actionability_runner_request_roster_invalid")
            adapter = ActionabilityGovernedModelInvoker(
                invoker=session.invoker,
                runtime_root=session.runtime_root,
                active_model_identity=identity,
                expected_requests=expected_requests)
            # Rebuild and compare every frozen request before any condition can
            # be claimed.  The underlying governed invoker is never invoked here.
            for condition in condition_order:
                if condition in preserved_conditions:
                    preserved = preserved_conditions[condition]
                    receipt = preserved_receipts[condition]
                    verified = adapter.verify_persisted_invocation_receipt(
                        receipt["receipt_id"], receipt["receipt_digest"],
                        expected_request_id=preserved["request_id"],
                        expected_request_digest=preserved["request_digest"],
                        expected_active_model_identity=identity)
                    if verified != dict(receipt):
                        session.close()
                        raise ActionabilityScoringError(
                            "actionability_runner_preserved_receipt_copy_mismatch")
                    continue
                request = rebuild_actionability_condition_request(
                    preparation=rebound_preparation, condition_id=condition,
                    expected_owner_pair_preview_digest=context[
                        "expected_owner_pair_preview_digest"],
                    expected_task_digest=context["expected_task_digest"],
                    invoker=adapter)
                if request.to_receipt_request_dict() != rebound_preparation[
                        "conditions"][
                        condition]["request"]:
                    session.close()
                    raise ActionabilityScoringError(
                        "actionability_runner_frozen_request_mismatch")
            context_invokers[context_id] = adapter
            request_digests[context_id] = [row["request_digest"]
                for row in expected_requests]
            expected_identity_digests.add(identity_digest)
        if len(expected_identity_digests) != 1:
            raise ActionabilityScoringError(
                "actionability_runner_context_model_identity_disagreement")
        attestation = {
            "schema_version": "sentientos.actionability_rootless_runner_preflight:v1",
            "packet_digest": packet.get("packet_digest"),
            "context_count": len(context_invokers),
            "request_count": sum(map(len, request_digests.values())),
            "request_digests_by_context": request_digests,
            "source_request_digests_by_context": old_request_digests,
            "rebound_request_digests_by_context": new_request_digests,
            "preserved_condition_count": sum(map(len,
                preserved_requests_by_context.values())),
            "preserved_receipt_ids": sorted(receipt["receipt_id"]
                for rows in preserved_receipts_by_context.values()
                for receipt in rows.values()),
            "target_model_identity_digest": next(iter(expected_identity_digests)),
            "model_manifest_digest": manifest_digest,
            "runtime_bundle_digest": runtime_digest,
            "gpu_layers": gpu_layers,
            "model_invoked": False,
            "local_model_adapter_initialized": True,
            "source_history_mutated": False,
            "answer_values_read": False,
            "learning_established": False,
        }
        attestation["preflight_digest"] = "sha256:" + digest_payload(attestation)
        return context_invokers, sessions, attestation, rebound_contexts
    except Exception:
        for session in sessions.values():
            try:
                session.close()
            except Exception:
                pass
        raise
