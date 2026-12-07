"""Run the five frozen experience-induction calls through rootless Ollama governance.

The runner accepts only the five privately prepared method packets, their
token-parity audit, a local Ollama manifest, and a private workspace.
It makes no target probes, reads no answer keys, and grants no candidate
authority. Every call is persisted through the rootless governed invoker.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import shutil
import sys
import uuid
import urllib.parse
import urllib.request
from typing import Any

_GENERATION_TOKENS = 2048


_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from sentientos.strict_json import strict_json_loads

def _digest_file(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def _validated_api_base(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("experience_induction_ollama_endpoint_invalid")
    parsed = urllib.parse.urlsplit(value)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("experience_induction_ollama_endpoint_invalid") from exc
    if (parsed.scheme != "http" or not address.is_loopback
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment or port not in {11434, 11435}):
        raise ValueError("experience_induction_ollama_endpoint_invalid")
    return f"http://{address}:{port}"


def _write_json(path: Path, value: Any) -> None:
    encoded = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_048_576:
        raise ValueError("experience_induction_input_file_invalid")
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("experience_induction_input_json_invalid")
    return value


def _private_child(parent: Path, name: str) -> Path:
    from sentientos.rootless_experimental_local_model import (
        verify_private_experiment_directory,
    )
    if (not isinstance(name, str) or not name or name in {".", ".."}
            or Path(name).name != name or "/" in name or "\\" in name):
        raise ValueError("experience_induction_child_name_invalid")
    parent = Path(parent)
    verify_private_experiment_directory(parent)
    parent = parent.resolve(strict=True)
    if os.name == "nt":
        from sentientos.windows_handle_custody import ensure_private_child_directory
        return ensure_private_child_directory(parent, name)

    child = parent / name
    if child.is_symlink():
        raise ValueError("experience_induction_child_symlink_forbidden")
    try:
        child.mkdir(mode=0o700)
    except FileExistsError:
        pass
    verify_private_experiment_directory(child)
    metadata = child.stat()
    if (metadata.st_uid != os.geteuid()
            or metadata.st_mode & 0o077):
        raise ValueError("experience_induction_child_not_private")
    return child.resolve(strict=True)


def run(*, packet_dir: Path, token_audit_path: Path, workspace: Path,
        manifest_source: Path, model_tag: str, gpu_layers: int,
        preceding_attempts: list[str],
        api_base: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    from sentientos.local_model_authority import (
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
    )
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        RootlessExperimentalOllamaEpistemicSession,
    )
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from work.audit_token_matched_experience_induction_packets import (
        _METHODS_REQUIRED, _read_method_packets, _verify_packet,
    )
    from work.experience_induction_method_packets import (
        SCHEMA_VERSION,
        decode_experience_induction_method_output,
        experience_induction_method_output_schema,
    )
    from work.audit_token_matched_representation_prompts import (
        _render_pinned_hermes_prompt,
    )
    from work.negative_guidance_intervention import digest

    api_base = _validated_api_base(api_base)

    verify_private_experiment_directory(workspace)
    verify_private_experiment_directory(packet_dir)
    verify_private_experiment_directory(packet_dir.parent)
    packets = _read_method_packets(packet_dir)
    audit = _read_json(token_audit_path)
    audit_body = dict(audit)
    audit_digest = audit_body.pop("audit_digest", None)
    if (audit.get("schema_version")
            != "sentientos.experience_induction_prompt_audit:v1"
            or audit.get("status")
                != "same_source_and_pinned_prompt_token_parity_verified"
            or audit.get("model_context_tokens") != 8192
            or audit.get("generation_reserve_tokens") != _GENERATION_TOKENS
            or audit.get("common_input_token_count", 8192)
                + _GENERATION_TOKENS > 8192
            or audit.get("inference_performed") is not False
            or digest(audit_body) != audit_digest):
        raise ValueError("experience_induction_token_audit_invalid")
    if len(packets) != 5 or set(packets) != set(_METHODS_REQUIRED):
        raise ValueError("experience_induction_method_set_invalid")

    verified: dict[str, dict[str, Any]] = {}
    encoded_requests: dict[str, bytes] = {}
    source_digest: str | None = None
    source_audit_digest: str | None = None
    source_cases_digest: str | None = None
    for method in sorted(packets):
        packet = packets[method]
        if packet.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("experience_induction_legacy_packet_not_runnable")
        source, encoded = _verify_packet(packet, method=method)
        if source_digest is None:
            source_digest = packet["source_packet_digest"]
            source_cases_digest = packet["source_cases_digest"]
            source_audit_digest = packet["source_verification_audit_digest"]
        elif (packet["source_packet_digest"] != source_digest
                or packet["source_cases_digest"] != source_cases_digest
                or packet["source_verification_audit_digest"]
                    != source_audit_digest):
            raise ValueError("experience_induction_source_set_mismatch")
        verified[method] = source
        encoded_requests[method] = encoded
    if (audit.get("source_packet_digest") != source_digest
            or audit.get("source_cases_digest") != source_cases_digest
            or audit.get("source_verification_audit_digest")
                != source_audit_digest):
        raise ValueError("experience_induction_audit_source_mismatch")
    audit_methods = audit.get("methods")
    if not isinstance(audit_methods, list) or len(audit_methods) != len(packets):
        raise ValueError("experience_induction_audit_method_set_invalid")
    audit_rows = {row.get("method"): row for row in audit_methods
        if isinstance(row, dict)}
    if set(audit_rows) != set(packets):
        raise ValueError("experience_induction_audit_method_set_invalid")
    for method, packet in packets.items():
        prompt = _render_pinned_hermes_prompt(
            template_digest=audit.get("template_digest"),
            system_content=b"", user_content=encoded_requests[method])
        audit_row = audit_rows[method]
        if (audit_row.get("prompt_digest") !=
                "sha256:" + hashlib.sha256(prompt).hexdigest()
                or audit_row.get("prompt_utf8_bytes") != len(prompt)
                or audit_row.get("token_count") !=
                    audit.get("common_input_token_count")):
            raise ValueError("experience_induction_prompt_audit_binding_invalid")

    if (manifest_source.is_symlink() or not manifest_source.is_file()
            or not model_tag or len(model_tag) > 128
            or type(gpu_layers) is not int or not 0 <= gpu_layers <= 128):
        raise ValueError("experience_induction_model_configuration_invalid")
    manifest_digest = _digest_file(manifest_source)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(api_base + "/api/tags",
        method="GET")
    with opener.open(request, timeout=5) as response:
        tags_payload = strict_json_loads(
            response.read(1_048_576).decode("utf-8"))
    matching = [row for row in tags_payload.get("models", [])
        if isinstance(row, dict) and row.get("name") == model_tag
        and row.get("digest") == manifest_digest]
    if len(matching) != 1:
        raise ValueError("experience_induction_ollama_manifest_mismatch")
    request = urllib.request.Request(api_base + "/api/version",
        method="GET")
    with opener.open(request, timeout=5) as response:
        version_payload = strict_json_loads(response.read(4096).decode("utf-8"))
    runtime_bundle = {
        "backend": "ollama-loopback",
        "api_base": api_base,
        "version": str(version_payload.get("version", "unknown")),
        "model_manifest_digest": manifest_digest,
        "runtime_attestation": "local_observation_only",
    }
    runtime_digest = semantic_digest(runtime_bundle)

    data_root = _private_child(workspace, "sentientos-data")
    rootless_root = _private_child(data_root, "rootless-experimental")
    if EXPERIMENT_ROOT.resolve() != rootless_root.resolve():
        raise ValueError("experience_induction_workspace_binding_mismatch")
    manifest_root = _private_child(rootless_root, "ollama-model-manifests")
    staged_manifest = manifest_root / (manifest_digest + ".json")
    if not staged_manifest.exists():
        with manifest_source.open("rb") as source, staged_manifest.open("xb") as target:
            shutil.copyfileobj(source, target)
    if staged_manifest.is_symlink() or _digest_file(staged_manifest) != manifest_digest:
        raise ValueError("experience_induction_staged_manifest_mismatch")
    run_root = _private_child(rootless_root,
        "experience-induction-" + uuid.uuid4().hex[:20])
    _write_json(run_root / "token-audit.json", audit)
    preregistration_root_digest = None
    session_id = "rootless-cognition-session-" + uuid.uuid4().hex[:24]
    run_id = "rootless-cognition-cycle-" + uuid.uuid4().hex[:20]
    session_binding = {
        "schema_version": "sentientos.rootless_experimental_cognition_session:v1",
        "session_id": session_id, "run_id": run_id,
        "preregistration_digest": "0" * 64,
        "model_manifest_digest": manifest_digest,
        "runtime_bundle_digest": runtime_digest,
        "active_model_identity_digest": "0" * 64,
        "purpose": ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,
        "production_authority": False,
        "eligible_as_production_serving_evidence": False,
    }
    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = "42"
    session = RootlessExperimentalOllamaEpistemicSession(
        model_manifest_path=staged_manifest, model_name=model_tag,
        root=run_root, session_binding=session_binding,
        developmental_cycle=True, gpu_layers=gpu_layers,
        ollama_api_base=api_base)
    try:
        identity = dict(session.observed_current_model_identity())
        preregistration = {
            "schema_version": "sentientos.experience_induction_preregistration:v1",
            "run_id": run_id, "session_id": session_id,
            "model_manifest_digest": manifest_digest,
            "runtime_bundle_digest": runtime_digest,
            "model_identity": identity,
            "model_tag": model_tag,
            "model_context_tokens": 8192,
            "generation_reserve_tokens": _GENERATION_TOKENS,
            "max_new_tokens": _GENERATION_TOKENS,
            "output_schema_digests": {method: digest(
                experience_induction_method_output_schema(method,
                    source_packet=packets[method]["request"]["source_packet"]))
                for method in sorted(packets)},
            "temperature": 0,
            "top_p": 1,
            "backend_seed": 42,
            "gpu_layers": gpu_layers,
            "api_base": api_base,
            "cpu_threads": 5,
            "keep_alive": "15m",
            "think": False,
            "timeout_seconds": 180,
            "source_packet_digest": source_digest,
            "source_cases_digest": source_cases_digest,
            "source_verification_audit_digest": source_audit_digest,
            "prompt_audit_digest": audit_digest,
            "method_packet_digests": {
                method: packets[method]["method_packet_digest"]
                for method in sorted(packets)},
            "arm_order": ["reflexion", "expel_insight", "autoguide",
                "plugmem_typed", "reasoningbank"],
            "allowed_invocation_purposes": [
                "resident_developmental_interpretation"],
            "target_probes_included": False,
            "answer_keys_included": False,
            "candidate_authority": False,
            "resident_integration": False,
            "uncompleted_prior_attempts_excluded_from_scoring":
                list(preceding_attempts),
        }
        preregistration_root_digest = semantic_digest(preregistration)
        _write_json(run_root / "preregistration.json", {
            **preregistration,
            "preregistration_digest": preregistration_root_digest,
        })
        session_binding = session.bind_preregistration_digest(
            preregistration_root_digest)
        _write_json(run_root / "session-binding.json", session_binding)

        from sentientos.local_model_authority import (
            ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
        )
        purpose = ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        call_rows = []
        for method in preregistration["arm_order"]:
            packet = packets[method]
            source_packet, encoded_request = _verify_packet(packet, method=method)
            prompt = encoded_request.decode("utf-8", errors="strict")
            output_schema = experience_induction_method_output_schema(method,
                source_packet=packet["request"]["source_packet"])
            output_schema_digest = digest(output_schema)
            correlation_id = "experience-induction-" + method + "-" + uuid.uuid4().hex[:16]
            budget = LocalModelInvocationBudget(
                max_input_chars=48_000, max_output_chars=8000,
                max_new_tokens=_GENERATION_TOKENS, timeout_seconds=180,
                max_calls_per_correlation=1)
            request = session.build_request(
                purpose=purpose, prompt=prompt,
                caller="sentientos_experience_induction_research",
                correlation_id=correlation_id,
                lifecycle_phase="experimental_induction",
                expected_output_format="json", budget=budget,
                structured_output_schema=output_schema,
                upstream_evidence={
                    "source_packet_digest": source_digest,
                    "source_cases_digest": source_cases_digest,
                    "source_verification_audit_digest": source_audit_digest,
                    "method_packet_digest": packet["method_packet_digest"],
                    "prompt_audit_digest": audit_digest,
                    "output_schema_digest": output_schema_digest,
                },
                linkage={"experiment_run_id": run_id,
                    "induction_method": method,
                    "output_schema_digest": output_schema_digest,
                    "target_probes_included": False,
                    "answer_keys_included": False})
            receipt = session.invoke(request, persist=True,
                include_output_in_receipt=True)
            session.verify_persisted_invocation_receipt(
                receipt.receipt_id, receipt.receipt_digest,
                expected_request_id=request.request_id,
                expected_request_digest=request.request_digest,
                expected_active_model_identity=identity)
            row: dict[str, Any] = {
                "method": method,
                "method_packet_digest": packet["method_packet_digest"],
                "output_schema_digest": output_schema_digest,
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
            if (receipt.status == "admitted_completed"
                    and receipt.output_text is not None
                    and receipt.output_truncated is False
                    and receipt.fallback_occurred is False):
                try:
                    candidate = decode_experience_induction_method_output(
                        text=receipt.output_text, method_packet=packet,
                        expected_method_packet_digest=packet[
                            "method_packet_digest"])
                    candidate_path = run_root / (method + "-candidate.json")
                    _write_json(candidate_path, candidate)
                    row["candidate_digest"] = candidate["candidate_digest"]
                    row["candidate_decode_status"] = "decoded_non_authoritative_candidate"
                except (TypeError, ValueError, json.JSONDecodeError) as exc:
                    row["candidate_decode_status"] = "rejected"
                    row["candidate_rejection_code"] = str(exc)[:160]
            else:
                row["candidate_decode_status"] = "not_decoded"
            _write_json(run_root / (method + "-call.json"), {
                **row, "receipt": receipt.to_dict(include_output=True),
            })
            call_rows.append(row)
            if receipt.status != "admitted_completed":
                break

        status = ("all_induction_calls_completed" if len(call_rows) == 5
            and all(row["receipt_status"] == "admitted_completed"
                for row in call_rows) else "induction_series_incomplete")
        body = {
            "schema_version": "sentientos.experience_induction_run_receipt:v1",
            "status": status,
            "run_id": run_id,
            "preregistration_digest": preregistration_root_digest,
            "model_identity": identity,
            "source_packet_digest": source_digest,
            "source_cases_digest": source_cases_digest,
            "source_verification_audit_digest": source_audit_digest,
            "prompt_audit_digest": audit_digest,
            "calls": call_rows,
            "target_probes_included": False,
            "answer_keys_included": False,
            "inference_performed": bool(call_rows),
            "candidate_authority": False,
            "resident_integration": False,
            "held_out_evaluation_performed": False,
            "run_directory": str(run_root),
        }
        report = {**body, "run_digest": semantic_digest(body)}
        _write_json(run_root / "run-receipt.json", report)
        return {"status": status, "run_id": run_id,
            "run_digest": report["run_digest"],
            "completed_call_count": len(call_rows),
            "decoded_candidate_count": sum(row.get(
                "candidate_decode_status") ==
                "decoded_non_authoritative_candidate" for row in call_rows),
            "run_directory": str(run_root),
            "held_out_evaluation_performed": False}
    finally:
        session.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--token-audit", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--model-tag", required=True)
    parser.add_argument("--gpu-layers", type=int, default=0)
    parser.add_argument("--api-base", default="http://127.0.0.1:11434")
    parser.add_argument("--preceding-attempt", action="append", default=[])
    args = parser.parse_args()
    workspace = args.workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = "42"
    try:
        result = run(packet_dir=args.packet_dir.resolve(strict=True),
            token_audit_path=args.token_audit.resolve(strict=True),
            workspace=workspace,
            manifest_source=args.manifest.resolve(strict=True),
            model_tag=args.model_tag, gpu_layers=args.gpu_layers,
            preceding_attempts=args.preceding_attempt,
            api_base=args.api_base)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "all_induction_calls_completed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
