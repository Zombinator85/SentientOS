"""Score frozen context-bound history CPU pairs after full replay validation."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("context_bound_score_input_invalid")
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if (not isinstance(value, dict)
            or json.dumps(value, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode("utf-8")
                    + b"\n" != raw):
        raise ValueError("context_bound_score_input_noncanonical")
    return value


def _digest(value: Any) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _private_path(path: Path, *, directory: bool = True) -> Path:
    absolute = path.absolute()
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("context_bound_score_private_path_invalid")
    resolved = absolute.resolve(strict=True)
    if (directory and not resolved.is_dir()) or (not directory and not resolved.is_file()):
        raise ValueError("context_bound_score_private_path_invalid")
    if stat.S_IMODE(resolved.stat().st_mode) & 0o077:
        raise ValueError("context_bound_score_private_path_invalid")
    return resolved


def _answer_key_matches_independent_affine_check(
        probes: list[int], expected: list[int],
        multiplier: int, offset: int) -> bool:
    """Recover the affine mapping from keyed outputs and compare parameters."""
    if (len(probes) < 2 or len(expected) != len(probes)
            or any(type(value) is not int for value in (*probes, *expected))):
        return False
    input_delta = probes[1] - probes[0]
    if input_delta == 0:
        return False
    output_delta = expected[1] - expected[0]
    recovered_multiplier, remainder = divmod(output_delta, input_delta)
    if remainder != 0:
        return False
    recovered_offset = expected[0] - recovered_multiplier * probes[0]
    return ((recovered_multiplier, recovered_offset) == (multiplier, offset)
        and all(y == recovered_multiplier * x + recovered_offset
            for x, y in zip(probes, expected, strict=True)))


def _answer_key(task_root: Path, task_digest: str,
        request: dict[str, Any]) -> tuple[list[int], str]:
    descriptor = request.get("task_descriptor")
    probes = descriptor.get("probe_inputs") if isinstance(descriptor, dict) else None
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)):
        raise ValueError("context_bound_score_probe_roster_invalid")
    key_path = task_root / "scoring-key" / "answer-key.json"
    key = _read(key_path)
    key_sha = hashlib.sha256(key_path.read_bytes()).hexdigest()
    plan = _read(task_root / "heldout-plan.json")
    expected = key.get("expected_probe_outputs")
    if (set(key) != {"schema_version", "task_digest", "multiplier", "offset",
            "commitment_nonce", "probe_inputs", "expected_probe_outputs"}
            or key.get("schema_version") != "sentientos.affine_verified_guideline_key:v1"
            or plan.get("private_key_file_sha256") != key_sha
            or key.get("task_digest") != task_digest
            or key.get("probe_inputs") != probes
            or not isinstance(expected, list) or len(expected) != len(probes)
            or any(type(value) is not int for value in expected)
            or type(key.get("multiplier")) is not int
            or type(key.get("offset")) is not int
            or not isinstance(key.get("commitment_nonce"), str)
            or not _answer_key_matches_independent_affine_check(
                probes, expected, key["multiplier"], key["offset"])):
        raise ValueError("context_bound_score_answer_key_binding_invalid")
    from sentientos.developmental_model_replacement_experiment import (
        ObjectivePredictionTask,
    )
    task = ObjectivePredictionTask(
        multiplier=key["multiplier"], offset=key["offset"],
        probe_input=probes[0], additional_probe_inputs=tuple(probes[1:]),
        task_family_id="integer_affine_prediction",
        requires_task_family_history=False, family_contract_version=7,
        response_contract_version=1,
        commitment_nonce=key["commitment_nonce"],
        recurrence_context_id=descriptor.get("recurrence_context_id"),
        recurrence_context_status=descriptor.get("recurrence_context_status"))
    if task.public_descriptor()["task_digest"] != task_digest:
        raise ValueError("context_bound_score_answer_key_task_digest_mismatch")
    return expected, key_sha


def score(*, target_cohort: Path, source_cohorts: list[Path],
        history_root: Path, cycle_index: Path, workspace_root: Path,
        current_only_baseline: Path, frozen_pairs: Path,
        output: Path, source_cohort_plan_path: Path | None = None,
        source_roster_path: Path | None = None,
        source_key_path: Path | None = None) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("context_bound_score_private_store_requires_posix")
    workspace = workspace_root.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    private_root = (workspace / "sentientos-data" / "rootless-experimental").resolve(strict=True)
    target = _private_path(target_cohort)
    frozen_path = _private_path(frozen_pairs, directory=False)
    baseline_path = _private_path(current_only_baseline, directory=False)
    if (not frozen_path.is_relative_to(private_root)
            or not baseline_path.is_relative_to(private_root)):
        raise ValueError("context_bound_score_artifact_path_invalid")

    repository = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repository))
    from work.audit_affine_support_owner_receipts import verify_cohort
    from work.run_context_bound_history_cpu_pair_roster import (
        _source_binding,
    )
    from work.verified_guideline_applicability import (
        execute_history_rule_bank_applicability_cpu_pair,
    )
    from work.verified_history_support_evidence import HistorySupportEvidenceOwner

    audit = verify_cohort(target,
        verify_private_context_conditions=False)
    frozen = _read(frozen_path)
    frozen_body = {key: value for key, value in frozen.items()
        if key != "result_digest"}
    if (frozen.get("result_digest") != _digest(frozen_body)
            or frozen.get("schema_version") != "sentientos.context_bound_history_cpu_roster_pairs:v2"
            or frozen.get("status") != "context_bound_history_cpu_pairs_frozen"
            or frozen.get("target_manifest_digest") != audit.get("cohort_manifest_digest")
            or frozen.get("target_roster_digest") != audit.get("context_roster_digest")
            or frozen.get("target_owner_audit_digest") != audit.get("audit_digest")
            or audit.get(
                "private_context_rule_conditions_checked") is not False
            or audit.get("support_oracle_read") is not False
            or audit.get("support_oracle_key_read") is not False
            or audit.get("support_owner_receipt_read") is not True
            or frozen.get("target_scoring_keys_opened") is not False
            or frozen.get("target_heldout_outputs_read") is not False
            or frozen.get("model_inference_performed") is not False
            or frozen.get("candidate_authority") is not False
            or frozen.get("resident_integration") is not False):
        raise ValueError("context_bound_score_frozen_receipt_invalid")

    manifest = _read(target / "cohort-manifest.json")
    tasks = manifest.get("tasks")
    frozen_rows = frozen.get("pairs")
    if (not isinstance(tasks, list) or not isinstance(frozen_rows, list)
            or len(tasks) != len(frozen_rows)
            or frozen.get("task_count") != len(tasks)):
        raise ValueError("context_bound_score_roster_invalid")
    task_by_digest = {row.get("task_digest"): row for row in tasks
        if isinstance(row, dict)}
    frozen_by_digest = {}
    for row in frozen_rows:
        if (not isinstance(row, dict)
                or set(row) != {"context_condition", "pair"}
                or row.get("context_condition") not in {
                    "recurring", "changed", "unseen"}
                or not isinstance(row.get("pair"), dict)):
            raise ValueError("context_bound_score_pair_invalid")
        digest = row["pair"].get("target_task_digest")
        if not isinstance(digest, str) or digest in frozen_by_digest:
            raise ValueError("context_bound_score_pair_roster_invalid")
        frozen_by_digest[digest] = row
    if set(task_by_digest) != set(frozen_by_digest) or len(task_by_digest) != len(tasks):
        raise ValueError("context_bound_score_pair_roster_invalid")

    baseline = _read(baseline_path)
    baseline_body = {key: value for key, value in baseline.items()
        if key != "baseline_digest"}
    baseline_digest = _digest(baseline_body)
    if (baseline.get("baseline_digest") != baseline_digest
            or frozen.get("current_only_baseline_digest") != baseline_digest
            or baseline.get("target_manifest_digest") != audit.get("cohort_manifest_digest")
            or baseline.get("target_roster_digest") != audit.get("context_roster_digest")
            or baseline.get("support_rows_read") != 0
            or baseline.get("historical_candidates_read") is not False
            or baseline.get("target_scoring_keys_read") is not False
            or baseline.get("target_outputs_read") is not False
            or baseline.get("model_inference_performed") is not False):
        raise ValueError("context_bound_score_baseline_invalid")
    baseline_by_task = {row.get("task_digest"): row for row in baseline.get("tasks", [])
        if isinstance(row, dict)}
    baseline_tasks = baseline.get("tasks")
    if (not isinstance(baseline_tasks, list)
            or len(baseline_by_task) != len(baseline_tasks)
            or set(baseline_by_task) != set(task_by_digest)):
        raise ValueError("context_bound_score_baseline_roster_invalid")

    source_bindings = [_source_binding(path,
        source_cohort_plan_path=source_cohort_plan_path,
        source_roster_path=source_roster_path,
        source_key_path=source_key_path) for path in source_cohorts]
    source_digests = [binding["source_rule_candidate"]["candidate_digest"]
        for binding in source_bindings]
    source_context_binding_digests = [
        (binding["source_context_binding"].get("receipt_digest")
            if isinstance(binding.get("source_context_binding"), dict)
            else None)
        for binding in source_bindings]
    if (not source_bindings or len(source_bindings) > 32
            or frozen.get("source_candidate_count") != len(source_bindings)
            or frozen.get("source_candidate_digests") != source_digests
            or frozen.get("source_context_binding_digests")
                != source_context_binding_digests):
        raise ValueError("context_bound_score_source_bank_invalid")
    if frozen.get("probe_count") != sum(
            row["pair"].get("probe_count", 0) for row in frozen_rows):
        raise ValueError("context_bound_score_probe_count_mismatch")
    expected_source_hashes = {
        "work/audit_affine_support_owner_receipts.py": hashlib.sha256(
            (repository / "work/audit_affine_support_owner_receipts.py").read_bytes()).hexdigest(),
        "work/verified_guideline_applicability.py": hashlib.sha256(
            (repository / "work/verified_guideline_applicability.py").read_bytes()).hexdigest(),
        "work/run_context_bound_history_cpu_pair_roster.py": hashlib.sha256(
            (repository / "work/run_context_bound_history_cpu_pair_roster.py").read_bytes()).hexdigest(),
    }
    if frozen.get("source_sha256") != expected_source_hashes:
        raise ValueError("context_bound_score_source_fingerprint_mismatch")

    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    verified: dict[str, dict[str, Any]] = {}
    conditions = {row.get("task_digest"): row.get("context_condition")
        for row in audit.get("verified_tasks", []) if isinstance(row, dict)}
    # Recompute every policy answer and applicability result before any key read.
    for task_digest, task_row in task_by_digest.items():
        if (type(task_row.get("pair_index")) is not int
                or task_row.get("scale") not in {"low", "high"}):
            raise ValueError("context_bound_score_task_invalid")
        task_root = (target / "contexts" / f"context-pair-{task_row['pair_index']:02d}"
            / f"magnitude-pair-{task_row['pair_index']:02d}-{task_row['scale']}")
        request = _read(task_root / "target-request" / "target-request.json")
        pair = execute_history_rule_bank_applicability_cpu_pair(
            target_request=request, target_cohort=target, history_owner=owner,
            source_bindings=source_bindings, certificate=None)
        condition = conditions.get(task_digest)
        frozen_row = frozen_by_digest[task_digest]
        if (pair.get("target_task_digest") != task_digest
                or frozen_row.get("context_condition") != condition
                or pair != frozen_row["pair"]
                or pair.get("current_only_answers") != baseline_by_task[task_digest].get("answers")
                or condition not in {"recurring", "changed", "unseen"}):
            raise ValueError("context_bound_score_pair_reverification_failed")
        verified[task_digest] = {"row": task_row, "root": task_root,
            "request": request, "pair": pair, "condition": condition}

    # Private rule-to-condition checks run only after every decision is frozen.
    private_context_audit = verify_cohort(target,
        verify_private_context_conditions=True)
    private_conditions = {row.get("task_digest"): row.get("context_condition")
        for row in private_context_audit.get("verified_tasks", [])
        if isinstance(row, dict)}
    if (private_context_audit.get(
            "private_context_rule_conditions_checked") is not True
            or private_context_audit.get("cohort_manifest_digest")
                != audit.get("cohort_manifest_digest")
            or private_context_audit.get("context_roster_digest")
                != audit.get("context_roster_digest")
            or private_conditions != conditions):
        raise ValueError(
            "context_bound_score_private_context_audit_mismatch")

    # The entire frozen roster is now verified. Open scoring keys only below.
    counts: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: {
        "current_only": {"correct": 0, "incorrect": 0, "abstained": 0},
        "history_enabled": {"correct": 0, "incorrect": 0, "abstained": 0}})
    dispositions: dict[str, dict[str, int]] = defaultdict(lambda: {
        "task_count": 0, "selected_count": 0, "expected_selected_count": 0,
        "correct_disposition_count": 0})
    task_results = []
    for task_digest in sorted(verified):
        item = verified[task_digest]
        expected, key_sha = _answer_key(item["root"], task_digest,
            item["request"])
        probes = item["request"]["task_descriptor"]["probe_inputs"]
        vectors = {"current_only": item["pair"]["current_only_answers"],
            "history_enabled": item["pair"]["history_enabled_answers"]}
        task_counts = {policy: {"correct": 0, "incorrect": 0, "abstained": 0}
            for policy in vectors}
        for policy, vector in vectors.items():
            if (not isinstance(vector, list) or len(vector) != len(expected)
                    or any(value is not None and type(value) is not int for value in vector)):
                raise ValueError("context_bound_score_answer_vector_invalid")
            for actual, truth in zip(vector, expected):
                disposition = ("abstained" if actual is None else
                    "correct" if actual == truth else "incorrect")
                counts[item["condition"]][policy][disposition] += 1
                task_counts[policy][disposition] += 1
        selected = item["pair"].get("applicability_selected") is True
        expected_selected = item["condition"] == "recurring"
        dispositions[item["condition"]]["task_count"] += 1
        dispositions[item["condition"]]["selected_count"] += int(selected)
        dispositions[item["condition"]]["expected_selected_count"] += int(expected_selected)
        dispositions[item["condition"]]["correct_disposition_count"] += int(
            selected == expected_selected)
        task_results.append({"task_digest": task_digest,
            "context_condition": item["condition"], "probe_count": len(probes),
            "applicability_selected": selected,
            "expected_selection_for_frozen_design": expected_selected,
            "applicability_disposition_correct": selected == expected_selected,
            "current_only": task_counts["current_only"],
            "history_enabled": task_counts["history_enabled"],
            "answer_key_sha256": key_sha,
            "target_parameters_not_emitted": True})

    body = {"schema_version": "sentientos.context_bound_history_cpu_pair_score:v1",
        "status": "context_bound_history_cpu_pairs_scored_after_full_replay_validation",
        "frozen_result_digest": frozen["result_digest"],
        "target_manifest_digest": audit["cohort_manifest_digest"],
        "target_roster_digest": audit["context_roster_digest"],
        "target_owner_audit_digest": audit["audit_digest"],
        "target_private_context_audit_digest": (
            private_context_audit["audit_digest"]),
        "current_only_baseline_digest": baseline_digest,
        "source_candidate_digests": source_digests,
        "task_count": len(task_results),
        "context_results": {condition: data for condition, data in sorted(counts.items())},
        "applicability_dispositions": {condition: data
            for condition, data in sorted(dispositions.items())},
        "task_results": task_results,
        "target_keys_opened_after_full_replay_validation": True,
        "target_heldout_outputs_read": True,
        "target_heldout_outputs_read_after_full_replay_validation": True,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False}
    result = {**body, "score_digest": _digest(body)}
    output_parent = output.parent.resolve(strict=True)
    if (not output_parent.is_relative_to(private_root) or output.exists()
            or output.is_symlink() or stat.S_IMODE(output_parent.stat().st_mode) & 0o077):
        raise ValueError("context_bound_score_output_path_invalid")
    descriptor = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write((json.dumps(result, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"], "task_count": result["task_count"],
        "score_digest": result["score_digest"],
        "target_keys_opened_after_full_replay_validation": True,
        "target_heldout_outputs_read_after_full_replay_validation": True,
        "model_inference_performed": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-root", type=Path, required=True)
    parser.add_argument("--target-cohort", type=Path, required=True)
    parser.add_argument("--source-cohort", type=Path, action="append", required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--current-only-baseline", type=Path, required=True)
    parser.add_argument("--frozen-pairs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-cohort-plan", type=Path)
    parser.add_argument("--source-roster", type=Path)
    parser.add_argument("--source-key", type=Path)
    args = parser.parse_args()
    result = score(target_cohort=args.target_cohort,
        source_cohorts=args.source_cohort, history_root=args.history_root,
        cycle_index=args.cycle_index, workspace_root=args.workspace_root,
        current_only_baseline=args.current_only_baseline,
        frozen_pairs=args.frozen_pairs, output=args.output,
        source_cohort_plan_path=args.source_cohort_plan,
        source_roster_path=args.source_roster,
        source_key_path=args.source_key)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
