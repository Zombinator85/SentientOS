"""Freeze paired current-task-anchor prompts and a separate scoring key.

This prepares a model-facing roster but performs no inference. Public plans
contain exact prompts and query inputs; private query outputs and oracle task
parameters are written only to caller-selected private custody.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.negative_guidance_intervention import digest
from work.task_local_anchor_evidence import (
    PiecewiseShiftObjectiveTask,
    TASK_LOCAL_ANCHOR_RELATION_CARD_COMPARISON,
    TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE,
    build_task_local_anchor_relation_card,
    build_anchor_conditioned_task_descriptor,
    build_task_local_anchor_evidence,
    task_local_anchor_response_schema,
)


PLAN_SCHEMA = "sentientos.task_local_anchor_hermes_cohort:v4"
KEY_SCHEMA = "sentientos.task_local_anchor_hermes_scoring_key:v4"
MODEL_NAME = "hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M"
MODEL_MANIFEST_DIGEST = (
    "ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989")
PAIR_COUNT = 18
STRATA = ("stable", "detected_shift", "anchor_invisible_shift")
QUERY_INPUTS = tuple(range(40, 64, 2))
HISTORY_INPUTS = (1, 2, 3)
SHIFT_ANCHORS = (35, 51, 67)
INVISIBLE_ANCHORS = (7, 12, 17)
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_REV = re.compile(r"[0-9a-f]{40}\Z")


def _sha256(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=root, check=True,
        capture_output=True, text=True, timeout=10)
    return result.stdout.strip()


def _git_blob(root: Path, revision: str, relative: str) -> bytes:
    result = subprocess.run(["git", "show", f"{revision}:{relative}"],
        cwd=root, check=True, capture_output=True, timeout=15)
    return result.stdout


def _prompt_pair(*, task: PiecewiseShiftObjectiveTask,
        anchors: dict[str, Any], history: list[tuple[int, int]],
        relation_card: str | None = None) -> dict[str, str]:
    descriptor = build_anchor_conditioned_task_descriptor(task=task,
        envelope=anchors, history_positive_pairs=history)
    treatment_question = descriptor["question"]
    anchor_line = "Current-task verified examples: " + json.dumps(
        descriptor["anchor_examples"], sort_keys=True, separators=(",", ":"))
    if treatment_question.count(anchor_line) != 1:
        raise ValueError("hermes_cohort_anchor_prompt_binding_invalid")
    response_contract = descriptor["answer_format"]
    baseline = treatment_question + "\n" + response_contract
    instruction = (TASK_LOCAL_ANCHOR_ARITHMETIC_PROCEDURE
        if relation_card is None else relation_card)
    procedure = (treatment_question + "\n" + instruction + "\n"
        + response_contract)
    prompts = {
        "control": baseline,
        "treatment": procedure,
    }
    if (prompts["control"].count(anchor_line) != 1
            or prompts["treatment"] != prompts["control"].replace(
                "\n" + response_contract,
                "\n" + instruction
                + "\n" + response_contract, 1)):
        raise ValueError("hermes_cohort_prompt_pair_not_matched")
    return prompts


def build_cohort(*, repository_root: Path, seed: int, ollama_version: str,
        model_name: str = MODEL_NAME,
        model_manifest_digest: str = MODEL_MANIFEST_DIGEST,
        comparison_variant: str = "arithmetic_procedure"
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    if (type(seed) is not int or not 0 <= seed <= 2**32 - 1
            or not isinstance(ollama_version, str) or not ollama_version
            or len(ollama_version) > 128
            or model_name != MODEL_NAME
            or not isinstance(model_manifest_digest, str)
            or _HEX.fullmatch(model_manifest_digest) is None
            or model_manifest_digest != MODEL_MANIFEST_DIGEST):
        raise ValueError("hermes_cohort_model_or_seed_binding_invalid")
    if comparison_variant == "arithmetic_procedure":
        schema_version = "sentientos.task_local_anchor_hermes_cohort:v4"
        key_schema = "sentientos.task_local_anchor_hermes_scoring_key:v4"
        cohort_id = "task-local-anchor-procedure-hermes-20261205-v1"
        query_inputs = QUERY_INPUTS
        history_inputs = HISTORY_INPUTS
        shift_anchors = SHIFT_ANCHORS
        invisible_anchors = INVISIBLE_ANCHORS
        shift_start_boundary = 34
        comparison = "same_verified_anchors_with_or_without_explicit_affine_arithmetic_procedure"
        changed_prompt_component = "one_explicit_current_task_arithmetic_procedure_instruction"
    elif comparison_variant == "relation_card":
        schema_version = "sentientos.task_local_anchor_hermes_cohort:v5"
        key_schema = "sentientos.task_local_anchor_hermes_scoring_key:v5"
        cohort_id = "task-local-anchor-relation-card-hermes-20261205-v1"
        query_inputs = tuple(range(100, 124, 2))
        history_inputs = (81, 82, 83)
        shift_anchors = (95, 111, 127)
        invisible_anchors = INVISIBLE_ANCHORS
        shift_start_boundary = 94
        comparison = TASK_LOCAL_ANCHOR_RELATION_CARD_COMPARISON
        changed_prompt_component = "one_deterministic_local_relation_and_coverage_card"
    else:
        raise ValueError("hermes_cohort_comparison_variant_invalid")
    root = repository_root.resolve(strict=True)
    revision = _git(root, "rev-parse", "HEAD")
    if (_REV.fullmatch(revision) is None
            or _git(root, "status", "--porcelain", "--untracked-files=no")):
        raise ValueError("hermes_cohort_source_must_be_committed_and_clean")
    rng = random.Random(seed)
    seen: set[tuple[str, int, int, int]] = set()
    task_rows: list[dict[str, Any]] = []
    key_rows: dict[str, Any] = {}
    per_stratum = PAIR_COUNT // len(STRATA)
    for stratum in STRATA:
        condition_rows: list[dict[str, Any]] = []
        while len(condition_rows) < per_stratum:
            multiplier = rng.choice((2, 3))
            offset = rng.randint(-7, 9)
            delta = (0 if stratum == "stable" else rng.choice((-5, 4, 7)))
            signature = (stratum, multiplier, offset, delta)
            if signature in seen:
                continue
            seen.add(signature)
            pair_index = len(condition_rows)
            pair_id = f"{stratum}-{pair_index + 1:02d}"
            shift_start = (None if stratum == "stable" else
                shift_start_boundary)
            task = PiecewiseShiftObjectiveTask(
                multiplier=multiplier,
                offset=offset,
                probe_inputs=query_inputs,
                shift_start=shift_start,
                shift_delta=delta,
            )
            history = [(value, multiplier * value + offset)
                for value in history_inputs]
            anchor_inputs = (invisible_anchors
                if stratum == "anchor_invisible_shift" else shift_anchors)
            envelope = build_task_local_anchor_evidence(task=task,
                anchor_inputs=anchor_inputs,
                history_positive_pairs=history)
            descriptor = build_anchor_conditioned_task_descriptor(task=task,
                envelope=envelope, history_positive_pairs=history)
            relation_card = (build_task_local_anchor_relation_card(
                descriptor["anchor_examples"])["prompt_text"]
                if comparison_variant == "relation_card" else None)
            prompts = _prompt_pair(task=task, anchors=envelope,
                history=history, relation_card=relation_card)
            order = (["treatment", "control"] if pair_index % 2 == 0
                else ["control", "treatment"])
            task_row = {
                "pair_id": pair_id,
                "stratum": stratum,
                "session_block": pair_index % 2,
                "arm_order": order,
                "task_digest": descriptor["task_digest"],
                "anchor_evidence_digest": descriptor[
                    "anchor_evidence_digest"],
                "task_descriptor_digest": descriptor["descriptor_digest"],
                "task_prompt_component_digest": descriptor[
                    "task_prompt_component_digest"],
                "history_positive_examples": [
                    {"input": x, "output": y} for x, y in history],
                "anchor_examples": descriptor["anchor_examples"],
                "query_inputs": list(query_inputs),
                "prompt_bindings": {
                    arm: {"prompt": prompts[arm],
                        "prompt_digest": digest({"prompt": prompts[arm]}),
                        "prompt_chars": len(prompts[arm])}
                    for arm in ("control", "treatment")},
            }
            task_rows.append(task_row)
            condition_rows.append(task_row)
            query_outputs = [task.output_for(value) for value in query_inputs]
            current_relation = [multiplier,
                offset + (delta if stratum != "stable" else 0)]
            key_rows[pair_id] = {
                "task_specification": task.specification(),
                "task_commitment_nonce": task.commitment_nonce,
                "expected_query_outputs": query_outputs,
                "expected_current_relation": current_relation,
                "history_positive_pairs": [list(pair) for pair in history],
                "anchor_envelope": envelope,
            }
    # Keep three tasks from every stratum in each session block.
    task_rows.sort(key=lambda row: (row["session_block"], row["stratum"],
        row["pair_id"]))
    expected_each_block = {name: per_stratum // 2 for name in STRATA}
    for block in (0, 1):
        counts = {name: sum(row["session_block"] == block
            and row["stratum"] == name for row in task_rows) for name in STRATA}
        if counts != expected_each_block:
            raise ValueError("hermes_cohort_session_strata_imbalance")

    source_paths = (
        "work/prepare_task_local_anchor_hermes_cohort.py",
        "work/run_task_local_anchor_hermes_cohort.py",
        "work/score_task_local_anchor_hermes_cohort.py",
        "work/task_local_anchor_evidence.py",
        "work/score_task_local_applicability_response.py",
    )
    source_bindings = {}
    for relative in source_paths:
        blob = _git_blob(root, revision, relative)
        source_bindings[relative] = _sha256(blob)
    model = {
        "model_name": model_name,
        "model_manifest_digest": "sha256:" + model_manifest_digest,
        "ollama_version": ollama_version,
        "generation": {"lifecycle_phase": "runtime",
            "temperature": 0, "top_p": 1,
            "max_new_tokens": 512, "context_tokens": 8192,
            "max_output_chars": 4000, "timeout_seconds": 180,
            "backend_seed": 42, "gpu_layers": 24, "num_threads": 5,
            "session_call_limit": 32, "keep_alive": "15m"},
    }
    plan_semantic = {
        "schema_version": schema_version,
        "cohort_id": cohort_id,
        "source_revision": revision,
        "source_bindings": source_bindings,
        "seed": seed,
        "pair_count": PAIR_COUNT,
        "calls_per_arm": PAIR_COUNT,
        "query_count_per_task": len(query_inputs),
        "calls_per_session_block": 18,
        "pairs_per_session_block": 9,
        "session_block_count": 2,
        "strata": list(STRATA),
        "task_family": "synthetic_piecewise_integer_affine",
        "model": model,
        "response_contract": "integer_answers_and_inferred_affine_relation_json:v2",
        "comparison": comparison,
        "changed_prompt_component": changed_prompt_component,
        "response_schema": task_local_anchor_response_schema(
            len(query_inputs)),
        "spatial_shadow_coverage_required": True,
        "primary_endpoint": "paired_inferred_relation_accuracy_and_raw_answer_correctness",
        "retry_or_replacement": False,
        "task_pairs": task_rows,
        "model_inference": False,
        "learning_established": False,
        "authority": False,
    }
    plan = {**plan_semantic, "plan_digest": digest(plan_semantic)}
    key_semantic = {
        "schema_version": key_schema,
        "plan_digest": plan["plan_digest"],
        "scoring_material_by_pair": key_rows,
        "private_values_include_query_outputs": True,
        "may_be_passed_to_model_or_gate": False,
    }
    key = {**key_semantic, "scoring_key_digest": digest(key_semantic)}
    return plan, key


def _write_json_exclusive(path: Path, value: dict[str, Any], *, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.exists() or path.is_symlink():
        raise ValueError("hermes_cohort_output_exists")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, mode)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(value, sort_keys=True, indent=2,
            ensure_ascii=True, allow_nan=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    if os.name != "nt":
        path.chmod(mode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path,
        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--ollama-version", required=True)
    parser.add_argument("--comparison-variant",
        choices=("arithmetic_procedure", "relation_card"),
        default="arithmetic_procedure")
    parser.add_argument("--plan-output", type=Path, required=True)
    parser.add_argument("--private-key-output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository_root.resolve(strict=True)
    plan_path = args.plan_output.resolve()
    key_path = args.private_key_output.resolve()
    if plan_path == root or root in plan_path.parents:
        raise ValueError("hermes_cohort_private_plan_outside_repository_required")
    if root == key_path or root in key_path.parents:
        raise ValueError("hermes_cohort_private_key_inside_repository")
    plan, key = build_cohort(repository_root=root, seed=args.seed,
        ollama_version=args.ollama_version,
        comparison_variant=args.comparison_variant)
    _write_json_exclusive(plan_path, plan, mode=0o600)
    try:
        _write_json_exclusive(key_path, key, mode=0o600)
    except Exception:
        plan_path.unlink(missing_ok=True)
        raise
    print(json.dumps({"plan_path": str(plan_path),
        "plan_digest": plan["plan_digest"],
        "private_key_path": str(key_path),
        "private_key_digest": key["scoring_key_digest"],
        "pair_count": plan["pair_count"],
        "model_inference": False,
        "authority": False}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
