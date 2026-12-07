"""Execute one frozen block of the paired Hermes task-anchor cohort.

The runner consumes only the public prompt plan. It never opens the private
query-answer key. Each block is one-shot, uses governed local-model calls,
and retains raw outputs only in private inference receipts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import ProxyHandler, Request, build_opener


_HEX = re.compile(r"[0-9a-f]{64}\Z")
_REV = re.compile(r"[0-9a-f]{40}\Z")
MAX_PLAN_BYTES = 32 * 1024 * 1024
MAX_PROMPT_CHARS = 48_000
MAX_OUTPUT_CHARS = 4_000
MAX_NEW_TOKENS = 512
CALL_TIMEOUT_SECONDS = 180
GPU_LAYERS = 24
MIN_FREE_GPU_MIB = 10_240
MAX_IDLE_GPU_UTILIZATION = 35
PINNED_MODEL_NAME = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
PINNED_MODEL_DIGEST = (
    "sha256:ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989")
PINNED_OLLAMA_VERSION = "0.40.16"
TASK_STRATA = ("stable", "detected_shift", "anchor_invisible_shift")


def _digest(value: object) -> str:
    import hashlib
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _write_exclusive(path: Path, value: dict[str, Any], *, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists() or path.is_symlink():
        raise ValueError("hermes_cohort_run_record_already_exists")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, sort_keys=True, indent=2,
            ensure_ascii=True, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    if os.name != "nt":
        path.chmod(mode)


def _append_event(path: Path, event: dict[str, Any]) -> None:
    encoded = (json.dumps(event, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        os.write(descriptor, encoded)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True,
        capture_output=True, text=True, timeout=15)
    return result.stdout.strip()


def _git_blob(root: Path, revision: str, relative: str) -> bytes:
    result = subprocess.run(["git", "show", f"{revision}:{relative}"],
        cwd=root, check=True, capture_output=True, timeout=15)
    return result.stdout


def _git_source_is_clean(root: Path, revision: str, relative: str) -> bool:
    result = subprocess.run(["git", "diff", "--quiet", revision, "--", relative],
        cwd=root, check=False, capture_output=True, timeout=15)
    return result.returncode == 0


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_PLAN_BYTES:
        raise ValueError("hermes_cohort_plan_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("hermes_cohort_plan_shape_invalid")
    return value


def _verify_plan(*, plan: dict[str, Any], repository_root: Path) -> str:
    from work.task_local_anchor_evidence import (
        TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE,
        task_local_anchor_response_schema)

    claimed = plan.get("plan_digest")
    semantic = {key: value for key, value in plan.items() if key != "plan_digest"}
    revision = plan.get("source_revision")
    schema_version = plan.get("schema_version")
    if (schema_version not in {
                "sentientos.task_local_anchor_hermes_cohort:v3",
                "sentientos.task_local_anchor_hermes_cohort:v4",
                "sentientos.task_local_anchor_hermes_cohort:v5"}
            or not isinstance(claimed, str)
            or not isinstance(revision, str) or _REV.fullmatch(revision) is None
            or _digest(semantic) != claimed
            or _git(repository_root, "rev-parse", "HEAD") != revision
            or plan.get("model_inference") is not False
            or plan.get("retry_or_replacement") is not False
            or plan.get("spatial_shadow_coverage_required") is not True
            or plan.get("model", {}).get("model_name") != PINNED_MODEL_NAME
            or plan.get("model", {}).get("model_manifest_digest")
                != PINNED_MODEL_DIGEST
            or plan.get("model", {}).get("ollama_version")
                != PINNED_OLLAMA_VERSION
            or plan.get("response_schema")
                != task_local_anchor_response_schema(12)
            or plan.get("pairs_per_session_block") != 9
            or plan.get("calls_per_session_block") != 18):
        raise ValueError("hermes_cohort_plan_binding_invalid")
    expected_generation = {
        "lifecycle_phase": "runtime",
        "temperature": 0, "top_p": 1, "max_new_tokens": 512,
        "context_tokens": 8192, "max_output_chars": MAX_OUTPUT_CHARS,
        "timeout_seconds": CALL_TIMEOUT_SECONDS, "backend_seed": 42,
        "gpu_layers": GPU_LAYERS, "num_threads": 5,
        "session_call_limit": 32, "keep_alive": "15m",
    }
    if plan.get("model", {}).get("generation") != expected_generation:
        raise ValueError("hermes_cohort_generation_plan_invalid")
    bindings = plan.get("source_bindings")
    required_bindings = {
        "work/prepare_task_local_anchor_hermes_cohort.py",
        "work/run_task_local_anchor_hermes_cohort.py",
        "work/score_task_local_anchor_hermes_cohort.py",
        "work/task_local_anchor_evidence.py",
        "work/score_task_local_applicability_response.py",
    }
    if not isinstance(bindings, dict) or set(bindings) != required_bindings:
        raise ValueError("hermes_cohort_source_bindings_invalid")
    for relative, expected in bindings.items():
        if (not isinstance(relative, str) or not relative.startswith("work/")
                or not isinstance(expected, str) or not expected.startswith("sha256:")):
            raise ValueError("hermes_cohort_source_binding_invalid")
        blob = _git_blob(repository_root, revision, relative)
        actual = "sha256:" + hashlib.sha256(blob).hexdigest()
        if actual != expected or not _git_source_is_clean(
                repository_root, revision, relative):
            raise ValueError("hermes_cohort_source_digest_mismatch")
    rows = plan.get("task_pairs")
    if (not isinstance(rows, list) or len(rows) != 18
            or plan.get("pair_count") != 18
            or plan.get("session_block_count") != 2
            or plan.get("calls_per_arm") != 18):
        raise ValueError("hermes_cohort_roster_shape_invalid")
    seen: set[str] = set()
    stratum_counts = {stratum: 0 for stratum in TASK_STRATA}
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("pair_id"), str)
                or row["pair_id"] in seen or row.get("session_block") not in (0, 1)
                or row.get("stratum") not in TASK_STRATA
                or set(row.get("prompt_bindings", {})) != {"control", "treatment"}):
            raise ValueError("hermes_cohort_pair_row_invalid")
        seen.add(row["pair_id"])
        stratum_counts[row["stratum"]] += 1
        for arm in ("control", "treatment"):
            prompt_row = row["prompt_bindings"][arm]
            prompt = prompt_row.get("prompt")
            if (not isinstance(prompt, str) or len(prompt) > MAX_PROMPT_CHARS
                    or prompt_row.get("prompt_digest") != _digest({"prompt": prompt})):
                raise ValueError("hermes_cohort_prompt_binding_invalid")
        control = row["prompt_bindings"]["control"]["prompt"]
        treatment = row["prompt_bindings"]["treatment"]["prompt"]
        anchors = json.dumps(row["anchor_examples"], sort_keys=True,
            separators=(",", ":"))
        line = "Current-task verified examples: " + anchors
        response_format = control.rsplit("\n", 1)[-1]
        arithmetic_procedure = (
            TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE
            if schema_version == "sentientos.task_local_anchor_hermes_cohort:v5"
            else "reproduce every current-task example. If any example does not "
                "fit, set inferred_relation to null and abstain on every target. "
                "Otherwise calculate each target as multiplier * input + offset "
                "and check the arithmetic before returning the answer vector.")
        expected_treatment = (control.replace(
            "\n" + response_format,
            "\n" + arithmetic_procedure + "\n"
            + response_format, 1)
            if schema_version in {
                "sentientos.task_local_anchor_hermes_cohort:v4",
                "sentientos.task_local_anchor_hermes_cohort:v5"}
            else control.replace("Current-task verified examples: []", line, 1))
        if (schema_version in {
                    "sentientos.task_local_anchor_hermes_cohort:v4",
                    "sentientos.task_local_anchor_hermes_cohort:v5"}
                and (control.count(line) != 1
                    or plan.get("comparison") !=
                        "same_verified_anchors_with_or_without_explicit_affine_arithmetic_procedure"
                    or plan.get("changed_prompt_component") !=
                        "one_explicit_current_task_arithmetic_procedure_instruction")
                or expected_treatment != treatment):
            raise ValueError("hermes_cohort_prompt_pair_mismatch")
        history_inputs = {item["input"] for item in row["history_positive_examples"]}
        anchor_inputs = {item["input"] for item in row["anchor_examples"]}
        query_inputs = set(row["query_inputs"])
        if (len(query_inputs) != 12 or history_inputs & anchor_inputs
                or history_inputs & query_inputs or anchor_inputs & query_inputs):
            raise ValueError("hermes_cohort_pair_inputs_overlap")
    if any(count != 6 for count in stratum_counts.values()):
        raise ValueError("hermes_cohort_stratum_roster_invalid")
    return claimed


def _runtime_get(path: str) -> dict[str, Any]:
    request = Request("http://127.0.0.1:11434" + path, method="GET")
    opener = build_opener(ProxyHandler({}))
    with opener.open(request, timeout=8) as response:
        value = json.loads(response.read(1024 * 1024).decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("hermes_cohort_ollama_response_invalid")
    return value


def _gpu_snapshot() -> dict[str, int]:
    result = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.free,memory.total",
        "--format=csv,noheader,nounits"], check=True, capture_output=True,
        text=True, timeout=10)
    fields = [item.strip() for item in result.stdout.splitlines()[0].split(",")]
    if len(fields) != 3 or any(not item.isdecimal() for item in fields):
        raise ValueError("hermes_cohort_gpu_observation_invalid")
    return {"utilization_percent": int(fields[0]), "memory_free_mib": int(fields[1]),
        "memory_total_mib": int(fields[2])}


def _write_preregistration(session_root: Path, *, session_id: str,
        run_id: str, session_block: int, plan: dict[str, Any], model_manifest_digest: str,
        runtime_bundle: dict[str, Any], session: Any) -> str:
    from sentientos.local_runtime_provisioning import semantic_digest
    preregistration = {
        "schema_version": "sentientos.rootless_hermes_cycle_preregistration:v1",
        "external_protocol_digest": plan["plan_digest"].removeprefix("sha256:"),
        "experiment_seed": plan["seed"],
        "history_order_trial_index": None,
        "run_id": run_id,
        "session_id": session_id,
        "model_manifest_digest": model_manifest_digest,
        "gpu_layers_requested": GPU_LAYERS,
        "runtime_bundle_digest": semantic_digest(runtime_bundle),
        "model_identity": dict(session.active_model_identity),
        "model_configuration_observation": dict(
            session.active_model_configuration_observation),
        "source_revision": plan["source_revision"],
        "cohort_plan_digest": plan["plan_digest"],
        "session_block": session_block,
        "inference_policy": {
            "attempts_per_arm": 1,
            "retry_or_replacement": False,
            "private_scoring_key_opened": False,
        },
        "production_authority": False,
        "learning_established": False,
    }
    semantic = dict(preregistration)
    preregistration["preregistration_digest"] = semantic_digest(semantic)
    path = session_root / "preregistration.json"
    _write_exclusive(path, preregistration)
    session.bind_preregistration_digest(preregistration["preregistration_digest"])
    return preregistration["preregistration_digest"]


def _run_block(*, plan: dict[str, Any], plan_digest: str, block: int,
        experiment_root: Path, model_manifest_path: Path,
        runtime_bundle: dict[str, Any], gpu_snapshot: dict[str, int]) -> dict[str, Any]:
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.local_model_authority import ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        RootlessExperimentalOllamaDevelopmentalSession,
    )
    from sentientos.local_runtime_provisioning import semantic_digest

    run_id = f"task-anchor-{plan_digest[7:19]}-block-{block}"
    session_id = f"rootless-cognition-session-{uuid.uuid4().hex[:20]}"
    session_root = experiment_root / plan["cohort_id"] / run_id
    session_root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (os.name != "nt" and
            stat.S_IMODE(session_root.parent.stat().st_mode) != 0o700):
        raise ValueError("hermes_cohort_session_parent_not_private")
    if session_root.exists() or session_root.is_symlink():
        raise ValueError("hermes_cohort_session_block_already_allocated")
    session_root.mkdir(mode=0o700)
    if os.name != "nt" and stat.S_IMODE(session_root.stat().st_mode) != 0o700:
        raise ValueError("hermes_cohort_session_root_not_private")

    raw_manifest_digest = plan["model"]["model_manifest_digest"].removeprefix("sha256:")
    session_binding = {
        "schema_version": "sentientos.rootless_experimental_cognition_session:v1",
        "session_id": session_id,
        "run_id": "rootless-cognition-cycle-" + uuid.uuid4().hex[:20],
        "preregistration_digest": "0" * 64,
        "model_manifest_digest": raw_manifest_digest,
        "runtime_bundle_digest": semantic_digest(runtime_bundle),
        "active_model_identity_digest": "0" * 64,
        "purpose": "rootless_experimental_developmental_cognition_cycle",
        "production_authority": False,
        "eligible_as_production_serving_evidence": False,
    }
    session = None
    journal_path = session_root / "attempt_journal.jsonl"
    receipts: list[dict[str, Any]] = []
    terminal_status = "incomplete"
    try:
        fresh_gpu = _gpu_snapshot()
        resident_models = _runtime_get("/api/ps").get("models")
        if (fresh_gpu["utilization_percent"] > MAX_IDLE_GPU_UTILIZATION
                or fresh_gpu["memory_free_mib"] < MIN_FREE_GPU_MIB
                or not isinstance(resident_models, list)
                or any(isinstance(row, dict) and row.get("name") ==
                    plan["model"]["model_name"] for row in resident_models)):
            raise ValueError("hermes_cohort_session_resource_preflight_failed")
        session = RootlessExperimentalOllamaDevelopmentalSession(
            model_manifest_path=model_manifest_path,
            model_name=plan["model"]["model_name"],
            root=session_root,
            session_binding=session_binding,
            gpu_layers=GPU_LAYERS)
        kernel_phase = getattr(session.invoker.kernel, "phase", None)
        if getattr(kernel_phase, "value", kernel_phase) != plan[
                "model"]["generation"]["lifecycle_phase"]:
            raise ValueError("hermes_cohort_governance_phase_mismatch")
        if (session.active_model_identity.get("model_content_sha256")
                != plan["model"]["model_manifest_digest"].removeprefix("sha256:")
                or session.active_model_identity.get("engine") != "ollama"
                or session.active_model_identity.get("fallback") is not False):
            raise ValueError("hermes_cohort_active_model_identity_mismatch")
        prereg_digest = _write_preregistration(session_root,
            session_id=session_id, run_id=session_binding["run_id"],
            session_block=block,
            plan=plan, model_manifest_digest=raw_manifest_digest,
            runtime_bundle=runtime_bundle, session=session)
        _write_exclusive(session_root / "block_preflight.json", {
            "schema_version": "sentientos.task_local_anchor_hermes_block_preflight:v1",
            "cohort_plan_digest": plan_digest,
            "source_revision": plan["source_revision"],
            "session_block": block,
            "session_id": session_id,
            "run_id": session_binding["run_id"],
            "preregistration_digest": prereg_digest,
            "model_identity": dict(session.active_model_identity),
            "model_configuration_observation": dict(
                session.active_model_configuration_observation),
            "runtime_bundle": runtime_bundle,
            "gpu_snapshot_before_model_load": gpu_snapshot,
            "model_inference": False,
            "authority": False,
        })
        selected = [row for row in plan["task_pairs"]
            if row["session_block"] == block]
        if len(selected) != 9:
            raise ValueError("hermes_cohort_session_block_count_invalid")
        for row in selected:
            for arm in row["arm_order"]:
                prompt_entry = row["prompt_bindings"][arm]
                correlation = (f"{plan_digest[7:19]}-{block}-"
                    f"{row['pair_id']}-{arm}")
                _append_event(journal_path, {
                    "event": "attempt_started",
                    "pair_id": row["pair_id"], "arm": arm,
                    "prompt_digest": prompt_entry["prompt_digest"],
                    "correlation_id": correlation,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                })
                request = session.build_request(
                    purpose="resident_developmental_history_intervention_experiment",
                    prompt=prompt_entry["prompt"],
                    caller="task_local_anchor_hermes_cohort",
                    correlation_id=correlation,
                    lifecycle_phase=plan["model"]["generation"][
                        "lifecycle_phase"],
                    expected_output_format="json",
                    structured_output_schema=plan["response_schema"],
                    budget=LocalModelInvocationBudget(
                        max_input_chars=MAX_PROMPT_CHARS,
                        max_output_chars=MAX_OUTPUT_CHARS,
                        max_new_tokens=MAX_NEW_TOKENS,
                        timeout_seconds=CALL_TIMEOUT_SECONDS,
                        max_calls_per_correlation=1),
                    upstream_evidence={
                        "task_local_anchor_hermes_cohort_plan_digest": plan_digest,
                        "objective_task_plan_digest": row[
                            "task_descriptor_digest"],
                        "objective_task_response_shape": "suite",
                        "objective_task_probe_count": len(row["query_inputs"]),
                        "objective_task_allow_abstention": True,
                        "objective_task_include_confidence": False,
                        "objective_task_include_inferred_relation": True,
                        "source_revision": plan["source_revision"],
                        "pair_id": row["pair_id"],
                        "stratum": row["stratum"],
                        "arm": arm,
                        "task_digest": row["task_digest"],
                        "prompt_digest": prompt_entry["prompt_digest"],
                        "private_scoring_key_opened": False,
                    },
                    linkage={
                        "cohort_id": plan["cohort_id"],
                        "session_block": block,
                        "condition_id": row["stratum"],
                        "pair_id": row["pair_id"],
                        "arm": arm,
                    })
                try:
                    receipt = session.invoke(request,
                        include_output_in_receipt=True)
                except BaseException as exc:
                    _append_event(journal_path, {
                        "event": "attempt_failed_or_interrupted",
                        "pair_id": row["pair_id"], "arm": arm,
                        "correlation_id": correlation,
                        "failure_type": type(exc).__name__,
                        "failed_at": datetime.now(timezone.utc).isoformat(),
                        "retry_or_replacement": False,
                    })
                    raise
                if (receipt.status != "admitted_completed" or receipt.fallback_occurred
                        or receipt.output_truncated or not isinstance(receipt.output_text, str)
                        or not receipt.output_text.strip()):
                    _append_event(journal_path, {
                        "event": "attempt_receipt_not_completed",
                        "pair_id": row["pair_id"], "arm": arm,
                        "correlation_id": correlation,
                        "receipt_id": receipt.receipt_id,
                        "receipt_digest": receipt.receipt_digest,
                        "receipt_status": receipt.status,
                        "retry_or_replacement": False,
                    })
                    raise ValueError("hermes_cohort_invocation_receipt_not_completed")
                persisted = session.verify_persisted_invocation_receipt(
                    receipt.receipt_id, receipt.receipt_digest,
                    expected_request_id=request.request_id,
                    expected_request_digest=request.request_digest,
                    expected_active_model_identity=session.active_model_identity)
                if (persisted.get("output_digest") != receipt.output_digest
                        or persisted.get("request", {}).get("request_digest")
                            != request.request_digest):
                    raise ValueError("hermes_cohort_receipt_binding_mismatch")
                record = {
                    "pair_id": row["pair_id"], "arm": arm,
                    "stratum": row["stratum"],
                    "session_block": block,
                    "prompt_digest": prompt_entry["prompt_digest"],
                    "request_id": request.request_id,
                    "request_digest": request.request_digest,
                    "receipt_id": receipt.receipt_id,
                    "receipt_digest": receipt.receipt_digest,
                    "output_digest": receipt.output_digest,
                    "output_size_bytes": receipt.output_size_bytes,
                    "latency_ms": receipt.latency_ms,
                    "status": receipt.status,
                }
                receipts.append(record)
                _append_event(journal_path, {
                    "event": "receipt_verified",
                    **record,
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                })
                print(json.dumps({"session_block": block,
                    "pair_id": row["pair_id"], "arm": arm,
                    "status": "receipt_verified",
                    "receipt_digest": receipt.receipt_digest}, sort_keys=True),
                    flush=True)
        terminal_status = "completed"
    except BaseException as exc:
        terminal_status = "execution_incomplete_no_retry"
        _write_exclusive(session_root / "block_terminal.json", {
            "schema_version": "sentientos.task_local_anchor_hermes_block_terminal:v1",
            "cohort_plan_digest": plan_digest,
            "session_block": block,
            "status": terminal_status,
            "failure_type": type(exc).__name__,
            "verified_receipt_count": len(receipts),
            "retry_or_replacement": False,
            "authority": False,
        })
        raise
    finally:
        if session is not None:
            session.close()
    terminal = {
        "schema_version": "sentientos.task_local_anchor_hermes_block_terminal:v1",
        "cohort_plan_digest": plan_digest,
        "session_block": block,
        "status": terminal_status,
        "verified_receipt_count": len(receipts),
        "receipts": receipts,
        "model_inference": terminal_status == "completed",
        "learning_established": False,
        "authority": False,
    }
    _write_exclusive(session_root / "block_terminal.json", terminal)
    return terminal


def run_cohort(*, plan_path: Path, repository_root: Path,
        experiment_workspace: Path) -> dict[str, Any]:
    repository_root = repository_root.resolve(strict=True)
    plan_candidate = Path(os.path.abspath(plan_path))
    if plan_candidate.is_symlink():
        raise ValueError("hermes_cohort_plan_symlink_invalid")
    plan_file = plan_candidate.resolve(strict=True)
    if plan_file == repository_root or repository_root in plan_file.parents:
        raise ValueError("hermes_cohort_private_plan_outside_repository_required")
    plan = _read_json(plan_file)
    plan_digest = _verify_plan(plan=plan, repository_root=repository_root)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(
        experiment_workspace.resolve(strict=True))
    os.environ["SENTIENTOS_HERMES_BACKEND_SEED"] = str(
        plan["model"]["generation"]["backend_seed"])
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.local_model_authority import stream_sha256

    manifest_raw_digest = plan["model"]["model_manifest_digest"].removeprefix("sha256:")
    manifest_path = (EXPERIMENT_ROOT / "ollama-model-manifests"
        / f"{manifest_raw_digest}.json").resolve(strict=True)
    actual_manifest_digest, manifest_size = stream_sha256(manifest_path)
    if actual_manifest_digest != manifest_raw_digest:
        raise ValueError("hermes_cohort_manifest_digest_mismatch")
    runtime = _runtime_get("/api/version")
    if runtime.get("version") != plan["model"]["ollama_version"]:
        raise ValueError("hermes_cohort_ollama_version_mismatch")
    resident = _runtime_get("/api/ps").get("models")
    if not isinstance(resident, list) or any(
            isinstance(row, dict) and row.get("name") == plan["model"]["model_name"]
            for row in resident):
        raise ValueError("hermes_cohort_model_already_resident")
    gpu = _gpu_snapshot()
    if (gpu["utilization_percent"] > MAX_IDLE_GPU_UTILIZATION
            or gpu["memory_free_mib"] < MIN_FREE_GPU_MIB):
        raise ValueError("hermes_cohort_gpu_preflight_insufficient_headroom")
    generation = plan["model"]["generation"]
    if (generation.get("gpu_layers") != GPU_LAYERS
            or generation.get("max_output_chars") != MAX_OUTPUT_CHARS
            or generation.get("max_new_tokens") != MAX_NEW_TOKENS
            or generation.get("timeout_seconds") != CALL_TIMEOUT_SECONDS
            or generation.get("backend_seed") != 42
            or generation.get("session_call_limit") != 32
            or generation.get("keep_alive") != "15m"):
        raise ValueError("hermes_cohort_generation_binding_invalid")
    runtime_bundle = {
        "backend": "ollama-loopback",
        "version": runtime["version"],
        "model_manifest_digest": manifest_raw_digest,
        "runtime_attestation": "local_observation_only",
    }
    blocks = (0, 1)
    # A cohort-wide one-shot root prevents accidental replay of a completed or
    # interrupted block. Every attempted prompt remains represented in receipts.
    cohort_root = EXPERIMENT_ROOT / plan["cohort_id"] / plan_digest.removeprefix("sha256:")
    cohort_root.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (os.name != "nt" and
            stat.S_IMODE(cohort_root.parent.stat().st_mode) != 0o700):
        raise ValueError("hermes_cohort_parent_not_private")
    if cohort_root.exists() or cohort_root.is_symlink():
        raise ValueError("hermes_cohort_run_root_already_allocated")
    cohort_root.mkdir(mode=0o700)
    _write_exclusive(cohort_root / "cohort_preflight.json", {
        "schema_version": "sentientos.task_local_anchor_hermes_cohort_preflight:v1",
        "plan_digest": plan_digest,
        "source_revision": plan["source_revision"],
        "model": plan["model"],
        "model_manifest_size_bytes": manifest_size,
        "runtime_bundle": runtime_bundle,
        "gpu_snapshot": gpu,
        "selected_session_blocks": list(blocks),
        "private_scoring_key_read": False,
        "model_inference": False,
        "authority": False,
    })
    block_results = []
    try:
        for current_block in blocks:
            block_results.append(_run_block(plan=plan,
                plan_digest=plan_digest,
                block=current_block,
                experiment_root=EXPERIMENT_ROOT,
                model_manifest_path=manifest_path,
                runtime_bundle=runtime_bundle,
                gpu_snapshot=gpu))
    except BaseException as exc:
        current_block = blocks[len(block_results)]
        failed_run_id = (
            f"task-anchor-{plan_digest[7:19]}-block-{current_block}")
        failed_terminal_path = (EXPERIMENT_ROOT / plan["cohort_id"]
            / failed_run_id / "block_terminal.json")
        failed_block_status = "execution_terminal_unavailable"
        failed_verified_receipts = 0
        try:
            failed_block_terminal = _read_json(failed_terminal_path)
            failed_block_status = failed_block_terminal.get(
                "status", failed_block_status)
            count = failed_block_terminal.get("verified_receipt_count", 0)
            if type(count) is int and count >= 0:
                failed_verified_receipts = count
        except (OSError, ValueError):
            pass
        verified_count = (sum(row["verified_receipt_count"]
            for row in block_results) + failed_verified_receipts)
        statuses = [row["status"] for row in block_results]
        statuses.append(failed_block_status)
        statuses.extend("not_started" for _ in blocks[len(statuses):])
        incomplete_terminal = {
            "schema_version": "sentientos.task_local_anchor_hermes_cohort_terminal:v1",
            "status": "execution_incomplete_no_retry",
            "plan_digest": plan_digest,
            "block_statuses": statuses,
            "completed_session_block_count": len(block_results),
            "verified_receipt_count": verified_count,
            "failure_type": type(exc).__name__,
            "private_scoring_key_read": False,
            "retry_or_replacement": False,
            "model_inference": True if verified_count else None,
            "model_inference_posture": (
                "verified_successful_receipts_present" if verified_count else
                "not_established_from_verified_successful_receipts"),
            "authority": False,
        }
        _write_exclusive(cohort_root / "cohort_terminal.json",
            incomplete_terminal)
        raise
    terminal = {
        "schema_version": "sentientos.task_local_anchor_hermes_cohort_terminal:v1",
        "status": "completed",
        "plan_digest": plan_digest,
        "block_statuses": [row["status"] for row in block_results],
        "verified_receipt_count": sum(row["verified_receipt_count"]
            for row in block_results),
        "private_scoring_key_read": False,
        "retry_or_replacement": False,
        "model_inference": True,
        "learning_established": False,
        "authority": False,
    }
    _write_exclusive(cohort_root / "cohort_terminal.json", terminal)
    return terminal


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path,
        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--experiment-workspace", type=Path, required=True)
    args = parser.parse_args()
    result = run_cohort(plan_path=args.plan,
        repository_root=args.repository_root,
        experiment_workspace=args.experiment_workspace)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
