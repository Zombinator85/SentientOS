"""Capture a live vocab-only tokenizer worker through Linux procfs.

The output is an unauthenticated process snapshot. It binds the worker's
self-report to the live PID, executable, command line, process start time,
source file, and loaded native libraries at capture time.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "work" / "cpu_vocab_tokenizer_runtime_lock_20261208.json"
NATIVE_LIBRARY_NAMES = (
    "libggml-base.so", "libggml-cpu.so", "libggml.so", "libllama.so",
    "libmtmd.so",
)
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _read_private_json(path: Path) -> dict[str, Any]:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise ValueError("cpu_vocab_tokenizer_snapshot_input_invalid") from exc
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_size > 64_000
                or before.st_nlink != 1):
            raise ValueError("cpu_vocab_tokenizer_snapshot_input_invalid")
        if stat.S_IMODE(before.st_mode) & 0o077:
            raise ValueError("cpu_vocab_tokenizer_snapshot_input_not_private")
        raw = stream.read(64_001)
        after = os.fstat(stream.fileno())
    identity_before = (before.st_dev, before.st_ino, before.st_size,
        before.st_mtime_ns, before.st_ctime_ns)
    identity_after = (after.st_dev, after.st_ino, after.st_size,
        after.st_mtime_ns, after.st_ctime_ns)
    if len(raw) > 64_000 or identity_before != identity_after:
        raise ValueError("cpu_vocab_tokenizer_snapshot_input_changed")
    value = json.loads(raw.decode("utf-8", "strict"))
    if not isinstance(value, dict):
        raise ValueError("cpu_vocab_tokenizer_snapshot_input_invalid")
    return value


def _process_start_ticks(pid: int) -> int:
    raw = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    return int(raw.rsplit(") ", 1)[1].split()[19])


def _write_new_private(path: Path, payload: dict[str, Any]) -> None:
    if path.is_symlink() or path.exists():
        raise ValueError("cpu_vocab_tokenizer_snapshot_output_exists")
    parent = path.parent.resolve(strict=True)
    if stat.S_IMODE(parent.stat().st_mode) & 0o077:
        raise ValueError("cpu_vocab_tokenizer_snapshot_directory_not_private")
    encoded = (json.dumps(payload, sort_keys=True, separators=(",", ":"))
        + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())


def capture(*, worker_identity_path: Path, worker_path: Path,
        site_root: Path, wheel_path: Path, output_path: Path) -> dict[str, Any]:
    if LOCK_PATH.is_symlink() or not LOCK_PATH.is_file():
        raise ValueError("cpu_vocab_tokenizer_runtime_lock_invalid")
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    capture_source = Path(__file__).resolve(strict=True)
    expected_capture = (ROOT / "work" /
        "capture_cpu_vocab_tokenizer_identity.py").resolve(strict=True)
    if (capture_source != expected_capture
            or _sha256(capture_source)
                != lock.get("capture_source_sha256")):
        raise ValueError("cpu_vocab_tokenizer_snapshot_capture_pin_mismatch")
    self_report = _read_private_json(worker_identity_path)
    if worker_path.is_symlink() or site_root.is_symlink() or wheel_path.is_symlink():
        raise ValueError("cpu_vocab_tokenizer_snapshot_asset_symlink")
    worker = worker_path.resolve(strict=True)
    expected_worker = (ROOT / "work" / "cpu_vocab_tokenizer_worker.py").resolve(strict=True)
    if worker != expected_worker or _sha256(worker) != lock.get("worker_source_sha256"):
        raise ValueError("cpu_vocab_tokenizer_snapshot_worker_pin_mismatch")
    wheel = wheel_path.resolve(strict=True)
    wheel_row = next((row for row in lock.get("wheels", [])
        if row.get("filename") == wheel.name), None)
    if (wheel_row is None
            or _sha256(wheel) != wheel_row.get("sha256")):
        raise ValueError("cpu_vocab_tokenizer_snapshot_wheel_pin_mismatch")
    pid = self_report.get("pid")
    if type(pid) is not int or pid <= 0:
        raise ValueError("cpu_vocab_tokenizer_snapshot_pid_invalid")
    proc = Path(f"/proc/{pid}")
    try:
        os.kill(pid, 0)
        start_ticks = _process_start_ticks(pid)
        executable = (proc / "exe").resolve(strict=True)
        command_line = (proc / "cmdline").read_bytes()
        mappings = (proc / "maps").read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise ValueError("cpu_vocab_tokenizer_snapshot_process_unavailable") from exc
    if (start_ticks != self_report.get("process_start_ticks")
            or _sha256(executable) != self_report.get("server_executable_sha256")
            or hashlib.sha256(command_line).hexdigest()
                != self_report.get("command_line_sha256")
            or self_report.get("worker_source_sha256")
                != lock.get("worker_source_sha256")
            or os.fsencode(str(worker)) not in command_line.split(b"\0")):
        raise ValueError("cpu_vocab_tokenizer_snapshot_process_binding_mismatch")
    package_lib = site_root.resolve(strict=True) / "llama_cpp" / "lib"
    expected_native = lock.get("native_library_sha256")
    mapped_paths = {line.rsplit(" ", 1)[-1] for line in mappings.splitlines()
        if "/" in line.rsplit(" ", 1)[-1]}
    mapped_native: list[str] = []
    for name in NATIVE_LIBRARY_NAMES:
        library = package_lib / name
        loaded_names = {name, name + ".1", name + ".1.0.0"}
        if (library.is_symlink() or not library.is_file()
                or _sha256(library) != expected_native.get(name)):
            raise ValueError("cpu_vocab_tokenizer_snapshot_native_binding_mismatch")
        if any(str(package_lib / loaded_name) in mapped_paths
                for loaded_name in loaded_names):
            mapped_native.append(name)
    if not {"libllama.so", "libggml.so", "libggml-base.so",
            "libggml-cpu.so"}.issubset(mapped_native):
        raise ValueError("cpu_vocab_tokenizer_snapshot_native_mapping_incomplete")
    if any(any(term in path.casefold() for term in (
            "libcuda", "cublas", "nvidia")) for path in mapped_paths):
        raise ValueError("cpu_vocab_tokenizer_snapshot_gpu_library_mapped")
    binding_module = site_root.resolve(strict=True) / "llama_cpp" / "__init__.py"
    if (binding_module.is_symlink() or not binding_module.is_file()
            or _sha256(binding_module)
                != self_report.get("binding_module_sha256")):
        raise ValueError("cpu_vocab_tokenizer_snapshot_binding_module_mismatch")
    required_self_report = {
        "schema", "pid", "process_start_ticks", "server_executable_sha256",
        "server_version", "model_blob_sha256", "model_manifest_sha256",
        "template_digest", "host", "port", "gpu_layers", "cpu_threads",
        "command_line_sha256", "worker_source_sha256",
        "python_executable_sha256", "binding_module_sha256",
        "binding_wheel_sha256", "native_library_sha256",
        "cli_parity_receipt_digest",
    }
    if set(self_report) != required_self_report:
        raise ValueError("cpu_vocab_tokenizer_snapshot_worker_payload_invalid")
    qualification = lock.get("qualification")
    if (not isinstance(qualification, dict)
            or type(self_report.get("gpu_layers")) is not int
            or self_report.get("gpu_layers") != 0
            or type(self_report.get("cpu_threads")) is not int
            or self_report.get("cpu_threads") != 1
            or self_report.get("host") != "127.0.0.1"
            or self_report.get("binding_wheel_sha256")
                != wheel_row.get("sha256")
            or self_report.get("native_library_sha256") != expected_native
            or self_report.get("cli_parity_receipt_digest")
                != qualification.get("cli_parity_receipt_digest")):
        raise ValueError("cpu_vocab_tokenizer_snapshot_worker_claim_mismatch")
    payload = dict(self_report)
    payload["capture_method"] = "external_procfs_snapshot_v1"
    payload["mapped_native_library_names"] = sorted(mapped_native)
    payload["capture_source_sha256"] = _sha256(Path(__file__).resolve(strict=True))
    payload["captured_by_pid"] = os.getpid()
    payload["captured_by_executable_sha256"] = _sha256(
        Path(sys.executable).resolve(strict=True))
    _write_new_private(output_path, payload)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-identity", type=Path, required=True)
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--site-root", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = capture(worker_identity_path=args.worker_identity,
        worker_path=args.worker, site_root=args.site_root,
        wheel_path=args.wheel, output_path=args.output)
    print(json.dumps({"status": "procfs_snapshot_captured",
        "pid": result["pid"], "schema": result["schema"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
