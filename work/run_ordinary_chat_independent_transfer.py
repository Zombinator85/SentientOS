"""Execute a frozen independent-transfer cohort through governed ordinary chat.

This file is an execution path only. It is never invoked by preflight/test code.
The CLI requires exact reviewed plan and owner-preflight file hashes before it
starts the pinned model server.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import stat
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from sentientos.canonical_memory import CanonicalMemoryStore
from sentientos.chat_service import PersistentConversationService
from sentientos.config import GenerationConfig, ModelCandidate, ModelConfig
from sentientos.conversation_session import ConversationSessionStore
from sentientos.developmental_companion_bridge import ResidentDevelopmentalCompanionBridge
from sentientos.governed_local_model_invocation import (
    GovernedLocalModelInvoker, validate_receipt,
)
from sentientos.local_model import LocalModel
from sentientos.local_model_authority import build_local_model_authority_map, digest_payload
from sentientos.rootless_experimental_local_model import (
    _resource_governed_kernel, _rootless_governance_custody,
)
from work.bind_ordinary_chat_independent_transfer_preflight import bind_preflight
from work.build_ordinary_chat_independent_transfer_plan import (
    _canonical_digest, current_repository_revision,
    validate_prior_exposure_inventory,
)
from work.capture_ordinary_chat_independent_transfer_preflight import (
    CAPTURE_SOURCE_FILES, _LoopbackLlamaTokenizer, _generation_settings,
    _question, build_trial_owner, capture_preflight,
)
from work.run_sibling_chat_recall import (
    BASE, VerifiedChat, get_api, model_server, read,
)


MODEL = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
MODEL_MANIFEST_SHA256 = (
    "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989")
GPU_LAYERS = 24
_HEX = re.compile(r"[0-9a-f]{64}")
MAX_REVIEWED_ARTIFACT_BYTES = 16 * 1024 * 1024


class TransferVerifiedChat(VerifiedChat):
    """Add the frozen response constraint before exact prompt verification."""

    output_constraint = None

    def generate(self, **kwargs):
        prompt = kwargs.get("prompt")
        if not isinstance(prompt, str) or not isinstance(self.output_constraint, str):
            raise ValueError("transfer response constraint is not configured")
        if "[RESPONSE_FORMAT_CONSTRAINT]" in prompt:
            raise ValueError("ordinary-chat prompt already contains the response constraint")
        kwargs = dict(kwargs)
        kwargs["prompt"] = prompt.rstrip() + "\n\n" + self.output_constraint
        return super().generate(**kwargs)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("independent_transfer_duplicate_json_key")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError("independent_transfer_nonstandard_json_constant:" + value)


def _finite_json_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("independent_transfer_nonfinite_json_number")
    return number


def _read_reviewed_artifact(path: Path) -> tuple[dict[str, Any], bytes]:
    """Read one bounded, stable, unambiguous plan or preflight JSON object."""
    try:
        path_metadata = path.lstat()
    except OSError as exc:
        raise ValueError("independent_transfer_reviewed_artifact_unavailable") from exc
    if (not stat.S_ISREG(path_metadata.st_mode)
            or path_metadata.st_nlink != 1
            or path_metadata.st_size > MAX_REVIEWED_ARTIFACT_BYTES):
        raise ValueError("independent_transfer_reviewed_artifact_not_bounded_regular")
    no_follow = getattr(os, "O_NOFOLLOW", None)
    if no_follow is None:
        raise ValueError("independent_transfer_reviewed_artifact_no_follow_unavailable")
    descriptor = os.open(path,
        os.O_RDONLY | no_follow | getattr(os, "O_NONBLOCK", 0))
    try:
        before = os.fstat(descriptor)
        if (not stat.S_ISREG(before.st_mode)
                or before.st_nlink != 1
                or before.st_size > MAX_REVIEWED_ARTIFACT_BYTES):
            raise ValueError("independent_transfer_reviewed_artifact_not_bounded_regular")
        chunks: list[bytes] = []
        remaining = MAX_REVIEWED_ARTIFACT_BYTES + 1
        while remaining:
            chunk = os.read(descriptor, min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        after = os.fstat(descriptor)
        if (len(raw) != before.st_size
                or len(raw) > MAX_REVIEWED_ARTIFACT_BYTES
                or after.st_dev != before.st_dev
                or after.st_ino != before.st_ino
                or after.st_size != before.st_size
                or after.st_mtime_ns != before.st_mtime_ns):
            raise ValueError("independent_transfer_reviewed_artifact_changed_during_read")
    finally:
        os.close(descriptor)
    try:
        value = json.loads(raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant,
            parse_float=_finite_json_float)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("independent_transfer_reviewed_artifact_invalid_json") from exc
    if not isinstance(value, dict):
        raise ValueError("independent_transfer_reviewed_artifact_object_required")
    return value, raw


def _paths_overlap(left: Path, right: Path) -> bool:
    return left == right or left in right.parents or right in left.parents


def _prepare_private_run_root(run_root: Path, repository_root: Path,
        cycle_paths: Sequence[Path]) -> Path:
    """Reserve owner-only output custody outside code and source evidence."""
    if os.name != "posix" or not hasattr(os, "getuid"):
        raise ValueError("independent_transfer_private_run_requires_posix")
    requested = Path(os.path.abspath(run_root))
    if (not requested.name or requested.name in {".", ".."}
            or requested.exists() or requested.is_symlink()):
        raise ValueError("independent_transfer_run_destination_must_be_new")
    try:
        parent = requested.parent.resolve(strict=True)
    except OSError as exc:
        raise ValueError("independent_transfer_run_parent_unavailable") from exc
    if (requested.parent != parent or not parent.is_dir()):
        raise ValueError("independent_transfer_run_parent_redirected_or_invalid")
    destination = parent / requested.name
    protected_roots = [repository_root.resolve(strict=True)]
    for cycle_path in cycle_paths:
        if cycle_path.is_symlink() or not cycle_path.is_dir():
            raise ValueError("independent_transfer_source_cycle_invalid")
        protected_roots.append(cycle_path.resolve(strict=True))
    if any(_paths_overlap(destination, protected)
            for protected in protected_roots):
        raise ValueError("independent_transfer_run_destination_overlaps_source")

    destination.mkdir(mode=0o700, exist_ok=False)
    try:
        destination.chmod(0o700)
        metadata = destination.lstat()
    except OSError as exc:
        raise ValueError("independent_transfer_private_run_root_unavailable") from exc
    if (not stat.S_ISDIR(metadata.st_mode)
            or metadata.st_uid != os.getuid()
            or stat.S_IMODE(metadata.st_mode) != 0o700):
        raise ValueError("independent_transfer_private_run_root_invalid")
    return destination


def _save_private_artifact(path: Path, data: Mapping[str, Any]) -> None:
    """Exclusively write JSON beneath the owner-only run directory."""
    descriptor = os.open(path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as out:
            descriptor = -1
            json.dump(data, out, indent=2, sort_keys=True, allow_nan=False)
            out.write("\n")
    finally:
        if descriptor >= 0:
            os.close(descriptor)


def _source_hashes(repository_root: Path) -> dict[str, str]:
    return {name: _sha256((repository_root / name).read_bytes())
        for name in CAPTURE_SOURCE_FILES}


def _validate_tokenization_receipt(plan: Mapping[str, Any],
        preflight: Mapping[str, Any], captures: Sequence[Mapping[str, Any]]) -> str:
    """Verify token counts against the exact prompt and tokenizer identity pins."""
    receipt = preflight.get("tokenization_receipt")
    if not isinstance(receipt, Mapping):
        raise ValueError("frozen preflight requires exact token counts")
    body = dict(receipt)
    recorded_digest = body.pop("receipt_digest", None)
    service = receipt.get("service_identity")
    required_receipt_keys = {
        "schema", "backend", "endpoint", "service_identity",
        "template_digest", "model_blob_sha256", "prompt_renderer",
        "chat_history_format", "service_identity_attestation",
        "model_identity_attestation", "counts", "receipt_digest",
    }
    required_service_keys = {
        "schema", "pid", "server_executable_sha256", "server_version",
        "model_blob_sha256", "model_manifest_sha256", "template_digest",
        "host", "port", "gpu_layers", "cpu_threads", "command_line_sha256",
    }
    if (set(receipt) != required_receipt_keys
            or receipt.get("schema")
                != "sentientos.ordinary_chat_prompt_tokenization_receipt:v1"
            or receipt.get("backend")
                != _LoopbackLlamaTokenizer.backend
            or not isinstance(service, Mapping)
            or set(service) != required_service_keys
            or service.get("schema")
                != "sentientos.cpu_llama_tokenizer_process_snapshot:v1"
            or service.get("server_executable_sha256")
                != _LoopbackLlamaTokenizer.server_executable_sha256
            or service.get("model_blob_sha256")
                != _LoopbackLlamaTokenizer.model_blob_sha256
            or service.get("template_digest")
                != _LoopbackLlamaTokenizer.template_digest
            or service.get("model_manifest_sha256")
                != preflight.get("source_model_content_sha256", "").removeprefix("sha256:")
            or service.get("host") != "127.0.0.1"
            or type(service.get("port")) is not int
            or not 1 <= service["port"] <= 65535
            or receipt.get("endpoint")
                != f"http://127.0.0.1:{service['port']}/tokenize"
            or type(service.get("gpu_layers")) is not int
            or service["gpu_layers"] != 0
            or type(service.get("cpu_threads")) is not int
            or service["cpu_threads"] != 1
            or service.get("server_version")
                != "1.1.1-dev (build 13016, commit fac2b1567)"
            or type(service.get("pid")) is not int or service["pid"] <= 0
            or not isinstance(service.get("command_line_sha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}", service["command_line_sha256"]) is None
            or receipt.get("template_digest")
                != _LoopbackLlamaTokenizer.template_digest
            or receipt.get("model_blob_sha256")
                != _LoopbackLlamaTokenizer.model_blob_sha256
            or receipt.get("prompt_renderer")
                != "ollama_hermes_single_system_user_v1"
            or receipt.get("chat_history_format") != "serialized"
            or receipt.get("service_identity_attestation")
                != "external_pre_post_capture_process_snapshot_not_self_authenticated"
            or receipt.get("model_identity_attestation")
                != "pinned_manifest_model_blob_and_template_matches_external_snapshot"
            or not isinstance(receipt.get("counts"), list)
            or len(receipt["counts"]) != len(captures)
            or not isinstance(recorded_digest, str)
            or recorded_digest != _canonical_digest(body)):
        raise ValueError("tokenization receipt or tokenizer identity is invalid")
    expected_count_keys = {
        "task_id", "session", "arm", "prompt_sha256", "prompt_utf8_bytes",
        "rendered_prompt_sha256", "rendered_prompt_utf8_bytes", "token_count",
    }
    context = preflight.get("capture_binding", {}).get("context_window_tokens")
    generation = captures[0].get("generation_config") if captures else None
    reserve = generation.get("max_new_tokens") if isinstance(generation, Mapping) else None
    if type(context) is not int or type(reserve) is not int or reserve <= 0:
        raise ValueError("tokenization context reserve is unavailable")
    for row, capture in zip(receipt["counts"], captures, strict=True):
        if (not isinstance(row, Mapping) or set(row) != expected_count_keys
                or any(row.get(key) != capture.get(key) for key in (
                    "task_id", "session", "arm", "prompt_sha256",
                    "prompt_utf8_bytes"))
                or row.get("token_count")
                    != capture.get("prompt_token_count")
                or type(row.get("rendered_prompt_utf8_bytes")) is not int
                or row["rendered_prompt_utf8_bytes"] <= 0
                or not isinstance(row.get("rendered_prompt_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    row["rendered_prompt_sha256"]) is None
                or type(row.get("token_count")) is not int
                or row["token_count"] <= 0
                or row["token_count"] + reserve > context):
            raise ValueError("tokenization count does not bind a fitting prompt")
    return recorded_digest


def validate_frozen_artifacts(plan: Mapping[str, Any], preflight: Mapping[str, Any],
        plan_bytes: bytes, preflight_bytes: bytes, *,
        expected_plan_sha256: str, expected_preflight_sha256: str,
        repository_root: Path) -> dict[str, Any]:
    """Check reviewed hashes, current code, and all preflight prompt bindings."""
    if (not _HEX.fullmatch(expected_plan_sha256)
            or not _HEX.fullmatch(expected_preflight_sha256)
            or _sha256(plan_bytes) != expected_plan_sha256
            or _sha256(preflight_bytes) != expected_preflight_sha256):
        raise ValueError("reviewed plan or owner-preflight file hash does not match")
    validate_prior_exposure_inventory(dict(plan), require_supplied=True)
    exposure_manifest = plan.get("prior_exposure_source_manifest")
    if (not isinstance(exposure_manifest, Mapping)
            or exposure_manifest.get("repository_revision")
                != current_repository_revision(repository_root)):
        raise ValueError("published exposure inventory is stale for this checkout")
    if (preflight.get("schema")
            != "sentientos.ordinary_chat_independent_transfer_owner_preflight:v2"
            or preflight.get("status") != "owner_prompts_captured_no_inference"
            or preflight.get("inference_performed") is not False
            or preflight.get("plan_digest") != _canonical_digest(dict(plan))
            or preflight.get("prior_exposure_inputs_digest")
                != plan.get("prior_exposure_inputs_digest")
            or preflight.get("prior_exposure_inventory_status")
                != plan.get("prior_exposure_inventory_status")
            or preflight.get("prior_exposure_source_manifest_digest")
                != plan.get("prior_exposure_source_manifest_digest")
            or plan.get("inference_performed") is not False):
        raise ValueError("owner preflight does not bind this inference-free plan")
    expected_sources = _source_hashes(repository_root)
    if preflight.get("capture_source_sha256") != expected_sources:
        raise ValueError("capture or execution source code changed after preflight")
    captures = preflight.get("captures")
    if not isinstance(captures, list):
        raise ValueError("preflight captures are missing")
    binding = bind_preflight(plan, captures)
    if binding != preflight.get("capture_binding"):
        raise ValueError("saved capture binding differs from current preflight validation")
    tokenization_receipt_digest = _validate_tokenization_receipt(
        plan, preflight, captures)
    return {
        "plan_file_sha256": expected_plan_sha256,
        "preflight_file_sha256": expected_preflight_sha256,
        "plan_digest": _canonical_digest(dict(plan)),
        "owner_preflight_digest": _canonical_digest(dict(preflight)),
        "capture_count": len(captures),
        "capture_source_sha256": expected_sources,
        "tokenization_receipt_digest": tokenization_receipt_digest,
    }


def _validate_pinned_model_identity(identity: Mapping[str, Any]) -> None:
    """Fail before creating a run or starting Ollama if the reviewed identity
    cannot match this runner's pinned Hermes artifact.
    """
    if (not isinstance(identity, Mapping)
            or identity.get("model_content_sha256") != MODEL_MANIFEST_SHA256):
        raise ValueError("reviewed model content digest does not match pinned Hermes manifest")


def run_frozen_cohort(plan_path: Path, preflight_path: Path,
        cycle_paths: Sequence[Path], install: Path, models: Path, run_root: Path, *,
        expected_plan_sha256: str, expected_preflight_sha256: str,
        gpu_layers: int) -> dict[str, Any]:
    if os.name != "posix" or not hasattr(os, "getuid"):
        raise ValueError("independent_transfer_private_run_requires_posix")
    if type(gpu_layers) is not int or not 1 <= gpu_layers <= 128:
        raise ValueError("Hermes execution requires 1 through 128 requested GPU layers")
    plan, plan_bytes = _read_reviewed_artifact(plan_path)
    preflight, preflight_bytes = _read_reviewed_artifact(preflight_path)
    repository_root = REPOSITORY_ROOT
    frozen = validate_frozen_artifacts(plan, preflight, plan_bytes, preflight_bytes,
        expected_plan_sha256=expected_plan_sha256,
        expected_preflight_sha256=expected_preflight_sha256,
        repository_root=repository_root)
    identity = preflight["captures"][0]["active_model_identity"]
    generation_values = preflight["captures"][0]["generation_config"]
    context_window = preflight["capture_binding"]["context_window_tokens"]
    prompt_char_limit = preflight["capture_binding"]["prompt_char_limit"]
    generation, seed = _generation_settings(generation_values)
    _validate_pinned_model_identity(identity)
    run_root = _prepare_private_run_root(run_root, repository_root, cycle_paths)
    _save_private_artifact(run_root / "plan.json", dict(plan))
    _save_private_artifact(run_root / "owner-preflight.json", dict(preflight))
    _save_private_artifact(run_root / "frozen-input-binding.json", frozen)

    # Rebuild every source owner and recapture all prompts before any model server starts.
    capture_root = run_root / "source-revalidation"
    fresh = capture_preflight(plan, cycle_paths, capture_root,
        model_identity=identity, generation_config=generation_values,
        context_window_tokens=context_window, prompt_char_limit=prompt_char_limit)
    reviewed_prompt_hashes = [(row.get("task_id"), row.get("session"),
        row.get("arm"), row.get("prompt_sha256")) for row in preflight["captures"]]
    fresh_prompt_hashes = [(row.get("task_id"), row.get("session"),
        row.get("arm"), row.get("prompt_sha256")) for row in fresh["captures"]]
    if (fresh_prompt_hashes != reviewed_prompt_hashes
            or fresh.get("capture_binding") != preflight.get("capture_binding")
            or fresh.get("capture_source_sha256") != preflight.get("capture_source_sha256")
            or fresh.get("source_claim_bundle_digest")
                != preflight.get("source_claim_bundle_digest")):
        raise ValueError("fresh resident-owner preflight differs from the reviewed capture")
    if (not isinstance(plan.get("prior_exposure_source_manifest"), Mapping)
            or plan["prior_exposure_source_manifest"].get("repository_revision")
                != current_repository_revision(repository_root)):
        raise ValueError("published exposure inventory changed before inference")
    _save_private_artifact(run_root / "pre-inference-revalidation.json", {
        "schema": "sentientos.ordinary_chat_independent_transfer_revalidation:v1",
        "status": "matched_reviewed_preflight_no_inference",
        "fresh_capture_binding_digest": _canonical_digest(fresh["capture_binding"]),
        "fresh_source_claim_bundle_digest": fresh["source_claim_bundle_digest"],
        "tokenization_receipt_digest": frozen["tokenization_receipt_digest"],
        "inference_performed": False,
    })

    trials: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    validated_receipts: list[dict[str, str]] = []
    with model_server(install, models, run_root, MODEL, MODEL_MANIFEST_SHA256) as (
            manifest, server_version), _rootless_governance_custody(run_root):
        options = {
            "api_base": BASE, "model": MODEL,
            "manifest_sha256": MODEL_MANIFEST_SHA256,
            "num_gpu": gpu_layers, "num_thread": 2,
            "timeout_seconds": 120, "seed": seed,
            "think": False, "keep_alive": "5m",
        }
        config = ModelConfig([ModelCandidate(manifest, "ollama", MODEL, options)],
            max_context_tokens=context_window, generation=generation)
        authority = build_local_model_authority_map(config, allowed_roots=[manifest.parent])
        model = LocalModel.load_candidate(0, config=config)
        actual_identity = model.active_identity.to_dict()
        if actual_identity != identity:
            raise ValueError("loaded model identity differs from the reviewed preflight")
        if not authority.record_for_active_identity(model.active_identity, "local_user_chat"):
            raise ValueError("pinned Hermes identity is not eligible for ordinary chat")
        inference = TransferVerifiedChat(GovernedLocalModelInvoker(
            model=model, authority_map=authority,
            kernel=_resource_governed_kernel(run_root),
            runtime_root=run_root / "inference-custody"))
        inference.capture_only = False
        inference.output_constraint = plan["output_constraint"]

        capture_by_trial = {(row["task_id"], row["session"], row["arm"]): row
            for row in preflight["captures"]}
        cycles_by_task = {task["task_id"]: cycle_paths[index]
            for index, task in enumerate(plan["tasks"])}
        for index, trial in enumerate(plan["trial_order"]):
            key = (trial["task_id"], trial["session"], trial["arm"])
            capture = capture_by_trial[key]
            probes = capture["probe_inputs"]
            question = _question(probes)
            trial_root = run_root / "trials" / f"{index:02d}-{trial['task_id']}-{trial['session']}-{trial['arm']}"
            trial_root.mkdir(parents=True, exist_ok=False)
            owner = build_trial_owner(trial["task_id"], trial["arm"],
                cycles_by_task[trial["task_id"]], capture_root, trial_root)
            owner_state = owner.ordinary_chat_developmental_history_state_snapshot()
            inference.frozen_hash = capture["prompt_sha256"]
            inference.receipt = None
            service = PersistentConversationService(inference=inference,
                inference_timeout_seconds=options["timeout_seconds"],
                session_store=ConversationSessionStore(trial_root / "sessions"),
                memory_store=CanonicalMemoryStore(trial_root / "memory"),
                resident_cognition_bridge=ResidentDevelopmentalCompanionBridge(
                    owner, cognition_available=lambda: False))
            session_id = service.create_session()
            try:
                delivered = service.chat(question, session_id=session_id,
                    request_id=f"independent-transfer-{trial['task_id']}-{trial['session']}-{trial['arm']}").response
            except Exception as error:
                receipt = inference.receipt
                failures.append({**trial, "trial_index": index,
                    "exception_type": type(error).__name__, "exception": str(error),
                    "receipt_id": getattr(receipt, "receipt_id", None),
                    "receipt_digest": getattr(receipt, "receipt_digest", None)})
                _save_private_artifact(trial_root / "failure.json", failures[-1])
                break

            receipt = inference.receipt
            if receipt is None:
                failures.append({**trial, "trial_index": index,
                    "exception_type": "MissingGovernedReceipt",
                    "exception": "invocation returned without a governed output receipt"})
                _save_private_artifact(trial_root / "failure.json", failures[-1])
                break
            receipt_path = run_root / "inference-custody" / "receipts" / (receipt.receipt_id + ".json")
            disk = read(receipt_path)
            prompt_digest = capture["invocation_prompt_digest"]
            valid, reasons = validate_receipt(disk)
            if (not valid or disk.get("receipt_digest") != receipt.receipt_digest
                    or disk.get("request", {}).get("active_model_identity") != identity
                    or disk.get("request", {}).get("prompt_digest") != prompt_digest
                    or disk.get("output_digest") != digest_payload({"output": receipt.output_text})
                    or disk.get("status") != "admitted_completed"
                    or receipt.fallback_occurred or disk.get("fallback_occurred") is not False
                    or owner.ordinary_chat_developmental_history_state_snapshot() != owner_state):
                failures.append({**trial, "trial_index": index,
                    "exception_type": "GovernedReceiptBindingError",
                    "exception": ",".join(reasons) or "receipt, prompt, model, or owner-state binding failed",
                    "receipt_id": receipt.receipt_id, "receipt_digest": receipt.receipt_digest})
                _save_private_artifact(trial_root / "failure.json", failures[-1])
                break
            placement = get_api("ps")["models"]
            if (len(placement) != 1 or placement[0].get("digest") != MODEL_MANIFEST_SHA256
                    or (gpu_layers and placement[0].get("size_vram", 0) <= 0)):
                raise ValueError("the pinned model was not the sole resident inference artifact")
            trial_row = {**trial, "trial_index": index,
                "raw_output": receipt.output_text,
                "prompt_sha256": capture["prompt_sha256"],
                "invocation_prompt_digest": prompt_digest,
                "receipt_id": receipt.receipt_id,
                "receipt_digest": receipt.receipt_digest,
                "active_model_identity": actual_identity,
                "session_id": session_id,
            }
            _save_private_artifact(trial_root / "result.json", trial_row)
            trials.append(trial_row)
            validated_receipts.append({"receipt_id": receipt.receipt_id,
                "receipt_digest": receipt.receipt_digest})
        run = {
            "schema": "sentientos.ordinary_chat_independent_transfer_run:v1",
            "plan_digest": _canonical_digest(plan),
            "owner_preflight_digest": _canonical_digest(preflight),
            "invocation_receipt_validation_digest": _canonical_digest(validated_receipts),
            "inference_performed": bool(trials or failures),
            "model_identity": actual_identity,
            "model_manifest_sha256": MODEL_MANIFEST_SHA256,
            "ollama_version": server_version,
            "generation_config": generation_values,
            "context_window_tokens": context_window,
            "gpu_layers": gpu_layers,
            "trials": trials,
            "failures": failures,
            "execution_evidence_posture": "governed_receipts_individually_validated",
            "learning_established": False,
        }
        _save_private_artifact(run_root / "run.json", run)
    return run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("owner_preflight", type=Path)
    parser.add_argument("install", type=Path)
    parser.add_argument("models", type=Path)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("cycles", nargs=3, type=Path)
    parser.add_argument("--expected-plan-sha256", required=True)
    parser.add_argument("--expected-preflight-sha256", required=True)
    parser.add_argument("--gpu-layers", type=int, required=True)
    args = parser.parse_args()
    run_frozen_cohort(args.plan, args.owner_preflight, args.cycles,
        args.install, args.models, args.run_directory,
        expected_plan_sha256=args.expected_plan_sha256,
        expected_preflight_sha256=args.expected_preflight_sha256,
        gpu_layers=args.gpu_layers)


if __name__ == "__main__":
    main()
