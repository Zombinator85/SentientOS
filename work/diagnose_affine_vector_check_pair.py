"""Create an answer-free structural diagnostic for a completed vector-check pair."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import _objective_score
from work.score_affine_vector_check_pair import CONTROL, TREATMENT, prepare, score_run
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


def diagnose(prepared: tuple, run_root: Path, score_report: dict) -> dict:
    _, preview, task, _, _ = prepared
    arms = {CONTROL: {}, TREATMENT: {}}
    predictions: dict[str, list[int | None]] = {}
    prompt_digests = {value.removeprefix("sha256:"): arm
        for arm, value in preview["invocation_prompt_digests"].items()}
    for path in sorted((run_root / "inference-custody/receipts").glob("*.json")):
        receipt = _read_json(path)
        request = receipt["request"]
        arm = prompt_digests.get(request.get("prompt_digest"))
        if arm not in arms:
            continue
        objective = _objective_score({"task": task.specification(),
            "task_descriptor": task.public_descriptor(),
            "plan_digest": request["upstream_evidence"]["objective_task_plan_digest"]},
            receipt["output_text"], receipt["output_digest"])
        rows = objective["probe_results"]
        if len(rows) != score_report["probe_count"]:
            raise ValueError("answer pattern row count differs from frozen probe count")
        if [row.get("probe_input") for row in rows] != task.specification()["probe_inputs"]:
            raise ValueError("answer pattern rows are not aligned to the frozen probes")
        answers = [row["observed_answer"] for row in rows]
        predictions[arm] = answers
        integer_answers = [(row["probe_input"], row["observed_answer"])
            for row in rows if type(row.get("observed_answer")) is int]
        arms[arm] = {
            "answered_count": len(integer_answers),
            "distinct_integer_answer_count": len({answer for _, answer in integer_answers}),
            "input_copy_match_count": sum(x == y for x, y in integer_answers),
            "integer_affine_fit_status": _integer_affine_fit(rows),
            "request_digest": request["request_digest"],
            "receipt_digest": receipt["receipt_digest"],
        }
    if set(predictions) != {CONTROL, TREATMENT}:
        raise ValueError("completed pair does not contain exactly both frozen prompts")
    if any(len(predictions[arm]) != score_report["probe_count"] for arm in predictions):
        raise ValueError("prediction vector length differs from frozen probe count")
    unchanged = sum(a == b for a, b in zip(
        predictions[CONTROL], predictions[TREATMENT], strict=True))
    return {
        "schema_version": "sentientos.affine_vector_check_answer_pattern_diagnostic:v1",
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
    report = diagnose(prepared, args.run_root, score_report)
    print(_persist_or_verify(report, args.output,
        verify_existing=args.verify_existing))


if __name__ == "__main__":
    main()
