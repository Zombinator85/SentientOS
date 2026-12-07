"""Audit target probe novelty against retained history and prior cohorts."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise ValueError("probe_novelty_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("probe_novelty_object_required")
    return value


def _request_inputs(path: Path) -> tuple[str, list[int]]:
    value = _read(path)
    descriptor = value.get("task_descriptor")
    if not isinstance(descriptor, dict):
        raise ValueError("probe_novelty_descriptor_missing")
    task_digest = descriptor.get("task_digest")
    inputs = descriptor.get("probe_inputs")
    if (not isinstance(task_digest, str) or not isinstance(inputs, list)
            or not inputs or any(type(item) is not int for item in inputs)
            or len(inputs) != len(set(inputs))):
        raise ValueError("probe_novelty_request_invalid")
    return task_digest, inputs


def _history_inputs(value: Any) -> set[int]:
    found: set[int] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key == "probe_input" and type(child) is int:
                found.add(child)
            elif key == "probe_inputs" and isinstance(child, list):
                found.update(item for item in child if type(item) is int)
            else:
                found.update(_history_inputs(child))
    elif isinstance(value, list):
        for child in value:
            found.update(_history_inputs(child))
    return found


def audit(*, cohort: Path, data_root: Path, history_records: Path,
        output: Path) -> dict[str, Any]:
    cohort = cohort.resolve(strict=True)
    history_records = history_records.resolve(strict=True)
    prior_requests = []
    prior_families = {"integer_affine_prediction",
        "rootless_integer_affine_transfer_wide_range_v7"}
    for path in sorted(data_root.rglob("target-request.json")):
        if cohort in path.parents:
            continue
        request = _read(path)
        descriptor = request.get("task_descriptor")
        if (isinstance(descriptor, dict)
                and descriptor.get("task_family_id") in prior_families):
            prior_requests.append(path)
    current_requests = sorted(cohort.glob(
        "contexts/context-pair-*/magnitude-pair-*-high/target-request/target-request.json"))
    if len(current_requests) != 9:
        raise ValueError("probe_novelty_current_task_roster_invalid")
    current = [_request_inputs(path) for path in current_requests]
    prior = [_request_inputs(path) for path in prior_requests]
    current_inputs = {value for _task_digest, inputs in current for value in inputs}
    prior_inputs = {value for _task_digest, inputs in prior for value in inputs}
    records = sorted(history_records.glob("*.json"))
    if len(records) != 64:
        raise ValueError("probe_novelty_expected_history_snapshot_changed")
    history_input_sets = [_history_inputs(_read(path)) for path in records]
    history_inputs = set().union(*history_input_sets)
    current_task_digests = {task_digest for task_digest, _inputs in current}
    prior_task_digests = {task_digest for task_digest, _inputs in prior}
    history_overlap = current_inputs & history_inputs
    prior_overlap = current_inputs & prior_inputs
    task_overlap = current_task_digests & prior_task_digests
    body = {
        "schema_version": "sentientos.history_rule_transfer_probe_novelty:v1",
        "status": ("all_target_probes_unseen_in_retained_history_and_prior_cohorts"
            if not (history_overlap or prior_overlap or task_overlap)
            else "rejected_target_probe_or_task_digest_overlap"),
        "cohort_manifest_digest": _read(cohort / "cohort-manifest.json").get("manifest_digest"),
        "current_task_count": len(current),
        "current_task_digests": sorted(current_task_digests),
        "current_unique_probe_count": len(current_inputs),
        "probe_range": [min(current_inputs), max(current_inputs)],
        "history_record_count": len(records),
        "history_unique_probe_input_count": len(history_inputs),
        "history_input_inventory_digest": digest(sorted(history_inputs)),
        "history_input_range": ([min(history_inputs), max(history_inputs)]
            if history_inputs else None),
        "prior_related_task_request_count": len(prior),
        "prior_unique_probe_input_count": len(prior_inputs),
        "prior_input_inventory_digest": digest(sorted(prior_inputs)),
        "prior_input_range": ([min(prior_inputs), max(prior_inputs)]
            if prior_inputs else None),
        "history_probe_overlap_count": len(history_overlap),
        "prior_probe_overlap_count": len(prior_overlap),
        "prior_task_digest_overlap_count": len(task_overlap),
        "answer_keys_read": False,
        "model_inference_performed": False,
    }
    body["audit_digest"] = digest(body)
    raw = (json.dumps(body, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode()
    descriptor = output.open("xb")
    with descriptor:
        descriptor.write(raw)
        descriptor.flush()
    return body


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--history-records", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(cohort=args.cohort, data_root=args.data_root,
        history_records=args.history_records, output=args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
