"""Audit typed-candidate citations and source-example fit without target data."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.bind_typed_candidate_scope import verify_candidate_source_scope_binding
from work.contrastive_candidate_induction import (
    digest, verify_induced_candidate_against_packet,
)
from work.typed_developmental_candidate import verify_typed_development_candidate


def _read(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError("typed_source_claim_audit_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("typed_source_claim_audit_json_invalid")
    return value


def audit(*, packet_path: Path, candidate_path: Path,
        scope_binding_path: Path) -> dict[str, Any]:
    packet = _read(packet_path)
    candidate_record = _read(candidate_path)
    scope_binding = _read(scope_binding_path)
    candidate = candidate_record.get("candidate")
    if not isinstance(candidate, dict):
        raise ValueError("typed_source_claim_candidate_missing")
    verify_typed_development_candidate(candidate)
    verify_induced_candidate_against_packet(candidate=candidate, packet=packet,
        expected_packet_digest=packet.get("packet_digest"))
    verify_candidate_source_scope_binding(binding=scope_binding,
        packet=packet, expected_packet_digest=packet["packet_digest"],
        candidate_record=candidate_record)

    cases = packet.get("source_cases")
    if not isinstance(cases, list) or len(cases) != 4:
        raise ValueError("typed_source_claim_case_set_invalid")
    source_by_evidence = {row.get("evidence_digest"): row for row in cases
        if isinstance(row, dict)}
    if len(source_by_evidence) != len(cases):
        raise ValueError("typed_source_claim_evidence_identity_ambiguous")

    rule_match = re.search(
        r"output\s*=\s*(-?\d+)\s*\*\s*input\s*([+-])\s*(\d+)",
        candidate.get("prescription", ""), re.IGNORECASE)
    if rule_match is None:
        raise ValueError("typed_source_claim_affine_rule_not_parseable")
    multiplier = int(rule_match.group(1))
    offset = int(rule_match.group(3)) * (1 if rule_match.group(2) == "+" else -1)

    referenced: dict[str, str] = {}
    for category in ("supporting_evidence", "opposing_evidence"):
        refs = candidate.get(category)
        if not isinstance(refs, list):
            raise ValueError("typed_source_claim_reference_list_invalid")
        for ref in refs:
            if not isinstance(ref, dict):
                raise ValueError("typed_source_claim_reference_invalid")
            evidence_digest = ref.get("evidence_digest")
            source = source_by_evidence.get(evidence_digest)
            if (not isinstance(source, dict)
                    or any(ref.get(field) != source.get(field) for field in (
                        "record_id", "record_digest", "score_digest",
                        "source_task_digest", "outcome"))
                    or evidence_digest in referenced):
                raise ValueError("typed_source_claim_reference_mismatch")
            referenced[evidence_digest] = category
    if set(referenced) != set(source_by_evidence):
        raise ValueError("typed_source_claim_reference_coverage_incomplete")

    result_counts = {"correct": 0, "wrong": 0}
    fit_counts = {"correct": 0, "wrong": 0}
    abstentions = {"correct": 0, "wrong": 0}
    for source in cases:
        outcome = source.get("outcome")
        if outcome not in result_counts:
            raise ValueError("typed_source_claim_outcome_unsupported")
        summary = json.loads(source["observed_response_summary"])
        context = json.loads(source["context_summary"])
        if (not isinstance(summary, dict) or not isinstance(context, dict)
                or type(context.get("probe_input")) is not int
                or type(summary.get("abstained")) is not bool):
            raise ValueError("typed_source_claim_observation_shape_invalid")
        result_counts[outcome] += 1
        if summary["abstained"]:
            abstentions[outcome] += 1
            continue
        observed = summary.get("observed_answer")
        if type(observed) is not int:
            raise ValueError("typed_source_claim_observed_answer_invalid")
        if observed == multiplier * context["probe_input"] + offset:
            fit_counts[outcome] += 1

    if (result_counts != {"correct": 3, "wrong": 1}
            or len(candidate.get("supporting_evidence", [])) != 3
            or len(candidate.get("opposing_evidence", [])) != 1
            or fit_counts["correct"] != 3
            or abstentions["correct"] != 0):
        raise ValueError("typed_source_claim_proposition_not_supported")

    body = {
        "schema_version": "sentientos.typed_candidate_source_claim_audit:v1",
        "status": "citations_verified_and_source_fit_recomputed",
        "packet_digest": packet["packet_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "scope_binding_digest": scope_binding["binding_digest"],
        "task_family_id": packet["task_family_id"],
        "prescription_rule": {"multiplier": multiplier, "offset": offset},
        "source_case_count": len(cases),
        "reported_outcome_counts": result_counts,
        "formula_matches_on_reported_correct_source_cases": fit_counts["correct"],
        "formula_matches_on_reported_wrong_source_cases": fit_counts["wrong"],
        "abstained_source_cases": abstentions,
        "supporting_citations_verified": len(candidate["supporting_evidence"]),
        "opposing_citations_verified": len(candidate["opposing_evidence"]),
        "semantic_applicability_verified_before_target_evaluation":
            scope_binding.get("semantic_applicability_verified"),
        "target_material_read": False,
        "inference_performed": False,
        "resident_integration": False,
        "authority": False,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--scope-binding", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(packet_path=args.packet,
            candidate_path=args.candidate,
            scope_binding_path=args.scope_binding), sort_keys=True))
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
