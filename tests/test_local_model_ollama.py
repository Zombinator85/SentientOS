from __future__ import annotations

import hashlib
import http.client
import json
import threading
from pathlib import Path

import pytest

from sentientos.config import GenerationConfig, ModelCandidate, ModelConfig
from sentientos.local_model import LocalModel, ModelLoadError
from sentientos.governed_local_model_invocation import validate_backend_completion_observation
from sentientos.local_model_authority import (
    PRODUCTION_ENGINES, build_local_model_authority_map,
)


class _Response:
    def __init__(self, payload: dict) -> None:
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _size: int = -1) -> bytes:
        return self.payload


class _Opener:
    def __init__(self, digest: str) -> None:
        self.digest = digest
        self.requests = []

    def open(self, request, timeout: float):
        self.requests.append(request)
        if request.full_url.endswith("/api/tags"):
            return _Response({"models": [{"name": "qwen3:8b", "digest": self.digest}]})
        if request.full_url.endswith("/api/ps"):
            return _Response({"models": [{"name": "qwen3:8b",
                "digest": self.digest}]})
        return _Response({"done": True, "response": "A real local answer."})


class _DigestDriftOpener(_Opener):
    def __init__(self, digest: str) -> None:
        super().__init__(digest)
        self.process_checks = 0

    def open(self, request, timeout: float):
        if request.full_url.endswith("/api/ps"):
            self.process_checks += 1
            if self.process_checks >= 2:
                self.digest = "0" * 64
        return super().open(request, timeout)


class _HTTPResponse:
    def __init__(self, payload: dict | list[dict]) -> None:
        chunks = payload if isinstance(payload, list) else [payload]
        self.lines = [json.dumps(chunk).encode() + b"\n" for chunk in chunks]
    def read(self, _size: int = -1) -> bytes:
        return b"".join(self.lines)
    def readline(self, _size: int = -1) -> bytes:
        return self.lines.pop(0) if self.lines else b""


class _HTTPConnection:
    last_body = b""
    def __init__(self, *_args, **_kwargs) -> None:
        self.body = b""
        self.sock = None
    def request(self, _method: str, path: str, *, body: bytes, headers: dict) -> None:
        self.body = body
        self.path = path
        type(self).last_body = body
    def getresponse(self):
        request = json.loads(self.body)
        if self.path == "/api/generate" and request.get("prompt") == "" and request.get("keep_alive") == "0":
            return _HTTPResponse({"done": True, "response": "", "done_reason": "unload"})
        if self.path == "/api/generate" and "prompt" not in request:
            return _HTTPResponse({"model": request["model"], "done": True,
                "response": "", "eval_count": 0, "load_duration": 321,
                "done_reason": "load"})
        return _HTTPResponse([
            {"done": False, "message": {"role": "assistant", "content": "A real "}},
            {"done": False, "message": {"role": "assistant", "content": "local answer."}},
            {"done": True, "message": {"role": "assistant", "content": ""},
                "done_reason": "stop", "total_duration": 123, "load_duration": 23,
                "prompt_eval_duration": 34, "eval_duration": 56,
                "eval_count": 7, "prompt_eval_count": 9},
        ])
    def close(self) -> None:
        pass


def _candidate(tmp_path: Path, *, endpoint: str = "http://127.0.0.1:11434"):
    manifest = tmp_path / "qwen3-manifest"
    manifest.write_text(json.dumps({"schemaVersion": 2, "layers": [{
        "mediaType": "application/vnd.ollama.image.model",
        "digest": "sha256:" + "c" * 64, "size": 1024}]}), encoding="utf-8")
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    candidate = ModelCandidate(path=manifest, engine="ollama", name="Qwen3 development",
        options={"api_base": endpoint, "model": "qwen3:8b",
            "manifest_sha256": digest, "num_gpu": 99, "num_thread": 5,
            "keep_alive": "15m",
            "think": False, "timeout_seconds": 30})
    config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=4096, generation=GenerationConfig(max_new_tokens=96))
    return manifest, digest, candidate, config


def test_ollama_backend_is_loopback_pinned_and_development_only(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SENTIENTOS_DATA_DIR", str(tmp_path / "data"))
    manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)
    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection", _HTTPConnection)

    backend, _metadata = LocalModel._initialise_backend(candidate, config)
    identity = LocalModel._identity_for(candidate, config, backend, backend.metadata, 0)
    authority = build_local_model_authority_map(config, allowed_roots=[tmp_path])

    assert identity.engine == "ollama"
    assert "ollama" not in PRODUCTION_ENGINES
    assert identity.posture == "development_only"
    assert identity.fallback is False
    assert authority.records[0].runtime_eligibility_status == "eligible"
    assert authority.records[0].disposition == "development_only"
    assert authority.records[0].allowed_invocation_purposes == ("local_user_chat",)
    assert authority.records[0].provider_network_posture == "loopback_only"
    assert authority.record_for_active_identity(identity, "local_user_chat") is authority.records[0]
    assert authority.record_for_active_identity(identity, "maintenance_implementation") is None
    prompt = ("[SYSTEM_INSTRUCTION]\nKeep this trusted instruction.\n"
        "[VERIFIED_RUNTIME_CONTEXT]\n{}\n[SESSION_HISTORY_DATA]\nUSER_DATA: hello")
    assert backend.generate(prompt, (), {"max_new_tokens": 96}) == "A real local answer."
    sent = json.loads(_HTTPConnection.last_body)
    assert sent["model"] == "qwen3:8b"
    assert sent["stream"] is True
    assert sent["options"]["num_ctx"] == 4096
    assert sent["options"]["num_gpu"] == 99
    assert sent["options"]["num_thread"] == 5
    assert sent["messages"] == [
        {"role": "system", "content": "Keep this trusted instruction.\n[VERIFIED_RUNTIME_CONTEXT]\n{}"},
        {"role": "user", "content": "[SESSION_HISTORY_DATA]\nUSER_DATA: hello"},
    ]

    def monotonic_ticks():
        yield from (1_000_000, 1_075_000, 2_000_000, 2_075_000,
            3_000_000, 3_075_000)
        tick = 4_000_000
        while True:
            yield tick
            tick += 1_000_000

    ticks = iter(monotonic_ticks())
    monkeypatch.setattr("sentientos.local_model.time.monotonic_ns", lambda: next(ticks))
    streamed_parts = []
    text, completion = backend.generate_with_metadata("Say hello", (),
        {"max_new_tokens": 96, "on_content_chunk": streamed_parts.append})
    assert text == "A real local answer."
    assert streamed_parts == ["A real local answer."]
    assert completion["total_duration_ns"] == 123
    assert completion["load_duration_ns"] == 23
    assert completion["completion_tokens"] == 7
    assert completion["schema_version"] == "sentientos.ollama_completion_observation:v4"
    assert completion["loaded_model_manifest_digest"] == digest
    assert type(completion["first_token_duration_ns"]) is int
    assert completion["first_token_duration_ns"] == 75_000
    assert validate_backend_completion_observation(completion)
    invalid_completion = {**completion, "first_token_duration_ns": -1}
    assert not validate_backend_completion_observation(invalid_completion)
    legacy_completion = {key: value for key, value in completion.items()
        if key not in {"first_token_duration_ns", "backend_request_options",
            "loaded_model_manifest_digest"}}
    legacy_completion["schema_version"] = "sentientos.ollama_completion_observation:v1"
    assert validate_backend_completion_observation(legacy_completion)
    assert backend.is_resident() is True

    preloaded = backend.preload_residency(keep_alive="-1")
    assert preloaded == {"backend": "ollama", "model": "qwen3:8b",
        "result": "load_requested", "keep_alive": "-1",
        "load_duration_ns": 321, "tokens_generated": 0}
    preload_request = json.loads(_HTTPConnection.last_body)
    assert preload_request == {"model": "qwen3:8b", "stream": False,
        "keep_alive": -1, "options": {"num_ctx": 4096, "num_gpu": 99,
            "num_thread": 5}}
    request_count = len(opener.requests)
    with pytest.raises(ModelLoadError, match="ollama_preload_keep_alive_invalid"):
        backend.preload_residency(keep_alive="0")
    assert len(opener.requests) == request_count

    released = backend.release_residency()
    assert released == {"backend": "ollama", "model": "qwen3:8b",
        "result": "unload_requested", "done_reason": "unload"}
    unload_request = json.loads(_HTTPConnection.last_body)
    assert unload_request["prompt"] == ""
    assert unload_request["keep_alive"] == "0"

    backend.generate("Say hello", (), {"max_new_tokens": 96, "keep_alive": "0"})
    assert json.loads(_HTTPConnection.last_body)["keep_alive"] == "0"
    backend.generate("Say hello", (), {"max_new_tokens": 96, "keep_alive": "5s"})
    assert json.loads(_HTTPConnection.last_body)["keep_alive"] == "5s"
    backend.generate("Say hello", (), {"max_new_tokens": 96, "keep_alive": "-1"})
    assert json.loads(_HTTPConnection.last_body)["keep_alive"] == -1
    request_count = len(opener.requests)
    with pytest.raises(ModelLoadError, match="ollama_keep_alive_invalid"):
        backend.generate("Say hello", (), {"keep_alive": "unbounded"})
    assert len(opener.requests) == request_count


def test_ollama_discards_answer_if_loaded_manifest_changes_after_generation(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _DigestDriftOpener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)
    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection", _HTTPConnection)
    backend, _metadata = LocalModel._initialise_backend(candidate, config)
    streamed: list[str] = []

    with pytest.raises(ModelLoadError, match="ollama_loaded_model_digest_mismatch"):
        backend.generate("Say hello", (), {"on_content_chunk": streamed.append})
    assert opener.process_checks == 2
    assert streamed == []


def test_ollama_server_error_is_reduced_to_safe_diagnostic_code(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)

    class _ErrorConnection(_HTTPConnection):
        def getresponse(self):
            return _HTTPResponse({"error":
                "model requires more system memory (10.2 GiB) than available (8.4 GiB)"})

    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection", _ErrorConnection)
    backend, _ = LocalModel._initialise_backend(candidate, config)

    with pytest.raises(ModelLoadError) as captured:
        backend.generate("bounded prompt", (), {})

    assert str(captured.value) == "ollama_local_generation_failed"
    assert captured.value.diagnostic_code == "ollama_server_memory_pressure"
    assert "10.2 GiB" not in str(captured.value)


@pytest.mark.parametrize(("exception", "diagnostic_code"), [
    (TimeoutError("private endpoint data"), "ollama_transport_timeout"),
    (ConnectionError("private endpoint data"),
        "ollama_transport_connection_failure"),
    (http.client.HTTPException("private endpoint data"),
        "ollama_transport_protocol_failure"),
])
def test_ollama_transport_failure_is_reduced_to_safe_diagnostic_code(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
        exception: Exception, diagnostic_code: str) -> None:
    _manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)

    class _ErrorConnection(_HTTPConnection):
        def getresponse(self):
            raise exception

    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection", _ErrorConnection)
    backend, _ = LocalModel._initialise_backend(candidate, config)

    with pytest.raises(ModelLoadError) as captured:
        backend.generate("bounded prompt", (), {})

    assert str(captured.value) == "ollama_local_generation_failed"
    assert captured.value.diagnostic_code == diagnostic_code
    assert "private endpoint data" not in str(captured.value)


def test_ollama_active_request_can_be_cancelled(monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path) -> None:
    _manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)
    entered, stopped = threading.Event(), threading.Event()

    class _Socket:
        def shutdown(self, _how: int) -> None:
            stopped.set()

    class _BlockingResponse:
        def readline(self, _size: int = -1) -> bytes:
            entered.set()
            stopped.wait(2)
            raise OSError("response stream closed")

    class _BlockingConnection(_HTTPConnection):
        def __init__(self, *_args, **_kwargs) -> None:
            self.sock = _Socket()
        def getresponse(self):
            return _BlockingResponse()

    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection", _BlockingConnection)
    backend, _ = LocalModel._initialise_backend(candidate, config)
    failures: list[Exception] = []

    def invoke() -> None:
        try:
            backend.generate("slow", (), {})
        except Exception as exc:
            failures.append(exc)

    worker = threading.Thread(target=invoke)
    worker.start()
    assert entered.wait(1)
    assert backend.cancel_pending_generation() is True
    worker.join(1)
    assert not worker.is_alive()
    assert failures




def test_ollama_cancel_event_prevents_request_after_disconnect_race(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from threading import Event
    _manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)
    monkeypatch.setattr("sentientos.local_model.http.client.HTTPConnection",
        _HTTPConnection)
    _HTTPConnection.last_body = None
    backend, _ = LocalModel._initialise_backend(candidate, config)
    cancel_event = Event()
    cancel_event.set()

    with pytest.raises(ModelLoadError, match="ollama_generation_cancelled"):
        backend.generate("cancelled", (), {"_cancel_event": cancel_event})
    assert _HTTPConnection.last_body is None


def test_local_model_load_candidate_selects_exact_model_without_fallback(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SENTIENTOS_DATA_DIR", str(tmp_path / "data"))
    _manifest, digest, candidate, config = _candidate(tmp_path)
    opener = _Opener(digest)
    monkeypatch.setattr("sentientos.local_model.urllib.request.build_opener",
        lambda *_args: opener)

    model = LocalModel.load_candidate(0, config=config)
    assert model.active_identity.candidate_index == 0
    assert model.active_identity.posture == "development_only"
    assert model.active_identity.fallback is False
    with pytest.raises(ModelLoadError, match="candidate_index"):
        LocalModel.load_candidate(1, config=config)

def test_ollama_backend_rejects_non_loopback_and_unpinned_manifest(
        monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SENTIENTOS_DATA_DIR", str(tmp_path / "data"))
    _manifest, _digest, candidate, config = _candidate(tmp_path, endpoint="https://example.com")
    authority = build_local_model_authority_map(config, allowed_roots=[tmp_path])
    assert authority.records[0].runtime_eligibility_status == "blocked"
    assert "development_endpoint_not_loopback" in authority.records[0].reason_codes
    with pytest.raises(ModelLoadError, match="loopback"):
        LocalModel._initialise_backend(candidate, config)
    _manifest, _digest, candidate, config = _candidate(tmp_path)
    candidate.options["manifest_sha256"] = "0" * 64
    with pytest.raises(ModelLoadError, match="manifest_digest"):
        LocalModel._initialise_backend(candidate, config)

    _manifest, _digest, candidate, config = _candidate(
        tmp_path, endpoint="http://127.0.0.1:99999")
    with pytest.raises(ModelLoadError, match="loopback"):
        LocalModel._initialise_backend(candidate, config)


def test_ollama_backend_rejects_unbounded_cpu_thread_count(tmp_path: Path) -> None:
    _manifest, _digest, candidate, config = _candidate(tmp_path)
    candidate.options["num_thread"] = 17

    with pytest.raises(ModelLoadError, match="ollama_cpu_thread_limit_invalid"):
        LocalModel._initialise_backend(candidate, config)
