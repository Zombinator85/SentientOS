"""Audit explicit candidate claims against their cited source observations.

This is a source-only heuristic analysis. It never reads held-out material,
changes a candidate, grants authority, or proves the meaning of free-form text.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
from pathlib import Path
import re
from typing import Any, Mapping

from work.audit_token_matched_experience_induction_packets import (
    _METHODS_REQUIRED,
    _read_method_packets,
    _verify_packet,
)
from work.audit_token_matched_representation_prompts import (
    _verify_private_directory,
    _write_private_report,
)
from work.contrastive_candidate_induction import (
    _FAILURE_OUTCOMES,
    _SUCCESS_OUTCOMES,
    _case_ref,
    _normalize_case,
    build_source_probe_condition_aware_contrastive_candidate_induction_packet,
    build_variable_mapping_source_contrastive_candidate_induction_packet,
)
from work.experience_induction_method_packets import (
    _compact_source_view,
    _verified_source_packet,
)
from work.negative_guidance_intervention import digest
from sentientos.strict_json import strict_json_loads
from sentientos.local_runtime_provisioning import semantic_digest


_PAIR_PATTERNS = (
    re.compile(r"\b(?:probe_input|input)\s*[:=]?\s*(-?\d+)"
        r"[^\n]{0,180}?\b(?:observed_answer|observed_output|output|answer)"
        r"\s*[:=]?\s*(-?\d+)", re.IGNORECASE),
    re.compile(r"\bfor\s+input\s+(-?\d+)\b.{0,160}?"
        r"\b(?:output|answer)\s+(?:as|of)\s+(-?\d+)", re.IGNORECASE),
)
_FORMULA_PATTERNS = (
    re.compile(r"\b(?:slope\s*)?m\s*=\s*(-?\d+(?:\.\d+)?)"
        r"\s*(?:,|and)\s*(?:intercept\s*)?b\s*=\s*(-?\d+(?:\.\d+)?)",
        re.IGNORECASE),
    re.compile(r"\b(?:f\s*\(\s*x\s*\)|output)\s*=\s*"
        r"(-?\d+(?:\.\d+)?)\s*\*?\s*x\s*([+-])\s*"
        r"(\d+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(r"\bmaps?\s+x\s+to\s+(-?\d+(?:\.\d+)?)\s*\*?\s*x"
        r"\s*([+-])\s*(\d+(?:\.\d+)?)", re.IGNORECASE),
)
_OUTSIDE_SCOPE = re.compile(r"\boutside\b.{0,48}\b(?:range|input|training)\b",
    re.IGNORECASE | re.DOTALL)
_METHODS = frozenset(_METHODS_REQUIRED)
_SHA256 = re.compile(r"sha256:[0-9a-f]{64}\Z")


def _read_object(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError("candidate_claim_audit_input_file_invalid")
    value = strict_json_loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("candidate_claim_audit_input_object_required")
    return value


def _references(value: object) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, Mapping)]


def _claim_rows(method: str, output: Mapping[str, Any]
        ) -> list[tuple[str, str, list[Mapping[str, Any]]]]:
    rows: list[tuple[str, str, list[Mapping[str, Any]]]] = []
    if method == "reflexion":
        lesson = output.get("lesson", output.get("reflection"))
        if not isinstance(lesson, str):
            raise ValueError("candidate_claim_audit_reflexion_text_invalid")
        refs = _references(output.get("cited_evidence"))
        if "observation" in output:
            observation = output.get("observation")
            if (not isinstance(observation, Mapping)
                    or set(observation) != {"case_id", "task_id",
                        "probe_input", "observed_answer", "outcome"}
                    or len(refs) != 1
                    or not isinstance(observation.get("case_id"), str)
                    or not isinstance(observation.get("task_id"), str)
                    or type(observation.get("probe_input")) is not int
                    or (observation.get("observed_answer") is not None
                        and type(observation.get("observed_answer")) is not int)
                    or observation.get("outcome") not in {
                        "wrong", "inappropriate_abstention"}):
                raise ValueError("candidate_claim_audit_reflexion_observation_invalid")
        rows.append(("lesson", lesson, refs))
    elif method == "expel_insight":
        for index, insight in enumerate(output["insights"]):
            refs = (_references(insight["supporting_evidence"])
                + _references(insight["opposing_evidence"]))
            rows.append((f"insights[{index}].text", insight["text"], refs))
            rows.append((f"insights[{index}].invalidation_conditions",
                insight["invalidation_conditions"], refs))
    elif method == "autoguide":
        refs = (_references(output["supporting_evidence"])
            + _references(output["opposing_evidence"]))
        for field in ("condition", "guideline", "invalidation_conditions"):
            rows.append((field, output[field], refs))
    elif method == "plugmem_typed":
        refs = (_references(output["supporting_evidence"])
            + _references(output["opposing_evidence"]))
        for field in ("proposition", "prescription", "invalidation_conditions"):
            rows.append((field, output[field], refs))
        for index, predicate in enumerate(output["applicability_predicates"]):
            rows.append((f"applicability_predicates[{index}]", predicate, refs))
    elif method == "reasoningbank":
        for index, memory in enumerate(output["memories"]):
            rows.append((f"memories[{index}].lesson", memory["lesson"],
                _references(memory["cited_evidence"])))
    else:
        raise ValueError("candidate_claim_audit_method_invalid")
    return rows


def _pairs(text: str) -> list[tuple[int, int]]:
    found: list[tuple[int, int]] = []
    for pattern in _PAIR_PATTERNS:
        found.extend((int(match.group(1)), int(match.group(2)))
            for match in pattern.finditer(text))
    return list(dict.fromkeys(found))


def _formulas(text: str) -> list[tuple[Fraction, Fraction]]:
    found: list[tuple[Fraction, Fraction]] = []
    for index, pattern in enumerate(_FORMULA_PATTERNS):
        for match in pattern.finditer(text):
            if index == 0:
                slope, intercept = (Fraction(match.group(1)),
                    Fraction(match.group(2)))
            else:
                slope = Fraction(match.group(1))
                magnitude = Fraction(match.group(3))
                intercept = magnitude if match.group(2) == "+" else -magnitude
            found.append((slope, intercept))
    return list(dict.fromkeys(found))


def _case_observation(case: Mapping[str, Any]) -> dict[str, Any]:
    context = strict_json_loads(case["context_summary"])
    observed = strict_json_loads(case["observed_response_summary"])
    probe_input = context.get("probe_input")
    answer = observed.get("observed_answer")
    if (type(probe_input) is not int
            or (answer is not None and type(answer) is not int)
            or case.get("outcome") not in _SUCCESS_OUTCOMES | _FAILURE_OUTCOMES):
        raise ValueError("candidate_claim_audit_source_observation_invalid")
    return {"probe_input": probe_input, "observed_answer": answer,
        "outcome": case["outcome"],
        "source_task_digest": case["source_task_digest"]}


def _verify_candidate(candidate: Mapping[str, Any], *, method: str,
        packet: Mapping[str, Any]) -> Mapping[str, Any]:
    body = dict(candidate)
    recorded = body.pop("candidate_digest", None)
    if (recorded != digest(body)
            or candidate.get("method") != method
            or candidate.get("method_packet_digest")
                != packet.get("method_packet_digest")
            or candidate.get("source_packet_digest")
                != packet.get("source_packet_digest")
            or candidate.get("source_cases_digest")
                != packet.get("source_cases_digest")
            or candidate.get("semantic_validation_posture")
                != "structure_and_citations_only"
            or candidate.get("candidate_authority") is not False
            or candidate.get("resident_integration") is not False
            or not isinstance(candidate.get("method_output"), Mapping)):
        raise ValueError("candidate_claim_audit_candidate_binding_invalid")
    return candidate["method_output"]


def _verify_packet_for_claim_audit(packet: Mapping[str, Any], *, method: str
        ) -> tuple[dict[str, Any], str]:
    """Verify current packets and reconstruct digest-bound legacy v1 packets.

    The retrospective auditor accepts the historical instruction as part of
    its packet digest. It does not require that wording to equal the current
    method prompt, but it rebuilds the original score-bound source packet from
    its cited cases and compares every retained field and digest.
    """
    schema = packet.get("schema_version")
    if schema != "sentientos.experience_induction_method_packet:v1":
        source, _encoded = _verify_packet(dict(packet), method=method)
        return source, str(schema)

    required = {
        "schema_version", "method", "source_packet_digest",
        "source_cases_digest", "source_verification_audit_digest",
        "request", "request_digest", "request_utf8_bytes",
        "target_probes_included", "answer_keys_included",
        "candidate_authority", "resident_integration",
        "model_inference_performed", "method_packet_digest",
    }
    body = dict(packet)
    recorded_packet_digest = body.pop("method_packet_digest", None)
    request = packet.get("request")
    if (set(packet) != required or packet.get("method") != method
            or any(packet.get(field) is not False for field in (
                "target_probes_included", "answer_keys_included",
                "candidate_authority", "resident_integration",
                "model_inference_performed"))
            or not isinstance(recorded_packet_digest, str)
            or _SHA256.fullmatch(recorded_packet_digest) is None
            or digest(body) != recorded_packet_digest
            or not isinstance(request, Mapping)
            or set(request) != {"instruction", "source_packet",
                "source_verification_audit_digest", "target_probes_included",
                "answer_keys_included"}
            or not isinstance(request.get("instruction"), str)
            or request.get("target_probes_included") is not False
            or request.get("answer_keys_included") is not False
            or request.get("source_verification_audit_digest") !=
                packet.get("source_verification_audit_digest")
            or not isinstance(packet.get("source_verification_audit_digest"), str)
            or _SHA256.fullmatch(packet[
                "source_verification_audit_digest"]) is None
            or packet.get("request_digest") != digest(dict(request))
            or type(packet.get("request_utf8_bytes")) is not int):
        raise ValueError("candidate_claim_audit_legacy_packet_invalid")

    encoded = json.dumps(dict(request), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")
    if (packet["request_utf8_bytes"] != len(encoded)
            or len(encoded) > 24_000):
        raise ValueError("candidate_claim_audit_legacy_request_binding_invalid")

    source = request.get("source_packet")
    if (not isinstance(source, Mapping)
            or source.get("schema_version") not in {
                "sentientos.contrastive_candidate_induction_packet:v9",
                "sentientos.contrastive_candidate_induction_packet:v8"}
            or not isinstance(source.get("task_family_id"), str)
            or not isinstance(source.get("source_cases"), list)):
        raise ValueError("candidate_claim_audit_legacy_source_packet_invalid")
    builder = (build_variable_mapping_source_contrastive_candidate_induction_packet
        if source["schema_version"] ==
            "sentientos.contrastive_candidate_induction_packet:v9" else
        build_source_probe_condition_aware_contrastive_candidate_induction_packet)
    try:
        rebuilt = builder(task_family_id=source["task_family_id"],
            verified_score_bound_cases=source["source_cases"])
    except (TypeError, ValueError):
        raise ValueError("candidate_claim_audit_legacy_source_cases_invalid") from None
    retained_source = {key: value for key, value in rebuilt.items()
        if key not in {"packet_digest", "request", "request_digest",
            "request_utf8_bytes"}}
    if (dict(source) != retained_source
            or rebuilt.get("packet_digest") != packet.get("source_packet_digest")
            or rebuilt.get("source_cases_digest") !=
                packet.get("source_cases_digest")):
        raise ValueError("candidate_claim_audit_legacy_source_digest_mismatch")
    return rebuilt, str(schema)


def audit(*, packet_dir: Path, candidate_dir: Path) -> dict[str, Any]:
    packets = _read_method_packets(packet_dir)
    candidate_dir = _verify_private_directory(candidate_dir)
    run_receipt = _read_object(candidate_dir / "run-receipt.json")
    run_body = dict(run_receipt)
    recorded_run_digest = run_body.pop("run_digest", None)
    if (not isinstance(recorded_run_digest, str)
            or semantic_digest(run_body) != recorded_run_digest
            or run_receipt.get("status") != "all_induction_calls_completed"):
        raise ValueError("candidate_claim_audit_run_receipt_invalid")
    run_calls = run_receipt.get("calls")
    if not isinstance(run_calls, list):
        raise ValueError("candidate_claim_audit_run_calls_invalid")
    call_by_method = {row.get("method"): row for row in run_calls
        if isinstance(row, dict)}
    if (set(call_by_method) != set(_METHODS)
            or len(call_by_method) != len(run_calls)):
        raise ValueError("candidate_claim_audit_run_method_set_invalid")

    source_cases_by_ref: dict[tuple[str, str], tuple[
        dict[str, Any], dict[str, str]]] = {}
    candidate_rows: list[dict[str, Any]] = []
    packet_schema_versions: dict[str, str] = {}
    source_bindings: set[tuple[str, str, str]] = set()
    methods_seen: set[str] = set()
    for method in sorted(_METHODS):
        methods_seen.add(method)
        packet = packets[method]
        source_packet, packet_schema = _verify_packet_for_claim_audit(
            packet, method=method)
        packet_schema_versions[method] = packet_schema
        source_bindings.add((packet["source_packet_digest"],
            packet["source_cases_digest"],
            packet["source_verification_audit_digest"]))
        for case in source_packet["source_cases"]:
            normalized = _normalize_case(case)
            reference = _case_ref(normalized)
            source_cases_by_ref[(reference["record_id"],
                reference["evidence_digest"])] = (
                    _case_observation(normalized), reference)
        candidate_path = candidate_dir / (method + "-candidate.json")
        candidate = _read_object(candidate_path)
        output = _verify_candidate(candidate, method=method, packet=packet)
        structured_observation_verified: bool | None = None
        if method == "reflexion" and "observation" in output:
            observation = output["observation"]
            rebuilt_source = _verified_source_packet(
                packet.get("verified_source_packet"),
                expected_packet_digest=packet.get("source_packet_digest"))
            compact_source = _compact_source_view(rebuilt_source)
            compact_cases = compact_source["source_cases"]
            matching_cases = [row for row in compact_cases
                if row.get("case_id") == observation.get("case_id")]
            if len(matching_cases) != 1:
                raise ValueError("candidate_claim_audit_reflexion_observation_unbound")
            case = matching_cases[0]
            expected_observation = {
                "case_id": case["case_id"],
                "task_id": case["task_id"],
                "probe_input": case["context"].get("probe_input"),
                "observed_answer": case["observed_response"].get(
                    "observed_answer"),
                "outcome": case["outcome"],
            }
            case_index = compact_cases.index(case)
            normalized_source_cases = [_normalize_case(row)
                for row in rebuilt_source["source_cases"]]
            if (observation != expected_observation
                    or case["outcome"] not in {
                        "wrong", "inappropriate_abstention"}
                    or case_index >= len(normalized_source_cases)
                    or output.get("cited_evidence") != [_case_ref(
                        normalized_source_cases[case_index])]):
                raise ValueError("candidate_claim_audit_reflexion_observation_mismatch")
            structured_observation_verified = True
        call = call_by_method[method]
        if (call.get("candidate_decode_status")
                != "decoded_non_authoritative_candidate"
                or call.get("candidate_digest") != candidate.get(
                    "candidate_digest")):
            raise ValueError("candidate_claim_audit_run_candidate_mismatch")
        for claim_path, text, references in _claim_rows(method, output):
            observations = []
            for reference in references:
                identity = (reference.get("record_id"),
                    reference.get("evidence_digest"))
                bound = source_cases_by_ref.get(identity)
                if bound is None or bound[1] != dict(reference):
                    raise ValueError("candidate_claim_audit_reference_unbound")
                observations.append(bound[0])
            detected_pairs = _pairs(text)
            findings: list[str] = []
            if text.lstrip().startswith(("{", "[")):
                try:
                    strict_json_loads(text)
                except ValueError:
                    findings.append("nested_json_like_scalar_text")
                else:
                    findings.append("nested_structured_scalar_text")
            for probe_input, answer in detected_pairs:
                matching = [row for row in observations
                    if row["probe_input"] == probe_input
                    and row["observed_answer"] == answer]
                if not matching:
                    findings.append("explicit_observation_pair_not_in_citations")
                elif (claim_path == "prescription"
                        and all(row["outcome"] == "wrong" for row in matching)):
                    findings.append("prescription_repeats_scored_wrong_response")
            formulas = _formulas(text)
            formula_rows = []
            for slope, intercept in formulas:
                comparisons = []
                for row in observations:
                    predicted = slope * row["probe_input"] + intercept
                    matches_observed = (row["observed_answer"] is not None
                        and predicted == row["observed_answer"])
                    comparisons.append({
                        "outcome": row["outcome"],
                        "source_task_digest": row["source_task_digest"],
                        "matches_observed_answer": matches_observed,
                    })
                    if row["outcome"] == "correct" and not matches_observed:
                        findings.append("formula_conflicts_with_scored_correct_case")
                    if (claim_path in {"prescription", "guideline"}
                            and row["outcome"] == "wrong" and matches_observed):
                        findings.append("prescription_reproduces_scored_wrong_response")
                formula_rows.append({"slope": str(slope),
                    "intercept": str(intercept), "comparisons": comparisons})
            outside_scope = bool(_OUTSIDE_SCOPE.search(text))
            if outside_scope:
                findings.append("outside_scope_claim_not_established_by_source_cases")
            candidate_rows.append({
                "method": method,
                "candidate_digest": candidate["candidate_digest"],
                "claim_path": claim_path,
                "cited_source_case_count": len(observations),
                "explicit_pairs": [{"probe_input": x, "observed_answer": y,
                    "matches_citation": any(row["probe_input"] == x
                        and row["observed_answer"] == y for row in observations)}
                    for x, y in detected_pairs],
                "formula_checks": formula_rows,
                "outside_scope_phrase_detected": outside_scope,
                "findings": sorted(set(findings)),
                "structured_observation_verified": (
                    structured_observation_verified if method == "reflexion"
                    else None),
                "unparsed_free_text_remains_unverified": True,
            })
    if (len(source_bindings) != 1
            or next(iter(source_bindings)) != (
                run_receipt.get("source_packet_digest"),
                run_receipt.get("source_cases_digest"),
                run_receipt.get("source_verification_audit_digest"))):
        raise ValueError("candidate_claim_audit_run_source_binding_mismatch")
    body = {
        "schema_version": "sentientos.experience_induction_claim_alignment_audit:v1",
        "status": "source_only_heuristic_claim_alignment_complete",
        "source_packet_digest": next(iter(packets.values()))[
            "source_packet_digest"],
        "source_cases_digest": next(iter(packets.values()))[
            "source_cases_digest"],
        "method_count": len(methods_seen),
        "method_packet_schema_versions": packet_schema_versions,
        "candidate_claim_count": len(candidate_rows),
        "flagged_claim_count": sum(bool(row["findings"])
            for row in candidate_rows),
        "finding_counts": {
            code: sum(code in row["findings"] for row in candidate_rows)
            for code in sorted({code for row in candidate_rows
                for code in row["findings"]})},
        "target_probes_included": False,
        "answer_keys_included": False,
        "candidate_artifacts_modified": False,
        "candidate_authority": False,
        "resident_integration": False,
        "audit_posture": "heuristic_explicit_claim_checks_not_semantic_proof",
        "claims": candidate_rows,
    }
    return {**body, "audit_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet-dir", type=Path, required=True)
    parser.add_argument("--candidate-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = audit(packet_dir=args.packet_dir,
            candidate_dir=args.candidate_dir)
        _write_private_report(args.output, report)
    except (OSError, TypeError, ValueError, KeyError, json.JSONDecodeError,
            StopIteration) as exc:
        parser.error(str(exc))
    summary = {key: report[key] for key in (
        "status", "audit_digest", "method_count", "candidate_claim_count",
        "flagged_claim_count", "finding_counts",
        "audit_posture", "target_probes_included", "answer_keys_included")}
    summary["output_path"] = str(args.output)
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
