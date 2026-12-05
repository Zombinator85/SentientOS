"""Replay an interior-shift counterexample through the CPU shadow gate.

This public synthetic analysis verifies task-local anchors through the
existing oracle-backed evidence path, then calls the current count-only gate.
It performs no model inference and changes no resident behavior.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.task_local_anchor_evidence import (
    build_task_local_anchor_evidence,
    verify_task_local_anchor_evidence,
)
from work.task_local_relation_applicability_gate import (
    assess_verified_task_local_applicability,
)


@dataclass(frozen=True)
class InteriorShiftFixture:
    multiplier: int = 2
    offset: int = 1
    probe_inputs: tuple[int, ...] = (1, 2, 3, 5, 6, 7)
    point_offsets: tuple[tuple[int, int], ...] = ((2, 7), (6, 7))
    commitment_nonce: str = "a" * 64
    response_contract_version: int = 1

    def specification(self) -> dict[str, Any]:
        return {
            "schema_version": "sentientos.interior_shift_fixture:v1",
            "multiplier": self.multiplier,
            "offset": self.offset,
            "probe_inputs": list(self.probe_inputs),
            "point_offsets": [list(pair) for pair in self.point_offsets],
            "oracle_scope": "constructed_synthetic_counterexample",
        }

    def public_descriptor(self) -> dict[str, Any]:
        return {
            "task_digest": digest({
                "schema_version": "sentientos.objective_task_commitment:v1",
                "task": self.specification(),
                "nonce": self.commitment_nonce,
            }),
            "task_digest_posture": "salted_private_oracle_commitment:v1",
            "probe_inputs": list(self.probe_inputs),
        }

    def output_for(self, value: int) -> int:
        return (self.multiplier * value + self.offset
            + sum(delta for point, delta in self.point_offsets
                if point == value))


def analyze() -> dict[str, Any]:
    history = ((-5, -9), (-4, -7), (-3, -5))
    anchors = (0, 4, 8)
    queries = (1, 2, 3, 5, 6, 7)
    relation = (2, 1)
    task = InteriorShiftFixture()

    envelope = build_task_local_anchor_evidence(task=task,
        anchor_inputs=anchors, history_positive_pairs=history)
    verified = verify_task_local_anchor_evidence(envelope=envelope,
        task=task, history_positive_pairs=history)
    history_digest = digest({"synthetic_history_positive_pairs": history})
    candidate_digest = digest({"predeclared_fixture_relation": relation})
    decision = assess_verified_task_local_applicability(
        candidate_relation=relation,
        history_positive_pairs=history,
        history_evidence_verified=True,
        history_evidence_digest=history_digest,
        candidate_source_digest=candidate_digest,
        candidate_source_kind="predeclared_fixture_relation",
        task_anchor_evidence=verified)

    predicted = [relation[0] * value + relation[1] for value in queries]
    actual = [task.output_for(value) for value in queries]
    rows = [{
        "input": value,
        "projected": prediction,
        "actual": expected,
        "outcome": "correct" if prediction == expected else "wrong",
    } for value, prediction, expected in zip(
        queries, predicted, actual, strict=True)]
    return {
        "schema_version": "sentientos.anchor_span_interior_shift_gate_replay:v1",
        "classification": "constructed_cpu_gate_replay_not_model_evaluation",
        "history": [{"input": x, "output": y} for x, y in history],
        "task_local_anchors": envelope["anchor_examples"],
        "anchor_verification_posture": verified.verification_posture,
        "queries": list(queries),
        "all_queries_inside_closed_anchor_span": all(
            min(anchors) <= value <= max(anchors) for value in queries),
        "gate_decision": decision,
        "query_outcomes": rows,
        "projected_correct_count": sum(
            row["outcome"] == "correct" for row in rows),
        "projected_wrong_count": sum(
            row["outcome"] == "wrong" for row in rows),
        "model_inference": False,
        "runtime_behavior_changed": False,
        "authority": False,
        "interpretation": (
            "The oracle-verified anchors and the candidate fit exactly, so "
            "the current shadow gate passes. Its finite-evidence decision "
            "does not test unobserved interior query outputs; the projected "
            "vector is wrong at the two perturbed inputs."),
    }


if __name__ == "__main__":
    print(json.dumps(analyze(), indent=2, sort_keys=True))
