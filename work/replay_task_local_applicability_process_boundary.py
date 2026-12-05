"""Exercise the task-applicability receipt path across process boundaries.

The trusted plan-preparation process constructs the public condition plan and
gate-only task material, then exits without returning its private query key.
A second process validates synthetic receipt fixtures and builds the gate
records. Neither process invokes a model backend. The report contains only
statuses, counts, and digests.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from sentientos.local_model_authority import digest_payload
from work.negative_guidance_intervention import digest
from work.prepare_task_local_applicability_preflight import (
    prepare_task_local_applicability_preflight,
)
from work.replay_task_local_applicability_receipt_path import (
    ANCHOR_NONCES,
    EXPECTED_STATUS,
    SOURCE_PATHS as RECEIPT_SOURCE_PATHS,
    _make_fixture_receipt,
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
    "20261205/receipt_path_replay_v2.json")
GATE_MATERIAL_SCHEMA = "sentientos.task_local_applicability_gate_material:v1"
FIXTURE_MODEL_IDENTITY = {
    "provider": "fixture",
    "model": "task-applicability-receipt-shape",
    "fixture_backend_called": False,
}
FORBIDDEN_QUERY_KEY_FIELDS = {
    "expected_query_outputs", "query_outputs", "query_key",
    "query_key_path", "answer_key", "held_out_answers",
    "held_out_query_outputs", "scoring_key", "private_scoring_material",
}
SOURCE_PATHS = tuple(dict.fromkeys((
    *RECEIPT_SOURCE_PATHS,
    "work/replay_task_local_applicability_process_boundary.py",
)))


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


def _contains_query_key_field(value: object) -> bool:
    pending = [value]
    while pending:
        current = pending.pop()
        if isinstance(current, dict):
            if FORBIDDEN_QUERY_KEY_FIELDS.intersection(current):
                return True
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)
    return False


def _build_plan_in_child() -> dict[str, Any]:
    if _git("status", "--porcelain"):
        raise RuntimeError("process_boundary_replay_requires_clean_worktree")
    revision = _git("rev-parse", "HEAD")
    source_digests = {
        path: _source_digest(path, revision) for path in SOURCE_PATHS}
    plan, scoring_key = prepare_task_local_applicability_preflight(
        source_revision=revision,
        anchor_nonces=ANCHOR_NONCES,
        gate_source_digest=source_digests[
            "work/task_local_relation_applicability_gate.py"],
        scorer_source_digest=source_digests[
            "work/score_task_local_applicability_response.py"],
    )
    gate_body = {
        "schema_version": GATE_MATERIAL_SCHEMA,
        "preflight_plan_digest": plan["preflight_plan_digest"],
        "conditions": {
            condition_id: {
                "task_specification": item["task_specification"],
                "task_commitment_nonce": item["task_commitment_nonce"],
            }
            for condition_id, item in scoring_key["conditions"].items()
        },
    }
    gate_material = {**gate_body,
        "gate_material_digest": digest(gate_body)}
    # Only gate material crosses to the orchestrator. The private scoring key,
    # including its held-out outputs, dies with this short-lived process.
    del scoring_key
    return {
        "plan": plan,
        "gate_material": gate_material,
        "source_revision": revision,
        "source_digests": source_digests,
    }


def _captured_error(action: Any) -> str:
    try:
        action()
    except ValueError as exc:
        return str(exc)
    raise RuntimeError("process_boundary_expected_gate_rejection")


def _run_gate(payload: object) -> dict[str, Any]:
    if (not isinstance(payload, dict)
            or set(payload) != {"plan", "gate_material", "receipt_fixtures"}
            or _contains_query_key_field(payload)):
        raise ValueError("gate_input_contains_query_key_fields")
    plan = payload["plan"]
    gate_material = payload["gate_material"]
    receipt_fixtures = payload["receipt_fixtures"]
    if (not isinstance(plan, dict) or not isinstance(gate_material, dict)
            or not isinstance(receipt_fixtures, dict)
            or gate_material.get("schema_version") != GATE_MATERIAL_SCHEMA
            or gate_material.get("preflight_plan_digest") !=
                plan.get("preflight_plan_digest")
            or set(gate_material) != {
                "schema_version", "preflight_plan_digest", "conditions",
                "gate_material_digest"}):
        raise ValueError("gate_material_binding_invalid")
    gate_body = {key: value for key, value in gate_material.items()
        if key != "gate_material_digest"}
    if (digest(gate_body) != gate_material.get("gate_material_digest")
            or not isinstance(gate_material.get("conditions"), dict)
            or set(gate_material["conditions"]) != set(plan["condition_order"])
            or set(receipt_fixtures) != set(plan["condition_order"])):
        raise ValueError("gate_material_digest_mismatch")

    history = verify_frozen_task_local_history_evidence(
        plan=plan,
        expected_plan_digest=plan["preflight_plan_digest"],
        repository_root=ROOT,
    )
    public_conditions = {
        row["condition_id"]: row for row in plan["conditions"]}
    verified_conditions = {item.condition_id: item
        for item in history.conditions}
    results: dict[str, Any] = {}
    prompt_binding_error: str | None = None

    for condition_id in plan["condition_order"]:
        public = public_conditions[condition_id]
        private = gate_material["conditions"][condition_id]
        if (not isinstance(private, dict)
                or set(private) != {
                    "task_specification", "task_commitment_nonce"}):
            raise ValueError("gate_condition_material_invalid")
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
        expected_prompt_digest = "sha256:" + digest_payload({"prompt": prompt})
        expected_identity_digest = (
            "sha256:" + digest_payload(FIXTURE_MODEL_IDENTITY))
        fixture = receipt_fixtures[condition_id]
        if not isinstance(fixture, dict) or set(fixture) != {"receipt"}:
            raise ValueError("fixture_receipt_envelope_invalid")
        receipt = fixture["receipt"]
        verified_receipt = verify_task_local_candidate_receipt(
            receipt=receipt,
            expected_request_digest=receipt["request"]["request_digest"],
            expected_prompt_digest=expected_prompt_digest,
            expected_model_identity_digest=expected_identity_digest,
            expected_task_plan_digest=plan["preflight_plan_digest"],
            expected_purpose="resident_developmental_history_intervention_experiment",
        )
        gate = build_task_local_gate_record_from_receipt(
            receipt=receipt,
            expected_request_digest=receipt["request"]["request_digest"],
            expected_prompt_digest=expected_prompt_digest,
            expected_model_identity_digest=expected_identity_digest,
            expected_task_plan_digest=plan["preflight_plan_digest"],
            expected_purpose="resident_developmental_history_intervention_experiment",
            history_evidence=history,
            condition_evidence=verified_conditions[condition_id],
            task_anchor_evidence=anchors,
        )
        decision_record = gate["gate_decision_record"]
        status = decision_record["gate_decision"]["status"]
        if status != EXPECTED_STATUS[condition_id]:
            raise ValueError("gate_expected_condition_status_mismatch")
        if condition_id == "stable_control":
            prompt_binding_error = _captured_error(lambda:
                verify_task_local_candidate_receipt(
                    receipt=receipt,
                    expected_request_digest=receipt["request"]["request_digest"],
                    expected_prompt_digest="sha256:" + "f" * 64,
                    expected_model_identity_digest=expected_identity_digest,
                    expected_task_plan_digest=plan["preflight_plan_digest"],
                    expected_purpose=(
                        "resident_developmental_history_intervention_experiment"),
                ))
        results[condition_id] = {
            "gate_status": status,
            "gate_record_digest": decision_record["record_digest"],
            "candidate_receipt_digest": verified_receipt["receipt_digest"],
            "response_output_digest": verified_receipt[
                "response_output_digest"],
            "query_count": len(verified_conditions[condition_id].probe_inputs),
            "fixture_receipt_structurally_valid": True,
            "fixture_claims_local_model_inference": True,
            "backend_invoked": False,
            "authority": False,
        }

    return {
        "conditions": results,
        "wrong_prompt_binding_rejected": (
            prompt_binding_error ==
                "task_local_candidate_receipt_binding_mismatch"),
        "wrong_prompt_binding_error": prompt_binding_error,
        "query_key_fields_received_by_gate": False,
        "authority": False,
    }


def _run_child(mode: str, payload: dict[str, Any] | None = None
        ) -> tuple[int, dict[str, Any]]:
    process = subprocess.Popen(
        [sys.executable, "-m", "work.replay_task_local_applicability_process_boundary",
            mode],
        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True)
    stdout, stderr = process.communicate(
        json.dumps(payload, sort_keys=True) if payload is not None else None,
        timeout=30)
    try:
        value = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("receipt_boundary_child_output_invalid:" +
            (stderr.strip() or str(process.returncode))) from exc
    if not isinstance(value, dict):
        raise RuntimeError("receipt_boundary_child_output_invalid")
    return process.pid, value


def run_replay() -> dict[str, Any]:
    if _git("status", "--porcelain"):
        raise RuntimeError("process_boundary_replay_requires_clean_worktree")
    planner_pid, prepared = _run_child("--prepare")
    if (set(prepared) != {
            "plan", "gate_material", "source_revision", "source_digests"}
            or _contains_query_key_field(prepared)):
        raise RuntimeError("planner_output_contains_private_query_key")
    plan = prepared["plan"]
    source_revision = prepared["source_revision"]
    if _git("rev-parse", "HEAD") != source_revision:
        raise RuntimeError("source_revision_changed_during_replay")

    fixtures: dict[str, Any] = {}
    for condition in plan["conditions"]:
        condition_id = condition["condition_id"]
        descriptor = condition["task_descriptor"]
        prompt = descriptor["question"] + "\n" + descriptor["answer_format"]
        response = json.dumps({
            "answers": [None] * len(descriptor["probe_inputs"]),
            "inferred_relation": {
                "multiplier": condition["candidate_relation"][0],
                "offset": condition["candidate_relation"][1],
            },
        }, sort_keys=True, separators=(",", ":"))
        receipt, _identity = _make_fixture_receipt(
            prompt=prompt,
            plan_digest=plan["preflight_plan_digest"],
            correlation_id="task-local-process-replay-" + condition_id,
            response_text=response,
        )
        fixtures[condition_id] = {"receipt": receipt}

    gate_input = {
        "plan": plan,
        "gate_material": prepared["gate_material"],
        "receipt_fixtures": fixtures,
    }
    if _contains_query_key_field(gate_input):
        raise RuntimeError("gate_input_contains_private_query_key")
    gate_pid, gate_output = _run_child("--gate", gate_input)
    if gate_pid == planner_pid:
        raise RuntimeError("planner_and_gate_share_process")

    # The gate process itself rejects any accidental private-key field.
    bad_input = {**gate_input, "query_key": {"sentinel": True}}
    reject_pid, rejection = _run_child("--gate", bad_input)
    if (reject_pid in {planner_pid, gate_pid}
            or rejection.get("error_code") !=
                "gate_input_contains_query_key_fields"):
        raise RuntimeError("gate_query_key_boundary_control_failed")

    semantic = {
        "schema_version": "sentientos.task_local_applicability_receipt_path_replay:v2",
        "source_revision": source_revision,
        "source_digests": prepared["source_digests"],
        "preflight_plan_digest": plan["preflight_plan_digest"],
        "conditions": gate_output.get("conditions"),
        "wrong_prompt_binding_rejected": (
            gate_output.get("wrong_prompt_binding_rejected") is True),
        "wrong_prompt_binding_error": gate_output.get(
            "wrong_prompt_binding_error"),
        "planner_and_gate_are_distinct_processes": True,
        "private_query_key_crossed_into_gate_process": False,
        "gate_rejected_query_key_field": True,
        "receipt_scope": "structural_fixture_not_an_observed_invocation",
        "fixture_scope": "public_deterministic_synthetic_only",
        "model_inference_performed": False,
        "held_out_query_outputs_opened_by_gate": False,
        "learning_established": False,
        "authority": False,
    }
    if (not semantic["wrong_prompt_binding_rejected"]
            or not isinstance(semantic["conditions"], dict)
            or set(semantic["conditions"]) != set(EXPECTED_STATUS)
            or any(row.get("gate_status") != EXPECTED_STATUS[condition_id]
                for condition_id, row in semantic["conditions"].items())):
        raise RuntimeError("receipt_boundary_expected_outcome_mismatch")
    semantic["report_digest"] = digest(semantic)
    return semantic


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--prepare"]:
        print(json.dumps(_build_plan_in_child(), sort_keys=True))
        return 0
    if argv == ["--gate"]:
        try:
            result = _run_gate(json.load(sys.stdin))
        except (ValueError, RuntimeError) as exc:
            print(json.dumps({"error_code": str(exc)}, sort_keys=True))
            return 2
        print(json.dumps(result, sort_keys=True))
        return 0
    if argv:
        raise SystemExit("unsupported process-boundary replay mode")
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
        "planner_and_gate_are_distinct_processes": True,
        "model_inference_performed": False,
        "held_out_query_outputs_opened_by_gate": False,
        "authority": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
