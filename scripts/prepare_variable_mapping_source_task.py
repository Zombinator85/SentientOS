#!/usr/bin/env python3
"""Prepare one private variable-mapping source-task slot without inference."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
    _digest,
    variable_mapping_application_task_set,
    verify_variable_mapping_application_roster,
)
from sentientos.resident_developmental_cognition import objective_request_payload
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
PLAN_SCHEMA = "sentientos.variable_mapping_source_task_execution_plan:v1"


def _write_private_plan(path: Path, value: dict[str, Any]) -> None:
    resolved_parent = path.parent.resolve(strict=True)
    resolved_path = resolved_parent / path.name
    if (resolved_parent == REPOSITORY_ROOT
            or REPOSITORY_ROOT in resolved_parent.parents
            or path.is_symlink()
            or resolved_path.exists()):
        raise ValueError("variable_mapping_source_plan_path_invalid")
    if os.name == "nt":
        verify_explicit_directory(resolved_parent, require_private_acl=True)
    elif resolved_parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("variable_mapping_source_plan_directory_not_private")
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode("utf-8")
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
        read_explicit_file(resolved_path, max_bytes=1_048_576,
            require_private_acl=True)
    elif resolved_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        resolved_path.unlink(missing_ok=True)
        raise ValueError("variable_mapping_source_plan_file_not_private")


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
    if (not isinstance(value, dict)
            or json.dumps(value, sort_keys=True, indent=2).encode("utf-8")
                + b"\n" != raw):
        raise ValueError("variable_mapping_source_plan_noncanonical")
    return value


def prepare_source_task_plan(*, roster_path: Path, key_path: Path,
        roster_seed: int, pair_id: str, source_run_index: int,
        output_path: Path) -> dict[str, Any]:
    """Reconstruct and seal one source task into an exclusive private file."""
    if (type(roster_seed) is not int or not 0 < roster_seed <= 2**32 - 1
            or type(source_run_index) is not int
            or source_run_index not in {1, 2}
            or not isinstance(pair_id, str)
            or re.fullmatch(r"variable-mapping-[0-9]{2}", pair_id,
                flags=re.ASCII) is None):
        raise ValueError("variable_mapping_source_task_selection_invalid")
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    verify_variable_mapping_application_roster(key, roster_seed=roster_seed,
        roster=roster)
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
    if (not isinstance(support_inputs, list) or len(support_inputs) != 2
            or not isinstance(nonces, list) or len(nonces) != 3):
        raise ValueError("variable_mapping_source_pair_invalid")
    tasks = variable_mapping_application_task_set(
        multiplier=row["multiplier"], offset=row["offset"],
        support_inputs_by_run=(tuple(support_inputs[0]),
            tuple(support_inputs[1])),
        probe_inputs=tuple(row["probe_inputs"]),
        commitment_nonces=tuple(nonces))
    task = tasks[source_run_index - 1]
    request_id = f"variable-mapping-source:{pair_id}:run-{source_run_index}"
    request = objective_request_payload(request_id=request_id, task=task)
    run_id = "rootless-cognition-cycle-" + secrets.token_hex(10)
    experiment_seed = secrets.randbelow(2**32 - 1) + 1
    semantic = {
        "schema_version": PLAN_SCHEMA,
        "run_id": run_id,
        "experiment_seed": experiment_seed,
        "roster_digest": roster["roster_digest"],
        "roster_seed": roster_seed,
        "task_commitment_key_file_sha256": key_file_sha256,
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
        "schema_version": "sentientos.variable_mapping_source_task_plan_receipt:v1",
        "plan_digest": plan["plan_digest"],
        "task_digest": task.public_descriptor()["task_digest"],
        "request_digest": request["request_digest"],
        "pair_id": pair_id,
        "source_run_index": source_run_index,
        "run_id": run_id,
        "inference_performed": False,
        "authority": False,
    }


def load_verified_source_task_plan(*, plan_path: Path, roster_path: Path,
        key_path: Path) -> tuple[dict[str, Any], ObjectivePredictionTask]:
    """Rebuild one private plan from the roster and reject altered bindings."""
    plan = _read_private_plan(plan_path)
    expected_fields = {
        "schema_version", "run_id", "experiment_seed", "roster_digest",
        "roster_seed", "task_commitment_key_file_sha256", "pair_id",
        "source_run_index", "task_family_id", "task_commitment_nonce",
        "task", "task_descriptor", "request", "inference_performed",
        "authority", "plan_digest",
    }
    if set(plan) != expected_fields:
        raise ValueError("variable_mapping_source_plan_fields_invalid")
    semantic = {key: value for key, value in plan.items()
        if key != "plan_digest"}
    if (plan.get("schema_version") != PLAN_SCHEMA
            or plan.get("plan_digest") != _digest(semantic)
            or plan.get("inference_performed") is not False
            or plan.get("authority") is not False
            or not isinstance(plan.get("run_id"), str)
            or re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}",
                plan["run_id"], flags=re.ASCII) is None
            or type(plan.get("experiment_seed")) is not int
            or not 0 < plan["experiment_seed"] <= 2**32 - 1):
        raise ValueError("variable_mapping_source_plan_binding_invalid")
    key, key_file_sha256 = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if (plan.get("roster_seed") != roster.get("roster_seed")
            or plan.get("roster_digest") != roster.get("roster_digest")
            or plan.get("task_commitment_key_file_sha256")
                != key_file_sha256):
        raise ValueError("variable_mapping_source_plan_roster_binding_invalid")
    verify_variable_mapping_application_roster(key,
        roster_seed=plan["roster_seed"], roster=roster)
    rows = roster.get("pairs")
    if not isinstance(rows, list):
        raise ValueError("variable_mapping_roster_pairs_invalid")
    matches = [row for row in rows if isinstance(row, dict)
        and row.get("pair_id") == plan.get("pair_id")]
    index = plan.get("source_run_index")
    if len(matches) != 1 or type(index) is not int or index not in {1, 2}:
        raise ValueError("variable_mapping_source_plan_slot_invalid")
    row = matches[0]
    tasks = variable_mapping_application_task_set(
        multiplier=row["multiplier"], offset=row["offset"],
        support_inputs_by_run=tuple(tuple(values)
            for values in row["support_inputs_by_run"]),
        probe_inputs=tuple(row["probe_inputs"]),
        commitment_nonces=tuple(row["task_commitment_nonces"]))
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
        "source_run_index": index,
        "task_digest": task.public_descriptor()["task_digest"],
        "request_digest": request["request_digest"],
        "task_reconstructed": True,
        "inference_performed": False,
        "authority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true",
        help="write one private source-task plan without inference")
    mode.add_argument("--verify-plan", type=Path,
        help="reconstruct and verify an existing private plan without inference")
    parser.add_argument("--roster", type=Path, required=True,
        help="private evaluator roster outside the repository")
    parser.add_argument("--task-commitment-key", type=Path, required=True,
        help="private 64-hex roster key outside the repository")
    parser.add_argument("--roster-seed", type=int)
    parser.add_argument("--pair-id")
    parser.add_argument("--source-run-index", type=int, choices=(1, 2))
    parser.add_argument("--output", type=Path,
        help="new private plan path outside the repository")
    args = parser.parse_args()
    try:
        if args.verify_plan is not None:
            report = verify_source_task_plan(plan_path=args.verify_plan,
                roster_path=args.roster, key_path=args.task_commitment_key)
        else:
            if (args.roster_seed is None or args.pair_id is None
                    or args.source_run_index is None or args.output is None):
                parser.error("--prepare requires --roster-seed, --pair-id, "
                    "--source-run-index, and --output")
            report = prepare_source_task_plan(roster_path=args.roster,
                key_path=args.task_commitment_key, roster_seed=args.roster_seed,
                pair_id=args.pair_id, source_run_index=args.source_run_index,
                output_path=args.output)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
