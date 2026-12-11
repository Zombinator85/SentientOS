"""Recheck public support labels without claiming cohort-builder trust.

This narrow CPU audit validates support-owner receipts and exact support
labels for frozen affine tasks, even when the cohort's builder source is not
in the accepted registry. It does not open probe scoring keys or claim that
the cohort as a whole has passed ``verify_cohort``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from collections import Counter
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from work.audit_affine_support_owner_receipts import (
    _builder_digests, _read, _verify_task,
)
from work.negative_guidance_intervention import digest
from work.run_history_rule_support_only_cpu_baseline import (
    _validate_public_request_envelope,
)

SCHEMA = "sentientos.affine_support_label_recheck_untrusted_builder:v1"
MAX_TASKS_PER_COHORT = 32


def _private_directory(path: Path, *, workspace: Path) -> Path:
    if path.is_symlink():
        raise ValueError("support_label_audit_path_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or workspace not in resolved.parents):
        raise ValueError("support_label_audit_directory_not_private_or_scoped")
    return resolved


def _read_scoped(cohort: Path, relative: Path) -> tuple[dict[str, Any], str]:
    current = cohort
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("support_label_audit_nested_symlink_invalid")
    return _read(current)


def audit(*, cohorts: list[Path], workspace: Path, output: Path
        ) -> dict[str, Any]:
    if os.name != "posix" or not 1 <= len(cohorts) <= 16:
        raise ValueError("support_label_audit_scope_invalid")
    workspace = workspace.resolve(strict=True)
    if (not workspace.is_dir()
            or workspace.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("support_label_audit_workspace_not_private")
    output_parent = _private_directory(output.parent, workspace=workspace)
    if output.exists() or output.is_symlink():
        raise ValueError("support_label_audit_output_exists")

    accepted_builders = _builder_digests()
    cohort_results = []
    seen_manifests: set[str] = set()
    for cohort_path in cohorts:
        cohort = _private_directory(cohort_path, workspace=workspace)
        manifest, _manifest_sha = _read_scoped(cohort,
            Path("cohort-manifest.json"))
        manifest_body = {key: value for key, value in manifest.items()
            if key != "manifest_digest"}
        manifest_digest = manifest.get("manifest_digest")
        rows = manifest.get("tasks")
        builder_sha = manifest.get("task_builder_sha256")
        if (manifest.get("schema_version")
                != "sentientos.affine_guideline_transfer_cohort:v1"
                or manifest_digest != digest(manifest_body)
                or manifest_digest in seen_manifests
                or not isinstance(builder_sha, str)
                or re.fullmatch(r"[0-9a-f]{64}", builder_sha) is None
                or manifest.get("answer_keys_read") is not False
                or manifest.get("target_outputs_read") is not False
                or manifest.get("model_inference_performed") is not False
                or not isinstance(rows, list)
                or not 1 <= len(rows) <= MAX_TASKS_PER_COHORT):
            raise ValueError("support_label_audit_manifest_invalid")
        seen_manifests.add(manifest_digest)

        task_ids: set[str] = set()
        task_locations: set[tuple[int, str]] = set()
        support_count = 0
        probe_count = 0
        roles: Counter[str] = Counter()
        task_bindings = []
        independent_arithmetic_checks = 0
        for row in rows:
            if (not isinstance(row, dict)
                    or row.get("scale") != "high"
                    or type(row.get("pair_index")) is not int
                    or row["pair_index"] < 1
                    or not isinstance(row.get("task_digest"), str)
                    or row["task_digest"] in task_ids):
                raise ValueError("support_label_audit_task_row_invalid")
            task_ids.add(row["task_digest"])
            location = (row["pair_index"], row["scale"])
            if location in task_locations:
                raise ValueError("support_label_audit_task_location_duplicate")
            task_locations.add(location)
            relative_task_root = (Path("contexts")
                / f"context-pair-{row.get('pair_index'):02d}"
                / f"magnitude-pair-{row.get('pair_index'):02d}-{row['scale']}")
            for relative in (
                    relative_task_root / "heldout-plan.json",
                    relative_task_root / "target-request" / "target-request.json",
                    relative_task_root / "support-key" / "support-oracle.json",
                    relative_task_root / "support-key"
                        / "support-owner-receipt.json"):
                current = cohort
                for part in relative.parts:
                    current = current / part
                    if current.is_symlink():
                        raise ValueError(
                            "support_label_audit_nested_symlink_invalid")
            checked = _verify_task(cohort, row,
                registered_builder_digest=builder_sha)
            if checked.get("support_labels_verified") is not True:
                raise ValueError("support_label_audit_owner_check_failed")

            task_root = (cohort / "contexts"
                / f"context-pair-{row['pair_index']:02d}"
                / f"magnitude-pair-{row['pair_index']:02d}-{row['scale']}")
            request, request_sha = _read_scoped(cohort,
                relative_task_root / "target-request" / "target-request.json")
            _validate_public_request_envelope(request)
            oracle, oracle_sha = _read_scoped(cohort,
                relative_task_root / "support-key" / "support-oracle.json")
            support = request.get("target_support_examples")
            if not isinstance(support, list):
                raise ValueError("support_label_audit_public_support_invalid")
            for example in support:
                if (not isinstance(example, dict)
                        or type(example.get("probe_input")) is not int
                        or type(example.get("observed_answer")) is not int
                        or example.get("evaluator_correct") is not True
                        or example["observed_answer"] != (
                            oracle["multiplier"] * example["probe_input"]
                            + oracle["offset"])):
                    raise ValueError("support_label_audit_arithmetic_mismatch")
                independent_arithmetic_checks += 1
            descriptor = request.get("task_descriptor")
            probes = (descriptor.get("probe_inputs")
                if isinstance(descriptor, dict) else None)
            if not isinstance(probes, list):
                raise ValueError("support_label_audit_probe_scope_invalid")
            support_count += len(support)
            probe_count += len(probes)
            roles[row["role"]] += 1
            task_bindings.append({
                "task_digest": row["task_digest"],
                "request_sha256": request_sha,
                "support_oracle_sha256": oracle_sha,
                "support_owner_receipt_digest": checked[
                    "support_owner_receipt_digest"],
                "support_count": len(support),
                "probe_count": len(probes),
            })

        cohort_results.append({
            "cohort_manifest_digest": manifest_digest,
            "task_builder_sha256": builder_sha,
            "task_builder_source_allowlisted": builder_sha in accepted_builders,
            "task_count": len(rows),
            "support_row_count": support_count,
            "probe_count": probe_count,
            "selection_roles": dict(sorted(roles.items())),
            "task_binding_roster_digest": digest(task_bindings),
            "support_owner_receipts_verified": True,
            "independent_affine_support_arithmetic_check_count": (
                independent_arithmetic_checks),
        })

    body = {
        "schema_version": SCHEMA,
        "status": "support_labels_rechecked_builder_trust_not_asserted",
        "cohorts": cohort_results,
        "cohort_count": len(cohort_results),
        "task_count": sum(row["task_count"] for row in cohort_results),
        "support_row_count": sum(row["support_row_count"]
            for row in cohort_results),
        "probe_count": sum(row["probe_count"] for row in cohort_results),
        "support_owner_oracles_read": True,
        "target_scoring_keys_read": False,
        "heldout_probe_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
    }
    result = {**body, "audit_digest": digest(body)}
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(output_parent / output.name,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": result["status"], "output": str(output),
        "audit_digest": result["audit_digest"],
        "cohort_count": result["cohort_count"],
        "task_count": result["task_count"],
        "support_row_count": result["support_row_count"],
        "probe_count": result["probe_count"],
        "target_scoring_keys_read": False,
        "model_inference_performed": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--cohort", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(cohorts=args.cohort, workspace=args.workspace,
            output=args.output)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
