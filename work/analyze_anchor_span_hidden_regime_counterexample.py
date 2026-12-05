"""Construct a deterministic counterexample to anchor-span generalization.

This is a mathematical illustration, not a model evaluation. Three anchors
fit one exact integer-affine rule, while an unobserved interior bump makes two
in-span projections wrong.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def analyze() -> dict[str, Any]:
    multiplier, offset = 2, 3
    anchors = [95, 111, 127]
    queries = list(range(100, 123, 2))
    bump_inputs = {108, 110}

    def base(x: int) -> int:
        return multiplier * x + offset

    def hidden_rule(x: int) -> int:
        return base(x) + (7 if x in bump_inputs else 0)

    anchor_rows = [{"input": x, "output": hidden_rule(x)} for x in anchors]
    predictions = [base(x) for x in queries]
    expected = [hidden_rule(x) for x in queries]
    rows = [{"input": x, "projected": p, "actual": y,
        "outcome": "correct" if p == y else "wrong"}
        for x, p, y in zip(queries, predictions, expected, strict=True)]
    body: dict[str, Any] = {
        "schema_version": "sentientos.anchor_span_hidden_regime_counterexample:v1",
        "classification": "constructed_mathematical_counterexample_not_model_evaluation",
        "fitted_rule": {"multiplier": multiplier, "offset": offset},
        "anchors": anchor_rows,
        "anchor_fit_exact": all(row["output"] == base(row["input"])
            for row in anchor_rows),
        "closed_anchor_span": [min(anchors), max(anchors)],
        "all_queries_inside_closed_anchor_span": all(
            min(anchors) <= x <= max(anchors) for x in queries),
        "hidden_regime": {
            "description": "Add 7 at two unanchored interior inputs; otherwise use the fitted rule.",
            "inputs": sorted(bump_inputs),
            "additive_offset": 7,
        },
        "query_rows": rows,
        "query_count": len(queries),
        "projected_correct_count": sum(row["outcome"] == "correct" for row in rows),
        "projected_wrong_count": sum(row["outcome"] == "wrong" for row in rows),
        "inference_performed": False,
        "runtime_behavior_changed": False,
        "conclusion": "Exact affine fit at all anchors plus query containment in the anchor span does not guarantee correct projection between anchors.",
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    body["content_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return body


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2, sort_keys=True))
