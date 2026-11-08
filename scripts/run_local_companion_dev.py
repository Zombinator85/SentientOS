#!/usr/bin/env python3
"""Run the loopback-only, GPU-backed local companion development service.

Requires SENTIENTOS_MODEL_CONFIG to point at one digest-pinned Ollama candidate
or an ordered normal/gaming pair. All transcripts, invocation receipts, and
process coordination stay in --state-dir.
This process is a supervised development composition, never production serving.
Screen OCR is disabled unless an allowlisted process and consent lifetime are
passed on the CLI. When enabled, the Windows edge samples at 2.5-second
intervals, keeps raw frames local and transient, and sends bounded OCR text
over the authenticated bridge; each chat message still needs the UI checkbox.
"""
from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import hmac
import json
import os
import queue
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sentientos.perception.screen_text_delta import build_ocr_text_line_delta


def _parse_edge_ready(line: str) -> tuple[int, int]:
    parts = line.split()
    if len(parts) != 3 or parts[0] != "READY":
        raise RuntimeError("temporary_windows_edge_ready_missing_godot_pid")
    port, godot_pid = int(parts[1]), int(parts[2])
    if not 1 <= port <= 65535 or godot_pid <= 0:
        raise RuntimeError("temporary_windows_edge_invalid_ready_values")
    return port, godot_pid


def _kill_windows_process_tree(pid: int) -> None:
    if pid <= 0:
        raise ValueError("pid must be positive")
    taskkill = shutil.which("taskkill.exe") or "/mnt/c/Windows/System32/taskkill.exe"
    try:
        subprocess.run(
            [taskkill, "/T", "/F", "/PID", str(pid)],
            check=False, capture_output=True, timeout=8,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def _stage_windows_edge_source(repo_root: Path, destination: Path) -> Path:
    """Stage reviewed Python source only as one isolated Windows import archive."""
    import os
    import zipfile

    destination.mkdir(parents=True, exist_ok=True)
    archive = destination / "windows_edge_source.zip"
    excluded = {
        ".git", ".venv", ".pytest_cache", ".mypy_cache", "__pycache__",
        "glow", "tests", "docs", "artifacts", "audio_logs", "logs",
        "sentientos_data", ".codex_task",
    }
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as bundle:
        for current, directories, filenames in os.walk(repo_root):
            directories[:] = [
                name for name in directories
                if name not in excluded and not name.startswith(".")
            ]
            current_path = Path(current)
            for filename in filenames:
                if filename.endswith(".py"):
                    source = current_path / filename
                    bundle.write(source, source.relative_to(repo_root).as_posix())
        helper = repo_root / "scripts/terminate_owned_process_tree.py"
        bundle.write(helper, "terminate_owned_process_tree.py")
    return archive


class _LatestForegroundObservation:
    """Drain verified bridge samples continuously and expose only a fresh latest value."""
    def __init__(self, *, detector: Any, process_names: tuple[str, ...]) -> None:
        from sentientos.foreground_game_detection import normalize_game_process_names
        self._detector = detector
        self._process_names = normalize_game_process_names(process_names)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._sample = None
        self._sampled_monotonic = 0.0
        self._thread = threading.Thread(target=self._run,
            name="sentientos-dev-foreground-drain", daemon=True)
        self._thread.start()

    def observe(self, process_names: tuple[str, ...] | list[str]):
        from sentientos.foreground_game_detection import ForegroundGameObservation
        from sentientos.foreground_game_detection import normalize_game_process_names
        requested = normalize_game_process_names(process_names)
        now = time.monotonic()
        with self._lock:
            sample = self._sample
            sampled = self._sampled_monotonic
        if requested != self._process_names or sample is None or now - sampled > 2.5:
            return ForegroundGameObservation("observation_unavailable", None, None,
                datetime.now(timezone.utc).isoformat())
        return sample

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                sample = self._detector.observe(self._process_names)
            except Exception:
                sample = None
            with self._lock:
                self._sample = sample
                self._sampled_monotonic = time.monotonic()
            self._stop.wait(0.25)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)
        if self._thread.is_alive():
            raise RuntimeError("foreground_observation_drain_shutdown_timeout")
        self._detector.close()


class _LatestScreenObservation:
    """Drain authenticated screen OCR events and expose only a fresh latest value."""
    def __init__(self, *, provider: Callable[[], Mapping[str, object]],
                 max_age_seconds: float = 5.0) -> None:
        if not callable(provider):
            raise TypeError("screen_observation_provider_required")
        if not 0 < max_age_seconds <= 30:
            raise ValueError("screen_observation_cache_ttl_invalid")
        self._provider = provider
        self._max_age = float(max_age_seconds)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._sample: Mapping[str, object] | None = None
        self._sampled_monotonic = 0.0
        self._thread = threading.Thread(target=self._run,
            name="sentientos-dev-screen-observation-drain", daemon=True)
        self._thread.start()

    def __call__(self, _process_names: tuple[str, ...] | list[str] = ()
                 ) -> Mapping[str, object] | None:
        now = time.monotonic()
        with self._lock:
            sample = self._sample
            sampled = self._sampled_monotonic
            if sample is None:
                return None
            if now - sampled > self._max_age:
                self._sample = None
                self._sampled_monotonic = 0.0
                return None
            return dict(sample)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                sample = self._provider()
            except Exception:
                sample = None
            now = time.monotonic()
            with self._lock:
                if sample is None:
                    if (self._sample is not None
                            and now - self._sampled_monotonic > self._max_age):
                        self._sample = None
                        self._sampled_monotonic = 0.0
                elif isinstance(sample, Mapping):
                    enriched = dict(sample)
                    enriched.pop("text_delta", None)
                    current_text = enriched.get("text")
                    previous_text = (self._sample.get("text")
                        if isinstance(self._sample, Mapping)
                        and now - self._sampled_monotonic <= self._max_age else None)
                    if (isinstance(previous_text, str) and isinstance(current_text, str)
                            and previous_text != current_text):
                        enriched["text_delta"] = build_ocr_text_line_delta(
                            previous_text, current_text)
                    self._sample = enriched
                    self._sampled_monotonic = now
            self._stop.wait(0.25)

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)
        if self._thread.is_alive():
            raise RuntimeError("screen_observation_drain_shutdown_timeout")


class _LatestRendererObservation:
    """Expose only a fresh, explicitly unverified Godot body self-report."""
    def __init__(self, *, max_age_seconds: float = 5.0) -> None:
        if not 0 < max_age_seconds <= 30:
            raise ValueError("renderer_observation_cache_ttl_invalid")
        self._max_age = float(max_age_seconds)
        self._lock = threading.Lock()
        self._observation: Any | None = None
        self._sampled_monotonic = 0.0

    def update(self, report: Mapping[str, Any]) -> None:
        from sentientos.avatar_renderer_report_ingress import renderer_report_observation
        try:
            observation = renderer_report_observation(report)
        except Exception:
            observation = None
        with self._lock:
            self._observation = observation
            self._sampled_monotonic = time.monotonic() if observation is not None else 0.0

    def __call__(self) -> tuple[Any, ...]:
        now = time.monotonic()
        with self._lock:
            observation = self._observation
            sampled = self._sampled_monotonic
            if observation is None:
                return ()
            if now - sampled > self._max_age:
                self._observation = None
                self._sampled_monotonic = 0.0
                return ()
            return (observation,)


class _HostResourceSampler:
    """Feed fresh, read-only host telemetry to the live runtime governor."""

    def __init__(self, *, interval_seconds: float = 15.0) -> None:
        from sentientos.control_plane_kernel import get_control_plane_kernel
        from sentientos.host_resource_runtime import (
            HostObservationBudget, HostResourceRuntimeCoordinator,
            build_observation_plan, default_collector_specs, summary_for_evaluation,
        )

        specs = tuple(spec for spec in default_collector_specs()
                      if spec.collector_id in {"platform", "cpu", "memory", "nvidia_gpu"})
        plan = build_observation_plan(specs=specs, budget=HostObservationBudget(
            max_collectors=4, per_collector_timeout_seconds=1.0,
            total_deadline_seconds=3.0, max_workers=4, retry_count=0,
            max_serialized_result_bytes=65536))
        self._coordinator = HostResourceRuntimeCoordinator(
            kernel=get_control_plane_kernel(),
            runtime_state_root=Path(os.environ["SENTIENTOS_RUNTIME_STATE_ROOT"]),
            plan=plan)
        self._interval = interval_seconds
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run,
            name="sentientos-dev-host-resource-sampler", daemon=True)
        self._summary = summary_for_evaluation
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.is_set():
            correlation_id = "companion-host-observation-" + uuid.uuid4().hex
            try:
                evaluation = self._coordinator.run_cycle(correlation_id=correlation_id)
                if evaluation is not None:
                    report = self._summary(evaluation)
                    print(json.dumps({
                        "event": "host_resource_observation",
                        "evaluation_id": report["evaluation_id"],
                        "status": report["status"],
                        "pressure_labels": report["pressure_labels"],
                        "collectors_called": evaluation.epoch.collectors_called,
                        "gpu_utilization_percent": evaluation.snapshot.gpu_utilization_percent,
                        "vram_utilization_percent": evaluation.snapshot.vram_utilization_percent,
                    }), flush=True)
                else:
                    print(json.dumps({"event": "host_resource_observation",
                                      "status": "admission_deferred"}), flush=True)
            except Exception as exc:
                print(json.dumps({"event": "host_resource_observation",
                                  "status": "error",
                                  "error_type": type(exc).__name__}), flush=True)
            self._stop.wait(self._interval)

    def close(self) -> None:
        self._stop.set()
        timeout = max(5.0, self._coordinator.plan.budget.total_deadline_seconds + 2.0)
        self._thread.join(timeout=timeout)
        if self._thread.is_alive():
            raise RuntimeError("host_resource_sampler_shutdown_timeout")


class _TemporaryCompanionEdge:
    """Own test-only Windows mTLS edge, Godot process, and sender."""

    def __init__(self, *, windows_python: Path,
                 godot_executable: Path, godot_project: Path,
                 game_process_names: tuple[str, ...] = (),
                 screen_observation_process_names: tuple[str, ...] = (),
                 screen_observation_consent_minutes: int = 60,
                 screen_observation_tesseract_executable: str | None = None) -> None:
        from scripts.gaming_companion_cross_host_smoke import (
            _addresses, _contexts, _test_identities, _win_path, _win_temp,
            _secret_free_environment,
        )
        from sentientos.gaming_companion_avatar_output import (
            BridgeChatAvatarOutputEmitter, MutualTLSAvatarCommandSender,
        )
        from sentientos.gaming_companion_bridge import CompanionBridgeReceiver
        from sentientos.gaming_companion_bridge_runtime import CompanionBridgeLoopbackRuntime
        from sentientos.foreground_game_bridge import BridgeForegroundGameDetector
        from sentientos.foreground_game_detection import normalize_game_process_names
        from sentientos.screen_observation_bridge import BridgeScreenObservationProvider
        from sentientos.gaming_companion_tls_transport import (
            CompanionBridgeMutualTLSClient,
        )

        self._temporary = tempfile.TemporaryDirectory(
            prefix="sentientos-companion-dev-", dir=_win_temp())
        root = Path(self._temporary.name)
        self._edge_process: subprocess.Popen[str] | None = None
        self._godot_pid: int | None = None
        self._sender: Any | None = None
        self._foreground_runtime: Any | None = None
        self.foreground_game_detector: Any | None = None
        self._screen_runtime: Any | None = None
        self.screen_observer: Any | None = None
        self._lines: queue.Queue[str] = queue.Queue()
        self._report_file: Path | None = None
        self.proprioception_observations = _LatestRendererObservation()
        try:
            identities = _test_identities(root)
            wsl, edge, ca = identities["wsl"], identities["windows"], identities["ca"]
            wsl_ip, windows_ip = _addresses()
            avatar_key, avatar_ack, receipt_key = (
                secrets.token_bytes(32) for _ in range(3))
            windows_source = _stage_windows_edge_source(ROOT, root)
            worker = root / "local_companion_edge_dev_worker.py"
            shutil.copyfile(ROOT / "scripts/local_companion_edge_dev_worker.py", worker)
            config = {
                "bind": windows_ip,
                "peer_pin": wsl["pin"],
                "ca": _win_path(ca),
                "cert": _win_path(edge["cert"]),
                "key": _win_path(edge["key"]),
                "avatar_key": base64.b64encode(avatar_key).decode("ascii"),
                "avatar_ack": base64.b64encode(avatar_ack).decode("ascii"),
                "receipt_key": base64.b64encode(receipt_key).decode("ascii"),
                "runtime_root": _win_path(root / "edge-runtime"),
                "godot_executable": _win_path(godot_executable),
                "godot_project": _win_path(godot_project),
            }
            if game_process_names:
                observer_source_key = secrets.token_bytes(32)
                observer_ack_key = secrets.token_bytes(32)
                observer_source_id = "windows-game-observer"
                observer_source_generation = "windows-game-observer-dev-1"
                observer_ack_id = "wsl-game-observer-ack"
                observer_ack_generation = "wsl-game-observer-ack-dev-1"
                self._foreground_runtime = CompanionBridgeLoopbackRuntime(
                    receiver=CompanionBridgeReceiver(
                        source_keys={observer_source_id: observer_source_key},
                        expected_generations={observer_source_id: observer_source_generation}),
                    acknowledgment_source_id=observer_ack_id,
                    acknowledgment_generation_id=observer_ack_generation,
                    acknowledgment_key=observer_ack_key, queue_capacity=8,
                    socket_timeout_seconds=1.5)
                observation_port = self._foreground_runtime.start()
                bridge_detector = BridgeForegroundGameDetector(
                    runtime=self._foreground_runtime, source_id=observer_source_id,
                    generation_id=observer_source_generation, max_observation_age_seconds=15.0)
                self.foreground_game_detector = _LatestForegroundObservation(
                    detector=bridge_detector, process_names=game_process_names)
                config["foreground_observation"] = {
                    "port": observation_port,
                    "source_key": base64.b64encode(observer_source_key).decode("ascii"),
                    "ack_key": base64.b64encode(observer_ack_key).decode("ascii"),
                    "source_id": observer_source_id,
                    "source_generation_id": observer_source_generation,
                    "ack_source_id": observer_ack_id,
                    "ack_generation_id": observer_ack_generation,
                    "process_names": list(game_process_names),
                }
            if screen_observation_process_names:
                allowed_screen_processes = normalize_game_process_names(
                    screen_observation_process_names)
                if (type(screen_observation_consent_minutes) is not int
                        or not 1 <= screen_observation_consent_minutes <= 240):
                    raise ValueError("screen_observation_consent_minutes_out_of_range")
                screen_source_key = secrets.token_bytes(32)
                screen_ack_key = secrets.token_bytes(32)
                screen_source_id = "windows-game-screen"
                screen_source_generation = "windows-game-screen-dev-1"
                screen_ack_id = "wsl-game-screen-ack"
                screen_ack_generation = "wsl-game-screen-ack-dev-1"
                self._screen_runtime = CompanionBridgeLoopbackRuntime(
                    receiver=CompanionBridgeReceiver(
                        source_keys={screen_source_id: screen_source_key},
                        expected_generations={screen_source_id: screen_source_generation}),
                    acknowledgment_source_id=screen_ack_id,
                    acknowledgment_generation_id=screen_ack_generation,
                    acknowledgment_key=screen_ack_key, queue_capacity=8,
                    socket_timeout_seconds=1.5)
                screen_port = self._screen_runtime.start()
                screen_provider = BridgeScreenObservationProvider(
                    runtime=self._screen_runtime, source_id=screen_source_id,
                    generation_id=screen_source_generation,
                    max_observation_age_seconds=5.0)
                self.screen_observer = _LatestScreenObservation(provider=screen_provider)
                consent_expires = (datetime.now(timezone.utc)
                    + timedelta(minutes=screen_observation_consent_minutes))
                config["screen_observation"] = {
                    "port": screen_port,
                    "source_key": base64.b64encode(screen_source_key).decode("ascii"),
                    "ack_key": base64.b64encode(screen_ack_key).decode("ascii"),
                    "source_id": screen_source_id,
                    "source_generation_id": screen_source_generation,
                    "ack_source_id": screen_ack_id,
                    "ack_generation_id": screen_ack_generation,
                    "process_names": list(allowed_screen_processes),
                    "consent_id": "chat-screen-" + uuid.uuid4().hex,
                    "consent_expires_at": consent_expires.isoformat().replace("+00:00", "Z"),
                }
                if screen_observation_tesseract_executable is not None:
                    executable = screen_observation_tesseract_executable
                    if (not isinstance(executable, str) or not executable
                            or len(executable) > 1024 or "\0" in executable):
                        raise ValueError("screen_observation_ocr_executable_invalid")
                    config["screen_observation"]["tesseract_executable"] = executable
            self._edge_process = subprocess.Popen(
                [str(windows_python), _win_path(worker), _win_path(windows_source)],
                cwd=str(ROOT), env=_secret_free_environment(), stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace", bufsize=1)
            assert self._edge_process.stdin is not None
            assert self._edge_process.stdout is not None
            self._edge_process.stdin.write(json.dumps(config, separators=(",", ":")) + "\n")
            self._edge_process.stdin.flush()
            self._report_file = root / "renderer-reports.jsonl"
            self.report_file = self._report_file
            threading.Thread(target=self._forward_lines,
                args=(self._edge_process.stdout, self._lines, self._report_file,
                      self.proprioception_observations.update),
                daemon=True).start()
            ready = self._lines.get(timeout=20)
            if not ready.startswith("READY "):
                if self._edge_process is not None:
                    try:
                        self._edge_process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        pass
                diagnostics = [ready]
                while True:
                    try:
                        diagnostics.append(self._lines.get_nowait())
                    except queue.Empty:
                        break
                detail = " | ".join(diagnostics[-8:])[:768]
                raise RuntimeError("temporary_windows_edge_failed:" + detail)
            port, self._godot_pid = _parse_edge_ready(ready)
            _server_context, client_context = _contexts(ca, wsl["cert"], wsl["key"])
            client = CompanionBridgeMutualTLSClient(
                address=windows_ip, port=port, server_hostname="windows-edge.test",
                tls_context=client_context,
                acknowledgment_receiver=CompanionBridgeReceiver(
                    source_keys={"windows-edge-dev": avatar_ack},
                    expected_generations={"windows-edge-dev":
                        "windows-avatar-ack-dev-1"}),
                expected_server_certificate_sha256=edge["pin"],
                timeout_seconds=4.0)
            def receipt_builder(_authorization: Any) -> dict[str, str]:
                receipt_id = "dev-" + uuid.uuid4().hex
                digest = hmac.new(receipt_key, receipt_id.encode("utf-8"),
                                  hashlib.sha256).hexdigest()
                return {"receipt_id": receipt_id, "semantic_digest": digest}
            self._sender = MutualTLSAvatarCommandSender(
                client=client, source_id="wsl-core-dev", session_id=None,
                generation_id="wsl-avatar-dev-1", source_key=avatar_key,
                admission_receipt_builder=receipt_builder)
            self.emitter = BridgeChatAvatarOutputEmitter(self._sender)
            self.state_file = root / "edge-runtime" / "avatar_state.json"
            self.identity_posture = "temporary_test_mtls_identities"
        except Exception:
            self.close()
            raise

    @staticmethod
    def _forward_lines(stream, target: queue.Queue[str], report_file: Path,
            renderer_observation_sink: Callable[[Mapping[str, Any]], None] | None = None) -> None:
        ready_seen = False
        for line in stream:
            rendered = line.rstrip()
            if rendered.startswith("READY "):
                ready_seen = True
            if rendered.startswith("RENDERER_REPORT "):
                try:
                    report = json.loads(rendered[len("RENDERER_REPORT "):])
                    with report_file.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(report, separators=(",", ":")))
                        handle.write(chr(10))
                        handle.flush()
                    if callable(renderer_observation_sink):
                        renderer_observation_sink(report)
                except (OSError, ValueError, TypeError):
                    pass
            if rendered.startswith("FOREGROUND_PUMP "):
                print("WINDOWS_EDGE "+rendered,flush=True)
                continue
            if ready_seen and rendered and not rendered.startswith("READY "):
                # Keep post-startup edge diagnostics visible. The queue is only
                # consumed while waiting for READY, so otherwise worker errors
                # disappear and bridge failures look like unexplained timeouts.
                print("WINDOWS_EDGE "+rendered,flush=True)
            target.put(rendered)

    def close(self) -> None:
        process = self._edge_process
        self._edge_process = None
        if self._sender is not None:
            self._sender.close()
            self._sender = None
        if process is not None:
            try:
                if process.stdin is not None:
                    process.stdin.write("STOP\n")
                    process.stdin.flush()
                    process.stdin.close()
                process.wait(timeout=10)
            except Exception:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
        # The worker can be force-stopped before its Python finally block has
        # finished. Kill only the exact Windows Godot PID it reported at READY,
        # before deleting the temporary profile that Godot holds open.
        godot_pid = self._godot_pid
        self._godot_pid = None
        if godot_pid is not None:
            _kill_windows_process_tree(godot_pid)
        try:
            if self.foreground_game_detector is not None:
                self.foreground_game_detector.close()
                self.foreground_game_detector = None
            elif self._foreground_runtime is not None:
                self._foreground_runtime.close()
                self._foreground_runtime = None
        finally:
            try:
                if self.screen_observer is not None:
                    self.screen_observer.close()
                    self.screen_observer = None
            finally:
                try:
                    if self._screen_runtime is not None:
                        self._screen_runtime.close()
                        self._screen_runtime = None
                finally:
                    self._temporary.cleanup()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--initial-workload-mode", choices=("normal", "gaming", "automatic"),
                        default="normal")
    parser.add_argument("--game-process-name", action="append", default=[],
                        help="Allowlisted Windows game executable basename for automatic mode")
    parser.add_argument("--gaming-keep-alive", choices=("0", "5s"), default="0",
                        help="Development experiment: unload immediately or retain gaming model for 5 seconds")
    parser.add_argument("--enable-resident-cognition", action="store_true",
                        help=("Opt in to the configured resident cognition owner; inference is "
                              "serialized with chat and disabled while automatic gaming mode is active"))
    parser.add_argument("--windows-python", type=Path)
    parser.add_argument("--godot-exe", type=Path)
    parser.add_argument("--godot-project", type=Path)
    parser.add_argument("--screen-observation-process", action="append", default=[],
                        metavar="GAME.exe",
                        help=("Explicitly opt in to 2.5-second local OCR polling for "
                              "this allowlisted foreground game"))
    parser.add_argument("--screen-observation-consent-minutes", type=int, default=60,
                        help="Expire opt-in screen OCR consent after 1 to 240 minutes")
    parser.add_argument("--screen-observation-tesseract-executable",
                        help="Use an explicit local Tesseract executable for screen OCR")
    args = parser.parse_args()
    if args.host != "127.0.0.1" or not 1 <= args.port <= 65535:
        parser.error("development chat must bind only to 127.0.0.1")
    edge_args = (args.windows_python, args.godot_exe, args.godot_project)
    if any(value is not None for value in edge_args) and not all(
            value is not None for value in edge_args):
        parser.error("the temporary edge requires Windows Python, Godot, and project")
    if args.screen_observation_process and not all(
            value is not None for value in edge_args):
        parser.error("screen observation requires the supervised Windows edge")
    if (args.screen_observation_tesseract_executable is not None
            and not args.screen_observation_process):
        parser.error("a Tesseract executable requires screen observation opt-in")
    if not 1 <= args.screen_observation_consent_minutes <= 240:
        parser.error("screen observation consent minutes must be between 1 and 240")
    config_path = os.environ.get("SENTIENTOS_MODEL_CONFIG")
    if not config_path or not Path(config_path).is_file():
        parser.error("SENTIENTOS_MODEL_CONFIG must identify the pinned local Ollama model")
    if args.initial_workload_mode == "automatic":
        if not args.game_process_name:
            parser.error("automatic mode requires at least one --game-process-name allowlist entry")
        if not all(value is not None for value in edge_args):
            parser.error("automatic mode requires the supervised Windows foreground observer edge")
    if args.enable_resident_cognition:
        if (args.initial_workload_mode != "automatic"
                or not args.game_process_name or not all(value is not None for value in edge_args)):
            parser.error("resident cognition requires automatic workload mode and an allowlisted foreground observer")
        if not os.environ.get("SENTIENTOS_RESIDENT_DEVELOPMENTAL_COGNITION_CONFIG"):
            parser.error("resident cognition requires SENTIENTOS_RESIDENT_DEVELOPMENTAL_COGNITION_CONFIG")
    state = args.state_dir.expanduser().resolve()
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(state, 0o700)
    lock_path = state / "active-chat.lock"
    lock_handle = lock_path.open("a+", encoding="utf-8")
    os.chmod(lock_path, 0o600)
    try:
        fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        parser.error("another local companion development process holds this state directory")

    runtime = state / "runtime"
    chat_state = state / "chat"
    memory = state / "memory"
    for directory in (runtime, chat_state, memory):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(directory, 0o700)
    os.environ["SENTIENTOS_DATA_DIR"] = str(runtime)
    os.environ["MEMORY_DIR"] = str(memory)
    os.environ["SENTIENTOS_RUNTIME_STATE_ROOT"] = str(state / "runtime-state")
    os.environ["SENTIENTOS_CONTROL_KERNEL_ROOT"] = str(state / "control-kernel")
    os.environ["SENTIENTOS_GOVERNOR_ROOT"] = str(state / "governor")
    os.environ["SENTIENTOS_FEDERATION_ROOT"] = str(state / "federation")
    os.environ["SENTIENTOS_REPO_ROOT"] = str(ROOT)
    pulse_root = state / "pulse-trust"
    pulse_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_key = pulse_root / "ed25519_private.key"
    public_key = pulse_root / "ed25519_public.key"
    if not private_key.is_file() or not public_key.is_file():
        from nacl.signing import SigningKey
        signing_key = SigningKey.generate()
        for path, value in ((private_key, signing_key.encode()),
                            (public_key, signing_key.verify_key.encode())):
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())
    os.environ["PULSE_TRUST_EPOCH_ROOT"] = str(pulse_root)
    os.environ["PULSE_TRUST_EPOCH_STATE"] = str(pulse_root / "epoch_state.json")
    os.environ["PULSE_SIGNING_KEY"] = str(private_key)
    os.environ["PULSE_VERIFY_KEY"] = str(public_key)
    # Persistent, machine-local development trust keys only; no commissioning or
    # production authority. Control-plane evidence stays outside the repository.
    os.environ["CONTROL_PLANE_LOG"] = str(state / "control-plane.jsonl")

    from sentientos.chat_service import configure_development_chat, run
    from sentientos.config import load_model_config
    from sentientos.governed_local_model_invocation import GovernedLocalModelInvoker
    from sentientos.local_model import LocalModel
    from sentientos.local_model_authority import (
        atomic_write_json, build_local_model_authority_map,
        build_developmental_companion_authority_map,
    )

    config = load_model_config()
    if not 1 <= len(config.candidates) <= 2 or any(
            item.engine != "ollama" or item.path is None
            for item in config.candidates):
        parser.error("development composition requires one model or normal+gaming Ollama candidates")
    allowed_roots = sorted({item.path.parent for item in config.candidates
                             if item.path is not None}, key=str)
    authority = (build_developmental_companion_authority_map(
            config, allowed_roots=allowed_roots)
        if args.enable_resident_cognition else
        build_local_model_authority_map(config, allowed_roots=allowed_roots))
    expected_purposes = (("local_user_chat",
        "resident_developmental_retrieval_cognition")
        if args.enable_resident_cognition else ("local_user_chat",))
    for record in authority.records:
        expected_disposition = ("development_companion_candidate"
            if args.enable_resident_cognition else "development_only")
        if (record.disposition != expected_disposition
                or record.runtime_eligibility_status != "eligible"
                or record.allowed_invocation_purposes != expected_purposes
                or record.tool_posture != "blocked"
                or record.memory_posture != "blocked"
                or record.action_posture != "blocked"):
            parser.error("Ollama model authority is not eligible for the selected local development purposes")
    models = [LocalModel.load_candidate(index, config=config)
              for index in range(len(config.candidates))]
    for model in models:
        if model.active_identity.posture != "development_only" or model.active_identity.fallback:
            parser.error("the exact local development model did not load")
        for purpose in expected_purposes:
            if authority.record_for_active_identity(model.active_identity, purpose) is None:
                parser.error("loaded model does not match its local development authority record")
    model = models[0]
    model_profiles = {"normal": models[0], "gaming": models[-1]}
    atomic_write_json(state / "model-authority-map.json", authority.to_dict())
    invoker = GovernedLocalModelInvoker(model=model, authority_map=authority,
        runtime_root=state / "invocations")
    resident_cognition_owner = None
    self_model_owner = None
    self_model_config = None
    epistemic_state_owner = None
    epistemic_state_config = None
    if args.enable_resident_cognition:
        from sentientos.codex_task_authority_admission import (
            RESIDENT_DEVELOPMENTAL_WRITEBACK,
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION,
        )
        from sentientos.longitudinal_self_model import (
            LongitudinalSelfModelOwner, load_runtime_config as load_self_model_config,
        )
        from sentientos.persistent_epistemic_state import PersistentEpistemicStateOwner
        from sentientos.resident_developmental_cognition import (
            CONFIG_ENV as RESIDENT_COGNITION_CONFIG_ENV,
            ResidentDevelopmentalCognitionOwner,
            load_config as load_resident_cognition_config,
        )
        from sentientos.resident_developmental_writeback import ResidentDevelopmentalWritebackController
        from sentientos.runtime_admission import AdmissionLedger, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier
        from sentientos.windows_handle_custody import read_explicit_file

        cognition_config = load_resident_cognition_config(
            os.environ[RESIDENT_COGNITION_CONFIG_ENV])
        if (not cognition_config.enabled or cognition_config.comparison_enabled
                or "embodiment" not in cognition_config.allowed_source_kinds):
            parser.error("configured resident cognition must be enabled and admit embodiment evidence")
        ledger = AdmissionLedger(cognition_config.state_root / "runtime_admissions.json")
        definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK:
            RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
        writeback = ResidentDevelopmentalWritebackController(
            history_root=cognition_config.history_root,
            admission_verifier=RuntimeAdmissionVerifier(
                definitions=definitions, ledger=ledger),
            current_sequence=ledger.current_sequence)
        resident_cognition_owner = ResidentDevelopmentalCognitionOwner(
            config=cognition_config, writeback=writeback,
            admission_authority=RuntimeAdmissionAuthority(
                definitions=definitions, ledger=ledger),
            invoker=invoker, current_sequence=ledger.current_sequence)

        self_model_path = os.environ.get("SENTIENTOS_LONGITUDINAL_SELF_MODEL_CONFIG")
        if self_model_path:
            self_model_config = load_self_model_config(self_model_path)
            if self_model_config.enabled:
                self_model_owner = LongitudinalSelfModelOwner(
                    self_model_config.custody_root)
                self_model_owner.history()

        epistemic_path = os.environ.get("SENTIENTOS_EPISTEMIC_STATE_CONFIG")
        if epistemic_path:
            try:
                epistemic_payload = json.loads(
                    read_explicit_file(Path(epistemic_path), max_bytes=65_536).decode("utf-8"))
            except Exception as exc:
                parser.error(f"epistemic state configuration is unreadable: {type(exc).__name__}")
            expected_epistemic_config = {"schema", "custody_root",
                "allowed_proposition_namespaces", "max_cognitive_projection_count",
                "cognitive_consumption_enabled"}
            if (not isinstance(epistemic_payload, dict)
                    or set(epistemic_payload) != expected_epistemic_config
                    or epistemic_payload.get("schema") != "sentientos.epistemic_runtime_config:v1"
                    or not isinstance(epistemic_payload.get("custody_root"), str)
                    or not Path(epistemic_payload["custody_root"]).is_absolute()
                    or not isinstance(epistemic_payload.get("allowed_proposition_namespaces"), list)
                    or not epistemic_payload["allowed_proposition_namespaces"]
                    or any(not isinstance(item, str) or not item
                        for item in epistemic_payload["allowed_proposition_namespaces"])
                    or len(set(epistemic_payload["allowed_proposition_namespaces"]))
                        != len(epistemic_payload["allowed_proposition_namespaces"])
                    or not isinstance(epistemic_payload.get("cognitive_consumption_enabled"), bool)
                    or not isinstance(epistemic_payload.get("max_cognitive_projection_count"), int)
                    or isinstance(epistemic_payload.get("max_cognitive_projection_count"), bool)
                    or not 1 <= epistemic_payload["max_cognitive_projection_count"] <= 128):
                parser.error("epistemic state configuration is invalid")
            epistemic_state_owner = PersistentEpistemicStateOwner(
                epistemic_payload["custody_root"],
                allowed_namespaces=epistemic_payload["allowed_proposition_namespaces"])
            epistemic_state_config = {
                "cognitive_consumption_enabled":
                    epistemic_payload["cognitive_consumption_enabled"],
                "max_cognitive_projection_count":
                    epistemic_payload["max_cognitive_projection_count"],
            }
    edge: _TemporaryCompanionEdge | None = None
    host_resource_sampler: _HostResourceSampler | None = None
    try:
        if all(value is not None for value in edge_args):
            if (not args.windows_python.is_file()
                    or not args.godot_exe.is_file()
                    or not (args.godot_project / "project.godot").is_file()):
                parser.error("a temporary companion edge executable or project is missing")
            edge = _TemporaryCompanionEdge(
                windows_python=args.windows_python, godot_executable=args.godot_exe,
                godot_project=args.godot_project,
                game_process_names=tuple(args.game_process_name),
                screen_observation_process_names=tuple(args.screen_observation_process),
                screen_observation_consent_minutes=args.screen_observation_consent_minutes,
                screen_observation_tesseract_executable=(
                    args.screen_observation_tesseract_executable))
        configure_development_chat(invoker=invoker, data_root=chat_state,
            avatar_output_emitter=edge.emitter if edge else None,
            model_profiles=model_profiles,
            initial_workload_mode=args.initial_workload_mode,
            foreground_game_detector=(edge.foreground_game_detector if edge else None),
            game_process_names=tuple(args.game_process_name),
            gaming_keep_alive=args.gaming_keep_alive,
            screen_observer=edge.screen_observer if edge else None,
            proprioception_provider=(edge.proprioception_observations if edge else None),
            screen_capture_policy=("allowlisted_session_polling"
                if args.screen_observation_process else "request_driven"),
            resident_cognition_owner=resident_cognition_owner,
            self_model_owner=self_model_owner, self_model_config=self_model_config,
            epistemic_state_owner=epistemic_state_owner,
            epistemic_state_config=epistemic_state_config)
        host_resource_sampler = _HostResourceSampler()
        initial_profile = ("gaming" if args.initial_workload_mode == "automatic"
                           else args.initial_workload_mode)
        initial_model = model_profiles[initial_profile]
        print(json.dumps({
            "state": "running",
            "posture": "development_only",
            "host": args.host,
            "port": args.port,
            "engine": initial_model.active_identity.engine,
            "model": initial_model.active_identity.semantic_artifact_identity,
            "model_profiles": {
                name: profile.active_identity.semantic_artifact_identity
                for name, profile in model_profiles.items()},
            "initial_workload_mode": args.initial_workload_mode,
            "initial_effective_profile": initial_profile,
            "resident_cognition": ("configured_existing_owner_normal_workload_only"
                if resident_cognition_owner is not None else "disabled"),
            "companion_output": ("temporary_mtls_windows_edge_and_godot"
                                 if edge else "not_configured"),
            "screen_observation_configured": bool(edge and edge.screen_observer),
            "companion_identity_posture": (
                edge.identity_posture if edge else "unavailable"),
            "production_serving": False,
            "transcript_directory": str(chat_state / "conversations"),
            "godot_state_file": str(edge.state_file) if edge else None,
            "renderer_report_capture": str(edge.report_file) if edge else None,
        }), flush=True)
        run(host=args.host, port=args.port)
    finally:
        try:
            from sentientos.chat_service import close_production_chat
            close_production_chat()
        finally:
            try:
                if host_resource_sampler is not None:
                    host_resource_sampler.close()
            finally:
                try:
                    if edge is not None:
                        edge.close()
                finally:
                    fcntl.flock(lock_handle.fileno(), fcntl.LOCK_UN)
                    lock_handle.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
