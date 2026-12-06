"""Freeze a private single-family typed-candidate representation cohort.

This prepares fresh task requests and separately held scoring keys. It does
not render treatment prompts, invoke a model, or score any target response.
The resulting cohort is scoped to one registered task family and cannot
support a cross-family retention claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS,
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY,
    ObjectivePredictionTask,
)
from work.bind_typed_candidate_scope import (
    classify_candidate_task_scope,
    verify_candidate_source_scope_binding,
)
from work.contrastive_candidate_induction import digest
from work.typed_developmental_candidate import verify_typed_development_candidate


_ARMS = (
    "no_history", "raw_experience", "sham_memory", "proposition",
    "prescription", "conditional_prescription", "full_typed",
)
_BLOCKS = 18
_PROBES_PER_BLOCK = 12
_FORBIDDEN_REQUEST_FIELDS = {
    "multiplier", "offset", "expected_probe_outputs", "answer_key",
    "task_commitment_nonce", "commitment_nonce", "nonce",
}


def _read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("typed_representation_input_file_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("typed_representation_input_json_invalid")
    return value


def _private_directory(path: Path) -> Path:
    if path.exists() or path.is_symlink():
        raise ValueError("typed_representation_output_must_be_new")
    path.mkdir(parents=True, mode=0o700)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("typed_representation_directory_not_private")
    return path.resolve(strict=True)


def _write_private(path: Path, value: Any) -> str:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.unlink(missing_ok=True)
        raise ValueError("typed_representation_file_not_private")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _archive_inventory(archive_root: Path) -> tuple[set[int], set[str], dict[str, Any]]:
    """Collect prior integer probe values and task digests without exposing them."""
    if archive_root.is_symlink() or not archive_root.is_dir():
        raise ValueError("typed_representation_archive_root_invalid")
    private_parent = archive_root.absolute()
    while private_parent.name != "rootless-experimental":
        if (private_parent.parent == private_parent
                or private_parent.is_symlink()):
            raise ValueError("typed_representation_archive_custody_root_missing")
        private_parent = private_parent.parent
    if (private_parent.is_symlink()
            or private_parent.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("typed_representation_archive_custody_root_not_private")
    cycles = sorted(archive_root.glob("rootless-cognition-cycle-*"))
    if not cycles:
        raise ValueError("typed_representation_archive_empty")
    probes: set[int] = set()
    task_digests: set[str] = set()
    plan_count = 0
    for cycle in cycles:
        if cycle.is_symlink() or not cycle.is_dir():
            raise ValueError("typed_representation_archive_cycle_invalid")
        plans_root = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "protocols"
        if not plans_root.exists():
            continue
        if plans_root.is_symlink() or not plans_root.is_dir():
            raise ValueError("typed_representation_archive_plans_invalid")
        for path in sorted(plans_root.glob("objective-task-plan-*.json")):
            if path.is_symlink() or not path.is_file():
                raise ValueError("typed_representation_archive_plan_invalid")
            try:
                plan = _read_json(path)
            except (OSError, UnicodeError, json.JSONDecodeError, ValueError):
                raise ValueError("typed_representation_archive_plan_unreadable") from None
            task = plan.get("task")
            descriptor = plan.get("task_descriptor")
            if not isinstance(task, dict) or not isinstance(descriptor, dict):
                raise ValueError("typed_representation_archive_task_missing")
            probes_value = task.get("probe_inputs")
            if probes_value is None and type(task.get("probe_input")) is int:
                probes_value = [task["probe_input"]]
            if not isinstance(probes_value, list) or any(
                    type(value) is not int for value in probes_value):
                raise ValueError("typed_representation_archive_probes_invalid")
            probes.update(probes_value)
            task_digest = descriptor.get("task_digest")
            if isinstance(task_digest, str):
                task_digests.add(task_digest)
            plan_count += 1
    inventory = {
        "archive_cycle_count": len(cycles),
        "objective_task_plan_count": plan_count,
        "distinct_prior_integer_probe_count": len(probes),
        "distinct_prior_task_digest_count": len(task_digests),
        "probe_set_digest": digest(sorted(probes)),
        "task_digest_set_digest": digest(sorted(task_digests)),
    }
    if plan_count == 0:
        raise ValueError("typed_representation_archive_has_no_task_plans")
    return probes, task_digests, inventory


def _source_probe_values(packet: dict[str, Any]) -> set[int]:
    result: set[int] = set()
    for row in packet.get("source_cases", []):
        try:
            context = json.loads(row["context_summary"])
        except (KeyError, TypeError, json.JSONDecodeError):
            raise ValueError("typed_representation_source_case_context_invalid") from None
        value = context.get("probe_input")
        if type(value) is not int:
            raise ValueError("typed_representation_source_probe_invalid")
        result.add(value)
    return result


def freeze(*, archive_root: Path, output_root: Path, packet_path: Path,
        candidate_path: Path, scope_binding_path: Path,
        source_verification_path: Path, block_count: int = _BLOCKS
        ) -> dict[str, Any]:
    if type(block_count) is not int or not 1 <= block_count <= _BLOCKS:
        raise ValueError("typed_representation_block_count_invalid")
    packet = _read_json(packet_path)
    candidate_artifact = _read_json(candidate_path)
    scope_binding = _read_json(scope_binding_path)
    source_audit = _read_json(source_verification_path)
    family = packet.get("task_family_id")
    if (family != ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY
            or family not in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
            or packet.get("held_out_material_included") is not False
            or packet.get("answer_keys_included") is not False
            or candidate_artifact.get("packet_digest") != packet.get("packet_digest")
            or candidate_artifact.get("authority") is not False
            or candidate_artifact.get("resident_integration") is not False
            or candidate_artifact.get("model_inference_performed") is not False):
        raise ValueError("typed_representation_source_binding_invalid")
    candidate = candidate_artifact.get("candidate")
    if not isinstance(candidate, dict):
        raise ValueError("typed_representation_candidate_missing")
    verify_typed_development_candidate(candidate)
    verify_candidate_source_scope_binding(binding=scope_binding,
        packet=packet, expected_packet_digest=packet["packet_digest"],
        candidate_record=candidate_artifact)

    audit_body = dict(source_audit)
    audit_digest = audit_body.pop("audit_digest", None)
    if (source_audit.get("schema_version") !=
            "sentientos.experience_packet_verification_audit:v1"
            or source_audit.get("status") != "experience_packet_bindings_verified"
            or source_audit.get("source_provenance_verified") is not True
            or source_audit.get("verification_posture") !=
                "source_archive_receipts_and_scores_reopened"
            or source_audit.get("packet_digest") != packet.get("packet_digest")
            or source_audit.get("source_cases_digest") !=
                packet.get("source_cases_digest")
            or audit_digest != digest(audit_body)):
        raise ValueError("typed_representation_source_audit_invalid")

    prior_probes, prior_task_digests, inventory = _archive_inventory(
        archive_root.resolve(strict=True))
    prior_probes.update(_source_probe_values(packet))
    family_mapping = FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS[family]
    target_low, target_high = packet["experience_context"][
        "future_target_input_ranges"][0]
    available_target_probes = [value for value in range(target_low,
        target_high + 1) if value not in prior_probes]
    if len(available_target_probes) < block_count * _PROBES_PER_BLOCK:
        raise ValueError("typed_representation_fresh_target_capacity_insufficient")
    root = _private_directory(output_root)
    requests_dir = _private_directory(root / "target-requests")
    keys_dir = _private_directory(root / "scoring-keys")
    rng = secrets.SystemRandom()
    used_probes = set(prior_probes)
    remaining_target_probes = set(available_target_probes)
    used_task_digests = set(prior_task_digests)
    block_rows: list[dict[str, Any]] = []
    for block_index in range(1, block_count + 1):
        probes = sorted(rng.sample(sorted(remaining_target_probes),
            _PROBES_PER_BLOCK))
        remaining_target_probes.difference_update(probes)
        task = ObjectivePredictionTask(
            multiplier=family_mapping[0], offset=family_mapping[1],
            probe_input=probes[0], additional_probe_inputs=tuple(probes[1:]),
            task_family_id=family, requires_task_family_history=True,
            family_contract_version=6,
            history_task_family_ids=(family,), response_contract_version=2)
        descriptor = task.public_descriptor()
        task_digest = descriptor["task_digest"]
        if task_digest in used_task_digests:
            raise ValueError("typed_representation_target_task_digest_reused")
        evaluation_context = {
            "task_family_id": family,
            "task_kind": scope_binding["evidence_scope"]["task_kind"],
            "transformation_class": scope_binding["evidence_scope"][
                "transformation_class"],
            "mapping_scope": scope_binding["evidence_scope"]["mapping_scope"],
            "task_digest": task_digest,
            "probe_values": probes,
        }
        classification = classify_candidate_task_scope(
            binding=scope_binding, packet=packet,
            expected_packet_digest=packet["packet_digest"],
            candidate_record=candidate_artifact,
            evaluation_context=evaluation_context)
        if classification.get("status") != "eligible_for_transfer_evaluation":
            raise ValueError("typed_representation_target_scope_ineligible")
        request_id = "typed-candidate-target-" + secrets.token_hex(16)
        request_body = {
            "schema_version": "sentientos.typed_candidate_target_request:v1",
            "request_id": request_id,
            "task_descriptor": descriptor,
            "answer_keys_included": False,
            "candidate_authority": False,
            "resident_integration": False,
        }
        if _FORBIDDEN_REQUEST_FIELDS.intersection(request_body):
            raise ValueError("typed_representation_target_request_contains_key")
        if _FORBIDDEN_REQUEST_FIELDS.intersection(descriptor):
            raise ValueError("typed_representation_task_descriptor_contains_key")
        request_digest = digest(request_body)
        request = {**request_body, "request_digest": request_digest}
        expected = [family_mapping[0] * value + family_mapping[1]
            for value in probes]
        key = {
            "schema_version": "sentientos.typed_candidate_target_scoring_key:v1",
            "request_digest": request_digest,
            "task_digest": task_digest,
            "task_commitment_nonce": task.commitment_nonce,
            "task_specification": task.specification(),
            "multiplier": family_mapping[0],
            "offset": family_mapping[1],
            "probe_inputs": probes,
            "expected_probe_outputs": expected,
        }
        used_probes.update(probes)
        used_task_digests.add(task_digest)
        suffix = f"{block_index:02d}"
        request_file = requests_dir / ("block-" + suffix + ".json")
        key_file = keys_dir / ("block-" + suffix + ".json")
        request_file_digest = _write_private(request_file, request)
        key_file_digest = _write_private(key_file, key)
        block_rows.append({
            "block_id": "typed-candidate-block-" + suffix,
            "task_digest": task.public_descriptor()["task_digest"],
            "request_digest": request["request_digest"],
            "request_file_digest": request_file_digest,
            "scoring_key_file_digest": key_file_digest,
            "scope_classification_digest": classification[
                "classification_digest"],
            "scope_classification_status": classification["status"],
            "target_probe_count": _PROBES_PER_BLOCK,
            "arm_order": rng.sample(list(_ARMS), len(_ARMS)),
            "evaluation_context_digest": digest(evaluation_context),
        })

    preregistration_body = {
        "schema_version": "sentientos.typed_candidate_representation_preregistration:v1",
        "status": ("single_family_pilot_frozen_prompts_not_yet_audited"
            if block_count < _BLOCKS else
            "single_family_target_cohort_frozen_prompts_not_yet_audited"),
        "source_packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "source_verification_audit_digest": audit_digest,
        "source_scope_binding_digest": scope_binding["binding_digest"],
        "task_family_id": family,
        "family_mapping_commitment": "registered_fixed_mapping_not_disclosed_to_model",
        "block_count": block_count,
        "probes_per_block": _PROBES_PER_BLOCK,
        "total_target_probes": block_count * _PROBES_PER_BLOCK,
        "arm_names": list(_ARMS),
        "arm_order_randomized_within_block": True,
        "model_tag": "sentientos-hermes4:14b-q4km",
        "model_blob_digest": "sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073",
        "ollama_template_digest": "sha256:13584952422bdecb6144b2071ce16c7e4fa90b37c89d7b99fec2c206d690c4292",
        "model_context_tokens": 4096,
        "generation_reserve_tokens": 1024,
        "response_contract_version": 2,
        "target_answers_in_candidate_induction": False,
        "held_out_keys_in_model_requests": False,
        "independent_scoring_required": True,
        "target_scope_claim_limit": (
            "single_family_pilot_only_no_cross_family_or_retention_claim"
            if block_count < _BLOCKS else "one_registered_family_only"),
        "resident_integration": False,
        "candidate_authority": False,
        "inference_performed": False,
        "archive_overlap_inventory": inventory,
        "target_task_digest_set_digest": digest(sorted(
            row["task_digest"] for row in block_rows)),
        "target_request_digest_set_digest": digest(sorted(
            row["request_digest"] for row in block_rows)),
        "blocks": block_rows,
    }
    preregistration = {**preregistration_body,
        "preregistration_digest": digest(preregistration_body)}
    report = {
        "schema_version": "sentientos.typed_candidate_representation_freeze_receipt:v1",
        "status": preregistration["status"],
        "preregistration_digest": preregistration["preregistration_digest"],
        "source_packet_digest": packet["packet_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "source_verification_audit_digest": audit_digest,
        "task_family_id": family,
        "block_count": block_count,
        "probes_per_block": _PROBES_PER_BLOCK,
        "total_target_probes": block_count * _PROBES_PER_BLOCK,
        "arm_count": len(_ARMS),
        "target_probe_overlap_count": len(used_probes) - len(prior_probes),
        "source_archive_plan_count": inventory["objective_task_plan_count"],
        "source_archive_cycle_count": inventory["archive_cycle_count"],
        "all_scope_classifications_eligible": all(row[
            "scope_classification_status"] == "eligible_for_transfer_evaluation"
            for row in block_rows),
        "answer_keys_separated": True,
        "inference_performed": False,
        "resident_integration": False,
        "candidate_authority": False,
    }
    _write_private(root / "preregistration.json", preregistration)
    _write_private(root / "freeze-receipt.json", report)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--scope-binding", type=Path, required=True)
    parser.add_argument("--source-verification", type=Path, required=True)
    parser.add_argument("--blocks", type=int, default=_BLOCKS)
    args = parser.parse_args()
    report = freeze(archive_root=args.archive_root,
        output_root=args.output_root, packet_path=args.packet,
        candidate_path=args.candidate, scope_binding_path=args.scope_binding,
        source_verification_path=args.source_verification,
        block_count=args.blocks)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
