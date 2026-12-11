"""Audit remaining fresh probe capacity in the private objective-plan archive."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES,
)
from work.contrastive_candidate_induction import digest


def audit(archive_root: Path) -> dict[str, Any]:
    if archive_root.is_symlink() or not archive_root.is_dir():
        raise ValueError("target_capacity_archive_root_invalid")
    custody = archive_root.absolute()
    while custody.name != "rootless-experimental":
        if custody.parent == custody or custody.is_symlink():
            raise ValueError("target_capacity_private_parent_missing")
        custody = custody.parent
    if custody.is_symlink() or custody.stat().st_mode & (
            stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("target_capacity_archive_custody_not_private")

    cycles = [path for path in archive_root.glob("rootless-cognition-cycle-*")
        if path.is_dir() and not path.is_symlink()]
    all_probe_values: set[int] = set()
    family_probes: dict[str, set[int]] = {
        family: set() for family in FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES}
    family_tasks: dict[str, set[str]] = {
        family: set() for family in FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES}
    plan_count = 0
    for cycle in cycles:
        plans_root = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "protocols"
        if not plans_root.exists():
            continue
        if plans_root.is_symlink() or not plans_root.is_dir():
            raise ValueError("target_capacity_plan_root_invalid")
        for path in plans_root.glob("objective-task-plan-*.json"):
            if path.is_symlink() or not path.is_file():
                raise ValueError("target_capacity_plan_file_invalid")
            try:
                row = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                raise ValueError("target_capacity_plan_unreadable") from None
            task, descriptor = row.get("task"), row.get("task_descriptor")
            if not isinstance(task, dict) or not isinstance(descriptor, dict):
                raise ValueError("target_capacity_plan_task_missing")
            probes = task.get("probe_inputs")
            if probes is None and type(task.get("probe_input")) is int:
                probes = [task["probe_input"]]
            if not isinstance(probes, list) or any(type(value) is not int
                    for value in probes):
                raise ValueError("target_capacity_plan_probes_invalid")
            all_probe_values.update(probes)
            family = task.get("task_family_id")
            if family in family_probes:
                family_probes[family].update(probes)
                task_digest = descriptor.get("task_digest")
                if isinstance(task_digest, str):
                    family_tasks[family].add(task_digest)
            plan_count += 1

    result: dict[str, Any] = {}
    for family, ranges in sorted(FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES.items()):
        target_low, target_high = ranges[1] if len(ranges) > 1 else ranges[0]
        domain_size = target_high - target_low + 1
        within_family = {value for value in family_probes[family]
            if target_low <= value <= target_high}
        globally_used = {value for value in all_probe_values
            if target_low <= value <= target_high}
        result[family] = {
            "target_range": [target_low, target_high],
            "target_domain_size": domain_size,
            "same_family_used_probe_count": len(within_family),
            "same_family_available_probe_count": domain_size - len(within_family),
            "all_archive_used_probe_count": len(globally_used),
            "all_archive_available_probe_count": domain_size - len(globally_used),
            "same_family_task_digest_count": len(family_tasks[family]),
            "same_family_probe_set_digest": digest(sorted(within_family)),
            "all_archive_probe_set_digest": digest(sorted(globally_used)),
        }
    body = {
        "schema_version": "sentientos.registered_target_probe_capacity_audit:v1",
        "archive_cycle_count": len(cycles),
        "objective_task_plan_count": plan_count,
        "distinct_integer_probe_count_all_families": len(all_probe_values),
        "all_family_probe_set_digest": digest(sorted(all_probe_values)),
        "families": result,
        "inference_performed": False,
        "answer_values_reported": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive_root), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
