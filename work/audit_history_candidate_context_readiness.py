"""Reverify whether a private history rule bank has usable context bindings.

This answer-free audit reloads every listed source record and score through
HistorySupportEvidenceOwner, reinduces each bounded candidate, and compares
the result with the bank's candidate digest. It emits aggregate context
readiness only; no source identities, context IDs, rule parameters, support
examples, answers, or scoring keys are emitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


INVENTORY_SCHEMA = "sentientos.owner_verified_history_rule_bank_inventory:v1"
OUTPUT_SCHEMA = "sentientos.history_candidate_context_readiness_audit:v1"
MAX_INPUT_BYTES = 4_000_000
MAX_SOURCES = 64


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_context_audit_directory_invalid")
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("history_context_audit_directory_invalid") from exc
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_context_audit_directory_not_private")
    return resolved


def _private_file(path: Path, workspace: Path) -> tuple[Path, bytes]:
    if path.is_symlink():
        raise ValueError("history_context_audit_file_invalid")
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("history_context_audit_file_invalid") from exc
    if workspace not in resolved.parents:
        raise ValueError("history_context_audit_file_outside_workspace")
    metadata = resolved.stat()
    if (not resolved.is_file()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or metadata.st_size > MAX_INPUT_BYTES):
        raise ValueError("history_context_audit_file_not_private_or_oversized")
    return resolved, resolved.read_bytes()


def _read_inventory(path: Path, workspace: Path) -> tuple[dict[str, Any], bytes]:
    resolved, raw = _private_file(path, workspace)
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("history_context_audit_inventory_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("history_context_audit_inventory_invalid")
    if (value.get("schema_version") != INVENTORY_SCHEMA
            or value.get("status") != "source_candidates_reverified_no_inference"
            or value.get("answer_keys_read") is not False
            or value.get("model_inference_performed") is not False
            or value.get("candidate_authority") is not False
            or value.get("execution_authority") is not False
            or value.get("resident_integration") is not False):
        raise ValueError("history_context_audit_inventory_posture_invalid")
    inventory_digest = value.get("inventory_digest")
    body = {key: item for key, item in value.items()
        if key != "inventory_digest"}
    if (not isinstance(inventory_digest, str)
            or inventory_digest != digest(body)):
        raise ValueError("history_context_audit_inventory_digest_invalid")
    sources = value.get("source_candidates")
    if (not isinstance(sources, list) or not sources
            or len(sources) > MAX_SOURCES):
        raise ValueError("history_context_audit_source_roster_invalid")
    return value, raw


def _history_root(cycle_index: Path, relative: Any) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("history_context_audit_store_binding_invalid")
    pure = PurePosixPath(relative)
    if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
        raise ValueError("history_context_audit_store_binding_invalid")
    current = cycle_index
    for part in pure.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("history_context_audit_store_binding_invalid")
    try:
        resolved = current.resolve(strict=True)
    except OSError as exc:
        raise ValueError("history_context_audit_store_binding_invalid") from exc
    if cycle_index not in resolved.parents or not resolved.is_dir():
        raise ValueError("history_context_audit_store_binding_invalid")
    return _private_directory(resolved)


def audit(*, workspace: Path, inventory_path: Path, cycle_index: Path,
        task_family_id: str, output: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("history_context_audit_posix_required")
    workspace = _private_directory(workspace)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    cycle_index = _private_directory(cycle_index)
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner, induce_verified_history_rule,
    )
    resolved_inventory, raw = _private_file(inventory_path, workspace)
    inventory, _ = _read_inventory(resolved_inventory, workspace)
    if inventory.get("task_family_id") != task_family_id:
        raise ValueError("history_context_audit_task_family_invalid")

    output_parent = _private_directory(output.parent)
    if (output.exists() or output.is_symlink()
            or (workspace not in output_parent.parents
                and output_parent != workspace)):
        raise ValueError("history_context_audit_output_path_invalid")

    verified = 0
    candidate_digest_matches = 0
    context_bound = 0
    candidate_statuses: Counter[str] = Counter()
    context_statuses: Counter[str] = Counter()
    packet_digests: list[str] = []
    source_keys: set[tuple[str, str, str]] = set()
    for source in inventory["source_candidates"]:
        if (not isinstance(source, Mapping)
                or any(not isinstance(source.get(key), str)
                    or not source[key]
                    for key in ("record_id", "record_digest", "source_fact_id",
                        "candidate_digest", "history_store_relative_to_cycle_index"))):
            raise ValueError("history_context_audit_source_invalid")
        source_key = (source["record_id"], source["record_digest"],
            source["source_fact_id"])
        if source_key in source_keys:
            raise ValueError("history_context_audit_source_duplicate")
        source_keys.add(source_key)
        history_root = _history_root(cycle_index,
            source["history_store_relative_to_cycle_index"])
        owner = HistorySupportEvidenceOwner(history_root=history_root,
            cycle_index=cycle_index)
        packet = owner.issue(record_id=source["record_id"],
            record_digest=source["record_digest"],
            task_family_id=task_family_id,
            source_fact_id=source["source_fact_id"])
        candidate = induce_verified_history_rule(owner, packet=packet,
            task_family_id=task_family_id,
            source_fact_id=source["source_fact_id"])
        verified += 1
        candidate_digest_matches += (
            candidate.get("candidate_digest") == source["candidate_digest"])
        status = candidate.get("status")
        if not isinstance(status, str):
            raise ValueError("history_context_audit_candidate_status_invalid")
        candidate_statuses[status] += 1
        context_id = candidate.get("recurrence_context_id")
        context_status = candidate.get("recurrence_context_status")
        if context_id is not None:
            if (not isinstance(context_id, str)
                    or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
                    or context_status not in {"stable", "changed"}
                    or candidate.get("recurrence_context_posture")
                        != "owner_verified_source_task_context:v2"):
                raise ValueError("history_context_audit_context_binding_invalid")
            context_bound += 1
            context_statuses[context_status] += 1
        elif context_status is not None:
            raise ValueError("history_context_audit_context_binding_invalid")
        packet_digests.append(packet["evidence_digest"])

    body = {
        "schema_version": OUTPUT_SCHEMA,
        "status": "history_candidates_owner_reverified_context_readiness_audited",
        "task_family_id": task_family_id,
        "input_inventory_digest": inventory["inventory_digest"],
        "input_inventory_sha256": hashlib.sha256(raw).hexdigest(),
        "audit_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "history_owner_implementation_sha256": hashlib.sha256(
            (Path(__file__).resolve().parents[1] / "work"
                / "verified_history_support_evidence.py").read_bytes()).hexdigest(),
        "source_candidate_count": len(source_keys),
        "owner_reverified_count": verified,
        "candidate_digest_match_count": candidate_digest_matches,
        "candidate_status_counts": dict(sorted(candidate_statuses.items())),
        "context_bound_candidate_count": context_bound,
        "contextless_candidate_count": verified - context_bound,
        "candidate_counts_by_context_status": dict(sorted(context_statuses.items())),
        "source_evidence_digest_set_digest": digest(sorted(packet_digests)),
        "source_identities_emitted": False,
        "context_ids_emitted": False,
        "rule_parameters_emitted": False,
        "support_examples_emitted": False,
        "answer_keys_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    result = {**body, "audit_digest": digest(body)}
    raw_output = (json.dumps(result, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw_output)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"], "audit_digest": result["audit_digest"],
        "source_candidate_count": verified,
        "owner_reverified_count": verified,
        "candidate_digest_match_count": candidate_digest_matches,
        "context_bound_candidate_count": context_bound,
        "contextless_candidate_count": verified - context_bound,
        "output": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--task-family", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(workspace=args.workspace,
        inventory_path=args.inventory, cycle_index=args.cycle_index,
        task_family_id=args.task_family, output=args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
