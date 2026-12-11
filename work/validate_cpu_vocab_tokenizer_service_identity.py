"""Validate the qualified persistent CPU vocabulary tokenizer service.

This versioned adapter does not alter the older experience-target validator.
It requires the approved external procfs snapshot and rechecks that the same
CPU-only process is still live at the declared loopback endpoint.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import stat
import urllib.parse
import urllib.request
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "work" / "cpu_vocab_tokenizer_runtime_lock_20261208.json"
LOCK_SHA256 = "95b0fa0c886265829b81b543d39b5fde52fc8c7eda8e96c381ec4cf34c2f77ef"
APPROVED_SNAPSHOT_SHA256 = "9cb8bab6cc598345d8f97de779f7ba3620d1ff40a9d7b66f8c79fdd33ad1a2b7"
APPROVED_PARITY_DIGEST = "sha256:5dc57e48b2ba3dcd39a196f957a65f59a8d4b3c12c36f91ec695e7ef0fcb5038"
WORKER_SOURCE_SHA256 = "6cd4c142ef39f79f225fe84a50be20a746bb5d90f02a76d2259b3e33c2f1d5d2"
CAPTURE_SOURCE_SHA256 = "9a04e168ec29efb764f8e33c2a6c766a5aa1a2cf6795249474661c8009ecd26b"
MODEL_BLOB_SHA256 = "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
MODEL_MANIFEST_SHA256 = "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989"
TEMPLATE_SHA256 = "2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9"
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SNAPSHOT_FIELDS = {
    "schema", "pid", "process_start_ticks", "server_executable_sha256",
    "server_version", "model_blob_sha256", "model_manifest_sha256",
    "template_digest", "host", "port", "gpu_layers", "cpu_threads",
    "command_line_sha256", "worker_source_sha256",
    "python_executable_sha256", "binding_module_sha256",
    "binding_wheel_sha256", "native_library_sha256",
    "cli_parity_receipt_digest", "capture_method",
    "capture_source_sha256", "captured_by_pid",
    "captured_by_executable_sha256", "mapped_native_library_names",
}


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    """Require health checks to terminate at the identity-bound worker."""
    def redirect_request(self, req: Any, fp: Any, code: int,
            msg: str, headers: Any, newurl: str) -> None:
        return None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _process_start_ticks(pid: int) -> int:
    raw = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    return int(raw.rsplit(") ", 1)[1].split()[19])


def _read_approved_lock() -> dict[str, Any]:
    if (LOCK_PATH.is_symlink() or not LOCK_PATH.is_file()
            or _sha256(LOCK_PATH) != LOCK_SHA256):
        raise ValueError("cpu_vocab_identity_runtime_lock_mismatch")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    qualification = lock.get("qualification") if isinstance(lock, dict) else None
    if (not isinstance(qualification, dict)
            or qualification.get("approved_for_prompt_fit") is not True
            or qualification.get("cli_parity_verified") is not True
            or qualification.get("cli_parity_receipt_digest")
                != APPROVED_PARITY_DIGEST
            or lock.get("worker_source_sha256") != WORKER_SOURCE_SHA256
            or lock.get("capture_source_sha256") != CAPTURE_SOURCE_SHA256):
        raise ValueError("cpu_vocab_identity_runtime_lock_unqualified")
    return lock


def _validate_tokenizer_service_identity(endpoint: str | None,
        identity: dict[str, Any] | None) -> dict[str, Any] | None:
    """Validate the approved snapshot and bind it to the live worker process."""
    if endpoint is None or not isinstance(identity, dict):
        raise ValueError("cpu_vocab_identity_endpoint_or_snapshot_missing")
    parsed = urllib.parse.urlsplit(endpoint)
    try:
        address = ipaddress.ip_address(parsed.hostname or "")
    except ValueError as exc:
        raise ValueError("cpu_vocab_identity_endpoint_invalid") from exc
    if (parsed.scheme != "http" or not address.is_loopback
            or parsed.path != "/tokenize" or parsed.port is None
            or parsed.username or parsed.password or parsed.query
            or parsed.fragment or identity.get("host") != parsed.hostname
            or identity.get("port") != parsed.port):
        raise ValueError("cpu_vocab_identity_endpoint_invalid")
    if (set(identity) != SNAPSHOT_FIELDS
            or hashlib.sha256(json.dumps(identity, sort_keys=True,
                separators=(",", ":")).encode("utf-8") + b"\n").hexdigest()
                != APPROVED_SNAPSHOT_SHA256
            or identity.get("schema")
                != "sentientos.cpu_llama_vocab_tokenizer_process_snapshot:v1"
            or identity.get("capture_method") != "external_procfs_snapshot_v1"
            or identity.get("capture_source_sha256") != CAPTURE_SOURCE_SHA256
            or identity.get("cli_parity_receipt_digest") != APPROVED_PARITY_DIGEST
            or identity.get("model_blob_sha256") != MODEL_BLOB_SHA256
            or identity.get("model_manifest_sha256") != MODEL_MANIFEST_SHA256
            or identity.get("template_digest") != "sha256:" + TEMPLATE_SHA256
            or identity.get("worker_source_sha256") != WORKER_SOURCE_SHA256
            or identity.get("gpu_layers") != 0
            or identity.get("cpu_threads") != 1
            or identity.get("server_version") != "llama-cpp-python 0.3.38"
            or identity.get("python_executable_sha256")
                != identity.get("server_executable_sha256")
            or identity.get("captured_by_executable_sha256")
                != identity.get("python_executable_sha256")
            or identity.get("binding_wheel_sha256")
                != "9a27213ff2b65614f3a25d87cf1721829588ed475650e84ded16a8dedb033426"
            or identity.get("native_library_sha256")
                != _read_approved_lock().get("native_library_sha256")
            or identity.get("mapped_native_library_names") != sorted(set(
                identity.get("mapped_native_library_names", [])))
            or not {"libllama.so", "libggml.so", "libggml-base.so",
                "libggml-cpu.so"}.issubset(set(
                    identity.get("mapped_native_library_names", [])))
            or any(not isinstance(identity.get(field), int)
                or identity[field] <= 0 for field in (
                    "pid", "process_start_ticks", "captured_by_pid"))
            or any(not isinstance(identity.get(field), str)
                or SHA256.fullmatch(identity[field]) is None for field in (
                    "server_executable_sha256", "python_executable_sha256",
                    "command_line_sha256", "binding_module_sha256",
                    "binding_wheel_sha256",
                    "captured_by_executable_sha256"))):
        raise ValueError("cpu_vocab_identity_snapshot_invalid")

    worker_path = ROOT / "work" / "cpu_vocab_tokenizer_worker.py"
    if (worker_path.is_symlink() or not worker_path.is_file()
            or _sha256(worker_path) != WORKER_SOURCE_SHA256):
        raise ValueError("cpu_vocab_identity_worker_source_mismatch")
    lock = _read_approved_lock()
    site_root = Path(lock["platform"]["install_target"]).resolve(strict=True)
    native_hashes = lock["native_library_sha256"]
    package_lib = site_root / "llama_cpp" / "lib"
    for filename, expected in native_hashes.items():
        library = package_lib / filename
        if (library.is_symlink() or not library.is_file()
                or _sha256(library) != expected):
            raise ValueError("cpu_vocab_identity_native_library_mismatch")
    wheel_row = next((row for row in lock.get("wheels", [])
        if row.get("sha256") == identity["binding_wheel_sha256"]), None)
    wheel_store = Path(lock["platform"]["wheel_store"])
    if (wheel_row is None
            or _sha256(wheel_store / wheel_row["filename"])
                != identity["binding_wheel_sha256"]):
        raise ValueError("cpu_vocab_identity_binding_wheel_mismatch")
    binding_module = site_root / "llama_cpp" / "__init__.py"
    if (_sha256(binding_module) != identity["binding_module_sha256"]):
        raise ValueError("cpu_vocab_identity_binding_module_mismatch")

    pid = identity["pid"]
    proc = Path(f"/proc/{pid}")
    try:
        os.kill(pid, 0)
        start_ticks = _process_start_ticks(pid)
        executable = (proc / "exe").resolve(strict=True)
        command_line = (proc / "cmdline").read_bytes()
        mappings = (proc / "maps").read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise ValueError("cpu_vocab_identity_live_process_unavailable") from exc
    mapped_paths = {line.rsplit(" ", 1)[-1] for line in mappings.splitlines()
        if "/" in line.rsplit(" ", 1)[-1]}
    mapped_native = sorted(name for name in identity[
        "mapped_native_library_names"]
        if any(str(package_lib / mapped_name) in mapped_paths
            for mapped_name in (name, name + ".1", name + ".1.0.0")))
    if (start_ticks != identity["process_start_ticks"]
            or _sha256(executable) != identity["server_executable_sha256"]
            or hashlib.sha256(command_line).hexdigest()
                != identity["command_line_sha256"]
            or os.fsencode(str(worker_path.resolve(strict=True))
                ) not in command_line.split(b"\0")
            or mapped_native != identity["mapped_native_library_names"]
            or any(any(term in path.casefold() for term in (
                "libcuda", "cublas", "nvidia")) for path in mapped_paths)):
        raise ValueError("cpu_vocab_identity_live_process_binding_mismatch")

    request = urllib.request.Request(
        f"http://{address}:{parsed.port}/health", method="GET")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _RejectRedirects())
    try:
        with opener.open(request, timeout=3) as response:
            if response.geturl() != request.full_url:
                raise ValueError("cpu_vocab_identity_health_endpoint_changed")
            health = json.loads(response.read(4096).decode("utf-8", "strict"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("cpu_vocab_identity_health_check_failed") from exc
    if (not isinstance(health, dict) or health.get("status") != "ready"
            or health.get("tokenizer_only") is not True
            or health.get("gpu_layers") != 0):
        raise ValueError("cpu_vocab_identity_health_posture_invalid")
    return dict(identity)
