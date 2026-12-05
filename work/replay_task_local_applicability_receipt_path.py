"""Replay the receipt-bound task-applicability gate with synthetic fixtures.

The replay exercises receipt validation, frozen request/condition binding,
candidate extraction, and count-only gate recording. It constructs a
receipt-shaped fixture in memory and calls no model backend. Its report keeps
only digests, statuses, and explicit fixture limitations; held-out query
outputs are never opened.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

from sentientos.governed_local_model_invocation import (
    FORBIDDEN_EFFECTS,
    INTERVENTION_PURPOSE,
    LocalModelInvocationReceipt,
    LocalModelInvocationRequest,
    validate_receipt,
)
from sentientos.local_model_authority import digest_payload
from work.negative_guidance_intervention import digest
from work.prepare_task_local_applicability_preflight import (
    prepare_task_local_applicability_preflight,
)
from work.score_task_local_applicability_response import (
    build_task_local_gate_record_from_receipt,
    verify_frozen_task_local_history_evidence,
    verify_task_local_candidate_receipt,
)
from work.task_local_anchor_evidence import (
    PiecewiseShiftObjectiveTask,
    verify_task_local_anchor_evidence,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / (
    "artifacts/experiments/task-local-applicability-receipt-path-replay-"
    "20261205/receipt_path_replay_v1.json")
ANCHOR_NONCES = {
    "stable_control": "a" * 64,
    "detected_shift": "b" * 64,
    "anchor_invisible_shift": "c" * 64,
}
SOURCE_PATHS = (
    "work/prepare_task_local_applicability_preflight.py",
    "work/score_task_local_applicability_response.py",
    "work/task_local_anchor_evidence.py",
    "work/task_local_relation_applicability_gate.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model_authority.py",
)
EXPECTED_STATUS = {
    "stable_control": "candidate_fits_available_evidence_shadow_only",
    "detected_shift": "not_projected_task_anchor_candidate_mismatch",
    "anchor_invisible_shift": "candidate_fits_available_evidence_shadow_only",
}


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


def _make_fixture_receipt(*, prompt: str, plan_digest: str,
        correlation_id: str, response_text: str) -> tuple[
            dict[str, Any], dict[str, Any]]:
    """Construct a self-consistent receipt fixture without a backend call."""
    identity = {
        "provider": "fixture",
        "model": "task-applicability-receipt-shape",
        "fixture_backend_called": False,
    }
    request = LocalModelInvocationRequest(
        purpose=INTERVENTION_PURPOSE,
        prompt=prompt,
        model_id="cpu-replay-fixture",
        authority_map_digest="0" * 64,
        model_artifact_digest=None,
        caller="task_local_applicability_receipt_path_replay",
        lifecycle_phase="experiment",
        correlation_id=correlation_id,
        upstream_evidence={"objective_task_plan_digest": plan_digest},
        active_model_identity=identity,
    )
    receipt = LocalModelInvocationReceipt(
        request=request.to_receipt_request_dict(),
        status="admitted_completed",
        reason_codes=("synthetic_receipt_shape_fixture",),
        output_text=response_text,
        output_digest=digest_payload({"output": response_text}),
        output_size_bytes=len(response_text.encode("utf-8")),
        generation_config={},
        admission_decision_ref="synthetic-fixture-only",
        purpose=INTERVENTION_PURPOSE,
        latency_ms=0,
        output_truncated=False,
        fallback_occurred=False,
        effects={"local_model_inference": True, **FORBIDDEN_EFFECTS},
        observed_at="2026-12-05T12:00:00+00:00",
    )
    payload = receipt.to_dict(include_output=True)
    valid, reasons = validate_receipt(payload)
    if not valid:
        raise ValueError("fixture_receipt_invalid:" + ",".join(reasons))
    return payload, identity


def _captured_error(action: Any) -> str:
    try:
        action()
    except ValueError as exc:
        return str(exc)
    raise RuntimeError("receipt_binding_control_expected_rejection")


def run_replay() -> dict[str, Any]:
    if _git("status", "--porcelain"):
        raise RuntimeError("receipt_path_replay_requires_clean_worktree")
    revision = _git("rev-parse", "HEAD")
    source_digests = {
        path: _source_digest(path, revision) for path in SOURCE_PATHS}
    plan, private_key = prepare_task_local_applicability_preflight(
        source_revision=revision,
        anchor_nonces=ANCHOR_NONCES,
        gate_source_digest=source_digests[
            "work/task_local_relation_applicability_gate.py"],
        scorer_source_digest=source_digests[
            "work/score_task_local_applicability_response.py"],
    )
    plan_digest = plan["preflight_plan_digest"]
    history = verify_frozen_task_local_history_evidence(
        plan=plan,
        expected_plan_digest=plan_digest,
        repository_root=ROOT,
    )
    private_conditions = private_key["conditions"]
    public_conditions = {
        row["condition_id"]: row for row in plan["conditions"]}
    verified_conditions = {item.condition_id: item
        for item in history.conditions}
    results: dict[str, Any] = {}
    binding_rejection: str | None = None

    for condition_id in plan["condition_order"]:
        public = public_conditions[condition_id]
        private = private_conditions[condition_id]
        specification = private["task_specification"]
        task = PiecewiseShiftObjectiveTask(
            multiplier=specification["multiplier"],
            offset=specification["offset"],
            probe_inputs=tuple(specification["probe_inputs"]),
            shift_start=specification["shift_start"],
            shift_delta=specification["shift_delta"],
            commitment_nonce=private["task_commitment_nonce"],
        )
        anchors = verify_task_local_anchor_evidence(
            envelope=public["anchor_envelope"],
            task=task,
            history_positive_pairs=history.examples,
        )
        descriptor = public["task_descriptor"]
        prompt = descriptor["question"] + "\n" + descriptor["answer_format"]
        # The JSON contains no probe answers; only the fixture candidate relation.
        response = json.dumps({
            "answers": [None] * len(verified_conditions[condition_id].probe_inputs),
            "inferred_relation": {"multiplier": 2, "offset": 1},
        }, sort_keys=True, separators=(",", ":"))
        receipt, identity = _make_fixture_receipt(
            prompt=prompt,
            plan_digest=plan_digest,
            correlation_id="task-local-replay-" + condition_id,
            response_text=response,
        )
        condition = verified_conditions[condition_id]
        verified_receipt = verify_task_local_candidate_receipt(
            receipt=receipt,
            expected_request_digest=receipt["request"]["request_digest"],
            expected_prompt_digest="sha256:" + digest_payload({"prompt": prompt}),
            expected_model_identity_digest=(
                "sha256:" + digest_payload(identity)),
            expected_task_plan_digest=plan_digest,
            expected_purpose=INTERVENTION_PURPOSE,
        )
        gate = build_task_local_gate_record_from_receipt(
            receipt=receipt,
            expected_request_digest=receipt["request"]["request_digest"],
            expected_prompt_digest="sha256:" + digest_payload({"prompt": prompt}),
            expected_model_identity_digest=(
                "sha256:" + digest_payload(identity)),
            expected_task_plan_digest=plan_digest,
            expected_purpose=INTERVENTION_PURPOSE,
            history_evidence=history,
            condition_evidence=condition,
            task_anchor_evidence=anchors,
        )
        record = gate["gate_decision_record"]
        decision = record["gate_decision"]
        if decision["status"] != EXPECTED_STATUS[condition_id]:
            raise ValueError("receipt_path_expected_gate_status_mismatch")
        if condition_id == "stable_control":
            binding_rejection = _captured_error(lambda:
                verify_task_local_candidate_receipt(
                    receipt=receipt,
                    expected_request_digest=receipt["request"]["request_digest"],
                    expected_prompt_digest="sha256:" + "f" * 64,
                    expected_model_identity_digest=(
                        "sha256:" + digest_payload(identity)),
                    expected_task_plan_digest=plan_digest,
                    expected_purpose=INTERVENTION_PURPOSE,
                ))
        results[condition_id] = {
            "gate_status": decision["status"],
            "gate_record_digest": record["record_digest"],
            "candidate_receipt_digest": verified_receipt["receipt_digest"],
            "response_output_digest": verified_receipt[
                "response_output_digest"],
            "query_count": len(condition.probe_inputs),
            "fixture_receipt_structurally_valid": True,
            "fixture_claims_local_model_inference": True,
            "backend_invoked": False,
            "held_out_query_outputs_opened": False,
            "authority": False,
        }

    semantic = {
        "schema_version": "sentientos.task_local_applicability_receipt_path_replay:v1",
        "source_revision": revision,
        "source_digests": source_digests,
        "preflight_plan_digest": plan_digest,
        "conditions": results,
        "wrong_prompt_binding_rejected": (
            binding_rejection == "task_local_candidate_receipt_binding_mismatch"),
        "wrong_prompt_binding_error": binding_rejection,
        "fixture_scope": "public_deterministic_synthetic_only",
        "receipt_scope": "structural_fixture_not_an_observed_invocation",
        "model_inference_performed": False,
        "held_out_query_outputs_opened": False,
        "learning_established": False,
        "authority": False,
    }
    if not semantic["wrong_prompt_binding_rejected"]:
        raise ValueError("receipt_path_prompt_binding_control_failed")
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
        "condition_count": len(report["conditions"]),
        "model_inference_performed": False,
        "held_out_query_outputs_opened": False,
        "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
