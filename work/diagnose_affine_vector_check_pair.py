"""Create an answer-free structural diagnostic for a completed vector-check pair."""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import _objective_score
from sentientos.governed_local_model_invocation import validate_receipt
from work.score_affine_vector_check_pair import (
    CONTROL, TREATMENT, OUTCOMES, classify, digest, prepare, score_run,
)
from work.summarize_rootless_history_campaign_calibration import _read_json
from work.rootless_history_boundary_campaign import _persist_or_verify, _require_output_outside


def _integer_affine_fit(rows: list[dict]) -> str:
    answered = [(row["probe_input"], row["observed_answer"])
        for row in rows if type(row.get("observed_answer")) is int]
    if (len(answered) < 3 or len({x for x, _ in answered}) < 3
            or any(type(x) is not int for x, _ in answered)):
        return "insufficient_answered_inputs"
    ordered = sorted(answered)
    (x1, y1), (x2, y2) = next(((a, b) for a in ordered for b in ordered
        if a[0] != b[0]), (None, None))
    dx = x2 - x1
    dy = y2 - y1
    if dy % dx:
        return "no_single_integer_affine_fit"
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    if all(y == multiplier * x + offset for x, y in ordered):
        return "single_integer_affine_fit"
    return "no_single_integer_affine_fit"


def diagnose(prepared: tuple, run_root: Path, score_report: dict, *,
        schema_version: str = "v2") -> dict:
    if type(schema_version) is not str or schema_version not in {"v1", "v2"}:
        raise ValueError("answer pattern diagnostic schema version invalid")
    plan, preview, task, expected, rejected = prepared
    if not isinstance(score_report, dict):
        raise ValueError("answer pattern score report invalid")
    score_body = {key: value for key, value in score_report.items()
        if key != "score_digest"}
    if (score_report.get("score_digest") != digest(score_body)
            or score_report.get("run_id") != run_root.name
            or score_report.get("analysis_plan_digest") !=
                plan["analysis_plan_digest"]
            or score_report.get("probe_count") != len(expected)
            or not isinstance(score_report.get("by_arm"), dict)):
        raise ValueError("answer pattern score report binding invalid")
    probes = task.specification()["probe_inputs"]
    arms = {CONTROL: {}, TREATMENT: {}}
    predictions: dict[str, list[int | None]] = {}
    prompt_digests = {value.removeprefix("sha256:"): arm
        for arm, value in preview["invocation_prompt_digests"].items()}
    for path in sorted((run_root / "inference-custody/receipts").glob("*.json")):
        receipt = _read_json(path)
        request = receipt["request"]
        linkage = request.get("linkage") or {}
        session = linkage.get("rootless_experimental_session") or {}
        arm = prompt_digests.get(request.get("prompt_digest"))
        if session.get("run_id") != run_root.name:
            if arm in arms:
                raise ValueError(
                    "answer pattern frozen prompt receipt is bound to another run")
            continue  # A seeded checkpoint can contain other runs' receipts.
        if arm not in arms:
            raise ValueError("answer pattern run contains an unexpected receipt")
        if arm in predictions:
            raise ValueError("answer pattern arm has multiple receipts")
        valid, _reasons = validate_receipt(receipt)
        arm_score = score_report["by_arm"].get(arm)
        if (not valid or not isinstance(arm_score, dict)
                or receipt.get("receipt_digest") != arm_score.get("receipt_digest")
                or request.get("request_digest") != arm_score.get("request_digest")):
            raise ValueError("answer pattern receipt differs from validated score")
        objective = _objective_score({"task": task.specification(),
            "task_descriptor": task.public_descriptor(),
            "plan_digest": request["upstream_evidence"]["objective_task_plan_digest"]},
            receipt["output_text"], receipt["output_digest"])
        if objective.get("score_digest") != arm_score.get("objective_score_digest"):
            raise ValueError("answer pattern objective score differs from validated score")
        rows = objective["probe_results"]
        if len(rows) != score_report["probe_count"]:
            raise ValueError("answer pattern row count differs from frozen probe count")
        if [row.get("probe_input") for row in rows] != probes:
            raise ValueError("answer pattern rows are not aligned to the frozen probes")
        labels, _summary = classify(objective, expected, rejected, probes)
        answers = [row["observed_answer"] for row in rows]
        predictions[arm] = answers
        integer_answers = [(row["probe_input"], row["observed_answer"])
            for row in rows if type(row.get("observed_answer")) is int]
        input_copy_indexes = [index for index, (probe, answer) in enumerate(
            zip(probes, answers, strict=True))
            if type(answer) is int and answer == probe]
        arm_summary = {
            "answered_count": len(integer_answers),
            "distinct_integer_answer_count": len({answer for _, answer in integer_answers}),
            "input_copy_match_count": sum(x == y for x, y in integer_answers),
            "integer_affine_fit_status": _integer_affine_fit(rows),
            "request_digest": request["request_digest"],
            "receipt_digest": receipt["receipt_digest"],
        }
        if schema_version == "v2":
            copy_labels = Counter(labels[index] for index in input_copy_indexes)
            arm_summary.update({
                "input_copy_match_rate_basis_points": (
                    len(input_copy_indexes) * 10_000 // len(integer_answers)
                    if integer_answers else None),
                "input_copy_match_counts_by_outcome": {
                    outcome: copy_labels[outcome] for outcome in OUTCOMES},
                "input_copy_also_matches_rejected_prediction_count": sum(
                    answers[index] == rejected[index]
                    for index in input_copy_indexes),
                "input_copy_also_correct_count": sum(
                    labels[index] == "correct" for index in input_copy_indexes),
                "complete_vector_copies_inputs": (
                    len(input_copy_indexes) == len(probes)
                    and len(integer_answers) == len(probes)),
            })
        arms[arm] = arm_summary
    if set(predictions) != {CONTROL, TREATMENT}:
        raise ValueError("completed pair does not contain exactly both frozen prompts")
    if any(len(predictions[arm]) != score_report["probe_count"] for arm in predictions):
        raise ValueError("prediction vector length differs from frozen probe count")
    unchanged = sum(a == b for a, b in zip(
        predictions[CONTROL], predictions[TREATMENT], strict=True))
    return {
        "schema_version": (
            "sentientos.affine_vector_check_answer_pattern_diagnostic:" + schema_version),
        "run_id": score_report["run_id"],
        "score_digest": score_report["score_digest"],
        "analysis_plan_digest": score_report["analysis_plan_digest"],
        "preflight_pair_digest": preview["pair_preview_digest"],
        "probe_count": score_report["probe_count"],
        "by_arm": arms,
        "paired_predictions": {
            "same_answer_on_same_probe_count": unchanged,
            "changed_answer_on_same_probe_count": score_report["probe_count"] - unchanged,
        },
        "privacy_posture": "No prompts or answer values are retained.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("preview", "source-cycle", "journal-root", "run-root",
            "frozen-plan", "score", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--verify-existing", action="store_true")
    parser.add_argument("--diagnostic-schema-version", choices=("v1", "v2"),
        default="v2", help="Use v1 to reproduce archived diagnostics exactly")
    args = parser.parse_args()
    _require_output_outside(args.output,
        [args.source_cycle, args.journal_root, args.run_root])
    prepared = prepare(args.preview, args.source_cycle, args.journal_root)
    plan = prepared[0]
    if _read_json(args.frozen_plan) != plan:
        raise ValueError("frozen analysis plan reconstruction mismatch")
    score_report = score_run(prepared, args.run_root)
    if _read_json(args.score) != score_report:
        raise ValueError("independent score artifact does not match completed run")
    report = diagnose(prepared, args.run_root, score_report,
        schema_version=args.diagnostic_schema_version)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
