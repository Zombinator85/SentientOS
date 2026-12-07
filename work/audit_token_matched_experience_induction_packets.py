"""Audit source and token parity across induction-method prompts.

The input directory must contain exactly one private JSON packet for each
supported induction method. This audit performs no model inference, reads no
target probes or answer keys, and grants no candidate authority. Token counts
use the pinned CLI by default or a caller-owned local server endpoint. An
externally captured process snapshot can bind the latter's declared runtime
identity; the snapshot is not self-authenticating.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.windows_handle_custody import read_regular_files
from sentientos.strict_json import strict_json_loads
from work.audit_token_matched_representation_prompts import (
    MODEL_BLOB_SHA256,
    TOKENIZER_EXE_SHA256,
    _sha256_file,
    _ollama_template_identity,
    _render_pinned_hermes_prompt,
    _token_count,
    _verify_private_directory,
    _write_private_report,
)
from work.experience_induction_method_packets import (
    LEGACY_SCHEMA_VERSION,
    PREVIOUS_SCHEMA_VERSION,
    SCHEMA_VERSION,
    _METHODS,
    _compact_source_view,
    _method_instruction,
    _verified_source_packet,
)
from work.negative_guidance_intervention import digest


_METHODS_REQUIRED = frozenset(_METHODS)
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _read_method_packets(directory: Path) -> dict[str, dict[str, Any]]:
    private = _verify_private_directory(directory)
    if os.name == "nt":
        rows = read_regular_files(private, max_entries=5,
            max_file_bytes=65_536, max_total_bytes=327_680,
            suffix="", require_private_acl=True)
        if (len(rows) != 5 or any(not name.endswith(".json")
                for name, _ in rows)):
            raise ValueError("induction_audit_packet_directory_invalid")
    else:
        entries = sorted(private.iterdir(), key=lambda item: item.name)
        if (len(entries) != 5 or any(item.is_symlink() or not item.is_file()
                or item.suffix != ".json" for item in entries)):
            raise ValueError("induction_audit_packet_directory_invalid")
        rows = [(item.name, item.read_bytes()) for item in entries]
        if (any(len(raw) > 65_536 for _, raw in rows)
                or sum(len(raw) for _, raw in rows) > 327_680):
            raise ValueError("induction_audit_packet_directory_over_limit")
    packets: dict[str, dict[str, Any]] = {}
    for name, raw in rows:
        method = name[:-5]
        if method not in _METHODS_REQUIRED or method in packets:
            raise ValueError("induction_audit_packet_method_set_invalid")
        try:
            value = strict_json_loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, ValueError):
            raise ValueError("induction_audit_packet_json_invalid") from None
        if not isinstance(value, dict):
            raise ValueError("induction_audit_packet_json_invalid")
        packets[method] = value
    if set(packets) != _METHODS_REQUIRED:
        raise ValueError("induction_audit_packet_method_set_invalid")
    return packets


def _verify_packet(packet: dict[str, Any], *, method: str
        ) -> tuple[dict[str, Any], bytes]:
    expected = {
        "schema_version", "method", "source_packet_digest",
        "source_cases_digest", "source_verification_audit_digest",
        "verified_source_packet", "request", "request_digest",
        "request_utf8_bytes",
        "target_probes_included", "answer_keys_included",
        "candidate_authority", "resident_integration",
        "model_inference_performed", "method_packet_digest",
    }
    body = dict(packet)
    recorded = body.pop("method_packet_digest", None)
    if (set(packet) != expected or packet.get("schema_version") not in {
                SCHEMA_VERSION, PREVIOUS_SCHEMA_VERSION,
                LEGACY_SCHEMA_VERSION}
            or packet.get("method") != method
            or packet.get("target_probes_included") is not False
            or packet.get("answer_keys_included") is not False
            or packet.get("candidate_authority") is not False
            or packet.get("resident_integration") is not False
            or packet.get("model_inference_performed") is not False
            or not isinstance(recorded, str) or _SHA256.fullmatch(recorded) is None
            or digest(body) != recorded):
        raise ValueError("induction_audit_method_packet_invalid")
    request = packet.get("request")
    if (not isinstance(request, dict)
            or set(request) != {"instruction", "source_packet",
                "target_probes_included", "answer_keys_included"}
            or request.get("instruction") != _method_instruction(method,
                schema_version=packet["schema_version"])
            or request.get("target_probes_included") is not False
            or request.get("answer_keys_included") is not False
            or not isinstance(packet.get("source_verification_audit_digest"), str)
            or _SHA256.fullmatch(packet[
                "source_verification_audit_digest"]) is None):
        raise ValueError("induction_audit_request_invalid")
    try:
        source_packet = _verified_source_packet(
            packet.get("verified_source_packet"),
            expected_packet_digest=packet.get("source_packet_digest"))
    except (TypeError, ValueError):
        raise ValueError("induction_audit_source_packet_invalid") from None
    if (source_packet.get("source_cases_digest")
            != packet.get("source_cases_digest")
            or request.get("source_packet")
                != _compact_source_view(source_packet)):
        raise ValueError("induction_audit_source_packet_binding_invalid")
    encoded = json.dumps(request, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    if (packet.get("request_digest") != digest(request)
            or type(packet.get("request_utf8_bytes")) is not int
            or packet["request_utf8_bytes"] != len(encoded)
            or len(encoded) > 24_000):
        raise ValueError("induction_audit_request_binding_invalid")
    return source_packet, encoded


def audit_token_matched_experience_induction_packets(*, packet_dir: Path,
        tokenizer_path: Path, model_path: Path, ollama_path: Path,
        model_tag: str, source_packet_digest: str,
        model_context_tokens: int, generation_reserve_tokens: int,
        tokenizer_url: str | None = None,
        tokenizer_identity: dict[str, Any] | None = None
        ) -> dict[str, Any]:
    """Verify common source, pinned rendering, and equal CPU token counts."""
    if (not isinstance(source_packet_digest, str)
            or _SHA256.fullmatch(source_packet_digest) is None
            or type(model_context_tokens) is not int
            or model_context_tokens <= 0
            or type(generation_reserve_tokens) is not int
            or generation_reserve_tokens <= 0
            or generation_reserve_tokens >= model_context_tokens):
        raise ValueError("induction_audit_commitment_or_budget_invalid")
    if (tokenizer_url is None) != (tokenizer_identity is None):
        raise ValueError(
            "induction_audit_tokenizer_endpoint_identity_mismatch")
    from work.experience_induction_target_evaluation import (
        _validate_tokenizer_service_identity,
    )
    tokenizer_identity = _validate_tokenizer_service_identity(
        tokenizer_url, tokenizer_identity)
    packets = _read_method_packets(packet_dir)
    tokenizer = tokenizer_path.resolve(strict=True)
    model = model_path.resolve(strict=True)
    if (tokenizer_path.is_symlink() or model_path.is_symlink()
            or not tokenizer.is_file()
            or _sha256_file(tokenizer)
                != TOKENIZER_EXE_SHA256
            or not model.is_file()
            or model.stat().st_size != 9_001_753_536
            or _sha256_file(model)
                != MODEL_BLOB_SHA256):
        raise ValueError("induction_audit_pinned_asset_identity_mismatch")
    resolved_tag, template_digest = _ollama_template_identity(
        ollama_path=ollama_path, model_tag=model_tag, model_path=model)
    common_source: dict[str, Any] | None = None
    common_packet_digest: str | None = None
    common_cases_digest: str | None = None
    common_audit_digest: str | None = None
    rows: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(
            prefix="sentientos-induction-audit-") as temporary:
        temp_dir = Path(temporary)
        for method in sorted(packets):
            packet = packets[method]
            source, _encoded_request = _verify_packet(packet, method=method)
            if packet.get("source_packet_digest") != source_packet_digest:
                raise ValueError("induction_audit_source_packet_digest_mismatch")
            if common_source is None:
                common_source = source
                common_packet_digest = packet["source_packet_digest"]
                common_cases_digest = packet["source_cases_digest"]
                common_audit_digest = packet[
                    "source_verification_audit_digest"]
            elif (source != common_source
                    or packet["source_packet_digest"] != common_packet_digest
                    or packet["source_cases_digest"] != common_cases_digest
                    or packet["source_verification_audit_digest"] !=
                        common_audit_digest):
                raise ValueError("induction_audit_source_set_mismatch")
            prompt = _render_pinned_hermes_prompt(
                template_digest=template_digest, system_content=b"",
                user_content=json.dumps(packet["request"], ensure_ascii=False,
                    sort_keys=True, separators=(",", ":"),
                    allow_nan=False).encode("utf-8"))
            count = _token_count(prompt=prompt, tokenizer=tokenizer,
                model=model, temp_dir=temp_dir,
                tokenizer_url=tokenizer_url)
            rows.append({"method": method,
                "prompt_digest": "sha256:" + hashlib.sha256(prompt).hexdigest(),
                "prompt_utf8_bytes": len(prompt), "token_count": count})
    counts = {row["token_count"] for row in rows}
    if len(counts) != 1:
        raise ValueError("induction_audit_prompt_token_counts_unequal")
    token_count = next(iter(counts))
    if token_count + generation_reserve_tokens > model_context_tokens:
        raise ValueError("induction_audit_context_reserve_exceeded")
    body = {
        "schema_version": "sentientos.experience_induction_prompt_audit:v1",
        "status": "same_source_and_pinned_prompt_token_parity_verified",
        "source_packet_digest": common_packet_digest,
        "source_cases_digest": common_cases_digest,
        "source_verification_audit_digest": common_audit_digest,
        "method_count": len(rows), "methods": rows,
        "model_tag": resolved_tag, "template_digest": template_digest,
        "renderer": "ollama_hermes_single_user_v1",
        "tokenizer_build": ("llama.cpp b13016 Windows x64 CPU"
            if tokenizer_url is None else tokenizer_identity["server_version"]),
        "tokenizer_executable_sha256": ("sha256:" + TOKENIZER_EXE_SHA256
            if tokenizer_url is None else "sha256:" +
                tokenizer_identity["server_executable_sha256"]),
        "reference_cli_executable_sha256": "sha256:" + TOKENIZER_EXE_SHA256,
        "tokenizer_backend": ("llama.cpp_server_tokenize_endpoint"
            if tokenizer_url is not None else "llama-tokenize_cli"),
        "tokenizer_service_runtime_identity_attested": (
            tokenizer_identity is not None),
        "tokenizer_service_model_identity_attested": (
            tokenizer_identity is not None),
        "tokenizer_service_identity": tokenizer_identity,
        "tokenizer_service_identity_digest": (digest(tokenizer_identity)
            if tokenizer_identity is not None else None),
        "tokenizer_service_identity_posture": (
            "external_process_snapshot_bound_not_self_authenticated"
            if tokenizer_identity is not None else
            "unattested_external_service" if tokenizer_url is not None else
            "pinned_cli_executable"),
        "model_blob_sha256": "sha256:" + MODEL_BLOB_SHA256,
        "common_input_token_count": token_count,
        "generation_reserve_tokens": generation_reserve_tokens,
        "model_context_tokens": model_context_tokens,
        "target_probes_included": False, "answer_keys_included": False,
        "inference_performed": False, "authority": False,
        "resident_integration": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--tokenizer-url", default=None,
        help=("reuse an already-running local CPU llama.cpp /tokenize endpoint; "
            "requires --tokenizer-identity"))
    parser.add_argument("--tokenizer-identity", type=Path,
        dest="tokenizer_service_identity",
        help="externally captured CPU process snapshot for --tokenizer-url")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--ollama", type=Path, required=True)
    parser.add_argument("--model-tag", required=True)
    parser.add_argument("--source-packet-digest", required=True)
    parser.add_argument("--model-context-tokens", type=int, required=True)
    parser.add_argument("--generation-reserve-tokens", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from work.experience_induction_target_evaluation import (
        _read as _read_tokenizer_identity,
    )
    try:
        report = audit_token_matched_experience_induction_packets(
            packet_dir=args.packet_dir, tokenizer_path=args.tokenizer,
            model_path=args.model, ollama_path=args.ollama,
            model_tag=args.model_tag,
            source_packet_digest=args.source_packet_digest,
            model_context_tokens=args.model_context_tokens,
            generation_reserve_tokens=args.generation_reserve_tokens,
            tokenizer_url=args.tokenizer_url,
            tokenizer_identity=(_read_tokenizer_identity(
                args.tokenizer_service_identity)
                if args.tokenizer_service_identity is not None else None))
        _write_private_report(args.output, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"status": report["status"],
        "audit_digest": report["audit_digest"],
        "common_input_token_count": report["common_input_token_count"],
        "inference_performed": report["inference_performed"]},
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
