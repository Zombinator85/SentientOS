"""Score a deterministic, span-gated anchor projection against a frozen cohort.

This is a post-hoc shadow analysis. It verifies the frozen plan and receipts
before opening the scoring key, fits only the verified task-local anchors, and
publishes aggregate counts and digests. Projected values are never returned,
sent to a model, or used to change runtime behavior.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.score_task_local_anchor_hermes_cohort import (
    ARMS,
    _canonical_digest,
    _read_json,
    _score,
    _task_from_key,
    _verify_complete_run,
    _verify_key,
    _verify_plan,
)
from work.score_task_local_applicability_response import _parse_response
from work.task_local_anchor_evidence import verify_task_local_anchor_evidence


def _fit_integer_affine(examples: object) -> tuple[int, int] | None:
    if not isinstance(examples, list) or len(examples) < 3:
        return None
    pairs: list[tuple[int, int]] = []
    for row in examples:
        if (not isinstance(row, dict)
                or type(row.get("input")) is not int
                or type(row.get("output")) is not int):
            return None
        pairs.append((row["input"], row["output"]))
    if len({x for x, _ in pairs}) < 3:
        return None
    ordered = sorted(pairs)
    x1, y1 = ordered[0]
    second = next(((x, y) for x, y in ordered[1:] if x != x1), None)
    if second is None:
        return None
    x2, y2 = second
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 or dy % dx:
        return None
    multiplier = dy // dx
    offset = y1 - multiplier * x1
    if any(y != multiplier * x + offset for x, y in ordered):
        return None
    return multiplier, offset


def analyze(*, plan: dict[str, Any], receipts: list[dict[str, Any]],
        material_by_pair: dict[str, Any], plan_digest: str,
        source_score: dict[str, Any],
        supersedes_analysis_digest: str | None = None) -> dict[str, Any]:
    recomputed_score = _score(plan=plan, receipts=receipts,
        material_by_pair=material_by_pair, plan_digest=plan_digest)
    if (source_score.get("plan_digest") != plan_digest
            or source_score.get("score_digest") != _canonical_digest({
                key: value for key, value in source_score.items()
                if key != "score_digest"})
            or any(source_score.get(key) != value
                for key, value in recomputed_score.items()
                if key != "score_digest")):
        raise ValueError("anchor_shadow_source_score_replay_mismatch")
    receipt_by_pair_arm: dict[tuple[str, str], dict[str, Any]] = {}
    for receipt in receipts:
        upstream = receipt["request"]["upstream_evidence"]
        receipt_by_pair_arm[(upstream["pair_id"], upstream["arm"])] = receipt

    by_stratum: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "task_count": 0, "projected_task_count": 0,
        "withheld_task_count": 0, "projected_probe_count": 0,
        "projected_correct_count": 0, "projected_wrong_count": 0,
        "raw_outcomes": {arm: Counter() for arm in ARMS},
        "raw_to_shadow": {arm: Counter() for arm in ARMS},
    })
    task_diagnostics: list[dict[str, Any]] = []

    for row in plan["task_pairs"]:
        pair_id = row["pair_id"]
        stratum = row["stratum"]
        material = material_by_pair.get(pair_id)
        if not isinstance(material, dict):
            raise ValueError("anchor_shadow_pair_key_missing")
        task = _task_from_key(material)
        history = [tuple(pair) for pair in material.get(
            "history_positive_pairs", [])]
        envelope = material.get("anchor_envelope")
        verified = verify_task_local_anchor_evidence(
            envelope=envelope, task=task,
            history_positive_pairs=history)
        if (verified.verification_posture
                != "recomputed_from_salted_objective_task_oracle"
                or verified.evidence_digest != row["anchor_evidence_digest"]
                or list(envelope.get("anchor_examples", []))
                    != row["anchor_examples"]):
            raise ValueError("anchor_shadow_verified_evidence_mismatch")

        fit = _fit_integer_affine(row["anchor_examples"])
        query_inputs = row["query_inputs"]
        anchor_inputs = [example["input"] for example in row["anchor_examples"]]
        span_min, span_max = min(anchor_inputs), max(anchor_inputs)
        span_covered = all(span_min <= value <= span_max
            for value in query_inputs)
        if fit is None:
            posture = "withheld_anchor_relation_not_exact_integer_affine"
            projected: list[int] = []
        elif not span_covered:
            posture = "withheld_query_outside_anchor_span"
            projected = []
        else:
            posture = "projected_anchor_fit_within_anchor_span"
            multiplier, offset = fit
            projected = [multiplier * value + offset for value in query_inputs]

        expected = [task.output_for(value) for value in query_inputs]
        if projected:
            correct = sum(value == target for value, target in
                zip(projected, expected, strict=True))
            wrong = len(projected) - correct
        else:
            correct = wrong = 0
        stratum_row = by_stratum[stratum]
        stratum_row["task_count"] += 1
        if projected:
            stratum_row["projected_task_count"] += 1
            stratum_row["projected_probe_count"] += len(projected)
            stratum_row["projected_correct_count"] += correct
            stratum_row["projected_wrong_count"] += wrong
        else:
            stratum_row["withheld_task_count"] += 1

        shadow_labels = (["withheld"] * len(query_inputs) if not projected else [
            "correct" if prediction == target else "wrong"
            for prediction, target in zip(projected, expected, strict=True)])
        for arm in ARMS:
            receipt = receipt_by_pair_arm[(pair_id, arm)]
            try:
                _relation, answers = _parse_response(
                    receipt.get("output_text"), probe_inputs=query_inputs)
                valid = True
            except (ValueError, TypeError):
                answers = tuple(None for _ in query_inputs)
                valid = False
            raw_labels: list[str] = []
            raw_labels: list[str] = []
            for answer, target in zip(answers, expected, strict=True):
                label = ("invalid_response" if not valid else
                    "abstained" if answer is None else
                    "correct" if answer == target else "wrong")
                raw_labels.append(label)
                stratum_row["raw_outcomes"][arm][label] += 1
            if len(raw_labels) != len(query_inputs):
                raise ValueError("anchor_shadow_raw_outcome_count_invalid")
            for raw_label, shadow_label in zip(raw_labels, shadow_labels,
                    strict=True):
                stratum_row["raw_to_shadow"][arm][
                    f"{raw_label}_to_{shadow_label}"] += 1

        task_diagnostics.append({
            "pair_id": pair_id,
            "stratum": stratum,
            "posture": posture,
            "query_count": len(query_inputs),
            "projected_correct_count": correct,
            "projected_wrong_count": wrong,
        })

    for row in by_stratum.values():
        row["raw_outcomes"] = {arm: dict(row["raw_outcomes"][arm])
            for arm in ARMS}
        row["raw_to_shadow"] = {arm: dict(row["raw_to_shadow"][arm])
            for arm in ARMS}

    task_diagnostics.sort(key=lambda item: item["pair_id"])
    body = {
        "schema_version": "sentientos.task_local_anchor_shadow_gate_analysis:v2",
        "plan_digest": plan_digest,
        "source_score_digest": source_score["score_digest"],
        "gate": {
            "minimum_distinct_verified_anchor_inputs": 3,
            "all_anchors_must_fit_one_exact_integer_affine_relation": True,
            "require_every_query_inside_closed_anchor_input_span": True,
            "withhold_entire_task_vector_if_gate_fails": True,
        },
        "task_count": len(task_diagnostics),
        "projected_task_count": sum(
            row["projected_task_count"] for row in by_stratum.values()),
        "withheld_task_count": sum(
            row["withheld_task_count"] for row in by_stratum.values()),
        "projected_probe_count": sum(
            row["projected_probe_count"] for row in by_stratum.values()),
        "projected_correct_count": sum(
            row["projected_correct_count"] for row in by_stratum.values()),
        "projected_wrong_count": sum(
            row["projected_wrong_count"] for row in by_stratum.values()),
        "by_stratum": {key: by_stratum[key]
            for key in sorted(by_stratum)},
        "task_diagnostic_digest": digest(task_diagnostics),
        "projected_values_retained": False,
        "raw_responses_retained": False,
        "projected_outputs_sent_to_model": False,
        "runtime_behavior_changed": False,
        "inference_performed_by_analysis": False,
        "learning_established": False,
        "authority": False,
        "limits": [
            "descriptive post-hoc analysis of one synthetic cohort",
            "anchors were verified against the private task oracle",
            "span coverage does not rule out an unobserved regime change between anchors",
            "not evidence of real-model arithmetic or production applicability",
        ],
    }
    if supersedes_analysis_digest is not None:
        if (not isinstance(supersedes_analysis_digest, str)
                or len(supersedes_analysis_digest) != 71
                or not supersedes_analysis_digest.startswith("sha256:")
                or any(char not in "0123456789abcdef"
                    for char in supersedes_analysis_digest[7:])):
            raise ValueError("anchor_shadow_superseded_digest_invalid")
        body["supersedes_analysis_digest"] = supersedes_analysis_digest
    return {**body, "analysis_digest": _canonical_digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--private-key", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--experiment-root", type=Path, required=True)
    parser.add_argument("--source-score", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--supersedes-analysis-digest")
    args = parser.parse_args()
    root = args.repository_root.resolve(strict=True)
    plan_path = Path(os.path.abspath(args.plan)).resolve(strict=True)
    if root == plan_path or root in plan_path.parents:
        raise ValueError("anchor_shadow_private_plan_outside_repository_required")
    plan = _read_json(plan_path)
    plan_digest = _verify_plan(plan, root)
    receipts = _verify_complete_run(plan=plan, plan_digest=plan_digest,
        experiment_root=args.experiment_root.resolve(strict=True))
    key = _read_json(args.private_key)
    material = _verify_key(key, plan_digest=plan_digest,
        key_path=args.private_key, repository_root=root)
    if set(material) != {row["pair_id"] for row in plan["task_pairs"]}:
        raise ValueError("anchor_shadow_key_roster_invalid")
    source_score = _read_json(args.source_score)
    report = analyze(plan=plan, receipts=receipts,
        material_by_pair=material, plan_digest=plan_digest,
        source_score=source_score,
        supersedes_analysis_digest=args.supersedes_analysis_digest)
    report.pop("analysis_digest", None)
    report["analysis_implementation"] = {
        "script_source_digest": "sha256:" + hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "source_revision_posture": "script_digest_bound",
    }
    report["analysis_digest"] = _canonical_digest({
        key: value for key, value in report.items()
        if key != "analysis_digest"})
    output = Path(os.path.abspath(args.output))
    if output == args.experiment_root or args.experiment_root.resolve() in output.parents:
        raise ValueError("anchor_shadow_output_must_be_outside_private_workspace")
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(report, sort_keys=True, indent=2,
        ensure_ascii=True, allow_nan=False) + "\n"
    descriptor = os.open(output,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o644)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"analysis_path": str(output),
        "analysis_digest": report["analysis_digest"],
        "authority": False, "learning_established": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
