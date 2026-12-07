"""Score a frozen support-free contextual-memory CPU comparison.

This scorer opens target answer keys only after it has revalidated the whole
answer-pair bundle, every applicability certificate, and every computed
answer vector. It reports aggregate task and probe counts; raw vectors remain
in the private input artifact.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from work.audit_affine_support_owner_receipts import _read, verify_cohort
from work.contextual_memory_application import (
    prepare_answer_pair, _task_root,
)
from work.executable_developmental_candidate import _digest
from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
)


def score(*, cohort: Path, frozen_answer_pairs: Path) -> dict[str, Any]:
    if (cohort.is_symlink() or frozen_answer_pairs.is_symlink()
            or not frozen_answer_pairs.is_file()):
        raise ValueError("contextual_memory_score_input_invalid")
    root = cohort.resolve(strict=True)
    audit = verify_cohort(root)
    bundle, _bundle_sha = _read(frozen_answer_pairs)
    body = dict(bundle)
    bundle_digest = body.pop("bundle_digest", None)
    if (bundle_digest != _digest(body)
            or bundle.get("schema_version")
                != "sentientos.contextual_memory_answer_pair_bundle:v1"
            or bundle.get("cohort_manifest_digest")
                != audit.get("cohort_manifest_digest")
            or bundle.get("owner_audit_digest") != audit.get("audit_digest")
            or bundle.get("answer_key_opened") is not False
            or bundle.get("candidate_authority") is not False
            or bundle.get("resident_integration") is not False):
        raise ValueError("contextual_memory_answer_bundle_binding_invalid")

    manifest, _ = _read(root / "cohort-manifest.json")
    task_rows = {row.get("task_digest"): row for row in manifest["tasks"]
        if isinstance(row, dict)}
    expected_targets = sorted(row["task_digest"] for row in task_rows.values()
        if row.get("role") in {"positive_target", "negative_target"})
    pair_rows = bundle.get("answer_pairs")
    if (not isinstance(pair_rows, list)
            or bundle.get("target_task_digests") != expected_targets
            or bundle.get("target_task_roster_digest") != _digest(expected_targets)
            or bundle.get("answer_pair_digests") != [
                row.get("pair_digest") for row in pair_rows
                if isinstance(row, dict)]
            or len(pair_rows) != len(expected_targets)):
        raise ValueError("contextual_memory_answer_pair_roster_invalid")

    # Verify every frozen prediction and certificate before reading any key.
    verified_pairs: dict[str, dict[str, Any]] = {}
    for pair in pair_rows:
        if not isinstance(pair, dict):
            raise ValueError("contextual_memory_answer_pair_invalid")
        task_digest = pair.get("target_task_digest")
        if (not isinstance(task_digest, str)
                or task_digest in verified_pairs
                or task_digest not in task_rows):
            raise ValueError("contextual_memory_answer_pair_task_invalid")
        expected = prepare_answer_pair(cohort=root,
            target_task_digest=task_digest)
        if pair != expected:
            raise ValueError("contextual_memory_answer_pair_reverification_failed")
        verified_pairs[task_digest] = pair

    current_counts = {"correct": 0, "incorrect": 0, "abstained": 0}
    history_counts = {"correct": 0, "incorrect": 0, "abstained": 0}
    current_disposition_correct = 0
    history_disposition_correct = 0
    context_counts: dict[str, dict[str, int]] = {}
    task_results = []
    target_keys_opened = 0
    for task_digest in expected_targets:
        task_row = task_rows[task_digest]
        task_root = _task_root(root, task_row)
        key, key_sha = _read(task_root / "scoring-key" / "answer-key.json")
        plan, _plan_sha = _read(task_root / "heldout-plan.json")
        pair = verified_pairs[task_digest]
        request, _request_sha = _read(
            task_root / "target-request" / "target-request.json")
        probes = request["task_descriptor"]["probe_inputs"]
        expected_answers = key.get("expected_probe_outputs")
        if (set(key) != {"schema_version", "task_digest", "multiplier",
                "offset", "commitment_nonce", "probe_inputs",
                "expected_probe_outputs"}
                or key.get("schema_version")
                    != "sentientos.affine_verified_guideline_key:v1"
                or plan.get("private_key_file_sha256") != key_sha
                or key.get("task_digest") != task_digest
                or key.get("probe_inputs") != probes
                or not isinstance(expected_answers, list)
                or len(expected_answers) != len(probes)
                or any(type(value) is not int for value in expected_answers)
                or type(key.get("multiplier")) is not int
                or type(key.get("offset")) is not int
                or not isinstance(key.get("commitment_nonce"), str)):
            raise ValueError("contextual_memory_target_key_binding_invalid")
        task = ObjectivePredictionTask(
            multiplier=key["multiplier"], offset=key["offset"],
            probe_input=probes[0], additional_probe_inputs=tuple(probes[1:]),
            task_family_id="integer_affine_prediction",
            requires_task_family_history=False, family_contract_version=7,
            response_contract_version=1,
            commitment_nonce=key["commitment_nonce"],
            recurrence_context_id=request["task_descriptor"][
                "recurrence_context_id"],
            recurrence_context_status=request["task_descriptor"][
                "recurrence_context_status"])
        if (task.public_descriptor()["task_digest"] != task_digest
                or expected_answers != [key["multiplier"] * probe
                    + key["offset"] for probe in probes]):
            raise ValueError("contextual_memory_target_key_commitment_mismatch")
        target_keys_opened += 1
        context_status = request["task_descriptor"].get(
            "recurrence_context_status")
        history_vector = pair["history_enabled_answers"]
        current_vector = pair["current_only_answers"]
        context_condition = pair.get("context_condition")
        if context_condition not in {"recurring", "changed", "unseen"}:
            raise ValueError("contextual_memory_context_condition_invalid")
        context_result = context_counts.setdefault(context_condition, {
            "task_count": 0, "selected_task_count": 0,
            "current_only_correct_dispositions": 0,
            "correct_dispositions": 0,
            "correct_answers": 0, "incorrect_answers": 0,
            "abstained_answers": 0})
        context_result["task_count"] += 1
        selected = pair.get("applicability_selected") is True
        expected_selected = context_condition == "recurring"
        if not expected_selected:
            current_disposition_correct += 1
            context_result["current_only_correct_dispositions"] += 1
        if selected == expected_selected:
            history_disposition_correct += 1
            context_result["correct_dispositions"] += 1
        if selected:
            context_result["selected_task_count"] += 1
        task_correct = task_incorrect = task_abstained = 0
        for vector, counts, is_history in (
                (current_vector, current_counts, False),
                (history_vector, history_counts, True)):
            for observed, expected_answer in zip(vector, expected_answers):
                if observed is None:
                    counts["abstained"] += 1
                    if is_history:
                        task_abstained += 1
                    continue
                if observed == expected_answer:
                    counts["correct"] += 1
                    if is_history:
                        task_correct += 1
                else:
                    counts["incorrect"] += 1
                    if is_history:
                        task_incorrect += 1
        context_result["correct_answers"] += task_correct
        context_result["incorrect_answers"] += task_incorrect
        context_result["abstained_answers"] += task_abstained
        task_results.append({
            "task_digest": task_digest,
            "role": task_row["role"],
            "context_status": context_status,
            "context_condition": context_condition,
            "selected": selected,
            "current_only_disposition_correct": not expected_selected,
            "history_enabled_disposition_correct": (
                selected == expected_selected),
            "current_only_correct": sum(value == expected
                for value, expected in zip(current_vector, expected_answers)),
            "history_enabled_correct": task_correct,
            "history_enabled_incorrect": task_incorrect,
            "history_enabled_abstained": task_abstained,
        })

    body = {
        "schema_version": "sentientos.contextual_memory_answer_pair_score:v1",
        "status": "contextual_memory_cpu_pair_scored",
        "cohort_manifest_digest": audit["cohort_manifest_digest"],
        "owner_audit_digest": audit["audit_digest"],
        "frozen_answer_pair_bundle_digest": bundle_digest,
        "target_task_count": len(expected_targets),
        "target_keys_opened": target_keys_opened,
        "current_only_correct_dispositions": current_disposition_correct,
        "history_enabled_correct_dispositions": history_disposition_correct,
        "current_only": current_counts,
        "history_enabled": history_counts,
        "context_results": context_counts,
        "task_results": task_results,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "score_digest": _digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--frozen-answer-pairs", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(score(cohort=args.cohort,
        frozen_answer_pairs=args.frozen_answer_pairs), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
