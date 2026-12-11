"""Run the task-local applicability preflight with a gate/scoring key split.

`stage` separates private oracle material from held-out query outputs before a
gate run. `commit-gates` accepts only the public plan and oracle material; it
does not accept a query-key path. `score` verifies the gate artifact is in the
specified Git commit before it opens the held-out query key. No model is used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import secrets
import subprocess
from pathlib import Path
from typing import Any

from work.negative_guidance_intervention import digest
from work.prepare_task_local_applicability_preflight import (
    verify_task_local_applicability_preflight,
    verify_task_local_applicability_source_bindings,
)
from work.score_task_local_applicability_response import (
    create_gate_decision_record,
    summarize_anchor_span_coverage,
    verify_gate_decision_record,
)
from work.task_local_anchor_evidence import (
    PiecewiseShiftObjectiveTask,
    verify_task_local_anchor_evidence,
)
from work.task_local_relation_applicability_gate import (
    assess_verified_task_local_applicability,
)


PLAN_SCHEMA = "sentientos.task_local_applicability_preflight:v1"
GATE_MATERIAL_SCHEMA = "sentientos.task_local_applicability_gate_material:v1"
QUERY_KEY_SCHEMA = "sentientos.task_local_applicability_query_key:v1"
GATE_ARTIFACT_SCHEMA = "sentientos.task_local_applicability_gate_artifact:v2"
ATTEMPT_FAILURE_SCHEMA = "sentientos.task_local_gate_attempt_failure:v1"
SCORE_SCHEMA = "sentientos.task_local_applicability_score:v3"
GATE_PASS_STATUS = "candidate_fits_available_evidence_shadow_only"
_EXPECTED_STATUS = {
    "pass_candidate_fit_only": GATE_PASS_STATUS,
    "withhold_anchor_mismatch": "not_projected_task_anchor_candidate_mismatch",
    "pass_spatial_blind_spot": GATE_PASS_STATUS,
}
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_REVISION = re.compile(r"[0-9a-f]{40}\Z")
_MAX_JSON_BYTES = 4 * 1024 * 1024
_MAX_VALUE_ABS = 1_000_000


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("task_local_preflight_duplicate_json_key")
        value[key] = item
    return value


def _reject_constant(_value: str) -> None:
    raise ValueError("task_local_preflight_nonfinite_json_value")


def _read_json(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > _MAX_JSON_BYTES:
        raise ValueError("task_local_preflight_json_size_invalid")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_constant=_reject_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("task_local_preflight_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("task_local_preflight_json_shape_invalid")
    return value


def _write_new_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, sort_keys=True) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(payload)


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _require_private_output(path: Path, repository_root: Path) -> None:
    resolved = path.resolve()
    if _inside(resolved, repository_root.resolve()):
        raise ValueError("task_local_preflight_private_output_inside_repository")


def _require_private_input(path: Path, repository_root: Path) -> None:
    if _inside(path.resolve(), repository_root.resolve()):
        raise ValueError("task_local_preflight_private_input_inside_repository")


def _public_plan(plan: object, *, expected_digest: str,
        repository_root: Path) -> dict[str, Any]:
    if (not isinstance(plan, dict)
            or plan.get("schema_version") != PLAN_SCHEMA
            or not isinstance(expected_digest, str)
            or _DIGEST.fullmatch(expected_digest) is None
            or plan.get("preflight_plan_digest") != expected_digest):
        raise ValueError("task_local_preflight_plan_invalid")
    verify_task_local_applicability_source_bindings(
        plan=plan, repository_root=repository_root)
    return plan


def _task_from_gate_material(condition: dict[str, Any]) -> PiecewiseShiftObjectiveTask:
    specification = condition.get("task_specification")
    nonce = condition.get("task_commitment_nonce")
    if (not isinstance(specification, dict)
            or not isinstance(nonce, str) or _HEX.fullmatch(nonce) is None
            or specification.get("schema_version") !=
                "sentientos.piecewise_shift_prediction_task:v1"):
        raise ValueError("task_local_preflight_gate_material_invalid")
    task = PiecewiseShiftObjectiveTask(
        multiplier=specification.get("multiplier"),
        offset=specification.get("offset"),
        probe_inputs=tuple(specification.get("probe_inputs", ())),
        shift_start=specification.get("shift_start"),
        shift_delta=specification.get("shift_delta"),
        commitment_nonce=nonce)
    if task.specification() != specification:
        raise ValueError("task_local_preflight_gate_task_mismatch")
    return task


def _verify_gate_material(plan: dict[str, Any], gate_material: object, *,
        expected_plan_digest: str) -> dict[str, Any]:
    if (not isinstance(gate_material, dict)
            or gate_material.get("schema_version") != GATE_MATERIAL_SCHEMA
            or gate_material.get("preflight_plan_digest") != expected_plan_digest
            or set(gate_material) != {
                "schema_version", "preflight_plan_digest", "conditions",
                "gate_material_digest"}
            or not isinstance(gate_material.get("conditions"), dict)
            or set(gate_material["conditions"]) != set(plan["condition_order"])):
        raise ValueError("task_local_preflight_gate_material_invalid")
    semantic = {key: value for key, value in gate_material.items()
        if key != "gate_material_digest"}
    if gate_material.get("gate_material_digest") != digest(semantic):
        raise ValueError("task_local_preflight_gate_material_digest_mismatch")
    if any(not isinstance(condition, dict)
            or set(condition) != {
                "task_specification", "task_commitment_nonce"}
            for condition in gate_material["conditions"].values()):
        raise ValueError("task_local_preflight_gate_material_invalid")
    return gate_material


def _verify_query_key(query_key: object, *, expected_plan_digest: str,
        condition_ids: set[str]) -> dict[str, Any]:
    if (not isinstance(query_key, dict)
            or query_key.get("schema_version") != QUERY_KEY_SCHEMA
            or query_key.get("preflight_plan_digest") != expected_plan_digest
            or set(query_key) != {
                "schema_version", "preflight_plan_digest", "conditions",
                "query_key_digest"}
            or not isinstance(query_key.get("conditions"), dict)
            or set(query_key["conditions"]) != condition_ids):
        raise ValueError("task_local_preflight_query_key_invalid")
    semantic = {key: value for key, value in query_key.items()
        if key != "query_key_digest"}
    if query_key.get("query_key_digest") != digest(semantic):
        raise ValueError("task_local_preflight_query_key_digest_mismatch")
    for condition in query_key["conditions"].values():
        if (not isinstance(condition, dict)
                or set(condition) != {"expected_query_outputs", "key_salt"}
                or not isinstance(condition.get("expected_query_outputs"), list)
                or not isinstance(condition.get("key_salt"), str)
                or _HEX.fullmatch(condition["key_salt"]) is None):
            raise ValueError("task_local_preflight_query_key_invalid")
    return query_key


def stage_private_material(*, plan: object, scoring_key: object,
        expected_plan_digest: str, repository_root: Path,
        gate_material_path: Path, query_key_path: Path) -> dict[str, Any]:
    """Split the one-time preparation bundle into two private stage inputs."""
    plan = _public_plan(plan, expected_digest=expected_plan_digest,
        repository_root=repository_root)
    verify_task_local_applicability_preflight(plan=plan,
        scoring_key=scoring_key, expected_plan_digest=expected_plan_digest,
        repository_root=repository_root)
    conditions = scoring_key.get("conditions")
    if not isinstance(conditions, dict):
        raise ValueError("task_local_preflight_scoring_key_invalid")
    gate_conditions: dict[str, Any] = {}
    query_conditions: dict[str, Any] = {}
    for condition_id, private in conditions.items():
        if not isinstance(private, dict):
            raise ValueError("task_local_preflight_scoring_key_invalid")
        gate_conditions[condition_id] = {
            "task_specification": private.get("task_specification"),
            "task_commitment_nonce": private.get("task_commitment_nonce"),
        }
        query_conditions[condition_id] = {
            "expected_query_outputs": private.get("expected_query_outputs"),
            "key_salt": secrets.token_hex(32),
        }
    gate_semantic = {
        "schema_version": GATE_MATERIAL_SCHEMA,
        "preflight_plan_digest": expected_plan_digest,
        "conditions": gate_conditions,
    }
    gate_material = {**gate_semantic,
        "gate_material_digest": digest(gate_semantic)}
    query_semantic = {
        "schema_version": QUERY_KEY_SCHEMA,
        "preflight_plan_digest": expected_plan_digest,
        "conditions": query_conditions,
    }
    query_key = {**query_semantic, "query_key_digest": digest(query_semantic)}
    _require_private_output(gate_material_path, repository_root)
    _require_private_output(query_key_path, repository_root)
    if gate_material_path.resolve() == query_key_path.resolve():
        raise ValueError("task_local_preflight_private_outputs_must_be_distinct")
    _write_new_json(gate_material_path, gate_material)
    try:
        _write_new_json(query_key_path, query_key)
    except Exception:
        # Preserve the first file for operator reconciliation; never overwrite
        # or silently roll back private custody.
        raise
    return {
        "schema_version": "sentientos.task_local_applicability_staged_materials:v1",
        "preflight_plan_digest": expected_plan_digest,
        "gate_material_path": str(gate_material_path.resolve()),
        "query_key_path": str(query_key_path.resolve()),
        "gate_material_digest": gate_material["gate_material_digest"],
        "query_key_digest": query_key["query_key_digest"],
        "model_inference": False,
        "authority": False,
    }


def _build_gate_artifact(*, plan: dict[str, Any], gate_material: dict[str, Any],
        expected_plan_digest: str, repository_root: Path,
        prior_failure: dict[str, Any] | None) -> dict[str, Any]:
    records = []
    history_pairs = [(row["input"], row["output"])
        for row in plan["history_positive_examples"]]
    conditions_by_id = {row["condition_id"]: row for row in plan["conditions"]}
    gate_conditions = gate_material["conditions"]
    failed_ids = ({prior_failure["condition_id"]}
        if prior_failure is not None else set())
    for condition_id in plan["condition_order"]:
        if condition_id in failed_ids:
            continue
        public = conditions_by_id[condition_id]
        private = gate_conditions[condition_id]
        task = _task_from_gate_material(private)
        verified_anchors = verify_task_local_anchor_evidence(
            envelope=public["anchor_envelope"], task=task,
            history_positive_pairs=history_pairs)
        decision = assess_verified_task_local_applicability(
            candidate_relation=public["candidate_relation"],
            history_positive_pairs=history_pairs,
            history_evidence_verified=True,
            history_evidence_digest=public["history_evidence_digest"],
            candidate_source_digest=public["candidate_source_digest"],
            candidate_source_kind=public["candidate_source_kind"],
            task_anchor_evidence=verified_anchors)
        expected_posture = public.get("expected_gate_posture")
        if (_EXPECTED_STATUS.get(expected_posture) != decision.get("status")):
            raise ValueError("task_local_preflight_expected_gate_posture_mismatch")
        records.append(create_gate_decision_record(
            condition_id=condition_id,
            preflight_plan_digest=expected_plan_digest,
            decision=decision,
            history_evidence_digest=public["history_evidence_digest"],
            candidate_source_digest=public["candidate_source_digest"],
            candidate_source_kind=public["candidate_source_kind"],
            task_digest=public["task_digest"],
            anchor_evidence_digest=public["anchor_evidence_digest"]))
    source_path = Path(__file__).resolve().relative_to(repository_root.resolve())
    source_revision = _git_head(repository_root)
    bound_sources = []
    for path in (
            source_path.as_posix(),
            "work/task_local_relation_applicability_gate.py",
            "work/task_local_anchor_evidence.py",
            "work/score_task_local_applicability_response.py",
            "work/negative_guidance_intervention.py"):
        bound_sources.append({"path": path,
            "digest": _sha256_file(repository_root / Path(path))})
    semantic = {
        "schema_version": GATE_ARTIFACT_SCHEMA,
        "preflight_plan_digest": expected_plan_digest,
        "source_revision": source_revision,
        "bound_sources": bound_sources,
        "condition_order": list(plan["condition_order"]),
        "decision_records": records,
        "attempt_failures": ([prior_failure] if prior_failure is not None else []),
        "model_inference": False,
        "authority": False,
    }
    return {**semantic, "gate_artifact_digest": digest(semantic)}


def commit_gate_decisions(*, plan: object, gate_material: object,
        expected_plan_digest: str, repository_root: Path,
        output_path: Path, prior_failure: object = None) -> dict[str, Any]:
    """Create answer-key-free gate records without opening the query key."""
    plan = _public_plan(plan, expected_digest=expected_plan_digest,
        repository_root=repository_root)
    gate_material = _verify_gate_material(plan, gate_material,
        expected_plan_digest=expected_plan_digest)
    if prior_failure is not None:
        prior_failure = _verify_prior_failure(prior_failure,
            expected_plan_digest=expected_plan_digest,
            plan=plan, repository_root=repository_root.resolve())
    artifact = _build_gate_artifact(plan=plan, gate_material=gate_material,
        expected_plan_digest=expected_plan_digest,
        repository_root=repository_root.resolve(),
        prior_failure=prior_failure)
    if not _inside(output_path.resolve(), repository_root.resolve()):
        raise ValueError("task_local_preflight_gate_artifact_outside_repository")
    _write_new_json(output_path, artifact)
    return {
        "schema_version": artifact["schema_version"],
        "preflight_plan_digest": expected_plan_digest,
        "gate_artifact_digest": artifact["gate_artifact_digest"],
        "gate_decision_record_count": len(artifact["decision_records"]),
        "failed_attempt_count": len(artifact["attempt_failures"]),
        "output_path": str(output_path.resolve()),
        "query_key_opened": False,
        "model_inference": False,
        "authority": False,
    }


def _git_head(repository_root: Path) -> str:
    result = subprocess.run(["git", "-C", str(repository_root), "rev-parse", "HEAD"],
        check=False, capture_output=True, timeout=10)
    value = result.stdout.decode("ascii", errors="strict").strip()
    if result.returncode != 0 or _REVISION.fullmatch(value) is None:
        raise ValueError("task_local_preflight_git_head_unavailable")
    status = subprocess.run(["git", "-C", str(repository_root), "status",
        "--porcelain"], check=False, capture_output=True, timeout=10)
    if status.returncode != 0 or status.stdout:
        raise ValueError("task_local_preflight_runner_source_not_clean")
    return value


def _sha256_file(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_prior_failure(value: object, *, expected_plan_digest: str,
        plan: dict[str, Any], repository_root: Path) -> dict[str, Any]:
    required = {
        "schema_version", "preflight_plan_digest", "condition_id",
        "attempt_status", "failure_stage", "failure_code",
        "failure_source_revision", "failure_source_path",
        "failure_source_digest", "attempt_digest",
    }
    if (not isinstance(value, dict) or set(value) != required
            or value.get("schema_version") != ATTEMPT_FAILURE_SCHEMA
            or value.get("preflight_plan_digest") != expected_plan_digest
            or value.get("condition_id") not in plan["condition_order"]
            or value.get("attempt_status") != "failed_before_gate_record_commit"
            or value.get("failure_stage") != "gate_decision_record_creation"
            or value.get("failure_code") !=
                "NameError:verify_frozen_task_local_decision"
            or not isinstance(value.get("failure_source_revision"), str)
            or not _REVISION.fullmatch(value["failure_source_revision"])
            or value.get("failure_source_path") !=
                "work/score_task_local_applicability_response.py"
            or not isinstance(value.get("failure_source_digest"), str)
            or not _DIGEST.fullmatch(value["failure_source_digest"])):
        raise ValueError("task_local_preflight_prior_failure_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "attempt_digest"}
    if value.get("attempt_digest") != digest(semantic):
        raise ValueError("task_local_preflight_prior_failure_digest_mismatch")
    if value["failure_source_digest"] != committed_source_digest(
            repository_root, value["failure_source_revision"],
            value["failure_source_path"]):
        raise ValueError("task_local_preflight_prior_failure_source_mismatch")
    failure_revision_is_ancestor = subprocess.run([
        "git", "-C", str(repository_root), "merge-base", "--is-ancestor",
        value["failure_source_revision"], "HEAD"], check=False,
        capture_output=True, timeout=10)
    if failure_revision_is_ancestor.returncode != 0:
        raise ValueError("task_local_preflight_prior_failure_source_mismatch")
    return dict(value)


def _verify_gate_artifact(*, artifact: dict[str, Any], plan: dict[str, Any],
        gate_material: dict[str, Any], expected_plan_digest: str,
        expected_gate_artifact_digest: str, gate_revision: str,
        gate_path: Path, repository_root: Path
        ) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    semantic = {key: value for key, value in artifact.items()
        if key != "gate_artifact_digest"}
    if (artifact.get("schema_version") != GATE_ARTIFACT_SCHEMA
            or artifact.get("preflight_plan_digest") != expected_plan_digest
            or artifact.get("gate_artifact_digest") != expected_gate_artifact_digest
            or digest(semantic) != expected_gate_artifact_digest
            or artifact.get("condition_order") != plan["condition_order"]
            or artifact.get("model_inference") is not False
            or artifact.get("authority") is not False
            or not isinstance(artifact.get("decision_records"), list)
            or not isinstance(artifact.get("attempt_failures"), list)
            or not isinstance(artifact.get("bound_sources"), list)):
        raise ValueError("task_local_preflight_gate_artifact_invalid")
    if not _REVISION.fullmatch(gate_revision):
        raise ValueError("task_local_preflight_gate_revision_invalid")
    try:
        relative_path = gate_path.resolve().relative_to(repository_root.resolve()).as_posix()
    except ValueError as exc:
        raise ValueError("task_local_preflight_gate_artifact_outside_repository") from exc
    current_revision = _git_head(repository_root.resolve())
    gate_revision_is_ancestor = subprocess.run(["git", "-C",
        str(repository_root), "merge-base", "--is-ancestor", gate_revision,
        current_revision], check=False, capture_output=True, timeout=10)
    if gate_revision_is_ancestor.returncode != 0:
        raise ValueError("task_local_preflight_gate_revision_not_current_ancestor")
    committed = subprocess.run(["git", "-C", str(repository_root), "show",
        f"{gate_revision}:{relative_path}"], check=False, capture_output=True,
        timeout=10)
    if committed.returncode != 0 or committed.stdout != gate_path.read_bytes():
        raise ValueError("task_local_preflight_gate_artifact_not_committed")
    source_revision = artifact.get("source_revision")
    if not isinstance(source_revision, str) or not _REVISION.fullmatch(source_revision):
        raise ValueError("task_local_preflight_gate_runner_binding_invalid")
    source_is_ancestor = subprocess.run(["git", "-C", str(repository_root),
        "merge-base", "--is-ancestor", source_revision, gate_revision],
        check=False, capture_output=True, timeout=10)
    if source_is_ancestor.returncode != 0:
        raise ValueError("task_local_preflight_gate_runner_binding_invalid")
    expected_source_paths = {
        "work/run_task_local_applicability_preflight.py",
        "work/task_local_relation_applicability_gate.py",
        "work/task_local_anchor_evidence.py",
        "work/score_task_local_applicability_response.py",
        "work/negative_guidance_intervention.py",
    }
    seen_source_paths: set[str] = set()
    for binding in artifact["bound_sources"]:
        if (not isinstance(binding, dict)
                or set(binding) != {"path", "digest"}
                or not isinstance(binding.get("path"), str)
                or not isinstance(binding.get("digest"), str)
                or not _DIGEST.fullmatch(binding["digest"])
                or binding["path"] in seen_source_paths
                or binding["path"] not in expected_source_paths
                or committed_source_digest(repository_root, source_revision,
                    binding["path"]) != committed_source_digest(
                        repository_root, gate_revision, binding["path"])
                or binding["digest"] not in {
                    committed_source_digest(repository_root, source_revision,
                        binding["path"]),
                    _sha256_file(repository_root / Path(binding["path"]))}):
            raise ValueError("task_local_preflight_gate_runner_binding_invalid")
        seen_source_paths.add(binding["path"])
    if seen_source_paths != expected_source_paths:
        raise ValueError("task_local_preflight_gate_runner_binding_invalid")

    history_pairs = [(row["input"], row["output"])
        for row in plan["history_positive_examples"]]
    public_by_id = {row["condition_id"]: row for row in plan["conditions"]}
    gate_conditions = gate_material["conditions"]
    failure_by_id: dict[str, dict[str, Any]] = {}
    for failure in artifact["attempt_failures"]:
        verified_failure = _verify_prior_failure(failure,
            expected_plan_digest=expected_plan_digest, plan=plan,
            repository_root=repository_root)
        condition_id = verified_failure["condition_id"]
        if condition_id in failure_by_id:
            raise ValueError("task_local_preflight_duplicate_failed_slot")
        failure_by_id[condition_id] = verified_failure
    record_by_id: dict[str, dict[str, Any]] = {}
    for record in artifact["decision_records"]:
        if not isinstance(record, dict):
            raise ValueError("task_local_preflight_gate_record_invalid")
        condition_id = record.get("condition_id")
        if (not isinstance(condition_id, str)
                or condition_id not in public_by_id
                or condition_id in record_by_id
                or condition_id in failure_by_id):
            raise ValueError("task_local_preflight_gate_record_invalid")
        public = public_by_id[condition_id]
        task = _task_from_gate_material(gate_conditions[condition_id])
        anchors = verify_task_local_anchor_evidence(
            envelope=public["anchor_envelope"], task=task,
            history_positive_pairs=history_pairs)
        decision = verify_gate_decision_record(
            record=record,
            expected_record_digest=record.get("record_digest"),
            expected_condition_id=condition_id,
            expected_preflight_plan_digest=expected_plan_digest,
            history_evidence_digest=public["history_evidence_digest"],
            candidate_source_digest=public["candidate_source_digest"],
            candidate_source_kind=public["candidate_source_kind"],
            task_digest=public["task_digest"],
            anchor_evidence_digest=public["anchor_evidence_digest"])
        replay = assess_verified_task_local_applicability(
            candidate_relation=public["candidate_relation"],
            history_positive_pairs=history_pairs,
            history_evidence_verified=True,
            history_evidence_digest=public["history_evidence_digest"],
            candidate_source_digest=public["candidate_source_digest"],
            candidate_source_kind=public["candidate_source_kind"],
            task_anchor_evidence=anchors)
        if decision != replay:
            raise ValueError("task_local_preflight_gate_replay_mismatch")
        record_by_id[condition_id] = dict(record)
    if set(record_by_id) | set(failure_by_id) != set(plan["condition_order"]):
        raise ValueError("task_local_preflight_gate_slot_coverage_invalid")
    return record_by_id, failure_by_id


def committed_source_digest(repository_root: Path, revision: str,
        source_path: object) -> str:
    if (not isinstance(source_path, str) or not source_path.startswith("work/")
            or ".." in Path(source_path).parts):
        raise ValueError("task_local_preflight_runner_source_path_invalid")
    result = subprocess.run(["git", "-C", str(repository_root), "show",
        f"{revision}:{source_path}"], check=False, capture_output=True,
        timeout=10)
    if result.returncode != 0:
        raise ValueError("task_local_preflight_runner_source_unavailable")
    return "sha256:" + hashlib.sha256(result.stdout).hexdigest()


def score_committed_preflight(*, plan: object, gate_material: object,
        expected_plan_digest: str, gate_artifact_path: Path,
        expected_gate_artifact_digest: str, gate_revision: str,
        query_key_path: Path, repository_root: Path,
        output_path: Path) -> dict[str, Any]:
    """Verify committed decisions, then open and apply the held-out key."""
    plan = _public_plan(plan, expected_digest=expected_plan_digest,
        repository_root=repository_root)
    gate_material = _verify_gate_material(plan, gate_material,
        expected_plan_digest=expected_plan_digest)
    artifact = _read_json(gate_artifact_path)
    records, failures = _verify_gate_artifact(artifact=artifact, plan=plan,
        gate_material=gate_material, expected_plan_digest=expected_plan_digest,
        expected_gate_artifact_digest=expected_gate_artifact_digest,
        gate_revision=gate_revision, gate_path=gate_artifact_path,
        repository_root=repository_root)

    score_source_revision = _git_head(repository_root.resolve())
    score_source_path = Path(__file__).resolve().relative_to(
        repository_root.resolve()).as_posix()
    score_source_digest = _sha256_file(repository_root / score_source_path)
    conditions = {row["condition_id"]: row for row in plan["conditions"]}
    # Coverage uses only the public, committed anchor examples and query
    # inputs. Compute it before opening the held-out answer key.
    coverage_by_condition = {}
    for condition_id in plan["condition_order"]:
        public = conditions[condition_id]
        anchor_pairs = [(row["input"], row["output"])
            for row in public["anchor_envelope"]["examples"]]
        coverage_by_condition[condition_id] = summarize_anchor_span_coverage(
            anchor_pairs=anchor_pairs,
            query_inputs=public["task_descriptor"]["probe_inputs"])

    # This is the first query-key read in the scoring stage; the exact gate
    # artifact and answer-free coverage have already been verified above.
    query_key = _verify_query_key(_read_json(query_key_path),
        expected_plan_digest=expected_plan_digest,
        condition_ids=set(plan["condition_order"]))
    key_conditions = query_key["conditions"]
    results = []
    for condition_id in plan["condition_order"]:
        public = conditions[condition_id]
        if condition_id in failures:
            results.append({
                "condition_id": condition_id,
                "gate_status": "unscorable_gate_record_failure",
                "query_count": len(public["task_descriptor"]["probe_inputs"]),
                "projected_count": 0,
                "withheld_count": 0,
                "shadow_projection_outcomes": None,
                "projection_posture": "unscorable_failed_before_gate_record_commit",
                "query_spatial_coverage": coverage_by_condition[condition_id],
                "attempt_failure_digest": failures[condition_id]["attempt_digest"],
            })
            continue
        record = records[condition_id]
        expected = key_conditions[condition_id].get("expected_query_outputs")
        probes = public["task_descriptor"].get("probe_inputs")
        if (not isinstance(probes, list) or not isinstance(expected, list)
                or len(expected) != len(probes)
                or any(type(value) is not int
                    or abs(value) > _MAX_VALUE_ABS for value in expected)):
            raise ValueError("task_local_preflight_query_outputs_invalid")
        task = _task_from_gate_material(gate_material["conditions"][condition_id])
        oracle_outputs = [task.output_for(probe) for probe in probes]
        if oracle_outputs != expected:
            raise ValueError("task_local_preflight_query_key_oracle_mismatch")
        decision = record["gate_decision"]
        gate_passed = decision.get("status") == GATE_PASS_STATUS
        coverage = coverage_by_condition[condition_id]
        if gate_passed:
            multiplier, offset = public["candidate_relation"]
            anchor_inputs = [row["input"] for row in
                public["anchor_envelope"]["examples"]]
            lower, upper = min(anchor_inputs), max(anchor_inputs)
            projected = [
                multiplier * probe + offset if lower <= probe <= upper else None
                for probe in probes]
            counts = {
                "correct": sum(value is not None and value == target
                    for value, target in
                    zip(projected, expected, strict=True)),
                "wrong": sum(value is not None and value != target
                    for value, target in
                    zip(projected, expected, strict=True)),
                "abstained": sum(value is None for value in projected),
            }
            projected_count = sum(value is not None for value in projected)
            withheld_count = len(probes) - projected_count
        else:
            counts = None
            projected_count = 0
            withheld_count = len(probes)
        if not gate_passed:
            projection_posture = "withheld_by_task_local_gate"
        elif not coverage["all_queries_inside_anchor_span"]:
            projection_posture = "shadow_only_withheld_outside_anchor_span"
        else:
            projection_posture = "shadow_only"
        results.append({
            "condition_id": condition_id,
            "gate_status": decision["status"],
            "query_count": len(probes),
            "projected_count": projected_count,
            "withheld_count": withheld_count,
            "shadow_projection_outcomes": counts,
            "query_spatial_coverage": coverage,
            "projection_posture": projection_posture,
        })
    semantic = {
        "schema_version": SCORE_SCHEMA,
        "preflight_plan_digest": expected_plan_digest,
        "gate_artifact_digest": expected_gate_artifact_digest,
        "gate_revision": gate_revision,
        "score_source_revision": score_source_revision,
        "score_source_path": score_source_path,
        "score_source_digest": score_source_digest,
        "query_key_digest": query_key["query_key_digest"],
        "query_spatial_coverage_required": True,
        "query_spatial_coverage_posture":
            "closed_anchor_span_required_for_shadow_projection",
        "condition_results": results,
        "model_inference": False,
        "learning_established": False,
        "authority": False,
    }
    score = {**semantic, "score_digest": digest(semantic)}
    if not _inside(output_path.resolve(), repository_root.resolve()):
        raise ValueError("task_local_preflight_score_output_outside_repository")
    _write_new_json(output_path, score)
    return {
        "schema_version": SCORE_SCHEMA,
        "preflight_plan_digest": expected_plan_digest,
        "gate_artifact_digest": expected_gate_artifact_digest,
        "score_digest": score["score_digest"],
        "condition_count": len(results),
        "query_key_opened_after_gate_commit": True,
        "model_inference": False,
        "authority": False,
        "output_path": str(output_path.resolve()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = commands.add_parser("stage")
    stage.add_argument("--plan", type=Path, required=True)
    stage.add_argument("--scoring-key", type=Path, required=True)
    stage.add_argument("--expected-plan-digest", required=True)
    stage.add_argument("--repository-root", type=Path, default=Path.cwd())
    stage.add_argument("--gate-material-out", type=Path, required=True)
    stage.add_argument("--query-key-out", type=Path, required=True)
    gate = commands.add_parser("commit-gates")
    gate.add_argument("--plan", type=Path, required=True)
    gate.add_argument("--gate-material", type=Path, required=True)
    gate.add_argument("--expected-plan-digest", required=True)
    gate.add_argument("--repository-root", type=Path, default=Path.cwd())
    gate.add_argument("--output", type=Path, required=True)
    gate.add_argument("--prior-failure", type=Path)
    score = commands.add_parser("score")
    score.add_argument("--plan", type=Path, required=True)
    score.add_argument("--gate-material", type=Path, required=True)
    score.add_argument("--expected-plan-digest", required=True)
    score.add_argument("--gate-artifact", type=Path, required=True)
    score.add_argument("--gate-artifact-digest", required=True)
    score.add_argument("--gate-revision", required=True)
    score.add_argument("--query-key", type=Path, required=True)
    score.add_argument("--repository-root", type=Path, default=Path.cwd())
    score.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository_root.resolve()
    if args.command == "stage":
        _require_private_input(args.scoring_key, root)
        plan = _read_json(args.plan)
        key = _read_json(args.scoring_key)
        result = stage_private_material(plan=plan, scoring_key=key,
            expected_plan_digest=args.expected_plan_digest,
            repository_root=root, gate_material_path=args.gate_material_out,
            query_key_path=args.query_key_out)
    elif args.command == "commit-gates":
        _require_private_input(args.gate_material, root)
        prior_failure = None
        if args.prior_failure:
            failure_path = args.prior_failure.resolve()
            if not _inside(failure_path, root):
                raise ValueError("task_local_preflight_prior_failure_outside_repository")
            relative_failure_path = failure_path.relative_to(root).as_posix()
            committed_failure = subprocess.run(["git", "-C", str(root),
                "show", f"HEAD:{relative_failure_path}"], check=False,
                capture_output=True, timeout=10)
            if (committed_failure.returncode != 0
                    or committed_failure.stdout != failure_path.read_bytes()):
                raise ValueError("task_local_preflight_prior_failure_not_committed")
            prior_failure = _read_json(failure_path)
        result = commit_gate_decisions(plan=_read_json(args.plan),
            gate_material=_read_json(args.gate_material),
            expected_plan_digest=args.expected_plan_digest,
            repository_root=root, output_path=args.output,
            prior_failure=prior_failure)
    else:
        _require_private_input(args.gate_material, root)
        _require_private_input(args.query_key, root)
        result = score_committed_preflight(plan=_read_json(args.plan),
            gate_material=_read_json(args.gate_material),
            expected_plan_digest=args.expected_plan_digest,
            gate_artifact_path=args.gate_artifact,
            expected_gate_artifact_digest=args.gate_artifact_digest,
            gate_revision=args.gate_revision, query_key_path=args.query_key,
            repository_root=root, output_path=args.output)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
