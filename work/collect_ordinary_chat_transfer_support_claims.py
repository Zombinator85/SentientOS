"""Collect three CPU-verified source-record claims for the transfer study.

The existing cycle archive, resident writeback, and objective-score validators
are reused. No inference or model server is started. The result is still a
claim bundle: the destination plan binder independently labels it untrusted
until the frozen run binds the original source artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Sequence

from scripts.preflight_resident_strategy_inclusion_pair import _read_receipt
from sentientos.local_model_authority import digest_payload
from sentientos.resident_developmental_cognition import _ordinary_chat_integer_experiences
from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
)
from work.export_rootless_cycle_evidence_manifest import persist_manifest
from work.preflight_ordinary_chat_retention import (
    _owner, _source_kinds_from_history,
)
from work.preflight_sibling_chat_histories import added_experience, archive
from work.ordinary_chat_transfer_model_identity import (
    normalize_source_model_identity,
    verify_model_artifact_identity_bridge_audit,
)


def collect_source_claims(cycle_paths: Sequence[Path], scratch_root: Path,
        model_identity_bridge_audit_path: Path
        ) -> list[dict[str, Any]]:
    """Archive and validate exactly three completed, distinct source cycles."""
    bridge_audit_sha256 = verify_model_artifact_identity_bridge_audit(
        model_identity_bridge_audit_path)
    if len(cycle_paths) != 3 or len({path.resolve() for path in cycle_paths}) != 3:
        raise ValueError("three distinct source-cycle paths are required")
    resolved_scratch = scratch_root.resolve(strict=False)
    if scratch_root.absolute() != resolved_scratch:
        raise ValueError("scratch root must not traverse symlinks")
    resolved_cycles = [path.resolve(strict=True) for path in cycle_paths]
    if any(resolved_scratch == cycle or resolved_scratch in cycle.parents
            or cycle in resolved_scratch.parents for cycle in resolved_cycles):
        raise ValueError("scratch root must be disjoint from source cycles")
    if scratch_root.exists() and (scratch_root.is_symlink()
            or not scratch_root.is_dir() or any(scratch_root.iterdir())):
        raise ValueError("scratch root must be absent or an empty real directory")
    scratch_root.mkdir(parents=True, exist_ok=True)

    claims: list[dict[str, Any]] = []
    record_ids: set[str] = set()
    run_ids: set[str] = set()
    for index, cycle in enumerate(cycle_paths, start=1):
        if cycle.is_symlink() or not cycle.is_dir():
            raise ValueError(f"source cycle {index} is not a real directory")
        _, receipt = _read_receipt(cycle)
        request = receipt.get("request")
        if not isinstance(request, dict):
            raise ValueError(f"source cycle {index} lacks its bound invocation request")

        resident_root = scratch_root / f"task-{index:02d}" / "resident-cognition"
        reg, terminal, _, _, history_files = archive(cycle, resident_root)
        if terminal.get("status") != "completed":
            raise ValueError(f"source cycle {index} is not completed")
        owner = _owner(resident_root,
            _source_kinds_from_history(resident_root / "history"),
            resident_root.parent, request)
        expected_correlation = (reg["run_id"]
            + ":objective-family-acquisition-writeback:resident-developmental-writeback")
        source_pairs = [(record, receipt_row) for record, receipt_row in
            owner.writeback.inspect_completed_records()
            if record.correlation_id == expected_correlation]
        if len(source_pairs) != 1:
            raise ValueError(f"source cycle {index} lacks one exact acquisition writeback")
        record, writeback_receipt = source_pairs[0]
        claim = added_experience(owner, record, writeback_receipt, reg)
        experience, = _ordinary_chat_integer_experiences(record.candidate)
        source_identity_digest = experience.get(
            "source_active_model_identity_digest")
        source_identity = dict(experience.get("source_active_model_identity") or {})
        if (not isinstance(source_identity_digest, str)
                or source_identity_digest != "sha256:" + digest_payload(
                    source_identity)):
            raise ValueError(f"source cycle {index} has no verified model identity digest")
        claim["source_active_model_identity_digest"] = source_identity_digest
        claim.update(normalize_source_model_identity(source_identity,
            verified_bridge_audit_sha256=bridge_audit_sha256))
        if experience.get("source_fact_id") is not None:
            claim["source_fact_id"] = experience["source_fact_id"]
        terminal_digest = hashlib.sha256(
            (cycle / "cycle-result.json").read_bytes()).hexdigest()
        claim.update({
            "source_cycle_id": reg["run_id"],
            "source_cycle_preregistration_digest": reg["preregistration_digest"],
            "source_cycle_terminal_digest": terminal_digest,
            "source_history_manifest_digest": digest_payload(history_files),
        })
        source_family = claim.get("task_family_id")
        if (source_family not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
                or FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS[source_family] != (2, 1)):
            raise ValueError(f"source cycle {index} used an unregistered or incompatible task family")
        examples = claim.get("examples")
        correct_rows = ([row for row in examples if isinstance(row, dict)
            and row.get("evaluator_correct") is True
            and row.get("abstained") is False]
            if isinstance(examples, list) else [])
        if len(correct_rows) < 3:
            raise ValueError(f"source cycle {index} lacks three score-bound correct support rows")
        if (claim["record_id"] in record_ids
                or claim["source_run_id"] in run_ids):
            raise ValueError("source cycles share a resident record or scored run")
        record_ids.add(claim["record_id"])
        run_ids.add(claim["source_run_id"])
        claims.append(claim)
    return claims


def _require_private_output_outside(output_path: Path, roots: Sequence[Path]) -> None:
    if output_path.is_symlink():
        raise ValueError("private claim output must not be a symlink")
    parent = output_path.parent.resolve(strict=True)
    if output_path.parent.absolute() != parent:
        raise ValueError("private claim output parent must not traverse symlinks")
    output = parent / output_path.name
    for root in roots:
        resolved_root = root.resolve(strict=False)
        if (output == resolved_root or resolved_root in output.parents
                or output in resolved_root.parents):
            raise ValueError("private claim output must be outside evidence roots")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, required=True,
        help="empty CPU scratch directory for immutable cycle archives")
    parser.add_argument("--model-identity-bridge-audit", type=Path, required=True,
        help="private audited legacy-to-layer model identity transition receipt")
    parser.add_argument("--output", type=Path, required=True,
        help="new private file for the claim bundle; raw claims are never printed")
    parser.add_argument("cycles", nargs=3, type=Path,
        help="three completed rootless cognition cycle directories")
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("private claim bundles require POSIX mode custody; run under WSL")
    _require_private_output_outside(args.output,
        [args.scratch, *args.cycles])
    claims = collect_source_claims(args.cycles, args.scratch,
        args.model_identity_bridge_audit.expanduser())
    bundle = {
        "schema": "sentientos.ordinary_chat_transfer_source_claims:v2",
        "source_claims_authenticated_by": [
            "invocation_receipt", "preregistration_and_terminal_binding",
            "cycle_archive_boundary", "resident_writeback_inspection",
            "source_run_digest", "source_score_digest",
            "source_model_identity_digest", "source_model_content_sha256",
            "source_manifest_sha256", "source_legacy_model_content_sha256",
            "source_semantic_artifact_identity", "source_configuration_digest",
            "source_legacy_artifact_size_bytes", "source_model_artifact_size_bytes",
            "source_model_identity_normalization",
            "model_artifact_identity_bridge_audit_sha256",
            "correct_scored_rows"],
        "inference_performed": False,
        "authority": False,
        "claims": claims,
    }
    persist_manifest(bundle, args.output)
    print(json.dumps({
        "schema": bundle["schema"],
        "claim_count": len(claims),
        "claims_digest": digest_payload(bundle),
        "private_claim_bundle_written": True,
        "inference_performed": False,
        "authority": False,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
