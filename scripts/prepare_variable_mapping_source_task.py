#!/usr/bin/env python3
"""Prepare one private variable-mapping source-task slot without inference."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
from typing import Any, Mapping, cast

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
    _digest,
    variable_mapping_application_task_set,
    verify_variable_mapping_application_roster,
)
from sentientos.config import GenerationConfig, ModelCandidate, ModelConfig
from sentientos.local_model import (
    candidate_configuration_digest_from_payload,
    candidate_configuration_payload,
)
from sentientos.resident_developmental_cognition import objective_request_payload
from sentientos.local_model_authority import digest_payload, stream_sha256
from sentientos.resident_developmental_writeback import DevelopmentalHistoryStore
from sentientos.resident_developmental_cognition import (
    MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS,
)
from sentientos.rootless_experimental_ollama_epistemic_session import (
    ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
    ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED,
    _rootless_ollama_model_options,
)
from sentientos.windows_handle_custody import (
    read_explicit_file,
    verify_explicit_directory,
)
from scripts.preflight_resident_historical_examples_pair import (
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLAN_SCHEMA = "sentientos.variable_mapping_source_task_execution_plan:v2"
PLAN_SCHEMA_V3 = "sentientos.variable_mapping_source_task_execution_plan:v3"
PLAN_SCHEMA_V4 = "sentientos.variable_mapping_source_task_execution_plan:v4"
PLAN_SCHEMA_V5 = "sentientos.variable_mapping_source_task_execution_plan:v5"
SOURCE_TASK_OWNER_PROMPT_CHAR_BUDGET = 28_672


def active_model_configuration_digest(*, model_name: str, manifest_path: Path,
        manifest_digest: str, gpu_layers: int, backend_seed: int) -> str:
    if backend_seed != ROOTLESS_EXPERIMENTAL_OLLAMA_BACKEND_SEED:
        raise ValueError("variable_mapping_source_backend_seed_environment_mismatch")
    options = _rootless_ollama_model_options(model_name=model_name,
        manifest_digest=manifest_digest, gpu_layers=gpu_layers)
    candidate = ModelCandidate(manifest_path, "ollama", model_name, options)
    model_config = ModelConfig([candidate], default_engine="ollama",
        max_context_tokens=8192,
        generation=GenerationConfig(
            max_new_tokens=ROOTLESS_DEVELOPMENTAL_MAX_NEW_TOKENS,
            temperature=0, top_p=1))
    payload = candidate_configuration_payload(candidate, model_config, "ollama")
    return candidate_configuration_digest_from_payload(payload)


def _write_private_plan(path: Path, value: dict[str, Any]) -> None:
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")
    _write_private_bytes(path, raw, max_bytes=1_048_576)


def _write_private_bytes(path: Path, raw: bytes, *, max_bytes: int) -> None:
    resolved_parent = path.parent.resolve(strict=True)
    resolved_path = resolved_parent / path.name
    if (resolved_parent == REPOSITORY_ROOT
            or REPOSITORY_ROOT in resolved_parent.parents
            or path.is_symlink()
            or resolved_path.exists()
            or len(raw) > max_bytes):
        raise ValueError("variable_mapping_source_plan_path_invalid")
    if os.name == "nt":
        verify_explicit_directory(resolved_parent, require_private_acl=True)
    elif resolved_parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("variable_mapping_source_plan_directory_not_private")
    descriptor = os.open(resolved_path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        resolved_path.unlink(missing_ok=True)
        raise
    if os.name == "nt":
        read_explicit_file(resolved_path, max_bytes=max_bytes,
            require_private_acl=True)
    elif resolved_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        resolved_path.unlink(missing_ok=True)
        raise ValueError("variable_mapping_source_plan_file_not_private")


def _read_private_bytes(path: Path, *, max_bytes: int) -> bytes:
    if path.is_symlink():
        raise ValueError("variable_mapping_source_private_file_path_invalid")
    resolved = path.resolve(strict=True)
    if (resolved == REPOSITORY_ROOT or REPOSITORY_ROOT in resolved.parents
            or not resolved.is_file() or resolved.stat().st_size > max_bytes):
        raise ValueError("variable_mapping_source_private_file_path_invalid")
    if os.name == "nt":
        return read_explicit_file(resolved, max_bytes=max_bytes,
            require_private_acl=True)
    if (resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or resolved.parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("variable_mapping_source_private_file_not_private")
    return resolved.read_bytes()


def _read_private_plan(path: Path) -> dict[str, Any]:
    if path.is_symlink():
        raise ValueError("variable_mapping_source_plan_path_invalid")
    resolved = path.resolve(strict=True)
    if (REPOSITORY_ROOT == resolved or REPOSITORY_ROOT in resolved.parents
            or resolved.is_symlink() or not resolved.is_file()
            or resolved.stat().st_size > 1_048_576):
        raise ValueError("variable_mapping_source_plan_path_invalid")
    if os.name == "nt":
        raw = read_explicit_file(resolved, max_bytes=1_048_576,
            require_private_acl=True)
    else:
        if (resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
                or resolved.parent.stat().st_mode
                    & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("variable_mapping_source_plan_not_private")
        raw = resolved.read_bytes()

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, value in pairs:
            if name in result:
                raise ValueError("variable_mapping_source_plan_duplicate_key")
            result[name] = value
        return result

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("variable_mapping_source_plan_invalid_constant")))
    pretty = json.dumps(value, sort_keys=True, indent=2).encode("utf-8") + b"\n"
    compact = (json.dumps(value, sort_keys=True, separators=(",", ":"))
        .encode("utf-8") + b"\n")
    if (not isinstance(value, dict) or raw not in {pretty, compact}):
        raise ValueError("variable_mapping_source_plan_noncanonical")
    return value


def _source_recurrence_context_id(*, key: str, roster_seed: int,
        pair_id: str) -> str:
    """Derive one opaque, roster-bound stable context identity per mapping."""
    payload = ("sentientos.variable_mapping_recurrence_context:v1\0"
        + str(roster_seed) + "\0" + pair_id).encode("ascii")
    return "ctx_" + hmac.new(bytes.fromhex(key), payload,
        hashlib.sha256).hexdigest()


def _source_unseen_recurrence_context_id(*, key: str, roster_seed: int,
        pair_id: str) -> str:
    """Derive an opaque context identity outside the acquired source roster."""
    payload = ("sentientos.variable_mapping_unseen_context:v1\0"
        + str(roster_seed) + "\0" + pair_id).encode("ascii")
    return "ctx_" + hmac.new(bytes.fromhex(key), payload,
        hashlib.sha256).hexdigest()


def prepare_source_task_plan(*, roster_path: Path, key_path: Path,
        roster_seed: int, pair_id: str, source_run_index: int,
        output_path: Path, model_name: str, model_manifest_path: Path,
        backend_seed: int, gpu_layers: int,
        bind_recurrence_context: bool = False,
        source_evaluator_feedback: bool = False) -> dict[str, Any]:
    """Reconstruct and seal one source task into an exclusive private file."""
    if (type(roster_seed) is not int or not 0 < roster_seed <= 2**32 - 1
            or type(source_run_index) is not int
            or source_run_index not in {1, 2, 3}
            or not isinstance(pair_id, str)
            or re.fullmatch(r"variable-mapping-[0-9]{2}", pair_id,
                flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_task_selection_invalid")
    if (not isinstance(model_name, str) or not model_name.strip()
            or type(backend_seed) is not int or not 0 <= backend_seed <= 2**31 - 1
            or type(gpu_layers) is not int or not 1 <= gpu_layers <= 128):
        raise ValueError("variable_mapping_source_model_configuration_invalid")
    manifest_path = model_manifest_path.expanduser().resolve(strict=True)
    if not manifest_path.is_file():
        raise ValueError("variable_mapping_source_model_manifest_invalid")
    model_manifest_digest, model_manifest_size = stream_sha256(manifest_path)
    active_configuration_digest = active_model_configuration_digest(
        model_name=model_name, manifest_path=manifest_path,
        manifest_digest=model_manifest_digest, gpu_layers=gpu_layers,
        backend_seed=backend_seed)
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if roster.get("schema_version") not in {
            "sentientos.variable_mapping_application_roster:v2",
            "sentientos.variable_mapping_application_roster:v3"}:
        raise ValueError("variable_mapping_source_roster_version_unsupported")
    verify_variable_mapping_application_roster(
        key, roster_seed=roster_seed, roster=roster)
    rows = roster.get("pairs")
    if not isinstance(rows, list):
        raise ValueError("variable_mapping_roster_pairs_invalid")
    selected = [row for row in rows if isinstance(row, dict)
        and row.get("pair_id") == pair_id]
    if len(selected) != 1:
        raise ValueError("variable_mapping_source_pair_missing")
    row = selected[0]
    support_inputs = row.get("support_inputs_by_run")
    nonces = row.get("task_commitment_nonces")
    if (not isinstance(support_inputs, list)
            or not isinstance(nonces, list)
            or len(nonces) != len(support_inputs) + 1
            or source_run_index > len(support_inputs)):
        raise ValueError("variable_mapping_source_pair_invalid")
    protocol_version = (3 if roster.get("schema_version") ==
        "sentientos.variable_mapping_application_roster:v3" else 2)
    if type(bind_recurrence_context) is not bool:
        raise ValueError("variable_mapping_source_context_profile_invalid")
    if (type(source_evaluator_feedback) is not bool
            or source_evaluator_feedback and not bind_recurrence_context):
        raise ValueError("variable_mapping_source_feedback_profile_invalid")
    if bind_recurrence_context and protocol_version != 3:
        raise ValueError("variable_mapping_context_source_requires_v3_roster")
    context_id = (_source_recurrence_context_id(key=key,
        roster_seed=roster_seed, pair_id=pair_id)
        if bind_recurrence_context else None)
    tasks = variable_mapping_application_task_set(
        multiplier=row["multiplier"], offset=row["offset"],
        support_inputs_by_run=tuple(tuple(values)
            for values in support_inputs),
        probe_inputs=tuple(row["probe_inputs"]),
        commitment_nonces=tuple(nonces),
        protocol_version=protocol_version,
        family_contract_version=7 if bind_recurrence_context else 5,
        recurrence_context_id=context_id,
        recurrence_context_status=("stable" if bind_recurrence_context
            else None),
        source_evaluator_feedback=source_evaluator_feedback)
    task = tasks[source_run_index - 1]
    request_id = f"variable-mapping-source:{pair_id}:run-{source_run_index}"
    request = objective_request_payload(request_id=request_id, task=task)
    run_id = "rootless-cognition-cycle-" + secrets.token_hex(10)
    experiment_seed = secrets.randbelow(2**32 - 1) + 1
    semantic = {
        "schema_version": (PLAN_SCHEMA_V5 if source_evaluator_feedback else
            PLAN_SCHEMA_V4 if bind_recurrence_context else
            PLAN_SCHEMA_V3 if protocol_version == 3
            else PLAN_SCHEMA),
        "run_id": run_id,
        "experiment_seed": experiment_seed,
        "roster_digest": roster["roster_digest"],
        "roster_seed": roster_seed,
        "task_commitment_key_file_sha256": key_file_sha256,
        "model_configuration": {
            "model_name": model_name,
            "model_manifest_digest": "sha256:" + model_manifest_digest,
            "model_manifest_size": model_manifest_size,
            "backend_seed": backend_seed,
            "gpu_layers": gpu_layers,
            "active_configuration_digest": active_configuration_digest,
        },
        "execution_limits": {
            "inference_timeout_seconds": MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS,
            "owner_prompt_char_budget": SOURCE_TASK_OWNER_PROMPT_CHAR_BUDGET,
        },
        "pair_id": pair_id,
        "source_run_index": source_run_index,
        "task_family_id": VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        "task_commitment_nonce": nonces[source_run_index - 1],
        "task": task.specification(),
        "task_descriptor": task.public_descriptor(),
        "request": dict(request),
        "inference_performed": False,
        "authority": False,
    }
    plan = {**semantic, "plan_digest": _digest(semantic)}
    _write_private_plan(output_path, plan)
    return {
        "schema_version": ("sentientos.variable_mapping_source_task_plan_receipt:v4"
            if source_evaluator_feedback else
            "sentientos.variable_mapping_source_task_plan_receipt:v3"
            if bind_recurrence_context else
            "sentientos.variable_mapping_source_task_plan_receipt:v2"
            if protocol_version == 3 else
            "sentientos.variable_mapping_source_task_plan_receipt:v1"),
        "plan_digest": plan["plan_digest"],
        "task_digest": task.public_descriptor()["task_digest"],
        "request_digest": request["request_digest"],
        "pair_id": pair_id,
        "source_run_index": source_run_index,
        "run_id": run_id,
        "experiment_seed": experiment_seed,
        "inference_performed": False,
        "authority": False,
    }


def load_verified_source_task_plan(*, plan_path: Path, roster_path: Path,
        key_path: Path) -> tuple[dict[str, Any], ObjectivePredictionTask]:
    """Rebuild one private plan from the roster and reject altered bindings."""
    plan = _read_private_plan(plan_path)
    expected_fields = {
        "schema_version", "run_id", "experiment_seed", "roster_digest",
        "roster_seed", "task_commitment_key_file_sha256",
        "model_configuration", "execution_limits", "pair_id",
        "source_run_index", "task_family_id", "task_commitment_nonce",
        "task", "task_descriptor", "request", "inference_performed",
        "authority", "plan_digest",
    }
    if set(plan) != expected_fields:
        raise ValueError("variable_mapping_source_plan_fields_invalid")
    semantic = {key: value for key, value in plan.items()
        if key != "plan_digest"}
    if (plan.get("schema_version") not in {
                PLAN_SCHEMA, PLAN_SCHEMA_V3, PLAN_SCHEMA_V4, PLAN_SCHEMA_V5}
            or plan.get("plan_digest") != _digest(semantic)
            or plan.get("inference_performed") is not False
            or plan.get("authority") is not False
            or not isinstance(plan.get("run_id"), str)
            or re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}",
                plan["run_id"], flags=re.ASCII) is None
            or type(plan.get("experiment_seed")) is not int
            or not 0 < plan["experiment_seed"] <= 2**32 - 1):
        raise ValueError("variable_mapping_source_plan_binding_invalid")
    model_configuration = plan.get("model_configuration")
    if (not isinstance(model_configuration, dict)
            or set(model_configuration) != {"model_name", "model_manifest_digest",
                "model_manifest_size", "backend_seed", "gpu_layers",
                "active_configuration_digest"}
            or not isinstance(model_configuration.get("model_name"), str)
            or not model_configuration["model_name"].strip()
            or not isinstance(model_configuration.get("model_manifest_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                model_configuration["model_manifest_digest"], flags=re.ASCII) is None
            or type(model_configuration.get("model_manifest_size")) is not int
            or model_configuration["model_manifest_size"] <= 0
            or type(model_configuration.get("backend_seed")) is not int
            or not 0 <= model_configuration["backend_seed"] <= 2**31 - 1
            or type(model_configuration.get("gpu_layers")) is not int
            or not 1 <= model_configuration["gpu_layers"] <= 128
            or not isinstance(model_configuration.get(
                "active_configuration_digest"), str)
            or re.fullmatch(r"[0-9a-f]{64}",
                model_configuration["active_configuration_digest"],
                flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_model_configuration_invalid")
    execution_limits = plan.get("execution_limits")
    if (not isinstance(execution_limits, dict)
            or set(execution_limits) != {"inference_timeout_seconds",
                "owner_prompt_char_budget"}
            or type(execution_limits.get("inference_timeout_seconds")) is not int
            or not 1 <= execution_limits["inference_timeout_seconds"]
                <= MAX_RESIDENT_COGNITION_TIMEOUT_SECONDS
            or type(execution_limits.get("owner_prompt_char_budget")) is not int
            or execution_limits["owner_prompt_char_budget"]
                != SOURCE_TASK_OWNER_PROMPT_CHAR_BUDGET):
        raise ValueError("variable_mapping_source_execution_limits_invalid")
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if roster.get("schema_version") not in {
            "sentientos.variable_mapping_application_roster:v2",
            "sentientos.variable_mapping_application_roster:v3"}:
        raise ValueError("variable_mapping_source_roster_version_unsupported")
    if (plan.get("roster_seed") != roster.get("roster_seed")
            or plan.get("roster_digest") != roster.get("roster_digest")
            or plan.get("task_commitment_key_file_sha256")
                != key_file_sha256):
        raise ValueError("variable_mapping_source_plan_roster_binding_invalid")
    verify_variable_mapping_application_roster(
        key, roster_seed=plan["roster_seed"], roster=roster)
    protocol_version = (3 if roster.get("schema_version") ==
        "sentientos.variable_mapping_application_roster:v3" else 2)
    feedback_bound = plan.get("schema_version") == PLAN_SCHEMA_V5
    context_bound = plan.get("schema_version") in {PLAN_SCHEMA_V4,
        PLAN_SCHEMA_V5}
    if context_bound and protocol_version != 3:
        raise ValueError("variable_mapping_context_source_requires_v3_roster")
    expected_plan_schema = (PLAN_SCHEMA_V5 if feedback_bound else
        PLAN_SCHEMA_V4 if context_bound else
        PLAN_SCHEMA_V3 if protocol_version == 3 else PLAN_SCHEMA)
    if plan.get("schema_version") != expected_plan_schema:
        raise ValueError("variable_mapping_source_plan_roster_version_mismatch")
    rows = roster.get("pairs")
    if not isinstance(rows, list):
        raise ValueError("variable_mapping_roster_pairs_invalid")
    matches = [row for row in rows if isinstance(row, dict)
        and row.get("pair_id") == plan.get("pair_id")]
    index = plan.get("source_run_index")
    if (len(matches) != 1 or type(index) is not int
            or not 1 <= index <= len(matches[0].get("support_inputs_by_run", []))):
        raise ValueError("variable_mapping_source_plan_slot_invalid")
    row = matches[0]
    context_id = (_source_recurrence_context_id(key=key,
        roster_seed=plan["roster_seed"], pair_id=plan["pair_id"])
        if context_bound else None)
    tasks = variable_mapping_application_task_set(
        multiplier=row["multiplier"], offset=row["offset"],
        support_inputs_by_run=tuple(tuple(values)
            for values in row["support_inputs_by_run"]),
        probe_inputs=tuple(row["probe_inputs"]),
        commitment_nonces=tuple(row["task_commitment_nonces"]),
        protocol_version=protocol_version,
        family_contract_version=7 if context_bound else 5,
        recurrence_context_id=context_id,
        recurrence_context_status=("stable" if context_bound else None),
        source_evaluator_feedback=feedback_bound)
    task = tasks[index - 1]
    request_id = f"variable-mapping-source:{plan['pair_id']}:run-{index}"
    request = objective_request_payload(request_id=request_id, task=task)
    if (plan.get("task_family_id") != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or plan.get("task_commitment_nonce")
                != row["task_commitment_nonces"][index - 1]
            or plan.get("task") != task.specification()
            or plan.get("task_descriptor") != task.public_descriptor()
            or plan.get("request") != dict(request)):
        raise ValueError("variable_mapping_source_plan_task_binding_invalid")
    return plan, task


def verify_source_task_plan(*, plan_path: Path, roster_path: Path,
        key_path: Path) -> dict[str, Any]:
    """Return answer-free evidence that the private task plan replays."""
    plan, task = load_verified_source_task_plan(plan_path=plan_path,
        roster_path=roster_path, key_path=key_path)
    return {
        "plan_digest": plan["plan_digest"],
        "run_id": plan["run_id"],
        "experiment_seed": plan["experiment_seed"],
        "pair_id": plan["pair_id"],
        "source_run_index": plan["source_run_index"],
        "task_digest": task.public_descriptor()["task_digest"],
        "request_digest": plan["request"]["request_digest"],
        "model_configuration_digest": _digest(plan["model_configuration"]),
        "execution_limits_digest": _digest(plan["execution_limits"]),
        "task_reconstructed": True,
        "inference_performed": False,
        "authority": False,
    }


SOURCE_COHORT_PLAN_SCHEMA = "sentientos.variable_mapping_source_cohort_plan:v1"
SOURCE_COHORT_PLAN_REVISION_SCHEMA = "sentientos.variable_mapping_source_cohort_plan:v2"
SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA = "sentientos.variable_mapping_source_cohort_plan:v3"
SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA = "sentientos.variable_mapping_source_cohort_plan:v4"
SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA = (
    "sentientos.variable_mapping_source_cohort_plan:v5")
SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA = (
    "sentientos.variable_mapping_source_cohort_plan:v6")
SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA = (
    "sentientos.variable_mapping_source_cohort_plan:v7")
SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA = (
    "sentientos.variable_mapping_source_cohort_plan:v8")


def current_clean_source_revision() -> str:
    """Return the exact repository revision only for a clean source tree."""
    git = os.environ.get("SENTIENTOS_SOURCE_PROVENANCE_GIT", "").strip()
    if not git:
        git = "git"
        if (os.name != "nt"
                and REPOSITORY_ROOT.as_posix().startswith("/mnt/")):
            git = shutil.which("git.exe") or git
    try:
        revision = subprocess.run([git, "rev-parse", "--verify", "HEAD"],
            cwd=REPOSITORY_ROOT, capture_output=True, check=True,
            timeout=10).stdout.decode("ascii", errors="strict").strip()
        status = subprocess.run([git, "status", "--porcelain=v1", "-z",
            "--untracked-files=all"], cwd=REPOSITORY_ROOT,
            capture_output=True, check=True, timeout=10).stdout
    except (OSError, UnicodeError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as exc:
        raise ValueError("variable_mapping_source_revision_unavailable") from exc
    if (re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision,
            flags=re.ASCII) is None or status):
        raise ValueError("variable_mapping_source_tree_not_clean")
    return revision


def _require_private_directory(path: Path) -> Path:
    if path.is_symlink() or not path.is_dir():
        raise ValueError("variable_mapping_source_cohort_directory_invalid")
    resolved = path.resolve(strict=True)
    if (resolved == REPOSITORY_ROOT or REPOSITORY_ROOT in resolved.parents):
        raise ValueError("variable_mapping_source_cohort_inside_repository")
    if os.name == "nt":
        verify_explicit_directory(resolved, require_private_acl=True)
    elif resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("variable_mapping_source_cohort_directory_not_private")
    return resolved


def source_history_boundary_digest(history_root: Path) -> str:
    """Commit to the exact verified history records and writeback receipts."""
    resolved = _require_private_directory(history_root.expanduser())
    if (resolved.name != "history"
            or resolved.parent.name != "resident-cognition"
            or re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}",
                resolved.parent.parent.name, flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_history_root_invalid")
    store = DevelopmentalHistoryStore(resolved)
    records = tuple(sorted(store.records(), key=lambda item: item.record_id))
    receipts = tuple(sorted(store.receipts(), key=lambda item: item.receipt_id))
    records_by_id = {item.record_id: item for item in records}
    receipts_by_id = {item.receipt_id: item for item in receipts}
    receipt_record_ids = {item.record_id for item in receipts}
    if len(records_by_id) != len(records):
        raise ValueError("variable_mapping_source_history_record_duplicate")
    if (len(receipts_by_id) != len(receipts)
            or len(receipt_record_ids) != len(receipts)):
        raise ValueError("variable_mapping_source_history_receipt_duplicate")
    for receipt in receipts:
        record = records_by_id.get(receipt.record_id)
        if record is None or record.record_digest != receipt.record_digest:
            raise ValueError("variable_mapping_source_history_receipt_unbound")
    if set(records_by_id) - receipt_record_ids:
        raise ValueError("variable_mapping_source_history_receipt_missing")
    boundary = {
        "records": [{"record_id": item.record_id,
            "record_digest": item.record_digest} for item in records],
        "receipts": [{"receipt_id": item.receipt_id,
            "receipt_digest": item.receipt_digest,
            "record_id": item.record_id,
            "record_digest": item.record_digest} for item in receipts],
    }
    return "sha256:" + digest_payload(boundary)


def _prepare_preinference_exclusion(*, destination: Path,
        superseded_cohort_plan_path: Path, failed_cycle_root: Path,
        roster_path: Path, key_path: Path) -> dict[str, Any]:
    previous = load_verified_source_cohort_plan(
        cohort_plan_path=superseded_cohort_plan_path, target_plan_path=None,
        roster_path=roster_path, key_path=key_path)
    cycle_root = failed_cycle_root.resolve(strict=True)
    run_id = cycle_root.name
    if (re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}", run_id,
            flags=re.ASCII) is None
            or cycle_root == REPOSITORY_ROOT
            or REPOSITORY_ROOT in cycle_root.parents):
        raise ValueError("variable_mapping_source_exclusion_cycle_invalid")
    matches = [slot for slot in previous["source_slots"]
        if isinstance(slot, dict) and slot.get("run_id") == run_id]
    if len(matches) != 1:
        raise ValueError("variable_mapping_source_exclusion_plan_not_in_cohort")
    previous_slot = matches[0]
    previous_plan_path = (superseded_cohort_plan_path.resolve(strict=True).parent
        / previous_slot["plan_path"])
    previous_cohort_raw = _read_private_bytes(
        superseded_cohort_plan_path.resolve(strict=True), max_bytes=8_388_608)
    previous_plan, previous_task = load_verified_source_task_plan(
        plan_path=previous_plan_path, roster_path=roster_path, key_path=key_path)
    failure_path = cycle_root / "cycle-failure.json"
    failure_raw = _read_private_bytes(failure_path, max_bytes=1_048_576)
    try:
        failure = json.loads(failure_raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_source_exclusion_failure_report_invalid") from exc
    if not isinstance(failure, dict):
        raise ValueError("variable_mapping_source_exclusion_failure_report_invalid")
    inference_receipts = failure.get("inference_receipts")
    governed_records = failure.get("governed_developmental_records")
    receipt_root = cycle_root / "inference-custody" / "receipts"
    existing_receipts = ([path for path in receipt_root.iterdir()
        if path.is_file()] if receipt_root.is_dir() else [])
    if (failure.get("run_id") != run_id
            or failure.get("status") != "incomplete"
            or failure.get("stage") != "model_and_runtime_preflight"
            or failure.get("failure_code")
                != "synthetic_consequence_store_secure_platform_unavailable"
            or failure.get("causal_or_learning_claim_made") is not False
            or not isinstance(inference_receipts, list) or inference_receipts
            or not isinstance(governed_records, list) or governed_records
            or existing_receipts
            or previous_plan.get("plan_digest") != previous_slot.get("plan_digest")
            or previous_task.public_descriptor().get("task_digest")
                != previous_slot.get("task_digest")):
        raise ValueError("variable_mapping_source_exclusion_not_preinference")
    excluded_directory = destination / "excluded-attempts"
    excluded_directory.mkdir(mode=0o700)
    _require_private_directory(excluded_directory)
    failure_copy_name = run_id + "-cycle-failure.json"
    plan_copy_name = run_id + "-source-task-plan.json"
    cohort_copy_name = run_id + "-superseded-cohort-plan.json"
    _write_private_bytes(excluded_directory / failure_copy_name, failure_raw,
        max_bytes=1_048_576)
    _write_private_plan(excluded_directory / plan_copy_name, previous_plan)
    _write_private_bytes(excluded_directory / cohort_copy_name,
        previous_cohort_raw, max_bytes=8_388_608)
    failure_digest = hashlib.sha256(failure_raw).hexdigest()
    semantic = {
        "schema_version": "sentientos.variable_mapping_source_preinference_exclusion:v1",
        "superseded_cohort_plan_digest": previous["cohort_plan_digest"],
        "failed_plan_digest": previous_plan["plan_digest"],
        "failed_run_id": run_id,
        "pair_id": previous_plan["pair_id"],
        "source_run_index": previous_plan["source_run_index"],
        "failure_code": failure["failure_code"],
        "failure_stage": failure["stage"],
        "failure_report_path": "excluded-attempts/" + failure_copy_name,
        "failure_report_sha256": failure_digest,
        "superseded_cohort_plan_path": "excluded-attempts/" + cohort_copy_name,
        "superseded_cohort_plan_sha256": hashlib.sha256(
            previous_cohort_raw).hexdigest(),
        "failed_plan_path": "excluded-attempts/" + plan_copy_name,
        "inference_receipt_count": 0,
        "governed_record_count": 0,
        "inference_performed": False,
        "authority": False,
    }
    receipt = {**semantic,
        "exclusion_receipt_digest": _digest(semantic)}
    receipt_name = run_id + "-exclusion-receipt.json"
    _write_private_plan(excluded_directory / receipt_name, receipt)
    return {
        "receipt_path": "excluded-attempts/" + receipt_name,
        "receipt_digest": receipt["exclusion_receipt_digest"],
        "superseded_cohort_plan_digest": previous["cohort_plan_digest"],
        "pair_id": previous_plan["pair_id"],
        "source_run_index": previous_plan["source_run_index"],
        "failed_run_id": run_id,
    }


def prepare_source_cohort_plan(*, roster_path: Path, key_path: Path,
        roster_seed: int, output_directory: Path, model_name: str,
        model_manifest_path: Path, backend_seed: int,
        gpu_layers: int, source_history_root: Path,
        superseded_cohort_plan_path: Path | None = None,
        failed_cycle_root: Path | None = None,
        prior_cohort_plan_paths: tuple[Path, ...] = (),
        prior_cohort_audit_paths: tuple[Path, ...] = (),
        prior_cohort_roster_paths: tuple[Path, ...] = (),
        prior_cohort_key_paths: tuple[Path, ...] = (),
        assert_no_prior_cohort: bool = False,
        bind_recurrence_context: bool = False,
        source_evaluator_feedback: bool = False) -> dict[str, Any]:
    """Freeze slots with common model settings and exact source history."""
    destination = _require_private_directory(output_directory)
    if type(bind_recurrence_context) is not bool:
        raise ValueError("variable_mapping_source_context_profile_invalid")
    if (type(source_evaluator_feedback) is not bool
            or source_evaluator_feedback and not bind_recurrence_context):
        raise ValueError("variable_mapping_source_feedback_profile_invalid")
    if any(destination.iterdir()):
        raise ValueError("variable_mapping_source_cohort_output_not_empty")
    source_revision = current_clean_source_revision()
    history_digest = source_history_boundary_digest(source_history_root)
    if (superseded_cohort_plan_path is None) != (failed_cycle_root is None):
        raise ValueError("variable_mapping_source_cohort_revision_binding_incomplete")
    if (len(prior_cohort_plan_paths) != len(prior_cohort_audit_paths)
            or (prior_cohort_roster_paths and len(prior_cohort_roster_paths)
                != len(prior_cohort_plan_paths))
            or (prior_cohort_key_paths and len(prior_cohort_key_paths)
                != len(prior_cohort_plan_paths))):
        raise ValueError("variable_mapping_source_prior_cohort_evidence_incomplete")
    if (type(assert_no_prior_cohort) is not bool
            or (not prior_cohort_plan_paths and not assert_no_prior_cohort)
            or (prior_cohort_plan_paths and assert_no_prior_cohort)):
        raise ValueError("variable_mapping_source_prior_cohort_disposition_required")
    exclusion_reference = None
    prior_cohort_bindings: list[dict[str, str]] = []
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if roster.get("schema_version") not in {
            "sentientos.variable_mapping_application_roster:v2",
            "sentientos.variable_mapping_application_roster:v3"}:
        raise ValueError("variable_mapping_source_cohort_roster_version_unsupported")
    verify_variable_mapping_application_roster(
        key, roster_seed=roster_seed, roster=roster)
    if roster.get("roster_seed") != roster_seed:
        raise ValueError("variable_mapping_source_cohort_roster_seed_mismatch")
    rows = roster.get("pairs")
    if not isinstance(rows, list) or len(rows) != 18:
        raise ValueError("variable_mapping_source_cohort_roster_incomplete")
    source_run_count = len(rows[0].get("support_inputs_by_run", []))
    if (source_run_count < 2
            or any(len(row.get("support_inputs_by_run", [])) != source_run_count
                for row in rows)):
        raise ValueError("variable_mapping_source_cohort_run_count_invalid")
    if bind_recurrence_context and source_run_count != 3:
        raise ValueError(
            "variable_mapping_context_source_requires_v3_roster")
    if source_run_count == 3 and (
            not prior_cohort_plan_paths or assert_no_prior_cohort
            or superseded_cohort_plan_path is not None):
        raise ValueError(
            "variable_mapping_batched_source_requires_prior_cohort_evidence")
    if prior_cohort_plan_paths:
        manifest_path = model_manifest_path.expanduser().resolve(strict=True)
        manifest_digest, manifest_size = stream_sha256(manifest_path)
        target_model_configuration = {
            "model_name": model_name,
            "model_manifest_digest": "sha256:" + manifest_digest,
            "model_manifest_size": manifest_size,
            "backend_seed": backend_seed,
            "gpu_layers": gpu_layers,
            "active_configuration_digest": active_model_configuration_digest(
                model_name=model_name, manifest_path=manifest_path,
                manifest_digest=manifest_digest, gpu_layers=gpu_layers,
                backend_seed=backend_seed),
        }
        current_task_digests = {
            task.public_descriptor()["task_digest"]
            for row in rows
            for task in variable_mapping_application_task_set(
                multiplier=row["multiplier"], offset=row["offset"],
                support_inputs_by_run=tuple(tuple(values)
                    for values in row["support_inputs_by_run"]),
                probe_inputs=tuple(row["probe_inputs"]),
                commitment_nonces=tuple(row["task_commitment_nonces"]),
                protocol_version=(3 if source_run_count == 3 else 2),
                family_contract_version=(7 if bind_recurrence_context else 5),
                recurrence_context_id=(_source_recurrence_context_id(
                    key=key, roster_seed=roster_seed,
                    pair_id=row["pair_id"])
                    if bind_recurrence_context else None),
                recurrence_context_status=("stable"
                    if bind_recurrence_context else None),
                source_evaluator_feedback=source_evaluator_feedback)[:-1]
        }
        from work.negative_guidance_intervention import digest as audit_digest
        prior_rosters = (prior_cohort_roster_paths or
            (roster_path,) * len(prior_cohort_plan_paths))
        prior_keys = (prior_cohort_key_paths or
            (key_path,) * len(prior_cohort_plan_paths))
        for prior_path, audit_path, prior_roster_path, prior_key_path in zip(
                prior_cohort_plan_paths, prior_cohort_audit_paths,
                prior_rosters, prior_keys, strict=True):
            prior = load_verified_source_cohort_plan(
                cohort_plan_path=prior_path, target_plan_path=None,
                roster_path=prior_roster_path, key_path=prior_key_path)
            prior_audit = _read_private_plan(audit_path)
            audit_body = {key: value for key, value in prior_audit.items()
                if key != "audit_digest"}
            if (prior_audit.get("schema_version") not in {
                    "sentientos.variable_mapping_history_candidate_audit:v3",
                    "sentientos.variable_mapping_history_candidate_audit:v4",
                    "sentientos.variable_mapping_source_execution_audit:v1",
                    "sentientos.variable_mapping_source_execution_audit:v2"}
                    or prior_audit.get("audit_digest")
                        != audit_digest(audit_body)
                    or prior_audit.get("cohort_plan_digest")
                        != prior.get("cohort_plan_digest")
                    or prior_audit.get("roster_digest") != prior.get(
                        "roster_digest")
                    or prior_audit.get("source_task_count")
                        != prior_audit.get("scheduled_source_task_count",
                            prior_audit.get("source_task_count"))
                    or (prior_audit.get("schema_version") !=
                            "sentientos.variable_mapping_source_execution_audit:v2"
                        and (prior_audit.get("source_task_count")
                                != prior.get("source_slot_count")
                            or prior_audit.get("pair_count") != 18))
                    or (prior_audit.get("schema_version") ==
                            "sentientos.variable_mapping_source_execution_audit:v2"
                        and (not 1 <= prior_audit.get("pair_count", 0)
                                <= prior.get("pair_count", 0)
                            or prior_audit.get("source_task_count", 0)
                                > prior.get("source_slot_count", 0)))
                    or prior_audit.get("authority") is not False
                    or prior_audit.get("learning_established") is not False
                    or prior_audit.get(
                        "relation_values_probe_values_and_answers_retained")
                            is not False):
                raise ValueError(
                    "variable_mapping_source_prior_cohort_audit_invalid")
            if (prior_audit.get("schema_version") in {
                    "sentientos.variable_mapping_source_execution_audit:v1",
                    "sentientos.variable_mapping_source_execution_audit:v2"}):
                status_counts = prior_audit.get("slot_status_counts")
                if (prior_audit.get("answer_values_retained") is not False
                        or not isinstance(prior_audit.get("ledger_digest"), str)
                        or not prior_audit["ledger_digest"].startswith("sha256:")
                        or not isinstance(status_counts, Mapping)
                        or set(status_counts) != {
                            "completed", "terminal_failure", "unallocated"}
                        or any(type(value) is not int or value < 0
                            for value in status_counts.values())
                        or sum(status_counts.values())
                            != prior_audit.get("source_task_count")):
                    raise ValueError(
                        "variable_mapping_source_prior_execution_audit_invalid")
                if (prior_audit.get("schema_version") ==
                        "sentientos.variable_mapping_source_execution_audit:v2"):
                    scheduled = prior_audit.get(
                        "scheduled_source_task_digests")
                    completed = prior_audit.get(
                        "completed_source_task_digests")
                    if (not isinstance(scheduled, list)
                            or len(scheduled) != prior_audit.get(
                                "source_task_count")
                            or len(set(scheduled)) != len(scheduled)
                            or any(not isinstance(value, str)
                                or re.fullmatch(r"sha256:[0-9a-f]{64}", value,
                                    flags=re.ASCII) is None
                                for value in scheduled)
                            or not isinstance(completed, list)
                            or len(completed) != status_counts["completed"]
                            or any(value not in scheduled for value in completed)
                            or len(set(completed)) != len(completed)):
                        raise ValueError(
                            "variable_mapping_source_prior_execution_audit_invalid")
            if any(binding["cohort_plan_digest"]
                    == prior["cohort_plan_digest"]
                    for binding in prior_cohort_bindings):
                raise ValueError(
                    "variable_mapping_source_prior_cohort_evidence_duplicate")
            prior_cohort_bindings.append({
                "cohort_plan_digest": prior["cohort_plan_digest"],
                "audit_digest": prior_audit["audit_digest"],
            })
            prior_scheduled_task_digests = (
                prior_audit.get("scheduled_source_task_digests")
                if prior_audit.get("schema_version") ==
                    "sentientos.variable_mapping_source_execution_audit:v2"
                else [slot["task_digest"] for slot in prior["source_slots"]])
            if not isinstance(prior_scheduled_task_digests, list):
                raise ValueError(
                    "variable_mapping_source_prior_cohort_audit_invalid")
            if (prior.get("source_history_boundary_digest") == history_digest
                    and prior.get("model_configuration")
                        == target_model_configuration
                    and current_task_digests.intersection(
                        prior_scheduled_task_digests)):
                raise ValueError(
                    "variable_mapping_source_cohort_duplicate_task_replay")
    if superseded_cohort_plan_path is not None:
        exclusion_reference = _prepare_preinference_exclusion(
            destination=destination,
            superseded_cohort_plan_path=superseded_cohort_plan_path,
            failed_cycle_root=cast(Path, failed_cycle_root),
            roster_path=roster_path, key_path=key_path)
    slots_directory = destination / "source-task-plans"
    slots_directory.mkdir(mode=0o700)
    slots_directory = _require_private_directory(slots_directory)
    slot_rows: list[dict[str, Any]] = []
    seen_run_ids: set[str] = set()
    for row in rows:
        pair_id = row.get("pair_id") if isinstance(row, dict) else None
        if not isinstance(pair_id, str):
            raise ValueError("variable_mapping_source_cohort_pair_invalid")
        for source_run_index in range(1, source_run_count + 1):
            plan_path = slots_directory / f"{pair_id}-run-{source_run_index}.json"
            receipt = prepare_source_task_plan(
                roster_path=roster_path, key_path=key_path,
                roster_seed=roster_seed, pair_id=pair_id,
                source_run_index=source_run_index, output_path=plan_path,
                model_name=model_name,
                model_manifest_path=model_manifest_path,
                backend_seed=backend_seed, gpu_layers=gpu_layers,
                bind_recurrence_context=bind_recurrence_context,
                source_evaluator_feedback=source_evaluator_feedback)
            if receipt["run_id"] in seen_run_ids:
                raise ValueError("variable_mapping_source_cohort_run_id_duplicate")
            seen_run_ids.add(receipt["run_id"])
            slot_rows.append({
                "pair_id": pair_id,
                "source_run_index": source_run_index,
                "plan_path": "source-task-plans/" + plan_path.name,
                "plan_digest": receipt["plan_digest"],
                "run_id": receipt["run_id"],
                "experiment_seed": receipt["experiment_seed"],
                "task_digest": receipt["task_digest"],
                "request_digest": receipt["request_digest"],
            })
    first_plan, _first_task = load_verified_source_task_plan(
        plan_path=slots_directory / Path(slot_rows[0]["plan_path"]).name,
        roster_path=roster_path, key_path=key_path)
    model_configuration = first_plan["model_configuration"]
    execution_limits = first_plan["execution_limits"]
    if current_clean_source_revision() != source_revision:
        raise ValueError("variable_mapping_source_revision_changed_during_freeze")
    source_slot_count = len(slot_rows)
    semantic = {
        "schema_version": (SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA
            if source_evaluator_feedback else
            SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA
            if bind_recurrence_context else
            SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA
            if source_run_count == 3 else SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA),
        "roster_seed": roster_seed,
        "roster_digest": roster["roster_digest"],
        "task_commitment_key_file_sha256": key_file_sha256,
        "source_history_boundary_digest": history_digest,
        "source_repository_revision": source_revision,
        "prior_cohort_evidence": {
            "status": ("verified_prior_cohort_audits" if prior_cohort_bindings
                else "operator_asserted_no_prior_cohort"),
            "bindings": sorted(prior_cohort_bindings,
                key=lambda row: row["cohort_plan_digest"]),
        },
        "model_configuration": model_configuration,
        "execution_limits": execution_limits,
        "pair_count": 18,
        "source_slot_count": source_slot_count,
        "source_slots": slot_rows,
        "inference_performed": False,
        "authority": False,
        **({"supersedes_cohort_plan_digest": exclusion_reference[
                "superseded_cohort_plan_digest"],
            "preinference_exclusion_receipt": exclusion_reference}
            if exclusion_reference is not None else {}),
    }
    cohort_plan = {**semantic, "cohort_plan_digest": _digest(semantic)}
    _write_private_plan(destination / "source-cohort-plan.json", cohort_plan)
    return {
        "schema_version": ("sentientos.variable_mapping_source_cohort_receipt:v4"
            if source_evaluator_feedback else
            "sentientos.variable_mapping_source_cohort_receipt:v3"
            if bind_recurrence_context else
            "sentientos.variable_mapping_source_cohort_receipt:v2"
            if source_run_count == 3 else
            "sentientos.variable_mapping_source_cohort_receipt:v1"),
        "cohort_plan_digest": cohort_plan["cohort_plan_digest"],
        "prior_cohort_evidence": cohort_plan["prior_cohort_evidence"],
        "supersedes_cohort_plan_digest": cohort_plan.get(
            "supersedes_cohort_plan_digest"),
        "preinference_exclusion_receipt": cohort_plan.get(
            "preinference_exclusion_receipt"),
        "roster_digest": cohort_plan["roster_digest"],
        "pair_count": 18,
        "source_slot_count": source_slot_count,
        "model_configuration_digest": _digest(model_configuration),
        "execution_limits_digest": _digest(execution_limits),
        "inference_performed": False,
        "authority": False,
    }


def _verify_preinference_exclusion(*, cohort: dict[str, Any],
        cohort_plan_path: Path, roster_path: Path, key_path: Path) -> None:
    reference = cohort.get("preinference_exclusion_receipt")
    if not isinstance(reference, dict) or set(reference) != {
            "receipt_path", "receipt_digest", "superseded_cohort_plan_digest",
            "pair_id", "source_run_index", "failed_run_id"}:
        raise ValueError("variable_mapping_source_exclusion_receipt_invalid")
    base = cohort_plan_path.parent.resolve(strict=True)
    receipt_path = (base / reference["receipt_path"]).resolve(strict=True)
    receipt_path.relative_to(base)
    receipt = _read_private_plan(receipt_path)
    semantic = {key: value for key, value in receipt.items()
        if key != "exclusion_receipt_digest"}
    if (receipt.get("schema_version") !=
            "sentientos.variable_mapping_source_preinference_exclusion:v1"
            or receipt.get("exclusion_receipt_digest") != _digest(semantic)
            or reference.get("receipt_digest")
                != receipt.get("exclusion_receipt_digest")
            or reference.get("superseded_cohort_plan_digest")
                != receipt.get("superseded_cohort_plan_digest")
            or cohort.get("supersedes_cohort_plan_digest")
                != receipt.get("superseded_cohort_plan_digest")
            or receipt.get("inference_performed") is not False
            or receipt.get("authority") is not False
            or receipt.get("inference_receipt_count") != 0
            or receipt.get("governed_record_count") != 0):
        raise ValueError("variable_mapping_source_exclusion_receipt_binding_invalid")
    failure_path = (base / receipt["failure_report_path"]).resolve(strict=True)
    plan_path = (base / receipt["failed_plan_path"]).resolve(strict=True)
    old_cohort_path = (base / receipt[
        "superseded_cohort_plan_path"]).resolve(strict=True)
    for path in (failure_path, plan_path, old_cohort_path):
        path.relative_to(base)
    failure_raw = _read_private_bytes(failure_path, max_bytes=1_048_576)
    old_cohort_raw = _read_private_bytes(old_cohort_path, max_bytes=8_388_608)
    if (hashlib.sha256(failure_raw).hexdigest()
            != receipt.get("failure_report_sha256")
            or hashlib.sha256(old_cohort_raw).hexdigest()
                != receipt.get("superseded_cohort_plan_sha256")):
        raise ValueError("variable_mapping_source_exclusion_evidence_digest_invalid")
    try:
        failure = json.loads(failure_raw.decode("utf-8"))
        old_cohort = json.loads(old_cohort_raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("variable_mapping_source_exclusion_evidence_invalid") from exc
    old_semantic = {key: value for key, value in old_cohort.items()
        if key != "cohort_plan_digest"} if isinstance(old_cohort, dict) else {}
    if (not isinstance(failure, dict) or not isinstance(old_cohort, dict)
            or old_cohort.get("cohort_plan_digest")
                != receipt.get("superseded_cohort_plan_digest")
            or old_cohort.get("cohort_plan_digest") != _digest(old_semantic)
            or failure.get("run_id") != receipt.get("failed_run_id")
            or failure.get("status") != "incomplete"
            or failure.get("stage") != "model_and_runtime_preflight"
            or failure.get("failure_code")
                != "synthetic_consequence_store_secure_platform_unavailable"
            or failure.get("inference_receipts") != []
            or failure.get("governed_developmental_records") != []
            or failure.get("causal_or_learning_claim_made") is not False):
        raise ValueError("variable_mapping_source_exclusion_evidence_invalid")
    old_slot = [row for row in old_cohort.get("source_slots", [])
        if isinstance(row, dict) and row.get("run_id") == receipt.get("failed_run_id")]
    failed_plan, _ = load_verified_source_task_plan(plan_path=plan_path,
        roster_path=roster_path, key_path=key_path)
    if (len(old_slot) != 1
            or failed_plan.get("plan_digest") != receipt.get("failed_plan_digest")
            or failed_plan.get("plan_digest") != old_slot[0].get("plan_digest")
            or failed_plan.get("pair_id") != reference.get("pair_id")
            or failed_plan.get("source_run_index")
                != reference.get("source_run_index")
            or reference.get("failed_run_id") != receipt.get("failed_run_id")):
        raise ValueError("variable_mapping_source_exclusion_failed_plan_invalid")
    replacement = [row for row in cohort.get("source_slots", [])
        if isinstance(row, dict)
        and row.get("pair_id") == reference.get("pair_id")
        and row.get("source_run_index") == reference.get("source_run_index")]
    if (len(replacement) != 1
            or replacement[0].get("run_id") == reference.get("failed_run_id")):
        raise ValueError("variable_mapping_source_exclusion_replacement_invalid")


def load_verified_source_cohort_plan(*, cohort_plan_path: Path,
        target_plan_path: Path | None, roster_path: Path, key_path: Path
        ) -> dict[str, Any]:
    """Replay every private slot and prove the selected plan belongs to it."""
    if cohort_plan_path.is_symlink():
        raise ValueError("variable_mapping_source_cohort_plan_path_invalid")
    cohort_plan_path = cohort_plan_path.resolve(strict=True)
    cohort = _read_private_plan(cohort_plan_path)
    expected_fields = {
        "schema_version", "roster_seed", "roster_digest",
        "task_commitment_key_file_sha256", "model_configuration",
        "execution_limits", "pair_count", "source_slot_count",
        "source_slots", "inference_performed", "authority",
        "cohort_plan_digest",
    }
    semantic = {key: value for key, value in cohort.items()
        if key != "cohort_plan_digest"}
    schema = cohort.get("schema_version")
    if schema == SOURCE_COHORT_PLAN_REVISION_SCHEMA or (
            schema in {SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}
            and "preinference_exclusion_receipt" in cohort):
        expected_fields |= {"supersedes_cohort_plan_digest",
            "preinference_exclusion_receipt"}
    if schema == SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA:
        expected_fields.add("source_history_boundary_digest")
    if schema in {SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
            SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}:
        expected_fields |= {"source_history_boundary_digest",
            "source_repository_revision"}
    if schema in {SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
            SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}:
        expected_fields.add("prior_cohort_evidence")
    if (set(cohort) != expected_fields
            or schema not in {SOURCE_COHORT_PLAN_SCHEMA,
                SOURCE_COHORT_PLAN_REVISION_SCHEMA,
                SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
                SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}
            or cohort.get("cohort_plan_digest") != _digest(semantic)
            or cohort.get("inference_performed") is not False
            or cohort.get("authority") is not False
            or cohort.get("pair_count") != 18
            or type(cohort.get("source_slot_count")) is not int
            or cohort["source_slot_count"] < 36):
        raise ValueError("variable_mapping_source_cohort_plan_invalid")
    if schema == SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA and (
            not isinstance(cohort.get("source_history_boundary_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                cohort["source_history_boundary_digest"],
                flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_history_binding_invalid")
    if schema in {SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
            SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA} and (
            not isinstance(cohort.get("source_history_boundary_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                cohort["source_history_boundary_digest"],
                flags=re.ASCII) is None
            or not isinstance(cohort.get("source_repository_revision"), str)
            or re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}",
                cohort["source_repository_revision"],
                flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_revision_binding_invalid")
    if schema in {SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
            SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}:
        prior_evidence = cohort.get("prior_cohort_evidence")
        if (not isinstance(prior_evidence, dict)
                or set(prior_evidence) != {"status", "bindings"}
                or not isinstance(prior_evidence.get("bindings"), list)):
            raise ValueError("variable_mapping_source_prior_cohort_evidence_invalid")
        bindings = prior_evidence["bindings"]
        if prior_evidence.get("status") == "operator_asserted_no_prior_cohort":
            if bindings:
                raise ValueError("variable_mapping_source_prior_cohort_evidence_invalid")
        elif prior_evidence.get("status") == "verified_prior_cohort_audits":
            prior_plan_digests = [row.get("cohort_plan_digest")
                for row in bindings if isinstance(row, dict)]
            if (len(prior_plan_digests) != len(bindings) or not bindings
                    or any(set(row) != {"cohort_plan_digest", "audit_digest"}
                        or not isinstance(row.get("cohort_plan_digest"), str)
                        or re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",
                            row["cohort_plan_digest"], flags=re.ASCII) is None
                        or not isinstance(row.get("audit_digest"), str)
                        or re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",
                            row["audit_digest"], flags=re.ASCII) is None
                        for row in bindings)
                    or len(set(prior_plan_digests)) != len(prior_plan_digests)
                    or prior_plan_digests != sorted(prior_plan_digests)):
                raise ValueError("variable_mapping_source_prior_cohort_evidence_invalid")
        else:
            raise ValueError("variable_mapping_source_prior_cohort_evidence_invalid")
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if schema in {SOURCE_COHORT_PLAN_BATCHED_SUPPORT_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}:
        expected_roster_schema = (
            "sentientos.variable_mapping_application_roster:v3")
    elif schema == SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA:
        expected_roster_schema = (
            "sentientos.variable_mapping_application_roster:v2")
    else:
        expected_roster_schema = roster.get("schema_version")
    if roster.get("schema_version") != expected_roster_schema:
        raise ValueError("variable_mapping_source_cohort_roster_version_mismatch")
    verify_variable_mapping_application_roster(
        key, roster_seed=cohort["roster_seed"], roster=roster)
    if (cohort.get("roster_seed") != roster.get("roster_seed")
            or cohort.get("roster_digest") != roster.get("roster_digest")
            or cohort.get("task_commitment_key_file_sha256") != key_file_sha256):
        raise ValueError("variable_mapping_source_cohort_roster_binding_invalid")
    if (schema == SOURCE_COHORT_PLAN_REVISION_SCHEMA
            or (schema in {SOURCE_COHORT_PLAN_HISTORY_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_SOURCE_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_PRIOR_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
                SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}
                and "preinference_exclusion_receipt" in cohort)):
        _verify_preinference_exclusion(cohort=cohort,
            cohort_plan_path=cohort_plan_path, roster_path=roster_path,
            key_path=key_path)
    slots = cohort.get("source_slots")
    source_run_count = len(roster["pairs"][0]["support_inputs_by_run"])
    expected_source_slot_count = len(roster["pairs"]) * source_run_count
    if (not isinstance(slots, list)
            or len(slots) != expected_source_slot_count
            or cohort.get("source_slot_count") != expected_source_slot_count):
        raise ValueError("variable_mapping_source_cohort_slots_invalid")
    expected_pairs = {row["pair_id"] for row in roster["pairs"]}
    by_pair: dict[str, set[int]] = {}
    run_ids: set[str] = set()
    plan_digests: set[str] = set()
    context_ids_by_pair: dict[str, set[str]] = {}
    selected_plan = (target_plan_path.resolve(strict=True)
        if target_plan_path is not None else None)
    selected_found = False
    base = cohort_plan_path.parent.resolve(strict=True)
    for slot in slots:
        if not isinstance(slot, dict) or set(slot) != {
                "pair_id", "source_run_index", "plan_path", "plan_digest",
                "run_id", "experiment_seed", "task_digest", "request_digest"}:
            raise ValueError("variable_mapping_source_cohort_slot_invalid")
        pair_id = slot["pair_id"]
        index = slot["source_run_index"]
        relative = Path(slot["plan_path"])
        if (pair_id not in expected_pairs or type(index) is not int
                or not 1 <= index <= source_run_count or relative.is_absolute()
                or len(relative.parts) != 2
                or relative.parts[0] != "source-task-plans"
                or relative.name != f"{pair_id}-run-{index}.json"):
            raise ValueError("variable_mapping_source_cohort_slot_path_invalid")
        candidate_path = base / relative
        if candidate_path.is_symlink():
            raise ValueError("variable_mapping_source_cohort_slot_path_invalid")
        plan_path = candidate_path.resolve(strict=True)
        try:
            plan_path.relative_to(base)
        except ValueError as exc:
            raise ValueError("variable_mapping_source_cohort_slot_path_invalid") from exc
        plan, task = load_verified_source_task_plan(plan_path=plan_path,
            roster_path=roster_path, key_path=key_path)
        context_schema = schema in {SOURCE_COHORT_PLAN_CONTEXT_BOUND_SCHEMA,
            SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA}
        if (context_schema != (plan.get("schema_version") in {
                    PLAN_SCHEMA_V4, PLAN_SCHEMA_V5})
                or (schema == SOURCE_COHORT_PLAN_FEEDBACK_SCHEMA)
                    != (plan.get("schema_version") == PLAN_SCHEMA_V5)):
            raise ValueError("variable_mapping_source_context_plan_binding_invalid")
        descriptor = task.public_descriptor()
        if context_schema:
            context_id = descriptor.get("recurrence_context_id")
            if (task.family_contract_version != 7
                    or descriptor.get("recurrence_context_status") != "stable"
                    or not isinstance(context_id, str)):
                raise ValueError("variable_mapping_source_context_descriptor_invalid")
            context_ids_by_pair.setdefault(pair_id, set()).add(context_id)
        if (slot.get("plan_digest") != plan.get("plan_digest")
                or slot.get("run_id") != plan.get("run_id")
                or slot.get("experiment_seed") != plan.get("experiment_seed")
                or slot.get("pair_id") != plan.get("pair_id")
                or slot.get("source_run_index") != plan.get("source_run_index")
                or slot.get("task_digest") != task.public_descriptor().get("task_digest")
                or slot.get("request_digest") != plan.get("request", {}).get(
                    "request_digest")
                or plan.get("model_configuration") != cohort.get(
                    "model_configuration")
                or plan.get("execution_limits") != cohort.get("execution_limits")):
            raise ValueError("variable_mapping_source_cohort_slot_binding_invalid")
        if (plan["run_id"] in run_ids or plan["plan_digest"] in plan_digests):
            raise ValueError("variable_mapping_source_cohort_slot_duplicate")
        run_ids.add(plan["run_id"])
        plan_digests.add(plan["plan_digest"])
        by_pair.setdefault(pair_id, set()).add(index)
        if selected_plan is not None and plan_path == selected_plan:
            selected_found = True
    if (set(by_pair) != expected_pairs
            or any(indices != set(range(1, source_run_count + 1))
                for indices in by_pair.values())
            or (context_schema
                and (any(len(values) != 1 for values in context_ids_by_pair.values())
                    or len({next(iter(values)) for values in
                        context_ids_by_pair.values() if values}) != len(expected_pairs)))
            or (selected_plan is not None and not selected_found)):
        raise ValueError("variable_mapping_source_cohort_coverage_invalid")
    return cohort


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true",
        help="write one private source-task plan without inference")
    mode.add_argument("--verify-plan", type=Path,
        help="reconstruct and verify an existing private plan without inference")
    mode.add_argument("--prepare-cohort", action="store_true",
        help="freeze every private source-task slot without inference")
    mode.add_argument("--verify-cohort", type=Path,
        help="replay every source-task slot from a private cohort plan")
    parser.add_argument("--roster", type=Path, required=True,
        help="private evaluator roster outside the repository")
    parser.add_argument("--task-commitment-key", type=Path, required=True,
        help="private 64-hex roster key outside the repository")
    parser.add_argument("--roster-seed", type=int)
    parser.add_argument("--pair-id")
    parser.add_argument("--source-run-index", type=int, choices=(1, 2, 3))
    parser.add_argument("--output", type=Path,
        help="new private plan path outside the repository")
    parser.add_argument("--output-directory", type=Path,
        help="existing empty private directory for the complete source cohort")
    parser.add_argument("--source-history-root", type=Path,
        help="exact private history checkpoint shared by every source slot")
    parser.add_argument("--superseded-cohort-plan", type=Path,
        help="prior private cohort plan whose slot had a verified pre-inference failure")
    parser.add_argument("--failed-cycle-root", type=Path,
        help="private cycle root containing the pre-inference failure artifact")
    parser.add_argument("--prior-cohort-plan", type=Path, action="append",
        default=[], help="verified prior cohort plan; reject duplicate tasks "
            "for the same model and history boundary")
    parser.add_argument("--prior-cohort-audit", type=Path, action="append",
        default=[], help="answer-free completed-source audit paired by order "
            "with --prior-cohort-plan")
    parser.add_argument("--prior-cohort-roster", type=Path, action="append",
        default=[], help="private roster paired by order with a prior cohort "
            "when it differs from the current roster")
    parser.add_argument("--prior-cohort-key", type=Path, action="append",
        default=[], help="private key paired by order with a prior cohort "
            "when it differs from the current key")
    parser.add_argument("--assert-no-prior-cohort", action="store_true",
        help="explicitly record that no prior source cohort exists")
    parser.add_argument("--model-name")
    parser.add_argument("--model-manifest", type=Path)
    parser.add_argument("--backend-seed", type=int)
    parser.add_argument("--gpu-layers", type=int)
    parser.add_argument("--bind-recurrence-context", action="store_true",
        help="opt in to v7 tasks with a private-roster-derived stable context")
    parser.add_argument("--source-evaluator-feedback", action="store_true",
        help="opt in to v8 source tasks that retain score-bound evaluator labels")
    args = parser.parse_args()
    try:
        if args.assert_no_prior_cohort and not args.prepare_cohort:
            parser.error("--assert-no-prior-cohort requires --prepare-cohort")
        if (args.source_evaluator_feedback and not args.bind_recurrence_context):
            parser.error("--source-evaluator-feedback requires "
                "--bind-recurrence-context")
        if args.verify_plan is not None:
            report = verify_source_task_plan(plan_path=args.verify_plan,
                roster_path=args.roster, key_path=args.task_commitment_key)
        elif args.verify_cohort is not None:
            cohort = load_verified_source_cohort_plan(
                cohort_plan_path=args.verify_cohort, target_plan_path=None,
                roster_path=args.roster, key_path=args.task_commitment_key)
            report = {
                "cohort_plan_digest": cohort["cohort_plan_digest"],
                "roster_digest": cohort["roster_digest"],
                "pair_count": cohort["pair_count"],
                "source_slot_count": cohort["source_slot_count"],
                "cohort_reconstructed": True,
                "prior_cohort_evidence": cohort.get("prior_cohort_evidence"),
                "inference_performed": False,
                "authority": False,
            }
        elif args.prepare_cohort:
            if (args.roster_seed is None or args.output_directory is None
                    or args.source_history_root is None
                    or args.model_name is None or args.model_manifest is None
                    or args.backend_seed is None or args.gpu_layers is None):
                parser.error("--prepare-cohort requires --roster-seed, "
                    "--output-directory, --source-history-root, and pinned "
                    "model settings")
            if ((args.superseded_cohort_plan is None)
                    != (args.failed_cycle_root is None)):
                parser.error("--superseded-cohort-plan and --failed-cycle-root "
                    "must be supplied together")
            if len(args.prior_cohort_plan) != len(args.prior_cohort_audit):
                parser.error("each --prior-cohort-plan requires a paired "
                    "--prior-cohort-audit")
            if ((args.prior_cohort_roster
                    and len(args.prior_cohort_roster)
                        != len(args.prior_cohort_plan))
                    or (args.prior_cohort_key
                        and len(args.prior_cohort_key)
                            != len(args.prior_cohort_plan))):
                parser.error("prior cohort rosters/keys must be paired by "
                    "order with every prior cohort plan")
            if (not args.prior_cohort_plan
                    and not args.assert_no_prior_cohort):
                parser.error("supply verified prior-cohort plan/audit pairs, "
                    "or explicitly pass --assert-no-prior-cohort")
            if args.prior_cohort_plan and args.assert_no_prior_cohort:
                parser.error("--assert-no-prior-cohort cannot be combined "
                    "with prior-cohort evidence")
            report = prepare_source_cohort_plan(
                roster_path=args.roster, key_path=args.task_commitment_key,
                roster_seed=args.roster_seed,
                output_directory=args.output_directory,
                model_name=args.model_name,
                model_manifest_path=args.model_manifest,
                backend_seed=args.backend_seed, gpu_layers=args.gpu_layers,
                source_history_root=args.source_history_root,
                superseded_cohort_plan_path=args.superseded_cohort_plan,
                failed_cycle_root=args.failed_cycle_root,
                prior_cohort_plan_paths=tuple(args.prior_cohort_plan),
                prior_cohort_audit_paths=tuple(args.prior_cohort_audit),
                prior_cohort_roster_paths=tuple(args.prior_cohort_roster),
                prior_cohort_key_paths=tuple(args.prior_cohort_key),
                assert_no_prior_cohort=args.assert_no_prior_cohort,
                bind_recurrence_context=args.bind_recurrence_context,
                source_evaluator_feedback=args.source_evaluator_feedback)
        else:
            if (args.roster_seed is None or args.pair_id is None
                    or args.source_run_index is None or args.output is None
                    or args.model_name is None or args.model_manifest is None
                    or args.backend_seed is None or args.gpu_layers is None):
                parser.error("--prepare requires --roster-seed, --pair-id, "
                    "--source-run-index, --output, and pinned model settings")
            report = prepare_source_task_plan(roster_path=args.roster,
                key_path=args.task_commitment_key, roster_seed=args.roster_seed,
                pair_id=args.pair_id, source_run_index=args.source_run_index,
                output_path=args.output, model_name=args.model_name,
                model_manifest_path=args.model_manifest,
                backend_seed=args.backend_seed, gpu_layers=args.gpu_layers,
                bind_recurrence_context=args.bind_recurrence_context,
                source_evaluator_feedback=args.source_evaluator_feedback)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
