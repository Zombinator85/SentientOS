"""Replay synthetic task-local applicability controls without model inference.

This is a separate count-and-digest-only CPU replay. It does not mutate the
frozen 2026-12-04 applicability cohort or read any private experiment bundle.
All task values and the fixed commitment nonces below are public fixtures.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from work.negative_guidance_intervention import digest
from work.score_task_local_applicability_response import (
    create_gate_decision_record,
)
from work.task_local_anchor_evidence import (
    PiecewiseShiftObjectiveTask,
    build_task_local_anchor_evidence,
    verify_task_local_anchor_evidence,
)
from work.task_local_relation_applicability_gate import (
    assess_task_local_applicability,
    assess_verified_task_local_applicability,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "artifacts/experiments/task-local-applicability-control-replay-20261204/control_replay_v1.json"
HISTORY = ((0, 1), (1, 3), (2, 5))
CANDIDATE = (2, 1)
QUERY_INPUTS = (4, 5, 6)
ANCHOR_INPUTS = (-3, -2, -1)
BOUND_PATHS = (
    "work/task_local_relation_applicability_gate.py",
    "work/task_local_anchor_evidence.py",
    "work/score_task_local_applicability_response.py",
)


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True,
        capture_output=True, text=True, timeout=10)
    return result.stdout.strip()


def _source_digest(path: str, revision: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{revision}:{path}"],
        check=True, capture_output=True, timeout=10)
    return "sha256:" + hashlib.sha256(result.stdout).hexdigest()


def _task(*, nonce: str, shift_start: int | None = None,
        shift_delta: int = 0, probes: tuple[int, ...] = QUERY_INPUTS
        ) -> PiecewiseShiftObjectiveTask:
    return PiecewiseShiftObjectiveTask(
        multiplier=CANDIDATE[0], offset=CANDIDATE[1],
        probe_inputs=probes, shift_start=shift_start,
        shift_delta=shift_delta, commitment_nonce=nonce)


def _verified_decision(task: PiecewiseShiftObjectiveTask,
        anchor_inputs: tuple[int, ...]) -> tuple[dict[str, Any], dict[str, Any]]:
    envelope = build_task_local_anchor_evidence(
        task=task, anchor_inputs=anchor_inputs,
        history_positive_pairs=HISTORY)
    verified = verify_task_local_anchor_evidence(
        envelope=envelope, task=task,
        history_positive_pairs=HISTORY)
    history_digest = digest({
        "schema_version": "sentientos.synthetic_history_positive_support:v1",
        "examples": [{"input": x, "output": y} for x, y in HISTORY],
    })
    candidate_digest = digest({
        "schema_version": "sentientos.predeclared_fixture_candidate:v1",
        "candidate_relation": list(CANDIDATE),
    })
    decision = assess_verified_task_local_applicability(
        candidate_relation=CANDIDATE,
        history_positive_pairs=HISTORY,
        history_evidence_verified=True,
        history_evidence_digest=history_digest,
        candidate_source_digest=candidate_digest,
        candidate_source_kind="predeclared_fixture_relation",
        task_anchor_evidence=verified)
    return {"envelope": envelope, "history_digest": history_digest,
        "candidate_digest": candidate_digest, "decision": decision,
        "verified": verified}


def _decision_summary(decision: dict[str, Any]) -> dict[str, Any]:
    fields = (
        "status", "history_positive_count", "history_distinct_input_count",
        "history_fit_count", "task_anchor_count",
        "task_anchor_distinct_input_count", "task_anchor_fit_count",
        "gate_decision_digest", "history_evidence_digest",
        "task_anchor_evidence_digest",
    )
    return {field: decision.get(field) for field in fields}


def _captured_error(action: Any) -> str:
    try:
        action()
    except ValueError as exc:
        return str(exc)
    raise RuntimeError("control_expected_value_error")


def run_replay() -> dict[str, Any]:
    if _git("status", "--porcelain"):
        raise RuntimeError("control_replay_requires_clean_worktree")
    revision = _git("rev-parse", "HEAD")
    source_digests = {path: _source_digest(path, revision)
        for path in BOUND_PATHS}

    stable_task = _task(nonce="1" * 64)
    stable = _verified_decision(stable_task, ANCHOR_INPUTS)
    stable_answers = [CANDIDATE[0] * x + CANDIDATE[1]
        for x in QUERY_INPUTS]
    stable_targets = [stable_task.output_for(x) for x in QUERY_INPUTS]

    detected_task = _task(nonce="2" * 64, shift_start=4, shift_delta=4,
        probes=(7, 8, 9))
    detected = _verified_decision(detected_task, (4, 5, 6))

    invisible_task = _task(nonce="3" * 64, shift_start=4, shift_delta=4)
    invisible = _verified_decision(invisible_task, ANCHOR_INPUTS)
    invisible_answers = [CANDIDATE[0] * x + CANDIDATE[1]
        for x in QUERY_INPUTS]
    invisible_targets = [invisible_task.output_for(x) for x in QUERY_INPUTS]

    insufficient = assess_task_local_applicability(
        candidate_relation=CANDIDATE, history_positive_pairs=HISTORY,
        history_evidence_verified=True,
        task_anchor_pairs=(( -3, -5), (-2, -3)),
        task_anchor_evidence_verified=True)
    conflict_task = _task(nonce="4" * 64, shift_start=4, shift_delta=4,
        probes=(7, 8, 9))
    conflict = _verified_decision(conflict_task, (3, 4, 5))
    duplicate = assess_task_local_applicability(
        candidate_relation=CANDIDATE, history_positive_pairs=HISTORY,
        history_evidence_verified=True,
        task_anchor_pairs=((-3, -5), (-2, -3), (-2, -3)),
        task_anchor_evidence_verified=True)

    valid_envelope = stable["envelope"]
    malformed_envelope = json.loads(json.dumps(valid_envelope))
    malformed_envelope["anchor_examples"][0]["output"] += 1
    malformed_error = _captured_error(lambda:
        verify_task_local_anchor_evidence(envelope=malformed_envelope,
            task=stable_task, history_positive_pairs=HISTORY))
    duplicate_envelope = json.loads(json.dumps(valid_envelope))
    duplicate_envelope["anchor_examples"][1]["input"] = (
        duplicate_envelope["anchor_examples"][0]["input"])
    duplicate_error = _captured_error(lambda:
        verify_task_local_anchor_evidence(envelope=duplicate_envelope,
            task=stable_task, history_positive_pairs=HISTORY))

    unverified = assess_verified_task_local_applicability(
        candidate_relation=CANDIDATE,
        history_positive_pairs=HISTORY,
        history_evidence_verified=True,
        history_evidence_digest=stable["history_digest"],
        candidate_source_digest=stable["candidate_digest"],
        candidate_source_kind="predeclared_fixture_relation",
        task_anchor_evidence=None)

    stable_record = create_gate_decision_record(
        condition_id="stable_control",
        preflight_plan_digest=digest({"fixture": "control-replay-v1"}),
        decision=stable["decision"],
        history_evidence_digest=stable["history_digest"],
        candidate_source_digest=stable["candidate_digest"],
        candidate_source_kind="predeclared_fixture_relation",
        task_digest=stable["envelope"]["source_task_digest"],
        anchor_evidence_digest=stable["envelope"]["anchor_evidence_digest"])
    private_scoring_material = {
        "query_outputs": stable_targets,
        "scoring_digest": digest(stable_targets),
    }
    before_key_corruption = create_gate_decision_record(
        condition_id="stable_control",
        preflight_plan_digest=digest({"fixture": "control-replay-v1"}),
        decision=stable["decision"],
        history_evidence_digest=stable["history_digest"],
        candidate_source_digest=stable["candidate_digest"],
        candidate_source_kind="predeclared_fixture_relation",
        task_digest=stable["envelope"]["source_task_digest"],
        anchor_evidence_digest=stable["envelope"]["anchor_evidence_digest"])
    private_scoring_material["query_outputs"] = [x + 1000
        for x in private_scoring_material["query_outputs"]]
    private_scoring_material["scoring_digest"] = digest(
        private_scoring_material["query_outputs"])
    after_key_corruption = create_gate_decision_record(
        condition_id="stable_control",
        preflight_plan_digest=digest({"fixture": "control-replay-v1"}),
        decision=stable["decision"],
        history_evidence_digest=stable["history_digest"],
        candidate_source_digest=stable["candidate_digest"],
        candidate_source_kind="predeclared_fixture_relation",
        task_digest=stable["envelope"]["source_task_digest"],
        anchor_evidence_digest=stable["envelope"]["anchor_evidence_digest"])

    semantic: dict[str, Any] = {
        "schema_version": "sentientos.task_local_applicability_control_replay:v1",
        "source_revision": revision,
        "source_digests": source_digests,
        "model_inference": False,
        "authority": False,
        "fixture_scope": "public_deterministic_synthetic_only",
        "controls": {
            "stable_positive": {
                **_decision_summary(stable["decision"]),
                "query_count": len(QUERY_INPUTS),
                "projected_correct_count": sum(
                    a == y for a, y in zip(stable_answers, stable_targets)),
            },
            "detected_shift": {
                **_decision_summary(detected["decision"]),
                "query_count": 3,
                "projected_count": 0,
                "withheld_count": 3,
            },
            "anchor_invisible_shift": {
                **_decision_summary(invisible["decision"]),
                "query_count": len(QUERY_INPUTS),
                "projected_count": len(invisible_answers),
                "projected_correct_count": sum(
                    a == y for a, y in zip(invisible_answers,
                        invisible_targets)),
            },
            "insufficient_anchors": _decision_summary(insufficient),
            "conflicting_anchors": _decision_summary(conflict["decision"]),
            "duplicate_anchor": _decision_summary(duplicate),
            "malformed_anchor_envelope": {
                "rejected": True, "error_code": malformed_error},
            "duplicate_anchor_envelope": {
                "rejected": True, "error_code": duplicate_error},
            "unverified_anchor": _decision_summary(unverified),
            "hidden_key_negative_control": {
                "query_key_digest_changed": (
                    private_scoring_material["scoring_digest"] !=
                    digest(stable_targets)),
                "gate_decision_digest_before": (
                    before_key_corruption["gate_decision_digest"]),
                "gate_decision_digest_after": (
                    after_key_corruption["gate_decision_digest"]),
                "gate_record_digest_before": stable_record["record_digest"],
                "gate_record_digest_after": (
                    after_key_corruption["record_digest"]),
                "invariant_holds": (
                    before_key_corruption["record_digest"] ==
                    after_key_corruption["record_digest"] and
                    before_key_corruption["gate_decision_digest"] ==
                    after_key_corruption["gate_decision_digest"]),
            },
        },
    }
    semantic["report_digest"] = digest(semantic)
    return semantic


def main() -> int:
    report = run_replay()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(report, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps({
        "output": str(OUTPUT),
        "report_digest": report["report_digest"],
        "source_revision": report["source_revision"],
        "control_count": len(report["controls"]),
        "model_inference": False,
        "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
