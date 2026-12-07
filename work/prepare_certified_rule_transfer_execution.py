"""Freeze bounded DSL executions only for independently supported rule matches."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.executable_developmental_candidate import induce, execute, verify
from work.negative_guidance_intervention import digest
from work.audit_affine_support_owner_receipts import verify_cohort
from work.verified_guideline_applicability import verify_certificate


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("transfer_execution_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("transfer_execution_json_invalid")
    return value


def _write(path: Path, value: dict[str, Any]) -> None:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def prepare(*, cohort: Path, certificate_audit: Path,
        design_audit: Path, output_root: Path) -> dict[str, Any]:
    cohort = cohort.resolve(strict=True)
    manifest = _read(cohort / "cohort-manifest.json")
    support_owner_audit = verify_cohort(cohort)
    manifest_body = dict(manifest)
    manifest_digest = manifest_body.pop("manifest_digest", None)
    if manifest_digest != digest(manifest_body):
        raise ValueError("transfer_execution_manifest_invalid")
    if manifest.get("support_design") != "independent_source_target_support":
        raise ValueError("transfer_execution_requires_independent_support")
    design = _read(design_audit.resolve(strict=True)
        / "affine-support-design-audit.json")
    design_body = dict(design)
    design_digest = design_body.pop("audit_digest", None)
    if (design_digest != digest(design_body)
            or design.get("cohort_manifest_digest") != manifest_digest
            or design.get("status") != "source_target_support_and_probe_sets_are_disjoint"):
        raise ValueError("transfer_execution_design_audit_invalid")
    bank = _read(cohort / "source-guideline-bank.json")
    reference = _read(cohort / "applicability-reference.json")
    cert_bundle = _read(certificate_audit.resolve(strict=True)
        / "applicability-certificates.json")
    cert_body = dict(cert_bundle)
    cert_audit_digest = cert_body.pop("audit_digest", None)
    if (cert_audit_digest != digest(cert_body)
            or cert_bundle.get("cohort_manifest_digest") != manifest_digest
            or cert_bundle.get("bank_digest") != bank.get("bank_digest")
            or cert_bundle.get("reference_digest") != reference.get("reference_digest")
            or cert_bundle.get("status") != "all_certificates_reverified_and_match_frozen_answer_free_reference"):
        raise ValueError("transfer_execution_certificate_audit_invalid")
    certificate_by_call = {row["selector_call_id"]: row["certificate"]
        for row in cert_bundle.get("certificates", [])}
    request_bundle = _read(cohort / "selector-requests.json")
    requests = request_bundle.get("requests")
    if not isinstance(requests, list) or set(certificate_by_call) != {
            row["selector_call_id"] for row in requests}:
        raise ValueError("transfer_execution_call_roster_invalid")
    task_by_digest = {row["task_digest"]: row
        for row in manifest.get("tasks", [])}
    source_candidates: dict[str, dict[str, Any]] = {}
    source_bindings = []
    for guideline in bank.get("guidelines", []):
        source_task_digest = next((row["task_digest"] for row in bank["source_tasks"]
            if row["candidate_digest"] == guideline["candidate_record_digest"]), None)
        source_row = task_by_digest.get(source_task_digest or "")
        if not source_row or source_row.get("role") != "source":
            raise ValueError("transfer_execution_source_task_missing")
        source_root = cohort / "contexts" / f"context-pair-{source_row['pair_index']:02d}" / f"magnitude-pair-{source_row['pair_index']:02d}-low"
        source_candidate = _read(source_root / "executable-developmental-candidate.json")
        source_request = _read(source_root / "target-request" / "target-request.json")
        verify(source_candidate, source_request)
        if source_candidate.get("candidate_digest") != guideline["candidate_record_digest"]:
            raise ValueError("transfer_execution_source_candidate_binding_invalid")
        source_candidates[guideline["guideline_id"]] = source_candidate
        source_bindings.append({"guideline": guideline,
            "candidate": source_candidate, "source_request": source_request})
    rows = []
    for request in requests:
        selector_id = request["selector_call_id"]
        task = task_by_digest.get(request["task_digest"])
        if not task or task.get("role") not in {"positive_target", "negative_target"}:
            raise ValueError("transfer_execution_target_task_invalid")
        pair = task["pair_index"]
        target_root = cohort / "contexts" / f"context-pair-{pair:02d}" / f"magnitude-pair-{pair:02d}-{task['scale']}"
        target_request = _read(target_root / "target-request" / "target-request.json")
        certificate = certificate_by_call[selector_id]
        checked = verify_certificate(certificate,
            target_request=target_request, source_bindings=source_bindings)
        selected = checked["selected_guideline_ids"]
        if len(selected) > 1:
            raise ValueError("transfer_execution_ambiguous_source_selection")
        descriptor = target_request["task_descriptor"]
        if not selected:
            rows.append({"selector_call_id": selector_id,
                "target_task_digest": descriptor["task_digest"],
                "target_support_digest": task["support_digest"],
                "certificate_digest": certificate["certificate_digest"],
                "decision": "withheld_no_matching_source_candidate",
                "candidate_digest": None, "mechanism_digest": None,
                "answers": None, "candidate_authority": False,
                "execution_authority": False, "resident_integration": False})
            continue
        guideline_id = selected[0]
        source_candidate = source_candidates[guideline_id]
        target_induction = induce(target_request)
        if target_induction.get("status") != "unique_bounded_candidate_induced":
            raise ValueError("transfer_execution_target_rule_not_unique")
        target_candidate = target_induction["candidate"]
        verify(target_candidate, target_request)
        if target_candidate.get("mechanism") != source_candidate.get("mechanism"):
            raise ValueError("transfer_execution_mechanism_mismatch")
        answers = execute(target_candidate, request=target_request,
            task_family_id=descriptor["task_family_id"],
            task_digest=descriptor["task_digest"],
            probe_inputs=descriptor["probe_inputs"])
        if answers.get("status") != "candidate_executed_for_bound_task":
            raise ValueError("transfer_execution_target_candidate_not_executed")
        rows.append({"selector_call_id": selector_id,
            "target_task_digest": descriptor["task_digest"],
            "target_support_digest": task["support_digest"],
            "certificate_digest": certificate["certificate_digest"],
            "decision": "executed_reinduced_target_candidate_after_exact_source_match",
            "source_guideline_id": guideline_id,
            "source_candidate_digest": source_candidate["candidate_digest"],
            "candidate_digest": target_candidate["candidate_digest"],
            "mechanism_digest": digest(target_candidate["mechanism"]),
            "probe_set_digest": digest(sorted(descriptor["probe_inputs"])),
            "answers": answers["answers"],
            "answer_digest": answers["answer_digest"],
            "candidate_authority": False, "execution_authority": False,
            "resident_integration": False})
    if output_root.exists() or output_root.is_symlink():
        raise ValueError("transfer_execution_output_root_exists")
    output_root.mkdir(mode=0o700, parents=True)
    os.chmod(output_root, 0o700)
    body = {"schema_version": "sentientos.certified_rule_transfer_execution:v1",
        "status": "target_candidates_reinduced_and_executed_only_after_verified_source_match",
        "cohort_manifest_digest": manifest_digest,
        "design_audit_digest": design_digest,
        "certificate_audit_digest": cert_audit_digest,
        "support_owner_audit_digest": support_owner_audit["audit_digest"],
        "bank_digest": bank["bank_digest"],
        "applicability_reference_digest": reference["reference_digest"],
        "target_count": len(rows),
        "selected_and_executed_count": sum(row["answers"] is not None for row in rows),
        "withheld_count": sum(row["answers"] is None for row in rows),
        "targets": rows, "answer_keys_read": False,
        "target_outcomes_read": False, "support_oracle_read": True,
        "probe_scoring_keys_opened": False, "model_inference_performed": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    body["result_digest"] = digest(body)
    _write(output_root / "transfer-execution.json", body)
    return {"status": body["status"],
        "selected_and_executed_count": body["selected_and_executed_count"],
        "withheld_count": body["withheld_count"],
        "answer_keys_read": False,
        "result_digest": body["result_digest"],
        "output_root": str(output_root)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--certificate-audit", type=Path, required=True)
    parser.add_argument("--design-audit", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(cohort=args.cohort,
        certificate_audit=args.certificate_audit,
        design_audit=args.design_audit, output_root=args.output_root),
        sort_keys=True))
