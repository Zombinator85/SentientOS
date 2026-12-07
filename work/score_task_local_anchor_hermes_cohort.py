"""Score a completed frozen task-local-anchor Hermes cohort on CPU.

The scorer accepts only complete one-shot runs, validates all receipt and
source bindings before opening the private oracle key, and emits count/digest
summaries. It never returns raw model responses or answer-key values.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from sentientos.governed_local_model_invocation import validate_receipt
from work.negative_guidance_intervention import digest
from work.score_task_local_applicability_response import (
    _parse_response,
    summarize_anchor_span_coverage,
)
from work.task_local_anchor_evidence import (
    PiecewiseShiftObjectiveTask,
    TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE,
    build_anchor_conditioned_task_descriptor,
    task_local_anchor_response_schema,
    verify_task_local_anchor_evidence,
)


PLAN_SCHEMAS = {
    "sentientos.task_local_anchor_hermes_cohort:v3",
    "sentientos.task_local_anchor_hermes_cohort:v4",
    "sentientos.task_local_anchor_hermes_cohort:v5",
}
KEY_SCHEMAS = {
    "sentientos.task_local_anchor_hermes_scoring_key:v3",
    "sentientos.task_local_anchor_hermes_scoring_key:v4",
    "sentientos.task_local_anchor_hermes_scoring_key:v5",
}
PLAN_KEY_SCHEMA = {
    "sentientos.task_local_anchor_hermes_cohort:v3":
        "sentientos.task_local_anchor_hermes_scoring_key:v3",
    "sentientos.task_local_anchor_hermes_cohort:v4":
        "sentientos.task_local_anchor_hermes_scoring_key:v4",
    "sentientos.task_local_anchor_hermes_cohort:v5":
        "sentientos.task_local_anchor_hermes_scoring_key:v5",
}
LEGACY_V4_ARITHMETIC_PROCEDURE = (
    "reproduce every current-task example. If any example does not fit, set "
    "inferred_relation to null and abstain on every target. Otherwise "
    "calculate each target as multiplier * input + offset and check the "
    "arithmetic before returning the answer vector.")
PURPOSE = "resident_developmental_history_intervention_experiment"
MODEL_NAME = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
MODEL_DIGEST = "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989"
ARMS = ("control", "treatment")
OUTCOMES = ("correct", "wrong", "abstained", "invalid_response")
STRATA = ("stable", "detected_shift", "anchor_invisible_shift")


def _canonical_digest(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _read_json(path: Path, *, max_bytes: int = 64 * 1024 * 1024) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
        raise ValueError("cohort_score_input_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("cohort_score_input_shape_invalid")
    return value


def _git_blob(repository_root: Path, revision: str, relative: str) -> bytes:
    result = subprocess.run(["git", "show", f"{revision}:{relative}"],
        cwd=repository_root, check=True, capture_output=True, timeout=20)
    return result.stdout


def _verify_plan(plan: dict[str, Any], repository_root: Path) -> str:
    claimed = plan.get("plan_digest")
    semantic = {key: value for key, value in plan.items() if key != "plan_digest"}
    revision = plan.get("source_revision")
    schema_version = plan.get("schema_version")
    if (schema_version not in PLAN_SCHEMAS
            or not isinstance(revision, str) or len(revision) != 40
            or any(char not in "0123456789abcdef" for char in revision)
            or claimed != _canonical_digest(semantic)):
        raise ValueError("cohort_score_plan_digest_invalid")
    bindings = plan.get("source_bindings")
    required = {
        "work/prepare_task_local_anchor_hermes_cohort.py",
        "work/run_task_local_anchor_hermes_cohort.py",
        "work/score_task_local_anchor_hermes_cohort.py",
        "work/task_local_anchor_evidence.py",
        "work/score_task_local_applicability_response.py",
    }
    if not isinstance(bindings, dict) or set(bindings) != required:
        raise ValueError("cohort_score_source_bindings_invalid")
    for relative, expected in bindings.items():
        actual = "sha256:" + hashlib.sha256(
            _git_blob(repository_root, revision, relative)).hexdigest()
        if actual != expected:
            raise ValueError("cohort_score_source_digest_mismatch")
    rows = plan.get("task_pairs")
    if (plan.get("model_inference") is not False
            or plan.get("retry_or_replacement") is not False
            or plan.get("authority") is not False
            or plan.get("spatial_shadow_coverage_required") is not True
            or plan.get("pair_count") != 18
            or plan.get("calls_per_arm") != 18
            or not isinstance(rows, list) or len(rows) != 18
            or plan.get("model", {}).get("generation", {}).get(
                "lifecycle_phase") != "runtime"
            or plan.get("model", {}).get("model_name") != MODEL_NAME
            or plan.get("model", {}).get("model_manifest_digest")
                != "sha256:" + MODEL_DIGEST):
        raise ValueError("cohort_score_plan_policy_invalid")
    if plan.get("response_schema") != task_local_anchor_response_schema(12):
        raise ValueError("cohort_score_response_schema_invalid")
    pair_ids = set()
    for row in rows:
        if (not isinstance(row, dict)
                or not isinstance(row.get("pair_id"), str)
                or row["pair_id"] in pair_ids
                or row.get("stratum") not in STRATA
                or not isinstance(row.get("prompt_bindings"), dict)
                or set(row["prompt_bindings"]) != set(ARMS)):
            raise ValueError("cohort_score_plan_pair_invalid")
        pair_ids.add(row["pair_id"])
        history_inputs = {item["input"] for item in row["history_positive_examples"]}
        anchor_inputs = {item["input"] for item in row["anchor_examples"]}
        query_inputs = row.get("query_inputs")
        if (not isinstance(query_inputs, list) or len(query_inputs) != 12
                or len(set(query_inputs)) != 12
                or history_inputs & anchor_inputs
                or history_inputs & set(query_inputs)
                or anchor_inputs & set(query_inputs)):
            raise ValueError("cohort_score_plan_input_partition_invalid")
        for arm in ARMS:
            binding = row["prompt_bindings"][arm]
            prompt = binding.get("prompt")
            if (not isinstance(prompt, str)
                    or binding.get("prompt_digest") != digest({"prompt": prompt})):
                raise ValueError("cohort_score_plan_prompt_binding_invalid")
        anchors = json.dumps(row["anchor_examples"], sort_keys=True,
            separators=(",", ":"))
        treatment_line = "Current-task verified examples: " + anchors
        control = row["prompt_bindings"]["control"]["prompt"]
        treatment = row["prompt_bindings"]["treatment"]["prompt"]
        if schema_version in {
                "sentientos.task_local_anchor_hermes_cohort:v4",
                "sentientos.task_local_anchor_hermes_cohort:v5"}:
            response_format = control.rsplit("\n", 1)[-1]
            arithmetic_procedure = (
                TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE
                if schema_version == "sentientos.task_local_anchor_hermes_cohort:v5"
                else LEGACY_V4_ARITHMETIC_PROCEDURE)
            expected_treatment = control.replace(
                "\n" + response_format,
                "\n" + arithmetic_procedure + "\n"
                + response_format, 1)
            prompt_pair_invalid = (
                control.count(treatment_line) != 1
                or expected_treatment != treatment
                or plan.get("comparison") !=
                    "same_verified_anchors_with_or_without_explicit_affine_arithmetic_procedure"
                or plan.get("changed_prompt_component") !=
                    "one_explicit_current_task_arithmetic_procedure_instruction")
        else:
            prompt_pair_invalid = control.replace(
                "Current-task verified examples: []", treatment_line, 1) != treatment
        if prompt_pair_invalid:
            raise ValueError("cohort_score_plan_prompt_pair_mismatch")
    if Counter(row["stratum"] for row in rows) != Counter({
            stratum: 6 for stratum in STRATA}):
        raise ValueError("cohort_score_plan_stratum_roster_invalid")
    return claimed


def _verify_key(key: dict[str, Any], *, plan_digest: str,
        expected_schema: str, key_path: Path,
        repository_root: Path) -> dict[str, Any]:
    private = key_path.resolve(strict=True)
    root = repository_root.resolve(strict=True)
    if private == root or root in private.parents:
        raise ValueError("cohort_score_key_must_remain_private")
    if os.name != "nt" and stat.S_IMODE(private.stat().st_mode) & 0o077:
        raise ValueError("cohort_score_key_permissions_invalid")
    claimed = key.get("scoring_key_digest")
    semantic = {name: value for name, value in key.items()
        if name != "scoring_key_digest"}
    if (expected_schema not in KEY_SCHEMAS
            or key.get("schema_version") != expected_schema
            or key.get("plan_digest") != plan_digest
            or key.get("may_be_passed_to_model_or_gate") is not False
            or key.get("private_values_include_query_outputs") is not True
            or claimed != _canonical_digest(semantic)
            or not isinstance(key.get("scoring_material_by_pair"), dict)):
        raise ValueError("cohort_score_key_binding_invalid")
    return key["scoring_material_by_pair"]


def _task_from_key(material: dict[str, Any]) -> PiecewiseShiftObjectiveTask:
    spec = material.get("task_specification")
    nonce = material.get("task_commitment_nonce")
    if (not isinstance(spec, dict)
            or spec.get("schema_version") !=
                "sentientos.piecewise_shift_prediction_task:v1"
            or not isinstance(nonce, str)):
        raise ValueError("cohort_score_task_key_invalid")
    return PiecewiseShiftObjectiveTask(
        multiplier=spec["multiplier"], offset=spec["offset"],
        probe_inputs=tuple(spec["probe_inputs"]),
        shift_start=spec["shift_start"], shift_delta=spec["shift_delta"],
        commitment_nonce=nonce)


def _verify_complete_run(*, plan: dict[str, Any], plan_digest: str,
        experiment_root: Path) -> list[dict[str, Any]]:
    cohort = experiment_root / plan["cohort_id"]
    digest_root = cohort / plan_digest.removeprefix("sha256:")
    terminal = _read_json(digest_root / "cohort_terminal.json")
    if (terminal.get("status") != "completed"
            or terminal.get("plan_digest") != plan_digest
            or terminal.get("block_statuses") != ["completed", "completed"]
            or terminal.get("verified_receipt_count") != 36
            or terminal.get("private_scoring_key_read") is not False
            or terminal.get("retry_or_replacement") is not False
            or terminal.get("model_inference") is not True):
        raise ValueError("cohort_score_run_not_complete")

    pair_by_id = {row["pair_id"]: row for row in plan["task_pairs"]}
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for block in (0, 1):
        run_id = f"task-anchor-{plan_digest[7:19]}-block-{block}"
        session_root = cohort / run_id
        block_terminal = _read_json(session_root / "block_terminal.json")
        prereg = _read_json(session_root / "preregistration.json")
        if (block_terminal.get("status") != "completed"
                or block_terminal.get("cohort_plan_digest") != plan_digest
                or block_terminal.get("session_block") != block
                or block_terminal.get("verified_receipt_count") != 18
                or prereg.get("session_block") != block
                or prereg.get("external_protocol_digest")
                    != plan_digest.removeprefix("sha256:")
                or prereg.get("model_manifest_digest") != MODEL_DIGEST
                or prereg.get("production_authority") is not False):
            raise ValueError("cohort_score_block_binding_invalid")
        receipts_dir = session_root / "inference-custody" / "receipts"
        receipt_files = sorted(receipts_dir.glob("*.json"))
        if len(receipt_files) != 18:
            raise ValueError("cohort_score_receipt_count_invalid")
        for path in receipt_files:
            receipt = _read_json(path)
            valid, reasons = validate_receipt(receipt)
            request = receipt.get("request", {})
            linkage = request.get("linkage", {})
            upstream = request.get("upstream_evidence", {})
            pair_id = upstream.get("pair_id")
            arm = upstream.get("arm")
            prompt_digest = request.get("prompt_digest")
            row = pair_by_id.get(pair_id)
            expected_prompt_digest = (
                row.get("prompt_bindings", {}).get(arm, {}).get("prompt_digest")
                if row is not None and arm in ARMS else None)
            if (not valid or reasons or path.stem != receipt.get("receipt_id")
                    or receipt.get("status") != "admitted_completed"
                    or receipt.get("fallback_occurred") is not False
                    or receipt.get("output_truncated") is not False
                    or receipt.get("effects", {}).get("local_model_inference") is not True
                    or receipt.get("purpose") != PURPOSE
                    or row is None or arm not in ARMS
                    or row.get("session_block") != block
                    or (not isinstance(expected_prompt_digest, str)
                        or expected_prompt_digest.removeprefix("sha256:")
                            != prompt_digest)
                    or upstream.get("task_local_anchor_hermes_cohort_plan_digest")
                        != plan_digest
                    or upstream.get("source_revision") != plan["source_revision"]
                    or upstream.get("objective_task_plan_digest")
                        != row["task_descriptor_digest"]
                    or upstream.get("objective_task_response_shape") != "suite"
                    or upstream.get("objective_task_probe_count") != 12
                    or upstream.get("objective_task_allow_abstention") is not True
                    or upstream.get("objective_task_include_confidence") is not False
                    or upstream.get("objective_task_include_inferred_relation") is not True
                    or upstream.get("task_digest") != row["task_digest"]
                    or upstream.get("stratum") != row["stratum"]
                    or upstream.get("prompt_digest") != expected_prompt_digest
                    or upstream.get("private_scoring_key_opened") is not False
                    or linkage.get("cohort_id") != plan["cohort_id"]
                    or linkage.get("session_block") != block
                    or linkage.get("pair_id") != pair_id
                    or linkage.get("arm") != arm
                    or linkage.get("rootless_experimental_session", {}).get(
                        "session_id") != prereg.get("session_id")
                    or request.get("active_model_identity", {}).get(
                        "model_content_sha256") != MODEL_DIGEST):
                raise ValueError("cohort_score_receipt_binding_invalid")
            key = (pair_id, arm)
            if key in found:
                raise ValueError("cohort_score_duplicate_arm_receipt")
            found[key] = receipt
    expected = {(row["pair_id"], arm) for row in plan["task_pairs"]
        for arm in ARMS}
    if set(found) != expected:
        raise ValueError("cohort_score_receipt_roster_incomplete")
    return [found[(row["pair_id"], arm)] for row in plan["task_pairs"]
        for arm in ARMS]


def _score(*, plan: dict[str, Any], receipts: list[dict[str, Any]],
        material_by_pair: dict[str, Any], plan_digest: str) -> dict[str, Any]:
    receipt_by_pair_arm = {}
    for receipt in receipts:
        request = receipt["request"]
        upstream = request["upstream_evidence"]
        receipt_by_pair_arm[(upstream["pair_id"], upstream["arm"])] = receipt
    totals = {arm: Counter() for arm in ARMS}
    by_stratum: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: {arm: Counter() for arm in ARMS})
    copy_fields = ("wrong_input_copy", "coincidentally_correct_input_copy",
        "input_copy_answer_count")
    input_copy_by_arm = {arm: Counter({field: 0 for field in copy_fields})
        for arm in ARMS}
    input_copy_by_stratum: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: {arm: Counter({field: 0 for field in copy_fields})
            for arm in ARMS})
    input_copy_by_spatial_coverage = {
        stratum: {arm: Counter({field: 0 for field in copy_fields})
            for arm in ARMS}
        for stratum in ("inside_anchor_span", "outside_anchor_span")}
    by_spatial_coverage: dict[str, dict[str, Counter[str]]] = defaultdict(
        lambda: {arm: Counter() for arm in ARMS})
    spatial_coverage_by_pair = {}
    paired = Counter()
    answer_digests = []
    relation_correct = {arm: Counter() for arm in ARMS}
    for stratum in {row["stratum"] for row in plan["task_pairs"]}:
        input_copy_by_stratum[stratum]
    for row in plan["task_pairs"]:
        pair_id = row["pair_id"]
        material = material_by_pair.get(pair_id)
        if not isinstance(material, dict):
            raise ValueError("cohort_score_pair_key_missing")
        task = _task_from_key(material)
        descriptor = task.public_descriptor()
        history = [tuple(pair) for pair in material.get(
            "history_positive_pairs", [])]
        descriptor = build_anchor_conditioned_task_descriptor(
            task=task,
            envelope=material.get("anchor_envelope"),
            history_positive_pairs=history)
        if (descriptor.get("task_digest") != row["task_digest"]
                or descriptor.get("descriptor_digest")
                    != row["task_descriptor_digest"]
                or descriptor.get("task_prompt_component_digest")
                    != row["task_prompt_component_digest"]
                or task.specification() != material["task_specification"]
                or task.probe_inputs != tuple(row["query_inputs"])
                or history != [
                    (item["input"], item["output"])
                    for item in row["history_positive_examples"]]
                or material.get("expected_query_outputs") != [
                    task.output_for(probe) for probe in row["query_inputs"]]
                or material.get("expected_current_relation") != [
                    task.multiplier,
                    task.offset + (task.shift_delta if task.shift_start is not None else 0)]
                or verify_task_local_anchor_evidence(
                    envelope=material.get("anchor_envelope"), task=task,
                    history_positive_pairs=history).evidence_digest
                    != row["anchor_evidence_digest"]):
            raise ValueError("cohort_score_private_oracle_binding_invalid")
        expected = material["expected_query_outputs"]
        expected_relation = tuple(material["expected_current_relation"])
        coverage = summarize_anchor_span_coverage(
            anchor_pairs=[(item["input"], item["output"])
                for item in row["anchor_examples"]],
            query_inputs=row["query_inputs"])
        spatial_coverage_by_pair[pair_id] = {
            key: coverage[key] for key in (
                "query_count", "inside_anchor_span_count",
                "outside_anchor_span_count", "coverage_posture",
                "hidden_change_between_anchors_ruled_out")}
        lower = min(item["input"] for item in row["anchor_examples"])
        upper = max(item["input"] for item in row["anchor_examples"])
        for arm in ARMS:
            receipt = receipt_by_pair_arm[(pair_id, arm)]
            output = receipt.get("output_text")
            response_digest = receipt.get("output_digest")
            answer_digests.append(response_digest)
            try:
                relation, answers = _parse_response(output,
                    probe_inputs=row["query_inputs"])
                valid_response = True
            except (ValueError, TypeError):
                relation, answers = None, tuple(None for _ in row["query_inputs"])
                valid_response = False
            outcomes = []
            for probe, answer, target in zip(row["query_inputs"], answers,
                    expected, strict=True):
                outcome = ("invalid_response" if not valid_response else
                    "abstained" if answer is None else
                    "correct" if answer == target else "wrong")
                totals[arm][outcome] += 1
                by_stratum[row["stratum"]][arm][outcome] += 1
                spatial_stratum = ("inside_anchor_span" if lower <= probe <= upper
                    else "outside_anchor_span")
                if type(answer) is int and answer == probe:
                    copy_outcome = ("coincidentally_correct_input_copy"
                        if answer == target else "wrong_input_copy")
                    input_copy_by_arm[arm][copy_outcome] += 1
                    input_copy_by_arm[arm]["input_copy_answer_count"] += 1
                    input_copy_by_stratum[row["stratum"]][arm][
                        copy_outcome] += 1
                    input_copy_by_stratum[row["stratum"]][arm][
                        "input_copy_answer_count"] += 1
                    input_copy_by_spatial_coverage[spatial_stratum][arm][
                        copy_outcome] += 1
                    input_copy_by_spatial_coverage[spatial_stratum][arm][
                        "input_copy_answer_count"] += 1
                by_spatial_coverage[spatial_stratum][arm][outcome] += 1
                outcomes.append(outcome)
            totals[arm]["responses"] += 1
            by_stratum[row["stratum"]][arm]["responses"] += 1
            if valid_response and relation == expected_relation:
                relation_correct[arm]["correct"] += 1
                by_stratum[row["stratum"]][arm]["relation_correct"] += 1
            else:
                relation_correct[arm]["not_correct"] += 1
                by_stratum[row["stratum"]][arm]["relation_not_correct"] += 1
            if arm == "control":
                control_outcomes = outcomes
            else:
                treatment_outcomes = outcomes
        for control, treatment in zip(control_outcomes, treatment_outcomes,
                strict=True):
            paired[f"{control}_to_{treatment}"] += 1
    outcome_fields = ("correct", "wrong", "abstained", "invalid_response")
    for arm in ARMS:
        copy_total = input_copy_by_arm[arm]
        if (copy_total["input_copy_answer_count"]
                != copy_total["wrong_input_copy"]
                    + copy_total["coincidentally_correct_input_copy"]):
            raise ValueError("cohort_score_input_copy_total_mismatch")
        for field in copy_fields:
            task_stratum_total = sum(counts[arm][field]
                for counts in input_copy_by_stratum.values())
            spatial_stratum_total = sum(
                counts[arm][field]
                for counts in input_copy_by_spatial_coverage.values())
            if (copy_total[field] != task_stratum_total
                    or copy_total[field] != spatial_stratum_total):
                raise ValueError("cohort_score_input_copy_stratum_mismatch")
        for spatial_stratum in ("inside_anchor_span", "outside_anchor_span"):
            expected_count = sum(spatial_coverage_by_pair[pair_id][
                "inside_anchor_span_count" if spatial_stratum ==
                    "inside_anchor_span" else "outside_anchor_span_count"]
                for pair_id in spatial_coverage_by_pair)
            scored_count = sum(by_spatial_coverage[spatial_stratum][arm][field]
                for field in outcome_fields)
            if scored_count != expected_count:
                raise ValueError("cohort_score_spatial_outcome_total_mismatch")
    summary = {
        "schema_version": "sentientos.task_local_anchor_hermes_cohort_score:v3",
        "plan_digest": plan_digest,
        "pair_count": len(plan["task_pairs"]),
        "calls_per_arm": len(plan["task_pairs"]),
        "probes_per_arm": sum(len(row["query_inputs"])
            for row in plan["task_pairs"]),
        "by_arm": {arm: dict(totals[arm]) for arm in ARMS},
        "by_stratum": {stratum: {arm: dict(counts[arm])
            for arm in ARMS} for stratum, counts in sorted(by_stratum.items())},
        "input_copy_diagnostics_by_arm": {arm: dict(input_copy_by_arm[arm])
            for arm in ARMS},
        "input_copy_diagnostics_by_stratum": {stratum: {
            arm: dict(counts[arm]) for arm in ARMS}
            for stratum, counts in sorted(input_copy_by_stratum.items())},
        "input_copy_diagnostics_by_spatial_coverage": {
            stratum: {arm: dict(counts[arm]) for arm in ARMS}
            for stratum, counts in input_copy_by_spatial_coverage.items()},
        "query_spatial_coverage_by_pair": spatial_coverage_by_pair,
        "by_spatial_coverage": {stratum: {arm: dict(counts[arm])
            for arm in ARMS}
            for stratum, counts in sorted(by_spatial_coverage.items())},
        "relation_accuracy_by_arm": {arm: dict(relation_correct[arm])
            for arm in ARMS},
        "paired_probe_outcomes": dict(sorted(paired.items())),
        "response_digest_set": _canonical_digest(sorted(answer_digests)),
        "inference_performed": True,
        "learning_established": False,
        "authority": False,
    }
    return {**summary, "score_digest": _canonical_digest(summary)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--private-key", type=Path, required=True)
    parser.add_argument("--repository-root", type=Path, required=True)
    parser.add_argument("--experiment-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository_root.resolve(strict=True)
    plan_candidate = Path(os.path.abspath(args.plan))
    if plan_candidate.is_symlink():
        raise ValueError("cohort_score_plan_symlink_invalid")
    plan_path = plan_candidate.resolve(strict=True)
    if plan_path == root or root in plan_path.parents:
        raise ValueError("cohort_score_private_plan_outside_repository_required")
    plan = _read_json(plan_path)
    plan_digest = _verify_plan(plan, root)
    # Refuse incomplete runs before reading the private key.
    experiment_root = args.experiment_root.resolve(strict=True)
    receipts = _verify_complete_run(plan=plan, plan_digest=plan_digest,
        experiment_root=experiment_root)
    key = _read_json(args.private_key)
    material = _verify_key(key, plan_digest=plan_digest,
        expected_schema=PLAN_KEY_SCHEMA[plan["schema_version"]],
        key_path=args.private_key, repository_root=root)
    if set(material) != {row["pair_id"] for row in plan["task_pairs"]}:
        raise ValueError("cohort_score_key_roster_invalid")
    report = _score(plan=plan, receipts=receipts,
        material_by_pair=material, plan_digest=plan_digest)
    scorer_revision = subprocess.run(["git", "rev-parse", "HEAD"],
        cwd=root, check=True, capture_output=True, text=True,
        timeout=10).stdout.strip()
    report.pop("score_digest", None)
    report["scoring_implementation"] = {
        "source_revision": scorer_revision,
        "scorer_source_digest": "sha256:" + hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
    }
    report["score_digest"] = _canonical_digest(report)
    output = Path(os.path.abspath(args.output))
    if output == experiment_root or experiment_root in output.parents:
        raise ValueError("cohort_score_output_must_remain_outside_private_workspace")
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = json.dumps(report, sort_keys=True, indent=2,
        ensure_ascii=True, allow_nan=False) + "\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        output.relative_to(root)
        mode = 0o644  # Aggregate contains counts and digests only.
    except ValueError:
        mode = 0o600
    descriptor = os.open(output, flags, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    print(json.dumps({"score_path": str(output),
        "score_digest": report["score_digest"],
        "learning_established": False, "authority": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
