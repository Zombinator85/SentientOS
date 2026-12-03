"""Replay a frozen correct-subset application cohort from private receipts.

CPU-only. Emits an aggregate-only verification report and does not invoke a
model or retain task seeds, prompts, answers, relation values, or private paths.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


OUTCOMES = ("correct", "incorrect", "abstained")
ARMS = ("application_instruction_omitted", "application_instruction_present")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(*, cohort_root: Path, cycles_root: Path, journal_root: Path,
        source_repo: Path) -> dict[str, Any]:
    source_repo = source_repo.resolve(strict=True)
    sys.path.insert(0, str(source_repo))
    from work.negative_guidance_intervention import digest
    from work.score_correct_subset_application_pair import prepare, score_run
    from work.summarize_rootless_history_campaign_calibration import _read_json

    cohort_root = cohort_root.resolve(strict=True)
    cycles_root = cycles_root.resolve(strict=True)
    journal_root = journal_root.resolve(strict=True)
    index_path = cohort_root / "run-index-v2.json"
    manifest_path = cohort_root / "frozen-cohort-v2.json"
    summary_path = cohort_root / "cohort-summary-v2.json"
    index, manifest, saved_summary = (
        _read_json(index_path), _read_json(manifest_path),
        _read_json(summary_path))
    if (index.get("schema_version") !=
            "sentientos.correct_subset_application_run_index:v1"
            or index.get("cohort_complete") is not True
            or index.get("failed_pair") is not None
            or index.get("inference_performed") is not True
            or manifest.get("inference_performed") is not False
            or manifest.get("authority") is not False
            or saved_summary.get("gpu_testing_complete") is not True):
        raise ValueError("application_cohort_v2_completion_binding_invalid")
    manifest_core = {key: value for key, value in manifest.items()
        if key != "manifest_digest"}
    if (manifest.get("manifest_digest") != digest(manifest_core)
            or index.get("cohort_manifest_digest") != manifest.get("manifest_digest")
            or saved_summary.get("cohort_manifest_digest")
                != manifest.get("manifest_digest")):
        raise ValueError("application_cohort_v2_manifest_binding_invalid")
    summary_core = {key: value for key, value in saved_summary.items()
        if key != "summary_digest"}
    if saved_summary.get("summary_digest") != digest(summary_core):
        raise ValueError("application_cohort_v2_summary_digest_mismatch")
    pairs = index.get("completed_pairs")
    frozen_pairs = manifest.get("pairs")
    if (not isinstance(pairs, list) or not pairs
            or not isinstance(frozen_pairs, list)
            or len(pairs) != saved_summary.get("completed_pair_count")
            or len(pairs) != len(frozen_pairs)):
        raise ValueError("application_cohort_v2_pair_roster_mismatch")
    frozen_by_seed = {row.get("seed"): row for row in frozen_pairs
        if isinstance(row, Mapping)}
    if (len(frozen_by_seed) != len(frozen_pairs)
            or set(frozen_by_seed) != {row.get("seed") for row in pairs}):
        raise ValueError("application_cohort_v2_frozen_pair_roster_mismatch")

    seen_seeds: set[int] = set()
    seen_runs: set[str] = set()
    totals = {arm: Counter({outcome: 0 for outcome in OUTCOMES}) for arm in ARMS}
    transitions = {before: Counter({after: 0 for after in OUTCOMES})
        for before in OUTCOMES}
    pair_directions = Counter({"negative": 0, "tie": 0, "positive": 0})
    deltas: list[int] = []
    score_bindings: list[dict[str, str]] = []
    receipt_digests: list[str] = []
    for pair in pairs:
        seed, run_id = pair.get("seed"), pair.get("run_id")
        if (type(seed) is not int or seed in seen_seeds
                or not isinstance(run_id, str)
                or re.fullmatch(r"rootless-cognition-cycle-[0-9a-f]{20}",
                    run_id) is None or run_id in seen_runs
                or pair.get("model_unloaded") is not True):
            raise ValueError("application_cohort_v2_pair_identity_invalid")
        seen_seeds.add(seed)
        seen_runs.add(run_id)
        preview_path = cohort_root / f"preview-seed-{seed}.json"
        verification_path = cohort_root / f"verification-seed-{seed}.json"
        analysis_path = cohort_root / f"analysis-plan-seed-{seed}.json"
        saved_score_path = cohort_root / f"validated-score-seed-{seed}.json"
        frozen_pair = frozen_by_seed[seed]
        if (pair.get("analysis_plan_digest") !=
                frozen_pair.get("analysis_plan_digest")
                or frozen_pair.get("preview_file") != preview_path.name
                or frozen_pair.get("verification_file") != verification_path.name
                or frozen_pair.get("analysis_plan_file") != analysis_path.name
                or pair.get("score_file") != saved_score_path.name):
            raise ValueError("application_cohort_v2_pair_artifact_binding_invalid")
        preview = _read_json(preview_path)
        if preview.get("task_digest") != frozen_pair.get("task_digest"):
            raise ValueError("application_cohort_v2_pair_task_binding_invalid")
        source_cycle = cycles_root / preview["cycle_root_id"]
        prepared = prepare(preview_path, verification_path, source_cycle,
            journal_root, analysis_path)
        replayed = score_run(prepared, cycles_root / run_id)
        saved_score = _read_json(saved_score_path)
        if (replayed != saved_score
                or replayed.get("score_digest") != pair.get("score_digest")
                or replayed.get("run_id") != run_id
                or replayed.get("application_instruction_present_minus_omitted_correct_count")
                    != pair.get("correct_count_delta_present_minus_omitted")):
            raise ValueError("application_cohort_v2_receipt_replay_mismatch")
        score_bindings.append({"score_digest": replayed["score_digest"],
            "artifact_sha256": _sha256(saved_score_path)})
        for arm in ARMS:
            counts = replayed["by_arm"][arm]["outcome_counts"]
            if set(counts) != set(OUTCOMES):
                raise ValueError("application_cohort_v2_score_outcome_shape_invalid")
            totals[arm].update(counts)
            receipt_digests.append(replayed["by_arm"][arm]["receipt_digest"])
        matrix = replayed["omitted_to_present_outcome_transitions"]
        for before in OUTCOMES:
            if set(matrix[before]) != set(OUTCOMES):
                raise ValueError("application_cohort_v2_transition_shape_invalid")
            transitions[before].update(matrix[before])
        delta = replayed[
            "application_instruction_present_minus_omitted_correct_count"]
        deltas.append(delta)
        pair_directions["positive" if delta > 0 else
            "negative" if delta < 0 else "tie"] += 1

    aggregate = {arm: {outcome: totals[arm][outcome] for outcome in OUTCOMES}
        for arm in ARMS}
    transition_report = {before: {after: transitions[before][after]
        for after in OUTCOMES} for before in OUTCOMES}
    if (aggregate != {arm: {outcome: saved_summary["by_arm"][arm][outcome]
                for outcome in OUTCOMES} for arm in ARMS}
            or transition_report != saved_summary.get(
                "omitted_to_present_outcome_transitions")
            or dict(pair_directions) != saved_summary.get("pair_delta_distribution")
            or sum(deltas) != saved_summary.get("pair_delta_sum")
            or len(pairs) != 18
            or sum(sum(aggregate[arm].values()) for arm in ARMS)
                != 2 * len(pairs) * saved_summary.get("probe_count_per_pair")):
        raise ValueError("application_cohort_v2_aggregate_reconciliation_failed")

    semantic = {
        "schema_version": "sentientos.correct_subset_application_receipt_replay:v2",
        "status": "completed_pairs_reproduced_from_governed_receipts",
        "cohort_id_digest": digest({"cohort_id": manifest.get("cohort_id")}),
        "cohort_manifest_digest": manifest.get("manifest_digest"),
        "source_revision": manifest.get("source_revision"),
        "source_summary_digest": saved_summary["summary_digest"],
        "planned_pair_target": len(pairs),
        "completed_pair_count": len(pairs),
        "replayed_pair_count": len(pairs),
        "score_mismatch_count": 0,
        "probe_count_per_pair": saved_summary["probe_count_per_pair"],
        "probe_slots_per_arm": len(pairs) * saved_summary["probe_count_per_pair"],
        "outcome_counts_by_arm": aggregate,
        "answered_counts_by_arm": {arm: aggregate[arm]["correct"]
            + aggregate[arm]["incorrect"] for arm in ARMS},
        "outcome_transitions": transition_report,
        "pair_correct_delta_distribution": dict(pair_directions),
        "pair_correct_delta_sum": sum(deltas),
        "score_bundle_digest": digest(sorted(score_bindings,
            key=lambda row: row["score_digest"])),
        "receipt_bundle_digest": digest(sorted(receipt_digests)),
        "summary_reproduced": True,
        "inference_performed": False,
        "gpu_used_for_verification": False,
        "prompts_or_outputs_retained": False,
        "task_seeds_or_run_ids_retained": False,
        "private_paths_retained": False,
        "learning_established": False,
        "authority": False,
    }
    semantic["verifier_source_sha256"] = _sha256(Path(__file__).resolve())
    return {**semantic, "verification_digest": digest(semantic)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-root", type=Path, required=True)
    parser.add_argument("--cycles-root", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--source-repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.source_repo.resolve(strict=True)))
    from work.rootless_history_boundary_campaign import (
        _persist_or_verify, _require_output_outside,
    )
    _require_output_outside(args.output, [args.cohort_root,
        args.cycles_root, args.journal_root])
    result = verify(cohort_root=args.cohort_root,
        cycles_root=args.cycles_root, journal_root=args.journal_root,
        source_repo=args.source_repo)
    print(_persist_or_verify(result, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
