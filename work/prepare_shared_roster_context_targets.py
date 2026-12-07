"""Freeze CPU-only targets bound to a verified private v3 source roster."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.prepare_variable_mapping_source_task import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    _source_recurrence_context_id,
    _source_unseen_recurrence_context_id,
    verify_variable_mapping_application_roster,
)
from work.prepare_affine_verified_guideline_cohort import _samples, _task, write
from work.negative_guidance_intervention import digest


def prepare(*, output_root: Path, roster_path: Path,
        key_path: Path, probe_count: int = 12) -> dict[str, Any]:
    if (output_root.exists() or output_root.is_symlink()
            or type(probe_count) is not int or not 1 <= probe_count <= 64):
        raise ValueError("shared_roster_target_output_invalid")
    key, _key_sha = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    if roster.get("schema_version") != (
            "sentientos.variable_mapping_application_roster:v3"):
        raise ValueError("shared_roster_target_requires_v3_roster")
    seed = roster.get("roster_seed")
    verify_variable_mapping_application_roster(key, roster_seed=seed,
        roster=roster)
    pairs = roster.get("pairs")
    if (not isinstance(pairs, list) or len(pairs) < 2
            or any(not isinstance(row, dict) for row in pairs)):
        raise ValueError("shared_roster_target_roster_invalid")

    output_root.mkdir(mode=0o700, parents=True)
    os.chmod(output_root, 0o700)
    contexts = output_root / "contexts"
    contexts.mkdir(mode=0o700)
    # The target owner keeps the same private roster and key used by source
    # planning. Applicability receives only the audit's opaque digest receipt.
    for source, name in ((roster_path, "context-roster.json"),
            (key_path, "context-roster-key.txt")):
        raw = source.read_bytes()
        fd = os.open(output_root / name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())

    source_probe_inputs: set[int] = set()
    for row in pairs:
        source_probe_inputs.update(row["probe_inputs"])
        for support in row["support_inputs_by_run"]:
            source_probe_inputs.update(support)
    rows: list[dict[str, Any]] = []
    all_probe_inputs: set[int] = set()
    task_index = 0
    mappings = [(row["multiplier"], row["offset"]) for row in pairs]
    for pair_index, source_pair in enumerate(pairs, 1):
        source_mapping = (source_pair["multiplier"], source_pair["offset"])
        changed_mapping = (source_mapping[0] + 1, source_mapping[1] + 1)
        unseen_mapping = next(rule for rule in mappings
            if rule != source_mapping)
        context_id = _source_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=source_pair["pair_id"])
        unseen_id = _source_unseen_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=source_pair["pair_id"])
        specifications = (
            ("recurring", source_mapping, context_id, "stable"),
            ("changed", changed_mapping, context_id, "changed"),
            ("unseen", unseen_mapping, unseen_id, "stable"),
        )
        for condition, mapping, target_context_id, status in specifications:
            task_index += 1
            candidates = set(range(30001, 60001)) - source_probe_inputs - all_probe_inputs
            probes = tuple(secrets.SystemRandom().sample(
                sorted(candidates), probe_count))
            all_probe_inputs.update(probes)
            scale = "low" if task_index % 2 else "high"
            task_root = (contexts / f"context-pair-{task_index:02d}" /
                f"magnitude-pair-{task_index:02d}-{scale}")
            task_root.parent.mkdir(mode=0o700)
            os.chmod(task_root.parent, 0o700)
            made = _task(root=task_root, pair=task_index, scale=scale,
                mapping=mapping, support_inputs=(), probes=probes,
                recurrence_context_id=target_context_id,
                recurrence_context_status=status)
            plan = made["plan"]
            role = "positive_target" if condition == "recurring" else "negative_target"
            rows.append({
                "role": role,
                "task_digest": plan["task_digest"],
                "pair_index": task_index,
                "scale": scale,
                "support_digest": plan["target_support_example_digest"],
                "support_owner_receipt_digest": made[
                    "support_owner_receipt_digest"],
                "plan_digest": plan["plan_digest"],
                "context_condition": condition,
                "roster_pair_id": source_pair["pair_id"],
            })

    manifest = {
        "schema_version": "sentientos.affine_guideline_transfer_cohort:v1",
        "status": "shared_roster_context_targets_frozen_without_probe_key_access",
        "task_builder_sha256": hashlib.sha256(
            (Path(__file__).resolve().parent /
                "prepare_affine_verified_guideline_cohort.py").read_bytes()
        ).hexdigest(),
        "rule_bank_profile": "verified_shared_v3_source_roster",
        "support_design": "support_free_context_targets",
        "source_guideline_count": 0,
        "positive_target_count": sum(row["context_condition"] == "recurring"
            for row in rows),
        "negative_target_count": sum(row["role"] == "negative_target"
            for row in rows),
        "changed_context_target_count": sum(row["context_condition"] == "changed"
            for row in rows),
        "unseen_or_unmatched_target_count": sum(
            row["context_condition"] == "unseen" for row in rows),
        "selector_request_count": 0,
        "bank_digest": None,
        "applicability_reference_digest": None,
        "roster_digest": roster["roster_digest"],
        "adjudication_basis_digest": None,
        "pair_support_relations": [],
        "tasks": rows,
        "contexts": [],
        "answer_keys_read": False,
        "support_oracle_read": False,
        "target_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    manifest["manifest_digest"] = digest(manifest)
    write(output_root / "cohort-manifest.json", manifest)
    return {
        "status": manifest["status"],
        "task_count": len(rows),
        "recurring_count": manifest["positive_target_count"],
        "changed_count": manifest["changed_context_target_count"],
        "unseen_count": manifest["unseen_or_unmatched_target_count"],
        "roster_digest": roster["roster_digest"],
        "manifest_digest": manifest["manifest_digest"],
        "answer_keys_read": False,
        "model_inference_performed": False,
        "output_root": str(output_root),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--context-roster", type=Path, required=True)
    parser.add_argument("--context-key", type=Path, required=True)
    parser.add_argument("--probe-count", type=int, default=12)
    args = parser.parse_args()
    print(json.dumps(prepare(output_root=args.output_root,
        roster_path=args.context_roster, key_path=args.context_key,
        probe_count=args.probe_count), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
