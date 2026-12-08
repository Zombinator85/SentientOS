"""Verify synthetic affine support labels without opening probe answer keys.

The affine cohort builder emits a support-only oracle artifact alongside each
public request. This audit reconstructs the committed task, checks every
support label against that oracle, and binds the result to the frozen cohort.
It never opens the separate probe scoring key or returns the rule parameters.
This is a controlled synthetic task-owner check, not an external signature.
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
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
)
from work.negative_guidance_intervention import digest


_AUDIT_SCHEMA = "sentientos.affine_support_owner_audit:v1"
_RECEIPT_SCHEMA = "sentientos.affine_support_owner_receipt:v1"
_SUPPORT_KEY_SCHEMA = "sentientos.affine_support_owner_key:v1"
# Historical builder digest remains valid for already-frozen cohorts. New
# cohorts bind receipts to the current builder source digest.
_LEGACY_HISTORY_TRANSFER_BUILDER_DIGESTS = frozenset({
    # Frozen context-bound target cohort built at source revision 3224937.
    "e7ba49fa99bd85dae59af4f1250a66802f1d2a2343a68f773d8123ef961a33df",
    "69f643ac56530bf3c050ec56555332efe3abf422cd718f5b1c11935d3fd33bbd",
    "2ed55148958c4e59f8aeaf9ac2fb2c57a2612a8c03f101132a0a101b550bb428",
})
_REQUEST_DESCRIPTOR_FIELDS = frozenset({
    "task_digest", "task_digest_posture", "question", "answer_format",
    "probe_inputs", "probe_count", "task_family_id", "family_posture",
    "requires_task_family_history", "recurrence_context_id",
    "recurrence_context_status",
})
_IMPLEMENTATION_FILES = (
    "work/audit_affine_support_owner_receipts.py",
    "work/freeze_history_rule_transfer_precommit.py",
    "work/prepare_affine_verified_guideline_cohort.py",
    "work/prepare_history_rule_transfer_cohort.py",
    "sentientos/developmental_model_replacement_experiment.py",
    "work/negative_guidance_intervention.py",
    "scripts/prepare_variable_mapping_source_task.py",
    "work/prepare_shared_roster_context_targets.py",
)


def _verify_shared_context_roster(cohort: Path,
        verified_tasks: list[dict[str, Any]], *,
        expected_roster_digest: Any,
        verify_private_context_conditions: bool
        ) -> tuple[str, dict[str, str]] | None:
    """Verify context IDs; optionally check assignments against private rules.

    Selection-time callers verify only context identity/status assignments.
    Post-decision scoring may additionally validate these assignments against
    private target rules.
    """
    roster_path = cohort / "context-roster.json"
    key_path = cohort / "context-roster-key.txt"
    if not roster_path.exists() and not key_path.exists():
        return None
    if (os.name != "posix" or roster_path.is_symlink() or key_path.is_symlink()
            or not roster_path.is_file() or not key_path.is_file()
            or roster_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or key_path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("affine_support_owner_context_roster_invalid")
    from scripts.prepare_variable_mapping_source_task import (
        _read_private_variable_mapping_key,
        _read_private_variable_mapping_roster,
        _source_recurrence_context_id,
        _source_unseen_recurrence_context_id,
        verify_variable_mapping_application_roster,
    )
    key, key_sha = _read_private_variable_mapping_key(key_path)
    roster = _read_private_variable_mapping_roster(roster_path)
    seed = roster.get("roster_seed")
    if (roster.get("schema_version") !=
            "sentientos.variable_mapping_application_roster:v3"
            or type(seed) is not int):
        raise ValueError("affine_support_owner_context_roster_invalid")
    if verify_private_context_conditions:
        verify_variable_mapping_application_roster(key, roster_seed=seed,
            roster=roster)
    roster_digest = roster.get("roster_digest")
    pairs = roster.get("pairs")
    if (not isinstance(roster_digest, str)
            or expected_roster_digest != roster_digest
            or not isinstance(pairs, list)
            or not all(isinstance(row, Mapping) for row in pairs)):
        raise ValueError("affine_support_owner_context_roster_invalid")
    by_pair = {row.get("pair_id"): row for row in pairs}
    if len(by_pair) != len(pairs):
        raise ValueError("affine_support_owner_context_roster_invalid")
    bindings: dict[str, str] = {}
    for task in verified_tasks:
        condition = task.get("context_condition")
        if condition is None:
            continue
        pair_id = task.get("roster_pair_id")
        pair = by_pair.get(pair_id)
        context_id = task.get("recurrence_context_id")
        status = task.get("recurrence_context_status")
        rule = (task.get("_private_context_rule")
            if verify_private_context_conditions else None)
        if (not isinstance(pair_id, str) or not isinstance(pair, Mapping)
                or (verify_private_context_conditions
                    and (not isinstance(rule, tuple) or len(rule) != 2
                        or any(type(value) is not int for value in rule)))):
            raise ValueError("affine_support_owner_context_task_binding_invalid")
        stable_id = _source_recurrence_context_id(key=key,
            roster_seed=seed, pair_id=pair_id)
        if condition == "recurring":
            valid = status == "stable" and context_id == stable_id
            if verify_private_context_conditions:
                valid = valid and rule == (
                    pair.get("multiplier"), pair.get("offset"))
        elif condition == "changed":
            valid = status == "changed" and context_id == stable_id
            if verify_private_context_conditions:
                valid = valid and rule != (
                    pair.get("multiplier"), pair.get("offset"))
        elif condition == "unseen":
            unseen_id = _source_unseen_recurrence_context_id(key=key,
                roster_seed=seed, pair_id=pair_id)
            valid = status == "stable" and context_id == unseen_id
            if verify_private_context_conditions:
                valid = valid and rule != (
                    pair.get("multiplier"), pair.get("offset"))
        else:
            valid = False
        if not valid:
            raise ValueError("affine_support_owner_context_task_binding_mismatch")
        bindings[task["task_digest"]] = digest({
            "task_digest": task["task_digest"], "pair_id": pair_id,
            "condition": condition, "context_id": context_id,
            "status": status, "roster_digest": roster_digest,
            "key_file_sha256": key_sha,
            "posture": "target_context_shared_source_roster_binding:v1",
        })
    if not bindings:
        raise ValueError("affine_support_owner_context_roster_empty")
    return roster_digest, bindings


def _read(path: Path, *, maximum: int = 2_000_000
        ) -> tuple[dict[str, Any], str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("affine_support_owner_input_invalid")

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("affine_support_owner_duplicate_json_key")
            result[key] = value
        return result

    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
            parse_constant=lambda token: (_ for _ in ()).throw(
                ValueError("affine_support_owner_nonfinite_json")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("affine_support_owner_json_invalid") from exc
    if not isinstance(value, dict):
        raise ValueError("affine_support_owner_object_required")
    if json.dumps(value, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n" != raw:
        raise ValueError("affine_support_owner_noncanonical_json")
    return value, hashlib.sha256(raw).hexdigest()


def _implementation_digest() -> str:
    root = Path(__file__).resolve().parents[1]
    hasher = hashlib.sha256()
    for relative in _IMPLEMENTATION_FILES:
        path = root / relative
        if path.is_symlink() or not path.is_file():
            raise ValueError("affine_support_owner_implementation_missing")
        hasher.update(relative.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return "sha256:" + hasher.hexdigest()


def _builder_digests() -> frozenset[str]:
    root = Path(__file__).resolve().parents[1]
    paths = (
        root / "work/prepare_affine_verified_guideline_cohort.py",
        root / "work/prepare_history_rule_transfer_cohort.py",
    )
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("affine_support_owner_builder_missing")
    return frozenset({hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths} | set(_LEGACY_HISTORY_TRANSFER_BUILDER_DIGESTS))


def _task_request_descriptor(oracle: Mapping[str, Any],
        request: Mapping[str, Any]) -> dict[str, Any]:
    probes = request.get("task_descriptor", {}).get("probe_inputs")
    if (not isinstance(probes, list) or not probes
            or any(type(value) is not int for value in probes)
            or len(set(probes)) != len(probes)):
        raise ValueError("affine_support_owner_probe_scope_invalid")
    context_bound = oracle.get("family_contract_version") == 7
    task = ObjectivePredictionTask(
        multiplier=oracle["multiplier"],
        offset=oracle["offset"],
        probe_input=probes[0],
        additional_probe_inputs=tuple(probes[1:]),
        task_family_id="integer_affine_prediction",
        requires_task_family_history=False,
        family_contract_version=7 if context_bound else 4,
        response_contract_version=1,
        commitment_nonce=oracle["commitment_nonce"],
        recurrence_context_id=(oracle.get("recurrence_context_id")
            if context_bound else None),
        recurrence_context_status=(oracle.get("recurrence_context_status")
            if context_bound else None),
    )
    return {key: value for key, value in task.public_descriptor().items()
        if key in _REQUEST_DESCRIPTOR_FIELDS}


def _verify_task(cohort: Path, task_row: Mapping[str, Any], *,
        registered_builder_digest: str,
        public_context_only: bool = False) -> dict[str, Any]:
    role, pair, scale = (task_row.get("role"), task_row.get("pair_index"),
        task_row.get("scale"))
    context_condition = task_row.get("context_condition")
    if (not isinstance(role, str)
            or role not in {"source", "positive_target", "negative_target"}
            or type(pair) is not int or pair < 1
            or not isinstance(scale, str)
            or scale not in {"low", "high"}
            or (context_condition is not None
                and context_condition not in {"recurring", "changed", "unseen"})):
        raise ValueError("affine_support_owner_task_row_invalid")
    task_root = cohort / "contexts" / f"context-pair-{pair:02d}" / (
        f"magnitude-pair-{pair:02d}-{scale}")
    plan, _plan_sha = _read(task_root / "heldout-plan.json")
    request, request_sha = _read(
        task_root / "target-request" / "target-request.json")
    if public_context_only:
        if (role not in {"positive_target", "negative_target"}
                or context_condition not in {"recurring", "changed", "unseen"}
                or not isinstance(task_row.get("roster_pair_id"), str)):
            raise ValueError("affine_support_owner_public_context_role_invalid")
        receipt, receipt_sha = _read(
            task_root / "support-key" / "support-owner-receipt.json")
        descriptor = request.get("task_descriptor")
        support = request.get("target_support_examples")
        plan_body = dict(plan)
        plan_digest = plan_body.pop("plan_digest", None)
        receipt_body = dict(receipt)
        receipt_digest = receipt_body.pop("receipt_digest", None)
        receipt_fields = {"schema_version", "status", "task_digest",
            "support_digest", "support_key_file_sha256",
            "public_request_file_sha256", "task_builder_sha256",
            "heldout_probe_outputs_included", "candidate_authority",
            "resident_integration", "receipt_digest"}
        if (not isinstance(descriptor, Mapping)
                or set(descriptor) != _REQUEST_DESCRIPTOR_FIELDS
                or not isinstance(support, list) or support
                or set(receipt) != receipt_fields
                or plan_digest != digest(plan_body)
                or plan.get("schema_version")
                    != "sentientos.affine_verified_guideline_plan:v1"
                or plan.get("task_digest") != task_row.get("task_digest")
                or plan.get("task_family_id") != "integer_affine_prediction"
                or descriptor.get("task_digest") != task_row.get("task_digest")
                or descriptor.get("task_family_id") != "integer_affine_prediction"
                or descriptor.get("requires_task_family_history") is not False
                or not isinstance(descriptor.get("probe_inputs"), list)
                or len(descriptor["probe_inputs"]) < 2
                or any(type(value) is not int
                    for value in descriptor["probe_inputs"])
                or len(set(descriptor["probe_inputs"]))
                    != len(descriptor["probe_inputs"])
                or descriptor.get("probe_count")
                    != len(descriptor["probe_inputs"])
                or not isinstance(descriptor.get("recurrence_context_id"), str)
                or re.fullmatch(r"ctx_[0-9a-f]{64}",
                    descriptor["recurrence_context_id"]) is None
                or descriptor.get("recurrence_context_status")
                    not in {"stable", "changed"}
                or request.get("schema_version")
                    != "sentientos.affine_verified_guideline_request:v1"
                or request.get("target_probes_included") is not True
                or request.get("answer_keys_included") is not False
                or request.get("candidate_authority") is not False
                or request.get("model_inference_performed") is not False
                or request.get("resident_integration") is not False
                or plan.get("target_public_request_file_sha256") != request_sha
                or plan.get("target_support_example_count") != 0
                or plan.get("target_support_example_digest") != digest([])
                or task_row.get("support_digest") != digest([])
                or plan.get("support_owner_receipt_file_sha256") != receipt_sha
                or plan.get("support_owner_receipt_digest") != receipt_digest
                or task_row.get("support_owner_receipt_digest") != receipt_digest
                or receipt_digest != digest(receipt_body)
                or receipt.get("schema_version") != _RECEIPT_SCHEMA
                or receipt.get("status")
                    != "support_free_context_task_issued_by_registered_affine_task_builder"
                or receipt.get("task_digest") != task_row.get("task_digest")
                or not isinstance(receipt.get("support_key_file_sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}",
                    receipt["support_key_file_sha256"]) is None
                or plan.get("support_key_file_sha256")
                    != receipt.get("support_key_file_sha256")
                or receipt.get("public_request_file_sha256") != request_sha
                or receipt.get("task_builder_sha256")
                    != registered_builder_digest
                or plan.get("task_builder_sha256")
                    != registered_builder_digest
                or plan.get("inference_performed") is not False
                or plan.get("heldout_evaluation_performed") is not False
                or receipt.get("heldout_probe_outputs_included") is not False
                or receipt.get("candidate_authority") is not False
                or receipt.get("resident_integration") is not False):
            raise ValueError(
                "affine_support_owner_public_context_receipt_invalid")
        return {
            "task_digest": task_row["task_digest"], "role": role,
            "support_digest": digest([]),
            "support_owner_receipt_digest": receipt_digest,
            "support_owner_receipt_reverified": True,
            "support_count": 0,
            "probe_count": len(descriptor["probe_inputs"]),
            "support_labels_verified": True,
            "heldout_probe_outputs_read": False,
            "recurrence_context_id": descriptor["recurrence_context_id"],
            "recurrence_context_status": descriptor[
                "recurrence_context_status"],
            "context_condition": context_condition,
            "roster_pair_id": task_row.get("roster_pair_id"),
            "_probe_inputs": list(descriptor["probe_inputs"]),
            "_support_inputs": [],
        }
    oracle, oracle_sha = _read(
        task_root / "support-key" / "support-oracle.json")
    receipt, receipt_sha = _read(
        task_root / "support-key" / "support-owner-receipt.json")

    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    receipt_body = dict(receipt)
    receipt_digest = receipt_body.pop("receipt_digest", None)
    oracle_fields = {"schema_version", "task_digest", "multiplier", "offset",
        "commitment_nonce", "support_inputs"}
    context_oracle_fields = oracle_fields | {"family_contract_version",
        "recurrence_context_id", "recurrence_context_status"}
    receipt_fields = {"schema_version", "status", "task_digest",
        "support_digest", "support_key_file_sha256",
        "public_request_file_sha256", "task_builder_sha256",
        "heldout_probe_outputs_included", "candidate_authority",
        "resident_integration", "receipt_digest"}
    if (plan_digest != digest(plan_body)
            or plan.get("schema_version")
                != "sentientos.affine_verified_guideline_plan:v1"
            or plan.get("task_digest") != task_row.get("task_digest")
            or plan.get("task_family_id") != "integer_affine_prediction"
            or plan.get("target_public_request_file_sha256") != request_sha
            or plan.get("support_key_file_sha256") != oracle_sha
            or plan.get("support_owner_receipt_file_sha256") != receipt_sha
            or plan.get("support_owner_receipt_digest") != receipt_digest
            or frozenset(oracle) not in {frozenset(oracle_fields),
                frozenset(context_oracle_fields)}
            or oracle.get("schema_version") != _SUPPORT_KEY_SCHEMA
            or oracle.get("task_digest") != task_row.get("task_digest")
            or type(oracle.get("multiplier")) is not int
            or type(oracle.get("offset")) is not int
            or not isinstance(oracle.get("commitment_nonce"), str)
            or re.fullmatch(r"[0-9a-f]{64}", oracle["commitment_nonce"]) is None
            or not isinstance(oracle.get("support_inputs"), list)
            or any(type(value) is not int for value in oracle["support_inputs"])
            or len(set(oracle["support_inputs"]) ) != len(oracle["support_inputs"])
            or (set(oracle) == context_oracle_fields
                and (oracle.get("family_contract_version") != 7
                    or not isinstance(oracle.get("recurrence_context_id"), str)
                    or re.fullmatch(r"ctx_[0-9a-f]{64}",
                        oracle["recurrence_context_id"]) is None
                    or oracle.get("recurrence_context_status")
                        not in {"stable", "changed"}))
            or set(receipt) != receipt_fields
            or receipt_digest != digest(receipt_body)
            or receipt.get("schema_version") != _RECEIPT_SCHEMA
            or receipt.get("status") not in {
                "support_rows_issued_by_registered_affine_task_builder",
                "support_free_context_task_issued_by_registered_affine_task_builder"}
            or receipt.get("task_digest") != task_row.get("task_digest")
            or receipt.get("support_key_file_sha256") != oracle_sha
            or receipt.get("public_request_file_sha256") != request_sha
            or receipt.get("task_builder_sha256") != registered_builder_digest
            or receipt.get("heldout_probe_outputs_included") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("resident_integration") is not False
            or plan.get("task_builder_sha256") != registered_builder_digest
            or task_row.get("support_owner_receipt_digest") != receipt_digest):
        raise ValueError("affine_support_owner_receipt_binding_invalid")

    descriptor = request.get("task_descriptor")
    support = request.get("target_support_examples")
    if (not isinstance(descriptor, Mapping)
            or not isinstance(support, list)
            or receipt.get("status") != (
                "support_rows_issued_by_registered_affine_task_builder"
                if support else
                "support_free_context_task_issued_by_registered_affine_task_builder")
            or descriptor != _task_request_descriptor(oracle, request)
            or descriptor.get("task_digest") != task_row.get("task_digest")
            or plan.get("target_support_example_digest") != digest(support)
            or task_row.get("support_digest") != digest(support)
            or receipt.get("support_digest") != digest(support)
            or len(support) != plan.get("target_support_example_count")
            or oracle["support_inputs"] != [row.get("probe_input")
                for row in support if isinstance(row, Mapping)]):
        raise ValueError("affine_support_owner_public_request_binding_invalid")
    probe_inputs = descriptor.get("probe_inputs")
    if not isinstance(probe_inputs, list) or set(probe_inputs).intersection(
            oracle["support_inputs"]):
        raise ValueError("affine_support_owner_support_probe_overlap")
    for row in support:
        if (not isinstance(row, Mapping)
                or set(row) != {"probe_input", "observed_answer",
                    "evaluator_correct"}
                or type(row.get("probe_input")) is not int
                or type(row.get("observed_answer")) is not int
                or row.get("evaluator_correct") is not True
                or row["observed_answer"] != (
                    oracle["multiplier"] * row["probe_input"] + oracle["offset"])):
            raise ValueError("affine_support_owner_evaluator_mismatch")
    verified = {"task_digest": task_row["task_digest"], "role": role,
        "support_digest": digest(support),
        "support_owner_receipt_digest": receipt_digest,
        "support_count": len(support),
        "probe_count": len(probe_inputs),
        "support_labels_verified": True,
        "heldout_probe_outputs_read": False,
        "_probe_inputs": list(probe_inputs),
        "_support_inputs": list(oracle["support_inputs"])}
    if context_condition is not None:
        verified["context_condition"] = context_condition
        if isinstance(task_row.get("roster_pair_id"), str):
            verified["roster_pair_id"] = task_row["roster_pair_id"]
    if oracle.get("family_contract_version") == 7:
        rule_binding_digest = digest({
            "task_digest": task_row["task_digest"],
            "recurrence_context_id": oracle["recurrence_context_id"],
            "recurrence_context_status": oracle[
                "recurrence_context_status"],
            "multiplier": oracle["multiplier"],
            "offset": oracle["offset"],
            "commitment_nonce": oracle["commitment_nonce"],
            "posture": "private_context_rule_binding:v1",
        })
        verified.update({
            "recurrence_context_id": oracle["recurrence_context_id"],
            "recurrence_context_status": oracle[
                "recurrence_context_status"],
            "recurrence_context_binding_verified": True,
            "context_rule_binding_verified": True,
            "context_rule_binding_receipt_digest": rule_binding_digest,
            "_private_context_rule": (oracle["multiplier"], oracle["offset"]),
        })
    return verified


def verify_cohort(cohort: Path, *,
        verify_private_context_conditions: bool = True) -> dict[str, Any]:
    """Verify frozen support labels and public context bindings.

    ``verify_private_context_conditions=False`` is for selection-time use:
    it authenticates context ID/status assignments without checking whether a
    target's private rule matches its declared recurring/changed/unseen label.
    Final scoring should keep the default and perform that private check.
    """
    if type(verify_private_context_conditions) is not bool:
        raise ValueError("affine_support_owner_context_validation_mode_invalid")
    cohort = cohort.resolve(strict=True)
    manifest, _manifest_sha = _read(cohort / "cohort-manifest.json")
    manifest_body = dict(manifest)
    manifest_digest = manifest_body.pop("manifest_digest", None)
    builder_digests = _builder_digests()
    tasks = manifest.get("tasks")
    if (manifest_digest != digest(manifest_body)
            or manifest.get("schema_version")
                != "sentientos.affine_guideline_transfer_cohort:v1"
            or manifest.get("task_builder_sha256") not in builder_digests
            or manifest.get("answer_keys_read") is not False
            or manifest.get("target_outputs_read") is not False
            or manifest.get("model_inference_performed") is not False
            or (manifest.get("precommit_digest") is not None
                and manifest.get("task_digest_salt_posture")
                    != "independent_os_random_256_bit_private_nonce")
            or not isinstance(tasks, list) or not tasks):
        raise ValueError("affine_support_owner_cohort_manifest_invalid")
    contexts_root = cohort / "contexts"
    if contexts_root.is_symlink() or not contexts_root.is_dir():
        raise ValueError("affine_support_owner_context_roster_invalid")
    expected_locations: dict[int, set[str]] = {}
    for row in tasks:
        if (not isinstance(row, Mapping)
                or type(row.get("pair_index")) is not int
                or row.get("pair_index") < 1
                or row.get("scale") not in {"low", "high"}):
            raise ValueError("affine_support_owner_task_row_invalid")
        expected_locations.setdefault(row["pair_index"], set()).add(
            f"magnitude-pair-{row['pair_index']:02d}-{row['scale']}")
    actual_pair_names = set()
    for pair_path in contexts_root.iterdir():
        if (pair_path.is_symlink() or not pair_path.is_dir()
                or re.fullmatch(r"context-pair-\d+", pair_path.name) is None):
            raise ValueError("affine_support_owner_context_roster_invalid")
        actual_pair_names.add(pair_path.name)
        pair_number = int(pair_path.name.removeprefix("context-pair-"))
        actual_task_names = set()
        for task_path in pair_path.iterdir():
            if (task_path.is_symlink() or not task_path.is_dir()
                    or re.fullmatch(r"magnitude-pair-\d+-(low|high)",
                        task_path.name) is None):
                raise ValueError("affine_support_owner_context_roster_invalid")
            actual_task_names.add(task_path.name)
        if (pair_number not in expected_locations
                or actual_task_names != expected_locations[pair_number]):
            raise ValueError("affine_support_owner_context_roster_mismatch")
    if actual_pair_names != {f"context-pair-{number:02d}"
            for number in expected_locations}:
        raise ValueError("affine_support_owner_context_roster_mismatch")
    builder_digest = manifest["task_builder_sha256"]
    verified_tasks = [_verify_task(cohort, row,
        registered_builder_digest=builder_digest,
        public_context_only=not verify_private_context_conditions)
        for row in tasks
        if isinstance(row, Mapping)]
    if len(verified_tasks) != len(tasks) or len({row["task_digest"]
            for row in verified_tasks}) != len(verified_tasks):
        raise ValueError("affine_support_owner_task_roster_invalid")
    shared_context_roster = _verify_shared_context_roster(
        cohort, verified_tasks,
        expected_roster_digest=manifest.get("roster_digest"),
        verify_private_context_conditions=verify_private_context_conditions)
    context_roster_digest = (shared_context_roster[0]
        if shared_context_roster is not None else None)
    context_bindings = (shared_context_roster[1]
        if shared_context_roster is not None else {})
    for row in verified_tasks:
        binding = context_bindings.get(row["task_digest"])
        if binding is not None:
            row["context_roster_binding_verified"] = True
            row["context_roster_digest"] = context_roster_digest
            row["context_roster_binding_receipt_digest"] = binding
    if verify_private_context_conditions:
        stable_context_rules: dict[str, tuple[int, int]] = {}
        changed_context_rules: dict[str, tuple[int, int]] = {}
        for row in verified_tasks:
            context_id = row.get("recurrence_context_id")
            if context_id is None:
                continue
            rule = row.get("_private_context_rule")
            if (not isinstance(rule, tuple) or len(rule) != 2
                    or any(type(value) is not int for value in rule)):
                raise ValueError("affine_support_owner_context_rule_invalid")
            if row.get("recurrence_context_status") == "stable":
                prior = stable_context_rules.setdefault(context_id, rule)
                if prior != rule:
                    raise ValueError(
                        "affine_support_owner_stable_context_rule_conflict")
            else:
                prior = changed_context_rules.setdefault(context_id, rule)
                if prior != rule:
                    raise ValueError(
                        "affine_support_owner_changed_context_rule_conflict")
        if any(context_id in stable_context_rules
                and rule == stable_context_rules[context_id]
                for context_id, rule in changed_context_rules.items()):
            raise ValueError(
                "affine_support_owner_changed_context_rule_not_changed")
    for row in verified_tasks:
        condition = row.get("context_condition")
        if condition is None:
            continue
        context_id = row.get("recurrence_context_id")
        status = row.get("recurrence_context_status")
        source_exists = any(other.get("role") == "source"
            and other.get("recurrence_context_id") == context_id
            and other.get("recurrence_context_status") == "stable"
            for other in verified_tasks)
        externally_source_bound = (shared_context_roster is not None
            and row.get("context_roster_binding_verified") is True)
        if ((condition == "recurring"
                and (status != "stable"
                    or (not source_exists and not externally_source_bound)))
                or (condition == "changed"
                    and (status != "changed"
                        or (not source_exists and not externally_source_bound)))
                or (condition == "unseen"
                    and (status != "stable" or source_exists))):
            raise ValueError("affine_support_owner_context_condition_mismatch")
    source_target_probe_overlap_count = 0
    source_target_support_probe_overlap_count = 0
    context_probe_overlap_count = 0
    for source_row in verified_tasks:
        if source_row.get("role") != "source":
            continue
        for target_row in verified_tasks:
            if (target_row.get("role") not in {
                    "positive_target", "negative_target"}
                    or source_row.get("recurrence_context_id") is None
                    or source_row.get("recurrence_context_id") !=
                        target_row.get("recurrence_context_id")):
                continue
            probe_overlap = set(source_row["_probe_inputs"]).intersection(
                target_row["_probe_inputs"])
            support_probe_overlap = set(source_row["_support_inputs"]).intersection(
                target_row["_probe_inputs"])
            if probe_overlap:
                raise ValueError("affine_support_owner_source_target_probe_overlap")
            if support_probe_overlap:
                raise ValueError(
                    "affine_support_owner_source_support_target_probe_overlap")
            source_target_probe_overlap_count += len(probe_overlap)
            source_target_support_probe_overlap_count += len(support_probe_overlap)
    context_groups: dict[str, list[dict[str, Any]]] = {}
    for row in verified_tasks:
        context_id = row.get("recurrence_context_id")
        if context_id is not None:
            context_groups.setdefault(context_id, []).append(row)
    for rows_for_context in context_groups.values():
        for index, left in enumerate(rows_for_context):
            for right in rows_for_context[index + 1:]:
                overlap = set(left["_probe_inputs"]).intersection(
                    right["_probe_inputs"])
                if overlap:
                    raise ValueError(
                        "affine_support_owner_recurrent_probe_overlap")
                context_probe_overlap_count += len(overlap)
    for row in verified_tasks:
        row.pop("_private_context_rule", None)
        row.pop("_probe_inputs", None)
        row.pop("_support_inputs", None)
    task_digests = {row["task_digest"] for row in verified_tasks}
    if task_digests != {row.get("task_digest") for row in tasks}:
        raise ValueError("affine_support_owner_task_roster_mismatch")
    relations = manifest.get("pair_support_relations")
    if (not isinstance(relations, list)
            or any(not isinstance(row, Mapping) for row in relations)
            or any(row.get("source_target_support_overlap_count") != 0
                or row.get("source_target_support_disjoint") is not True
                for row in relations
                if row.get("support_draws_independent") is True)):
        raise ValueError("affine_support_owner_independent_draw_audit_invalid")
    body = {
        "schema_version": _AUDIT_SCHEMA,
        "status": "all_support_owner_receipts_verified",
        "cohort_manifest_digest": manifest_digest,
        "task_builder_sha256": builder_digest,
        "audit_implementation_digest": _implementation_digest(),
        "task_count": len(verified_tasks),
        "verified_support_count": sum(row["support_count"]
            for row in verified_tasks),
        "verified_context_source_target_probe_overlap_count": (
            source_target_probe_overlap_count),
        "verified_context_source_support_target_probe_overlap_count": (
            source_target_support_probe_overlap_count),
        "verified_context_probe_overlap_count": context_probe_overlap_count,
        "context_roster_binding_verified": shared_context_roster is not None,
        "context_roster_digest": context_roster_digest,
        "private_context_rule_conditions_checked": (
            verify_private_context_conditions),
        "verified_task_digests": sorted(task_digests),
        "verified_tasks": sorted(verified_tasks,
            key=lambda row: row["task_digest"]),
        "support_oracle_read": verify_private_context_conditions,
        "support_oracle_key_read": verify_private_context_conditions,
        "support_owner_receipt_read": True,
        "probe_scoring_keys_opened": False,
        "heldout_probe_outputs_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify_cohort(args.cohort), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
