"""Bind multiple private held-out blocks into one answer-free cohort record.

The cohort freezer reads each held-out plan and public request, but never opens
the scoring-key directory. It verifies common source provenance and pairwise
task/probe separation, then writes a create-only private manifest.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from work.prepare_experience_induction_heldout_block import (
    _FORBIDDEN_PUBLIC_FIELDS,
)
from work.negative_guidance_intervention import digest


SCHEMA = "sentientos.experience_induction_target_cohort:v1"
_MAX_BYTES = 2_000_000
_MIN_BLOCKS = 2
_MAX_BLOCKS = 32


def _read_private_object(path: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("target_cohort_input_path_invalid")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode)
                or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)
                or metadata.st_size > _MAX_BYTES):
            raise ValueError("target_cohort_input_file_not_private")
        chunks: list[bytes] = []
        remaining = _MAX_BYTES + 1
        while remaining:
            chunk = os.read(descriptor, min(65_536, remaining))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
    finally:
        os.close(descriptor)
    if len(raw) > _MAX_BYTES:
        raise ValueError("target_cohort_input_file_too_large")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("target_cohort_input_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("target_cohort_input_object_required")
    return value, raw


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("target_cohort_duplicate_json_key")
        result[key] = value
    return result


def _has_private_public_field(value: Any) -> bool:
    if isinstance(value, dict):
        return (bool(_FORBIDDEN_PUBLIC_FIELDS.intersection(value))
            or any(_has_private_public_field(item)
                for item in value.values()))
    if isinstance(value, list):
        return any(_has_private_public_field(item) for item in value)
    return False


def _verify_block(block_root: Path, *,
        source_packet_digest: str) -> tuple[dict[str, Any], set[int]]:
    if block_root.is_symlink():
        raise ValueError("target_cohort_block_path_invalid")
    root = block_root.resolve(strict=True)
    if (not root.is_dir()
            or root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("target_cohort_block_directory_not_private")
    plan, plan_raw = _read_private_object(root / "heldout-plan.json")
    request, request_raw = _read_private_object(
        root / "target-request" / "target-request.json")
    body = dict(plan)
    recorded_plan_digest = body.pop("plan_digest", None)
    descriptor = request.get("task_descriptor")
    probes = descriptor.get("probe_inputs") if isinstance(descriptor, dict) else None
    support_examples = request.get("target_support_examples")
    if (recorded_plan_digest != digest(body)
            or plan.get("schema_version")
                != "sentientos.experience_induction_heldout_plan:v1"
            or plan.get("source_packet_digest") != source_packet_digest
            or plan.get("source_task_count") != 10
            or plan.get("source_probe_count") != 70
            or plan.get("source_target_probe_overlap_count") != 0
            or plan.get("source_support_probe_overlap_count") != 0
            or plan.get("support_target_probe_overlap_count") != 0
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("target_request_exposed_to_candidate_induction") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("inference_performed") is not False
            or hashlib.sha256(request_raw).hexdigest() != plan.get(
                "target_public_request_file_sha256")
            or request.get("schema_version")
                != "sentientos.experience_induction_heldout_request:v1"
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False
            or request.get("target_probes_included") is not True
            or _has_private_public_field(request)
            or not isinstance(descriptor, dict)
            or descriptor.get("task_family_id")
                != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or descriptor.get("task_digest") != plan.get("task_digest")
            or descriptor.get("probe_count") != 12
            or descriptor.get("requires_task_family_history") is not True
            or not isinstance(support_examples, list)
            or len(support_examples) != 2
            or not isinstance(probes, list)
            or len(probes) != 12
            or any(type(value) is not int for value in probes)
            or len(set(probes)) != len(probes)
            or digest(sorted(probes)) != plan.get("target_probe_set_digest")
            or plan.get("target_probe_count") != len(probes)
            or plan.get("target_support_example_count") != 2):
        raise ValueError("target_cohort_block_binding_invalid")
    cohort_row = {
        "block_id": root.name,
        "heldout_plan_digest": recorded_plan_digest,
        "heldout_plan_file_sha256": hashlib.sha256(plan_raw).hexdigest(),
        "public_request_file_sha256": hashlib.sha256(request_raw).hexdigest(),
        "task_digest": descriptor["task_digest"],
        "probe_count": len(probes),
        "probe_set_digest": plan["target_probe_set_digest"],
        "source_packet_digest": source_packet_digest,
        "source_verification_audit_digest": plan.get(
            "source_verification_audit_digest"),
        "answer_key_separate": True,
        "candidate_induction_exposed": False,
        "heldout_evaluation_performed": False,
    }
    return cohort_row, set(probes)


def freeze(*, block_roots: list[Path], source_packet_digest: str,
        output_path: Path) -> dict[str, Any]:
    if (not isinstance(source_packet_digest, str)
            or len(source_packet_digest) != 71
            or not source_packet_digest.startswith("sha256:")
            or any(char not in "0123456789abcdef"
                for char in source_packet_digest[7:])
            or not _MIN_BLOCKS <= len(block_roots) <= _MAX_BLOCKS):
        raise ValueError("target_cohort_request_invalid")
    rows: list[dict[str, Any]] = []
    probe_sets: list[set[int]] = []
    for block_root in block_roots:
        row, probes = _verify_block(block_root,
            source_packet_digest=source_packet_digest)
        rows.append(row)
        probe_sets.append(probes)
    if (len({row["block_id"] for row in rows}) != len(rows)
            or len({row["task_digest"] for row in rows}) != len(rows)):
        raise ValueError("target_cohort_duplicate_block_or_task")
    audit_digests = {row["source_verification_audit_digest"] for row in rows}
    if len(audit_digests) != 1 or not all(isinstance(value, str)
            and len(value) == 71 and value.startswith("sha256:")
            for value in audit_digests):
        raise ValueError("target_cohort_source_audit_mismatch")
    overlaps = [{
        "left_block_id": rows[left]["block_id"],
        "right_block_id": rows[right]["block_id"],
        "overlap_count": len(probe_sets[left] & probe_sets[right]),
    } for left in range(len(rows)) for right in range(left + 1, len(rows))]
    if any(row["overlap_count"] != 0 for row in overlaps):
        raise ValueError("target_cohort_probe_overlap")
    body = {
        "schema_version": SCHEMA,
        "status": "answer_free_target_cohort_frozen",
        "source_packet_digest": source_packet_digest,
        "block_count": len(rows),
        "target_probe_count": sum(row["probe_count"] for row in rows),
        "distinct_task_digest_count": len({row["task_digest"] for row in rows}),
        "distinct_probe_count": len(set.union(*probe_sets)),
        "blocks": rows,
        "pairwise_probe_overlaps": overlaps,
        "mapping_relationship_across_target_blocks": "not_inspected",
        "scoring_key_values_accessed": False,
        "inference_performed": False,
        "candidate_induction_exposed_to_targets": False,
        "heldout_evaluation_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    if body["distinct_probe_count"] != body["target_probe_count"]:
        raise ValueError("target_cohort_distinct_probe_count_mismatch")
    result = {**body, "cohort_digest": digest(body)}
    _write_private(output_path, result)
    return {"status": body["status"], "cohort_digest": result[
        "cohort_digest"], "block_count": body["block_count"],
        "target_probe_count": body["target_probe_count"],
        "distinct_task_digest_count": body["distinct_task_digest_count"],
        "distinct_probe_count": body["distinct_probe_count"],
        "scoring_key_values_accessed": False,
        "inference_performed": False,
        "output_path": str(output_path)}


def _write_private(path: Path, value: dict[str, Any]) -> None:
    parent = path.parent.resolve(strict=True)
    if (path.is_symlink() or path.exists()
            or parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("target_cohort_output_not_private_or_new")
    raw = (json.dumps(value, ensure_ascii=True, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.unlink(missing_ok=True)
        raise ValueError("target_cohort_output_not_private")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--block-root", type=Path, action="append",
        required=True, help="repeat once per block, in frozen cohort order")
    parser.add_argument("--source-packet-digest", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = freeze(block_roots=args.block_root,
            source_packet_digest=args.source_packet_digest,
            output_path=args.output)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
