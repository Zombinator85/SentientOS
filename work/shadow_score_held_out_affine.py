#!/usr/bin/env python3
"""Independent, answer-only shadow scorer for the frozen 12-call replay."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


TASK_FAMILY = "rootless_integer_affine_transfer_source_near_v9"
ORACLE_MULTIPLIER = 2
ORACLE_OFFSET = 1
ARMS = ("history", "derived_history", "sham_history", "empty")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _strict_json(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_unique_object,
        parse_constant=lambda value: (_ for _ in ()).throw(
            ValueError(f"nonstandard JSON constant: {value}")))


def score(run_dir: Path, reference_path: Path) -> dict[str, Any]:
    plan = _strict_json((run_dir / "plan.json").read_text(encoding="utf-8"))
    if plan.get("task_family_id") != TASK_FAMILY:
        raise ValueError("unexpected task family")
    plan_sha256 = hashlib.sha256((run_dir / "plan.json").read_bytes()).hexdigest()
    tier_inputs = {tier: value["probe_inputs"]
        for tier, value in plan["tiers"].items()}
    if set(tier_inputs) != {"near", "middle", "far"}:
        raise ValueError("unexpected tier set")

    seen: set[tuple[str, str]] = set()
    by_tier: dict[str, dict[str, dict[str, int]]] = {
        tier: {} for tier in tier_inputs}
    for index in range(12):
        row = _strict_json((run_dir / "trials" / str(index) / "result.json")
            .read_text(encoding="utf-8"))
        arm, tier = row.get("arm"), row.get("tier")
        identity = (tier, arm)
        if arm not in ARMS or tier not in tier_inputs or identity in seen:
            raise ValueError(f"unexpected or duplicate trial assignment: {identity}")
        if row.get("plan_sha256") != plan_sha256:
            raise ValueError(f"trial {index} is not bound to this plan")
        if row.get("delivered") != row.get("model_output"):
            raise ValueError(f"trial {index} delivered text differs from captured model output")
        parsed = _strict_json(row["model_output"])
        answers = parsed.get("answers") if isinstance(parsed, dict) else None
        probes = tier_inputs[tier]
        if (not isinstance(parsed, dict) or set(parsed) != {"answers"}
                or not isinstance(answers, list) or len(answers) != len(probes)
                or any(answer is not None and type(answer) is not int
                    for answer in answers)):
            raise ValueError(f"trial {index} output violates the registered JSON shape")
        expected = [ORACLE_MULTIPLIER * probe + ORACLE_OFFSET for probe in probes]
        abstained = sum(answer is None for answer in answers)
        exact = sum(answer == target for answer, target in zip(answers, expected))
        answered = len(answers) - abstained
        by_tier[tier][arm] = {
            "denominator": len(answers),
            "exact": exact,
            "answered": answered,
            "abstained": abstained,
            "incorrect": answered - exact,
        }
        seen.add(identity)
    expected_assignments = {(tier, arm) for tier in tier_inputs for arm in ARMS}
    if seen != expected_assignments:
        raise ValueError("the raw replay does not contain exactly one result per arm and tier")

    totals = {arm: {key: sum(by_tier[tier][arm][key] for tier in tier_inputs)
        for key in ("denominator", "exact", "answered", "abstained", "incorrect")}
        for arm in ARMS}
    reference = _strict_json(reference_path.read_text(encoding="utf-8"))
    reference_by_tier = {row["tier"]: row for row in reference["tiers"]}
    reference_keys = {"denominator": "denominator", "exact": "exact",
        "answered": "answered_count", "abstained": "abstained_count",
        "incorrect": "incorrect_count"}
    reference_agreement = all(
        all(by_tier[tier][arm][local_key]
            == reference_by_tier[tier][arm][reference_key]
            for local_key, reference_key in reference_keys.items())
        for tier in tier_inputs for arm in ARMS)
    if reference_agreement is False:
        raise ValueError("independent counts disagree with the project score report")
    return {
        "schema": "sentientos.ordinary_chat_transfer_shadow_score:v1",
        "status": "independently_recomputed_from_raw_model_outputs",
        "task_family_id": TASK_FAMILY,
        "oracle": {"multiplier": ORACLE_MULTIPLIER, "offset": ORACLE_OFFSET,
            "source": "fixed task-family mapping in developmental_model_replacement_experiment.py"},
        "plan_sha256": plan_sha256,
        "shadow_scorer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "reference_score_sha256": hashlib.sha256(reference_path.read_bytes()).hexdigest(),
        "reference_score_agreement": reference_agreement,
        "trial_count": len(seen),
        "tiers": by_tier,
        "totals": totals,
        "primary_derived_minus_sham_exact": (
            totals["derived_history"]["exact"] - totals["sham_history"]["exact"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("reference_score", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = score(args.run_dir, args.reference_score)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    print(json.dumps({"output": str(args.output), "trial_count": result["trial_count"],
        "totals": result["totals"],
        "primary_derived_minus_sham_exact": result["primary_derived_minus_sham_exact"]},
        sort_keys=True))


if __name__ == "__main__":
    main()
