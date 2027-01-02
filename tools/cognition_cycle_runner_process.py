"""Run one cognition cycle runner, oracle, or custodian action behind WSL.

This module is a process adapter for the trusted cycle custodian. It accepts
only a request basename, chooses a provisioned identity and fixed entrypoint,
clears the inherited environment, isolates the process network namespace, and
returns bounded process measurements. It does not select history or orchestrate
a generation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import tempfile
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.cognition_cycle_os_boundary_contract import (
    FAILURE_CONFLICT_CACHE_V6_ARMS,
    FAILURE_CONFLICT_V3_ARMS,
    FAIL_FAST_V4_ARMS,
    PROCEDURE_HISTORY_V2_ARMS,
    SHARED_PREFIX_V5_ARMS,
)
from tools.cognition_cycle_paths import cycle_root, cycle_run_environment

_ROOT = cycle_root()
_ARM_SLUGS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
    "no-history": "baseline-none",
    "static-relevant": "baseline-static",
    "cumulative-relevant": "baseline-cumulative",
    "irrelevant-history": "baseline-irrelevant",
}
_TREATMENT_SLUGS = {
    "primitive": "treat-primitive",
    "retained_procedure": "lib-treat-retained",
    "stitch_abstraction": "treat-stitch",
    **PROCEDURE_HISTORY_V2_ARMS,
    **FAILURE_CONFLICT_V3_ARMS,
    **FAILURE_CONFLICT_CACHE_V6_ARMS,
    **FAIL_FAST_V4_ARMS,
    **SHARED_PREFIX_V5_ARMS,
}
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_ORACLE_REQUEST_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.json\Z")
_ORACLE_RESULT_NAME = re.compile(
    r"cycle-score-[A-Za-z0-9_.-]{1,120}\.result\.json\Z")
_SOURCE_SEED_CLOSE_REQUEST_NAME = "source-seed-close.json"
_SOURCE_SEED_CLOSE_RESULT_NAME = "source-seed-close.result.json"
_MAX_OUTPUT_BYTES = 65_536
_MAX_TIMEOUT_SECONDS = 1800
_SAFE_FAILURE_CODE = re.compile(
    r"(?:cycle_oracle|cycle_custodian|cycle_treatment|binary_runner|baseline|"
    r"binary_history_freeze|binary_history_overlap)_[a-z0-9_]+"
    r"(?::sha256:[0-9a-f]{64})?\Z")


class CycleRunnerProcessError(RuntimeError):
    """A request could not be launched or returned a valid bounded result."""


@dataclass(frozen=True)
class CycleProcessMeasurement:
    """Answer-free cost and response identity for one isolated process."""

    role: str
    identity: str
    termination_status: str
    return_code: int
    wall_clock_ns: int
    cpu_time_ns: int | None
    peak_memory_bytes: int | None
    stdout_digest: str
    stderr_digest: str
    response: Mapping[str, Any]
    failure_code: str | None = None


def _safe_failure_code(*, stderr: bytes) -> str | None:
    """Return only a controlled error token, never child diagnostic text."""
    try:
        lines = stderr.decode("utf-8").splitlines()
    except UnicodeError:
        return None
    for line in reversed(lines):
        token = line.strip()
        if not token:
            continue
        return token if _SAFE_FAILURE_CODE.fullmatch(token) else None
    return None


def _request_command(*, role: str, arm_condition: str | None,
        request_name: str, repository_root: Path) -> tuple[str, list[str]]:
    if role == "oracle-control":
        if arm_condition is not None or request_name not in {
                "show-key", "initialize-key", "ensure-key"}:
            raise CycleRunnerProcessError("cycle_process_request_name_invalid")
        root = repository_root.resolve(strict=True)
        if not root.is_dir():
            raise CycleRunnerProcessError(
                "cycle_process_repository_root_invalid")
        identity = "sentient-oracle"
        module = "tools.score_boolean_procedure_cycle_packets"
        action = {"show-key": "--show-key",
            "initialize-key": "--initialize-key",
            "ensure-key": "--ensure-key"}[request_name]
        environment = {
            "HOME": "/nonexistent", "PATH": "/usr/bin:/bin",
            "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUNBUFFERED": "1", "LC_ALL": "C",
            "CUDA_VISIBLE_DEVICES": "", "NVIDIA_VISIBLE_DEVICES": "void",
        }
        environment.update(cycle_run_environment())
        command = ["unshare", "--net", "/usr/sbin/runuser", "-u", identity,
            "--", "/usr/bin/env", "-i"]
        command.extend(f"{key}={value}" for key, value in environment.items())
        command.extend(("/usr/bin/python3", "-m", module, action))
        return identity, command
    if not isinstance(request_name, str):
        raise CycleRunnerProcessError("cycle_process_request_name_invalid")
    if role == "oracle":
        valid_request_name = (
            _ORACLE_REQUEST_NAME.fullmatch(request_name) is not None
            or request_name == _SOURCE_SEED_CLOSE_REQUEST_NAME)
    else:
        valid_request_name = _NAME.fullmatch(request_name) is not None
    if not valid_request_name:
        raise CycleRunnerProcessError("cycle_process_request_name_invalid")
    root = repository_root.resolve(strict=True)
    if not root.is_dir():
        raise CycleRunnerProcessError("cycle_process_repository_root_invalid")
    if role == "runner":
        if arm_condition not in _ARM_SLUGS:
            raise CycleRunnerProcessError("cycle_process_arm_invalid")
        identity = "sc-runner-" + _ARM_SLUGS[arm_condition]
        module = ("tools.run_binary_policy_history_acquisition"
            if arm_condition in {"no-history", "static-relevant",
                "cumulative-relevant", "irrelevant-history"}
            else "tools.run_boolean_procedure_cycle_acquisition")
    elif role == "treatment-runner":
        if arm_condition not in _TREATMENT_SLUGS:
            raise CycleRunnerProcessError("cycle_process_arm_invalid")
        identity = "sc-runner-" + _TREATMENT_SLUGS[arm_condition]
        module = "tools.run_boolean_procedure_cycle_treatment_runner"
    elif role == "oracle":
        if arm_condition is not None:
            raise CycleRunnerProcessError("cycle_process_arm_invalid")
        identity = "sentient-oracle"
        module = "tools.score_boolean_procedure_cycle_packets"
    elif role == "custodian":
        if arm_condition is not None:
            raise CycleRunnerProcessError("cycle_process_arm_invalid")
        identity = "sentient-custodian"
        module = "tools.cognition_cycle_custodian_action"
    else:
        raise CycleRunnerProcessError("cycle_process_role_invalid")
    environment = {
        "HOME": "/nonexistent",
        "PATH": "/usr/bin:/bin",
        "PYTHONPATH": str(root),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "LC_ALL": "C",
        "CUDA_VISIBLE_DEVICES": "",
        "NVIDIA_VISIBLE_DEVICES": "void",
    }
    environment.update(cycle_run_environment())
    command = ["unshare", "--net", "/usr/sbin/runuser", "-u", identity, "--",
        "/usr/bin/env", "-i"]
    command.extend(f"{key}={value}" for key, value in environment.items())
    command.extend(("/usr/bin/python3", "-m", module, request_name))
    return identity, command


def _parse_time_report(value: str) -> tuple[int, int]:
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    status_line = re.compile(
        r"Command (?:exited with non-zero status [0-9]+|"
        r"terminated by signal [0-9]+)\Z")
    if not lines or any(not status_line.fullmatch(line)
            for line in lines[:-1]):
        raise CycleRunnerProcessError("cycle_process_measurement_invalid")
    fields = lines[-1].split("\t")
    if len(fields) != 3:
        raise CycleRunnerProcessError("cycle_process_measurement_invalid")
    try:
        user_seconds, system_seconds = (float(item) for item in fields[:2])
        peak_memory_kib = int(fields[2])
    except (ValueError, OverflowError) as exc:
        raise CycleRunnerProcessError(
            "cycle_process_measurement_invalid") from exc
    if (not 0 <= user_seconds <= _MAX_TIMEOUT_SECONDS
            or not 0 <= system_seconds <= _MAX_TIMEOUT_SECONDS
            or peak_memory_kib < 0):
        raise CycleRunnerProcessError("cycle_process_measurement_invalid")
    cpu_time_ns = round((user_seconds + system_seconds) * 1_000_000_000)
    return cpu_time_ns, peak_memory_kib * 1024


def _parse_response(*, role: str, output: bytes) -> dict[str, Any]:
    if len(output) > _MAX_OUTPUT_BYTES:
        raise CycleRunnerProcessError("cycle_process_output_too_large")

    def closed_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("cycle_process_response_duplicate_field")
            value[key] = item
        return value

    try:
        value = json.loads(output.decode("utf-8"),
            object_pairs_hook=closed_object)
    except (UnicodeError, ValueError) as exc:
        raise CycleRunnerProcessError("cycle_process_response_invalid") from exc
    if not isinstance(value, Mapping):
        raise CycleRunnerProcessError("cycle_process_response_invalid")
    expected = ({"response_name", "response_digest", "status"}
        if role in {"runner", "treatment-runner"} else
        {"result_name", "packet_digest", "authority"}
        if role == "oracle" else
        {"signing_key_id", "oracle_public_key_hex", "authority"}
        if role == "oracle-control" else
        {"action", "result_summary", "result_digest", "authority"})
    if set(value) != expected:
        raise CycleRunnerProcessError("cycle_process_response_invalid")
    if role in {"runner", "treatment-runner"}:
        if (not isinstance(value.get("response_name"), str)
                or not _NAME.fullmatch(value["response_name"])
                or not isinstance(value.get("response_digest"), str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                    value["response_digest"])
                or value.get("status") not in {"proposal_pending", "qualified",
                    "qualification_pending",
                    "search_exhausted", "search_budget_exceeded",
                    "rejected_and_excluded", "feedback_pending", "candidate",
                    "abstained"}):
            raise CycleRunnerProcessError("cycle_process_response_invalid")
    elif role == "oracle" and (not isinstance(value.get("result_name"), str)
            or (_ORACLE_RESULT_NAME.fullmatch(value["result_name"]) is None
                and value["result_name"] != _SOURCE_SEED_CLOSE_RESULT_NAME)
            or not isinstance(value.get("packet_digest"), str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}",
                value["packet_digest"])
            or value.get("authority") is not False):
        raise CycleRunnerProcessError("cycle_process_response_invalid")
    elif role == "oracle-control" and (
            not isinstance(value.get("signing_key_id"), str)
            or re.fullmatch(r"cycle-oracle-[0-9a-f]{16}",
                value["signing_key_id"]) is None
            or not isinstance(value.get("oracle_public_key_hex"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                value["oracle_public_key_hex"]) is None
            or value.get("authority") is not False):
        raise CycleRunnerProcessError("cycle_process_response_invalid")
    elif role == "custodian":
        summary = value.get("result_summary")
        semantic = {"action": value.get("action"),
            "result_summary": summary, "authority": False}
        observed_digest = "sha256:" + hashlib.sha256(json.dumps(
            semantic, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
        if (value.get("action") not in {"prepare_source", "build_archive",
                    "prepare_confirmatory", "prepare_binary_history_baseline",
                    "prepare_native_query_policy_pilot",
                    "prepare_failure_conflict_pilot",
                    "prepare_failure_conflict_cache_ablation_pilot",
                    "prepare_fail_fast_support_pilot",
                    "prepare_shared_prefix_support_pilot",
                    "build_procedure_history_generation_material",
                    "publish_library_inventory", "publish_stitch_templates",
                    "verify_external_source",
                    "import_external_source"}
                or not isinstance(summary, Mapping)
                or not isinstance(value.get("result_digest"), str)
                or value.get("result_digest") != observed_digest
                or value.get("authority") is not False):
            raise CycleRunnerProcessError("cycle_process_response_invalid")
    return dict(value)


def _child_resource_limits() -> None:
    """Bound the fixed child process without relying on its request contents."""
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (_MAX_TIMEOUT_SECONDS,
        _MAX_TIMEOUT_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_MAX_OUTPUT_BYTES,
        _MAX_OUTPUT_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    address_space = 2 * 1024 * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))


def run_cycle_request(*, role: str, request_name: str,
        repository_root: Path, arm_condition: str | None = None,
        timeout_seconds: int = 120) -> CycleProcessMeasurement:
    """Run one fixed runner, oracle, or custodian entrypoint in isolation.

    The caller must be root in the provisioned WSL domain. Every request is
    executed without network access under a dedicated UID. Captured stdout and
    stderr are bounded and represented in the return value by digests; only a
    strict answer-free JSON status packet is returned to the caller.
    """
    if os.name != "posix" or os.geteuid() != 0:
        raise CycleRunnerProcessError("cycle_process_root_wsl_required")
    if (type(timeout_seconds) is not int
            or not 1 <= timeout_seconds <= _MAX_TIMEOUT_SECONDS):
        raise CycleRunnerProcessError("cycle_process_timeout_invalid")
    identity, command = _request_command(role=role,
        arm_condition=arm_condition, request_name=request_name,
        repository_root=repository_root)
    with (tempfile.TemporaryFile(mode="w+b") as stdout_file,
            tempfile.TemporaryFile(mode="w+b") as stderr_file,
            tempfile.TemporaryDirectory(prefix="cycle-process-",
                dir=_ROOT / "private") as metric_dir):
        time_path = Path(metric_dir) / "time.txt"
        measured = ["/usr/bin/time", "-f", "%U\t%S\t%M", "-o",
            str(time_path), *command]
        started = time.monotonic_ns()
        try:
            process = subprocess.Popen(measured, stdin=subprocess.DEVNULL,
                stdout=stdout_file, stderr=stderr_file, close_fds=True,
                start_new_session=True,
                preexec_fn=_child_resource_limits,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
        except OSError as exc:
            raise CycleRunnerProcessError(
                "cycle_process_launch_failed") from exc
        try:
            return_code = process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            return_code = process.wait()
            timed_out = True
        else:
            timed_out = False
        elapsed_ns = time.monotonic_ns() - started
        stdout_file.seek(0, os.SEEK_END)
        stdout_size = stdout_file.tell()
        stderr_file.seek(0, os.SEEK_END)
        stderr_size = stderr_file.tell()
        if stdout_size > _MAX_OUTPUT_BYTES or stderr_size > _MAX_OUTPUT_BYTES:
            raise CycleRunnerProcessError("cycle_process_output_too_large")
        stdout_file.seek(0)
        stderr_file.seek(0)
        stdout = stdout_file.read()
        stderr = stderr_file.read()
        try:
            time_report = time_path.read_text(encoding="ascii")
        except (OSError, UnicodeError):
            time_report = ""
        try:
            cpu_time_ns, peak_memory_bytes = _parse_time_report(time_report)
        except CycleRunnerProcessError:
            cpu_time_ns, peak_memory_bytes = None, None
    if timed_out:
        termination_status = "timed_out"
        response: Mapping[str, Any] = {}
    elif return_code != 0:
        termination_status = "failed"
        response = {}
    else:
        try:
            response = _parse_response(role=role, output=stdout)
            termination_status = "completed"
        except CycleRunnerProcessError:
            termination_status = "invalid"
            response = {}
    return CycleProcessMeasurement(role=role, identity=identity,
        termination_status=termination_status, return_code=return_code,
        wall_clock_ns=elapsed_ns,
        cpu_time_ns=cpu_time_ns, peak_memory_bytes=peak_memory_bytes,
        stdout_digest="sha256:" + hashlib.sha256(stdout).hexdigest(),
        stderr_digest="sha256:" + hashlib.sha256(stderr).hexdigest(),
        response=response,
        failure_code=(_safe_failure_code(stderr=stderr)
            if termination_status != "completed" else None))
