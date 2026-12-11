"""Audit a multi-rule history bank across independently owned private stores.

This CPU-only workbench audit rederives each candidate through its own
HistorySupportEvidenceOwner, then exercises the history-bank applicability
certificate against public target requests and target support receipts. It
does not read held-out keys or outputs, run a model, or execute candidate
answers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from work.negative_guidance_intervention import digest
from work.verified_guideline_applicability import (
    certify_history_rule_bank_applicability,
    verify_history_rule_bank_applicability_certificate,
)

MAX_INPUT_BYTES = 4_000_000
MAX_SOURCE_CANDIDATES = 32


def _private_directory(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("history_bank_routing_directory_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (not resolved.is_dir()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("history_bank_routing_directory_not_private")
    return resolved


def _read_object(path: Path, *, workspace: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink():
        raise ValueError("history_bank_routing_input_invalid")
    resolved = path.resolve(strict=True)
    metadata = resolved.stat()
    if (workspace not in resolved.parents or not resolved.is_file()
            or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or metadata.st_size > MAX_INPUT_BYTES):
        raise ValueError("history_bank_routing_input_not_private_or_oversized")
    raw = resolved.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("history_bank_routing_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("history_bank_routing_object_required")
    return value, raw


def _write_private(path: Path, value: dict[str, Any]) -> str:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def audit(*, workspace: Path, source_inventory: Path, cycle_index: Path,
        target_cohort: Path, output: Path) -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("history_bank_routing_posix_required")
    workspace = _private_directory(workspace)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    cycle_index = _private_directory(cycle_index)
    target_cohort = _private_directory(target_cohort)
    for root in (cycle_index, target_cohort):
        if workspace not in root.parents:
            raise ValueError("history_bank_routing_root_outside_workspace")
    output_parent = _private_directory(output.parent)
    if (workspace not in output_parent.parents
            and output_parent != workspace):
        raise ValueError("history_bank_routing_output_outside_workspace")
    if output.exists() or output.is_symlink():
        raise ValueError("history_bank_routing_output_exists")

    inventory, inventory_raw = _read_object(source_inventory,
        workspace=workspace)
    inventory_body = {key: value for key, value in inventory.items()
        if key != "inventory_digest"}
    sources = inventory.get("source_candidates")
    family = inventory.get("task_family_id")
    if (inventory.get("schema_version")
            != "sentientos.owner_verified_history_rule_bank_inventory:v1"
            or inventory.get("status")
                != "source_candidates_reverified_no_inference"
            or inventory.get("inventory_digest") != digest(inventory_body)
            or inventory.get("answer_keys_read") is not False
            or inventory.get("model_inference_performed") is not False
            or not isinstance(sources, list)
            or not 2 <= len(sources) <= MAX_SOURCE_CANDIDATES
            or not isinstance(family, str)):
        raise ValueError("history_bank_routing_inventory_invalid")

    from work.verified_history_support_evidence import (
        HistorySupportEvidenceOwner, induce_verified_history_rule,
    )
    from sentientos.objective_task_family_registry import (
        FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    )
    from work.executable_developmental_candidate import AFFINE_FAMILY

    if family != AFFINE_FAMILY and family not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS:
        raise ValueError("history_bank_routing_source_family_invalid")
    bindings = []
    source_keys: set[tuple[str, str, str]] = set()
    candidate_digests: set[str] = set()
    rule_digests: set[str] = set()
    for source in sources:
        if (not isinstance(source, dict)
                or any(not isinstance(source.get(key), str)
                    or not source[key] for key in (
                        "record_id", "record_digest", "source_fact_id",
                        "candidate_digest", "history_store_relative_to_cycle_index"))):
            raise ValueError("history_bank_routing_source_invalid")
        source_key = (source["record_id"], source["record_digest"],
            source["source_fact_id"])
        if source_key in source_keys:
            raise ValueError("history_bank_routing_source_duplicate")
        source_keys.add(source_key)
        store_relative = PurePosixPath(
            source["history_store_relative_to_cycle_index"])
        if (store_relative.is_absolute()
                or any(part in {"", ".", ".."} for part in store_relative.parts)):
            raise ValueError("history_bank_routing_store_path_invalid")
        history_root = cycle_index.joinpath(*store_relative.parts)
        current = cycle_index
        for part in store_relative.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("history_bank_routing_store_path_invalid")
        history_root = _private_directory(history_root)
        if cycle_index not in history_root.parents:
            raise ValueError("history_bank_routing_store_path_invalid")
        owner = HistorySupportEvidenceOwner(history_root=history_root,
            cycle_index=cycle_index)
        packet = owner.issue(record_id=source["record_id"],
            record_digest=source["record_digest"], task_family_id=family,
            source_fact_id=source["source_fact_id"])
        candidate = induce_verified_history_rule(owner, packet=packet,
            task_family_id=family, source_fact_id=source["source_fact_id"])
        rule = candidate.get("source_rule")
        rule_digest = digest(rule) if isinstance(rule, dict) else None
        if (candidate.get("candidate_digest") != source["candidate_digest"]
                or candidate.get("status") != "unique_bounded_affine_rule_induced"
                or rule_digest != source.get("rule_digest")):
            raise ValueError("history_bank_routing_candidate_rederivation_mismatch")
        if candidate["candidate_digest"] in candidate_digests:
            raise ValueError("history_bank_routing_candidate_duplicate")
        candidate_digests.add(candidate["candidate_digest"])
        rule_digests.add(rule_digest)
        bindings.append({"history_owner": owner, "source_packet": packet,
            "source_rule_candidate": candidate,
            "source_task_family_id": family,
            "source_fact_id": source["source_fact_id"]})
    if len(rule_digests) < 2:
        raise ValueError("history_bank_routing_rule_diversity_insufficient")

    manifest_path = target_cohort / "cohort-manifest.json"
    manifest, _manifest_raw = _read_object(manifest_path, workspace=workspace)
    manifest_body = {key: value for key, value in manifest.items()
        if key != "manifest_digest"}
    if (manifest.get("manifest_digest") != digest(manifest_body)
            or manifest.get("target_family_id") != AFFINE_FAMILY
            or manifest.get("target_task_count") != 9
            or not isinstance(manifest.get("tasks"), list)
            or len(manifest["tasks"]) != 9):
        raise ValueError("history_bank_routing_target_manifest_invalid")
    from work.audit_affine_support_owner_receipts import verify_cohort

    support_audit = verify_cohort(target_cohort)
    if (support_audit.get("status") != "all_support_owner_receipts_verified"
            or support_audit.get("probe_scoring_keys_opened") is not False
            or support_audit.get("heldout_probe_outputs_read") is not False):
        raise ValueError("history_bank_routing_target_support_audit_invalid")

    result_rows = []
    confusion_by_role = {
        role: {"selected": 0, "withheld": 0}
        for role in ("positive_target", "negative_target")}
    status_counts: dict[str, int] = {}
    seen_task_digests: set[str] = set()
    for task in manifest["tasks"]:
        if (not isinstance(task, dict)
                or task.get("role") not in confusion_by_role
                or type(task.get("pair_index")) is not int
                or task.get("scale") not in {"low", "high"}
                or not isinstance(task.get("task_digest"), str)
                or task["task_digest"] in seen_task_digests):
            raise ValueError("history_bank_routing_target_task_invalid")
        seen_task_digests.add(task["task_digest"])
        request_path = (target_cohort / "contexts"
            / f"context-pair-{task['pair_index']:02d}"
            / f"magnitude-pair-{task['pair_index']:02d}-{task['scale']}"
            / "target-request" / "target-request.json")
        request, request_raw = _read_object(request_path, workspace=workspace)
        descriptor = request.get("task_descriptor")
        if (not isinstance(descriptor, dict)
                or descriptor.get("task_digest") != task.get("task_digest")
                or descriptor.get("task_family_id") != AFFINE_FAMILY
                or request.get("answer_keys_included") is not False
                or request.get("candidate_authority") is not False
                or request.get("resident_integration") is not False):
            raise ValueError("history_bank_routing_target_request_invalid")
        certificate = certify_history_rule_bank_applicability(
            target_request=request, target_cohort=target_cohort,
            source_bindings=bindings)
        verified = verify_history_rule_bank_applicability_certificate(
            certificate, target_request=request, target_cohort=target_cohort,
            source_bindings=bindings)
        if (verified.get("status")
                != "history_rule_bank_certificate_reverified"
                or verified.get("certificate_digest")
                    != certificate.get("certificate_digest")):
            raise ValueError("history_bank_routing_certificate_reverify_failed")
        selected = certificate.get("selected")
        if type(selected) is not bool:
            raise ValueError("history_bank_routing_selection_invalid")
        confusion_by_role[task["role"]]["selected" if selected else "withheld"] += 1
        status = certificate.get("status")
        if not isinstance(status, str):
            raise ValueError("history_bank_routing_status_invalid")
        status_counts[status] = status_counts.get(status, 0) + 1
        result_rows.append({
            "task_digest": task["task_digest"],
            "role": task["role"],
            "public_request_sha256": hashlib.sha256(request_raw).hexdigest(),
            "certificate_digest": certificate["certificate_digest"],
            "status": status,
            "selected": selected,
            "matching_distinct_rule_count": certificate.get(
                "matching_distinct_rule_count"),
            "selected_candidate_digest": certificate.get(
                "selected_candidate_digest"),
        })

    body = {
        "schema_version": "sentientos.history_rule_bank_owner_routing_audit:v1",
        "status": "multi_store_history_rule_bank_reverified_on_public_target_support",
        "source_inventory_digest": inventory.get("inventory_digest"),
        "source_inventory_file_sha256": hashlib.sha256(
            inventory_raw).hexdigest(),
        "source_candidate_count": len(bindings),
        "distinct_source_rule_count": len(rule_digests),
        "source_candidate_digest_set_digest": digest(sorted(candidate_digests)),
        "target_cohort_manifest_digest": manifest["manifest_digest"],
        "target_support_owner_audit_digest": support_audit.get("audit_digest"),
        "target_task_count": len(result_rows),
        "selection_counts_by_builder_role": confusion_by_role,
        "bank_status_counts": dict(sorted(status_counts.items())),
        "task_results": result_rows,
        "source_records_reverified_per_binding_owner": True,
        "target_support_verified_without_heldout_key": True,
        "answer_keys_read": False,
        "heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_execution_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
        "implementation_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
    }
    result = {**body, "audit_digest": digest(body)}
    _write_private(output, result)
    return {
        "status": result["status"],
        "output": str(output),
        "audit_digest": result["audit_digest"],
        "source_candidate_count": len(bindings),
        "distinct_source_rule_count": len(rule_digests),
        "target_task_count": len(result_rows),
        "selection_counts_by_builder_role": confusion_by_role,
        "answer_keys_read": False,
        "model_inference_performed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--source-inventory", type=Path, required=True)
    parser.add_argument("--cycle-index", type=Path, required=True)
    parser.add_argument("--target-cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(workspace=args.workspace,
            source_inventory=args.source_inventory,
            cycle_index=args.cycle_index,
            target_cohort=args.target_cohort, output=args.output)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.exit(2, f"blocked: {exc}\n")
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
