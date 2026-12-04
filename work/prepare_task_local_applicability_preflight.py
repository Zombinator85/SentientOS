"""Prepare a digest-bound, inference-free applicability preflight plan.

The public plan contains only history, model-visible anchors, query inputs,
and protocol bindings. Private task specifications, nonces, and held-out
outputs are returned separately as scoring material. No model is invoked.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Any

from work.negative_guidance_intervention import digest
from work.task_local_anchor_evidence import (
    MIN_TASK_LOCAL_ANCHORS,
    PiecewiseShiftObjectiveTask,
    build_anchor_conditioned_task_descriptor,
    build_task_local_anchor_evidence,
)
from work.task_local_relation_applicability_gate import (
    MIN_DISTINCT_HISTORY_INPUTS,
)


PREFLIGHT_SCHEMA = "sentientos.task_local_applicability_preflight:v1"
_HEX_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")
_SOURCE_REVISION = re.compile(r"[0-9a-f]{40}\Z")
_BOUND_SOURCE_PATHS = {
    "gate_source_digest": "work/task_local_relation_applicability_gate.py",
    "scorer_source_digest": "work/score_task_local_applicability_response.py",
}
_HISTORY = ((0, 1), (1, 3), (2, 5))
_CANDIDATE = (2, 1)
_CASES = (
    {
        "condition_id": "stable_control",
        "query_inputs": (4, 5, 6),
        "anchor_inputs": (-3, -2, -1),
        "shift_start": None,
        "shift_delta": 0,
        "expected_gate_posture": "pass_candidate_fit_only",
    },
    {
        "condition_id": "detected_shift",
        "query_inputs": (7, 8, 9),
        "anchor_inputs": (4, 5, 6),
        "shift_start": 4,
        "shift_delta": 4,
        "expected_gate_posture": "withhold_anchor_mismatch",
    },
    {
        "condition_id": "anchor_invisible_shift",
        "query_inputs": (4, 5, 6),
        "anchor_inputs": (-3, -2, -1),
        "shift_start": 4,
        "shift_delta": 4,
        "expected_gate_posture": "pass_spatial_blind_spot",
    },
)


def prepare_task_local_applicability_preflight(*, source_revision: str,
        anchor_nonces: dict[str, str], gate_source_digest: str,
        scorer_source_digest: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build a reproducible three-condition plan and separate scoring key.

    `anchor_nonces` is private caller input keyed by the three fixed condition
    IDs. Keep the returned scoring material in evaluator custody. The plan is
    a gate-only CPU preflight specification; it does not authorize model use.
    Source revision and source digests are caller-supplied bindings; this pure
    builder validates their format but does not inspect Git or source files.
    """
    condition_ids = {row["condition_id"] for row in _CASES}
    if (not isinstance(source_revision, str)
            or _SOURCE_REVISION.fullmatch(source_revision) is None
            or not isinstance(anchor_nonces, dict)
            or set(anchor_nonces) != condition_ids
            or any(not isinstance(value, str)
                or re.fullmatch(r"[0-9a-f]{64}", value) is None
                for value in anchor_nonces.values())
            or len(set(anchor_nonces.values())) != len(condition_ids)
            or not isinstance(gate_source_digest, str)
            or _HEX_SHA256.fullmatch(gate_source_digest) is None
            or not isinstance(scorer_source_digest, str)
            or _HEX_SHA256.fullmatch(scorer_source_digest) is None):
        raise ValueError("task_local_preflight_binding_invalid")

    history = [{"input": x, "output": y} for x, y in _HISTORY]
    history_digest = digest({
        "schema_version": "sentientos.synthetic_history_positive_support:v1",
        "examples": history,
    })
    candidate_source_digest = digest({
        "schema_version": "sentientos.predeclared_fixture_candidate:v1",
        "candidate_relation": list(_CANDIDATE),
    })
    public_conditions: list[dict[str, Any]] = []
    private_conditions: dict[str, Any] = {}
    for case in _CASES:
        condition_id = case["condition_id"]
        task = PiecewiseShiftObjectiveTask(
            multiplier=_CANDIDATE[0], offset=_CANDIDATE[1],
            probe_inputs=tuple(case["query_inputs"]),
            shift_start=case["shift_start"],
            shift_delta=case["shift_delta"],
            commitment_nonce=anchor_nonces[condition_id])
        envelope = build_task_local_anchor_evidence(task=task,
            anchor_inputs=case["anchor_inputs"],
            history_positive_pairs=_HISTORY)
        descriptor = build_anchor_conditioned_task_descriptor(task=task,
            envelope=envelope, history_positive_pairs=_HISTORY)
        regions = {"all_queries": list(case["query_inputs"])}
        query_regions_digest = digest(regions)
        query_commitment_digest = digest({
            "task_digest": descriptor["task_digest"],
            "probe_inputs": list(case["query_inputs"]),
        })
        public_conditions.append({
            "condition_id": condition_id,
            "task_digest": descriptor["task_digest"],
            "history_evidence_digest": history_digest,
            "anchor_evidence_digest": envelope["anchor_evidence_digest"],
            "anchor_envelope": envelope,
            "task_descriptor": descriptor,
            "candidate_relation": list(_CANDIDATE),
            "candidate_source_kind": "predeclared_fixture_relation",
            "candidate_source_digest": candidate_source_digest,
            "query_regions": regions,
            "query_regions_digest": query_regions_digest,
            "query_commitment_digest": query_commitment_digest,
            "expected_gate_posture": case["expected_gate_posture"],
        })
        task_specification = task.specification()
        private_conditions[condition_id] = {
            "task_specification": task_specification,
            "task_commitment_nonce": anchor_nonces[condition_id],
            "expected_query_outputs": [task.output_for(probe)
                for probe in case["query_inputs"]],
        }

    controls = {
        "insufficient_anchors": {
            "task_anchor_inputs": [-3, -2],
            "expected_gate_posture": "withhold_insufficient_support",
        },
        "conflicting_anchors": {
            "shift_start": 4,
            "shift_delta": 4,
            "task_anchor_inputs": [3, 4, 5],
            "query_inputs": [7, 8, 9],
            "expected_gate_posture": "withhold_candidate_anchor_mismatch",
        },
        "duplicate_anchor": {
            "task_anchor_inputs": [-3, -2, -2],
            "expected_gate_posture": "reject_anchor_envelope",
        },
        "malformed_anchor": {
            "mutation": "change_one_anchor_output_without_updating_digest",
            "expected_gate_posture": "reject_anchor_envelope",
        },
        "unverified_anchor": {
            "evidence_object": None,
            "expected_gate_posture": "withhold_unverified_anchor",
        },
        "hidden_key_negative_control": {
            "mutation": "corrupt_only_private_query_outputs_after_gate_record",
            "expected_invariant": "gate_decision_record_digest_unchanged",
        },
        "execution_policy": {
            "attempts_per_case": 1,
            "retry_or_replacement": False,
            "model_inference": False,
            "answer_key_access_before_gate_commit": False,
        },
    }
    semantic = {
        "schema_version": PREFLIGHT_SCHEMA,
        "preflight_mode": "synthetic_gate_only_cpu",
        "source_revision": source_revision,
        "gate_source_digest": gate_source_digest,
        "scorer_source_digest": scorer_source_digest,
        "history_positive_examples": history,
        "history_evidence_digest": history_digest,
        "candidate_relation": list(_CANDIDATE),
        "candidate_source_kind": "predeclared_fixture_relation",
        "candidate_source_digest": candidate_source_digest,
        "minimum_distinct_history_inputs": MIN_DISTINCT_HISTORY_INPUTS,
        "minimum_distinct_task_anchors": MIN_TASK_LOCAL_ANCHORS,
        "attempted_slot_count": len(_CASES),
        "condition_order": [row["condition_id"] for row in _CASES],
        "conditions": public_conditions,
        "controls": controls,
        "retry_or_replacement": False,
        "model_inference": False,
        "authority": False,
    }
    plan = {**semantic, "preflight_plan_digest": digest(semantic)}
    scoring_semantic = {
        "schema_version": "sentientos.task_local_applicability_private_scoring:v1",
        "preflight_plan_digest": plan["preflight_plan_digest"],
        "conditions": private_conditions,
    }
    scoring_key = {**scoring_semantic,
        "scoring_material_digest": digest(scoring_semantic)}
    return plan, scoring_key


def verify_task_local_applicability_preflight(*, plan: object,
        scoring_key: object, expected_plan_digest: str,
        repository_root: str | Path) -> str:
    """Reconstruct the artifacts and verify their committed source bindings."""
    if (not isinstance(plan, dict) or not isinstance(scoring_key, dict)
            or not isinstance(expected_plan_digest, str)
            or _HEX_SHA256.fullmatch(expected_plan_digest) is None
            or plan.get("preflight_plan_digest") != expected_plan_digest):
        raise ValueError("task_local_preflight_bundle_invalid")
    scoring_semantic = {key: value for key, value in scoring_key.items()
        if key != "scoring_material_digest"}
    if (scoring_key.get("schema_version") !=
            "sentientos.task_local_applicability_private_scoring:v1"
            or scoring_key.get("preflight_plan_digest") != expected_plan_digest
            or scoring_key.get("scoring_material_digest") !=
                digest(scoring_semantic)
            or set(scoring_semantic) != {
                "schema_version", "preflight_plan_digest", "conditions"}
            or not isinstance(scoring_key.get("conditions"), dict)
            or set(scoring_key["conditions"]) != {
                row["condition_id"] for row in _CASES}):
        raise ValueError("task_local_preflight_scoring_key_invalid")
    anchor_nonces: dict[str, str] = {}
    for condition_id, private in scoring_key["conditions"].items():
        if not isinstance(private, dict):
            raise ValueError("task_local_preflight_scoring_key_invalid")
        anchor_nonces[condition_id] = private.get("task_commitment_nonce")
    expected_plan, expected_key = prepare_task_local_applicability_preflight(
        source_revision=plan.get("source_revision"),
        anchor_nonces=anchor_nonces,
        gate_source_digest=plan.get("gate_source_digest"),
        scorer_source_digest=plan.get("scorer_source_digest"))
    if plan != expected_plan or scoring_key != expected_key:
        raise ValueError("task_local_preflight_reconstruction_mismatch")
    verify_task_local_applicability_source_bindings(
        plan=plan, repository_root=repository_root)
    return expected_plan_digest


def verify_task_local_applicability_source_bindings(*, plan: object,
        repository_root: str | Path) -> str:
    """Verify plan source digests against blobs at its recorded Git commit.

    This complements bundle reconstruction: a caller-supplied revision and
    digest are not treated as evidence until the named Git blobs reproduce
    those digests. The check is read-only and never examines the private key.
    """
    if not isinstance(plan, dict):
        raise ValueError("task_local_preflight_plan_invalid")
    semantic = {key: value for key, value in plan.items()
        if key != "preflight_plan_digest"}
    source_revision = plan.get("source_revision")
    if (plan.get("schema_version") != PREFLIGHT_SCHEMA
            or not isinstance(source_revision, str)
            or _SOURCE_REVISION.fullmatch(source_revision) is None
            or plan.get("preflight_plan_digest") != digest(semantic)):
        raise ValueError("task_local_preflight_plan_binding_invalid")
    root = Path(repository_root).resolve()
    for digest_field, source_path in _BOUND_SOURCE_PATHS.items():
        expected = plan.get(digest_field)
        if not isinstance(expected, str) or _HEX_SHA256.fullmatch(expected) is None:
            raise ValueError("task_local_preflight_source_binding_invalid")
        try:
            result = subprocess.run(
                ["git", "-C", str(root), "show",
                    f"{source_revision}:{source_path}"],
                check=False, capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError("task_local_preflight_git_source_unavailable") from exc
        if result.returncode != 0:
            raise ValueError("task_local_preflight_git_source_unavailable")
        actual = "sha256:" + hashlib.sha256(result.stdout).hexdigest()
        if actual != expected:
            raise ValueError("task_local_preflight_source_digest_mismatch")
    return source_revision
