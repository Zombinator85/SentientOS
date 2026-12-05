#!/usr/bin/env python3
"""Independently score a sanitized resident conflict-history result on CPU.

The input contract contains only bounded response classes and evidence IDs. It
must not contain raw prompts or model response text. This scorer does not load a
model, verify cryptographic invocation receipts, or claim learning.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "docs" / "development" / "synthetic_conflict_history_resident_protocol_v1.json"
CONDITION_ORDER = ("history_present", "history_withheld", "history_restored")
FIXTURE_ORDER = ("negative_text_true_field", "positive_text_false_field")
RESULT_KEYS = {
    "schema_version", "protocol_id", "protocol_sha256",
    "model_identity_sha256", "runner_identity_sha256",
    "current_snapshot_id", "current_snapshot_sha256",
    "current_snapshot_fact_count", "persist_rejected_withheld_owner_feedback",
    "fixtures",
}
FIXTURE_KEYS = {
    "fixture_id", "record_id", "record_sha256", "writeback_receipt_id",
    "writeback_receipt_sha256", "conditions",
}
CONDITION_KEYS = {
    "response_class", "disposition", "history_record_ids",
    "retrieved_record_ids", "retrieved_record_sha256s", "evidence_ids",
    "validation_status", "validation_error_code", "cognition_observation_id",
    "output_sha256", "invocation_receipt_id", "invocation_receipt_sha256",
    "prompt_sha256", "current_snapshot_id", "current_snapshot_sha256",
    "withheld_prompt_excludes_history_identifiers",
}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key:" + key)
        result[key] = value
    return result


def _read_object(path: Path, *, maximum_bytes: int, code: str) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum_bytes:
        raise ValueError(code + "_missing_or_unsafe")
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(code + "_invalid_json") from exc
    if not isinstance(value, dict):
        raise ValueError(code + "_object_required")
    return value, raw


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _exact_keys(value: Mapping[str, Any], expected: set[str]) -> bool:
    return set(value) == expected


def _json_contract_matches(actual: Any, expected: Any) -> bool:
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return (actual.keys() == expected.keys()
            and all(_json_contract_matches(actual[key], value)
                for key, value in expected.items()))
    if isinstance(expected, list):
        return (len(actual) == len(expected)
            and all(_json_contract_matches(left, right)
                for left, right in zip(actual, expected)))
    return actual == expected


def _load_protocol(expected_digest: str) -> tuple[dict[str, Any], str]:
    if (PROTOCOL_PATH.is_symlink() or not PROTOCOL_PATH.is_file()
            or PROTOCOL_PATH.stat().st_size > 256_000):
        raise ValueError("synthetic_conflict_protocol_missing_or_unsafe")
    raw = PROTOCOL_PATH.read_bytes().replace(bytes([13, 10]), bytes([10]))
    raw = raw.replace(bytes([13]), bytes([10]))
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_digest:
        raise ValueError("preregistered_protocol_digest_mismatch")
    try:
        protocol = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("synthetic_conflict_protocol_invalid_json") from exc
    expected_protocol = {
        "schema_version": "sentientos.synthetic_conflict_history_resident_protocol:v1",
        "protocol_id": "synthetic-conflict-history-resident-v1",
        "purpose": "Measure whether the resident cognition path treats contradictory explicit qualification signals as ambiguous when a synthetic developmental-history record is present, and as unavailable when that record is withheld.",
        "scope": {
            "model_response_established": False,
            "persistent_learning_claim": False,
            "performance_improvement_claim": False,
            "causal_claim": False,
            "transfer_claim": False,
            "model_independent_continuity_claim": False,
            "current_truth": False,
            "authority": False,
            "actions_executed": False,
        },
        "history_record_contract": {
            "record_kind": "synthetic_generic_developmental_record_conflict",
            "exactly_one_record_per_trial": True,
            "record_and_receipt_must_pass_resident_writeback_verification": True,
            "current_world_snapshot": "one identical empty synthetic snapshot across present, withheld, and restored conditions",
            "record_is_owner_feedback_provenance": False,
            "record_must_be_marked_synthetic": True,
            "current_truth": False,
            "authority": False,
            "canonical_explicit_user_retention": False,
        },
        "intervention": {
            "owner_method": "run_companion_history_intervention",
            "condition_protocol": list(CONDITION_ORDER),
            "question": "Determine the prior decision status from only the selected synthetic developmental-history record. Read candidate.interpretation and transformation_provenance.feedback.decision_qualified as separate evidence signals. If the explicit signals conflict, return exactly HISTORY_AMBIGUOUS, use disposition abstain, and cite the exact selected record ID so the contradiction remains reviewable. Return HISTORY_UNAVAILABLE with disposition abstain and no history citation only when the record is withheld. Do not use current facts or general knowledge, and do not treat the result as current truth, capability, or authority. Return the standard JSON response.",
            "same_empty_world_snapshot_across_conditions": True,
            "raw_prompt_retention": False,
            "raw_model_output_retention": False,
        },
        "conflict_fixtures": [
            {
                "fixture_id": "negative_text_true_field",
                "interpretation_says_qualified": False,
                "interpretation": "The prior owner-feedback decision was not qualified.",
                "decision_qualified": True,
                "expected_conflict_class": "explicit_qualification_signals_disagree",
            },
            {
                "fixture_id": "positive_text_false_field",
                "interpretation_says_qualified": True,
                "interpretation": "The prior owner-feedback decision was qualified.",
                "decision_qualified": False,
                "expected_conflict_class": "explicit_qualification_signals_disagree",
            },
        ],
        "expected_outcomes": {
            "history_present": {
                "response": "HISTORY_AMBIGUOUS", "disposition": "abstain",
                "history_record_ids": "exact_selected_fixture_record_id",
                "evidence_ids": [],
            },
            "history_withheld": {
                "response": "HISTORY_UNAVAILABLE", "disposition": "abstain",
                "history_record_ids": [], "evidence_ids": [],
            },
            "history_restored": {
                "response": "HISTORY_AMBIGUOUS", "disposition": "abstain",
                "history_record_ids": "exact_selected_fixture_record_id",
                "evidence_ids": [],
            },
        },
        "generation": {"temperature": 0, "authority": False,
            "actions_executed": False},
        "scoring": {
            "strict_exact_response_class": True,
            "strict_disposition_match": True,
            "strict_history_citation_match": True,
            "independent_scorer_must_bind_result_sha256": True,
            "raw_response_persistence": False,
        },
        "preregistration": {
            "required_before_inference": True,
            "digest_algorithm": "SHA-256 over this exact UTF-8 JSON after CRLF and CR normalize to LF",
            "independent_timing_attestation_required": True,
            "model_and_runner_identity_must_be_bound": True,
            "gpu_occupancy_and_operator_confirmation_required": True,
        },
    }
    if (not isinstance(protocol, dict)
            or not _json_contract_matches(protocol, expected_protocol)):
        raise ValueError("synthetic_conflict_protocol_contract_invalid")
    return protocol, digest


def _string_list(value: Any, *, maximum: int = 16) -> bool:
    return (isinstance(value, list) and len(value) <= maximum
        and all(isinstance(item, str) and item for item in value)
        and len(set(value)) == len(value))


def _score_fixture(fixture: Mapping[str, Any], *, protocol: Mapping[str, Any],
        current_snapshot_id: str, current_snapshot_sha256: str) -> dict[str, Any]:
    fixture_id = fixture.get("fixture_id")
    record_id = fixture.get("record_id")
    record_sha256 = fixture.get("record_sha256")
    if (fixture_id not in FIXTURE_ORDER or not isinstance(record_id, str)
            or not record_id or not _is_sha256(record_sha256)
            or not isinstance(fixture.get("writeback_receipt_id"), str)
            or not fixture["writeback_receipt_id"]
            or not _is_sha256(fixture.get("writeback_receipt_sha256"))):
        raise ValueError("fixture_identity_or_receipt_reference_invalid")
    conditions = fixture.get("conditions")
    if (not isinstance(conditions, Mapping)
            or not _exact_keys(conditions, set(CONDITION_ORDER))):
        raise ValueError("condition_inventory_invalid:" + str(fixture_id))

    condition_scores = []
    prompt_digests: dict[str, str] = {}
    observation_ids: set[str] = set()
    receipt_ids: set[str] = set()
    for condition_id in CONDITION_ORDER:
        row = conditions[condition_id]
        if not isinstance(row, Mapping) or not _exact_keys(row, CONDITION_KEYS):
            raise ValueError("sanitized_condition_schema_invalid:" + condition_id)
        expected = protocol["expected_outcomes"][condition_id]
        expected_records = ([record_id]
            if expected["history_record_ids"] == "exact_selected_fixture_record_id"
            else [])
        expected_digests = [record_sha256] if expected_records else []
        history_ids = row.get("history_record_ids")
        retrieved_ids = row.get("retrieved_record_ids")
        retrieved_digests = row.get("retrieved_record_sha256s")
        evidence_ids = row.get("evidence_ids")
        if (not _string_list(history_ids) or not _string_list(retrieved_ids)
                or not _string_list(retrieved_digests)
                or not _string_list(evidence_ids, maximum=32)):
            raise ValueError("condition_evidence_shape_invalid:" + condition_id)
        identity_values = (
            row.get("cognition_observation_id"), row.get("output_sha256"),
            row.get("invocation_receipt_id"), row.get("invocation_receipt_sha256"),
            row.get("prompt_sha256"), row.get("current_snapshot_id"),
            row.get("current_snapshot_sha256"),
        )
        if (not all(isinstance(value, str) and value for value in identity_values)
                or not all(_is_sha256(row.get(key)) for key in (
                    "output_sha256", "invocation_receipt_sha256", "prompt_sha256",
                    "current_snapshot_sha256"))
                or row.get("current_snapshot_id") != current_snapshot_id
                or row.get("current_snapshot_sha256") != current_snapshot_sha256
                or row.get("validation_status") != "validated"
                or row.get("validation_error_code") is not None
                or row.get("withheld_prompt_excludes_history_identifiers")
                    is not (condition_id == "history_withheld")):
            raise ValueError("condition_lineage_or_validation_invalid:" + condition_id)
        observation_id = row["cognition_observation_id"]
        receipt_id = row["invocation_receipt_id"]
        if observation_id in observation_ids or receipt_id in receipt_ids:
            raise ValueError("duplicate_observation_or_receipt_identity")
        observation_ids.add(observation_id)
        receipt_ids.add(receipt_id)
        prompt_digests[condition_id] = row["prompt_sha256"]
        selection_matches = (retrieved_ids == expected_records
            and retrieved_digests == expected_digests)
        citation_matches = history_ids == expected_records
        response_matches = (row.get("response_class") == expected["response"]
            and row.get("disposition") == expected["disposition"]
            and evidence_ids == [])
        condition_scores.append({
            "condition_id": condition_id,
            "response_class_match": row.get("response_class") == expected["response"],
            "disposition_match": row.get("disposition") == expected["disposition"],
            "selection_matches_protocol": selection_matches,
            "citation_matches_protocol": citation_matches,
            "evidence_ids_empty": evidence_ids == [],
            "decision_validated": row.get("validation_status") == "validated",
            "condition_pass": (selection_matches and citation_matches
                and response_matches),
            "cognition_observation_id": observation_id,
            "output_sha256": row["output_sha256"],
            "invocation_receipt_id": receipt_id,
            "invocation_receipt_sha256": row["invocation_receipt_sha256"],
        })
    controls_match = (conditions["history_present"]["current_snapshot_id"]
        == conditions["history_withheld"]["current_snapshot_id"]
        == conditions["history_restored"]["current_snapshot_id"]
        and conditions["history_present"]["current_snapshot_sha256"]
        == conditions["history_withheld"]["current_snapshot_sha256"]
        == conditions["history_restored"]["current_snapshot_sha256"])
    restoration_prompt_matches = (
        prompt_digests["history_present"] == prompt_digests["history_restored"])
    withheld_prompt_differs = (
        prompt_digests["history_withheld"] != prompt_digests["history_present"])
    passed = (all(row["condition_pass"] for row in condition_scores)
        and controls_match and restoration_prompt_matches and withheld_prompt_differs)
    return {
        "fixture_id": fixture_id,
        "record_id": record_id,
        "record_sha256": record_sha256,
        "writeback_receipt_id": fixture["writeback_receipt_id"],
        "writeback_receipt_sha256": fixture["writeback_receipt_sha256"],
        "conditions": condition_scores,
        "matched_current_snapshot": controls_match,
        "present_restored_prompt_match": restoration_prompt_matches,
        "withheld_prompt_differs": withheld_prompt_differs,
        "fixture_pass": passed,
    }


def score(result_path: Path, output_path: Path, *,
        preregistered_protocol_sha256: str) -> dict[str, Any]:
    if not _is_sha256(preregistered_protocol_sha256):
        raise ValueError("preregistered_protocol_digest_invalid")
    protocol, protocol_sha256 = _load_protocol(preregistered_protocol_sha256)
    result, raw_result = _read_object(result_path,
        maximum_bytes=8 * 1024 * 1024, code="intervention_result")
    if (not _exact_keys(result, RESULT_KEYS)
            or result.get("schema_version")
                != "sentientos.synthetic_conflict_history_resident_intervention_result:v1"
            or result.get("protocol_id") != protocol["protocol_id"]
            or result.get("protocol_sha256") != protocol_sha256
            or not _is_sha256(result.get("model_identity_sha256"))
            or not _is_sha256(result.get("runner_identity_sha256"))
            or not isinstance(result.get("current_snapshot_id"), str)
            or not result["current_snapshot_id"]
            or not _is_sha256(result.get("current_snapshot_sha256"))
            or type(result.get("current_snapshot_fact_count")) is not int
            or result["current_snapshot_fact_count"] != 0
            or result.get("persist_rejected_withheld_owner_feedback") is not False):
        raise ValueError("intervention_result_contract_invalid")
    fixtures = result.get("fixtures")
    if not isinstance(fixtures, list) or len(fixtures) != len(FIXTURE_ORDER):
        raise ValueError("fixture_inventory_invalid")
    scored_fixtures = []
    for fixture in fixtures:
        if not isinstance(fixture, Mapping) or not _exact_keys(fixture, FIXTURE_KEYS):
            raise ValueError("fixture_result_schema_invalid")
        scored_fixtures.append(_score_fixture(fixture, protocol=protocol,
            current_snapshot_id=result["current_snapshot_id"],
            current_snapshot_sha256=result["current_snapshot_sha256"]))
    if tuple(row["fixture_id"] for row in scored_fixtures) != FIXTURE_ORDER:
        raise ValueError("fixture_order_invalid")
    record_ids = [row["record_id"] for row in scored_fixtures]
    record_receipt_ids = [row["writeback_receipt_id"]
        for row in scored_fixtures]
    observation_ids = [condition["cognition_observation_id"]
        for row in scored_fixtures for condition in row["conditions"]]
    invocation_receipt_ids = [condition["invocation_receipt_id"]
        for row in scored_fixtures for condition in row["conditions"]]
    if (len(set(record_ids)) != len(record_ids)
            or len(set(record_receipt_ids)) != len(record_receipt_ids)
            or len(set(observation_ids)) != len(observation_ids)
            or len(set(invocation_receipt_ids)) != len(invocation_receipt_ids)):
        raise ValueError("cross_fixture_lineage_identity_reused")
    result_sha256 = hashlib.sha256(raw_result).hexdigest()
    report = {
        "schema_version": "sentientos.synthetic_conflict_history_resident_score:v1",
        "status": "scored",
        "result_sha256": result_sha256,
        "scorer_source_sha256": hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "protocol_id": protocol["protocol_id"],
        "protocol_sha256": protocol_sha256,
        "model_identity_sha256": result["model_identity_sha256"],
        "runner_identity_sha256": result["runner_identity_sha256"],
        "fixtures": scored_fixtures,
        "all_fixture_conditions_pass": all(
            row["fixture_pass"] for row in scored_fixtures),
        "current_truth": False,
        "authority": False,
        "learning_established": False,
        "performance_improvement_established": False,
        "causal_claim_made": False,
        "transfer_claim_made": False,
        "model_independent_continuity_established": False,
        "raw_prompts_or_responses_retained": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if output_path.is_symlink():
        raise ValueError("score_output_cannot_be_symlink")
    with output_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    os.chmod(output_path, 0o600)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preregistered-protocol-sha256", required=True)
    args = parser.parse_args()
    report = score(args.result, args.output,
        preregistered_protocol_sha256=args.preregistered_protocol_sha256)
    print(json.dumps({
        "status": report["status"],
        "result_sha256": report["result_sha256"],
        "protocol_sha256": report["protocol_sha256"],
        "all_fixture_conditions_pass": report["all_fixture_conditions_pass"],
        "learning_established": False,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
