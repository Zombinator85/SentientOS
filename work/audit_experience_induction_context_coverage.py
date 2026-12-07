"""Audit whether a verified induction packet exposes usable contexts.

This source-only audit binds the packet and verification receipt, summarizes
context fields visible in the compact method prompt, and never opens held-out
inputs or answer keys.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.experience_induction_method_packets import (
    _compact_source_view,
    _verified_source_audit,
    _verified_source_packet,
)
from work.negative_guidance_intervention import digest
from work.audit_token_matched_representation_prompts import (
    _sha256_file,
    _verify_private_directory,
    _write_private_report,
)


def _read_object(path: Path) -> dict[str, Any]:
    if (path.is_symlink() or not path.is_file()
            or path.stat().st_size > 2_000_000):
        raise ValueError("context_coverage_input_file_invalid")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("context_coverage_input_json_invalid") from None
    if not isinstance(value, dict):
        raise ValueError("context_coverage_input_object_invalid")
    return value


def audit(*, source_packet_path: Path, source_audit_path: Path
        ) -> dict[str, Any]:
    packet_root = _verify_private_directory(source_packet_path.parent)
    audit_root = _verify_private_directory(source_audit_path.parent)
    if packet_root != audit_root:
        raise ValueError("context_coverage_source_root_mismatch")
    packet = _read_object(source_packet_path)
    source_audit = _read_object(source_audit_path)
    verified_packet = _verified_source_packet(packet,
        expected_packet_digest=packet.get("packet_digest"))
    audit_digest = _verified_source_audit(source_audit,
        packet=verified_packet)
    compact = _compact_source_view(verified_packet)
    cases = compact.get("source_cases")
    experience_context = packet.get("experience_context")
    if (not isinstance(cases, list) or not isinstance(experience_context, dict)
            or packet.get("held_out_material_included") is not False
            or packet.get("answer_keys_included") is not False
            or experience_context.get("mapping_values_included") is not False
            or experience_context.get("future_target_probe_values_included")
                is not False):
        raise ValueError("context_coverage_source_posture_invalid")

    groups: dict[str, dict[str, int]] = {}
    context_keys: set[str] | None = None
    condition_values: set[str] = set()
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("context_coverage_case_invalid")
        task_id, outcome = case.get("task_id"), case.get("outcome")
        context = case.get("context")
        if (not isinstance(task_id, str) or not task_id
                or not isinstance(outcome, str)
                or not isinstance(context, dict)
                or not isinstance(context.get("source_condition_id"), str)):
            raise ValueError("context_coverage_case_context_invalid")
        keys = set(context)
        if context_keys is None:
            context_keys = keys
        elif keys != context_keys:
            raise ValueError("context_coverage_case_context_shape_mismatch")
        condition_values.add(context["source_condition_id"])
        counts = groups.setdefault(task_id, {})
        counts[outcome] = counts.get(outcome, 0) + 1

    group_outcome_shape_counts: dict[tuple[tuple[str, int], ...], int] = {}
    for counts in groups.values():
        shape = tuple(sorted(counts.items()))
        group_outcome_shape_counts[shape] = (
            group_outcome_shape_counts.get(shape, 0) + 1)
    context_shape = sorted(context_keys or ())
    mapping_scope = experience_context.get("mapping_scope")
    same_task_family_only = (
        compact.get("task_family_id") == "integer_affine_prediction"
        and mapping_scope == "one_hidden_mapping_per_source_task_digest"
        and context_shape == ["probe_input", "source_condition_id"]
        and len(condition_values) == 1)
    repository_root = Path(__file__).resolve().parents[1]
    implementation_sources = (
        Path(__file__).resolve(),
        repository_root / "work" / "experience_induction_method_packets.py",
        repository_root / "work" / "contrastive_candidate_induction.py",
        repository_root / "work" / "audit_token_matched_representation_prompts.py",
        repository_root / "work" / "negative_guidance_intervention.py",
    )
    implementation_digests = {
        source.relative_to(repository_root).as_posix():
            "sha256:" + _sha256_file(source)
        for source in implementation_sources
    }
    body = {
        "schema_version": "sentientos.experience_induction_context_coverage_audit:v1",
        "status": ("provenance_groups_not_semantic_applicability_contexts"
            if same_task_family_only else
            "context_semantic_review_required"),
        "source_packet_digest": packet["packet_digest"],
        "source_cases_digest": packet["source_cases_digest"],
        "source_verification_audit_digest": audit_digest,
        "implementation_source_digests": implementation_digests,
        "task_family_id": compact.get("task_family_id"),
        "mapping_scope": mapping_scope,
        "case_count": len(cases),
        "task_group_count": len(groups),
        "task_group_outcome_shapes": [
            {"outcomes": [[name, count] for name, count in shape],
                "group_count": group_count}
            for shape, group_count in sorted(
                group_outcome_shape_counts.items())],
        "model_visible_case_context_fields": context_shape,
        "model_visible_source_condition_values": sorted(condition_values),
        "semantic_applicability_context_count_established": False,
        "selector_bank_ready": False,
        "target_probes_included": False,
        "answer_keys_included": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-packet", type=Path, required=True)
    parser.add_argument("--source-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit(source_packet_path=args.source_packet,
            source_audit_path=args.source_audit)
        _write_private_report(args.output, report)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps({"status": report["status"],
        "audit_digest": report["audit_digest"],
        "task_group_count": report["task_group_count"],
        "selector_bank_ready": report["selector_bank_ready"]},
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
