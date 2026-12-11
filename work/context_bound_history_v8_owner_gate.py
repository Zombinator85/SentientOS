"""Versioned target-owner receipt and context gate for affine task v8.

This module contains no model client and never reads a target scoring key or
held-out output. The target builder creates a receipt over the exact public
request; the verifier reopens only the private context roster and its key.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from scripts.prepare_variable_mapping_source_task import (
    _read_private_variable_mapping_key,
    _read_private_variable_mapping_roster,
    _source_recurrence_context_id,
    _source_unseen_recurrence_context_id,
    load_verified_source_cohort_plan,
    load_verified_source_task_plan,
)
from work.build_context_bound_history_response_pair import (
    _validate_request,
    build_pair,
)
from work.negative_guidance_intervention import digest
from work.verified_history_support_evidence import (
    BUNDLE_SCHEMA,
    verify_context_bound_history_source_plans,
    verify_verified_history_rule,
)


OWNER_RECEIPT_SCHEMA = "sentientos.affine_v8_target_owner_receipt:v1"
OWNER_PROOF_SCHEMA = "sentientos.affine_v8_target_owner_proof:v1"
RETRIEVAL_DECISION_SCHEMA = "sentientos.affine_v8_context_retrieval_decision:v1"
SOURCE_OWNER_PROOF_SCHEMA = "sentientos.affine_v8_source_owner_proof:v1"
CONDITIONS = frozenset({"recurring", "changed", "unseen", "foreign_recurring"})
_TARGET_OWNER_PROOF_FIELDS = frozenset({
    "schema_version", "status", "task_digest", "target_request_digest",
    "target_request_sha256", "owner_receipt_digest", "context_condition",
    "candidate_source_pair_id", "context_owner_pair_id",
    "recurrence_context_id", "recurrence_context_status",
    "context_roster_digest", "probe_count", "probe_inputs",
    "target_support_example_count", "target_scoring_key_opened",
    "target_heldout_outputs_read", "model_inference_performed",
    "candidate_authority", "execution_authority", "resident_integration",
    "proof_digest",
})
_SOURCE_OWNER_PROOF_FIELDS = frozenset({
    "schema_version", "status", "owner_verified", "source_candidate_digest",
    "source_rule_digest", "source_task_digests",
    "source_task_digest_set_digest", "source_task_family_id", "task_family_id",
    "source_context_binding_receipt_digest", "context_binding_receipt_digest",
    "source_cohort_plan_digest", "source_roster_digest",
    "source_task_plan_digest_set_digest", "recurrence_context_id",
    "recurrence_context_status", "probe_inputs", "probe_count",
    "candidate_authority", "execution_authority", "resident_integration",
    "proof_digest",
})
_HEX_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _private_file(path: Path, *, workspace: Path,
        maximum_bytes: int) -> bytes:
    if path.is_symlink() or workspace.is_symlink():
        raise ValueError("v8_owner_input_symlink")
    workspace = workspace.resolve(strict=True)
    workspace_metadata = workspace.stat()
    if (not workspace.is_dir()
            or stat.S_IMODE(workspace_metadata.st_mode) & 0o077):
        raise ValueError("v8_owner_workspace_not_private")
    resolved = path.resolve(strict=True)
    if workspace not in resolved.parents:
        raise ValueError("v8_owner_private_input_invalid")
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("v8_owner_nofollow_unsupported")
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(resolved, flags)
    except OSError as exc:
        raise ValueError("v8_owner_private_input_invalid") from exc
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode)
                or stat.S_IMODE(before.st_mode) & 0o077
                or before.st_size > maximum_bytes or before.st_nlink != 1):
            raise ValueError("v8_owner_private_input_invalid")
        raw = stream.read(maximum_bytes + 1)
        after = os.fstat(stream.fileno())
    before_identity = (before.st_dev, before.st_ino, before.st_nlink,
        before.st_mode, before.st_size, before.st_mtime_ns,
        before.st_ctime_ns)
    after_identity = (after.st_dev, after.st_ino, after.st_nlink,
        after.st_mode, after.st_size, after.st_mtime_ns,
        after.st_ctime_ns)
    try:
        resolved_name = os.stat(resolved, follow_symlinks=False)
        input_name = os.stat(path, follow_symlinks=False)
    except OSError as exc:
        raise ValueError("v8_owner_input_name_changed") from exc
    if (len(raw) > maximum_bytes or len(raw) != after.st_size
            or before_identity != after_identity
            or not stat.S_ISREG(resolved_name.st_mode)
            or not stat.S_ISREG(input_name.st_mode)
            or resolved_name.st_nlink != 1 or input_name.st_nlink != 1
            or stat.S_IMODE(resolved_name.st_mode) & 0o077
            or stat.S_IMODE(input_name.st_mode) & 0o077
            or any((named.st_dev, named.st_ino, named.st_nlink,
                named.st_mode, named.st_size, named.st_mtime_ns,
                named.st_ctime_ns) != (after.st_dev, after.st_ino,
                after.st_nlink, after.st_mode, after.st_size,
                after.st_mtime_ns, after.st_ctime_ns)
                for named in (resolved_name, input_name))):
        raise ValueError("v8_owner_input_changed")
    return raw


def _require_digest(value: Any, label: str) -> str:
    if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
        raise ValueError(label)
    return value


def _require_hex_sha256(value: Any, label: str) -> str:
    if not isinstance(value, str) or _HEX_SHA256.fullmatch(value) is None:
        raise ValueError(label)
    return value


def _context_assignment(*, request: Mapping[str, Any],
        request_file_bytes: bytes, target_row: Mapping[str, Any],
        roster_path: Path, key_path: Path, workspace: Path,
        expected_roster_file_sha256: str,
        expected_key_file_sha256: str) -> dict[str, Any]:
    roster_raw = _private_file(roster_path, workspace=workspace,
        maximum_bytes=8 * 1024 * 1024)
    key_raw = _private_file(key_path, workspace=workspace, maximum_bytes=4096)
    roster_file_sha256 = hashlib.sha256(roster_raw).hexdigest()
    key_file_sha256 = hashlib.sha256(key_raw).hexdigest()
    if (roster_file_sha256 != expected_roster_file_sha256
            or key_file_sha256 != expected_key_file_sha256):
        raise ValueError("v8_owner_context_custody_mismatch")

    roster = _read_private_variable_mapping_roster(roster_path)
    key, read_key_sha256 = _read_private_variable_mapping_key(key_path)
    import json
    try:
        roster_from_custodied_bytes = json.loads(roster_raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("v8_owner_context_roster_invalid") from exc
    if not isinstance(target_row, Mapping) or roster != roster_from_custodied_bytes:
        raise ValueError("v8_owner_context_roster_changed")
    seed = roster.get("roster_seed")
    roster_digest = roster.get("roster_digest")
    roster_pairs = roster.get("pairs")
    pair_id = target_row.get("context_owner_pair_id")
    candidate_pair_id = target_row.get("candidate_source_pair_id")
    condition = target_row.get("context_condition")
    if (read_key_sha256 != "sha256:" + key_file_sha256
            or type(seed) is not int
            or not isinstance(roster_digest, str)
            or not isinstance(roster_pairs, list)
            or any(not isinstance(row, Mapping) for row in roster_pairs)
            or not isinstance(pair_id, str)
            or not isinstance(candidate_pair_id, str)
            or condition not in CONDITIONS):
        raise ValueError("v8_owner_context_assignment_invalid")
    roster_pair_ids = {row.get("pair_id") for row in roster_pairs}
    if pair_id not in roster_pair_ids or candidate_pair_id not in roster_pair_ids:
        raise ValueError("v8_owner_context_pair_outside_roster")

    if condition == "foreign_recurring":
        if pair_id == candidate_pair_id:
            raise ValueError("v8_owner_foreign_context_not_foreign")
        expected_id = _source_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=pair_id)
        expected_status = "stable"
    elif condition == "unseen":
        if pair_id != candidate_pair_id:
            raise ValueError("v8_owner_unseen_context_owner_invalid")
        expected_id = _source_unseen_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=pair_id)
        expected_status = "unseen"
    else:
        if pair_id != candidate_pair_id:
            raise ValueError("v8_owner_local_context_owner_invalid")
        expected_id = _source_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=pair_id)
        expected_status = "stable" if condition == "recurring" else "changed"

    if request.get("schema_version") not in {
            "sentientos.affine_verified_guideline_request:v2",
            "sentientos.affine_verified_guideline_request:v3"}:
        raise ValueError("v8_owner_request_schema_invalid")
    descriptor, probes, task_digest = _validate_request(request)
    expected_request_bytes = (json_dumps_canonical(request) + "\n").encode(
        "utf-8")
    if request_file_bytes != expected_request_bytes:
        raise ValueError("v8_owner_request_bytes_noncanonical")
    if (target_row.get("task_digest") != task_digest
            or descriptor.get("recurrence_context_id") != expected_id
            or descriptor.get("recurrence_context_status") != expected_status
            or len(probes) != 12):
        raise ValueError("v8_owner_request_context_mismatch")
    return {
        "task_digest": task_digest,
        "target_request_digest": digest(dict(request)),
        "target_request_sha256": hashlib.sha256(request_file_bytes).hexdigest(),
        "context_condition": condition,
        "candidate_source_pair_id": candidate_pair_id,
        "context_owner_pair_id": pair_id,
        "recurrence_context_id": expected_id,
        "recurrence_context_status": expected_status,
        "context_roster_digest": roster_digest,
        "context_roster_file_sha256": roster_file_sha256,
        "context_key_file_sha256": key_file_sha256,
        "probe_inputs": list(probes),
        "probe_count": len(probes),
        "target_support_example_count": 0,
    }


def json_dumps_canonical(value: Any) -> str:
    import json
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False)


def create_target_owner_receipt(*, request: Mapping[str, Any],
        request_file_bytes: bytes, target_row: Mapping[str, Any],
        roster_path: Path, key_path: Path,
        workspace: Path, precommit_digest: str,
        expected_roster_file_sha256: str, expected_key_file_sha256: str,
        builder_source_sha256: str) -> dict[str, Any]:
    """Create the v8 owner receipt while target truth remains in builder custody."""
    body_inputs = _context_assignment(request=request,
        request_file_bytes=request_file_bytes, target_row=target_row,
        roster_path=roster_path, key_path=key_path, workspace=workspace,
        expected_roster_file_sha256=expected_roster_file_sha256,
        expected_key_file_sha256=expected_key_file_sha256)
    _require_digest(precommit_digest, "v8_owner_precommit_digest_invalid")
    _require_hex_sha256(builder_source_sha256,
        "v8_owner_builder_source_digest_invalid")
    body = {
        "schema_version": OWNER_RECEIPT_SCHEMA,
        "status": "v8_support_free_target_issued_by_bound_builder",
        **body_inputs,
        "precommit_digest": precommit_digest,
        "builder_source_sha256": builder_source_sha256,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "receipt_digest": digest(body)}


def verify_target_owner_receipt(*, receipt: Mapping[str, Any],
        request: Mapping[str, Any], request_file_bytes: bytes,
        target_row: Mapping[str, Any],
        roster_path: Path, key_path: Path, workspace: Path,
        precommit_digest: str, expected_roster_file_sha256: str,
        expected_key_file_sha256: str, expected_builder_source_sha256: str
        ) -> dict[str, Any]:
    expected = create_target_owner_receipt(request=request,
        request_file_bytes=request_file_bytes,
        target_row=target_row, roster_path=roster_path, key_path=key_path,
        workspace=workspace, precommit_digest=precommit_digest,
        expected_roster_file_sha256=expected_roster_file_sha256,
        expected_key_file_sha256=expected_key_file_sha256,
        builder_source_sha256=expected_builder_source_sha256)
    if not isinstance(receipt, Mapping) or dict(receipt) != expected:
        raise ValueError("v8_owner_receipt_binding_invalid")
    proof_body = {
        "schema_version": OWNER_PROOF_SCHEMA,
        "status": "v8_target_request_and_context_owner_reverified",
        "task_digest": expected["task_digest"],
        "target_request_digest": expected["target_request_digest"],
        "target_request_sha256": expected["target_request_sha256"],
        "owner_receipt_digest": expected["receipt_digest"],
        "context_condition": expected["context_condition"],
        "candidate_source_pair_id": expected["candidate_source_pair_id"],
        "context_owner_pair_id": expected["context_owner_pair_id"],
        "recurrence_context_id": expected["recurrence_context_id"],
        "recurrence_context_status": expected[
            "recurrence_context_status"],
        "context_roster_digest": expected["context_roster_digest"],
        "probe_count": expected["probe_count"],
        "probe_inputs": expected["probe_inputs"],
        "target_support_example_count": 0,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**proof_body, "proof_digest": digest(proof_body)}


def verify_source_owner_proof(*, owner: Any, source_packet: Mapping[str, Any],
        source_rule_candidate: Mapping[str, Any], source_task_family_id: str,
        source_cohort_plan_path: Path, source_roster_path: Path,
        source_key_path: Path, source_fact_id: str | None = None
        ) -> dict[str, Any]:
    """Reopen candidate history and every bound source task plan."""
    if source_task_family_id != "integer_affine_prediction":
        raise ValueError("v8_source_owner_task_family_invalid")
    history_audit = verify_verified_history_rule(owner,
        candidate=source_rule_candidate, packet=source_packet,
        task_family_id=source_task_family_id, source_fact_id=source_fact_id)
    context_audit = verify_context_bound_history_source_plans(
        owner=owner, candidate=source_rule_candidate, packet=source_packet,
        task_family_id=source_task_family_id,
        source_cohort_plan_path=source_cohort_plan_path,
        source_roster_path=source_roster_path,
        source_key_path=source_key_path, source_fact_id=source_fact_id)
    if (history_audit.get("candidate_digest")
            != source_rule_candidate.get("candidate_digest")
            or context_audit.get("source_candidate_digest")
                != source_rule_candidate.get("candidate_digest")
            or context_audit.get("source_task_rule_matches_private_plans")
                is not True):
        raise ValueError("v8_source_owner_reverification_mismatch")

    source_packets = (source_packet.get("source_packets")
        if source_packet.get("schema_version") == BUNDLE_SCHEMA
        else [source_packet])
    if not isinstance(source_packets, list) or not source_packets:
        raise ValueError("v8_source_owner_packet_roster_invalid")
    source_task_digests = sorted({row.get("source_task_digest")
        for row in source_packets if isinstance(row, Mapping)})
    if (len(source_task_digests) != len(source_packets)
            or any(not isinstance(value, str)
                or _SHA256.fullmatch(value) is None
                for value in source_task_digests)):
        raise ValueError("v8_source_owner_task_digest_roster_invalid")

    cohort = load_verified_source_cohort_plan(
        cohort_plan_path=source_cohort_plan_path, target_plan_path=None,
        roster_path=source_roster_path, key_path=source_key_path)
    slots = cohort.get("source_slots")
    if not isinstance(slots, list):
        raise ValueError("v8_source_owner_plan_roster_invalid")
    probes: set[int] = set()
    source_plan_digests: set[str] = set()
    cohort_root = source_cohort_plan_path.resolve(strict=True).parent
    for task_digest in source_task_digests:
        matching = [row for row in slots if isinstance(row, Mapping)
            and row.get("task_digest") == task_digest]
        if len(matching) != 1:
            raise ValueError("v8_source_owner_task_not_unique")
        relative = Path(str(matching[0].get("plan_path", "")))
        if (relative.is_absolute() or relative.is_symlink()
                or len(relative.parts) != 2
                or relative.parts[0] != "source-task-plans"):
            raise ValueError("v8_source_owner_plan_path_invalid")
        unresolved_plan_path = cohort_root / relative
        if any((cohort_root.joinpath(*relative.parts[:index])).is_symlink()
                for index in range(1, len(relative.parts) + 1)):
            raise ValueError("v8_source_owner_plan_path_invalid")
        plan_path = unresolved_plan_path.resolve(strict=True)
        try:
            plan_path.relative_to(cohort_root)
        except ValueError as exc:
            raise ValueError("v8_source_owner_plan_path_invalid") from exc
        plan, task = load_verified_source_task_plan(
            plan_path=plan_path, roster_path=source_roster_path,
            key_path=source_key_path)
        descriptor = task.public_descriptor()
        task_probes = descriptor.get("probe_inputs")
        if (descriptor.get("task_digest") != task_digest
                or descriptor.get("recurrence_context_id")
                    != context_audit.get("recurrence_context_id")
                or descriptor.get("recurrence_context_status") != "stable"
                or not isinstance(task_probes, list)
                or any(type(value) is not int for value in task_probes)
                or len(set(task_probes)) != len(task_probes)):
            raise ValueError("v8_source_owner_plan_binding_invalid")
        probes.update(task_probes)
        plan_digest = plan.get("plan_digest")
        if not isinstance(plan_digest, str):
            raise ValueError("v8_source_owner_plan_digest_invalid")
        source_plan_digests.add(plan_digest)

    source_rule = source_rule_candidate.get("source_rule")
    if (not isinstance(source_rule, Mapping)
            or source_rule.get("operator") != "integer_affine"
            or type(source_rule.get("multiplier")) is not int
            or type(source_rule.get("offset")) is not int):
        raise ValueError("v8_source_owner_rule_invalid")
    proof_body = {
        "schema_version": SOURCE_OWNER_PROOF_SCHEMA,
        "status": "source_candidate_and_context_reverified",
        "owner_verified": True,
        "source_candidate_digest": source_rule_candidate.get(
            "candidate_digest"),
        "source_rule_digest": digest(dict(source_rule)),
        "source_task_digests": source_task_digests,
        "source_task_digest_set_digest": digest(source_task_digests),
        "source_task_family_id": source_task_family_id,
        "task_family_id": source_task_family_id,
        "source_context_binding_receipt_digest": context_audit[
            "receipt_digest"],
        "context_binding_receipt_digest": context_audit["receipt_digest"],
        "source_cohort_plan_digest": context_audit[
            "source_cohort_plan_digest"],
        "source_roster_digest": context_audit["source_roster_digest"],
        "source_task_plan_digest_set_digest": context_audit[
            "source_task_plan_digest_set_digest"],
        "recurrence_context_id": context_audit["recurrence_context_id"],
        "recurrence_context_status": context_audit[
            "recurrence_context_status"],
        "probe_inputs": sorted(probes),
        "probe_count": len(probes),
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**proof_body, "proof_digest": digest(proof_body)}


def decide_v8_context_retrieval(*, target_owner_proof: Mapping[str, Any],
        source_owner_proof: Mapping[str, Any]) -> dict[str, Any]:
    """Admit one source candidate only for its same recurring stable context."""
    if (not isinstance(target_owner_proof, Mapping)
            or set(target_owner_proof) != _TARGET_OWNER_PROOF_FIELDS
            or target_owner_proof.get("schema_version") != OWNER_PROOF_SCHEMA
            or target_owner_proof.get("status")
                != "v8_target_request_and_context_owner_reverified"
            or target_owner_proof.get("target_scoring_key_opened") is not False
            or target_owner_proof.get("target_heldout_outputs_read") is not False
            or target_owner_proof.get("model_inference_performed") is not False
            or target_owner_proof.get("candidate_authority") is not False
            or target_owner_proof.get("execution_authority") is not False
            or target_owner_proof.get("resident_integration") is not False
            or not isinstance(source_owner_proof, Mapping)
            or set(source_owner_proof) != _SOURCE_OWNER_PROOF_FIELDS
            or source_owner_proof.get("owner_verified") is not True
            or source_owner_proof.get("schema_version")
                != SOURCE_OWNER_PROOF_SCHEMA
            or source_owner_proof.get("status")
                != "source_candidate_and_context_reverified"
            or source_owner_proof.get("task_family_id")
                != "integer_affine_prediction"
            or source_owner_proof.get("source_task_family_id")
                != "integer_affine_prediction"
            or source_owner_proof.get("candidate_authority") is not False
            or source_owner_proof.get("execution_authority") is not False
            or source_owner_proof.get("resident_integration") is not False):
        raise ValueError("v8_retrieval_owner_proof_invalid")
    for proof in (target_owner_proof, source_owner_proof):
        body = {key: value for key, value in proof.items()
            if key != "proof_digest"}
        if proof.get("proof_digest") != digest(body):
            raise ValueError("v8_retrieval_owner_proof_digest_invalid")

    source_candidate_digest = _require_digest(
        source_owner_proof.get("source_candidate_digest"),
        "v8_retrieval_candidate_digest_invalid")
    source_task_digests = source_owner_proof.get("source_task_digests")
    if (not isinstance(source_task_digests, list) or not source_task_digests
            or any(not isinstance(value, str)
                or _SHA256.fullmatch(value) is None
                for value in source_task_digests)
            or source_task_digests != sorted(set(source_task_digests))
            or source_owner_proof.get("source_task_digest_set_digest")
                != digest(source_task_digests)):
        raise ValueError("v8_retrieval_source_task_digests_invalid")
    source_task_family_id = source_owner_proof.get("source_task_family_id")
    source_rule_digest = source_owner_proof.get("source_rule_digest")
    if (source_task_family_id != "integer_affine_prediction"
            or not isinstance(source_rule_digest, str)
            or _SHA256.fullmatch(source_rule_digest) is None):
        raise ValueError("v8_retrieval_source_rule_binding_invalid")
    source_context_id = source_owner_proof.get("recurrence_context_id")
    source_context_status = source_owner_proof.get("recurrence_context_status")
    source_context_receipt = _require_digest(source_owner_proof.get(
        "context_binding_receipt_digest"),
        "v8_retrieval_source_context_receipt_invalid")
    target_task_digest = _require_digest(target_owner_proof.get("task_digest"),
        "v8_retrieval_target_task_digest_invalid")
    target_context_id = target_owner_proof.get("recurrence_context_id")
    target_context_status = target_owner_proof.get("recurrence_context_status")
    condition = target_owner_proof.get("context_condition")
    if (not isinstance(source_context_id, str)
            or not re.fullmatch(r"ctx_[0-9a-f]{64}", source_context_id)
            or source_context_status != "stable"
            or not isinstance(target_context_id, str)
            or not re.fullmatch(r"ctx_[0-9a-f]{64}", target_context_id)
            or condition not in CONDITIONS
            or target_owner_proof.get("target_support_example_count") != 0
            or target_owner_proof.get("probe_count") != 12):
        raise ValueError("v8_retrieval_context_scope_invalid")
    source_probes = source_owner_proof.get("probe_inputs")
    target_probes = target_owner_proof.get("probe_inputs")
    if (not isinstance(source_probes, list)
            or any(type(value) is not int for value in source_probes)
            or source_probes != sorted(set(source_probes))
            or source_owner_proof.get("probe_count") != len(source_probes)
            or not isinstance(target_probes, list)
            or any(type(value) is not int for value in target_probes)
            or target_probes != sorted(set(target_probes))
            or target_owner_proof.get("probe_count") != len(target_probes)):
        raise ValueError("v8_retrieval_probe_roster_invalid")

    selected = False
    if condition != "recurring":
        reason = "context_condition_not_recurring"
    elif source_context_status != "stable":
        reason = "source_context_not_stable"
    elif target_context_status != "stable":
        reason = "target_context_not_stable"
    elif source_context_id != target_context_id:
        reason = "recurrence_context_id_mismatch"
    elif target_task_digest in source_task_digests:
        reason = "source_target_task_digest_reused"
    elif set(source_probes).intersection(target_probes):
        reason = "source_target_probe_overlap"
    else:
        selected = True
        reason = "same_owner_verified_stable_recurring_context"

    body = {
        "schema_version": RETRIEVAL_DECISION_SCHEMA,
        "status": "history_candidate_selected" if selected else
            "history_candidate_withheld",
        "selected": selected,
        "reason": reason,
        "source_candidate_digest": source_candidate_digest,
        "source_task_digests": source_task_digests,
        "source_context_binding_receipt_digest": source_context_receipt,
        "target_task_digest": target_task_digest,
        "target_owner_receipt_digest": _require_digest(
            target_owner_proof.get("owner_receipt_digest"),
            "v8_retrieval_target_owner_receipt_invalid"),
        "source_context_id": source_context_id,
        "source_context_status": source_context_status,
        "target_context_id": target_context_id,
        "target_context_status": target_context_status,
        "target_context_condition": condition,
        "target_probe_count": target_owner_proof.get("probe_count"),
        "source_target_probe_overlap_count": len(
            set(source_probes).intersection(target_probes)),
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "decision_digest": digest(body)}


def build_v8_owner_verified_pair(*, request: Mapping[str, Any],
        request_file_bytes: bytes, target_owner_receipt: Mapping[str, Any],
        target_row: Mapping[str, Any], roster_path: Path, key_path: Path,
        workspace: Path, precommit_digest: str,
        expected_roster_file_sha256: str,
        expected_key_file_sha256: str,
        expected_builder_source_sha256: str,
        history_owner: Any, source_packet: Mapping[str, Any],
        source_rule_candidate: Mapping[str, Any],
        source_task_family_id: str, source_cohort_plan_path: Path,
        source_roster_path: Path, source_key_path: Path,
        source_fact_id: str | None = None) -> dict[str, Any]:
    """Render a v8 pair only after target and source owner re-verification."""
    target_owner_proof = verify_target_owner_receipt(
        receipt=target_owner_receipt, request=request,
        request_file_bytes=request_file_bytes, target_row=target_row,
        roster_path=roster_path, key_path=key_path, workspace=workspace,
        precommit_digest=precommit_digest,
        expected_roster_file_sha256=expected_roster_file_sha256,
        expected_key_file_sha256=expected_key_file_sha256,
        expected_builder_source_sha256=expected_builder_source_sha256)
    source_owner_proof = verify_source_owner_proof(owner=history_owner,
        source_packet=source_packet,
        source_rule_candidate=source_rule_candidate,
        source_task_family_id=source_task_family_id,
        source_cohort_plan_path=source_cohort_plan_path,
        source_roster_path=source_roster_path,
        source_key_path=source_key_path, source_fact_id=source_fact_id)
    descriptor, _probes, task_digest = _validate_request(request)
    decision = decide_v8_context_retrieval(
        target_owner_proof=target_owner_proof,
        source_owner_proof=source_owner_proof)
    source_candidate_digest = _require_digest(
        source_rule_candidate.get("candidate_digest"),
        "v8_pair_candidate_digest_invalid")
    source_rule = source_rule_candidate.get("source_rule")
    if (source_candidate_digest != decision.get("source_candidate_digest")
            or not isinstance(source_rule, Mapping)
            or digest(dict(source_rule))
                != source_owner_proof.get("source_rule_digest")
            or task_digest != decision.get("target_task_digest")
            or target_owner_proof.get("task_digest") != task_digest
            or target_owner_proof.get("target_request_digest")
                != digest(dict(request))
            or target_owner_proof.get("target_request_sha256")
                != hashlib.sha256(request_file_bytes).hexdigest()):
        raise ValueError("v8_pair_owner_decision_binding_invalid")

    selected = decision.get("selected") is True
    certificate_body = {
        "schema_version": "sentientos.affine_v8_history_applicability_certificate:v1",
        "status": ("one_history_rule_selected_from_shared_stable_context"
            if selected else "history_rule_withheld_by_context_gate"),
        "selected": selected,
        "selected_candidate_digest": (
            source_candidate_digest if selected else None),
        "selected_rule_digest": (source_owner_proof["source_rule_digest"]
            if selected else None),
        "decision_digest": decision["decision_digest"],
        "target_task_digest": task_digest,
        "target_request_digest": digest(dict(request)),
        "target_context_id": descriptor["recurrence_context_id"],
        "target_context_status": descriptor["recurrence_context_status"],
        "target_owner_receipt_digest": target_owner_proof[
            "owner_receipt_digest"],
        "source_owner_context_receipt_digest": source_owner_proof[
            "context_binding_receipt_digest"],
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    certificate = {**certificate_body,
        "certificate_digest": digest(certificate_body)}

    guideline_projection = None
    if selected:
        guideline_body = {
            "guideline_id": "history:" + decision["decision_digest"][-16:],
            "condition": (
                "Use this experience only for target task " + task_digest
                + "; the source and target owners verified the same stable "
                "recurrence context " + descriptor["recurrence_context_id"]
                + "."),
            "guideline": (
                "For each probe input x, answer "
                + str(source_rule["multiplier"]) + " times x plus "
                + str(source_rule["offset"]) + ". Use only within the "
                "owner-verified stable recurrence context."),
            "invalidation_conditions": (
                "Do not use this experience for another task digest or task "
                "family, when either owner verification fails, or when the "
                "recurrence context differs or is marked changed."),
        }
        guideline = {
            **guideline_body,
            "guideline_digest": digest(guideline_body),
            "candidate_record_digest": source_candidate_digest,
        }
        nested_body = {
            "schema_version": "sentientos.history_rule_prompt_projection:v1",
            "status": "history_rule_guideline_projected",
            "certificate_digest": certificate["certificate_digest"],
            "source_candidate_digest": source_candidate_digest,
            "target_task_digest": task_digest,
            "guideline": guideline,
            "owner_reverification_status": (
                "source_and_target_context_owners_reverified"),
            "model_inference_performed": False,
            "answer_keys_read": False,
            "target_outputs_read": False,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
        guideline_projection = {**nested_body,
            "projection_digest": digest(nested_body)}

    projection_body = {
        "schema_version": "sentientos.history_rule_bank_prompt_projection:v2",
        "status": ("history_rule_guideline_projected" if selected else
            "history_rule_guideline_withheld"),
        "certificate_digest": certificate["certificate_digest"],
        "selected_candidate_digest": (
            source_candidate_digest if selected else None),
        "guideline_projection": guideline_projection,
        "model_inference_performed": False,
        "answer_keys_read": False,
        "target_outputs_read": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    projection = {**projection_body,
        "projection_digest": digest(projection_body)}
    pair = build_pair(request=request, history_certificate=certificate,
        history_projection=projection)
    if (pair.get("history_selected") is not selected
            or (selected and pair["prompts"]["current_only"]
                == pair["prompts"]["history_enabled"])
            or (not selected and pair["prompts"]["current_only"]
                != pair["prompts"]["history_enabled"])):
        raise ValueError("v8_pair_treatment_binding_invalid")
    body = {
        "schema_version": "sentientos.affine_v8_owner_verified_prompt_pair:v1",
        "status": "v8_target_and_source_owners_reverified_before_rendering",
        "target_owner_proof_digest": target_owner_proof["proof_digest"],
        "source_owner_proof_digest": source_owner_proof["proof_digest"],
        "retrieval_decision_digest": decision["decision_digest"],
        "history_certificate_digest": certificate["certificate_digest"],
        "history_projection_digest": projection["projection_digest"],
        "prompt_pair_digest": pair["pair_digest"],
        "history_selected": selected,
        "target_scoring_key_opened": False,
        "target_heldout_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "verification_digest": digest(body),
        "certificate": certificate, "projection": projection,
        "pair": pair}


def verify_v8_pair_record(record: Mapping[str, Any]) -> dict[str, Any]:
    """Revalidate persisted v8 certificate, projection, and rendered pair metadata."""
    verification_fields = {
        "schema_version", "status", "target_owner_proof_digest",
        "source_owner_proof_digest", "retrieval_decision_digest",
        "history_certificate_digest", "history_projection_digest",
        "prompt_pair_digest", "history_selected",
        "target_scoring_key_opened", "target_heldout_outputs_read",
        "model_inference_performed", "candidate_authority",
        "execution_authority", "resident_integration",
    }
    if (not isinstance(record, Mapping)
            or set(record) != verification_fields | {
                "verification_digest", "certificate", "projection", "pair",
                "prompt_file_sha256"}
            or record.get("schema_version")
                != "sentientos.affine_v8_owner_verified_prompt_pair:v1"
            or record.get("status")
                != "v8_target_and_source_owners_reverified_before_rendering"
            or record.get("target_scoring_key_opened") is not False
            or record.get("target_heldout_outputs_read") is not False
            or record.get("model_inference_performed") is not False
            or record.get("candidate_authority") is not False
            or record.get("execution_authority") is not False
            or record.get("resident_integration") is not False):
        raise ValueError("v8_pair_record_shape_or_posture_invalid")
    body = {key: record[key] for key in verification_fields}
    if record.get("verification_digest") != digest(body):
        raise ValueError("v8_pair_record_verification_digest_invalid")
    certificate = record.get("certificate")
    if not isinstance(certificate, Mapping):
        raise ValueError("v8_pair_record_certificate_invalid")
    certificate_body = {key: value for key, value in certificate.items()
        if key != "certificate_digest"}
    selected = record.get("history_selected")
    if (certificate.get("schema_version")
            != "sentientos.affine_v8_history_applicability_certificate:v1"
            or certificate.get("certificate_digest") != digest(certificate_body)
            or certificate.get("selected") is not selected
            or certificate.get("certificate_digest")
                != record.get("history_certificate_digest")
            or certificate.get("target_scoring_key_opened") is not False
            or certificate.get("target_heldout_outputs_read") is not False
            or certificate.get("model_inference_performed") is not False
            or certificate.get("candidate_authority") is not False
            or certificate.get("execution_authority") is not False
            or certificate.get("resident_integration") is not False):
        raise ValueError("v8_pair_record_certificate_binding_invalid")
    projection = record.get("projection")
    if not isinstance(projection, Mapping):
        raise ValueError("v8_pair_record_projection_invalid")
    projection_body = {key: value for key, value in projection.items()
        if key != "projection_digest"}
    if (projection.get("schema_version")
            != "sentientos.history_rule_bank_prompt_projection:v2"
            or projection.get("projection_digest") != digest(projection_body)
            or projection.get("projection_digest")
                != record.get("history_projection_digest")
            or projection.get("certificate_digest")
                != certificate.get("certificate_digest")
            or projection.get("model_inference_performed") is not False
            or projection.get("answer_keys_read") is not False
            or projection.get("target_outputs_read") is not False
            or projection.get("candidate_authority") is not False
            or projection.get("execution_authority") is not False
            or projection.get("resident_integration") is not False):
        raise ValueError("v8_pair_record_projection_binding_invalid")
    guideline_projection = projection.get("guideline_projection")
    if selected:
        if not isinstance(guideline_projection, Mapping):
            raise ValueError("v8_pair_record_guideline_projection_missing")
        guideline_projection_body = {key: value for key, value
            in guideline_projection.items() if key != "projection_digest"}
        if (guideline_projection.get("projection_digest")
                != digest(guideline_projection_body)
                or guideline_projection.get("certificate_digest")
                    != certificate.get("certificate_digest")
                or guideline_projection.get("model_inference_performed")
                    is not False
                or guideline_projection.get("answer_keys_read") is not False
                or guideline_projection.get("target_outputs_read") is not False
                or guideline_projection.get("candidate_authority") is not False
                or guideline_projection.get("execution_authority") is not False
                or guideline_projection.get("resident_integration") is not False):
            raise ValueError("v8_pair_record_guideline_projection_invalid")
        guideline = guideline_projection.get("guideline")
        if not isinstance(guideline, Mapping):
            raise ValueError("v8_pair_record_guideline_invalid")
        guideline_body = {key: value for key, value in guideline.items()
            if key not in {"guideline_digest", "candidate_record_digest"}}
        if (guideline.get("guideline_digest") != digest(guideline_body)
                or guideline.get("candidate_record_digest")
                    != guideline_projection.get("source_candidate_digest")):
            raise ValueError("v8_pair_record_guideline_digest_invalid")
    elif guideline_projection is not None:
        raise ValueError("v8_pair_record_withheld_guideline_present")
    pair = record.get("pair")
    if not isinstance(pair, Mapping):
        raise ValueError("v8_pair_record_rendered_pair_invalid")
    pair_body = {key: value for key, value in pair.items()
        if key != "pair_digest"}
    if (pair.get("pair_digest") != digest(pair_body)
            or pair.get("pair_digest") != record.get("prompt_pair_digest")
            or pair.get("history_selected") is not selected
            or pair.get("target_scoring_keys_read") is not False
            or pair.get("target_outputs_read") is not False
            or pair.get("model_inference_performed") is not False
            or pair.get("candidate_authority") is not False
            or pair.get("resident_integration") is not False):
        raise ValueError("v8_pair_record_rendered_pair_binding_invalid")
    if record.get("prompt_file_sha256") != pair.get("prompt_digests"):
        raise ValueError("v8_pair_record_prompt_file_digest_invalid")
    return {
        "verification_digest": record["verification_digest"],
        "history_selected": selected,
        "prompt_pair_digest": pair["pair_digest"],
        "history_certificate_digest": certificate["certificate_digest"],
        "history_projection_digest": projection["projection_digest"],
    }
