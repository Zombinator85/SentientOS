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
from work.verify_variable_mapping_experience_packet import (
    verify as verify_variable_mapping_source_packet,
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
        source_packet_path: Path, source_context_path: Path | None = None,
        source_intake_path: Path | None = None) -> dict[str, Any]:
    archive_root = archive_root.resolve(strict=True)
    if source_packet_path.is_symlink():
        raise ValueError("heldout_source_packet_symlink_forbidden")
    source_packet_path = source_packet_path.resolve(strict=True)
    source_parent_mode = source_packet_path.parent.stat().st_mode
    if source_parent_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("heldout_source_packet_directory_not_private")
    source_packet = _read_private(source_packet_path)
    _verify_packet(source_packet, _PACKET_SCHEMA_V9)
    source_audit = None
    source_cycles = _SOURCE_CYCLES
    if source_context_path is not None or source_intake_path is not None:
        if source_context_path is None or source_intake_path is None:
            raise ValueError("heldout_source_packet_manifest_incomplete")
        for path in (source_context_path, source_intake_path):
            if path.is_symlink():
                raise ValueError("heldout_source_manifest_symlink_forbidden")
            path = path.resolve(strict=True)
            if (not path.is_file()
                    or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
                raise ValueError("heldout_source_manifest_not_private")
        source_context_path = source_context_path.resolve(strict=True)
        source_intake_path = source_intake_path.resolve(strict=True)
        source_audit = verify_variable_mapping_source_packet(
            archive_root=archive_root, packet_path=source_packet_path,
            context_path=source_context_path, intake_path=source_intake_path)
        if source_audit.get("packet_digest") != source_packet.get("packet_digest"):
            raise ValueError("heldout_source_packet_digest_mismatch")
        source_rows = source_audit["source_run_score_bindings"]
        source_cycles = tuple(row["source_cycle_directory"] for row in
            source_rows)
    else:
        source_rows = None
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
            or plan.get("source_task_count") != len(source_cycles)
            or plan.get("source_packet_digest") !=
                source_packet.get("packet_digest")
            or plan.get("source_verification_audit_digest") !=
                (source_audit.get("audit_digest")
                    if source_audit is not None else None)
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
    support_examples = request.get("target_support_examples")
    support_examples_identify_mapping = (
        isinstance(support_examples, list) and len(support_examples) == 2
        and all(isinstance(item, dict) and set(item) == {
                "probe_input", "observed_answer", "evaluator_correct"}
            and type(item.get("probe_input")) is int
            and type(item.get("observed_answer")) is int
            and item.get("evaluator_correct") is True
            for item in support_examples)
        and len({item["probe_input"] for item in support_examples}) == 2)
    if support_examples is not None and not support_examples_identify_mapping:
        raise ValueError("heldout_public_support_examples_invalid")
    if (key.get("schema_version")
            != "sentientos.experience_induction_heldout_key:v1"
            or key.get("task_digest") != plan.get("task_digest")
            or set(key) != {"schema_version", "task_digest", "commitment_nonce",
                "multiplier", "offset", "probe_inputs",
                "expected_probe_outputs", "oracle_scope"}):
        raise ValueError("heldout_key_binding_invalid")
    family_contract_version = plan.get("family_contract_version", 5)
    if family_contract_version not in {4, 5}:
        raise ValueError("heldout_family_contract_version_invalid")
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
        requires_task_family_history=True,
        family_contract_version=family_contract_version,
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

    source_inputs, source_mappings, bindings = _source_bindings(
        archive_root, source_cycles=source_cycles,
        expected_source_rows=source_rows)
    support_inputs = ({item["probe_input"] for item in support_examples}
        if support_examples_identify_mapping else set())
    support_mapping_identifiable = False
    if support_examples_identify_mapping:
        x1, x2 = (item["probe_input"] for item in support_examples)
        y1, y2 = (item["observed_answer"] for item in support_examples)
        numerator, denominator = y2 - y1, x2 - x1
        support_mapping_identifiable = (numerator % denominator == 0
            and numerator // denominator == multiplier
            and y1 - multiplier * x1 == offset)
    if (set(probe_inputs).intersection(source_inputs)
            or (multiplier, offset) in source_mappings
            or support_inputs.intersection(source_inputs)
            or support_inputs.intersection(probe_inputs)
            or (support_examples_identify_mapping
                and not support_mapping_identifiable)
            or plan.get("source_task_bindings") != bindings
            or plan.get("source_probe_count") != len(source_inputs)
            or plan.get("target_probe_set_digest") != digest(sorted(probe_inputs))
            or (support_examples_identify_mapping and (
                plan.get("source_support_probe_overlap_count") != 0
                or plan.get("support_target_probe_overlap_count") != 0
                or plan.get("target_support_example_count") != 2
                or plan.get("target_support_example_digest")
                    != digest(support_examples)
                or plan.get("answer_function_identifiability")
                    != "two_distinct_affine_support_pairs"))):
        raise ValueError("heldout_source_separation_invalid")
    audit_body = {
        "schema_version": "sentientos.experience_induction_heldout_verification:v1",
        "status": ("heldout_request_and_separate_key_verified"
            if support_mapping_identifiable else
            "heldout_request_verified_target_mapping_unidentifiable"),
        "task_digest": descriptor["task_digest"],
        "source_packet_digest": plan["source_packet_digest"],
        "source_task_count": len(bindings),
        "source_probe_count": len(source_inputs),
        "target_probe_count": len(probe_inputs),
        "source_probe_overlap_count": 0,
        "target_support_example_count": len(support_examples or []),
        "source_support_probe_overlap_count": len(
            source_inputs.intersection(support_inputs)),
        "support_target_probe_overlap_count": len(
            support_inputs.intersection(probe_inputs)),
        "answer_function_identifiable": support_mapping_identifiable,
        "source_mapping_reused": False,
        "answer_key_separate": True,
        "public_request_contains_expected_target_answers": False,
        "support_examples_are_public_training_evidence": bool(
            support_mapping_identifiable),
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
    parser.add_argument("--source-context", type=Path)
    parser.add_argument("--source-intake", type=Path)
    args = parser.parse_args()
    report = verify(archive_root=args.archive_root, block_root=args.block_root,
        source_packet_path=args.source_packet,
        source_context_path=args.source_context,
        source_intake_path=args.source_intake)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
