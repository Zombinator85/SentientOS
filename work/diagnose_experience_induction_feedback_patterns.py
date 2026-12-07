"""Summarize answer-pattern diversity from a receipt-scored feedback run.

The independent scorer is replayed first. The report contains only counts and
digests; it never emits target probes or model answer values.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from work.run_experience_induction_feedback_revision import (
    _CALLS,
    _existing_private,
    _parse_answers,
    score as score_feedback_revision,
)
from work import experience_induction_target_evaluation as target


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _write_private_report(path: Path, report: dict[str, Any]) -> None:
    raw = (json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    if path.is_symlink():
        raise ValueError("feedback_pattern_report_path_invalid")
    if path.exists():
        if (not path.is_file()
                or path.stat().st_mode & 0o077
                or path.read_bytes() != raw):
            raise ValueError("feedback_pattern_existing_report_mismatch")
        return
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def diagnose(*, heldout_root: Path, run_root: Path,
        workspace: Path) -> dict[str, Any]:
    """Replay receipt-bound scoring, then summarize output diversity only."""
    verified = score_feedback_revision(heldout_root=heldout_root,
        run_root=run_root, workspace=workspace)
    run_root = _existing_private(run_root)
    receipt = target._read(run_root / "run-receipt.json")
    scored = target._read(run_root / "score.json")
    request = target._read(heldout_root / "target-request" /
        "target-request.json")
    probes = request.get("task_descriptor", {}).get("probe_inputs")
    if (not isinstance(probes, list) or len(probes) != 12
            or any(type(probe) is not int for probe in probes)):
        raise ValueError("feedback_pattern_probe_binding_invalid")
    run_digest = receipt.get("run_digest")
    score_digest = scored.get("score_digest")
    if (verified.get("score_digest") != score_digest
            or receipt.get("status") !=
                "all_three_feedback_revision_calls_completed"
            or receipt.get("arms") != list(_CALLS)
            or scored.get("run_digest") != run_digest
            or len(receipt.get("calls", [])) != len(_CALLS)):
        raise ValueError("feedback_pattern_score_binding_invalid")

    arm_rows: list[dict[str, Any]] = []
    vectors: list[list[int | None]] = []
    score_rows = {row["arm"]: row for row in verified["arm_results"]}
    for sequence, arm in enumerate(_CALLS, 1):
        receipt_row = receipt["calls"][sequence - 1]
        call = target._read(run_root / f"{sequence:02d}-{arm}-call.json",
            maximum=524_288)
        saved_receipt = call.get("receipt")
        if (not isinstance(saved_receipt, dict)
                or receipt_row.get("sequence") != sequence
                or receipt_row.get("arm") != arm
                or call.get("receipt_id") != receipt_row.get("receipt_id")
                or call.get("receipt_digest") !=
                    receipt_row.get("receipt_digest")
                or call.get("output_digest") != receipt_row.get("output_digest")
                or saved_receipt.get("output_digest") !=
                    receipt_row.get("output_digest")):
            raise ValueError("feedback_pattern_call_binding_invalid")
        answers = _parse_answers(saved_receipt.get("output_text"),
            probe_count=12)
        score_row = score_rows.get(arm)
        if (not isinstance(score_row, dict)
                or score_row.get("answered") != sum(
                    answer is not None for answer in answers)
                or score_row.get("abstained") != sum(
                    answer is None for answer in answers)):
            raise ValueError("feedback_pattern_answer_count_mismatch")
        counts = collections.Counter(answer for answer in answers
            if answer is not None)
        vectors.append(answers)
        arm_rows.append({
            "arm": arm,
            "correct_count": score_row["correct"],
            "answered_count": score_row["answered"],
            "abstained_count": score_row["abstained"],
            "input_copy_count": sum(answer is not None and answer == probe
                for answer, probe in zip(answers, probes)),
            "distinct_answer_count": len(counts),
            "modal_answer_count": max(counts.values(), default=0),
        })

    pairwise = []
    for left_index, left in enumerate(arm_rows):
        for right_index in range(left_index + 1, len(arm_rows)):
            right = arm_rows[right_index]
            pairwise.append({
                "left_arm": left["arm"],
                "right_arm": right["arm"],
                "matching_answer_positions": sum(
                    left_answer == right_answer
                    for left_answer, right_answer in zip(
                        vectors[left_index], vectors[right_index])),
                "identical_answer_vectors": (
                    vectors[left_index] == vectors[right_index]),
            })
    body = {
        "schema_version": "sentientos.experience_induction_feedback_pattern_diagnostic:v2",
        "status": "receipt_verified_posthoc_pattern_diagnostic",
        "run_digest": run_digest,
        "score_digest": score_digest,
        "arms": arm_rows,
        "paired_vector_comparisons": pairwise,
        "interpretation": {
            "answer_values_included": False,
            "answer_vectors_included": False,
            "causal_effect_established": False,
            "model_learning_established": False,
            "candidate_authority": False,
            "resident_integration": False,
        },
    }
    return {**body, "diagnostic_digest": _digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--heldout-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--persist-private-report", action="store_true",
        help="store an answer-free report in the private run directory")
    args = parser.parse_args()
    report = diagnose(heldout_root=args.heldout_root,
        run_root=args.run_root, workspace=args.workspace)
    if args.persist_private_report:
        run_root = _existing_private(args.run_root)
        report_body = {key: value for key, value in report.items()
            if key != "diagnostic_digest"}
        report_body["private_report_path"] = str(run_root /
            "feedback-pattern-diagnostic-v2.json")
        report = {**report_body, "diagnostic_digest": _digest(report_body)}
        _write_private_report(run_root / "feedback-pattern-diagnostic-v2.json",
            report)
    print(json.dumps(report, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
