"""Freeze same-information CPU pairs for a private context-bound cohort."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping


def _read_object(path: Path, *, maximum: int = 4_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("context_bound_cpu_input_invalid")
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if (not isinstance(value, dict)
            or json.dumps(value, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode("utf-8")
                    + b"\n" != raw):
        raise ValueError("context_bound_cpu_input_noncanonical")
    return value


def _digest(value: Any) -> str:
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _private_path(path: Path) -> Path:
    absolute = path.absolute()
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("context_bound_cpu_private_path_invalid")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_dir()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("context_bound_cpu_private_path_invalid")
    return resolved


def _private_file(path: Path) -> Path:
    absolute = path.absolute()
    if any(parent.is_symlink() for parent in (absolute, *absolute.parents)):
        raise ValueError("context_bound_cpu_private_file_invalid")
    resolved = absolute.resolve(strict=True)
    if (not resolved.is_file()
            or stat.S_IMODE(resolved.stat().st_mode) & 0o077):
        raise ValueError("context_bound_cpu_private_file_invalid")
    return resolved


def _source_binding(source_cohort: Path, *,
        source_cohort_plan_path: Path | None,
        source_roster_path: Path | None,
        source_key_path: Path | None) -> dict[str, Any]:
    source_root = _private_path(source_cohort)
    evidence_root = _private_path(source_root / "owner-evidence")
    candidate = _read_object(evidence_root / "source-rule-candidate.json")
    packet = _read_object(evidence_root / "source-evidence-bundle.json")
    owner_bindings = _read_object(evidence_root / "source-owner-bindings.json")
    record_bindings = owner_bindings.get("record_bindings")
    if (not isinstance(record_bindings, list) or not record_bindings
            or any(not isinstance(row, dict) for row in record_bindings)):
        raise ValueError("context_bound_cpu_source_owner_bindings_invalid")
    source_fact_id = (record_bindings[0].get("source_fact_id")
        if len(record_bindings) == 1 else None)
    family = candidate.get("source_task_family_id")
    if (not isinstance(family, str) or not family
            or owner_bindings.get("task_family_id") != family
            or owner_bindings.get("candidate_digest")
                != candidate.get("candidate_digest")):
        raise ValueError("context_bound_cpu_source_candidate_binding_invalid")
    context_id = candidate.get("recurrence_context_id")
    context_status = candidate.get("recurrence_context_status")
    context_paths = (source_cohort_plan_path, source_roster_path,
        source_key_path)
    context_binding = None
    if context_id is not None:
        if not all(path is not None for path in context_paths):
            raise ValueError(
                "context_bound_cpu_context_candidate_requires_source_owner_plans")
        context_binding = _read_object(
            evidence_root / "source-context-binding.json")
        context_body = {key: value for key, value in context_binding.items()
            if key != "receipt_digest"}
        if (context_binding.get("receipt_digest") != _digest(context_body)
                or context_binding.get("schema_version")
                    != "sentientos.history_context_source_plan_binding:v1"
                or context_binding.get("status")
                    != "history_rule_and_context_reverified_against_v7_source_plans"
                or context_binding.get("source_candidate_digest")
                    != candidate.get("candidate_digest")
                or context_binding.get("recurrence_context_id") != context_id
                or context_binding.get("recurrence_context_status")
                    != context_status
                or context_binding.get("source_task_rule_matches_private_plans")
                    is not True
                or context_binding.get("target_keys_read") is not False
                or context_binding.get("candidate_authority") is not False
                or context_binding.get("execution_authority") is not False
                or context_binding.get("resident_integration") is not False
                or owner_bindings.get(
                    "source_key_read_for_source_owner_verification") is not True
                or owner_bindings.get("target_scoring_keys_read") is not False
                or owner_bindings.get("candidate_authority") is not False
                or owner_bindings.get("resident_integration") is not False):
            raise ValueError("context_bound_cpu_source_context_receipt_invalid")
    binding: dict[str, Any] = {
        "source_packet": packet,
        "source_rule_candidate": candidate,
        "source_task_family_id": family,
        "source_fact_id": source_fact_id,
        "source_context_binding": context_binding,
    }
    if any(path is not None for path in context_paths):
        if not all(path is not None for path in context_paths):
            raise ValueError("context_bound_cpu_source_context_paths_incomplete")
        binding.update({
            "source_cohort_plan_path": source_cohort_plan_path,
            "source_roster_path": source_roster_path,
            "source_key_path": source_key_path,
        })
    return binding


def run(*, target_cohort: Path, source_cohorts: list[Path],
        history_root: Path, cycle_index: Path, workspace_root: Path,
        output: Path, current_only_baseline: Path,
        source_cohort_plan_path: Path | None = None,
        source_roster_path: Path | None = None,
        source_key_path: Path | None = None) -> dict[str, Any]:
    workspace = workspace_root.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    if os.name != "posix":
        raise ValueError("context_bound_cpu_private_store_requires_posix")
    repository = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repository))
    from work.audit_affine_support_owner_receipts import verify_cohort
    from work.verified_guideline_applicability import (
        execute_history_rule_bank_applicability_cpu_pair,
    )
    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner,
    )

    target = _private_path(target_cohort)
    if not 1 <= len(source_cohorts) <= 32:
        raise ValueError("context_bound_cpu_source_bank_size_invalid")
    source_bindings = [_source_binding(path,
        source_cohort_plan_path=source_cohort_plan_path,
        source_roster_path=source_roster_path,
        source_key_path=source_key_path) for path in source_cohorts]
    owner = HistorySupportEvidenceOwner(history_root=history_root,
        cycle_index=cycle_index)
    audit = verify_cohort(target,
        verify_private_context_conditions=False)
    manifest = _read_object(target / "cohort-manifest.json")
    tasks = manifest.get("tasks")
    if (not isinstance(tasks, list) or not tasks
            or audit.get("status") != "all_support_owner_receipts_verified"
            or audit.get("probe_scoring_keys_opened") is not False
            or audit.get("heldout_probe_outputs_read") is not False
            or audit.get("support_oracle_read") is not False
            or audit.get("support_oracle_key_read") is not False
            or audit.get("support_owner_receipt_read") is not True
            or audit.get(
                "private_context_rule_conditions_checked") is not False
            or audit.get("context_roster_binding_verified") is not True
            or audit.get("candidate_authority") is not False
            or audit.get("resident_integration") is not False):
        raise ValueError("context_bound_cpu_target_owner_audit_invalid")

    baseline_path = _private_file(current_only_baseline)
    private_root = (workspace / "sentientos-data" / "rootless-experimental")
    if (not baseline_path.is_relative_to(private_root.resolve(strict=True))
            ):
        raise ValueError("context_bound_cpu_baseline_path_invalid")
    baseline = _read_object(baseline_path)
    baseline_body = {key: value for key, value in baseline.items()
        if key != "baseline_digest"}
    baseline_digest = _digest(baseline_body)
    baseline_tasks = baseline.get("tasks")
    if (baseline.get("baseline_digest") != baseline_digest
            or baseline.get("target_manifest_digest")
                != audit.get("cohort_manifest_digest")
            or baseline.get("target_roster_digest")
                != audit.get("context_roster_digest")
            or baseline.get("support_rows_read") != 0
            or baseline.get("historical_candidates_read") is not False
            or baseline.get("target_scoring_keys_read") is not False
            or baseline.get("target_outputs_read") is not False
            or baseline.get("model_inference_performed") is not False
            or not isinstance(baseline_tasks, list)):
        raise ValueError("context_bound_cpu_baseline_binding_invalid")
    baseline_by_task = {row.get("task_digest"): row
        for row in baseline_tasks if isinstance(row, dict)}
    if (len(baseline_by_task) != len(baseline_tasks)
            or len(baseline_by_task) != len(tasks)):
        raise ValueError("context_bound_cpu_baseline_roster_invalid")

    conditions = {row.get("task_digest"): row.get("context_condition")
        for row in audit.get("verified_tasks", [])
        if isinstance(row, dict)}
    if (len(conditions) != len(tasks)
            or any(value not in {"recurring", "changed", "unseen"}
                for value in conditions.values())):
        raise ValueError("context_bound_cpu_condition_roster_invalid")
    pairs: list[dict[str, Any]] = []
    condition_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in tasks:
        if (not isinstance(row, dict)
                or type(row.get("pair_index")) is not int
                or row.get("scale") not in {"low", "high"}
                or not isinstance(row.get("task_digest"), str)):
            raise ValueError("context_bound_cpu_target_task_invalid")
        task_digest = row["task_digest"]
        task_root = (target / "contexts"
            / f"context-pair-{row['pair_index']:02d}"
            / f"magnitude-pair-{row['pair_index']:02d}-{row['scale']}")
        request = _read_object(
            task_root / "target-request" / "target-request.json")
        inputs = {
            "target_request": request,
            "target_cohort": target,
            "history_owner": owner,
            "source_bindings": source_bindings,
        }
        pair = execute_history_rule_bank_applicability_cpu_pair(
            certificate=None, **inputs)
        if pair.get("target_task_digest") != task_digest:
            raise ValueError("context_bound_cpu_pair_task_binding_invalid")
        baseline_row = baseline_by_task.get(task_digest)
        if (baseline_row is None or pair.get("current_only_answers")
                != baseline_row.get("answers")):
            raise ValueError("context_bound_cpu_current_only_baseline_mismatch")
        condition = conditions.get(task_digest, "unclassified")
        status_counts = condition_counts[condition]
        status_counts["tasks"] += 1
        status_counts["probes"] += pair["probe_count"]
        status_counts["selected"] += int(
            pair["applicability_selected"] is True)
        status_counts["all_history_abstain"] += int(
            all(answer is None for answer in pair["history_enabled_answers"]))
        status_counts[pair["applicability_status"]] += 1
        pairs.append({"context_condition": condition, "pair": pair})

    if len(pairs) != len(tasks):
        raise ValueError("context_bound_cpu_pair_roster_incomplete")
    body = {
        "schema_version": "sentientos.context_bound_history_cpu_roster_pairs:v2",
        "status": "context_bound_history_cpu_pairs_frozen",
        "target_manifest_digest": audit["cohort_manifest_digest"],
        "target_roster_digest": audit["context_roster_digest"],
        "target_owner_audit_digest": audit["audit_digest"],
        "current_only_baseline_digest": baseline_digest,
        "source_candidate_count": len(source_bindings),
        "source_candidate_digests": [
            binding["source_rule_candidate"]["candidate_digest"]
            for binding in source_bindings],
        "source_context_binding_digests": [
            (binding["source_context_binding"].get("receipt_digest")
                if isinstance(binding.get("source_context_binding"), Mapping)
                else None)
            for binding in source_bindings],
        "task_count": len(pairs),
        "probe_count": sum(pair["pair"]["probe_count"] for pair in pairs),
        "condition_summary": {condition: dict(counts)
            for condition, counts in sorted(condition_counts.items())},
        "pairs": pairs,
        "target_scoring_keys_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "source_sha256": {
            "work/audit_affine_support_owner_receipts.py": hashlib.sha256(
                (repository / "work/audit_affine_support_owner_receipts.py")
                    .read_bytes()).hexdigest(),
            "work/verified_guideline_applicability.py": hashlib.sha256(
                (repository / "work/verified_guideline_applicability.py")
                    .read_bytes()).hexdigest(),
            "work/run_context_bound_history_cpu_pair_roster.py": hashlib.sha256(
                Path(__file__).read_bytes()).hexdigest(),
        },
    }
    result = {**body, "result_digest": _digest(body)}
    output_parent = output.parent.resolve(strict=True)
    if (not output.name or not output_parent.is_relative_to(
                private_root.resolve(strict=True))
            or output.is_symlink() or output.exists()
            or stat.S_IMODE(output_parent.stat().st_mode) & 0o077):
        raise ValueError("context_bound_cpu_output_path_invalid")
    resolved_output = output_parent / output.name
    descriptor = os.open(resolved_output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write((json.dumps(result, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8"))
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"], "output": str(output),
        "result_digest": result["result_digest"],
        "task_count": result["task_count"],
        "probe_count": result["probe_count"],
        "condition_summary": result["condition_summary"],
        "model_inference_performed": False,
        "target_scoring_keys_opened": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-root", type=Path, required=True)
    parser.add_argument("--target-cohort", type=Path, required=True)
    parser.add_argument("--source-cohort", type=Path, action="append",
        required=True)
    parser.add_argument("--history-root", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--current-only-baseline", type=Path, required=True)
    parser.add_argument("--source-cohort-plan", type=Path)
    parser.add_argument("--source-roster", type=Path)
    parser.add_argument("--source-key", type=Path)
    args = parser.parse_args()
    result = run(target_cohort=args.target_cohort,
        source_cohorts=args.source_cohort, history_root=args.history_root,
        cycle_index=args.cycle_index, workspace_root=args.workspace_root,
        output=args.output, current_only_baseline=args.current_only_baseline,
        source_cohort_plan_path=args.source_cohort_plan,
        source_roster_path=args.source_roster,
        source_key_path=args.source_key)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
