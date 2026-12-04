"""Aggregate checked support-range diagnostics from CPU shadow-score files.

The audit uses only pair-level score records. It does not open task plans,
history candidates, prompts, answers, probe values, or relation coefficients.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping


ARMS = ("negative_guidance_present", "negative_guidance_omitted")
RANGE_KEYS = (
    "probe_below_support_range_count",
    "probe_within_support_range_count",
    "probe_above_support_range_count",
)
PROJECTION_COUNT_KEYS = (
    "projected_correct_count", "projected_answer_count",
    "model_answer_value_changed_count", "model_abstention_replaced_count",
    "model_incorrect_to_projected_correct_count",
    "model_correct_to_projected_incorrect_count",
    "projected_answers_equal_to_probe_input_count",
)
PROJECTION_COMMON_FIELDS = {
    "projection_status", "projection_performed",
    "source_fit_verified_positive_example_count",
    "source_fit_distinct_positive_input_count", "reported_relation_fit_count",
    "source_fit_diagnostic_digest", *PROJECTION_COUNT_KEYS,
    "raw_answers_or_relation_values_retained",
}


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("shadow_score_duplicate_json_key")
        result[key] = value
    return result


def _reject_nonfinite(value: str) -> None:
    raise ValueError("shadow_score_nonfinite_json_constant")


def _read_score(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"),
        object_pairs_hook=_unique_object, parse_constant=_reject_nonfinite)
    if not isinstance(value, dict):
        raise ValueError("shadow_score_object_required")
    score_schema = value.get("schema_version")
    if score_schema not in {
            "sentientos.negative_guidance_shadow_score:v4",
            "sentientos.negative_guidance_shadow_score:v5"}:
        raise ValueError("support_range_shadow_score_v4_or_v5_required")
    semantic = {key: item for key, item in value.items()
        if key not in {"shadow_score_digest", "owner_score_digest",
            "owner_score_recomputed_match", "owner_score_mismatch_fields",
            "raw_prompts_and_model_outputs_excluded"}}
    if (value.get("shadow_score_digest") != _canonical_digest(semantic)
            or value.get("owner_score_recomputed_match") is not True
            or value.get("owner_score_mismatch_fields") != []
            or value.get("raw_prompts_and_model_outputs_excluded") is not True
            or value.get("independent_scorer_attested") is not False
            or value.get("authority") is not False
            or value.get("learning_established") is not False):
        raise ValueError("shadow_score_digest_or_posture_invalid")
    protocol_digest = value.get("protocol_digest")
    if (not isinstance(protocol_digest, str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}", protocol_digest) is None
            or not isinstance(value.get("owner_score_digest"), str)
            or re.fullmatch(r"sha256:[0-9a-f]{64}",
                value["owner_score_digest"]) is None):
        raise ValueError("shadow_score_protocol_digest_invalid")
    probe_count = value.get("probe_count")
    diagnostics = value.get("source_example_relation_fit_diagnostics")
    if (type(probe_count) is not int or probe_count <= 0
            or not isinstance(diagnostics, Mapping)
            or set(diagnostics) != set(ARMS)):
        raise ValueError("support_range_diagnostic_shape_invalid")
    normalized = {}
    projection_diagnostics = value.get("supported_relation_projection_diagnostics")
    if score_schema == "sentientos.negative_guidance_shadow_score:v5" and (
            not isinstance(projection_diagnostics, Mapping)
            or set(projection_diagnostics) != set(ARMS)):
        raise ValueError("supported_relation_projection_shape_invalid")
    for arm in ARMS:
        diagnostic = diagnostics[arm]
        if not isinstance(diagnostic, Mapping):
            raise ValueError("support_range_arm_diagnostic_invalid")
        positive_count = diagnostic.get("score_verified_positive_example_count")
        if type(positive_count) is not int or positive_count < 0:
            raise ValueError("support_range_positive_example_count_invalid")
        task_probe_count = diagnostic.get("task_probe_input_count")
        task_probe_digest = diagnostic.get("task_probe_input_digest")
        support_digest = diagnostic.get("verified_positive_input_range_digest")
        counts = [diagnostic.get(key) for key in RANGE_KEYS]
        if (task_probe_count != probe_count
                or not isinstance(task_probe_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", task_probe_digest) is None):
            raise ValueError("support_range_probe_binding_invalid")
        if positive_count == 0:
            if support_digest is not None or any(item is not None for item in counts):
                raise ValueError("empty_positive_support_range_invalid")
        elif (not isinstance(support_digest, str)
                or re.fullmatch(r"sha256:[0-9a-f]{64}", support_digest) is None
                or any(type(item) is not int or item < 0 for item in counts)
                or sum(counts) != probe_count):
            raise ValueError("positive_support_range_counts_invalid")
        normalized[arm] = {
            "score_verified_positive_example_count": positive_count,
            "task_probe_input_count": task_probe_count,
            "task_probe_input_digest": task_probe_digest,
            "verified_positive_input_range_digest": support_digest,
            **dict(zip(RANGE_KEYS, counts, strict=True)),
        }
        distinct_inputs = diagnostic.get("verified_positive_distinct_input_count")
        if score_schema == "sentientos.negative_guidance_shadow_score:v5" and (
                type(distinct_inputs) is not int
                or not 0 <= distinct_inputs <= positive_count):
            raise ValueError("distinct_positive_input_count_invalid")
        if score_schema == "sentientos.negative_guidance_shadow_score:v5":
            projection = projection_diagnostics[arm]
            relation_present = diagnostic.get("reported_relation_present")
            relation_fit = diagnostic.get("reported_relation_fit_count")
            diagnostic_digest = diagnostic.get("diagnostic_digest")
            if (type(relation_present) is not bool
                    or (relation_present and (type(relation_fit) is not int
                        or not 0 <= relation_fit <= positive_count))
                    or (not relation_present and relation_fit is not None)
                    or not isinstance(diagnostic_digest, str)
                    or re.fullmatch(r"sha256:[0-9a-f]{64}", diagnostic_digest) is None):
                raise ValueError("supported_relation_fit_binding_invalid")
            if (not isinstance(projection, Mapping)
                    or not isinstance(projection.get("projection_status"), str)
                    or type(projection.get("projection_performed")) is not bool
                    or projection.get("raw_answers_or_relation_values_retained") is not False
                    or projection.get("source_fit_diagnostic_digest") !=
                        diagnostic.get("diagnostic_digest")
                    or projection.get("source_fit_verified_positive_example_count")
                        != positive_count
                    or projection.get("source_fit_distinct_positive_input_count")
                        != distinct_inputs
                    or projection.get("reported_relation_fit_count")
                        != diagnostic.get("reported_relation_fit_count")):
                raise ValueError("supported_relation_projection_binding_invalid")
            positive_inputs = projection.get(
                "source_fit_distinct_positive_input_count")
            positive_examples = projection.get(
                "source_fit_verified_positive_example_count")
            projected_fit_count = projection.get("reported_relation_fit_count")
            eligible = (type(positive_examples) is int and positive_examples >= 3
                and type(positive_inputs) is int and positive_inputs >= 3
                and type(projected_fit_count) is int
                and projected_fit_count == positive_examples)
            performed = projection["projection_performed"]
            if performed != eligible:
                raise ValueError("supported_relation_projection_gate_invalid")
            expected_status = (
                "relation_not_reported" if not relation_present else
                "insufficient_verified_positive_examples"
                    if positive_count < 3 else
                "insufficient_distinct_positive_inputs"
                    if distinct_inputs < 3 else
                "reported_relation_did_not_fit_all_verified_positive_examples"
                    if relation_fit != positive_count else
                "projected_from_relation_fitting_verified_positive_examples")
            expected_fields = PROJECTION_COMMON_FIELDS
            if eligible:
                expected_fields = expected_fields | {
                    "projection_basis", "answer_key_used_only_for_offline_scoring"}
            if (projection.get("projection_status") != expected_status
                    or set(projection) != expected_fields):
                raise ValueError("supported_relation_projection_status_invalid")
            if performed:
                if (projection.get("projection_status") !=
                        "projected_from_relation_fitting_verified_positive_examples"
                        or projection.get("projection_basis") != (
                            "reported_relation_fits_all_positive_examples_and_at_least_"
                            "three_distinct_positive_inputs")):
                    raise ValueError("supported_relation_projection_status_invalid")
                for key in PROJECTION_COUNT_KEYS:
                    count = projection.get(key)
                    if type(count) is not int or not 0 <= count <= probe_count:
                        raise ValueError("supported_relation_projection_count_invalid")
                if (projection.get("projected_answer_count") != probe_count
                        or projection.get("answer_key_used_only_for_offline_scoring")
                            is not True):
                    raise ValueError("supported_relation_projection_scope_invalid")
            elif any(projection.get(key) is not None for key in (
                    "projected_correct_count", "projected_answer_count",
                    "model_answer_value_changed_count",
                    "model_abstention_replaced_count",
                    "model_incorrect_to_projected_correct_count",
                    "model_correct_to_projected_incorrect_count",
                    "projected_answers_equal_to_probe_input_count")):
                raise ValueError("unperformed_relation_projection_has_counts")
            normalized[arm]["supported_relation_projection"] = dict(projection)
    if (normalized[ARMS[0]]["task_probe_input_digest"] !=
            normalized[ARMS[1]]["task_probe_input_digest"]
            or normalized[ARMS[0]]["score_verified_positive_example_count"] !=
                normalized[ARMS[1]]["score_verified_positive_example_count"]
            or normalized[ARMS[0]]["verified_positive_input_range_digest"] !=
                normalized[ARMS[1]]["verified_positive_input_range_digest"]):
        raise ValueError("paired_support_range_bindings_disagree")
    return {"protocol_digest": protocol_digest, "probe_count": probe_count,
        "score_digest": value["shadow_score_digest"],
        "source_score_file_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "diagnostics": normalized}


def build_audit(*, score_paths: list[Path]) -> dict[str, Any]:
    if not score_paths:
        raise ValueError("at_least_one_shadow_score_required")
    pairs = [_read_score(path) for path in score_paths]
    protocols = [pair["protocol_digest"] for pair in pairs]
    if len(set(protocols)) != len(protocols):
        raise ValueError("duplicate_pair_protocol_digest")
    aggregate = {}
    for arm in ARMS:
        aggregate[arm] = {
            "pair_count": len(pairs),
            "probe_count": sum(pair["probe_count"] for pair in pairs),
            "pairs_with_positive_support": sum(
                pair["diagnostics"][arm][
                    "score_verified_positive_example_count"] > 0
                for pair in pairs),
            **{key: sum(pair["diagnostics"][arm][key] or 0
                for pair in pairs) for key in RANGE_KEYS},
        }
        projection_pairs = [pair["diagnostics"][arm][
            "supported_relation_projection"] for pair in pairs
            if "supported_relation_projection" in pair["diagnostics"][arm]]
        aggregate[arm]["projection_score_pair_count"] = len(projection_pairs)
        performed_count = sum(
            projection["projection_performed"] for projection in projection_pairs)
        aggregate[arm]["projection_performed_pair_count"] = performed_count
        aggregate[arm]["projection_withheld_pair_count"] = (
            len(projection_pairs) - performed_count)
        status_counts: dict[str, int] = {}
        for projection in projection_pairs:
            status = projection["projection_status"]
            status_counts[status] = status_counts.get(status, 0) + 1
        aggregate[arm]["projection_status_counts"] = dict(sorted(
            status_counts.items()))
        for key in ("projected_correct_count", "projected_answer_count",
                "model_answer_value_changed_count",
                "model_abstention_replaced_count",
                "model_incorrect_to_projected_correct_count",
                "model_correct_to_projected_incorrect_count",
                "projected_answers_equal_to_probe_input_count"):
            aggregate[arm][key] = sum(projection.get(key) or 0
                for projection in projection_pairs)
    semantic = {
        "schema_version": "sentientos.supported_relation_range_score_audit:v3",
        "scope": "Aggregates pair-level CPU shadow scores after digest and arm-binding checks.",
        "source_score_files": [{key: pair[key] for key in (
            "protocol_digest", "score_digest", "source_score_file_sha256")}
            for pair in pairs],
        "pair_count": len(pairs),
        "probe_count": sum(pair["probe_count"] for pair in pairs),
        "counts_by_arm": aggregate,
        "raw_history_prompts_answers_probe_values_and_relations_retained": False,
        "independent_scorer_attested": False,
        "behavioral_effect_established": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "audit_digest": _canonical_digest(semantic)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="append", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = build_audit(score_paths=args.score)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, sort_keys=True, indent=2, ensure_ascii=False,
            allow_nan=False)
        handle.write("\n")
    print(json.dumps({"audit_digest": result["audit_digest"],
        "pair_count": result["pair_count"],
        "probe_count": result["probe_count"],
        "counts_by_arm": result["counts_by_arm"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
