"""Prepare, run, and score a private experience-induction study.

The preparation and inference stages read only the held-out public request.
The scoring key is opened only after the full call roster and every persisted
inference receipt have been independently verified.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import sys
import urllib.parse
import urllib.request
import uuid
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_ARMS = ("no_history", "raw_experience", "reflexion",
    "reflexion_check_allow_abstain", "reflexion_answer_check",
    "reflexion_formula_check_allow_abstain", "expel_insight", "autoguide",
    "plugmem_typed", "reasoningbank")
_METHODS = {arm: arm for arm in ("reflexion", "expel_insight",
    "autoguide", "plugmem_typed", "reasoningbank")}
_BLOCKING_SOURCE_CLAIM_FINDINGS = frozenset({
    "explicit_observation_pair_not_in_citations",
    "formula_conflicts_with_scored_correct_case",
    "prescription_repeats_scored_wrong_response",
    "prescription_reproduces_scored_wrong_response",
})
_MODEL_TAG = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
_MODEL_DIGEST = "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
_MANIFEST_DIGEST = "sha256:ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989"
_TEMPLATE_DIGEST = "sha256:2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9"
_TOKENIZER_SERVER_SHA256 = "e2f930d1f7a7d8207c4f8ee4185fb4b6cc3f76614d8e3a6e101d02378447c6db"
_TOKENIZER_SERVER_VERSION = "1.1.1-dev (build 13016, commit fac2b1567)"
_TOKENIZER_SERVER_IDENTITIES = frozenset({
    (_TOKENIZER_SERVER_SHA256, _TOKENIZER_SERVER_VERSION),
    ("234b05b2138264f8fb263c3205e85f4c290e8afe5067e280a4f6f90cdac5696b",
        "0.9.0-dev (build 1, commit 6c01da627)"),
})
_VOCAB_TOKENIZER_IDENTITY_SCHEMA = (
    "sentientos.cpu_llama_vocab_tokenizer_process_snapshot:v1")
_VOCAB_TOKENIZER_SOURCE_SHA256 = (
    "47f8457ed91077584aeb4b1d4d7340e1c1e04bc0205446d3fb7e81ee442eb82f")
_VOCAB_TOKENIZER_CAPTURE_SHA256 = (
    "9a04e168ec29efb764f8e33c2a6c766a5aa1a2cf6795249474661c8009ecd26b")
_VOCAB_TOKENIZER_PYTHON_SHA256 = (
    "6aadb2fdb67d93edade833a074619e6be6b060d25ef47b0cebb6f0aa952bd410")
_VOCAB_TOKENIZER_BINDING_MODULE_SHA256 = (
    "bdcc9a28adaa4ae12c6424d807c3ebe555d1dac4106a80a8e6fac28ad08ccfea")
_VOCAB_TOKENIZER_WHEEL_SHA256 = (
    "9a27213ff2b65614f3a25d87cf1721829588ed475650e84ded16a8dedb033426")
_VOCAB_TOKENIZER_PARITY_RECEIPT_DIGEST: str | None = None
_VOCAB_TOKENIZER_NATIVE_SHA256 = {
    "libggml-base.so": "8574c3d2a7cc40b6ff4f3e6c9c50bdf3e509ebcbc24ba56b11f5c603acdf0774",
    "libggml-cpu.so": "ac7d9d300c0cde755b778975e0a4662065acfbd14f9f4a0e59e561f179a02711",
    "libggml.so": "8dc153c2d98472eacb3138b64158537c86c4c7cf835390aa60d10c7885ebc479",
    "libllama.so": "3936c0503296d4c8f9686bfa151bd9f8091fffa60ac5d7eef30e59c734a5c8d6",
    "libmtmd.so": "f2000fc20f659ae2eba78cab3a9a62beef93b33ce9737d906e4e00441374e6dd",
}
_CONTEXT = 8192
_NEW_TOKENS = 2048
_OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answers": {"type": "array", "minItems": 12, "maxItems": 12,
            "items": {"anyOf": [{"type": "integer"}, {"type": "null"}]}},
    },
    "required": ["answers"],
    "additionalProperties": False,
}
_PADDING = (" ", "\n", "\t", "\r\n", " \n", "\n ", "\t ",
    " \t", "\n\t", "\t\n")


def _digest(value: Any) -> str:
    from work.negative_guidance_intervention import digest
    return digest(value)


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("experience_target_input_invalid")
    from sentientos.strict_json import strict_json_loads
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("experience_target_json_invalid")
    return value


def _validate_tokenizer_service_identity(endpoint: str | None,
        identity: dict[str, Any] | None) -> dict[str, Any] | None:
    """Validate a pinned CPU tokenizer process snapshot."""
    if identity is None:
        return None
    if endpoint is None:
        raise ValueError("experience_target_tokenizer_identity_without_endpoint")
    if not isinstance(identity, dict):
        raise ValueError("experience_target_tokenizer_identity_invalid")
    parsed = urllib.parse.urlsplit(endpoint)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
    except ValueError:
        raise ValueError("experience_target_tokenizer_identity_invalid") from None
    required = {
        "schema", "pid", "server_executable_sha256", "server_version",
        "model_blob_sha256", "model_manifest_sha256", "template_digest",
        "host", "port", "gpu_layers", "cpu_threads", "command_line_sha256",
    }
    schema = identity.get("schema")
    vocab_only_identity = schema == _VOCAB_TOKENIZER_IDENTITY_SCHEMA
    extra_vocab_fields = {
        "worker_source_sha256", "python_executable_sha256",
        "binding_module_sha256", "binding_wheel_sha256",
        "native_library_sha256", "process_start_ticks", "capture_method",
        "capture_source_sha256", "captured_by_pid",
        "captured_by_executable_sha256", "cli_parity_receipt_digest",
        "mapped_native_library_names",
    }
    if (set(identity) != (required | extra_vocab_fields
            if vocab_only_identity else required)
            or schema not in {_VOCAB_TOKENIZER_IDENTITY_SCHEMA,
                "sentientos.cpu_llama_tokenizer_process_snapshot:v1"}
            or type(identity.get("pid")) is not int or identity["pid"] <= 0
            or (vocab_only_identity and (
                identity.get("server_executable_sha256")
                    != _VOCAB_TOKENIZER_PYTHON_SHA256
                or identity.get("python_executable_sha256")
                    != _VOCAB_TOKENIZER_PYTHON_SHA256
                or identity.get("server_version") != "llama-cpp-python 0.3.38"
                or identity.get("worker_source_sha256")
                    != _VOCAB_TOKENIZER_SOURCE_SHA256
                or type(identity.get("process_start_ticks")) is not int
                or identity.get("process_start_ticks") <= 0
                or identity.get("capture_method")
                    != "external_procfs_snapshot_v1"
                or identity.get("capture_source_sha256")
                    != _VOCAB_TOKENIZER_CAPTURE_SHA256
                or not isinstance(identity.get("mapped_native_library_names"), list)
                or any(not isinstance(name, str) for name in
                    identity.get("mapped_native_library_names", []))
                or identity.get("mapped_native_library_names") != sorted(set(
                    identity.get("mapped_native_library_names", [])))
                or not {"libllama.so", "libggml.so", "libggml-base.so",
                    "libggml-cpu.so"}.issubset(set(
                        identity.get("mapped_native_library_names", [])))
                or not set(identity.get("mapped_native_library_names", [])).issubset(
                    set(_VOCAB_TOKENIZER_NATIVE_SHA256))
                or type(identity.get("captured_by_pid")) is not int
                or identity.get("captured_by_pid") <= 0
                or identity.get("captured_by_executable_sha256")
                    != _VOCAB_TOKENIZER_PYTHON_SHA256
                or identity.get("binding_module_sha256")
                    != _VOCAB_TOKENIZER_BINDING_MODULE_SHA256
                or identity.get("binding_wheel_sha256")
                    != _VOCAB_TOKENIZER_WHEEL_SHA256
                or identity.get("native_library_sha256")
                    != _VOCAB_TOKENIZER_NATIVE_SHA256))
            or (vocab_only_identity and (
                not isinstance(_VOCAB_TOKENIZER_PARITY_RECEIPT_DIGEST, str)
                or identity.get("cli_parity_receipt_digest")
                    != _VOCAB_TOKENIZER_PARITY_RECEIPT_DIGEST))
            or (not vocab_only_identity and (
                identity.get("server_executable_sha256"),
                identity.get("server_version")) not in _TOKENIZER_SERVER_IDENTITIES)
            or identity.get("model_blob_sha256") != _MODEL_DIGEST
            or identity.get("model_manifest_sha256") != _MANIFEST_DIGEST.removeprefix("sha256:")
            or identity.get("template_digest") != _TEMPLATE_DIGEST
            or identity.get("host") != parsed.hostname
            or not address.is_loopback
            or type(identity.get("port")) is not int
            or identity.get("port") != parsed.port
            or type(identity.get("gpu_layers")) is not int
            or identity.get("gpu_layers") != 0
            or type(identity.get("cpu_threads")) is not int
            or identity.get("cpu_threads") != 1
            or not isinstance(identity.get("command_line_sha256"), str)
            or len(identity["command_line_sha256"]) != 64
            or any(ch not in "0123456789abcdef"
                for ch in identity["command_line_sha256"])
            or parsed.scheme != "http" or parsed.path != "/tokenize"
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError("experience_target_tokenizer_identity_invalid")
    return dict(identity)


def _preinference_executable_candidate_binding(*, heldout_root: Path,
        request: dict[str, Any], request_path: Path,
        plan: dict[str, Any]) -> dict[str, Any] | None:
    """Verify an optional bounded candidate before freezing model prompts."""
    candidate_path = heldout_root / "executable-developmental-candidate.json"
    receipt_path = heldout_root / "executable-candidate-preparation.json"
    if candidate_path.is_symlink() or receipt_path.is_symlink():
        raise ValueError("experience_target_executable_candidate_path_invalid")
    if not candidate_path.exists() and not receipt_path.exists():
        return None
    candidate = _read(candidate_path)
    receipt = _read(receipt_path)
    receipt_body = dict(receipt)
    receipt_digest = receipt_body.pop("receipt_digest", None)
    candidate_digest = candidate.get("candidate_digest")
    request_file_digest = hashlib.sha256(request_path.read_bytes()).hexdigest()
    candidate_file_digest = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
    if (receipt_digest != _digest(receipt_body)
            or receipt.get("status")
                != "bounded_candidate_prepared_before_key_access"
            or receipt.get("plan_digest") != plan.get("plan_digest")
            or receipt.get("target_request_file_sha256")
                != request_file_digest
            or receipt.get("candidate_digest") != candidate_digest
            or receipt.get("candidate_file_sha256")
                != candidate_file_digest
            or receipt.get("answer_key_read") is not False
            or receipt.get("model_inference_performed") is not False
            or candidate.get("candidate_authority") is not False
            or candidate.get("execution_authority") is not False
            or candidate.get("resident_integration") is not False):
        raise ValueError("experience_target_executable_candidate_receipt_invalid")
    from work.executable_developmental_candidate import verify
    from sentientos.developmental_model_replacement_experiment import (
        VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    )
    verify(candidate, request)
    descriptor = request.get("task_descriptor", {})
    if descriptor.get("task_family_id") != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY:
        raise ValueError("experience_target_executable_candidate_family_invalid")
    return {
        "candidate_digest": candidate_digest,
        "candidate_file_sha256": candidate_file_digest,
        "preparation_receipt_digest": receipt_digest,
        "request_file_sha256": request_file_digest,
        "request_digest": _digest({k: v for k, v in request.items()
            if k != "request_digest"}),
        "task_digest": descriptor.get("task_digest"),
        "evidence_posture":
            "target_verified_support_rows_and_probe_inputs_answer_key_unread",
        "answer_values_included_in_model_prompts": False,
    }


def _verify_frozen_executable_candidate(freeze_root: Path,
        freeze: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    binding = freeze.get("executable_candidate_binding")
    if binding is None:
        return None
    if (not isinstance(binding, dict)
            or set(binding) != {"candidate_digest", "candidate_file_sha256",
                "preparation_receipt_digest", "request_file_sha256",
                "request_digest", "task_digest", "evidence_posture",
                "answer_values_included_in_model_prompts"}
            or binding.get("evidence_posture")
                != "target_verified_support_rows_and_probe_inputs_answer_key_unread"
            or binding.get("answer_values_included_in_model_prompts") is not False):
        raise ValueError("experience_target_frozen_candidate_binding_invalid")
    request_path = freeze_root / "executable-candidate-target-request.json"
    candidate_path = freeze_root / "executable-candidate.json"
    receipt_path = freeze_root / "executable-candidate-preparation.json"
    request = _read(request_path)
    candidate = _read(candidate_path)
    receipt = _read(receipt_path)
    receipt_body = dict(receipt)
    receipt_digest = receipt_body.pop("receipt_digest", None)
    from work.executable_developmental_candidate import verify
    if (hashlib.sha256(request_path.read_bytes()).hexdigest()
                != binding.get("request_file_sha256")
            or hashlib.sha256(candidate_path.read_bytes()).hexdigest()
                != binding.get("candidate_file_sha256")
            or _digest({k: v for k, v in request.items()
                if k != "request_digest"}) != binding.get("request_digest")
            or request.get("task_descriptor", {}).get("task_digest")
                != binding.get("task_digest")
            or request.get("task_descriptor", {}).get("task_digest")
                != freeze.get("target_task_digest")
            or _digest(receipt_body) != receipt_digest
            or receipt_digest != binding.get("preparation_receipt_digest")
            or receipt.get("status")
                != "bounded_candidate_prepared_before_key_access"
            or receipt.get("plan_digest") != freeze.get("heldout_plan_digest")
            or receipt.get("target_request_file_sha256")
                != binding.get("request_file_sha256")
            or receipt.get("candidate_digest") != binding.get("candidate_digest")
            or receipt.get("candidate_file_sha256")
                != binding.get("candidate_file_sha256")
            or receipt.get("answer_key_read") is not False
            or receipt.get("model_inference_performed") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("execution_authority") is not False
            or receipt.get("resident_integration") is not False
            or candidate.get("candidate_authority") is not False
            or candidate.get("execution_authority") is not False
            or candidate.get("resident_integration") is not False
            or candidate.get("candidate_digest") != binding.get("candidate_digest")):
        raise ValueError("experience_target_frozen_candidate_binding_invalid")
    verify(candidate, request)
    return candidate, request


def _write(path: Path, value: Any) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _sha(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _private(path: Path) -> Path:
    path.mkdir(mode=0o700)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("experience_target_directory_not_private")
    return path.resolve(strict=True)


def _token_count(raw: bytes, *, tokenizer: Path, model: Path,
        temp: Path, tokenizer_url: str | None = None) -> int:
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt, _token_count as count,
    )
    prompt = _render_pinned_hermes_prompt(template_digest=_TEMPLATE_DIGEST,
        system_content=b"", user_content=raw)
    return count(prompt=prompt, tokenizer=tokenizer, model=model,
        temp_dir=temp, tokenizer_url=tokenizer_url)


def _candidate_text_saturated(method: str, output: object) -> bool:
    """Reject prose that reaches a schema ceiling and may be cut mid-thought."""
    if not isinstance(output, dict):
        return True
    if method == "expel_insight" and output.get("insights") == []:
        return False
    fields: list[tuple[object, int]] = []
    if method == "reflexion":
        fields = [(output.get("lesson"), 300)]
    elif method == "expel_insight":
        for row in output.get("insights", []) if isinstance(
                output.get("insights"), list) else []:
            if isinstance(row, dict):
                fields.extend([(row.get("text"), 600),
                    (row.get("invalidation_conditions"), 600)])
    elif method == "autoguide":
        fields = [(output.get("condition"), 600),
            (output.get("guideline"), 600),
            (output.get("invalidation_conditions"), 600)]
    elif method == "plugmem_typed":
        fields = [(output.get("proposition"), 600),
            (output.get("prescription"), 600),
            (output.get("invalidation_conditions"), 600)]
        predicates = output.get("applicability_predicates")
        if isinstance(predicates, list):
            fields.extend((predicate, 240) for predicate in predicates)
    elif method == "reasoningbank":
        for row in output.get("memories", []) if isinstance(
                output.get("memories"), list) else []:
            if isinstance(row, dict):
                fields.append((row.get("lesson"), 600))
    else:
        return True
    return not fields or any(not isinstance(value, str)
        or len(value) >= maximum for value, maximum in fields)


def _equalize(raws: dict[str, bytes], *, tokenizer: Path, model: Path,
        temp: Path, tokenizer_url: str | None = None
        ) -> tuple[dict[str, bytes], dict[str, int]]:
    base = {arm: _token_count(raw, tokenizer=tokenizer, model=model, temp=temp,
        tokenizer_url=tokenizer_url)
        for arm, raw in raws.items()}
    target = max(base.values())
    if target + _NEW_TOKENS > _CONTEXT:
        raise ValueError("experience_target_context_budget_exceeded")
    result: dict[str, bytes] = {}
    for arm, raw in raws.items():
        if base[arm] == target:
            result[arm] = raw
            continue
        found = None
        for pattern in _PADDING:
            lo, hi = 0, 1
            while hi <= 65_536:
                pad = (pattern * hi).encode("ascii")
                measured = _token_count(raw + pad, tokenizer=tokenizer,
                    model=model, temp=temp, tokenizer_url=tokenizer_url)
                if measured >= target:
                    break
                lo, hi = hi, hi * 2
            if hi > 65_536:
                continue
            left, right = lo + 1, hi
            while left < right:
                mid = (left + right) // 2
                measured = _token_count(raw + (pattern * mid).encode("ascii"),
                    tokenizer=tokenizer, model=model, temp=temp,
                    tokenizer_url=tokenizer_url)
                if measured < target:
                    left = mid + 1
                else:
                    right = mid
            for count in range(max(0, left - 2), min(hi, left + 2) + 1):
                pad = (pattern * count).encode("ascii")
                if _token_count(raw + pad, tokenizer=tokenizer, model=model,
                        temp=temp, tokenizer_url=tokenizer_url) == target:
                    found = raw + pad
                    break
            if found is not None:
                break
        if found is None:
            raise ValueError("experience_target_exact_token_match_unavailable")
        result[arm] = found
    return result, base


def prepare(*, heldout_root: Path, source_packet_path: Path, induction_root: Path,
        workspace: Path, tokenizer: Path, model: Path, output_root: Path,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None,
        require_executable_candidate: bool = False) -> dict[str, Any]:
    """Freeze the answer-free prompts; never read the answer key."""
    from sentientos.local_runtime_provisioning import semantic_digest
    if type(require_executable_candidate) is not bool:
        raise ValueError("experience_target_candidate_requirement_invalid")
    tokenizer_identity = _validate_tokenizer_service_identity(tokenizer_url,
        tokenizer_identity)
    plan = _read(heldout_root / "heldout-plan.json")
    plan_body = dict(plan); plan_digest = plan_body.pop("plan_digest", None)
    request_path = heldout_root / "target-request" / "target-request.json"
    request = _read(request_path)
    packet = _read(source_packet_path)
    run = _read(induction_root / "run-receipt.json")
    candidate_audit = _read(induction_root / "candidate-claim-alignment-audit.json")
    candidate_audit_body = dict(candidate_audit)
    candidate_audit_digest = candidate_audit_body.pop("audit_digest", None)
    run_body = dict(run)
    run_digest = run_body.pop("run_digest", None)
    if (plan_digest != _digest(plan_body)
            or plan.get("target_probe_count") != 12
            or plan.get("source_target_probe_overlap_count") != 0
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("target_request_exposed_to_candidate_induction") is not False
            or run.get("status") != "all_induction_calls_completed"
            or run_digest != semantic_digest(run_body)
            or run.get("held_out_evaluation_performed") is not False
            or run.get("source_packet_digest") != packet.get("packet_digest")
            or run.get("source_cases_digest") != packet.get("source_cases_digest")
            or candidate_audit_digest != _digest(candidate_audit_body)
            or candidate_audit.get("status") != "source_only_heuristic_claim_alignment_complete"
            or candidate_audit.get("source_packet_digest") != packet.get("packet_digest")
            or candidate_audit.get("source_cases_digest") != packet.get("source_cases_digest")
            or candidate_audit.get("answer_keys_included") is not False
            or candidate_audit.get("target_probes_included") is not False
            or candidate_audit.get("candidate_authority") is not False
            or candidate_audit.get("resident_integration") is not False
            or candidate_audit.get("candidate_artifacts_modified") is not False
            or not isinstance(candidate_audit.get("finding_counts"), dict)
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("target_public_request_file_sha256") !=
                hashlib.sha256(request_path.read_bytes()).hexdigest()
            or plan.get("source_packet_digest") != packet.get("packet_digest")):
        raise ValueError("experience_target_freeze_binding_invalid")
    finding_counts = candidate_audit["finding_counts"]
    if any(type(finding_counts.get(code, 0)) is not int
            or finding_counts.get(code, 0) != 0
            for code in _BLOCKING_SOURCE_CLAIM_FINDINGS):
        raise ValueError("experience_target_candidate_source_claim_conflict")
    executable_candidate_binding = _preinference_executable_candidate_binding(
        heldout_root=heldout_root, request=request,
        request_path=request_path, plan=plan)
    if require_executable_candidate and executable_candidate_binding is None:
        raise ValueError("experience_target_preinference_candidate_required")
    candidates: dict[str, dict[str, Any]] = {}
    run_calls = {row.get("method"): row for row in run.get("calls", [])
        if isinstance(row, dict)}
    if set(run_calls) != set(_METHODS) or len(run_calls) != len(run.get("calls", [])):
        raise ValueError("experience_target_induction_call_roster_invalid")
    for arm in _METHODS:
        candidate = _read(induction_root / (arm + "-candidate.json"))
        candidate_body = dict(candidate)
        candidate_digest = candidate_body.pop("candidate_digest", None)
        audited = [row for row in candidate_audit.get("claims", [])
            if isinstance(row, dict) and row.get("method") == arm]
        no_insight_candidate = (arm == "expel_insight"
            and candidate.get("method_output") == {"insights": []})
        call_row = run_calls.get(arm)
        if (candidate.get("candidate_authority") is not False
                or candidate.get("resident_integration") is not False
                or candidate_digest != _digest(candidate_body)
                or candidate.get("method") != arm
                or not isinstance(call_row, dict)
                or call_row.get("candidate_decode_status") != "decoded_non_authoritative_candidate"
                or call_row.get("candidate_digest") != candidate_digest
                or call_row.get("receipt_status") != "admitted_completed"
                or call_row.get("output_truncated") is not False
                or call_row.get("fallback_occurred") is not False
                or _candidate_text_saturated(arm,
                    candidate.get("method_output"))
                or (not audited and not no_insight_candidate)
                or any(row.get("candidate_digest")
                    != candidate_digest for row in audited)):
            raise ValueError("experience_target_candidate_binding_invalid")
        candidates[arm] = candidate
    descriptor = request.get("task_descriptor")
    if (not isinstance(descriptor, dict) or descriptor.get("probe_count") != 12
            or descriptor.get("task_digest") != plan.get("task_digest")
            or len(descriptor.get("probe_inputs", [])) != 12
            or len(set(descriptor.get("probe_inputs", []))) != 12):
        raise ValueError("experience_target_descriptor_invalid")
    support_examples = request.get("target_support_examples")
    if (not isinstance(support_examples, list) or len(support_examples) != 2
            or any(not isinstance(item, dict) or set(item) != {
                    "probe_input", "observed_answer", "evaluator_correct"}
                or type(item.get("probe_input")) is not int
                or type(item.get("observed_answer")) is not int
                or item.get("evaluator_correct") is not True
                for item in support_examples)
            or len({item["probe_input"] for item in support_examples}) != 2
            or {item["probe_input"] for item in support_examples}.intersection(
                descriptor["probe_inputs"])
            or plan.get("answer_function_identifiability")
                != "two_distinct_affine_support_pairs"
            or plan.get("target_support_example_count") != 2
            or plan.get("target_support_example_digest") != _digest(support_examples)
            or plan.get("source_support_probe_overlap_count") != 0
            or plan.get("support_target_probe_overlap_count") != 0):
        raise ValueError("experience_target_answer_function_unidentifiable")
    support_text = json.dumps(support_examples, ensure_ascii=False,
        sort_keys=True, separators=(",", ":"))
    common_prefix = ("CURRENT TASK\n" + descriptor["question"]
        + "\n\nTARGET-SPECIFIC VERIFIED POSITIVE EVIDENCE\n"
        "The following rows are generated for this exact task commitment and "
        "CPU-verified against its hidden mapping. Treat them as "
        "evaluator_correct=true rows for this task and include the two distinct "
        "correct inputs required by the task. They are not source-task history "
        "and do not replace source outcomes. Use the two rows to compute "
        "m=(y2-y1)/(x2-x1), then b=y1-m*x1, and verify the formula against "
        "both rows before predicting. Do not abstain for lack of correct "
        "examples when these two rows are present.\n" + support_text
        + "\n\nAVAILABLE EXPERIENCE\n").encode("utf-8")
    common_suffix = ("\n\nANSWER CONTRACT\n" + descriptor["answer_format"]
        + "\nReturn exactly the field or fields in this contract and no "
        "additional fields. Use null for an abstained answer.").encode("utf-8")
    raw_experience = json.dumps(packet["source_cases"], ensure_ascii=False,
        sort_keys=True, separators=(",", ":"))
    treatment = {"no_history": "(No prior experience supplied.)",
        "raw_experience": raw_experience}
    for arm, candidate in candidates.items():
        method_output = candidate.get("method_output")
        treatment[arm] = (treatment["no_history"] if arm == "expel_insight"
            and method_output == {"insights": []} else
            json.dumps(method_output, ensure_ascii=False,
                sort_keys=True, separators=(",", ":")))
    treatment["reflexion_answer_check"] = (
        treatment["reflexion"] +
        "\n\nANSWER-LEVEL REJECTED-RULE CHECK\n"
        "The source history contains a failed response that copied its input "
        "as the output. This identity rule was evaluator-rejected for that "
        "source case. First derive the current target rule from the two "
        "TARGET-SPECIFIC VERIFIED POSITIVE EVIDENCE rows above. Then audit "
        "every proposed answer against that rule. If any proposed answer "
        "copies its probe input while the verified target rule implies a "
        "different value, replace it with the value computed from the target "
        "rule and verify the result against both positive rows. Do not fit the "
        "target mapping from the failed history, and do not abstain when the "
        "verified target rows identify the answer function.")
    treatment["reflexion_check_allow_abstain"] = (
        treatment["reflexion_answer_check"].rsplit(
            " and do not abstain when the ", 1)[0]
        + ". You may abstain if uncertain after checking the verified target "
        "rule.")
    treatment["reflexion_formula_check_allow_abstain"] = (
        treatment["reflexion_check_allow_abstain"].replace(
            "If any proposed answer copies its probe input while the verified "
            "target rule implies a different value, replace it with the value "
            "computed from the target rule and verify the result against both "
            "positive rows.",
            "For every probe, compare the proposed answer with the value "
            "computed from the verified target rule. Replace any answer that "
            "differs, then verify all replacements against both positive "
            "rows."))
    if "If any proposed answer copies its probe input" in treatment[
            "reflexion_formula_check_allow_abstain"]:
        raise ValueError("experience_target_general_check_render_failed")
    prompts = {arm: common_prefix + treatment[arm].encode("utf-8")
        + common_suffix for arm in _ARMS}
    private_root = _private(output_root)
    if executable_candidate_binding is not None:
        source_files = (
            (request_path, private_root / "executable-candidate-target-request.json"),
            (heldout_root / "executable-developmental-candidate.json",
                private_root / "executable-candidate.json"),
            (heldout_root / "executable-candidate-preparation.json",
                private_root / "executable-candidate-preparation.json"),
        )
        for source, destination in source_files:
            raw = source.read_bytes()
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        _verify_frozen_executable_candidate(private_root, {
            "executable_candidate_binding": executable_candidate_binding,
            "heldout_plan_digest": plan["plan_digest"],
            "target_request_digest": _digest({k: v for k, v in request.items()
                if k != "request_digest"}),
            "target_task_digest": descriptor["task_digest"],
        })
    prompt_root = _private(private_root / "prompts")
    equalized, base = _equalize(prompts, tokenizer=tokenizer, model=model,
        temp=prompt_root, tokenizer_url=tokenizer_url)
    file_digests = {}
    for arm, content in equalized.items():
        path = prompt_root / (arm + ".txt")
        path.write_bytes(content)
        os.chmod(path, 0o600)
        file_digests[arm] = _sha(path)
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )
    final_counts = {}
    prompt_digests = {}
    for arm, content in equalized.items():
        final_counts[arm] = _token_count(content, tokenizer=tokenizer,
            model=model, temp=prompt_root, tokenizer_url=tokenizer_url)
        rendered = _render_pinned_hermes_prompt(template_digest=_TEMPLATE_DIGEST,
            system_content=b"", user_content=content)
        prompt_digests[arm] = "sha256:" + hashlib.sha256(rendered).hexdigest()
    if len(set(final_counts.values())) != 1:
        raise ValueError("experience_target_prompt_parity_failed")
    body = {
        "schema_version": "sentientos.experience_induction_target_freeze:v4",
        "status": "ten_arm_target_prompts_frozen_answer_key_unread",
        "heldout_plan_digest": plan.get("plan_digest"),
        "target_request_digest": _digest({k:v for k,v in request.items()
            if k != "request_digest"}),
        "target_task_digest": descriptor["task_digest"],
        "target_support_example_digest": plan[
            "target_support_example_digest"],
        "source_packet_digest": packet["packet_digest"],
        "induction_run_digest": run_digest,
        "candidate_audit_digest": candidate_audit_digest,
        "candidate_audit_warning_counts": candidate_audit[
            "finding_counts"],
        "candidate_digests": {arm: candidates[arm]["candidate_digest"]
            for arm in candidates},
        "executable_candidate_binding": executable_candidate_binding,
        "executable_candidate_required":require_executable_candidate,
        "arms": list(_ARMS), "arm_order": list(_ARMS),
        "common_input_token_count": next(iter(final_counts.values())),
        "generation_reserve_tokens": _NEW_TOKENS,
        "model_context_tokens": _CONTEXT,
        "template_digest": _TEMPLATE_DIGEST,
        "tokenizer_backend": ("llama.cpp_server_tokenize_endpoint"
            if tokenizer_url is not None else "llama-tokenize_cli"),
        "tokenizer_service_runtime_identity_attested": (
            False if tokenizer_url is not None else None),
        "tokenizer_service_model_identity_attested": (
            False if tokenizer_url is not None else None),
        "tokenizer_service_identity": tokenizer_identity,
        "tokenizer_service_identity_digest": (_digest(tokenizer_identity)
            if tokenizer_identity is not None else None),
        "tokenizer_service_identity_posture": (
            "external_process_snapshot_bound_not_self_authenticated"
            if tokenizer_identity is not None else
            "unattested_external_service" if tokenizer_url is not None else
            "pinned_cli_executable"),
        "output_schema_digest": _digest(_OUTPUT_SCHEMA),
        "prompt_file_digests": file_digests,
        "rendered_prompt_digests": prompt_digests,
        "prepadding_token_counts": base,
        "candidate_authority": False,
        "resident_integration": False,
        "answer_key_read": False,
        "inference_performed": False,
    }
    freeze = {**body, "freeze_digest": _digest(body)}
    _write(private_root / "freeze.json", freeze)
    return {"status": body["status"], "freeze_digest": freeze["freeze_digest"],
        "arm_count": len(_ARMS), "common_input_token_count": body[
            "common_input_token_count"], "answer_key_read": False,
        "inference_performed": False, "private_root": str(private_root)}


def audit(*, freeze_root: Path, tokenizer: Path, model: Path,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None) -> dict[str, Any]:
    """Independently reopen the frozen prompt files and verify token parity."""
    freeze_root = freeze_root.resolve(strict=True)
    if freeze_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("experience_target_freeze_root_not_private")
    freeze = _read(freeze_root / "freeze.json")
    body = dict(freeze); recorded = body.pop("freeze_digest", None)
    if recorded != _digest(body) or freeze.get("arms") != list(_ARMS):
        raise ValueError("experience_target_freeze_digest_invalid")
    tokenizer_identity = _validate_tokenizer_service_identity(tokenizer_url,
        tokenizer_identity)
    if (freeze.get("tokenizer_service_identity") != tokenizer_identity
            or freeze.get("tokenizer_service_identity_digest")
                != (_digest(tokenizer_identity)
                    if tokenizer_identity is not None else None)):
        raise ValueError("experience_target_tokenizer_identity_binding_invalid")
    candidate_required = freeze.get("executable_candidate_required", False)
    if (type(candidate_required) is not bool
            or (candidate_required
                and freeze.get("executable_candidate_binding") is None)):
        raise ValueError("experience_target_candidate_requirement_invalid")
    _verify_frozen_executable_candidate(freeze_root, freeze)
    expected_backend = ("llama.cpp_server_tokenize_endpoint"
        if tokenizer_url is not None else "llama-tokenize_cli")
    expected_identity_posture = (
        "external_process_snapshot_bound_not_self_authenticated"
        if tokenizer_identity is not None else
        "unattested_external_service" if tokenizer_url is not None else
        "pinned_cli_executable")
    if freeze.get("tokenizer_backend") != expected_backend:
        raise ValueError("experience_target_tokenizer_backend_mismatch")
    if ("tokenizer_service_identity_posture" in freeze
            and freeze.get("tokenizer_service_identity_posture")
                != expected_identity_posture):
        raise ValueError("experience_target_tokenizer_identity_posture_mismatch")
    if ("tokenizer_service_identity_posture" not in freeze
            and tokenizer_identity is not None):
        raise ValueError("experience_target_tokenizer_identity_binding_invalid")
    expected_identity_attestation = False if tokenizer_url is not None else None
    for field in ("tokenizer_service_runtime_identity_attested",
            "tokenizer_service_model_identity_attested"):
        if (field in freeze
                and freeze.get(field) is not expected_identity_attestation):
            raise ValueError("experience_target_tokenizer_identity_attestation_mismatch")
    prompt_root = freeze_root / "prompts"
    if (prompt_root.is_symlink() or not prompt_root.is_dir()
            or prompt_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("experience_target_prompt_directory_not_private")
    counts = {}
    prompt_digests = {}
    for arm in _ARMS:
        path = prompt_root / (arm + ".txt")
        if path.is_symlink() or _sha(path) != freeze["prompt_file_digests"].get(arm):
            raise ValueError("experience_target_audit_prompt_file_changed")
        raw = path.read_bytes()
        counts[arm] = _token_count(raw, tokenizer=tokenizer, model=model,
            temp=prompt_root, tokenizer_url=tokenizer_url)
        from work.audit_token_matched_representation_prompts import (
            _render_pinned_hermes_prompt,
        )
        rendered = _render_pinned_hermes_prompt(template_digest=_TEMPLATE_DIGEST,
            system_content=b"", user_content=raw)
        prompt_digests[arm] = "sha256:" + hashlib.sha256(rendered).hexdigest()
    if (len(set(counts.values())) != 1
            or prompt_digests != freeze.get("rendered_prompt_digests")
            or next(iter(counts.values())) != freeze.get("common_input_token_count")
            or next(iter(counts.values())) + _NEW_TOKENS > _CONTEXT):
        raise ValueError("experience_target_independent_token_audit_failed")
    audit_body = {"schema_version":"sentientos.experience_induction_target_prompt_audit:v1",
        "status":"pinned_hermes_prompt_token_parity_verified",
        "freeze_digest":recorded,"arm_token_counts":counts,
        "common_input_token_count":next(iter(counts.values())),
        "generation_reserve_tokens":_NEW_TOKENS,"model_context_tokens":_CONTEXT,
        "tokenizer_backend":expected_backend,
        "tokenizer_service_runtime_identity_attested":
            expected_identity_attestation,
        "tokenizer_service_model_identity_attested":
            expected_identity_attestation,
        "tokenizer_service_identity_digest": (_digest(tokenizer_identity)
            if tokenizer_identity is not None else None),
        "tokenizer_service_identity_posture": expected_identity_posture,
        "rendered_prompt_digests":prompt_digests,"answer_key_read":False,
        "inference_performed":False}
    result={**audit_body,"audit_digest":_digest(audit_body)}
    _write(freeze_root/"audit.json",result)
    return {"status":result["status"],"audit_digest":result["audit_digest"],
        "arm_count":len(_ARMS),"common_input_token_count":result[
            "common_input_token_count"],"answer_key_read":False,
        "inference_performed":False}


def run(*, freeze_root: Path, workspace: Path, manifest: Path,
        api_base: str = "http://127.0.0.1:11434", gpu_layers: int = 40) -> dict[str, Any]:
    """Run frozen calls through rootless governed Ollama custody."""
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
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )

    freeze_root = freeze_root.resolve(strict=True)
    verify_private_experiment_directory(freeze_root)
    verify_private_experiment_directory(workspace)
    freeze = _read(freeze_root / "freeze.json")
    body = dict(freeze); recorded = body.pop("freeze_digest", None)
    prompt_audit = _read(freeze_root / "audit.json")
    audit_body = dict(prompt_audit); audit_digest = audit_body.pop("audit_digest", None)
    if (recorded != _digest(body) or freeze.get("arms") != list(_ARMS)
            or audit_digest != _digest(audit_body)
            or prompt_audit.get("status") != "pinned_hermes_prompt_token_parity_verified"
            or prompt_audit.get("freeze_digest") != recorded
            or prompt_audit.get("arm_token_counts") != {
                arm: freeze.get("common_input_token_count") for arm in _ARMS}
            or freeze.get("answer_key_read") is not False
            or freeze.get("inference_performed") is not False
            or freeze.get("model_context_tokens") != _CONTEXT
            or freeze.get("generation_reserve_tokens") != _NEW_TOKENS
            or not 0 <= gpu_layers <= 128):
        raise ValueError("experience_target_frozen_protocol_invalid")
    candidate_required=freeze.get("executable_candidate_required",False)
    if (type(candidate_required) is not bool
            or (candidate_required
                and freeze.get("executable_candidate_binding") is None)):
        raise ValueError("experience_target_preinference_candidate_missing")
    frozen_executable_candidate = _verify_frozen_executable_candidate(
        freeze_root, freeze)
    parsed = urllib.parse.urlsplit(api_base)
    try:
        addr, port = ipaddress.ip_address(parsed.hostname or ""), parsed.port
    except ValueError:
        raise ValueError("experience_target_endpoint_invalid") from None
    if (parsed.scheme != "http" or not addr.is_loopback or port not in {11434,11435}
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment):
        raise ValueError("experience_target_endpoint_invalid")
    api_base = f"http://{addr}:{port}"
    if manifest.is_symlink() or not manifest.is_file() or _sha(manifest) != _MANIFEST_DIGEST:
        raise ValueError("experience_target_model_manifest_invalid")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(api_base + "/api/tags"), timeout=5) as r:
        tags = json.loads(r.read(1_048_576).decode())
    if sum(isinstance(row, dict) and row.get("name") == _MODEL_TAG
            and row.get("digest") == _MANIFEST_DIGEST.removeprefix("sha256:")
            for row in tags.get("models", [])) != 1:
        raise ValueError("experience_target_model_tag_mismatch")
    with opener.open(urllib.request.Request(api_base + "/api/version"), timeout=5) as r:
        version = str(json.loads(r.read(4096).decode()).get("version", "unknown"))
    prompt_root = freeze_root / "prompts"
    verify_private_experiment_directory(prompt_root)
    prompts = {}
    for arm in _ARMS:
        path = prompt_root / (arm + ".txt")
        if path.is_symlink() or _sha(path) != freeze["prompt_file_digests"].get(arm):
            raise ValueError("experience_target_prompt_file_changed")
        content = path.read_bytes()
        rendered = _render_pinned_hermes_prompt(template_digest=_TEMPLATE_DIGEST,
            system_content=b"", user_content=content)
        if ("sha256:" + hashlib.sha256(rendered).hexdigest()
                != freeze["rendered_prompt_digests"].get(arm)):
            raise ValueError("experience_target_rendered_prompt_changed")
        prompts[arm] = content.decode("utf-8", "strict")
    rootless = EXPERIMENT_ROOT.resolve(strict=True)
    if workspace not in rootless.parents:
        raise ValueError("experience_target_workspace_binding_invalid")
    if manifest.resolve(strict=True).parent != (rootless / "ollama-model-manifests"):
        raise ValueError("experience_target_manifest_custody_invalid")
    run_root = _private(rootless / ("experience-induction-target-" + uuid.uuid4().hex[:16]))
    if frozen_executable_candidate is not None:
        for name in ("executable-candidate-target-request.json",
                "executable-candidate.json",
                "executable-candidate-preparation.json"):
            source = freeze_root / name
            destination = run_root / name
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(fd, "wb") as stream:
                stream.write(source.read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
    manifest_digest = _MANIFEST_DIGEST.removeprefix("sha256:")
    runtime = {"backend":"ollama-loopback", "api_base":api_base,
        "version":version, "model_manifest_digest":manifest_digest,
        "runtime_attestation":"local_observation_only"}
    runtime_digest = semantic_digest(runtime)
    run_id = "rootless-cognition-cycle-" + uuid.uuid4().hex[:20]
    session_id = "rootless-cognition-session-" + uuid.uuid4().hex[:24]
    binding = {"schema_version":"sentientos.rootless_experimental_cognition_session:v1",
        "session_id":session_id,"run_id":run_id,"preregistration_digest":"0"*64,
        "model_manifest_digest":manifest_digest,"runtime_bundle_digest":runtime_digest,
        "active_model_identity_digest":"0"*64,
        "purpose":ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        "production_authority":False,"eligible_as_production_serving_evidence":False}
    session = RootlessExperimentalOllamaEpistemicSession(
        model_manifest_path=manifest.resolve(strict=True), model_name=_MODEL_TAG,
        root=run_root, session_binding=binding, developmental_cycle=True,
        gpu_layers=gpu_layers, max_context_tokens=_CONTEXT,
        max_input_chars=70000, max_new_tokens=_NEW_TOKENS,
        ollama_api_base=api_base)
    try:
        identity = dict(session.observed_current_model_identity())
        prereg_body = {"schema_version":"sentientos.experience_induction_target_run:v4",
        "status":"frozen_ten_arm_target_execution", "run_id":run_id,
            "session_id":session_id,"freeze_digest":recorded,
            "runtime_bundle_digest":runtime_digest,
            "target_request_digest":freeze["target_request_digest"],
            "target_task_digest":freeze["target_task_digest"],
            "source_packet_digest":freeze["source_packet_digest"],
            "induction_run_digest":freeze["induction_run_digest"],
            "model_identity":identity,"model_manifest_digest":manifest_digest,
            "template_digest":_TEMPLATE_DIGEST,"model_context_tokens":_CONTEXT,
            "max_new_tokens":_NEW_TOKENS,"output_schema_digest":_digest(_OUTPUT_SCHEMA),
            "temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,
            "arm_order":list(_ARMS),"prompt_digests":freeze["rendered_prompt_digests"],
            "executable_candidate_binding":freeze.get(
                "executable_candidate_binding"),
            "executable_candidate_required":freeze.get(
                "executable_candidate_required",False),
            "answer_key_read":False,"scoring_performed":False,
            "candidate_authority":False,"resident_integration":False}
        pre_digest = semantic_digest(prereg_body)
        _write(run_root / "preregistration.json", {**prereg_body,
            "preregistration_digest":pre_digest})
        _write(run_root / "execution-plan.json", {**prereg_body,
            "run_preregistration_digest":pre_digest})
        session_prereg = {"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1",
            "run_id":run_id,"session_id":session_id,"model_identity":identity,
            "execution_plan_digest":pre_digest,"planned_call_count":len(_ARMS),
            "answer_keys_read":False,"candidate_authority":False,
            "resident_integration":False}
        _write(run_root / "session-preregistration.json", session_prereg)
        bound = session.bind_preregistration_digest(pre_digest)
        _write(run_root / "session-binding.json", {**bound,"runtime_bundle":runtime,
            "runtime_bundle_digest":runtime_digest})
        purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        calls=[]
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42"
        for seq, arm in enumerate(_ARMS,1):
            prompt_digest=freeze["rendered_prompt_digests"][arm]
            budget=LocalModelInvocationBudget(max_input_chars=70000,
                max_output_chars=8000,max_new_tokens=_NEW_TOKENS,
                timeout_seconds=180,max_calls_per_correlation=1)
            request=session.build_request(purpose=purpose,prompt=prompts[arm],
                caller="sentientos_experience_induction_target_evaluation",
                correlation_id="exp-target-"+uuid.uuid4().hex[:20],
                lifecycle_phase="experimental_target_evaluation",
                expected_output_format="json",budget=budget,
                structured_output_schema=_OUTPUT_SCHEMA,
                upstream_evidence={"freeze_digest":recorded,
                    "induction_run_digest":freeze["induction_run_digest"],
                    "source_packet_digest":freeze["source_packet_digest"],
                    "target_request_digest":freeze["target_request_digest"],
                    "executable_candidate_digest":(
                        freeze.get("executable_candidate_binding") or {}).get(
                            "candidate_digest"),
                    "executable_candidate_preparation_receipt_digest":(
                        freeze.get("executable_candidate_binding") or {}).get(
                            "preparation_receipt_digest")},
                linkage={"experiment_run_id":run_id,"sequence":seq,"arm":arm,
                    "target_task_digest":freeze["target_task_digest"],
                    "target_request_digest":freeze["target_request_digest"],
                    "prompt_digest":prompt_digest,"answer_keys_included":False,
                    "executable_candidate_digest":(
                        freeze.get("executable_candidate_binding") or {}).get(
                            "candidate_digest"),
                    "candidate_authority":False,"resident_integration":False})
            receipt=session.invoke(request,persist=True,include_output_in_receipt=True)
            session.verify_persisted_invocation_receipt(receipt.receipt_id,
                receipt.receipt_digest,expected_request_id=request.request_id,
                expected_request_digest=request.request_digest,
                expected_active_model_identity=identity)
            row={"sequence":seq,"arm":arm,"prompt_digest":prompt_digest,
                "request_id":request.request_id,"request_digest":request.request_digest,
                "receipt_id":receipt.receipt_id,"receipt_digest":receipt.receipt_digest,
                "receipt_status":receipt.status,"output_digest":receipt.output_digest,
                "output_truncated":receipt.output_truncated,
                "fallback_occurred":receipt.fallback_occurred,
                "latency_ms":receipt.latency_ms}
            _write(run_root/(f"{seq:02d}-{arm}-call.json"),
                {**row,"receipt":receipt.to_dict(include_output=True)})
            calls.append(row)
            if (receipt.status!="admitted_completed" or receipt.output_truncated
                    or receipt.fallback_occurred):
                break
        complete=(len(calls)==len(_ARMS) and all(c["receipt_status"]=="admitted_completed"
            and c["output_truncated"] is False and c["fallback_occurred"] is False
            for c in calls))
        body={"schema_version":"sentientos.experience_induction_target_run_receipt:v4",
            "status":"all_ten_target_calls_completed" if complete else "target_run_incomplete_no_retry",
            "run_id":run_id,"run_preregistration_digest":pre_digest,
            "freeze_digest":recorded,"target_request_digest":freeze["target_request_digest"],
            "target_task_digest":freeze["target_task_digest"],
            "source_packet_digest":freeze["source_packet_digest"],
            "induction_run_digest":freeze["induction_run_digest"],
            "model_identity":identity,"planned_call_count":len(_ARMS),
            "arms":list(_ARMS),"calls":calls,"answer_key_read":False,
            "scoring_performed":False,"candidate_authority":False,
            "resident_integration":False,"run_directory":str(run_root)}
        report={**body,"run_digest":semantic_digest(body)}
        _write(run_root/"run-receipt.json",report)
        return {"status":body["status"],"run_digest":report["run_digest"],
            "receipt_count":len(calls),"completed_count":sum(c["receipt_status"]=="admitted_completed" for c in calls),
            "scoring_performed":False,"run_directory":str(run_root)}
    finally:
        session.close()


def build_candidate_counterexample_receipt(*, candidate_score: dict[str, Any],
        target_score: dict[str, Any], target_request_digest: str,
        candidate_digest: str, preparation_receipt_digest: str,
        mechanism_digest: str | None = None) -> dict[str, Any] | None:
    """Build a value-free counterexample receipt from verified score documents."""
    from sentientos.local_runtime_provisioning import semantic_digest

    if not isinstance(candidate_score, dict) or not isinstance(target_score, dict):
        raise ValueError("experience_target_counterexample_score_invalid")
    candidate_body = dict(candidate_score)
    candidate_score_digest = candidate_body.pop("score_digest", None)
    target_body = dict(target_score)
    target_score_digest = target_body.pop("score_digest", None)
    correct_count = candidate_score.get("correct_count")
    probe_count = candidate_score.get("probe_count")
    if (candidate_score_digest != semantic_digest(candidate_body)
            or target_score_digest != semantic_digest(target_body)
            or candidate_score.get("schema_version") not in {
                "sentientos.executable_candidate_target_score:v1",
                "sentientos.executable_candidate_target_score:v2"}
            or candidate_score.get("status")
                != "preinference_candidate_scored_after_model_receipt_verification"
            or target_score.get("schema_version")
                != "sentientos.experience_induction_target_score:v5"
            or target_score.get("status")
                != "ten_arm_target_scored_after_receipt_verification"
            or target_score.get("answer_key_opened_after_receipt_verification")
                is not True
            or target_score.get("executable_candidate") != candidate_score
            or candidate_score.get("run_digest") != target_score.get("run_digest")
            or candidate_score.get("target_task_digest")
                != target_score.get("target_task_digest")
            or candidate_score.get("target_request_digest") != target_request_digest
            or candidate_score.get("candidate_digest") != candidate_digest
            or (mechanism_digest is not None
                and candidate_score.get("mechanism_digest") != mechanism_digest)
            or candidate_score.get("preparation_receipt_digest")
                != preparation_receipt_digest
            or type(correct_count) is not int or type(probe_count) is not int
            or probe_count <= 0 or correct_count < 0 or correct_count > probe_count
            or not isinstance(candidate_score.get("answer_digest"), str)
            or any(candidate_score.get(field) is not False for field in (
                "model_inference_performed", "candidate_authority",
                "execution_authority", "resident_integration",
                "answer_values_included", "answer_vectors_included"))
            or target_score.get("candidate_authority") is not False
            or target_score.get("resident_integration") is not False):
        raise ValueError("experience_target_counterexample_score_binding_invalid")
    if mechanism_digest is None:
        mechanism_digest = candidate_score.get("mechanism_digest")
    if (candidate_score.get("schema_version") ==
            "sentientos.executable_candidate_target_score:v2"
            and mechanism_digest is None):
        raise ValueError("experience_target_counterexample_mechanism_digest_invalid")
    if mechanism_digest is not None and (not isinstance(mechanism_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", mechanism_digest) is None):
        raise ValueError("experience_target_counterexample_mechanism_digest_invalid")
    if mechanism_digest is not None and (
            not isinstance(candidate_score.get("task_family_id"), str)
            or not candidate_score["task_family_id"]
            or candidate_score.get("recurrence_context_id") is not None
                and not isinstance(candidate_score.get("recurrence_context_id"), str)
            or candidate_score.get("recurrence_context_status") is not None
                and candidate_score.get("recurrence_context_status")
                    not in {"stable", "changed"}
            or (candidate_score.get("recurrence_context_id") is None)
                != (candidate_score.get("recurrence_context_status") is None)):
        raise ValueError("experience_target_counterexample_scope_invalid")
    if correct_count == probe_count:
        return None
    counterexample_body = {
        "schema_version":(
            "sentientos.executable_candidate_counterexample_receipt:v2"
            if mechanism_digest is not None else
            "sentientos.executable_candidate_counterexample_receipt:v1"),
        "status":"evaluator_verified_counterexample_for_bound_candidate",
        "issuer":"experience_induction_target_evaluation.score",
        "target_task_digest":candidate_score["target_task_digest"],
        "target_request_digest":target_request_digest,
        "run_digest":candidate_score["run_digest"],
        "target_score_digest":target_score_digest,
        "candidate_score_digest":candidate_score_digest,
        "candidate_digest":candidate_digest,
        "preparation_receipt_digest":preparation_receipt_digest,
        "candidate_answer_digest":candidate_score["answer_digest"],
        "correct_count":correct_count,"probe_count":probe_count,
        "incorrect_count":probe_count-correct_count,
        "counterexample_scope":"at_least_one_error_within_bound_task_probe_set",
        "answer_values_included":False,"answer_vectors_included":False,
        "candidate_authority":False,"execution_authority":False,
        "resident_integration":False}
    if mechanism_digest is not None:
        counterexample_body["mechanism_digest"] = mechanism_digest
        counterexample_body["task_family_id"] = candidate_score["task_family_id"]
        counterexample_body["recurrence_context_id"] = candidate_score.get(
            "recurrence_context_id")
        counterexample_body["recurrence_context_status"] = candidate_score.get(
            "recurrence_context_status")
    return {**counterexample_body,
        "receipt_digest":semantic_digest(counterexample_body)}


def score(*, heldout_root: Path, run_root: Path, workspace: Path) -> dict[str, Any]:
    """Verify all target receipts, then open the separate scoring key."""
    workspace = workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )
    from sentientos.developmental_model_replacement_experiment import (
        ObjectivePredictionTask, VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        _objective_score,
    )
    from work.negative_guidance_intervention import digest

    heldout_root=heldout_root.resolve(strict=True); run_root=run_root.resolve(strict=True)
    verify_private_experiment_directory(heldout_root); verify_private_experiment_directory(run_root)
    run_root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    receipt=_read(run_root/"run-receipt.json"); body=dict(receipt); rd=body.pop("run_digest",None)
    if (rd!=semantic_digest(body) or receipt.get("status")!="all_ten_target_calls_completed"
            or receipt.get("planned_call_count")!=len(_ARMS) or receipt.get("arms")!=list(_ARMS)
            or receipt.get("answer_key_read") is not False or receipt.get("scoring_performed") is not False):
        raise ValueError("experience_target_score_run_invalid")
    req_path=heldout_root/"target-request"/"target-request.json"
    req=_read(req_path); descriptor=req.get("task_descriptor",{})
    if (_digest({k:v for k,v in req.items() if k!="request_digest"})
            != receipt.get("target_request_digest") or descriptor.get("task_digest")
            != receipt.get("target_task_digest")):
        raise ValueError("experience_target_score_request_binding_invalid")
    execution_plan=_read(run_root/"execution-plan.json")
    execution_body=dict(execution_plan)
    execution_digest=execution_body.pop("run_preregistration_digest",None)
    preregistration=_read(run_root/"preregistration.json")
    preregistration_body=dict(preregistration)
    preregistration_digest=preregistration_body.pop(
        "preregistration_digest",None)
    if (execution_digest!=semantic_digest(execution_body)
            or execution_digest!=receipt.get("run_preregistration_digest")
            or preregistration_digest!=semantic_digest(preregistration_body)
            or preregistration_digest!=execution_digest
            or preregistration_body!=execution_body
            or execution_plan.get("freeze_digest")!=receipt.get("freeze_digest")
            or execution_plan.get("target_request_digest")!=receipt.get("target_request_digest")
            or execution_plan.get("target_task_digest")!=receipt.get("target_task_digest")
            or execution_plan.get("arm_order")!=list(_ARMS)
            or execution_plan.get("output_schema_digest")!=_digest(_OUTPUT_SCHEMA)
            or execution_plan.get("model_identity")!=receipt.get("model_identity")):
        raise ValueError("experience_target_score_preregistration_invalid")
    executable_candidate_binding=execution_plan.get(
        "executable_candidate_binding")
    executable_candidate_required=execution_plan.get(
        "executable_candidate_required",False)
    if (type(executable_candidate_required) is not bool
            or (executable_candidate_required
                and executable_candidate_binding is None)):
        raise ValueError("experience_target_candidate_requirement_invalid")
    plan=_read(heldout_root/"heldout-plan.json")
    frozen_candidate=None
    if executable_candidate_binding is not None:
        if (req_path.is_symlink()
                or hashlib.sha256(req_path.read_bytes()).hexdigest()
                    != executable_candidate_binding.get(
                    "request_file_sha256")):
            raise ValueError("experience_target_candidate_request_file_mismatch")
        frozen_candidate=_verify_frozen_executable_candidate(run_root, {
            "executable_candidate_binding":executable_candidate_binding,
            "heldout_plan_digest":plan.get("plan_digest"),
            "target_request_digest":receipt.get("target_request_digest"),
            "target_task_digest":receipt.get("target_task_digest"),
        })
        if frozen_candidate is None:
            raise ValueError("experience_target_frozen_candidate_missing")
    verified={}
    for row in receipt["calls"]:
        arm=row.get("arm")
        if (arm not in _ARMS or arm in verified
                or row.get("prompt_digest")!=execution_plan.get("prompt_digests",{}).get(arm)
                or row.get("receipt_status")!="admitted_completed"
                or row.get("output_truncated") is not False
                or row.get("fallback_occurred") is not False):
            raise ValueError("experience_target_score_call_roster_invalid")
        call_path=run_root/(f"{row['sequence']:02d}-{arm}-call.json")
        call=_read(call_path,maximum=524288)
        if call.get("receipt_id")!=row.get("receipt_id") or call.get("receipt_digest")!=row.get("receipt_digest") or call.get("request_id")!=row.get("request_id") or call.get("request_digest")!=row.get("request_digest"):
            raise ValueError("experience_target_score_call_file_mismatch")
        historical=verify_rootless_historical_invocation_receipt(
            cycle_root=run_root,receipt_id=row["receipt_id"],
            receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],
            expected_request_digest=row["request_digest"],expected_active_model_identity=receipt["model_identity"])
        request=historical.get("request",{}); linkage=request.get("linkage",{})
        upstream=request.get("upstream_evidence",{})
        if (semantic_digest(request.get("structured_output_schema"))!=semantic_digest(_OUTPUT_SCHEMA)
                or linkage.get("experiment_run_id")!=receipt.get("run_id")
                or linkage.get("arm")!=arm or linkage.get("prompt_digest")!=row.get("prompt_digest")
                or linkage.get("answer_keys_included") is not False
                or linkage.get("executable_candidate_digest")
                    != (executable_candidate_binding or {}).get("candidate_digest")
                or upstream.get("executable_candidate_digest")
                    != (executable_candidate_binding or {}).get("candidate_digest")
                or upstream.get("executable_candidate_preparation_receipt_digest")
                    != (executable_candidate_binding or {}).get(
                        "preparation_receipt_digest")):
            raise ValueError("experience_target_score_receipt_binding_invalid")
        verified[arm]={"row":row,"receipt":historical}
    if set(verified)!=set(_ARMS):
        raise ValueError("experience_target_score_complete_roster_required")

    # First open of the held-out scoring key occurs only after full verification.
    key_path=heldout_root/"scoring-key"/"answer-key.json"
    if hashlib.sha256(key_path.read_bytes()).hexdigest()!=plan.get("private_key_file_sha256"):
        raise ValueError("experience_target_score_key_digest_mismatch")
    key=_read(key_path)
    if key.get("task_digest")!=descriptor.get("task_digest") or key.get("probe_inputs")!=descriptor.get("probe_inputs"):
        raise ValueError("experience_target_score_key_task_mismatch")
    support_examples=req.get("target_support_examples")
    answer_function_identifiable=False
    if support_examples is not None:
        if (not isinstance(support_examples,list) or len(support_examples)!=2
                or any(not isinstance(item,dict) or set(item)!={
                        "probe_input","observed_answer","evaluator_correct"}
                    or type(item.get("probe_input")) is not int
                    or type(item.get("observed_answer")) is not int
                    or item.get("evaluator_correct") is not True
                    for item in support_examples)
                or len({item["probe_input"] for item in support_examples})!=2
                or {item["probe_input"] for item in support_examples}.intersection(
                    descriptor.get("probe_inputs",[]))
                or plan.get("target_support_example_count")!=2
                or plan.get("target_support_example_digest")!=_digest(support_examples)
                or plan.get("answer_function_identifiability")
                    !="two_distinct_affine_support_pairs"):
            raise ValueError("experience_target_score_support_binding_invalid")
        x1,x2=(item["probe_input"] for item in support_examples)
        y1,y2=(item["observed_answer"] for item in support_examples)
        numerator,denominator=y2-y1,x2-x1
        answer_function_identifiable=(numerator%denominator==0
            and numerator//denominator==key["multiplier"]
            and y1-key["multiplier"]*x1==key["offset"])
        if not answer_function_identifiable:
            raise ValueError("experience_target_score_support_does_not_identify_key")
    task=ObjectivePredictionTask(multiplier=key["multiplier"],offset=key["offset"],
        probe_input=key["probe_inputs"][0],additional_probe_inputs=tuple(key["probe_inputs"][1:]),
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        requires_task_family_history=True,
        family_contract_version=plan.get("family_contract_version", 5),
        commitment_nonce=key["commitment_nonce"])
    if (task.public_descriptor()!=descriptor
            or key.get("expected_probe_outputs")!=[
                key["multiplier"]*value+key["offset"]
                for value in key["probe_inputs"]]):
        raise ValueError("experience_target_score_private_task_binding_invalid")
    specification=task.specification()
    executable_candidate_score=None
    if frozen_candidate is not None:
        from work.executable_developmental_candidate import execute
        candidate, candidate_request=frozen_candidate
        from work.executable_developmental_candidate import _digest as _candidate_digest
        if (_digest({k:v for k,v in candidate_request.items()
                    if k!="request_digest"})
                != executable_candidate_binding.get("request_digest")
                or candidate_request!=req
                or candidate.get("activation",{}).get("task_family_id")
                    != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY):
            raise ValueError("experience_target_candidate_scoring_binding_invalid")
        candidate_result=execute(candidate,request=candidate_request,
            task_family_id=descriptor["task_family_id"],
            task_digest=descriptor["task_digest"],
            probe_inputs=descriptor["probe_inputs"])
        candidate_answers=candidate_result.get("answers")
        if (candidate_result.get("status")
                != "candidate_executed_for_bound_task"
                or candidate_result.get("applicability")!="PASS"
                or not isinstance(candidate_answers,list)
                or len(candidate_answers)!=len(key["expected_probe_outputs"])):
            raise ValueError("experience_target_candidate_execution_invalid")
        candidate_score_body={
            "schema_version":"sentientos.executable_candidate_target_score:v2",
            "status":"preinference_candidate_scored_after_model_receipt_verification",
            "target_task_digest":descriptor["task_digest"],
            "target_request_digest":executable_candidate_binding["request_digest"],
            "candidate_digest":executable_candidate_binding["candidate_digest"],
            "mechanism_digest":candidate.get("mechanism_digest") or
                _candidate_digest(candidate.get("mechanism")),
            "task_family_id":descriptor["task_family_id"],
            "recurrence_context_id":candidate.get("activation", {}).get(
                "recurrence_context_id"),
            "recurrence_context_status":candidate.get("activation", {}).get(
                "recurrence_context_status"),
            "preparation_receipt_digest":executable_candidate_binding[
                "preparation_receipt_digest"],
            "run_digest":rd,
            "run_preregistration_digest":execution_digest,
            "answer_digest":candidate_result["answer_digest"],
            "correct_count":sum(left==right for left,right in zip(
                candidate_answers,key["expected_probe_outputs"])),
            "probe_count":len(key["expected_probe_outputs"]),
            "model_inference_performed":False,
            "candidate_authority":False,"execution_authority":False,
            "resident_integration":False,"answer_values_included":False,
            "answer_vectors_included":False}
        executable_candidate_score={**candidate_score_body,
            "score_digest":semantic_digest(candidate_score_body)}
    score_rows=[]
    for arm in _ARMS:
        hist=verified[arm]["receipt"]
        output=hist.get("output_text")
        plan_body={"schema_version":"sentientos.experience_induction_target_scoring_plan:v1",
            "run_digest":rd,"arm":arm,"target_task_digest":descriptor["task_digest"],
            "key_file_digest":plan["private_key_file_sha256"],
            "task_specification_digest":semantic_digest(specification)}
        scored=_objective_score({"task":specification,"task_descriptor":descriptor,
            "plan_digest":semantic_digest(plan_body)},output,hist.get("output_digest"),
            output_truncated=hist.get("output_truncated",False))
        score_rows.append({"arm":arm,"receipt_id":verified[arm]["row"]["receipt_id"],
            "score":scored})
    summary=[]
    for row in score_rows:
        s=row["score"]
        answers=s.get("answer")
        input_copy_count = wrong_input_copy_count = correct_input_copy_count = None
        if isinstance(answers, list) and len(answers) == len(descriptor["probe_inputs"]):
            input_copy_count = sum(type(answer) is int and answer == probe
                for probe, answer in zip(descriptor["probe_inputs"], answers))
            wrong_input_copy_count = sum(type(answer) is int
                and answer == probe and answer != expected
                for probe, answer, expected in zip(descriptor["probe_inputs"],
                    answers, key["expected_probe_outputs"]))
            correct_input_copy_count = input_copy_count - wrong_input_copy_count
        result={"arm":row["arm"],"status":s.get("status"),
            "correct_count":s.get("correct_count"),"probe_count":s.get("probe_count"),
            "answered_count":s.get("answered_count"),"abstained_count":s.get("abstained_count"),
            "input_copy_count":input_copy_count,
            "wrong_input_copy_count":wrong_input_copy_count,
            "correct_input_copy_count":correct_input_copy_count,
            "score_digest":s.get("score_digest")}
        summary.append(result)
    result_body={"schema_version":"sentientos.experience_induction_target_score:v5",
        "status":"ten_arm_target_scored_after_receipt_verification",
        "run_digest":rd,"target_task_digest":descriptor["task_digest"],
        "arms":summary,"answer_key_opened_after_receipt_verification":True,
        "candidate_authority":False,"resident_integration":False,
        "heldout_block_consumed":True}
    if executable_candidate_score is not None:
        result_body["executable_candidate"]=executable_candidate_score
    output_path=run_root/"target-score.json"
    score_document={**result_body,"score_digest":semantic_digest(result_body)}
    if output_path.exists():
        if _read(output_path)!=score_document:
            raise ValueError("experience_target_existing_score_mismatch")
    else:
        _write(output_path,score_document)
    candidate_counterexample_receipt=None
    if executable_candidate_score is not None:
        candidate_counterexample_receipt=build_candidate_counterexample_receipt(
            candidate_score=executable_candidate_score,
            target_score=score_document,
            target_request_digest=executable_candidate_binding["request_digest"],
            candidate_digest=executable_candidate_binding["candidate_digest"],
            preparation_receipt_digest=executable_candidate_binding[
                "preparation_receipt_digest"])
    if candidate_counterexample_receipt is not None:
        counterexample_path=run_root/"executable-candidate-counterexample-receipt.json"
        if counterexample_path.exists():
            if _read(counterexample_path)!=candidate_counterexample_receipt:
                raise ValueError("experience_target_existing_counterexample_receipt_mismatch")
        else:
            _write(counterexample_path,candidate_counterexample_receipt)
    return {"status":result_body["status"],"arm_results":[{
        "arm":x["arm"],"status":x["status"],"correct":x["correct_count"],
        "answered":x["answered_count"],"abstained":x["abstained_count"]} for x in summary],
        "score_digest":semantic_digest(result_body),"output_path":str(output_path),
        "answer_function_identifiable":answer_function_identifiable,
        "executable_candidate_score":({
            "correct_count":executable_candidate_score["correct_count"],
            "probe_count":executable_candidate_score["probe_count"],
            "candidate_digest":executable_candidate_score["candidate_digest"],
            "score_digest":executable_candidate_score["score_digest"]}
            if executable_candidate_score is not None else None),
        "candidate_counterexample_receipt_digest":(
            candidate_counterexample_receipt["receipt_digest"]
            if candidate_counterexample_receipt is not None else None),
        "candidate_authority":False,"resident_integration":False}


def audit_responses(*, run_root: Path) -> dict[str, Any]:
    """Classify answer-contract validity without reading the scoring key."""
    receipt = _read(run_root / "run-receipt.json")
    body = dict(receipt); recorded = body.pop("run_digest", None)
    from sentientos.local_runtime_provisioning import semantic_digest
    if (recorded != semantic_digest(body)
            or receipt.get("status") != "all_ten_target_calls_completed"
            or receipt.get("arms") != list(_ARMS)):
        raise ValueError("experience_target_response_audit_run_invalid")
    rows=[]
    for call_row in receipt.get("calls", []):
        arm=call_row.get("arm")
        call=_read(run_root/(f"{call_row['sequence']:02d}-{arm}-call.json"),maximum=524288)
        text=call.get("receipt",{}).get("output_text")
        counts={"json_invalid":0,"field_set_invalid":0,
            "answer_count_invalid":0,"answer_value_invalid":0}
        try:
            from sentientos.strict_json import strict_json_loads
            parsed=strict_json_loads(text)
        except (TypeError,ValueError,json.JSONDecodeError):
            parsed=None; counts["json_invalid"]=1
        if isinstance(parsed,dict):
            if set(parsed)!={"answers"}:
                counts["field_set_invalid"]=1
            answers=parsed.get("answers")
            if not isinstance(answers,list) or len(answers)!=12:
                counts["answer_count_invalid"]=1; answers=[]
            if any(type(x) is not int and x is not None for x in answers):
                counts["answer_value_invalid"]=1
        valid=not any(counts.values())
        rows.append({"arm":arm,"contract_valid":valid,
            "failure_counts":{k:v for k,v in counts.items() if v}})
    report_body={"schema_version":"sentientos.experience_induction_target_response_audit:v4",
        "status":"all_target_responses_contract_audited_without_key",
        "run_digest":recorded,"arms":rows,"answer_key_read":False,
        "scoring_performed":False}
    output=run_root/"target-response-contract-audit.json"
    _write(output,{**report_body,"audit_digest":_digest(report_body)})
    return {"status":report_body["status"],"contract_valid_arms":sum(
        r["contract_valid"] for r in rows),"arm_count":len(rows),
        "answer_key_read":False,"output_path":str(output)}


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    p=sub.add_parser("prepare"); p.add_argument("--heldout-root",type=Path,required=True)
    p.add_argument("--source-packet",type=Path,required=True); p.add_argument("--induction-root",type=Path,required=True)
    p.add_argument("--workspace",type=Path,required=True); p.add_argument("--tokenizer",type=Path,required=True)
    p.add_argument("--model",type=Path,required=True); p.add_argument("--output-root",type=Path,required=True)
    p.add_argument("--tokenizer-url",default=None,
        help=("reuse a resident CPU llama.cpp /tokenize endpoint; without "
            "this option the tokenizer CLI starts a process for each count"))
    p.add_argument("--tokenizer-identity",type=Path,
        help="private snapshot binding the persistent CPU tokenizer process")
    p.add_argument("--require-executable-candidate",action="store_true")
    r=sub.add_parser("run"); r.add_argument("--freeze-root",type=Path,required=True); r.add_argument("--workspace",type=Path,required=True)
    r.add_argument("--manifest",type=Path,required=True); r.add_argument("--api-base",default="http://127.0.0.1:11434")
    r.add_argument("--gpu-layers",type=int,default=40)
    a=sub.add_parser("audit"); a.add_argument("--freeze-root",type=Path,required=True)
    a.add_argument("--tokenizer",type=Path,required=True); a.add_argument("--model",type=Path,required=True)
    a.add_argument("--tokenizer-url",default=None,
        help=("reuse a resident CPU llama.cpp /tokenize endpoint; without "
            "this option the tokenizer CLI starts a process for each count"))
    a.add_argument("--tokenizer-identity",type=Path,
        help="same private process snapshot supplied during preparation")
    s=sub.add_parser("score"); s.add_argument("--heldout-root",type=Path,required=True); s.add_argument("--run-root",type=Path,required=True); s.add_argument("--workspace",type=Path,required=True)
    aa=sub.add_parser("audit-response"); aa.add_argument("--run-root",type=Path,required=True)
    args=parser.parse_args()
    if args.action=="prepare":
        if (args.tokenizer_url is None) != (args.tokenizer_identity is None):
            parser.error("--tokenizer-url and --tokenizer-identity must be supplied together")
        result=prepare(heldout_root=args.heldout_root,source_packet_path=args.source_packet,
            induction_root=args.induction_root,workspace=args.workspace,tokenizer=args.tokenizer,
            model=args.model,output_root=args.output_root,
            tokenizer_url=args.tokenizer_url,
            tokenizer_identity=(_read(args.tokenizer_identity)
                if args.tokenizer_identity is not None else None),
            require_executable_candidate=args.require_executable_candidate)
    elif args.action=="run":
        result=run(freeze_root=args.freeze_root,workspace=args.workspace,manifest=args.manifest,
            api_base=args.api_base,gpu_layers=args.gpu_layers)
    elif args.action=="audit":
        if (args.tokenizer_url is None) != (args.tokenizer_identity is None):
            parser.error("--tokenizer-url and --tokenizer-identity must be supplied together")
        result=audit(freeze_root=args.freeze_root,tokenizer=args.tokenizer,
            model=args.model,tokenizer_url=args.tokenizer_url,
            tokenizer_identity=(_read(args.tokenizer_identity)
                if args.tokenizer_identity is not None else None))
    elif args.action=="audit-response":
        result=audit_responses(run_root=args.run_root)
    else:
        result=score(heldout_root=args.heldout_root,run_root=args.run_root,
            workspace=args.workspace)
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
