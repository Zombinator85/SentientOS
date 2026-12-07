"""Audit public source/target support and probe separation in an affine cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.negative_guidance_intervention import digest


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("affine_design_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("affine_design_json_invalid")
    return value


def _write(path: Path, value: dict[str, Any]) -> None:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def audit(*, cohort: Path, output_root: Path) -> dict[str, Any]:
    cohort = cohort.resolve(strict=True)
    manifest = _read(cohort / "cohort-manifest.json")
    body = dict(manifest)
    recorded = body.pop("manifest_digest", None)
    if recorded != digest(body):
        raise ValueError("affine_design_manifest_digest_invalid")
    if manifest.get("support_design") != "independent_source_target_support":
        raise ValueError("affine_design_not_independent_support")
    by_pair: dict[int, dict[str, dict[str, Any]]] = {}
    for row in manifest.get("tasks", []):
        if row.get("role") in {"source", "positive_target"}:
            by_pair.setdefault(row["pair_index"], {})[row["role"]] = row
    if not by_pair or any(set(rows) != {"source", "positive_target"}
            for rows in by_pair.values()):
        raise ValueError("affine_design_positive_pair_roster_invalid")
    pairs = []
    for pair_index, rows in sorted(by_pair.items()):
        source_row, target_row = rows["source"], rows["positive_target"]
        pair_root = cohort / "contexts" / f"context-pair-{pair_index:02d}"
        source_root = pair_root / f"magnitude-pair-{pair_index:02d}-low"
        target_root = pair_root / f"magnitude-pair-{pair_index:02d}-high"
        source = _read(source_root / "target-request" / "target-request.json")
        target = _read(target_root / "target-request" / "target-request.json")
        source_plan = _read(source_root / "heldout-plan.json")
        target_plan = _read(target_root / "heldout-plan.json")
        if (source["task_descriptor"].get("task_digest") != source_row["task_digest"]
                or target["task_descriptor"].get("task_digest") != target_row["task_digest"]
                or source_plan.get("target_support_example_digest") != source_row["support_digest"]
                or target_plan.get("target_support_example_digest") != target_row["support_digest"]):
            raise ValueError("affine_design_pair_binding_invalid")
        source_support = {row["probe_input"] for row in source["target_support_examples"]}
        target_support = {row["probe_input"] for row in target["target_support_examples"]}
        source_probes = set(source["task_descriptor"]["probe_inputs"])
        target_probes = set(target["task_descriptor"]["probe_inputs"])
        overlaps = {
            "source_target_support": len(source_support & target_support),
            "source_support_target_probes": len(source_support & target_probes),
            "target_support_source_probes": len(target_support & source_probes),
            "source_target_probes": len(source_probes & target_probes),
            "source_support_source_probes": len(source_support & source_probes),
            "target_support_target_probes": len(target_support & target_probes),
        }
        if any(overlaps.values()):
            raise ValueError("affine_design_input_overlap_detected")
        if (source.get("answer_keys_included") is not False
                or target.get("answer_keys_included") is not False):
            raise ValueError("affine_design_public_request_key_flag_invalid")
        pairs.append({"pair_index": pair_index,
            "source_task_digest": source_row["task_digest"],
            "target_task_digest": target_row["task_digest"],
            "source_support_digest": source_row["support_digest"],
            "target_support_digest": target_row["support_digest"],
            "source_support_count": len(source_support),
            "target_support_count": len(target_support),
            "source_probe_count": len(source_probes),
            "target_probe_count": len(target_probes),
            "overlap_counts": overlaps})
    if output_root.exists() or output_root.is_symlink():
        raise ValueError("affine_design_audit_root_exists")
    output_root.mkdir(mode=0o700, parents=True)
    os.chmod(output_root, 0o700)
    result = {"schema_version": "sentientos.affine_independent_support_design_audit:v1",
        "status": "source_target_support_and_probe_sets_are_disjoint",
        "cohort_manifest_digest": recorded,
        "pair_count": len(pairs), "pairs": pairs,
        "answer_keys_read": False, "target_outcomes_read": False,
        "model_inference_performed": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    result["audit_digest"] = digest(result)
    _write(output_root / "affine-support-design-audit.json", result)
    return {"status": result["status"], "pair_count": len(pairs),
        "all_overlap_counts_zero": True, "audit_digest": result["audit_digest"],
        "answer_keys_read": False, "output_root": str(output_root)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(audit(cohort=args.cohort, output_root=args.output_root),
        sort_keys=True))
