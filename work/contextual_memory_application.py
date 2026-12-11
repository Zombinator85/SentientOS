"""Apply an owner-verified source rule to support-free recurring targets.

This CPU-only path is a controlled synthetic system experiment. Source rules
are induced from source-task support, while target tasks expose only a context
binding, fresh probes, and the answer contract. The target owner audit
reconstructs the hidden rule mapping without returning it and verifies that a
stable context ID has one rule throughout the frozen cohort. This module
never opens target answer keys or grants resident authority.
"""
from __future__ import annotations

from collections.abc import Mapping
import argparse
import json
import os
from pathlib import Path
import re
from typing import Any

from work.audit_affine_support_owner_receipts import _read, verify_cohort
from work.executable_developmental_candidate import (
    AFFINE_FAMILY, _digest, evaluate, verify,
)


CERTIFICATE_SCHEMA = "sentientos.contextual_memory_applicability_certificate:v1"
PAIR_SCHEMA = "sentientos.contextual_memory_answer_pair:v1"


def _task_root(cohort: Path, task_row: Mapping[str, Any]) -> Path:
    pair, scale = task_row.get("pair_index"), task_row.get("scale")
    if (type(pair) is not int or pair < 1
            or not isinstance(scale, str) or scale not in {"low", "high"}):
        raise ValueError("contextual_memory_task_location_invalid")
    return cohort / "contexts" / f"context-pair-{pair:02d}" / (
        f"magnitude-pair-{pair:02d}-{scale}")


def certify_contextual_rule_selection(*, cohort: Path,
        target_task_digest: str) -> dict[str, Any]:
    """Select one source candidate only for its owner-verified stable context.

    The full source roster comes from the frozen cohort manifest; callers
    cannot omit inconvenient candidates. Target tasks must contain no support
    examples. Changed contexts and contexts with no source candidate abstain.
    """
    if not isinstance(cohort, Path) or not isinstance(target_task_digest, str):
        raise ValueError("contextual_memory_selection_inputs_invalid")
    if cohort.is_symlink():
        raise ValueError("contextual_memory_cohort_invalid")
    root = cohort.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("contextual_memory_cohort_invalid")

    audit = verify_cohort(root)
    manifest, _manifest_sha = _read(root / "cohort-manifest.json")
    rows = manifest.get("tasks")
    if not isinstance(rows, list):
        raise ValueError("contextual_memory_task_roster_invalid")
    target_rows = [row for row in rows
        if isinstance(row, Mapping)
        and row.get("task_digest") == target_task_digest]
    if len(target_rows) != 1 or target_rows[0].get("role") not in {
            "positive_target", "negative_target"}:
        raise ValueError("contextual_memory_target_task_not_unique")
    target_row = target_rows[0]
    context_condition = target_row.get("context_condition")
    if context_condition not in {"recurring", "changed", "unseen"}:
        raise ValueError("contextual_memory_target_condition_invalid")
    target_root = _task_root(root, target_row)
    target_request, _request_sha = _read(
        target_root / "target-request" / "target-request.json")
    descriptor = target_request.get("task_descriptor")
    support = target_request.get("target_support_examples")
    if (not isinstance(descriptor, Mapping)
            or descriptor.get("task_digest") != target_task_digest
            or descriptor.get("task_family_id") != AFFINE_FAMILY
            or target_request.get("schema_version")
                != "sentientos.affine_verified_guideline_request:v1"
            or not isinstance(support, list) or support
            or target_request.get("answer_keys_included") is not False
            or target_request.get("target_probes_included") is not True
            or target_request.get("candidate_authority") is not False
            or target_request.get("model_inference_performed") is not False
            or target_request.get("resident_integration") is not False):
        raise ValueError("contextual_memory_target_not_support_free")
    context_id = descriptor.get("recurrence_context_id")
    context_status = descriptor.get("recurrence_context_status")
    if (not isinstance(context_id, str)
            or re.fullmatch(r"ctx_[0-9a-f]{64}", context_id) is None
            or context_status not in {"stable", "changed"}):
        raise ValueError("contextual_memory_target_context_invalid")
    if ((context_condition == "recurring" and context_status != "stable")
            or (context_condition == "changed" and context_status != "changed")
            or (context_condition == "unseen" and context_status != "stable")):
        raise ValueError("contextual_memory_target_condition_status_mismatch")

    audited_tasks = audit.get("verified_tasks")
    target_audit_rows = [row for row in audited_tasks
        if isinstance(row, Mapping)
        and row.get("task_digest") == target_task_digest]
    if (len(target_audit_rows) != 1
            or target_audit_rows[0].get("recurrence_context_id") != context_id
            or target_audit_rows[0].get("recurrence_context_status")
                != context_status
            or target_audit_rows[0].get(
                "recurrence_context_binding_verified") is not True
            or target_audit_rows[0].get("context_rule_binding_verified") is not True):
        raise ValueError("contextual_memory_target_owner_binding_invalid")
    target_receipt = target_audit_rows[0].get(
        "context_rule_binding_receipt_digest")
    if (not isinstance(target_receipt, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", target_receipt) is None):
        raise ValueError("contextual_memory_target_owner_receipt_invalid")

    source_rows = [row for row in rows if isinstance(row, Mapping)
        and row.get("role") == "source"]
    verified_audit_by_digest = {row.get("task_digest"): row
        for row in audited_tasks if isinstance(row, Mapping)}
    candidates: list[dict[str, Any]] = []
    for source_row in source_rows:
        source_digest = source_row.get("task_digest")
        owner_row = verified_audit_by_digest.get(source_digest)
        if (not isinstance(source_digest, str)
                or not isinstance(owner_row, Mapping)
                or owner_row.get("role") != "source"):
            raise ValueError("contextual_memory_source_owner_binding_invalid")
        source_root = _task_root(root, source_row)
        source_request, _source_request_sha = _read(
            source_root / "target-request" / "target-request.json")
        candidate, _candidate_sha = _read(
            source_root / "executable-developmental-candidate.json")
        verification = verify(candidate, source_request)
        activation = candidate.get("activation")
        if not isinstance(activation, Mapping):
            raise ValueError("contextual_memory_source_candidate_invalid")
        source_context_id = activation.get("recurrence_context_id")
        source_context_status = activation.get("recurrence_context_status")
        if (source_context_id != owner_row.get("recurrence_context_id")
                or source_context_status != owner_row.get(
                    "recurrence_context_status")
                or owner_row.get("recurrence_context_binding_verified") is not True
                or owner_row.get("context_rule_binding_verified") is not True):
            raise ValueError("contextual_memory_source_context_owner_mismatch")
        candidates.append({
            "candidate": candidate,
            "candidate_digest": candidate.get("candidate_digest"),
            "source_task_digest": source_digest,
            "source_owner_receipt_digest": owner_row.get(
                "context_rule_binding_receipt_digest"),
            "source_verification_status": verification["status"],
            "same_context": source_context_id == context_id,
            "stable_source": source_context_status == "stable",
        })

    matches = [row for row in candidates
        if row["same_context"] and row["stable_source"]]
    rules = { _digest(dict(row["candidate"]["mechanism"])) for row in matches }
    if context_status != "stable":
        status, reason, selected = (
            "withheld", "target_context_marked_changed", None)
    elif not matches:
        status, reason, selected = (
            "withheld", "no_owner_verified_source_for_context", None)
    elif len(rules) != 1:
        status, reason, selected = (
            "withheld", "conflicting_source_rules_for_context", None)
    else:
        status, reason = "one_context_rule_selected", "unique_stable_context_rule"
        selected = min(matches, key=lambda row: row["candidate_digest"])

    body = {
        "schema_version": CERTIFICATE_SCHEMA,
        "status": status,
        "decision_reason": reason,
        "target_task_digest": target_task_digest,
        "target_task_family_id": AFFINE_FAMILY,
        "target_probe_set_digest": _digest(descriptor.get("probe_inputs")),
        "target_support_count": 0,
        "target_context_id": context_id,
        "target_context_status": context_status,
        "context_condition": context_condition,
        "target_context_owner_receipt_digest": target_receipt,
        "target_support_owner_audit_digest": audit.get("audit_digest"),
        "cohort_manifest_digest": audit.get("cohort_manifest_digest"),
        "source_candidate_evidence": [{key: value for key, value in row.items()
            if key != "candidate"} for row in candidates],
        "selected_candidate_digest": (selected["candidate_digest"]
            if selected is not None else None),
        "selected_source_task_digest": (selected["source_task_digest"]
            if selected is not None else None),
        "selected_rule_digest": (_digest(dict(
            selected["candidate"]["mechanism"]))
            if selected is not None else None),
        "answer_keys_read": False,
        "target_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "certificate_digest": _digest(body)}


def verify_contextual_rule_selection(certificate: Mapping[str, Any], *,
        cohort: Path, target_task_digest: str) -> dict[str, Any]:
    """Recompute target and complete source roster before applying a rule."""
    expected = certify_contextual_rule_selection(cohort=cohort,
        target_task_digest=target_task_digest)
    if not isinstance(certificate, Mapping) or dict(certificate) != expected:
        raise ValueError("contextual_memory_certificate_binding_invalid")
    return {"status": "contextual_memory_certificate_reverified",
        "certificate_digest": expected["certificate_digest"],
        "selected_candidate_digest": expected["selected_candidate_digest"],
        "selected": expected["selected_candidate_digest"] is not None,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False}


def _execute_optional_rule(rule: Mapping[str, Any] | None,
        probes: list[int]) -> list[int | None]:
    """Use one bounded executor for both rule-present and rule-absent arms."""
    if rule is None:
        return [None for _ in probes]
    return [evaluate(rule, probe) for probe in probes]


def prepare_answer_pair(*, cohort: Path,
        target_task_digest: str) -> dict[str, Any]:
    """Freeze current-only and history-enabled CPU outputs without key access.

    Both policies use this module's same bounded interpreter. The current-only
    policy has no retained candidate and abstains on unidentifiable targets;
    the history-enabled policy computes only after the owner certificate
    selects a unique stable-context candidate.
    """
    certificate = certify_contextual_rule_selection(cohort=cohort,
        target_task_digest=target_task_digest)
    checked = verify_contextual_rule_selection(certificate, cohort=cohort,
        target_task_digest=target_task_digest)
    root = cohort.resolve(strict=True)
    manifest, _ = _read(root / "cohort-manifest.json")
    task_row = next(row for row in manifest["tasks"]
        if row.get("task_digest") == target_task_digest)
    target_root = _task_root(root, task_row)
    request, _ = _read(target_root / "target-request" / "target-request.json")
    probes = request["task_descriptor"]["probe_inputs"]
    current_only = _execute_optional_rule(None, probes)
    selected_digest = checked["selected_candidate_digest"]
    if selected_digest is None:
        history_answers = _execute_optional_rule(None, probes)
    else:
        source_row = next(row for row in manifest["tasks"]
            if row.get("task_digest") == certificate[
                "selected_source_task_digest"])
        source_root = _task_root(root, source_row)
        source_request, _ = _read(
            source_root / "target-request" / "target-request.json")
        candidate, _ = _read(
            source_root / "executable-developmental-candidate.json")
        verify(candidate, source_request)
        if candidate.get("candidate_digest") != selected_digest:
            raise ValueError("contextual_memory_selected_candidate_changed")
        rule = candidate.get("mechanism")
        history_answers = _execute_optional_rule(rule, probes)
    body = {
        "schema_version": PAIR_SCHEMA,
        "status": "contextual_memory_cpu_answer_pair_frozen",
        "target_task_digest": target_task_digest,
        "context_condition": certificate["context_condition"],
        "target_probe_set_digest": _digest(probes),
        "applicability_certificate_digest": certificate[
            "certificate_digest"],
        "applicability_status": certificate["status"],
        "applicability_selected": checked["selected"],
        "executor": "sentientos.integer_rule_dsl:v1",
        "current_only_answers": current_only,
        "history_enabled_answers": history_answers,
        "current_only_answer_digest": _digest(current_only),
        "history_enabled_answer_digest": _digest(history_answers),
        "target_answer_key_opened": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "pair_digest": _digest(body)}


def prepare_answer_pairs(*, cohort: Path) -> dict[str, Any]:
    """Freeze CPU answer vectors for every target, without opening keys."""
    root = cohort.resolve(strict=True)
    audit = verify_cohort(root)
    manifest, _ = _read(root / "cohort-manifest.json")
    targets = sorted((row for row in manifest["tasks"]
        if row.get("role") in {"positive_target", "negative_target"}),
        key=lambda row: row["task_digest"])
    pairs = [prepare_answer_pair(cohort=root,
        target_task_digest=row["task_digest"]) for row in targets]
    body = {
        "schema_version": "sentientos.contextual_memory_answer_pair_bundle:v1",
        "status": "all_contextual_memory_cpu_answer_pairs_frozen",
        "cohort_manifest_digest": audit["cohort_manifest_digest"],
        "owner_audit_digest": audit["audit_digest"],
        "target_task_digests": [row["task_digest"] for row in targets],
        "target_task_roster_digest": _digest([
            row["task_digest"] for row in targets]),
        "answer_pairs": pairs,
        "answer_pair_digests": [row["pair_digest"] for row in pairs],
        "answer_key_opened": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "bundle_digest": _digest(body)}


def write_answer_pairs(*, cohort: Path, output: Path) -> dict[str, Any]:
    """Persist a private, create-once answer-pair bundle for later scoring."""
    if output.exists() or output.is_symlink():
        raise ValueError("contextual_memory_answer_bundle_output_must_be_new")
    bundle = prepare_answer_pairs(cohort=cohort)
    output = output.absolute()
    if not output.parent.is_dir() or output.parent.is_symlink():
        raise ValueError("contextual_memory_answer_bundle_parent_invalid")
    raw = json.dumps(bundle, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(output, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"status": bundle["status"],
        "bundle_digest": bundle["bundle_digest"],
        "target_task_count": len(bundle["target_task_digests"]),
        "answer_key_opened": False,
        "output_path": str(output)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(write_answer_pairs(cohort=args.cohort,
        output=args.output), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
