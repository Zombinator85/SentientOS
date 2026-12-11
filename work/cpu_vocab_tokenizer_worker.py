"""Serve token counts from one long-lived vocabulary-only CPU GGUF loader.

This experimental worker implements the local llama.cpp ``/tokenize`` shape.
It never constructs a completion or chat request. It is not qualified for
prompt-fit receipts until its output matches the pinned llama-tokenize CLI.
"""
from __future__ import annotations

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading
from typing import Any
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "work" / "cpu_vocab_tokenizer_runtime_lock_20261208.json"
MODEL_BLOB_SHA256 = "7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073"
MODEL_MANIFEST_SHA256 = "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989"
TEMPLATE_SHA256 = "2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9"
MAX_BODY_BYTES = 2_000_000
MAX_PROMPT_BYTES = 1_000_000
SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def _file_identity(path: Path) -> tuple[int, int, int, int, int]:
    metadata = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(metadata.st_mode):
        raise ValueError("cpu_vocab_tokenizer_asset_not_regular")
    return (metadata.st_dev, metadata.st_ino, metadata.st_size,
        metadata.st_mtime_ns, metadata.st_ctime_ns)


def _proc_start_ticks(pid: int) -> int:
    raw = Path(f"/proc/{pid}/stat").read_text(encoding="ascii")
    fields_after_command = raw.rsplit(") ", 1)[1].split()
    return int(fields_after_command[19])


def _load_lock(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64_000:
        raise ValueError("cpu_vocab_tokenizer_runtime_lock_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    qualification = (value.get("qualification")
        if isinstance(value, dict) else None)
    parity_digest = (qualification.get("cli_parity_receipt_digest")
        if isinstance(qualification, dict) else None)
    digest_valid = (isinstance(parity_digest, str)
        and re.fullmatch(r"sha256:[0-9a-f]{64}", parity_digest) is not None)
    if (not isinstance(value, dict)
            or value.get("schema_version")
                != "sentientos.cpu_vocab_tokenizer_runtime_lock:v1"
            or not isinstance(qualification, dict)
            or type(qualification.get("approved_for_prompt_fit")) is not bool
            or qualification.get("approved_for_prompt_fit")
                is not qualification.get("cli_parity_verified")
            or (qualification.get("approved_for_prompt_fit") and not digest_valid)
            or (not qualification.get("approved_for_prompt_fit")
                and parity_digest is not None)):
        raise ValueError("cpu_vocab_tokenizer_runtime_lock_invalid")
    return value


def _runtime_identity(*, lock: dict[str, Any], wheel: Path,
        template_digest: str, port: int) -> dict[str, Any]:
    import llama_cpp

    wheel_row = next((row for row in lock["wheels"]
        if row.get("filename") == wheel.name), None)
    if (wheel.is_symlink() or not wheel.is_file() or wheel_row is None
            or _sha256(wheel) != wheel_row.get("sha256")
            or llama_cpp.__version__ != lock["verified_binding_surface"]["version"]):
        raise ValueError("cpu_vocab_tokenizer_wheel_pin_mismatch")
    package_root = Path(llama_cpp.__file__).resolve(strict=True).parent
    native_hashes = lock.get("native_library_sha256")
    if not isinstance(native_hashes, dict):
        raise ValueError("cpu_vocab_tokenizer_native_pin_invalid")
    for filename, expected in native_hashes.items():
        library = package_root / "lib" / filename
        if (not SHA256.fullmatch(str(expected)) or library.is_symlink()
                or not library.is_file() or _sha256(library) != expected):
            raise ValueError("cpu_vocab_tokenizer_native_pin_mismatch")
    module_file = Path(llama_cpp.__file__).resolve(strict=True)
    worker_file = Path(__file__).resolve(strict=True)
    python_file = Path(sys.executable).resolve(strict=True)
    if template_digest != "sha256:" + TEMPLATE_SHA256:
        raise ValueError("cpu_vocab_tokenizer_template_pin_mismatch")
    return {
        "schema": "sentientos.cpu_llama_vocab_tokenizer_process_snapshot:v1",
        "pid": os.getpid(),
        "process_start_ticks": _proc_start_ticks(os.getpid()),
        "server_executable_sha256": _sha256(python_file),
        "server_version": "llama-cpp-python " + llama_cpp.__version__,
        "model_blob_sha256": MODEL_BLOB_SHA256,
        "model_manifest_sha256": MODEL_MANIFEST_SHA256,
        "template_digest": template_digest,
        "host": "127.0.0.1",
        "port": port,
        "gpu_layers": 0,
        "cpu_threads": 1,
        "command_line_sha256": hashlib.sha256(
            Path(f"/proc/{os.getpid()}/cmdline").read_bytes()).hexdigest(),
        "worker_source_sha256": _sha256(worker_file),
        "python_executable_sha256": _sha256(python_file),
        "binding_module_sha256": _sha256(module_file),
        "binding_wheel_sha256": wheel_row["sha256"],
        "native_library_sha256": dict(sorted(native_hashes.items())),
        "cli_parity_receipt_digest": lock["qualification"].get(
            "cli_parity_receipt_digest"),
    }


class _Tokenizer:
    def __init__(self, *, model_path: Path):
        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        os.environ["OMP_NUM_THREADS"] = "1"
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise ValueError("cpu_vocab_tokenizer_binding_unavailable") from exc
        self._lock = threading.Lock()
        self._model = Llama(
            model_path=str(model_path), vocab_only=True, n_gpu_layers=0,
            n_threads=1, n_threads_batch=1, verbose=False)

    def tokenize(self, text: str, *, add_special: bool,
            parse_special: bool) -> list[int]:
        raw = text.encode("utf-8", "strict")
        if len(raw) > MAX_PROMPT_BYTES:
            raise ValueError("cpu_vocab_tokenizer_prompt_too_large")
        with self._lock:
            return self._model.tokenize(raw, add_bos=add_special,
                special=parse_special)


class _Handler(BaseHTTPRequestHandler):
    server_version = "SentientOS-VocabTokenizer/1"
    sys_version = ""

    def log_message(self, _format: str, *_args: Any) -> None:
        # Do not log prompt material or request details.
        return

    def _respond(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if urlsplit(self.path).path != "/health":
            self._respond(404, {"error": "not_found"})
            return
        self._respond(200, {"status": "ready", "tokenizer_only": True,
            "gpu_layers": 0})

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/tokenize":
            self._respond(404, {"error": "not_found"})
            return
        if self.headers.get_content_type() != "application/json":
            self._respond(415, {"error": "content_type_invalid"})
            return
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._respond(400, {"error": "content_length_invalid"})
            return
        if length < 2 or length > MAX_BODY_BYTES:
            self._respond(413, {"error": "request_too_large"})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8", "strict"))
        except (UnicodeError, json.JSONDecodeError):
            self._respond(400, {"error": "json_invalid"})
            return
        if (not isinstance(payload, dict)
                or set(payload) != {"content", "add_special", "parse_special",
                    "with_pieces"}
                or not isinstance(payload.get("content"), str)
                or type(payload.get("add_special")) is not bool
                or type(payload.get("parse_special")) is not bool
                or payload.get("with_pieces") is not False):
            self._respond(400, {"error": "tokenize_request_invalid"})
            return
        try:
            tokens = self.server.tokenizer.tokenize(payload["content"],
                add_special=payload["add_special"],
                parse_special=payload["parse_special"])
        except (UnicodeError, ValueError):
            self._respond(400, {"error": "tokenize_input_invalid"})
            return
        self._respond(200, {"tokens": tokens})


def _write_identity(path: Path, identity: dict[str, Any]) -> None:
    if path.is_symlink() or path.exists():
        raise ValueError("cpu_vocab_tokenizer_identity_output_exists")
    parent = path.parent.resolve(strict=True)
    parent_mode = stat.S_IMODE(parent.stat().st_mode)
    if parent_mode & 0o077:
        raise ValueError("cpu_vocab_tokenizer_identity_directory_not_private")
    encoded = (json.dumps(identity, sort_keys=True, separators=(",", ":"))
        + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())


def _validate_identity_target(path: Path) -> None:
    if path.is_symlink() or path.exists():
        raise ValueError("cpu_vocab_tokenizer_identity_output_exists")
    parent = path.parent.resolve(strict=True)
    if stat.S_IMODE(parent.stat().st_mode) & 0o077:
        raise ValueError("cpu_vocab_tokenizer_identity_directory_not_private")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--identity-output", type=Path, required=True)
    parser.add_argument("--template-digest", required=True)
    parser.add_argument("--port", type=int, default=18741)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        raise ValueError("cpu_vocab_tokenizer_port_invalid")
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    lock = _load_lock(LOCK_PATH)
    worker_file = Path(__file__).resolve(strict=True)
    if _sha256(worker_file) != lock.get("worker_source_sha256"):
        raise ValueError("cpu_vocab_tokenizer_worker_source_pin_mismatch")
    manifest = args.manifest.resolve(strict=True)
    model = args.model.resolve(strict=True)
    if (args.manifest.is_symlink() or args.model.is_symlink()
            or not manifest.is_file() or not model.is_file()):
        raise ValueError("cpu_vocab_tokenizer_model_identity_mismatch")
    manifest_identity = _file_identity(manifest)
    model_identity = _file_identity(model)
    if (_sha256(manifest) != MODEL_MANIFEST_SHA256
            or _sha256(model) != MODEL_BLOB_SHA256
            or _file_identity(manifest) != manifest_identity
            or _file_identity(model) != model_identity):
        raise ValueError("cpu_vocab_tokenizer_model_identity_mismatch")
    _validate_identity_target(args.identity_output)
    identity = _runtime_identity(lock=lock, wheel=args.wheel,
        template_digest=args.template_digest, port=args.port)
    # Prompt-fit audits issue one request at a time. A single-threaded server
    # keeps concurrent loopback clients from creating an unbounded set of
    # request threads waiting on the tokenizer's serialization lock.
    server = HTTPServer(("127.0.0.1", args.port), _Handler)
    tokenizer: _Tokenizer | None = None
    try:
        tokenizer = _Tokenizer(model_path=model)
        if (_file_identity(manifest) != manifest_identity
                or _file_identity(model) != model_identity):
            raise ValueError("cpu_vocab_tokenizer_model_changed_during_load")
        server.tokenizer = tokenizer
        _write_identity(args.identity_output, identity)
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        if tokenizer is not None:
            tokenizer._model.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
