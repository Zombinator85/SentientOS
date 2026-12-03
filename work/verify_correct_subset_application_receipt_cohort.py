"""Replay completed correct-subset application pair scores from stored receipts.

CPU-only. This verifies existing runs and never starts a model or retains answer
values, prompts, outputs, or private filesystem paths in the resulting report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.rootless_history_boundary_campaign import (
    _persist_or_verify, _require_output_outside,
)
from work.score_correct_subset_application_pair import (
    OMITTED, PRESENT, prepare, score_run,
)
from work.summarize_correct_subset_application_cohort import summarize
from work.summarize_rootless_history_campaign_calibration import _read_json


_SCORE_FILE = re.compile(
    r"correct_subset_application_pair_score_seed_(\d+)_20261202"
    r"(_run_v\d+)?\.json\Z")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_cohort(*, score_root: Path, cycle_root: Path, journal_root: Path,
        readiness_path: Path, protocol_root: Path | None = None,
        expected_summary_path: Path | None = None
        ) -> dict[str, Any]:
    readiness = _read_json(readiness_path)
    score_paths = sorted(score_root.glob(
        "correct_subset_application_pair_score_seed_*.json"))
    if not score_paths:
        raise ValueError("receipt_replay_score_reports_missing")

    score_file_bindings = []
    receipt_digests: list[str] = []
    preflight_bindings = []
    answer_comparison = Counter()
    arm_outcomes = {PRESENT: Counter(), OMITTED: Counter()}
    replayed_score_digests = []
    report_digests = []
    seen_run_ids: set[str] = set()
    for score_path in score_paths:
        match = _SCORE_FILE.fullmatch(score_path.name)
        if match is None:
            raise ValueError("receipt_replay_score_filename_invalid")
        seed, version_suffix = match.group(1), match.group(2) or ""
        saved = _read_json(score_path)
        saved_schema = saved.get("schema_version")
        if (saved_schema not in {
                    "sentientos.correct_subset_application_pair_score:v1",
                    "sentientos.correct_subset_application_pair_score:v2"}
                or saved.get("score_digest") != digest({
                    key: value for key, value in saved.items()
                    if key != "score_digest"})
                or not isinstance(saved.get("run_id"), str)
                or saved["run_id"] in seen_run_ids):
            raise ValueError("receipt_replay_saved_score_binding_invalid")
        seen_run_ids.add(saved["run_id"])

        stem = (f"correct_subset_application_{{kind}}_seed_{seed}_20261202"
            f"{version_suffix}.json")
        preview_path = score_root / stem.format(kind="prompt_preview")
        verification_path = score_root / stem.format(
            kind="prompt_preview_verification")
        analysis_path = score_root / stem.format(kind="analysis_plan")
        if not analysis_path.is_file():
            analysis_path = (protocol_root or Path(__file__).resolve().parent) / stem.format(
                kind="analysis_plan")
        preview = _read_json(preview_path)
        source_cycle = cycle_root / preview["cycle_root_id"]
        run_root = cycle_root / saved["run_id"]
        prepared = prepare(preview_path, verification_path, source_cycle,
            journal_root, analysis_path)
        replayed = score_run(prepared, run_root)

        saved_core = {key: value for key, value in saved.items()
            if key not in {"schema_version", "score_digest"}}
        excluded_replay_fields = {"schema_version", "score_digest"}
        if saved_schema == "sentientos.correct_subset_application_pair_score:v1":
            excluded_replay_fields.add("incorrect_to_incorrect_answer_comparison")
        replayed_core = {key: value for key, value in replayed.items()
            if key not in excluded_replay_fields}
        if saved_core != replayed_core:
            raise ValueError("receipt_replay_saved_score_mismatch")

        for arm in (PRESENT, OMITTED):
            arm_outcomes[arm].update(
                replayed["by_arm"][arm]["outcome_counts"])
            receipt_digests.append(
                replayed["by_arm"][arm]["receipt_digest"])
        answer_comparison.update(replayed[
            "incorrect_to_incorrect_answer_comparison"])
        replayed_score_digests.append(replayed["score_digest"])
        report_digests.append(saved["score_digest"])
        score_file_bindings.append({
            "artifact_sha256": _sha256(score_path.read_bytes()),
            "score_digest": saved["score_digest"],
        })
        preflight_bindings.append({
            "owner_pair_preview_digest": saved["owner_pair_preview_digest"],
            "preflight_report_digest": saved["preflight_report_digest"],
            "analysis_plan_digest": saved["analysis_plan_digest"],
        })

    rebuilt_summary = summarize(score_root, readiness_path,
        protocol_root=protocol_root, artifact_root=score_root)
    expected_summary_matches = None
    expected_summary_digest = None
    if expected_summary_path is not None:
        expected_summary = _read_json(expected_summary_path)
        expected_summary_matches = rebuilt_summary == expected_summary
        expected_summary_digest = expected_summary.get("summary_digest")
        if not expected_summary_matches:
            raise ValueError("receipt_replay_cohort_summary_mismatch")

    semantic = {
        "schema_version":
            "sentientos.correct_subset_application_receipt_replay:v1",
        "status": "completed_pairs_reproduced_from_governed_receipts",
        "completed_pair_count": len(score_paths),
        "reproduced_pair_count": len(replayed_score_digests),
        "score_mismatch_count": 0,
        "planned_pair_target": readiness["planned_valid_pair_target"],
        "ready_unrun_pair_count": readiness[
            "additional_verified_ready_pair_count"],
        "cohort_complete": (len(score_paths) ==
            readiness["planned_valid_pair_target"]),
        "outcome_counts_by_arm": {
            arm: {label: arm_outcomes[arm][label]
                for label in ("correct", "incorrect", "abstained")}
            for arm in (PRESENT, OMITTED)},
        "both_incorrect_answer_comparison": {
            "probe_count": answer_comparison["paired_incorrect_count"],
            "same_wrong_answer_count": answer_comparison[
                "same_wrong_answer_count"],
            "different_wrong_answer_count": answer_comparison[
                "changed_wrong_answer_count"],
            "answer_values_retained": False,
            "same_answer_proves_rejected_rule_repetition": False,
        },
        "score_report_bundle_digest": digest(sorted(score_file_bindings,
            key=lambda row: row["artifact_sha256"])),
        "receipt_digest_bundle_digest": digest(sorted(receipt_digests)),
        "replayed_score_digest_bundle_digest": digest(sorted(
            replayed_score_digests)),
        "preflight_binding_bundle_digest": digest(sorted(preflight_bindings,
            key=lambda row: row["analysis_plan_digest"])),
        "expected_summary_reproduced": expected_summary_matches,
        "expected_summary_digest": expected_summary_digest,
        "scorer_source_sha256": _sha256(Path(__file__).with_name(
            "score_correct_subset_application_pair.py").read_bytes()),
        "verifier_source_sha256": _sha256(Path(__file__).read_bytes()),
        "inference_performed": False,
        "gpu_used": False,
        "prompts_or_outputs_retained": False,
        "private_paths_retained": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "verification_digest": digest(semantic)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score-root", type=Path, required=True)
    parser.add_argument("--cycle-root", type=Path, required=True)
    parser.add_argument("--journal-root", type=Path, required=True)
    parser.add_argument("--readiness", type=Path, required=True)
    parser.add_argument("--protocol-root", type=Path,
        help="directory containing frozen pair analysis plans when outside score-root")
    parser.add_argument("--expected-summary", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    args = parser.parse_args()
    roots = [args.score_root, args.cycle_root, args.journal_root,
        args.readiness]
    if args.protocol_root is not None:
        roots.append(args.protocol_root)
    if args.expected_summary is not None:
        roots.append(args.expected_summary)
    _require_output_outside(args.output, roots)
    report = verify_cohort(score_root=args.score_root,
        cycle_root=args.cycle_root, journal_root=args.journal_root,
        readiness_path=args.readiness,
        protocol_root=args.protocol_root,
        expected_summary_path=args.expected_summary)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
