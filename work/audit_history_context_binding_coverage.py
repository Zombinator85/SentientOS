"""Inventory recurrence-context metadata in private retained-history records.

This structural coverage audit records only counts and a digest of the scanned
record roster. It does not validate candidate scores, expose source identities,
or open target scoring keys. Context-bearing candidates require the separate
owner-reverification path before use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
from collections import Counter
from pathlib import Path
from typing import Any

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


SCHEMA = "sentientos.history_context_binding_coverage_audit:v1"
MAX_RECORD_BYTES = 4_000_000


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_context_coverage_directory_invalid")
    try:
        resolved = path.resolve(strict=True)
    except OSError as exc:
        raise ValueError("history_context_coverage_directory_invalid") from exc
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_context_coverage_directory_not_private")
    return resolved


def _record_descriptors(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, dict):
        return []
    candidate = value.get("candidate")
    facts = (candidate.get("selected_facts")
        if isinstance(candidate, dict) else None)
    if not isinstance(facts, list):
        return []
    descriptors = []
    for fact in facts:
        payload = fact.get("payload") if isinstance(fact, dict) else None
        descriptor = (payload.get("objective_task_descriptor")
            if isinstance(payload, dict) else None)
        if isinstance(descriptor, dict):
            descriptors.append(descriptor)
    return descriptors


def audit(*, workspace: Path, cycle_index: Path, task_family_id: str,
        output: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("history_context_coverage_posix_required")
    workspace = _private_directory(workspace)
    cycle_index = _private_directory(cycle_index)
    if not isinstance(task_family_id, str) or not task_family_id:
        raise ValueError("history_context_coverage_task_family_invalid")
    output_parent = _private_directory(output.parent)
    if (output.exists() or output.is_symlink()
            or (workspace not in output_parent.parents
                and output_parent != workspace)):
        raise ValueError("history_context_coverage_output_invalid")

    stores = sorted(cycle_index.rglob("resident-cognition/history"),
        key=lambda path: str(path))
    if not stores:
        raise ValueError("history_context_coverage_no_stores")

    record_count = 0
    invalid_record_count = 0
    descriptor_count = 0
    contextless_count = 0
    context_bound_count = 0
    malformed_context_count = 0
    context_statuses: Counter[str] = Counter()
    roster: list[tuple[str, str]] = []

    for store in stores:
        if store.is_symlink():
            raise ValueError("history_context_coverage_store_symlink")
        resolved_store = _private_directory(store)
        if cycle_index not in resolved_store.parents:
            raise ValueError("history_context_coverage_store_outside_index")
        records_dir = resolved_store / "records"
        if not records_dir.exists():
            continue
        if records_dir.is_symlink():
            raise ValueError("history_context_coverage_records_symlink")
        records_dir = _private_directory(records_dir)
        for record_path in sorted(records_dir.glob("*.json"),
                key=lambda path: path.name):
            if record_path.is_symlink() or not record_path.is_file():
                raise ValueError("history_context_coverage_record_path_invalid")
            record_count += 1
            try:
                raw = record_path.read_bytes()
            except OSError:
                invalid_record_count += 1
                continue
            if len(raw) > MAX_RECORD_BYTES:
                invalid_record_count += 1
                roster.append((str(record_path.relative_to(cycle_index)),
                    "oversized:" + hashlib.sha256(raw).hexdigest()))
                continue
            roster.append((str(record_path.relative_to(cycle_index)),
                hashlib.sha256(raw).hexdigest()))
            try:
                value = json.loads(raw.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError):
                invalid_record_count += 1
                continue
            for descriptor in _record_descriptors(value):
                if descriptor.get("task_family_id") != task_family_id:
                    continue
                descriptor_count += 1
                context_id = descriptor.get("recurrence_context_id")
                context_status = descriptor.get("recurrence_context_status")
                if context_id is None:
                    contextless_count += 1
                    if context_status is not None:
                        malformed_context_count += 1
                    continue
                context_bound_count += 1
                if (not isinstance(context_id, str)
                        or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
                        or context_status not in {"stable", "changed"}):
                    malformed_context_count += 1
                elif isinstance(context_status, str):
                    context_statuses[context_status] += 1

    body = {
        "schema_version": SCHEMA,
        "status": ("history_context_binding_coverage_scanned"
            if invalid_record_count == 0 else
            "history_context_binding_coverage_incomplete"),
        "task_family_id": task_family_id,
        "history_store_count": len(stores),
        "history_record_file_count": record_count,
        "invalid_or_unreadable_record_count": invalid_record_count,
        "task_family_descriptor_count": descriptor_count,
        "contextless_descriptor_count": contextless_count,
        "context_bound_descriptor_count": context_bound_count,
        "malformed_context_binding_count": malformed_context_count,
        "context_bound_descriptor_counts_by_status": dict(
            sorted(context_statuses.items())),
        "record_roster_digest": digest(roster),
        "audit_implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "source_paths_and_identities_emitted": False,
        "context_ids_emitted": False,
        "rule_parameters_or_support_emitted": False,
        "target_scoring_keys_read": False,
        "model_inference_performed": False,
        "resident_history_mutated": False,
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
        "history_store_count": len(stores),
        "history_record_file_count": record_count,
        "invalid_or_unreadable_record_count": invalid_record_count,
        "task_family_descriptor_count": descriptor_count,
        "contextless_descriptor_count": contextless_count,
        "context_bound_descriptor_count": context_bound_count,
        "malformed_context_binding_count": malformed_context_count,
        "output": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--task-family", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(workspace=args.workspace,
        cycle_index=args.cycle_index, task_family_id=args.task_family,
        output=args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
