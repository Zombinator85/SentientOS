"""Audit probe disjointness between two private negative-guidance preflights."""
from __future__ import annotations

import argparse
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal
from work.negative_guidance_intervention import (
    NegativeGuidancePairJournal,
    digest,
    validate_negative_guidance_protocol,
)


def _task_for_preview(preview_path: Path, journal_root: Path) -> tuple[
        dict[str, Any], list[int]]:
    if (preview_path.is_symlink() or not preview_path.is_file()
            or journal_root.is_symlink() or not journal_root.is_dir()):
        raise ValueError("negative_guidance_disjointness_input_path_invalid")
    report = json.loads(preview_path.read_text(encoding="utf-8"))
    protocol = report.get("negative_guidance_execution_protocol")
    if (report.get("schema_version") !=
            "sentientos.resident_negative_guidance_prompt_preview:v4"
            or report.get("model_loaded") is not False
            or report.get("model_invoked") is not False
            or report.get("inference_performed") is not False
            or not isinstance(protocol, Mapping)):
        raise ValueError("negative_guidance_disjointness_preview_invalid")
    validate_negative_guidance_protocol(protocol)
    store = DevelopmentalExperimentStore(journal_root)
    journal = HistoricalExamplesPairJournal(store=store)
    task = journal.load_private_task_plan(
        task_digest=protocol["task_digest"],
        task_plan_digest=protocol["private_task_plan_digest"])
    if task.public_descriptor().get("task_digest") != protocol["task_digest"]:
        raise ValueError("negative_guidance_disjointness_task_binding_invalid")
    probes = task.specification().get("probe_inputs")
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or len(probes) != len(set(probes))):
        raise ValueError("negative_guidance_disjointness_probe_vector_invalid")
    return dict(report), probes


def audit(*, left_preview: Path, left_journal: Path,
        right_preview: Path, right_journal: Path) -> dict[str, Any]:
    left, left_probes = _task_for_preview(left_preview, left_journal)
    right, right_probes = _task_for_preview(right_preview, right_journal)
    left_protocol = left["negative_guidance_execution_protocol"]
    right_protocol = right["negative_guidance_execution_protocol"]
    overlap = sorted(set(left_probes) & set(right_probes))
    semantic = {
        "schema_version":
            "sentientos.negative_guidance_pair_probe_disjointness:v1",
        "left_task_generation_seed": left["task_generation_seed"],
        "right_task_generation_seed": right["task_generation_seed"],
        "left_protocol_digest": left_protocol["protocol_digest"],
        "right_protocol_digest": right_protocol["protocol_digest"],
        "left_probe_count": len(left_probes),
        "right_probe_count": len(right_probes),
        "left_probe_vector_digest": digest(left_probes),
        "right_probe_vector_digest": digest(right_probes),
        "cross_pair_overlapping_probe_count": len(overlap),
        "cross_pair_overlapping_probe_digest": digest(overlap),
        "probe_vectors_disjoint": not overlap,
        "model_loaded": False,
        "model_invoked": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    if overlap:
        raise ValueError("negative_guidance_cross_pair_probe_overlap_detected")
    return {**semantic, "audit_digest": digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("left-preview", "left-journal", "right-preview",
            "right-journal", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = audit(left_preview=args.left_preview,
        left_journal=args.left_journal, right_preview=args.right_preview,
        right_journal=args.right_journal)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({key: result[key] for key in (
        "audit_digest", "left_task_generation_seed",
        "right_task_generation_seed", "left_probe_count",
        "right_probe_count", "cross_pair_overlapping_probe_count",
        "probe_vectors_disjoint", "inference_performed")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
