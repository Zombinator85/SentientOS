"""Verify a privately staged held-out variable-mapping request and key."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from sentientos.resident_developmental_cognition import objective_request_payload
from work.negative_guidance_intervention import digest
from work.contrastive_candidate_induction import _PACKET_SCHEMA_V9
from work.verify_contrastive_candidate_packet_rebinding import (
    _verify_packet,
)
from work.prepare_experience_induction_heldout_block import (
    _FORBIDDEN_PUBLIC_FIELDS,
    _SOURCE_CYCLES,
    _source_bindings,
)


def _read_private(path: Path, *, max_bytes: int = 1_048_576) -> dict[str, Any]:
    if (path.is_symlink() or not path.is_file()
            or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            or path.stat().st_size > max_bytes):
        raise ValueError("heldout_private_file_invalid")
    raw = path.read_bytes()
    value = json.loads(raw.decode("utf-8"))
    if (not isinstance(value, dict)
            or json.dumps(value, ensure_ascii=False, sort_keys=True,
                separators=(",", ":"), allow_nan=False).encode("utf-8")
                + b"\n" != raw):
        raise ValueError("heldout_private_json_noncanonical")
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _has_private_public_field(value: Any) -> bool:
    if isinstance(value, dict):
        return (bool(_FORBIDDEN_PUBLIC_FIELDS.intersection(value))
            or any(_has_private_public_field(item) for item in value.values()))
    if isinstance(value, list):
        return any(_has_private_public_field(item) for item in value)
    return False


def verify(*, archive_root: Path, block_root: Path,
        source_packet_path: Path) -> dict[str, Any]:
    archive_root = archive_root.resolve(strict=True)
    if source_packet_path.is_symlink():
        raise ValueError("heldout_source_packet_symlink_forbidden")
    source_packet_path = source_packet_path.resolve(strict=True)
    source_parent_mode = source_packet_path.parent.stat().st_mode
    if source_parent_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("heldout_source_packet_directory_not_private")
    source_packet = _read_private(source_packet_path)
    _verify_packet(source_packet, _PACKET_SCHEMA_V9)
    if (block_root.is_symlink() or not block_root.is_dir()
            or block_root.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("heldout_block_root_not_private")
    request_path = block_root / "target-request" / "target-request.json"
    key_path = block_root / "scoring-key" / "answer-key.json"
    plan_path = block_root / "heldout-plan.json"
    request = _read_private(request_path)
    key = _read_private(key_path)
    plan = _read_private(plan_path)
    request_dir = request_path.parent
    key_dir = key_path.parent
    for directory in (request_dir, key_dir):
        if (directory.is_symlink() or not directory.is_dir()
                or directory.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("heldout_child_directory_not_private")

    body = dict(plan)
    recorded_plan_digest = body.pop("plan_digest", None)
    if (plan.get("schema_version") !=
            "sentientos.experience_induction_heldout_plan:v1"
            or recorded_plan_digest != digest(body)
            or plan.get("target_probe_count") != 12
            or plan.get("source_task_count") != 3
            or plan.get("source_packet_digest") !=
                source_packet.get("packet_digest")
            or plan.get("source_target_probe_overlap_count") != 0
            or plan.get("target_keys_separate_from_request") is not True
            or plan.get("target_request_exposed_to_candidate_induction") is not False
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("inference_performed") is not False):
        raise ValueError("heldout_plan_binding_invalid")
    if (_sha256(request_path) != plan.get("target_public_request_file_sha256")
            or _sha256(key_path) != plan.get("private_key_file_sha256")):
        raise ValueError("heldout_file_digest_mismatch")
    if (request.get("schema_version") !=
            "sentientos.experience_induction_heldout_request:v1"
            or request.get("target_probes_included") is not True
            or request.get("answer_keys_included") is not False
            or request.get("candidate_authority") is not False
            or request.get("resident_integration") is not False
            or _has_private_public_field(request)):
        raise ValueError("heldout_public_request_private_fields_invalid")
    descriptor = request.get("task_descriptor")
    if (not isinstance(descriptor, dict)
            or descriptor.get("task_digest") != plan.get("task_digest")
            or descriptor.get("task_family_id")
                != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or descriptor.get("probe_count") != 12
            or descriptor.get("requires_task_family_history") is not True):
        raise ValueError("heldout_public_descriptor_invalid")
    if (key.get("schema_version")
            != "sentientos.experience_induction_heldout_key:v1"
            or key.get("task_digest") != plan.get("task_digest")
            or set(key) != {"schema_version", "task_digest", "commitment_nonce",
                "multiplier", "offset", "probe_inputs",
                "expected_probe_outputs", "oracle_scope"}):
        raise ValueError("heldout_key_binding_invalid")
    probe_inputs = key.get("probe_inputs")
    outputs = key.get("expected_probe_outputs")
    multiplier, offset, nonce = (key.get("multiplier"), key.get("offset"),
        key.get("commitment_nonce"))
    if (not isinstance(probe_inputs, list) or len(probe_inputs) != 12
            or any(type(value) is not int for value in probe_inputs)
            or len(set(probe_inputs)) != 12
            or not isinstance(outputs, list) or len(outputs) != 12
            or any(type(value) is not int for value in outputs)
            or type(multiplier) is not int or type(offset) is not int
            or not isinstance(nonce, str) or len(nonce) != 64):
        raise ValueError("heldout_key_values_invalid")
    task = ObjectivePredictionTask(
        multiplier=multiplier, offset=offset,
        probe_input=probe_inputs[0], additional_probe_inputs=tuple(
            probe_inputs[1:]), task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        requires_task_family_history=True, family_contract_version=5,
        commitment_nonce=nonce)
    if (task.public_descriptor() != descriptor
            or outputs != [multiplier * value + offset
                for value in probe_inputs]):
        raise ValueError("heldout_task_or_answer_key_reconstruction_failed")
    private_payload = objective_request_payload(
        request_id="experience-induction-heldout-target-v1", task=task)
    if private_payload.get("request_digest") != plan.get(
            "private_task_request_digest"):
        raise ValueError("heldout_private_request_binding_invalid")

    source_inputs, source_mappings, bindings = _source_bindings(archive_root)
    if (set(probe_inputs).intersection(source_inputs)
            or (multiplier, offset) in source_mappings
            or plan.get("source_task_bindings") != bindings
            or plan.get("source_probe_count") != len(source_inputs)
            or plan.get("target_probe_set_digest") != digest(sorted(probe_inputs))):
        raise ValueError("heldout_source_separation_invalid")
    audit_body = {
        "schema_version": "sentientos.experience_induction_heldout_verification:v1",
        "status": "heldout_request_and_separate_key_verified",
        "task_digest": descriptor["task_digest"],
        "source_packet_digest": plan["source_packet_digest"],
        "source_task_count": len(bindings),
        "source_probe_count": len(source_inputs),
        "target_probe_count": len(probe_inputs),
        "source_probe_overlap_count": 0,
        "source_mapping_reused": False,
        "answer_key_separate": True,
        "public_request_contains_answer_values": False,
        "candidate_induction_exposed": False,
        "inference_performed": False,
        "heldout_evaluation_performed": False,
    }
    return {**audit_body, "audit_digest": digest(audit_body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--block-root", type=Path, required=True)
    parser.add_argument("--source-packet", type=Path, required=True)
    args = parser.parse_args()
    report = verify(archive_root=args.archive_root, block_root=args.block_root,
        source_packet_path=args.source_packet)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
