"""Inventory task-family coverage in archived variable-mapping source scores.

This metadata audit opens source-stage score and run records, validates their
self-bindings, and reports family/eligibility counts only. It opens no answer
keys and performs no inference. It does not independently authenticate model
receipts or qualify any record for induction.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.strict_json import strict_json_loads
from work.audit_token_matched_representation_prompts import (
    _write_private_report,
)
from work.negative_guidance_intervention import digest


_CYCLE = re.compile(r"rootless-cognition-cycle-[0-9a-f]{20,64}\Z")
_RUN = re.compile(r"devexp-run-[0-9a-f]{24}\Z")


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32_000_000:
        raise ValueError("source_family_inventory_input_invalid")
    try:
        value = strict_json_loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        raise ValueError("source_family_inventory_json_invalid") from None
    if not isinstance(value, dict):
        raise ValueError("source_family_inventory_object_invalid")
    return value


def _file_sha256(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def audit(archive_root: Path) -> dict[str, Any]:
    if (archive_root.is_symlink() or not archive_root.is_dir()
            or archive_root.name != "rootless-experimental"):
        raise ValueError("source_family_inventory_archive_invalid")
    root = archive_root.resolve(strict=True)
    if root.stat().st_mode & 0o077:
        raise ValueError("source_family_inventory_archive_not_private")
    cycles_root = root / "developmental-cognition-cycles"
    if cycles_root.is_symlink() or not cycles_root.is_dir():
        raise ValueError("source_family_inventory_cycles_root_invalid")

    cycle_dirs = sorted(cycles_root.glob("rootless-cognition-cycle-*"))
    rows: list[dict[str, Any]] = []
    unscanned_nonprivate_cycle_count = 0
    for cycle in cycle_dirs:
        if (cycle.is_symlink() or not cycle.is_dir()
                or _CYCLE.fullmatch(cycle.name) is None):
            raise ValueError("source_family_inventory_cycle_invalid")
        if cycle.stat().st_mode & 0o077:
            unscanned_nonprivate_cycle_count += 1
            continue
        score_path = cycle / "variable-mapping-source-task-score.json"
        if score_path.is_symlink():
            raise ValueError("source_family_inventory_score_path_invalid")
        if not score_path.exists():
            continue
        if not score_path.is_file() or score_path.stat().st_mode & 0o077:
            raise ValueError("source_family_inventory_score_path_invalid")
        score = _read(score_path)
        score_body = {key: value for key, value in score.items()
            if key != "score_digest"}
        eligibility = score.get("source_history_projection_eligibility")
        run_id = score.get("objective_run_id")
        if (score.get("schema_version")
                != "sentientos.variable_mapping_source_task_score:v1"
                or score.get("source_history_score_binding") not in {
                    "verified_exact_source_run_score_to_history_binding",
                    "not_projected_unusable_owner_score"}
                or score.get("probe_or_answer_values_retained") is not False
                or score.get("authority") is not False
                or score.get("learning_established") is not False
                or score.get("score_digest") != digest(score_body)
                or not isinstance(eligibility, dict)
                or type(eligibility.get("eligible")) is not bool
                or not isinstance(run_id, str)
                or _RUN.fullmatch(run_id) is None):
            raise ValueError("source_family_inventory_score_binding_invalid")
        run_path = (cycle / "resident-cognition" / "state"
            / "developmental_experiments" / "runs" / (run_id + ".json"))
        run = _read(run_path)
        if run_path.stat().st_mode & 0o077:
            raise ValueError("source_family_inventory_run_not_private")
        protocol = run.get("protocol")
        task = protocol.get("objective_task_descriptor") \
            if isinstance(protocol, dict) else None
        if (run.get("run_id") != run_id
                or run.get("run_digest") != score.get("objective_run_digest")
                or not isinstance(task, dict)
                or not isinstance(task.get("task_family_id"), str)
                or task.get("task_digest") != score.get("task_digest")
                or task.get("probe_count") != score.get("probe_count")
                or type(score.get("probe_count")) is not int
                or score["probe_count"] <= 0):
            raise ValueError("source_family_inventory_run_binding_invalid")
        rows.append({
            "cycle_id": cycle.name,
            "task_family_id": task["task_family_id"],
            "task_digest": task["task_digest"],
            "probe_count": score["probe_count"],
            "source_eligible": eligibility["eligible"],
            "score_file_sha256": _file_sha256(score_path),
            "run_file_sha256": _file_sha256(run_path),
        })

    family_counts = Counter(row["task_family_id"] for row in rows)
    eligibility_counts = Counter((row["task_family_id"], row["source_eligible"])
        for row in rows)
    probe_counts = Counter((row["task_family_id"], row["probe_count"])
        for row in rows)
    body = {
        "schema_version": "sentientos.variable_mapping_source_family_inventory:v1",
        "status": "source_score_run_metadata_inventory_complete",
        "cycles_root": cycles_root.name,
        "cycle_directory_count": len(cycle_dirs),
        "private_cycle_directory_scanned_count": (
            len(cycle_dirs) - unscanned_nonprivate_cycle_count),
        "nonprivate_cycle_directory_skipped_count": (
            unscanned_nonprivate_cycle_count),
        "source_score_record_count": len(rows),
        "family_counts": [
            {"task_family_id": family, "count": count}
            for family, count in sorted(family_counts.items())],
        "eligibility_counts": [
            {"task_family_id": family, "source_eligible": eligible,
                "count": count}
            for (family, eligible), count in sorted(eligibility_counts.items())],
        "probe_count_distributions": [
            {"task_family_id": family, "probe_count": probes,
                "count": count}
            for (family, probes), count in sorted(probe_counts.items())],
        "source_score_and_run_file_digest_set": digest(rows),
        "source_receipts_reopened": False,
        "source_example_values_reported": False,
        "answer_keys_opened": False,
        "heldout_material_opened": False,
        "inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    implementation_sha = _file_sha256(Path(__file__).resolve())
    return {**body, "implementation_file_sha256": implementation_sha,
        "audit_digest": digest({**body,
            "implementation_file_sha256": implementation_sha})}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit(args.archive_root)
        _write_private_report(args.output, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({key: report[key] for key in (
        "status", "audit_digest", "cycle_directory_count",
        "private_cycle_directory_scanned_count",
        "nonprivate_cycle_directory_skipped_count",
        "source_score_record_count", "family_counts", "eligibility_counts",
        "probe_count_distributions", "answer_keys_opened",
        "heldout_material_opened", "inference_performed")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
